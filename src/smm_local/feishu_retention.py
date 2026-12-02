"""Deterministic local retention, independent of names, models and transport."""
import json
import re
from itertools import groupby
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

RULE_VERSION = 1
MAX_CHARACTERS = 300

SCHEMA = """
CREATE TABLE IF NOT EXISTS feishu_retention (
 id INTEGER PRIMARY KEY REFERENCES messages(id), author_type TEXT NOT NULL,
 legacy_protected INTEGER NOT NULL, state TEXT NOT NULL, original_chars INTEGER,
 retained_chars INTEGER NOT NULL, rule_version INTEGER NOT NULL,
 upstream_sha256 TEXT, coverage TEXT NOT NULL, identity_state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feishu_retention_prefixes (
 task TEXT NOT NULL,id INTEGER NOT NULL REFERENCES messages(id),text TEXT NOT NULL,
 PRIMARY KEY(task,id));
CREATE TABLE IF NOT EXISTS feishu_retention_changes (
 kind TEXT NOT NULL,identity TEXT NOT NULL,old_version TEXT NOT NULL,new_version TEXT NOT NULL,
 PRIMARY KEY(kind,identity,old_version));
CREATE TABLE IF NOT EXISTS feishu_retention_gc(task TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS feishu_retention_order ON feishu_message_metadata(source,created_ms,message_id);
"""


def classify(kind, sender):
    if kind == 'system':
        return 'system'
    if not isinstance(sender, dict) or not isinstance(sender.get('id') or sender.get('sender_id'),str) or not (sender.get('id') or sender.get('sender_id')).strip():
        return 'unknown'
    declared = sender.get('sender_type')
    # An explicitly conflicting identity is never used to delete content.
    if declared == 'user' and sender.get('id_type') == 'app_id':
        return 'unknown'
    return declared if isinstance(declared,str) and declared in {'user', 'app'} else 'unknown'


def initialize(con):
    con.executescript(SCHEMA)
    from .archive_codec import initialize as initialize_versions
    initialize_versions(con,{'messages':['text'],'conversations':['search_text'],
        'feishu_message_metadata':['raw'],'feishu_days':['payload'],
        'feishu_resources':['payload'],'feishu_capture_pages':['request','response']})
    # Every already-present identity lacking a retention record is legacy.
    # Normal ingestion creates message and retention records in one transaction.
    con.execute('BEGIN IMMEDIATE')
    rows = con.execute('''SELECT f.id,f.msg_type,f.sender,m.text FROM feishu_message_metadata f
        JOIN messages m ON m.id=f.id LEFT JOIN feishu_retention r ON r.id=f.id WHERE r.id IS NULL''').fetchall()
    for row in rows:
        try:
            sender = json.loads(row['sender'])
        except (ValueError, TypeError):
            sender = {}
        author = classify(row['msg_type'], sender)
        coverage = 'text' if row['msg_type'] == 'text' else 'readable_text_nodes' if row['msg_type'] == 'post' else 'not_processed'
        con.execute('INSERT OR IGNORE INTO feishu_retention VALUES(?,?,1,\'full\',?,?,0,NULL,?,\'legacy_capture\')',
                    (row['id'], author, len(row['text']) if coverage in {'text','readable_text_nodes'} else None, len(row['text']), coverage))


def retained(text, author, *, protected=False):
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    if author == 'app' and not protected:
        return normalized[:MAX_CHARACTERS]
    return normalized


def pruned_raw(raw, text, links, *, state, original_chars):
    """A labelled retained representation, never a hidden full upstream response."""
    keys = ('message_id', 'chat_id', 'msg_type', 'create_time', 'update_time',
            'root_id', 'parent_id', 'thread_id', 'deleted', 'updated')
    value = {k: raw[k] for k in keys if k in raw}
    sender = raw.get('sender') or {}
    value['sender'] = {k: sender[k] for k in ('id', 'sender_id', 'id_type', 'sender_type') if k in sender}
    value['body'] = {'content': json.dumps({'text': text}, ensure_ascii=False)}
    # Discovery happened before clipping. Store identities, not arbitrary query strings.
    locators = []
    for item in links:
        kind, token = item[:2]
        path_kind = 'base' if kind=='bitable' else kind.removeprefix('unsupported:')
        urls = item[2] if len(item)>2 else [f'https://feishu.cn/{path_kind}/{token}']
        allowed = {'sheets':{'sheet','range'},'bitable':{'table','view','record'},'docx':{'block_id'},'wiki':set()}.get(kind,set())
        for url in urls:
            parsed = urlsplit(url)
            pairs = [(key,val) for key,val in parse_qsl(parsed.query) if key in allowed
                     and re.fullmatch(r'[A-Za-z0-9_!:.\-]{1,128}',val)]
            fragment = parsed.fragment if re.fullmatch(r'[A-Za-z0-9_\-]{1,128}',parsed.fragment or '') else ''
            locators.append(urlunsplit(('https',parsed.netloc or 'feishu.cn',f'/{path_kind}/{token}',urlencode(pairs),fragment)))
    value['resource_locators'] = sorted(set(locators))
    value['smm_retention'] = {'rule_version': RULE_VERSION, 'state': state,
                              'original_chars': original_chars, 'retained_chars': len(text)}
    return value


def metadata(con, message_id):
    row = con.execute('SELECT * FROM feishu_retention WHERE id=?', (message_id,)).fetchone()
    if not row:
        return {}
    return {'author_type': row['author_type'], 'retention': {
        'state': row['state'], 'legacy_protected': bool(row['legacy_protected']),
        'original_chars': row['original_chars'], 'retained_chars': row['retained_chars'],
        'rule_version': row['rule_version']}, 'text_coverage': row['coverage'],
        'identity_state': row['identity_state']}


def group_key(row):
    return (row['source'], (row['created_ms']+8*60*60*1000)//(24*60*60*1000), row['thread_id'] or '')


def omitted_ids(rows, *, apply_legacy=False):
    """Run lengths include protected/omitted identities, never page boundaries."""
    groups = {}
    for row in rows:
        groups.setdefault(group_key(row), []).append(row)
    result = set()
    for group in groups.values():
        ordered = sorted(group,key=lambda row:(row['created_ms'],row['message_id']))
        for is_app, run in groupby(ordered,lambda row:row['author_type']=='app'):
            run = list(run)
            if is_app and len(run)>=5:
                result.update(row['id'] for row in run[1:-1] if apply_legacy or not row['legacy_protected'])
    return result


def apply_archive(db,*,cancelled=lambda:False):
    """Apply the confirmed historical policy only to a disposable candidate.

    No upstream client is constructed. Hidden old daily generations are also
    sanitized; resource payloads/qualifications remain independent and intact.
    """
    from .archive_protocol import digest
    from .archive_codec import intern,snapshot,collect
    from .feishu_cli import FeishuError
    from .feishu_materials import target_details
    from .feishu_knowledge_store import dumps,index
    from .feishu_segments import publish_current
    def check():
        if cancelled():raise FeishuError('stopped','历史整理已停止，未发布候选')
    count={'truncated_messages':0,'omitted_messages':0,'changed_messages':0,'changed_days':0}
    with db.connect() as con:
        con.execute('BEGIN IMMEDIATE')
        rows=[dict(r) for r in con.execute('''SELECT f.*,m.text,r.author_type,r.legacy_protected,
            r.state,r.original_chars,r.upstream_sha256,r.coverage FROM feishu_message_metadata f
            JOIN messages m ON m.id=f.id JOIN feishu_retention r ON r.id=f.id''')]
        omitted=omitted_ids(rows,apply_legacy=True)
        for row in rows:
            check()
            if row['author_type']!='app':continue
            text='' if row['id'] in omitted else retained(row['text'],'app')
            if row['state']=='omitted' and row['id'] not in omitted and not text and row['original_chars']:
                raise FeishuError('retention_missing','已有省略消息的分组需要补取正文；离线整理不会回源，请明确更新后重新预览')
            state='omitted' if row['id'] in omitted else 'truncated' if row['original_chars'] is not None and row['original_chars']>len(text) else 'full'
            raw=json.loads(row['raw'])
            links=[(kind,token,urls) for (kind,token),urls in target_details(raw).items()]
            raw=pruned_raw(raw,text,links,state=state,original_chars=row['original_chars'])
            changed=text!=row['text'] or state!=row['state']
            version=digest(['retention-v1',row['upstream_sha256'] or digest(row['raw']),text,state]) if changed else row['version']
            con.execute('UPDATE messages SET text=? WHERE id=?',(intern(con,text,force=bool(text)),row['id']))
            con.execute('UPDATE feishu_message_metadata SET raw=?,version=? WHERE id=?',(snapshot(con,dumps(raw)),version,row['id']))
            con.execute('UPDATE feishu_retention SET legacy_protected=0,state=?,retained_chars=?,rule_version=? WHERE id=?',
                        (state,len(text),RULE_VERSION,row['id']))
            if changed:
                count['changed_messages']+=1
                con.execute("INSERT OR REPLACE INTO feishu_retention_changes VALUES('message',?,?,?)",(str(row['id']),row['version'],version))
            count['truncated_messages']+=state=='truncated';count['omitted_messages']+=state=='omitted'
        # Keep every existing association identity, generation and historical
        # flag; sanitize only its URL descriptor, never re-enable a source.
        for link in con.execute('SELECT rowid AS rid,* FROM feishu_resource_links').fetchall():
            check()
            row=next((r for r in rows if r['source']==link['source'] and r['message_id']==link['message_id']),None)
            if not row or row['author_type']!='app':continue
            safe=pruned_raw({},'',[(link['target_type'],link['target_token'],json.loads(link['locators']))],state='omitted',original_chars=None)
            con.execute('UPDATE feishu_resource_links SET locators=? WHERE rowid=?',(dumps(safe['resource_locators']),link['rid']))
        for source in con.execute('SELECT * FROM feishu_sources').fetchall():
            check()
            affected=any(r['source']==source['id'] and r['author_type']=='app' for r in rows)
            if not affected:continue
            con.execute('UPDATE feishu_sources SET revision=revision+1 WHERE id=?',(source['id'],))
            if source['active'] and source['visible']:
                db._reindex(con,source['conversation_id'])
                publish_current(con,db,source['id'])
            else:
                text='\n'.join(r[0] for r in con.execute('SELECT text FROM messages WHERE conversation_id=? ORDER BY position,id',(source['conversation_id'],)))
                con.execute('UPDATE conversations SET search_text=? WHERE id=?',(intern(con,text),source['conversation_id']))
                con.execute('DELETE FROM conversation_fts WHERE rowid=?',(source['conversation_id'],))
        # Old/hidden immutable day generations must not keep full bot copies.
        for day in con.execute('SELECT d.*,s.active,s.visible,s.generation AS live_generation FROM feishu_days d JOIN feishu_sources s ON s.id=d.source').fetchall():
            check();payload=json.loads(day['payload']);messages=payload['messages']
            daily=[]
            for n,m in enumerate(messages):
                f=m['feishu'];daily.append({'id':n,'source':day['source'],'created_ms':f['create_time_ms'],'thread_id':f.get('thread_id'),
                    'message_id':f['message_id'],'author_type':classify(f.get('msg_type'),f.get('sender')),'legacy_protected':0})
            omit=omitted_ids(daily,apply_legacy=True);changed=False
            for n,m in enumerate(messages):
                if daily[n]['author_type']!='app':continue
                before=m['text'];text='' if n in omit else retained(before,'app')
                f=m['feishu'];r=f.get('retention',{});length=r.get('original_chars',len(before))
                state='omitted' if n in omit else 'truncated' if length is not None and length>len(text) else 'full'
                m['text']=text;f['author_type']='app';f['retention']={'state':state,'legacy_protected':False,
                    'original_chars':length,'retained_chars':len(text),'rule_version':RULE_VERSION}
                if text!=before:
                    changed=True;f['version']=digest(['retention-v1-snapshot',f['version'],text,state])
            payload['omitted_messages']=sum(m['feishu'].get('retention',{}).get('state')=='omitted' for m in messages)
            version=day['version']+int(changed)
            con.execute('UPDATE feishu_days SET payload=?,version=?,fingerprint=? WHERE id=?',
                        (snapshot(con,dumps(payload)),version,digest([[m['feishu']['message_id'],m['feishu']['version']] for m in messages]),day['id']))
            if changed:
                count['changed_days']+=1
                con.execute("INSERT OR REPLACE INTO feishu_retention_changes VALUES('day',?,?,?)",(day['id'],str(day['version']),str(version)))
            if day['active'] and day['visible'] and day['generation']==day['live_generation']:
                index(con,day['id'],'day','\n'.join(m['text'] for m in messages))
            else:con.execute('DELETE FROM feishu_knowledge_fts WHERE key=?',(day['id'],))
        con.execute('DELETE FROM feishu_retention_prefixes');con.execute('DELETE FROM feishu_retention_gc')
        # FTS deletion markers alone leave obsolete terms in shadow segments.
        # Rebuild from retained content before VACUUM, including mixed rows.
        for name in ('conversation_fts','feishu_knowledge_fts'):
            con.execute(f'INSERT INTO {name}({name}) VALUES(\'rebuild\')')
        collect(con)
    return count
