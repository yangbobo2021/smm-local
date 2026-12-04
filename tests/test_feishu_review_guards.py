"""Incremental guards retain the original checks and add reviewed omissions."""
import json
import pytest
from feishu_fixture import dataset
import test_feishu_capture as capture
import test_feishu_protocols as protocols
from test_feishu_capture import rig
from test_005_contracts import pair
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuError


def truth_for(state, chat):
    rows=list(state['chat'][chat])
    for tid in {m.get('thread_id') for m in rows}-{None}:rows+=state['thread'][tid]
    return {m['message_id']:json.loads(m['body']['content'])['text'] for m in rows}


def test_account_preserves_read_only_old_snapshots(rig):
    # TC-009-ACCOUNT: all original cross-target assertions remain executed.
    capture.test_account_directory_and_single_project(rig)
    current=rig.manager.config()['account_key']
    old=[s for s in rig.manager.status()['sources'] if s['account']!=current]
    assert {s['chat_id'] for s in old}=={'group-a','group-b','human-dm'}
    for source in old:
        messages=rig.db.read(source['conversation_id'])['messages']
        assert {m['feishu']['message_id']:m['text'] for m in messages}==truth_for(rig.state,source['chat_id'])
        assert {m['feishu']['account_key'] for m in messages}=={source['account']}
        with pytest.raises(FeishuError) as error:rig.manager.start(source['id'])
        assert error.value.code=='identity'


def test_invalid_cursor_replays_original_fixed_bounds(rig):
    # TC-009-CURSOR: observe the task's boundary before any history request.
    starts=[];start=rig.manager.start
    def observed_start(*args,**kwargs):
        task=start(*args,**kwargs);starts.append(dict(task));return task
    rig.manager.start=observed_start
    capture.test_invalid_cursor_replays_fixed_range(rig)
    assert len(starts)==1
    history=[json.loads(c[c.index('--params')+1]) for c in rig.calls if '--params' in c]
    chat=[p for p in history if p['container_id_type']=='chat']
    assert all(p['container_id']=='group-a' and p['start_time']=='0' and p['end_time']==str(starts[0]['upper_ms']//1000+1) for p in chat)
    # Initial page, interrupted page, failed resumed cursor, then original range replay.
    assert [p.get('page_token') for p in chat][:4]==[None,'2','2',None]
    assert rig.manager.task(starts[0]['id'])['upper_ms']==starts[0]['upper_ms']


def test_changed_account_does_not_read_or_write_old_source(rig):
    # TC-009-PROJECT: preserve all existing rename/link/config assertions.
    before=None;first=None
    def records():
        with rig.db.connect() as con:
            return [tuple(r) for r in con.execute('SELECT f.message_id,m.text,m.timestamp,f.version,f.captured_at FROM feishu_message_metadata f JOIN messages m ON m.id=f.id ORDER BY f.message_id')]
    def observe(command):
        nonlocal before,first
        if rig.state['user']=='other-user' and before is None:
            before=records();first=len(rig.calls)-1
    rig.before=observe
    capture.test_project_protection_identity_and_failed_config(rig)
    assert before is not None and first is not None
    assert records()==before
    assert all('api' not in command and 'im' not in command for command in rig.calls[first:])
    source=rig.manager.status()['sources'][0]
    actual=rig.db.read(source['conversation_id'])['messages']
    assert {m['feishu']['message_id']:m['text'] for m in actual}==truth_for(rig.state,'group-a')


def test_agent_import_does_not_create_feishu_round(rig,tmp_path,monkeypatch):
    # TC-009-IMPLICIT: no test may accidentally read daily Agent archives.
    capture.test_coalescing_stop_and_no_implicit_pull(rig,monkeypatch)
    empty=tmp_path/'empty-agent';empty.mkdir();rig.db.set_settings(codex_root=str(empty),claude_root=str(empty))
    def ledger():
        with rig.db.connect() as con:return [tuple(r) for r in con.execute('SELECT * FROM feishu_tasks ORDER BY id')]
    before=ledger()
    result=rig.db.sync_all()
    assert {'codex','claude-code'}<=set(result['sources'])
    assert result['messages_new']==0 and not result['errors']
    Feishu(rig.db,client_factory=rig.factory).run_pending(once=True)
    assert ledger()==before and rig.calls==[]


def test_hub_payloads_exclude_all_selected_feishu_identities(pair,tmp_path):
    # TC-009-HUB: original positive upload and local exact read still execute.
    protocols.test_feishu_never_uploads_with_ordinary_positive_control(pair,tmp_path)
    raw=dataset();selected=['group-a','human-dm'];forbidden={'fixture-user','fixture-app'}
    for chat in selected:
        forbidden.add(chat)
        forbidden.add(next(c['name'] for c in raw['directory'] if c['chat_id']==chat))
        messages=list(raw['chat'][chat])
        for tid in {m.get('thread_id') for m in messages}-{None}:messages+=raw['thread'][tid]
        for message in messages:
            forbidden.update([message['message_id'],message['sender']['id'],json.loads(message['body']['content'])['text']])
            forbidden.update(message[key] for key in ['root_id','parent_id','thread_id'] if message.get(key))
    manager=Feishu(pair.local)
    forbidden.add(manager.config()['account_key'])
    forbidden.update(s['id'] for s in manager.status()['sources'])
    wire=json.dumps(pair.calls,ensure_ascii=False)
    assert all(value not in wire for value in forbidden)
    def check(value):
        if isinstance(value,dict):
            assert value.get('source')!='feishu'
            assert not {'chat_id','thread_id','root_id','parent_id','sender','account_key'}&value.keys()
            for child in value.values():check(child)
        elif isinstance(value,list):
            for child in value:check(child)
    for route,payload in pair.calls:check(payload)
