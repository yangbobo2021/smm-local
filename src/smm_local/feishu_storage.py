"""Local Feishu storage accounting, immutable versions and read-only previews."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import time
from uuid import uuid4

from . import archive_codec as codec, references
from .archive_access import maintenance_root, ArchiveBusy, Lease, state_for
from .archive_protocol import canonical, digest, sign, verify,atomic_json,control_lock
from .feishu_cli import FeishuError

RULE_VERSION = 1


from .archive_access import space_for as space,task_states


def logical_hashes(con,*,check=lambda:None):
    """All logical user tables, including target indexes; physical codec rows excluded."""
    rows = con.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    virtual = [r['name'] for r in rows if (r['sql'] or '').upper().startswith('CREATE VIRTUAL TABLE')]
    output = {}
    for row in rows:
        name = row['name']
        if name == 'archive_text_versions' or any(name.startswith(v+'_') for v in virtual):
            continue
        statement = ('SELECT rowid,* FROM' if name in virtual else 'SELECT * FROM')+ ' "'+name.replace('"','""')+'"'
        # Row digests sorted rather than relying on rowid/VACUUM row order.
        hashes = []
        for item in con.execute(statement):
            check()
            values = [({'binary_sha256':hashlib.sha256(v).hexdigest()} if isinstance(v,bytes) else v) for v in item]
            hashes.append(digest(values))
        output[name] = digest(sorted(hashes))
    return output


def fingerprint(db):
    with db.connect() as con:
        return digest(logical_hashes(con))


def compact(con, *, cancelled=lambda: False):
    con.executescript(codec.SCHEMA)
    targets = [('messages','id','text',"conversation_id IN (SELECT id FROM conversations WHERE source='feishu')",False),
               ('conversations','id','search_text',"source='feishu'",False),
               ('feishu_message_metadata','id','raw','1',True),
               ('feishu_days','id','payload','1',True),
               ('feishu_resources','id','payload','payload IS NOT NULL',True)]
    for table, key, field, where, structured in targets:
        if not con.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():
            continue
        rows = con.execute(f'SELECT {key},{field} FROM {table} WHERE {where}').fetchall()
        for row in rows:
            if cancelled():
                raise FeishuError('stopped','存储整理已停止，原档案保持可用')
            value = codec.snapshot(con, row[field]) if structured else codec.intern(con, row[field],force=table=='messages' and bool(row[field]))
            con.execute(f'UPDATE {table} SET {field}=? WHERE {key}=?',(value,row[key]))
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='feishu_capture_pages'").fetchone():
        for row in con.execute('SELECT rowid AS rid,request,response FROM feishu_capture_pages').fetchall():
            if cancelled():
                raise FeishuError('stopped','存储整理已停止')
            con.execute('UPDATE feishu_capture_pages SET request=?,response=? WHERE rowid=?',
                        (codec.snapshot(con,row['request']),codec.snapshot(con,row['response']),row['rid']))
    codec.collect(con)


class Storage:
    def __init__(self, db):
        self.db = db

    def tasks(self):
        return task_states(self.db.db_path)

    def task_record(self, task_id):
        """Durable facts for scheduling, cancellation and accepted-token replay."""
        task = self.tasks().get(task_id)
        if task is None:
            raise FeishuError('input','未知存储任务，请使用optimize/status返回的任务ID')
        return task

    def observed_tasks(self):
        """Do not advertise usable completion before its exclusive handoff.

        The final checkpoint must remain durable while the owner measures the
        result. Only the current task's public response is masked; history and
        recovery/scheduler facts remain unchanged. The lease probe never opens
        SQLite or initiates recovery, and never waits for the worker.
        """
        tasks=self.tasks();current=state_for(self.db.db_path)
        if current and current.get('phase')=='finished' and current['id'] in tasks:
            try:
                with Lease(str(self.db.db_path.resolve())+'.access.lock'):pass
            except ArchiveBusy:
                latest=state_for(self.db.db_path)
                if latest and latest['id']==current['id'] and latest.get('phase')=='finished':
                    tasks[current['id']]={**latest,'status':'running','phase':'finishing'}
        return tasks

    def task(self, task_id):
        task=self.observed_tasks().get(task_id)
        if task is None:
            raise FeishuError('input','未知存储任务，请使用optimize/status返回的任务ID')
        return task

    def status(self):
        tasks = self.observed_tasks()
        try:
            with self.db.connect() as con:
                exists = con.execute("SELECT 1 FROM sqlite_master WHERE name='feishu_retention'").fetchone()
                if exists:
                    rows = con.execute('SELECT author_type,state,legacy_protected,coverage FROM feishu_retention').fetchall()
                elif con.execute("SELECT 1 FROM sqlite_master WHERE name='feishu_message_metadata'").fetchone():
                    from .feishu_retention import classify
                    rows = [{'author_type':classify(r['msg_type'],json.loads(r['sender'])),
                             'state':'full','legacy_protected':1,
                             'coverage':'text' if r['msg_type']=='text' else 'not_processed'}
                            for r in con.execute('SELECT msg_type,sender FROM feishu_message_metadata')]
                else:
                    rows = []
                counts = Counter(r['author_type'] for r in rows)
                states = Counter(r['state'] for r in rows)
                protected = sum(r['legacy_protected'] for r in rows)
                gaps = sum(r['coverage'] not in {'text','readable_text_nodes','card_text'} for r in rows)
                encoded = con.execute('SELECT COALESCE(SUM(length(frames)),0) FROM archive_text_versions').fetchone()[0] if con.execute("SELECT 1 FROM sqlite_master WHERE name='archive_text_versions'").fetchone() else 0
                try:
                    pages = {r[0]:r[1] for r in con.execute('SELECT name,SUM(pgsize) FROM dbstat GROUP BY name')}
                except Exception:
                    pages = None
            return {'archive_scope':'local','rule_version':RULE_VERSION,'format':'framed_v1' if encoded else 'legacy_or_plain',
                    'messages':{k:counts[k] for k in ('user','app','system','unknown')},
                    'retention':{k:states[k] for k in ('full','truncated','omitted')},
                    'legacy_protected':protected,'coverage_gaps':gaps,'space':space(self.db),
                    'attribution':{'unit':'bytes','basis':'SQLite allocated pages; mixed message/index pages shared, not exact Feishu attribution',
                                   'table_allocated_bytes':pages,'immutable_encoded_bytes':encoded},
                    'tasks':list(tasks.values()),'busy':False}
        except ArchiveBusy:
            return {'archive_scope':'local','busy':True,'code':'archive_busy','tasks':list(tasks.values()),
                    'messages':None,'space':None,'rule_version':RULE_VERSION}

    def preview(self, *, apply_retention=False):
        if type(apply_retention) is not bool:
            raise FeishuError('input','apply_retention必须为布尔值')
        identity, key = references.material(self.db)
        before = fingerprint(self.db)
        before_tasks=digest(self.tasks())
        status = self.status()
        if status['busy']:
            raise ArchiveBusy()
        with self.db.connect() as con:
            rows = con.execute('''SELECT r.*,m.text,f.source,f.message_id,f.created_ms,f.thread_id FROM feishu_retention r JOIN messages m ON m.id=r.id JOIN feishu_message_metadata f ON f.id=r.id''').fetchall()
            total_messages=con.execute('SELECT COUNT(*) FROM messages').fetchone()[0]
            samples=[r[0] for r in con.execute("SELECT text FROM messages WHERE conversation_id IN (SELECT conversation_id FROM feishu_sources) ORDER BY id LIMIT 64")]
            for table,field in [('feishu_message_metadata','raw'),('feishu_days','payload'),('feishu_resources','payload')]:
                samples.extend(r[0] for r in con.execute(f'SELECT {field} FROM {table} WHERE {field} IS NOT NULL LIMIT 16'))
        impact = {'protected_messages':sum(r['legacy_protected'] for r in rows),
                  'bot_messages_over_300':sum(r['author_type']=='app' and len(r['text'])>300 for r in rows),
                  'apply_retention':apply_retention}
        from .feishu_retention import omitted_ids
        omitted=omitted_ids(rows,apply_legacy=True) if apply_retention else set()
        impact.update(
            changed_old_bot_messages=sum(r['author_type']=='app' and (len(r['text'])>300 or r['id'] in omitted and r['state']!='omitted') for r in rows) if apply_retention else 0,
            newly_omitted_messages=sum(r['id'] in omitted and r['state']!='omitted' for r in rows),
            removed_readable_characters=sum(len(r['text']) if r['id'] in omitted else max(0,len(r['text'])-300) for r in rows if r['author_type']=='app') if apply_retention else 0,
            coverage_gaps=status['coverage_gaps'])
        sample_raw=sum(len(t.encode('utf-8')) for t in samples)
        sample_encoded=sum(len(codec.encode(t)) for t in samples)
        ratio=min(1,sample_encoded/max(1,sample_raw))
        pages=status['attribution']['table_allocated_bytes']
        attributed=None
        if pages is not None:
            own=sum(value for key,value in pages.items() if key.startswith('feishu_') or key.startswith('archive_text_'))
            shared=sum(value for key,value in pages.items() if key in {'messages','conversations'} or key.startswith('conversation_fts'))
            attributed=own+int(shared*len(rows)/max(1,total_messages))
        # This is a disclosed sampling estimate, not a promised physical gain.
        upper=int((attributed or 0)*(1-ratio)*1.25)+status['space']['free_page_bytes']
        lower=-int(256*1024+(attributed or 0)*.1)
        estimate={'min':lower,'max':max(0,upper),'unit':'bytes'} if attributed is not None else None
        after = fingerprint(self.db)
        if before != after or before_tasks!=digest(self.tasks()):
            raise FeishuError('conflict','预览期间档案已变化，请重新预览')
        mode = 'retention' if apply_retention else 'lossless'
        now = int(time.time())
        nonce=uuid4().hex
        token = sign({'nonce':nonce,'kind':'feishu_storage_preview','format':1,'archive_id':identity,
                      'fingerprint':before,'task_state':before_tasks,'impact':digest(impact),'mode':mode,'rule_version':RULE_VERSION,
                      'issued_at':now,'expires_at':now+600},key)
        root=maintenance_root(self.db.db_path)
        root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if root.is_symlink():raise FeishuError('input','维护目录不能是符号链接')
        # Only a bounded authorization challenge is saved, no content/index/task.
        with control_lock(root/'control.lock'):
            atomic_json(root/'preview.json',{'nonce':nonce,'mode':mode,'issued_at':now,'expires_at':now+600})
        return {'mode':mode,'impact':impact,'space':status['space'],'estimated_savings_bytes':estimate,
                'projected_managed_total_bytes':{'min':max(0,status['space']['managed_total_bytes']-upper),'max':status['space']['managed_total_bytes']-lower} if estimate else None,
                'estimate_basis':{'method':'最多64份消息及每类16份结构样本的分帧比率；按飞书专表及消息比例估算共享页，另加全档案空闲页。负节省表示可能增加占用，非保证值',
                                  'sample_raw_bytes':sample_raw,'sample_encoded_bytes':sample_encoded,'estimated_feishu_allocated_bytes':attributed,
                                  'retention_effect':'丢弃的可读字符数单列，不把字符数当物理节省；最终按全部受管字节实测'},
                'warning':'缩减后的机器人尾部/中间内容不再本机可读；没有永久原文备份' if apply_retention else '旧消息保留完整；仅调整存储编码，不提供0.6.0降级读写',
                'preview_token':token,'expires_at':now+600}

    def validate(self, token):
        identity, key = references.material(self.db)
        try:
            payload = verify(token,key)
        except ValueError:
            raise FeishuError('conflict','预览token无效或属于其他档案，请重新预览') from None
        preview_path=maintenance_root(self.db.db_path)/'preview.json'
        latest=json.loads(preview_path.read_text(encoding='utf-8')) if preview_path.exists() else {}
        if (payload.get('format')!=1 or payload.get('nonce')!=latest.get('nonce') or payload.get('kind')!='feishu_storage_preview' or payload.get('archive_id')!=identity
                or payload.get('task_state')!=digest(self.tasks())
                or payload.get('rule_version')!=RULE_VERSION or payload.get('mode') not in {'lossless','retention'}
                or payload.get('expires_at',0)<=time.time() or payload.get('fingerprint')!=fingerprint(self.db)):
            raise FeishuError('conflict','预览已过期或档案/来源/任务已变化，请重新预览')
        return payload
