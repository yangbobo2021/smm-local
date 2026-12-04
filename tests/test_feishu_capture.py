"""Core acquisition/qualification checks against independent upstream messages."""
import copy
import json
import subprocess

import pytest

from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuError
from smm_local.federation import search_archive, read_archive
from feishu_fixture import Rig, message


@pytest.fixture
def rig(tmp_path):
    return Rig(Archive(tmp_path/'飞书 archive.sqlite3'), tmp_path/'CLI profile 中文')


def ids(db, source):
    with db.connect() as con:
        return {r[0] for r in con.execute('SELECT message_id FROM feishu_message_metadata WHERE source=?', (source['id'],))}


def hit(db, query):
    result = search_archive(db, query, local=True, preview_chars=0)
    assert result['results'], query
    return result['results'][0]


def test_account_directory_and_single_project(rig):
    for chat, index in [('group-a',1),('group-a',2),('group-b',1)]:
        raw=rig.state['chat'][chat][index]
        text=json.loads(raw['body']['content'])['text']+' sharedanchorfixture'
        raw['body']['content']=json.dumps({'text':text},ensure_ascii=False)
    ordinary = rig.db.create_project('飞书')
    initial = rig.configure(); pid = initial['project']['id']
    assert pid != ordinary['id']
    chosen = rig.choose('group-a','group-b','human-dm')
    assert {s['kind'] for s in chosen} == {'group','p2p'}
    with pytest.raises(FeishuError):rig.manager.add('bot-dm')
    assert rig.manager.add('group-a')['id'] == chosen[0]['id']
    assert rig.sync(full=True)['status'] == 'complete'
    for source in chosen:
        assert ids(rig.db,source) == rig.expected(source['chat_id'])
        body = rig.db.read(source['conversation_id'])
        assert body['project_id'] == pid
        expected = list(rig.state['chat'][source['chat_id']])
        for tid in {r.get('thread_id') for r in expected} - {None}:
            expected += rig.state['thread'][tid]
        actual = {m['feishu']['message_id']: m for m in body['messages']}
        assert set(actual) == {row['message_id'] for row in expected}
        for row in expected:
            saved = actual[row['message_id']]
            assert saved['text'] == json.loads(row['body']['content'])['text']
            for field, upstream in [('sender','sender'),('create_time_ms','create_time'),('root_id','root_id'),('parent_id','parent_id'),('thread_id','thread_id')]:
                want = int(row[upstream]) if upstream == 'create_time' else row.get(upstream)
                assert saved['feishu'][field] == want
    same_anchor = search_archive(rig.db,'sharedanchorfixture',local=True,limit=50)
    actual_matches = {m['feishu']['message_id'] for h in same_anchor['results'] for m in h['matched_messages']}
    assert actual_matches == {'a-1','a-2','b-1'}
    again = rig.configure()
    assert again['project']['id'] == pid
    assert len(again['sources']) == 3
    old_sources = {s['id'] for s in again['sources']}
    rig.state['user'] = 'another-user'
    changed = rig.configure()
    assert changed['project']['id'] == pid
    assert all(s['status']=='account_changed' for s in changed['sources'])
    new_source = rig.choose('human-dm')[0]
    assert new_source['id'] not in old_sources
    assert rig.sync(new_source['id'], full=True)['status']=='complete'
    assert rig.db.read(new_source['conversation_id'])['project_id']==pid
    assert len(rig.manager.status()['sources'])==4
    assert all(c[1:] != ['auth','login'] for c in rig.calls)


def test_old_thread_append_edit_and_unchanged_reference(rig):
    rig.configure(); source=rig.choose('group-a')[0];rig.sync(full=True)
    initial=hit(rig.db,'mapleoldunique')['matched_messages']
    target=next(m for m in initial if m['feishu']['message_id']=='a-1')
    reference=target['reference']
    rig.state['chat']['group-a'].append(message('earlier','group-a','更早补入 旧时间消息',500))
    rig.state['thread']['thread-a'].append(message('reply-new','group-a','新回复紫杉 旧话题追加',6000,thread='thread-a',root='root-a',parent='reply-a3'))
    rig.sync(full=True)
    assert read_archive(rig.db,reference=reference)['messages'][0]['text']=='重复锚点 杏树甲 mapleoldunique'
    assert hit(rig.db,'新回复紫杉')['source']=='feishu'
    assert ids(rig.db,source)==rig.expected('group-a')
    changed=next(m for m in rig.state['chat']['group-a'] if m['message_id']=='a-1')
    changed['body']['content']=json.dumps({'text':'修改后金杉 新内容'},ensure_ascii=False)
    changed['updated']=True;changed['update_time']='8000'
    rig.sync(full=True)
    assert not search_archive(rig.db,'mapleoldunique',local=True)['results']
    assert hit(rig.db,'修改后金杉')['matched_messages']
    with pytest.raises(ValueError):read_archive(rig.db,reference=reference)


def test_interruption_resumes_same_task_without_duplicates(rig):
    rig.configure();source=rig.choose('group-a')[0]
    task=rig.manager.start()
    def interrupt(command):
        if '--params' in command and json.loads(command[command.index('--params')+1]).get('page_token'):
            rig.manager.shutdown.set()
            raise OSError('simulated service exit')
    rig.before=interrupt;rig.manager.run_pending(once=True)
    assert rig.manager.task(task['id'])['status']=='running'
    with rig.db.connect() as con:
        assert con.execute('SELECT cursor FROM feishu_sources WHERE id=?',(source['id'],)).fetchone()[0]=='2'
    rig.before=None
    manager=Feishu(rig.db,client_factory=rig.factory)
    manager.run_pending(once=True)
    assert manager.task(task['id'])['status']=='complete'
    assert ids(rig.db,source)==rig.expected('group-a')
    with rig.db.connect() as con:
        assert con.execute('SELECT COUNT(*) FROM feishu_message_metadata WHERE source=?',(source['id'],)).fetchone()[0]==len(rig.expected('group-a'))


def test_invalid_cursor_replays_fixed_range(rig):
    rig.configure();source=rig.choose('group-a')[0]
    job=rig.manager.start()
    def interrupt(command):
        if '--params' in command and json.loads(command[command.index('--params')+1]).get('page_token'):
            rig.manager.shutdown.set();raise OSError('exit')
    rig.before=interrupt;rig.manager.run_pending(once=True);rig.before=None
    rig.state['reject_cursor']='2'
    # The first rejected resume forces a range replay; then upstream recovers.
    def recover(command):
        if '--params' in command and json.loads(command[command.index('--params')+1]).get('page_token')=='2':
            rig.state.pop('reject_cursor',None)
    rig.after=recover
    manager=Feishu(rig.db,client_factory=rig.factory);manager.run_pending(once=True)
    assert manager.task(job['id'])['status']=='complete'
    assert ids(rig.db,source)==rig.expected('group-a')


def test_recall_unknown_and_offline_are_distinct(rig):
    rig.configure();sources=rig.choose('group-a','human-dm');rig.sync(full=True)
    target=hit(rig.db,'桦树')['matched_messages'][0];ref=target['reference']
    rig.state['chat']['human-dm'][0]['deleted']=True
    rig.sync(full=True)
    recalled=read_archive(rig.db,reference=ref)['messages'][0]
    assert recalled['text']=='单聊桦树 私人依据'
    assert recalled['feishu']['source_state']=='recalled'
    rig.state['chat']['human-dm']=[]
    result=rig.sync(full=True)
    assert result['status']=='partial'
    assert read_archive(rig.db,reference=ref)['messages'][0]['feishu']['source_state']=='unverified'
    rig.forbid=True
    assert hit(rig.db,'桦树')['source']=='feishu'
    assert read_archive(rig.db,reference=ref)['messages'][0]['text']=='单聊桦树 私人依据'


def test_remove_read_bypass_and_readd_reference(rig):
    rig.configure();one,two=rig.choose('group-a','group-b');rig.sync(full=True)
    ref=hit(rig.db,'oakrootunique')['matched_messages'][0]['reference'];pid=rig.manager.project()['id']
    rig.manager.remove(one['id'])
    assert not search_archive(rig.db,'oakrootunique',local=True)['results']
    with pytest.raises(ValueError):rig.db.read(one['conversation_id'])
    with pytest.raises(ValueError):read_archive(rig.db,reference=ref)
    with pytest.raises(ValueError):rig.manager.context(ref)
    assert hit(rig.db,'poplarrootunique')['source']=='feishu'
    assert rig.manager.add('group-a')['id']==one['id']
    with pytest.raises(ValueError):rig.db.read(one['conversation_id'])
    # 012: adding an excluded source must not silently reauthorize capture.
    policy=next(p for p in rig.manager.policy_list() if p['source_id']==one['id'])
    assert policy['state']=='excluded'
    rig.manager.policy_set(one['id'],'sync',policy['revision_token'])
    rig.sync(full=True)
    assert rig.manager.project()['id']==pid
    assert hit(rig.db,'oakrootunique')['source']=='feishu'
    with pytest.raises(ValueError):read_archive(rig.db,reference=ref)


def test_context_threads_pagination_and_revision(rig):
    rig.configure();rig.choose('group-a','group-b');rig.sync(full=True)
    matches=hit(rig.db,'回复雪松')['matched_messages']
    anchor=next(m for m in matches if m['feishu']['message_id']=='reply-a1')
    first=rig.manager.context(anchor['reference'],limit=2)
    assert [m['feishu']['message_id'] for m in first['messages']]==['reply-a1','reply-a2']
    assert [m['feishu']['message_id'] for m in first['related_messages']]==['root-a']
    second=rig.manager.context(anchor['reference'],first['next_page_token'],2)
    assert [m['feishu']['message_id'] for m in second['messages']]==['reply-a3']
    back=rig.manager.context(anchor['reference'],second['previous_page_token'],2)
    assert [m['feishu']['message_id'] for m in back['messages']]==['reply-a1','reply-a2']
    other=hit(rig.db,'杉树')['matched_messages'][0]['reference']
    with pytest.raises(ValueError):rig.manager.context(other,first['next_page_token'],2)
    rig.state['thread']['thread-a'].append(message('reply-four','group-a','第四回复',7000,thread='thread-a',root='root-a',parent='reply-a3'))
    rig.sync(full=True)
    with pytest.raises(ValueError):rig.manager.context(anchor['reference'],first['next_page_token'],2)


def test_project_protection_identity_and_failed_config(rig):
    rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True);pid=rig.manager.project()['id']
    other=rig.db.create_project('另一个项目')['id']
    rig.db.rename_project(pid,'飞书资料')
    assert rig.manager.project()['id']==pid
    with pytest.raises(ValueError):rig.db.assign_conversation(source['conversation_id'],other)
    with pytest.raises(ValueError):rig.db.merge_projects(pid,other)
    with pytest.raises(ValueError):rig.db.merge_projects(other,pid)
    rig.db.link_projects(other,pid)
    assert search_archive(rig.db,'橡树',scope='project',project_id=other,local=True)['results']
    rig.db.link_projects(other,pid,False)
    assert not search_archive(rig.db,'橡树',scope='project',project_id=other,local=True)['results']
    old=rig.manager.config()
    rig.state['scopes']='im:chat:read'
    with pytest.raises(FeishuError):rig.configure()
    assert rig.manager.config()==old
    rig.state['scopes']='im:chat:read im:message:readonly im:message.group_msg:get_as_user im:message.p2p_msg:get_as_user offline_access'
    rig.state['user']='other-user'
    assert rig.sync(full=True)['status']=='failed'
    assert rig.db.read(source['conversation_id'])['messages']
    assert 'secret-fixture-token-never-log' not in json.dumps(rig.manager.status())


def test_coalescing_stop_and_no_implicit_pull(rig,monkeypatch):
    monkeypatch.setattr('smm_local.feishu.time.time',lambda:1700000000)
    rig.configure();one,two=rig.choose('group-a','group-b')
    a=rig.manager.start(one['id']);b=rig.manager.start(two['id'])
    assert a['id']!=b['id']  # 012 never expands the first request's source scope.
    assert a['sources']==[one['id']] and b['sources']==[two['id']]
    assert rig.manager.start(one['id'])['id']==a['id']
    revision=rig.manager.config()['revision']
    rig.configure()
    assert rig.manager.config()['revision']==revision
    assert rig.manager.task(a['id'])['cancel_requested']==0
    rig.manager.stop(a['id']);rig.manager.run_pending(once=True)
    assert rig.manager.task(a['id'])['status']=='stopped'
    assert rig.manager.task(b['id'])['status']=='stopped'
    assert rig.manager.auto_status()['enabled'] is False
    rig.calls.clear();rig.forbid=True
    assert rig.manager.status()['tasks'][0]['status']=='stopped'
    assert not search_archive(rig.db,'never-seen',local=True)['results']
    assert rig.calls==[]


def test_known_thread_updates_when_root_not_in_chat_pages(rig):
    rig.configure();source=rig.choose('group-a')[0];assert rig.sync(full=True)['status']=='complete'
    root=rig.state['chat']['group-a'].pop(0)
    rig.state['point']={root['message_id']:root}
    added=message('old-root-new-reply','group-a','knownrootmissingunique 新回复',6500,thread='thread-a',root='root-a',parent='reply-a3')
    rig.state['thread']['thread-a'].append(added)
    assert rig.sync(full=True)['status']=='complete'
    assert ids(rig.db,source)=={'root-a','a-1','a-2','reply-a1','reply-a2','reply-a3','old-root-new-reply'}
    actual=next(m for h in search_archive(rig.db,'knownrootmissingunique',local=True)['results'] for m in h['matched_messages'])
    saved=read_archive(rig.db,reference=actual['reference'])['messages'][0]
    assert saved['text']=='knownrootmissingunique 新回复'
    assert (saved['feishu']['thread_id'],saved['feishu']['root_id'],saved['feishu']['parent_id'])==('thread-a','root-a','reply-a3')


@pytest.mark.parametrize('created',[None,True,'not-a-time','1.5'])
def test_incomplete_timestamp_does_not_invent_epoch_or_commit_page(rig,created):
    rig.configure();rig.choose('human-dm')
    raw=rig.state['chat']['human-dm'][0]
    if created is None:raw.pop('create_time')
    else:raw['create_time']=created
    assert rig.sync(full=True)['status']=='failed'
    assert rig.db.status()['messages']==0
    state=rig.manager.status()['sources'][0]
    with rig.db.connect() as con:
        assert con.execute('SELECT cursor FROM feishu_sources').fetchone()[0] is None
    assert state['last_full'] is None
    assert 'protocol' in state['error']
