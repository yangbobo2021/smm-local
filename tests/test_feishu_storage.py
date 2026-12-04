"""Maintenance is exercised through its real HTTP control/task boundary."""
import json
import time

from fastapi.testclient import TestClient

from smm_local.api import create_app
from smm_local.core import Archive
from smm_local import references
from feishu_fixture import Rig


def legacy_archive(tmp_path):
    db = Archive(tmp_path / 'mixed.sqlite3')
    rig = Rig(db, tmp_path / 'cli')
    rig.configure()
    # This is a pre-retention archive fixture, not a current cloud-import
    # test. Seed its saved directory so a deliberately sub-3GiB test volume
    # does not need new 012 cloud reads before storage maintenance begins.
    entry=next(row for row in rig.state['directory'] if row['chat_id']=='group-a')
    with db.connect() as con:
        con.execute('INSERT INTO feishu_directory VALUES(?,?,?,?)',(rig.manager.config()['account_key'],'group-a',entry['name'],'group'))
    source = rig.manager.add('group-a')
    # The 009/010 schema, without candidate retention helpers, is the input.
    with db.connect() as con:
        for i, (kind, text) in enumerate([('user', '长用户 oldhumananchor ' * 1500),
                                           ('app', '旧机器人 oldbotanchor ' * 1500)]):
            sender = {'id': 'legacy-'+kind, 'id_type': 'open_id', 'sender_type': kind}
            mid = 'legacy-'+kind
            row = con.execute("INSERT INTO messages(conversation_id,source_key,position,role,text,timestamp) VALUES(?,?,?,'speaker',?,'2026-01-01T00:00:00+00:00') RETURNING id",
                              (source['conversation_id'], mid, i+1000, text)).fetchone()[0]
            raw = {'message_id': mid, 'msg_type': 'text', 'sender': sender,
                   'body': {'content': json.dumps({'text': text})}}
            con.execute("INSERT INTO feishu_message_metadata(id,source,message_id,created_ms,updated_ms,msg_type,sender,source_state,version,raw,captured_at) VALUES(?,?,?,?,?,'text',?,'current_at_capture',?,?, '2026-01-01')",
                        (row, source['id'], mid, i+1000, i+1000, json.dumps(sender),
                         'legacy-version-'+kind, json.dumps(raw)))
        db._reindex(con, source['conversation_id'])
    ordinary = db.create_project('普通项目')
    return db, source, ordinary


def test_lossless_maintenance_keeps_originals_and_cleans(tmp_path):
    db, source, ordinary = legacy_archive(tmp_path)
    app = create_app(db, auto_sync=False, sync_on_start=False)
    before = db.read(source['conversation_id'], include_message_ids=True)
    ref = references.issue(db, source['conversation_id'], before['messages'])
    expected_messages = [('legacy-user',1000,'长用户 oldhumananchor ' * 1500),
                         ('legacy-app',1001,'旧机器人 oldbotanchor ' * 1500)]
    def check_reference(result):
        assert [(m['source_key'],m['position'],m['text']) for m in result['messages']] == expected_messages
    check_reference(references.read(db,ref))
    active_files = {db.db_path, type(db.db_path)(str(db.db_path)+'-wal'), type(db.db_path)(str(db.db_path)+'-shm')}
    original_files = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file() and p not in active_files}
    with TestClient(app) as api:
        response = api.post('/api/feishu/storage/preview', json={})
        assert response.status_code == 200, response.text
        preview = response.json()
        assert preview['mode'] == 'lossless'
        assert db.read(source['conversation_id'], include_message_ids=True) == before
        response = api.post('/api/feishu/storage/optimize', json={'preview_token': preview['preview_token']})
        assert response.status_code == 200, response.text
        task_id = response.json()['id']
        deadline = time.monotonic() + 25
        while True:
            response = api.get('/api/feishu/storage/task/'+task_id)
            assert response.status_code == 200, response.text
            task = response.json()
            if task['status'] in {'succeeded', 'failed', 'stopped', 'cleanup_pending'}:
                break
            assert time.monotonic() < deadline, task
            time.sleep(.05)
        assert task['status'] == 'succeeded', task
        same = api.post('/api/feishu/storage/optimize', json={'preview_token': preview['preview_token']})
        assert same.status_code == 200, same.text
        assert same.json()['id'] == task_id
        assert task['cleanup_pending_bytes'] == 0
    reopened = Archive(db.db_path)
    assert reopened.read(source['conversation_id'], include_message_ids=True) == before
    check_reference(references.read(reopened, ref))
    assert any(p['id'] == ordinary['id'] and p['name'] == '普通项目' for p in reopened.projects())
    # Successful completion has no retained original/candidate DB under its maintenance root.
    # Enumerate the entire isolated tree: no guessed maintenance-root/extension.
    for p in tmp_path.rglob('*'):
        if not p.is_file() or p in active_files:
            continue
        raw = p.read_bytes()
        if p in original_files:
            assert raw == original_files[p]
        elif p.suffix == '.json':
            payload = json.loads(raw)
            assert isinstance(payload, dict)
            assert b'oldhumananchor' not in raw and b'oldbotanchor' not in raw
        else:
            # Lock files contain at most a platform lock byte, no data backups.
            assert p.suffix == '.lock' and raw in {b'', b'0', b'\0'}
