"""Explicit author labels, stable upgrade protection and concurrent initialization."""
from concurrent.futures import ThreadPoolExecutor
import json

from smm_local.core import Archive
from smm_local.feishu import Feishu
from feishu_fixture import message,Rig
from test_feishu_storage import legacy_archive
from test_feishu_retention import rig_for


def test_author_identity_matrix_keeps_conservative_cases_full(tmp_path):
    cases=[('user',{'id':'robot-looking-name','sender_type':'user'},'user'),
           ('app',{'id':'human-looking-name','sender_type':'app','is_agent':False},'app'),
           ('missing-type',{'id':'has-stable-id'},'unknown'),('empty-type',{'id':'x','sender_type':''},'unknown'),
           ('missing-id',{'sender_type':'app'},'unknown'),('unknown-type',{'id':'x','sender_type':'other'},'unknown'),
           ('conflict',{'id':'x','id_type':'app_id','sender_type':'user'},'unknown'),
           ('system',{'id':'app-system','sender_type':'app'},'system')]
    rows=[];expected={};body='完整不可猜测作者 👩🏽\u200d💻 '+('长文字 '*180)
    for n,(mid,sender,label) in enumerate(cases):
        raw=message(mid,'group-a',body,1000+n,kind='system' if mid=='system' else 'text');raw['sender']=sender;rows.append(raw)
        # Existing system messages have no extracted text, but keep exact raw.
        expected[mid]=(label,'' if mid=='system' else body[:300] if label=='app' else body)
    rig,source=rig_for(tmp_path,rows);assert rig.sync()['status']=='complete';rig.forbid=True
    actual={m['feishu']['message_id']:(m['feishu']['author_type'],m['text']) for m in rig.db.read(source['conversation_id'])['messages']}
    assert actual==expected
    with rig.db.connect() as con:
        saved={r['message_id']:json.loads(r['raw']) for r in con.execute('SELECT message_id,raw FROM feishu_message_metadata')}
    for raw in rows:
        if expected[raw['message_id']][0]!='app':assert saved[raw['message_id']]==raw


def test_concurrent_upgrade_preserves_existing_message_identities(tmp_path):
    db,source,ordinary=legacy_archive(tmp_path)
    with db.connect() as con:
        old=[tuple(r) for r in con.execute('SELECT id,conversation_id,position,source_key,text FROM messages ORDER BY id')]
    def initialize(_):
        candidate=Archive(db.db_path);Feishu(candidate)
        with candidate.connect() as con:return [tuple(r) for r in con.execute('SELECT id,legacy_protected,rule_version FROM feishu_retention ORDER BY id')]
    with ThreadPoolExecutor(max_workers=4) as executor:states=list(executor.map(initialize,range(4)))
    expected=[(r[0],1,0) for r in old]
    assert all(state==expected for state in states)
    with db.connect() as con:assert [tuple(r) for r in con.execute('SELECT id,conversation_id,position,source_key,text FROM messages ORDER BY id')]==old
    assert any(p['id']==ordinary['id'] and p['name']=='普通项目' for p in db.projects())
