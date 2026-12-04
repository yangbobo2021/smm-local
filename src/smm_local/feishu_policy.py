"""All capture entrances share persistent, account-bound user choices."""
import json
import hashlib
from pathlib import Path
from uuid import uuid4

from . import references
from .feishu_cli import FeishuError
from .feishu_sync_store import ensure


class Policy:
    def __init__(self, manager):
        self.manager, self.db = manager, manager.db

    def _rows(self, con):
        ensure(con)
        cfg = self.manager.config(con)
        if not cfg:
            return []
        result = []
        for row in con.execute('''SELECT p.*,s.account,s.chat_id,s.name,s.active,s.visible,s.generation,
          c.main_upper_ms,c.last_incremental,c.last_full_upper_ms
          FROM feishu_sync_policy p JOIN feishu_sources s ON s.id=p.source
          LEFT JOIN feishu_sync_coverage c ON c.source=p.source WHERE s.account=? ORDER BY s.id''', (cfg['account_key'],)):
            item = dict(row)
            item['source_id'] = item.pop('source')
            item['revision_token'] = self.manager._issue({'kind': 'feishu_policy_revision', 'account': cfg['account_key'], 'binding': cfg['revision'], 'source': item['source_id'], 'revision': item['revision']})
            result.append(item)
        return result

    def list(self, state=None):
        if state is not None and (not isinstance(state,str) or state not in {'sync', 'paused', 'excluded'}):
            raise FeishuError('input', '策略必须为sync、paused或excluded')
        with self.db.connect() as con:
            rows = self._rows(con)
        return [r for r in rows if state is None or r['state'] == state]

    def verify(self, con, source, token):
        if not isinstance(token,str) or len(token)>4096:raise FeishuError('conflict','请提交刚查看的策略版本')
        try:
            supplied = references.decode(self.db, token)
        except (ValueError, TypeError) as exc:
            raise FeishuError('conflict', '策略版本无效，请重新查看policy list') from exc
        cfg = self.manager.config(con)
        row = con.execute('SELECT * FROM feishu_sync_policy WHERE source=?', (source,)).fetchone()
        if not cfg or not row or any(supplied.get(k) != v for k, v in {'kind': 'feishu_policy_revision', 'account': cfg['account_key'], 'binding': cfg['revision'], 'source': source, 'revision': row['revision']}.items()):
            raise FeishuError('conflict', '策略或账号已变化，请刷新后重新选择，不自动重提')
        return row

    def apply(self, con, source, state, token):
        if not isinstance(state,str) or state not in {'sync', 'paused', 'excluded'}:
            raise FeishuError('input', '策略必须为sync、paused或excluded')
        ensure(con)
        policy = self.verify(con, source, token)
        cfg = self.manager.config(con)
        row = con.execute('SELECT * FROM feishu_sources WHERE id=? AND account=?', (source, cfg['account_key'])).fetchone()
        if not row:
            raise FeishuError('identity', '来源不属于当前账号')
        if policy['state'] == state:
            return
        con.execute('UPDATE feishu_sync_policy SET state=?,revision=revision+1,needs_confirmation=0 WHERE source=?', (state, source))
        if state=='sync':con.execute('UPDATE feishu_sync_retry SET attempts=0,due=NULL,waiting=0 WHERE source=?',(source,))
        if state == 'excluded':
            con.execute("UPDATE feishu_sources SET active=0,visible=0,generation=generation+1,revision=revision+1,status='removed' WHERE id=?", (source,))
            con.execute('DELETE FROM conversation_fts WHERE rowid=?', (row['conversation_id'],))
            con.execute('DELETE FROM feishu_knowledge_fts WHERE key IN (SELECT id FROM feishu_days WHERE source=?)', (source,))
            from .feishu_materials import withdraw_unlinked
            withdraw_unlinked(con)
        elif policy['state'] == 'excluded':
            from .feishu_scheduler import check_space
            check_space(self.manager,con=con)
            con.execute("UPDATE feishu_sources SET active=1,visible=1,generation=generation+1,revision=revision+1,status=CASE WHEN last_success IS NULL THEN 'pending' ELSE 'complete' END,round_id=NULL,phase='chat',cursor=NULL,error=NULL WHERE id=?", (source,))
            current = con.execute('SELECT * FROM feishu_sources WHERE id=?', (source,)).fetchone()
            self.manager._index(con, current)
            # New qualification gets fresh day citations; old generations remain invalid.
            from .feishu_segments import publish_current
            publish_current(con, self.db, source)
        elif state == 'paused':
            con.execute("UPDATE feishu_sources SET status=CASE WHEN status IN ('pending','running') THEN 'stopped' ELSE status END WHERE id=?", (source,))

    def set(self, source, state, token):
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            self.apply(con, source, state, token)
        self.manager.wake.set()
        return next(r for r in self.list() if r['source_id'] == source)

    def export(self):
        cfg=self.manager.config()
        if not cfg:raise FeishuError('unconfigured','请先绑定原账号')
        return {'format':'smm-feishu-policies-v1','account':cfg['account_key'],'sources':[{k:p[k] for k in ('source_id','chat_id','state')} for p in self.list()]}

    def legacy(self, excluded, paused):
        cfg=self.manager.config()
        if not cfg:raise FeishuError('unconfigured','请先绑定原账号')
        items=[]
        for rows,state in [(excluded,'excluded'),(paused,'paused')]:
            if not isinstance(rows,list):raise FeishuError('input','旧清单必须为来源记录数组')
            for row in rows:
                if not isinstance(row,dict) or not {'source_id','chat_id'}<=row.keys() or row.keys()-{'source_id','chat_id','name','reason','at'}:
                    raise FeishuError('input','旧清单格式未知；只按稳定来源/会话身份核对')
                items.append({'source_id':row['source_id'],'chat_id':row['chat_id'],'state':state})
        return {'format':'smm-feishu-policies-v1','account':cfg['account_key'],'sources':items}

    def preview(self,payload,*,files=()):
        cfg=self.manager.config()
        if not cfg:raise FeishuError('unconfigured','请先绑定原账号')
        if not isinstance(payload,dict) or set(payload)!={'format','account','sources'} or payload['format']!='smm-feishu-policies-v1' or payload['account']!=cfg['account_key'] or not isinstance(payload['sources'],list):
            raise FeishuError('input','策略文件格式或账号不匹配，整批未导入')
        known={p['source_id']:p for p in self.list()};items={};changes=[]
        for item in payload['sources']:
            if not isinstance(item,dict) or set(item)!={'source_id','chat_id','state'} or not isinstance(item.get('state'),str) or item.get('state') not in {'sync','paused','excluded'}:
                raise FeishuError('input','策略条目字段无效，整批未导入')
            sid=item['source_id']
            if not isinstance(sid,str) or sid not in known or known[sid]['chat_id']!=item['chat_id'] or sid in items:
                raise FeishuError('identity','存在未知、重复、冲突或其他账号来源，整批未导入')
            items[sid]=item['state']
            changes.append({'source_id':sid,'name':known[sid]['name'],'old_state':known[sid]['state'],'state':item['state'],'history_effect':'排除会撤回专属读取；恢复采用新资格；paused只恢复尚存缓存，不拉取或删除。'})
        versions={sid:known[sid]['revision_token'] for sid in items}
        file_refs=[]
        for path in files:
            p=Path(path).resolve();file_refs.append({'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        from .archive_protocol import digest
        sha=digest([payload,file_refs]);pid=uuid4().hex
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            for sid,token in versions.items():self.verify(con,sid,token)
            live=self.manager.config(con)
            if live['revision']!=cfg['revision']:raise FeishuError('conflict','预览期间绑定已变化')
            con.execute('INSERT INTO feishu_sync_import VALUES(?,?,?,?,?,?)',(pid,cfg['account_key'],json.dumps(items),json.dumps(versions),sha,json.dumps(file_refs)))
            token=self.manager._issue({'kind':'feishu_policy_import','preview':pid,'account':cfg['account_key'],'binding':cfg['revision'],'file_sha256':sha})
        return {'preview_token':token,'changes':changes,'pull_started':False,'history_deleted':False}

    def confirm(self,token):
        if not isinstance(token,str) or len(token)>4096:raise FeishuError('conflict','导入预览标记无效')
        try:ref=references.decode(self.db,token)
        except (ValueError,TypeError) as exc:raise FeishuError('conflict','导入预览标记无效，请重新预览') from exc
        with self.db.connect() as con:
            row=con.execute('SELECT * FROM feishu_sync_import WHERE id=?',(ref.get('preview'),)).fetchone()
        cfg=self.manager.config()
        if not row or not cfg or any(ref.get(k)!=v for k,v in {'kind':'feishu_policy_import','account':cfg['account_key'],'binding':cfg['revision'],'file_sha256':row['file_sha256']}.items()):
            raise FeishuError('conflict','导入预览或绑定已过期，请重新预览')
        files=json.loads(row['files'])
        def unchanged():
            try:return all(hashlib.sha256(Path(f['path']).read_bytes()).hexdigest()==f['sha256'] for f in files)
            except OSError:return False
        if not unchanged():raise FeishuError('conflict','私有文件已变化，请重新预览')
        states,versions=json.loads(row['payload']),json.loads(row['versions'])
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            current=self.manager.config(con)
            if not current or current['revision']!=cfg['revision'] or current['account_key']!=cfg['account_key']:raise FeishuError('conflict','确认期间账号已变化')
            for sid,expected in versions.items():self.verify(con,sid,expected)
            for sid,state in states.items():self.apply(con,sid,state,versions[sid])
            if not unchanged():raise FeishuError('conflict','确认期间私有文件已变化，整批未导入')
            con.execute('DELETE FROM feishu_sync_import WHERE id=?',(row['id'],))
        self.manager.wake.set()
        return {'status':'applied','sources':self.list(),'pull_started':False,'history_deleted':False}
