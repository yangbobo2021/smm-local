"""Transactional publication of run decisions; never fetches the upstream."""
import json

from .archive_protocol import digest
from .feishu_cli import FeishuError
from .feishu_retention import omitted_ids, group_key, pruned_raw

DAY = 24*60*60*1000
OFFSET = 8*60*60*1000


def rows_for(con, source, groups=None):
    params = [source]
    where = 'f.source=?'
    if groups is not None:
        parts = []
        for _, date, thread in sorted(groups):
            parts.append('(f.created_ms>=? AND f.created_ms<? AND COALESCE(f.thread_id,\'\')=?)')
            params.extend([date*DAY-OFFSET,(date+1)*DAY-OFFSET,thread])
        if not parts:
            return []
        where += ' AND ('+' OR '.join(parts)+')'
    return [dict(r) for r in con.execute('''SELECT f.id,f.source,f.message_id,f.created_ms,f.thread_id,
        r.author_type,r.legacy_protected,r.state,r.original_chars,r.retained_chars,r.upstream_sha256
        FROM feishu_message_metadata f JOIN feishu_retention r ON r.id=f.id WHERE '''+where,params)]


def reconcile(con, source, task, groups=None):
    rows = rows_for(con,source,groups)
    omitted = omitted_ids(rows)
    changed = []
    for row in rows:
        if row['legacy_protected'] or row['author_type']!='app':
            continue
        want_omitted = row['id'] in omitted
        if want_omitted == (row['state']=='omitted'):
            continue
        saved = con.execute('SELECT f.*,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.id=?',(row['id'],)).fetchone()
        if want_omitted:
            text = ''
            state = 'omitted'
        else:
            pending = con.execute('SELECT text FROM feishu_retention_prefixes WHERE task=? AND id=?',(task,row['id'])).fetchone()
            if pending is None:
                raise FeishuError('retention_missing','消息分组变化需要补取原省略消息；本页未发布，请明确更新后重试')
            text = pending[0]
            state = 'truncated' if row['original_chars'] is not None and row['original_chars']>len(text) else 'full'
        version = digest(['retention-v1',row['upstream_sha256'],text,state])
        raw = json.loads(saved['raw'])
        from .feishu_materials import target_details
        links = [(kind,token,urls) for (kind,token),urls in target_details(raw).items()]
        raw = pruned_raw(raw,text,links,state=state,original_chars=row['original_chars'])
        from .archive_codec import intern, snapshot
        con.execute('UPDATE messages SET text=? WHERE id=?',(intern(con,text,force=bool(text)),row['id']))
        con.execute('UPDATE feishu_message_metadata SET raw=?,version=? WHERE id=?',
                    (snapshot(con,json.dumps(raw,ensure_ascii=False,sort_keys=True,separators=(',',':'))),version,row['id']))
        con.execute('UPDATE feishu_retention SET state=?,retained_chars=? WHERE id=?',(state,len(text),row['id']))
        con.execute("INSERT OR REPLACE INTO feishu_retention_changes VALUES('message',?,?,?)",
                    (str(row['id']),saved['version'],version))
        changed.append(row['id'])
    if changed:
        discard_hidden(con,source,changed)
        con.execute('INSERT OR IGNORE INTO feishu_retention_gc VALUES(?)',(task,))
        con.execute('INSERT OR IGNORE INTO feishu_retention_gc VALUES(?)',('publish:'+task+':'+source,))
        con.execute('UPDATE feishu_sources SET revision=revision+1 WHERE id=?',(source,))
        from .feishu_knowledge_store import mark_dirty
        mark_dirty(con,source,dates={r[0] for r in con.execute('SELECT created_ms FROM feishu_message_metadata WHERE source=? AND id IN ('+','.join('?' for _ in changed)+')',[source,*changed])})
    con.execute('DELETE FROM feishu_retention_prefixes WHERE task=? AND id IN (SELECT id FROM feishu_message_metadata WHERE source=?)',(task,source))
    return changed


def restoration_plan(con,source,raws,thread=None):
    """Predict changed groups before opening the publication transaction."""
    from .feishu_retention import classify
    existing=rows_for(con,source)
    mapping={r['message_id']:r for r in existing}
    provided=set()
    for raw in raws:
        if not isinstance(raw,dict) or not isinstance(raw.get('message_id'),str):
            raise FeishuError('protocol','飞书消息缺少稳定ID，未推进进度')
        mid=raw['message_id'];provided.add(mid);old=mapping.get(mid)
        if old:
            saved=con.execute('SELECT sender,msg_type FROM feishu_message_metadata WHERE id=?',(old['id'],)).fetchone()
            sender=(raw['sender'] or {}) if 'sender' in raw else json.loads(saved['sender'])
            kind=raw.get('msg_type') or saved['msg_type']
        else:
            sender=raw.get('sender') or {};kind=raw.get('msg_type') or 'unknown'
        try:created=int(raw.get('create_time',old['created_ms'] if old else None))
        except (TypeError,ValueError):raise FeishuError('protocol','消息创建时间无效，未推进进度') from None
        mapping[mid]={**(old or {}),'id':old['id'] if old else mid,'source':source,'message_id':mid,
                      'created_ms':created,'thread_id':(raw['thread_id'] or thread) if 'thread_id' in raw else thread or (old['thread_id'] if old else None),
                      'author_type':classify(kind,sender),'legacy_protected':old['legacy_protected'] if old else 0}
    omitted=omitted_ids(list(mapping.values()))
    return [r['message_id'] for r in existing if r['state']=='omitted' and r['id'] not in omitted and r['message_id'] not in provided]


def discard_hidden(con,source,changed):
    """Purge policy-discarded body copies without reviving old qualifications."""
    from .archive_codec import snapshot
    from .feishu_retention import classify,retained,RULE_VERSION
    from .feishu_knowledge_store import dumps
    decisions={r['message_id']:dict(r) for r in con.execute(
        'SELECT f.message_id,r.* FROM feishu_message_metadata f JOIN feishu_retention r ON r.id=f.id WHERE f.source=?',(source,))
        if r['id'] in changed and not r['legacy_protected'] and r['author_type']=='app'}
    if not decisions:return
    for day in con.execute("""SELECT d.* FROM feishu_days d JOIN feishu_sources s ON s.id=d.source
            WHERE d.source=? AND d.generation<>s.generation""",(source,)).fetchall():
        payload=json.loads(day['payload']);adjusted=False
        for message in payload['messages']:
            meta=message['feishu'];decision=decisions.get(meta['message_id'])
            if decision is None or classify(meta.get('msg_type'),meta.get('sender'))!='app':continue
            before=message['text'];text='' if decision['state']=='omitted' else retained(before,'app')
            if text==before:continue
            adjusted=True;message['text']=text
            old=meta.get('retention',{});length=old.get('original_chars',len(before))
            state='omitted' if decision['state']=='omitted' else 'truncated' if length is not None and length>len(text) else 'full'
            meta['author_type']='app';meta['retention']={'state':state,'legacy_protected':False,
                'original_chars':length,'retained_chars':len(text),'rule_version':RULE_VERSION}
            meta['version']=digest(['retention-v1-snapshot',meta['version'],text,state])
        if adjusted:
            payload['omitted_messages']=sum(m['feishu'].get('retention',{}).get('state')=='omitted' for m in payload['messages'])
            version=day['version']+1
            con.execute('UPDATE feishu_days SET payload=?,version=?,fingerprint=? WHERE id=?',
                (snapshot(con,dumps(payload)),version,digest([[m['feishu']['message_id'],m['feishu']['version']] for m in payload['messages']]),day['id']))
            con.execute("INSERT OR REPLACE INTO feishu_retention_changes VALUES('day',?,?,?)",(day['id'],str(day['version']),str(version)))
        con.execute('DELETE FROM feishu_knowledge_fts WHERE key=?',(day['id'],))
