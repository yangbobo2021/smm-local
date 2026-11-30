"""Standalone G11 child. Bootstrap the selected source BEFORE product imports.

This driver is shared by an actual historical runtime and a current runtime;
the parent never constructs an old database with a current Archive.
"""
from __future__ import annotations
import argparse
import atexit
import base64
import hashlib
import inspect
import json
import os
from pathlib import Path
import socket
import sqlite3
import sys
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4


def sha(raw): return hashlib.sha256(raw).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--product-root', type=Path, required=True)
    ap.add_argument('--state', type=Path, required=True)
    ap.add_argument('--receipt', type=Path, required=True)
    ap.add_argument('--generation', choices=['006', '007'], required=True)
    ap.add_argument('--operation', choices=['serve', 'seed', 'verify', 'fault',
        'prepare-restore', 'restored', 'rebuild', 'fence-check', 'failure-state',
        'recover-explicit', 'entries-verify'], required=True)
    ap.add_argument('--owner', choices=['local', 'hub'], default='local')
    ap.add_argument('--base-url', required=True)
    args = ap.parse_args()
    root = args.product_root.resolve(); state = args.state.resolve()
    sys.path.insert(0, str(root / 'src'))
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    trace = {'operation': args.operation, 'generation': args.generation,
        'owner': args.owner, 'pid': os.getpid(), 'argv': sys.orig_argv,
        'cwd': str(Path.cwd()), 'product_root': str(root), 'sys_path': list(sys.path),
        'utf8_mode': sys.flags.utf8_mode, 'stdout_encoding': sys.stdout.encoding,
        'driver_sha256': sha(Path(__file__).read_bytes()), 'events': []}
    import psutil
    trace['created'] = psutil.Process().create_time()

    def event(kind, **value): trace['events'].append({'kind': kind, **value})

    def save():
        modules = {}
        for name, module in list(sys.modules.items()):
            if name == 'smm_local' or name == 'smm_hub' or name.startswith(('smm_local.', 'smm_hub.')):
                path = getattr(module, '__file__', None)
                if path:
                    path = Path(path).resolve()
                    modules[name] = {'file': str(path), 'sha256': sha(path.read_bytes())}
                    assert path.is_relative_to(root / 'src'), (name, path, root)
        trace['modules'] = modules
        args.receipt.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    atexit.register(save)
    local_path = state / 'local/archive.sqlite3'
    hub_path = state / 'hub/smm-hub.sqlite3'
    token_file = state / 'hub/hub-token'
    oracle_path = state / 'legacy-oracle.json'
    oracle = json.loads(oracle_path.read_text(encoding='utf-8')) if oracle_path.exists() else None
    guarded = oracle is not None and args.operation != 'seed'
    if guarded:
        protected = {os.path.normcase(os.path.abspath(p)) for p in oracle['external_inputs']}
        def audit(kind, values):
            if kind == 'open' and isinstance(values[0], (str, bytes)):
                path = os.path.normcase(os.path.abspath(os.fsdecode(values[0])))
                if path in protected:
                    event('denied-source-read', path=path)
                    raise PermissionError('G11 external source guard')
            if kind == 'import' and str(values[0]).startswith('smm_local.document_formats'):
                event('denied-processor-import', module=values[0])
                raise AssertionError('legacy query/upgrade must not import a processor')
            if kind == 'subprocess.Popen':
                event('denied-subprocess', argv=str(values[1]))
                raise AssertionError('legacy initialization/read must not launch processing')
            if kind == 'socket.connect':
                address = values[1]
                if isinstance(address, tuple) and address[0] not in {'127.0.0.1', 'localhost', '::1'}:
                    event('denied-network', address=address)
                    raise PermissionError('G11 network guard')
        sys.addaudithook(audit)
        try: open(oracle['external_inputs'][0], 'rb')
        except PermissionError as error: assert str(error) == 'G11 external source guard'
        else: raise AssertionError('source guard self-test did not reject')
        try:
            with socket.socket() as probe: probe.connect(('203.0.113.1', 9))
        except PermissionError: pass
        else: raise AssertionError('network guard self-test did not reject')
        try: __import__('smm_local.document_formats')
        except AssertionError as error: assert 'must not import a processor' in str(error)
        else: raise AssertionError('processor guard self-test did not reject')
        import subprocess
        try: subprocess.run([sys.executable, '-c', 'pass'])
        except AssertionError as error: assert 'must not launch processing' in str(error)
        else: raise AssertionError('subprocess guard self-test did not reject')
        baseline_guard_events = len(trace['events'])
    else: baseline_guard_events = 0
    trace['guard_selftest_event_count'] = baseline_guard_events

    # Fault is real SQLite authorization, not a fabricated parser/migration error.
    if args.operation == 'fault':
        selected = (local_path if args.owner == 'local' else hub_path).resolve()
        connect = sqlite3.connect
        def hooked(database, *positional, **keywords):
            con = connect(database, *positional, **keywords)
            if Path(database).resolve() == selected:
                con.set_trace_callback(lambda sql: event('sqlite-trace', sql=sql))
                def authorize(action, arg1, arg2, database_name, trigger):
                    if action == sqlite3.SQLITE_CREATE_TABLE and arg1 == 'document_processing_attempts':
                        frames = inspect.stack()
                        callers = [{'file': f.filename, 'line': f.lineno,
                            'sha256': sha(Path(f.filename).read_bytes())}
                            for f in frames if Path(f.filename).name == 'document_snapshots.py']
                        event('sqlite-deny', action=action, table=arg1,
                            database=database_name, callers=callers)
                        return sqlite3.SQLITE_DENY
                    return sqlite3.SQLITE_OK
                con.set_authorizer(authorize)
            return con
        sqlite3.connect = hooked

    from smm_local.core import Archive
    from smm_local.documents import Documents
    from smm_local import federation, references
    original_request = federation._request
    def observed_request(config, route, payload=None):
        event('federation-request', route=route, payload=payload)
        if guarded:
            assert route in {'/info','/documents/search','/documents/read','/search','/read','/query-scope'}, route
        value = original_request(config, route, payload)
        event('federation-response', route=route, response=value)
        return value
    federation._request = observed_request

    def connect_db(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        return Archive(path)

    def call(route, body=None, *, bad=False):
        request = Request(args.base_url + '/v1' + route,
            data=json.dumps(body, ensure_ascii=False).encode() if body is not None else None,
            headers={'Authorization': 'Bearer ' + token_file.read_text(encoding='utf-8'), 'Content-Type': 'application/json'})
        try:
            with urlopen(request, timeout=10) as response:
                status = response.status; raw = response.read()
        except HTTPError as error: status = error.code; raw = error.read()
        try: response = json.loads(raw)
        except ValueError: response = {'bytes': len(raw), 'sha256': sha(raw)}
        event('http', route=route, request=body, status=status, response=response)
        if bad: assert 400 <= status < 500, (route, status, response)
        else: assert status == 200, (route, status, response)
        return response

    def context():
        info = call('/info')
        return {k: info[k] for k in ('hub_id', 'document_epoch')}

    def semantic(db):
        with db.connect() as con:
            names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
                if not r[0].startswith('sqlite_') and '_fts' not in r[0]]
            data = {}
            for name in sorted(names):
                columns = [r['name'] for r in con.execute('PRAGMA table_info("' + name + '")')]
                rows = [dict(r) for r in con.execute('SELECT * FROM "' + name + '"')]
                data[name] = {'columns': columns, 'rows': sorted(rows, key=lambda v: json.dumps(v, sort_keys=True))}
            return data

    def assert_semantic(db, before):
        now = semantic(db)
        for name, old in before.items():
            assert name in now and all(k in now[name]['columns'] for k in old['columns'])
            rows = [{k: row[k] for k in old['columns']} for row in now[name]['rows']]
            if name in {'settings','schema_migrations'}:
                # New defaults/schema markers are permitted; old keys/values
                # and old migration identities must be preserved exactly.
                for row in old['rows']:assert row in rows, (name,row)
                if name=='settings':
                    old_keys={r['key'] for r in old['rows']}
                    assert {r['key'] for r in rows}-old_keys <= {'archive:identity'}
            else:
                assert sorted(rows, key=lambda v: json.dumps(v, sort_keys=True)) == old['rows'], name
        event('semantic-comparison', before=before, after=now)

    def guards():
        return {p.relative_to(state).as_posix(): {'sha256': sha(p.read_bytes()),
            'bytes_base64': base64.b64encode(p.read_bytes()).decode()}
            for p in sorted(state.rglob('*guard.json')) if p.is_file()}

    def assert_text(value, expected):
        # Preserve the actual pair before any assertion, including failed seed
        # probes. Federated search/read may select different internal archives.
        event('document-reference-observation',hit=expected['hit'],read=value,
            expected_text=expected['text'],expected_raw_sha256=expected['raw_sha256'])
        text = expected['text']; assert value['text'] == text
        assert value['id'] == expected['read']['id']
        if 'origin' in expected['hit']:
            assert value['origin'] == expected['hit']['origin']
        else:
            assert value['id'] == expected['hit']['id']
        assert value['version'] == expected['hit']['version']
        assert value['sha256'] == expected['raw_sha256']
        if 'text_sha256' in value:
            assert value['text_sha256'] == sha(text.encode())
        else:
            assert not (root/'src/smm_local/document_snapshots.py').exists()
            assert 'text_sha256' not in expected['read']
        assert (value['start'], value['end'], value['start_line'], value['end_line']) == (
            0, len(text), 1, 1 + text.count('\n', 0, len(text)-1))
        for key in ('origin', 'source_ids'):
            if key in expected['read']: assert value[key] == expected['read'][key]

    if args.operation!='serve':
        good={'text':'Probe\nΩ','id':'probe-id','version':1,'sha256':sha(b'Probe\r\n\xce\xa9'),
            'text_sha256':sha('Probe\nΩ'.encode()),'start':0,'end':7,'start_line':1,'end_line':2,
            'source_ids':['probe-source']}
        expected={'hit':good,'read':good,'text':good['text'],'raw_sha256':good['sha256']}
        assert_text(good,expected);rejected=[]
        for field,bad in [('text','Wrong\nΩ'),('id','wrong-id'),('version',2),('sha256','0'*64),
            ('text_sha256','0'*64),('start',1),('end',6),('start_line',2),('source_ids',['wrong-source'])]:
            try:assert_text({**good,field:bad},expected)
            except AssertionError:rejected.append(field)
            else:raise AssertionError('legacy assertion observer accepted wrong '+field)
        event('assertor-selfcheck',good=good,rejected_fields=rejected)

    if args.operation == 'serve':
        import uvicorn
        from smm_hub.hub import create_hub
        db = connect_db(hub_path)
        app = create_hub(db, token_file.read_text(encoding='utf-8'))
        event('server-initialized', database=str(hub_path));save()
        uvicorn.run(app, host='127.0.0.1', port=int(args.base_url.rsplit(':', 1)[1]), log_level='warning')
        return

    if args.operation == 'fault':
        try:
            db = connect_db(local_path if args.owner == 'local' else hub_path)
            if args.owner == 'local': Documents(db)
            else:
                from smm_hub.documents import HubDocuments
                HubDocuments(db)
        except sqlite3.DatabaseError as error:
            event('actual-sqlite-error', type=type(error).__name__, message=str(error))
            save();raise
        raise AssertionError('real SQLite fault did not fire')

    db = connect_db(local_path)
    if args.operation == 'seed':
        inputs = state / 'external';inputs.mkdir()
        codex = inputs / 'codex';codex.mkdir();claude = inputs / 'claude';claude.mkdir()
        db.set_settings(codex_root=str(codex), claude_root=str(claude))
        events = [{'type': 'session_meta', 'payload': {'id': 'legacy-codex', 'cwd': str(inputs/'CodeProject')}},
            {'type': 'response_item', 'payload': {'type': 'message', 'id': 'legacy-codex-message',
                'role': 'user', 'content': [{'type': 'input_text', 'text': 'legacydialogue Codex 中文 😀'}]}}]
        (codex/'session.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in events), encoding='utf-8')
        (claude/'session.jsonl').write_text(json.dumps({'type': 'user', 'uuid': 'legacy-claude-message',
            'sessionId': 'legacy-claude', 'cwd': str(inputs/'ClaudeProject'),
            'message': {'role': 'user', 'content': 'legacydialogue Claude 中文 Ω'}})+'\n', encoding='utf-8')
        db.sync_codex(codex);db.sync_claude(claude)
        conversation_hits = federation.search_archive(db, 'legacydialogue', local=True, limit=50)['results']
        assert len(conversation_hits) == 2
        conversation_reads = [{'hit': h, 'read': federation.read_archive(db, reference=h['reference'])}
            for h in conversation_hits]
        event('pre-configuration-conversation-observations',records=conversation_reads)
        assert {x['read']['messages'][0]['text'] for x in conversation_reads} == {
            'legacydialogue Codex 中文 😀', 'legacydialogue Claude 中文 Ω'}
        assert federation.configure_hub(db, args.base_url, 'legacy-' + args.generation, str(token_file))['connected']
        federation.choose_upload(db, 'only', [h['project_id'] for h in conversation_hits])
        federation.push_pending(db)
        with connect_db(hub_path).connect() as con:
            assert {r[0] for r in con.execute('SELECT text FROM messages')} == {
                'legacydialogue Codex 中文 😀','legacydialogue Claude 中文 Ω'}
        projects = [db.create_project('legacy ordinary'), db.ensure_global_project()]
        documents = Documents(db);local_records = []
        for index, (name, raw) in enumerate([
            ('ordinary.txt', '\ufefflegacyordinary 第一行😀\r\nSecond Ω\rThird'.encode()),
            ('global.md', b'\xef\xbb\xbflegacyglobal Header\r\n\r\nBody unicode \xce\xa9\r')]):
            path=inputs/name;path.write_bytes(raw)
            source=documents.add(str(path), project_ids=[projects[index]['id']]);documents.refresh(source['id'])
            query='legacyordinary' if index==0 else 'legacyglobal'
            hit,=documents.search(query, scope='project', project_id=projects[index]['id'])['results']
            text=raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
            read=documents.read(hit['reference'], start=0, end=len(text))
            rec={'hit':hit,'read':read,'text':text,'raw_base64':base64.b64encode(raw).decode(),
                'raw_sha256':sha(raw),'source':source,'project':projects[index],'query':query}
            assert_text(read,rec);local_records.append(rec)
        pending_path=inputs/'pending.txt';pending_path.write_text('pendingmustnotbecaptured', encoding='utf-8')
        pending=documents.add(str(pending_path), project_ids=[projects[0]['id']])
        hub_records=[];combined=[];hub_conversations=[]
        if args.generation=='007':
            from smm_local.document_sync import DocumentSync
            sync=DocumentSync(db)
            for index, project in enumerate(projects):
                status=sync.status();choice=next(p for p in status['projects'] if p['project_id']==project['id'])
                sync.choose(choice['project_key'], index==0, status['hub_id'], choice['generation'])
            sync.sync()
            ctx=context();p=call('/projects',{**ctx,'name':'legacy hub own','kind':'ordinary'})
            raw=b'\xef\xbb\xbflegacyhub Own original\r\nSecond \xce\xa9\r'
            call('/documents/library',{**ctx,'project_id':p['id'],'project_key':p['source_key'],
                'name':'legacyhub.txt','content_base64':base64.b64encode(raw).decode(),'submission_id':uuid4().hex})
            for query in ('legacyordinary','legacyhub'):
                hit,=call('/documents/search',{**ctx,'query':query,'limit':50})['results']
                original=local_records[0] if query=='legacyordinary' else {'text':raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n'),'raw_sha256':sha(raw)}
                value=call('/documents/read',{**ctx,'reference':hit['reference'],'start':0,'end':len(original['text'])})
                rec={**original,'hit':hit,'read':value,'context':ctx,'query':query};assert_text(value,rec);hub_records.append(rec)
            assert not call('/documents/search',{**ctx,'query':'legacyglobal','limit':50})['results']
            from smm_local.document_search import search,read
            for query in ('legacyordinary','legacyhub'):
                response=search(db,query,limit=50)
                for hit in response['results']:
                    value=read(db,hit['reference'],start=0,end=hit['text_length'])
                    original=next(r for r in hub_records if r['query']==query)
                    rec={**original,'hit':hit,'read':value};assert_text(value,rec);combined.append(rec)
            # Real historical Vibe ingestion; data source is synthetic, not SQL.
            from smm_hub.vibeinsight import VibeInsightSync
            remote=connect_db(hub_path)
            row={'id':'event-0001','user_id':'owner','platform_code':'codex','session_id':'legacy-vibe',
                'trace_id':'legacy-vibe-trace','event_type':'trace.started','message':'legacyvibe retained 中文',
                'project':'git.example/legacy/vibe','event_timestamp':'2026-09-14T00:01:00',
                'created_at':'2026-09-14T00:01:00'}
            class Source:
                def upper(self):return (row['created_at'],row['id'])
                def projects(self,through=None):return [row['project']]
                def page(self,project,after,through,limit):
                    pos=(row['created_at'],row['id'])
                    return [row] if project==row['project'] and (after is None or pos>after) and pos<=through else []
            VibeInsightSync(remote,'fixture',batch_size=2).run(Source())
            for query in ('legacydialogue','legacyvibe'):
                for hit in call('/search',{'query':query,'limit':50})['results']:
                    value=call('/read',{'hub_id':ctx['hub_id'],'reference':hit['reference']})
                    hub_conversations.append({'hit':hit,'read':value})
            assert any(x['hit']['source']=='vibeinsight' for x in hub_conversations)
            assert len(hub_conversations)==3 and {m['text'] for x in hub_conversations
                for m in x['read']['messages']} == {'legacydialogue Codex 中文 😀',
                    'legacydialogue Claude 中文 Ω','legacyvibe retained 中文'}
        db.set_settings(sync_paused=True);db.set_source_enabled('codex',False);db.set_source_enabled('claude-code',True)
        # Device attribution is intentionally attached at read time. Freeze
        # the old references under the FINAL old-runtime configuration, while
        # retaining the earlier unconfigured observations above.
        conversation_reads=[]
        for hit in conversation_hits:
            value=federation.read_archive(db,reference=hit['reference'])
            event('final-configuration-conversation-observation',hit=hit,read=value)
            conversation_reads.append({'hit':hit,'read':value})
        assert {m['text'] for x in conversation_reads for m in x['read']['messages']} == {
            'legacydialogue Codex 中文 😀','legacydialogue Claude 中文 Ω'}
        external=[str(p) for p in sorted(inputs.rglob('*')) if p.is_file()]
        before={'local':semantic(db),'hub':semantic(connect_db(hub_path))}
        assert 'document_captures' not in before['local'] and 'document_processing_attempts' not in before['local']
        oracle={'generation':args.generation,'projects':projects,'local_records':local_records,
            'hub_records':hub_records,'combined':combined,'conversations':conversation_reads,
            'hub_conversations':hub_conversations,'pending':pending,'external_inputs':external,
            'semantic':before,'guards':guards(),'config':federation.hub_config(db)}
        oracle_path.write_text(json.dumps(oracle,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
        event('old-runtime-seeded',oracle=oracle)
        return

    if args.operation=='prepare-restore':
        if args.owner=='hub':
            from smm_hub.hub_admin import Hub
            result=Hub(state/'hub').prepare_restore()
        else:
            from smm_local.upload import LocalUpload
            config=federation.hub_config(db)
            result=LocalUpload(db,config,config['bound_hub_id']).prepare_restore()
        event('prepare-restore',result=result,guards=guards());return

    if args.operation=='rebuild':
        for path in (local_path,hub_path) if args.generation=='007' else (local_path,):
            archive=connect_db(path)
            with archive.connect() as con:
                con.execute("INSERT INTO document_fts(document_fts) VALUES('rebuild')")
            event('actual-fts-maintenance',database=str(path),sql="INSERT INTO document_fts(document_fts) VALUES('rebuild')")
        return

    if args.operation=='recover-explicit':
        assert args.generation=='007' and args.owner=='hub'
        from smm_hub.documents import HubDocuments
        remote=connect_db(hub_path);hub=HubDocuments(remote)
        before=hub.recovery_status();assert before['conflict']
        upload_guards={p:p.read_bytes() for p in state.rglob('*.upload-guard.json')}
        recovered=hub.recover(before['state'])
        assert recovered['document_epoch']!=before['document_epoch']
        ctx=hub.context()
        own=next(r for r in oracle['hub_records'] if r['query']=='legacyhub')
        sid,=own['read']['source_ids']
        hub.native('refresh',ctx,sid)
        hit,=hub.search({**ctx,'query':'legacyhub','limit':50})['results']
        value=hub.read({**ctx,'reference':hit['reference'],'start':0,'end':len(own['text'])})
        assert value['text']==own['text'] and value['sha256']==own['raw_sha256']
        for item in oracle['hub_records']:
            try:hub.read({**ctx,'reference':item['hit']['reference']})
            except ValueError:pass
            else:raise AssertionError('old Hub ref survived explicit epoch recovery')
        assert not hub.search({**ctx,'query':'legacyordinary','limit':50})['results']
        with remote.connect() as con:
            controls=[dict(r) for r in con.execute('SELECT * FROM hub_document_controls')]
        assert controls and all(not r['enabled'] and r['blocked_generation']>=r['generation'] for r in controls)
        assert all(p.read_bytes()==raw for p,raw in upload_guards.items())
        assert not [e for e in trace['events'][baseline_guard_events:] if e['kind'].startswith('denied-')]
        event('explicit-status-bound-recovery',before=before,result=recovered,
            new_hit=hit,new_read=value,controls=controls)
        return

    restored=args.operation in {'restored','fence-check'}
    assert_semantic(db,oracle['semantic']['local'])
    remote=connect_db(hub_path);assert_semantic(remote,oracle['semantic']['hub'])
    if not restored:
        current_guards=guards()
        added=set(current_guards)-set(oracle['guards'])
        event('guard-comparison',before=oracle['guards'],after=current_guards,added=sorted(added))
        for name,value in oracle['guards'].items():assert current_guards.get(name)==value,name
        allowed = {'hub/smm-hub.sqlite3.documents-guard.json'} if args.generation=='006' else set()
        if args.generation=='006' and args.operation=='entries-verify':
            # The real Local Web factory constructs its document snapshot
            # guard, unlike the old core-only verify path. All historical
            # guards above must still be byte-identical; no arbitrary guard
            # addition or old do-not-restore change is permitted.
            allowed.add('local/archive.sqlite3.documents-guard.json')
        assert added <= allowed
    assert federation.hub_config(db)==oracle['config']
    for item in oracle['conversations']:
        value=federation.read_archive(db,reference=item['hit']['reference'])
        event('old-conversation-read-before-assertion',expected=item['read'],response=value)
        assert value['id']==item['read']['id'] and value['messages']==item['read']['messages']
        event('old-conversation-read',response=value)
    documents=Documents(db)
    for item in oracle['local_records']:
        value=documents.read(item['hit']['reference'],start=0,end=len(item['text']))
        assert_text(value,item);event('old-local-reference-read',response=value)
        hit,=documents.search(item['query'],scope='project',project_id=item['project']['id'])['results']
        assert hit['id']==item['hit']['id'] and hit['sha256']==item['raw_sha256']
        assert hit['version']==item['hit']['version']
        start=item['text'].index('Ω');end=start+1
        part=documents.read(item['hit']['reference'],start=start,end=end)
        assert part['text']=='Ω' and part['start_line']==1+item['text'].count('\n',0,start)
        if (root/'src/smm_local/document_snapshots.py').exists():
            info=documents.read(item['hit']['reference'],view='original-info')
            assert info['available'] is False and info['reason']=='legacy_original_not_captured'
            try:documents.read(item['hit']['reference'],_raw=True)
            except ValueError as error:assert 'legacy_original_not_captured' in str(error)
            else:raise AssertionError('legacy raw was invented')
            event('legacy-original-info',response=info)
    source=next(s for s in documents.sources() if s['id']==oracle['pending']['id'])
    assert source['status']=='pending' and not documents.files(source['id'])
    assert db.get_settings()['sync_paused'] is True and db.configured_sources()['codex']['enabled'] is False
    if args.generation=='007' and args.operation=='failure-state':
        from smm_hub.documents import HubDocuments
        hub=HubDocuments(remote)
        for item in oracle['hub_records']:
            value=hub.read({**hub.context(),'reference':item['hit']['reference'],
                'start':0,'end':len(item['text'])})
            assert_text(value,item);event('post-fault-old-hub-reference',response=value)
    if args.generation=='007' and not restored and args.operation!='failure-state':
        ctx=context();assert ctx==oracle['hub_records'][0]['context']
        for item in oracle['hub_records']:
            hit,=call('/documents/search',{**ctx,'query':item['query'],'limit':50})['results']
            assert hit['id']==item['hit']['id'] and hit['origin']==item['hit']['origin']
            value=call('/documents/read',{**ctx,'reference':item['hit']['reference'],'start':0,'end':len(item['text'])});assert_text(value,item)
            if (root/'src/smm_local/document_snapshots.py').exists():
                info=call('/documents/read',{**ctx,'reference':item['hit']['reference'],'view':'original-info'})
                assert info['available'] is False and info['reason']=='legacy_original_not_captured'
                missing=call('/documents/original',{**ctx,'reference':item['hit']['reference']},bad=True)
                assert 'legacy_original_not_captured' in json.dumps(missing)
        from smm_local.document_search import read
        for item in oracle['combined']:
            value=read(db,item['hit']['reference'],start=0,end=len(item['text']));assert_text(value,item)
        assert not call('/documents/search',{**ctx,'query':'legacyglobal','limit':50})['results']
        for item in oracle['hub_conversations']:
            value=call('/read',{'hub_id':ctx['hub_id'],'reference':item['hit']['reference']})
            assert value['id']==item['read']['id'] and value['messages']==item['read']['messages']
    if restored:
        if args.owner=='hub':
            from smm_hub.documents import HubDocuments
            hub=HubDocuments(remote);status=hub.recovery_status();assert status['conflict'] is True
            try:hub.read({**hub.context(),'reference':oracle['hub_records'][0]['hit']['reference']})
            except ValueError as error:
                assert '保护' in str(error) and '正文' in str(error)
                event('restored-hub-read-denied',type=type(error).__name__,message=str(error))
            else:raise AssertionError('restored old Hub document ref bypassed guard')
            event('restored-hub-conflict',status=status,guards=guards())
        else:
            from smm_local.upload import LocalUpload
            cfg=federation.hub_config(db);status=LocalUpload(db,cfg,cfg['bound_hub_id']).status()
            assert status['state']=='conflict',status
            event('restored-local-conflict',status=status,guards=guards())
    assert len(trace['events'])>=baseline_guard_events
    assert not [e for e in trace['events'][baseline_guard_events:] if e['kind'].startswith('denied-')],trace['events']
    assert_semantic(db,oracle['semantic']['local']);assert_semantic(remote,oracle['semantic']['hub'])
    assert federation.hub_config(db)==oracle['config']
    if (root/'src/smm_local/document_snapshots.py').exists():
        for archive in (db,remote) if args.generation=='007' else (db,):
            with archive.connect() as con:
                # Some Hub schemas initialize later than the Local query path.
                names={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for table in ('document_captures','document_processing_attempts','document_snapshot_state'):
                    if table in names:assert con.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]==0
    event('verification-complete',restored=restored,guards=guards())


if __name__=='__main__': main()
