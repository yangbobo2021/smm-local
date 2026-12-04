"""All fetch entrances share stored choices, including material refresh and resume."""
import json
import pytest
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from test_feishu_cloud_documents import cloud,controls,refresh
from test_feishu_capture import rig


@pytest.mark.parametrize('state',['paused','excluded'])
def test_every_direct_fetch_mode_and_queued_work_obeys_policy(rig,state):
    rig.configure();source=rig.choose('group-a')[0];task=rig.manager.start(source['id'])
    policy=rig.manager.policy_list()[0];rig.manager.policy_set(source['id'],state,policy['revision_token'])
    before=len(rig.calls)
    for options in ({},{'full':True},{'retry_failed':True},{'automatic':True}):
        with pytest.raises(FeishuError) as error:rig.manager.start(source['id'],**options)
        assert error.value.code=='policy_blocked'
    assert rig.manager.start()['status']=='no_work'
    rig.manager.auto_tick();rig.manager.run_pending(once=True)
    assert rig.db.status()['messages']==0 and len(rig.calls)==before
    assert rig.manager.task(task['id'])['status'] in {'stopped','failed'}
    # add returns the existing choice; it cannot restore upload/read permission.
    rig.manager.add(source['chat_id'])
    assert rig.manager.policy_list()[0]['state']==state
    assert not [c for c in rig.calls[before:] if '/open-apis/im/v1/messages' in c]


@pytest.mark.parametrize('state',['paused','excluded'])
def test_material_refresh_blocks_disabled_source_but_shared_allowed_source_works(cloud,state):
    from feishu_fixture import message
    other=cloud.choose('group-b')[0]
    cloud.state['chat']['group-b'].append(message('shared-sync','group-b','https://tenant.feishu.cn/docx/documentOne',9000))
    cloud.sync(full=True)
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    with cloud.db.connect() as con:second=cloud.k.controls(con,cloud.k.source(con,other['id']))
    cloud.k.set_policy(other['id'],True,**second)
    with cloud.db.connect() as con:first=cloud.k.controls(con,cloud.k.source(con,cloud.source['id']))
    queued=cloud.k.start('materials',cloud.source['id'],**first)
    p=next(p for p in cloud.manager.policy_list() if p['source_id']==cloud.source['id']);cloud.manager.policy_set(cloud.source['id'],state,p['revision_token'])
    before=len(cloud.calls)
    with pytest.raises(FeishuError):cloud.k.start('materials',cloud.source['id'],**first)
    KnowledgeJobs(cloud.db,cloud.manager).run_pending(once=True)
    assert len(cloud.calls)==before
    with cloud.db.connect() as con:second=cloud.k.controls(con,cloud.k.source(con,other['id']))
    allowed=cloud.k.start('materials',other['id'],**second);KnowledgeJobs(cloud.db,cloud.manager).run_pending(once=True)
    assert next(t for t in cloud.k.materials()['tasks'] if t['id']==allowed['id'])['status']=='complete'
    assert cloud.k.search('docxcellunique',local=True)['results']
