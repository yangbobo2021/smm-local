"""Archive/account revision markers never authorize another scope."""
import pytest

from smm_local.core import Archive
from smm_local.feishu_auth import Auth
from smm_local.feishu_cli import FeishuError
from smm_local.feishu_policy import Policy
from smm_local.feishu_scheduler import verify_control
from feishu_fixture import Rig


def tokens(rig):
    policy=Policy(rig.manager)
    return {'ar':rig.manager.auto_status()['revision_token'],
            'pr':policy.list()[0]['revision_token'],
            'br':rig.manager.status()['auth']['binding_revision_token'],
            'preview':policy.preview(policy.export())['preview_token']}


def snapshot(rig):
    with rig.db.connect() as con:
        return {table:[dict(r) for r in con.execute('SELECT * FROM '+table+' ORDER BY 1')]
                for table in ['feishu_configuration','feishu_binding_revision','feishu_sources',
                              'feishu_sync_control','feishu_sync_policy','feishu_sync_coverage',
                              'feishu_tasks','feishu_sync_import','messages','conversation_fts']}


@pytest.mark.parametrize('other_scope',['archive','account'])
@pytest.mark.parametrize('enabled,state',[(False,'sync'),(True,'paused'),(True,'excluded')])
def test_foreign_markers_reject_without_changing_any_scope(tmp_path,other_scope,enabled,state):
    first=Rig(Archive(tmp_path/'first.sqlite3'),tmp_path/'profile-a')
    first.configure();first.choose('human-dm');assert first.sync()['status']=='complete';foreign=tokens(first)
    if other_scope=='archive':
        target=Rig(Archive(tmp_path/'second.sqlite3'),tmp_path/'profile-b')
        target.configure();target.choose('human-dm');assert target.sync()['status']=='complete'
    else:
        target=first
        target.state['user']='synthetic-other-user'
        target.configure();target.choose('human-dm');assert target.sync()['status']=='complete'
    policy=Policy(target.manager).list()[0]
    target.manager.policy_set(policy['source_id'],state,policy['revision_token'])
    if enabled:target.manager.auto_start(target.manager.auto_status()['revision_token'])
    own=tokens(target);sid=Policy(target.manager).list()[0]['source_id']
    # Positive controls accept this same target's markers without network I/O.
    with target.db.connect() as con:
        verify_control(target.manager,con,own['ar'])
        Policy(target.manager).verify(con,sid,own['pr'])
        Auth(target.manager).verify(con,own['br'])
    before=snapshot(target);reads=len(target.calls);target.forbid=True
    operations=[lambda:target.manager.auto_start(foreign['ar']),
                lambda:target.manager.start(sid,expected_revision=foreign['ar']),
                lambda:target.manager.start(sid,full=True,expected_revision=foreign['ar']),
                lambda:target.manager.start(sid,retry_failed=True,expected_revision=foreign['ar']),
                lambda:target.manager.policy_set(sid,'excluded',foreign['pr']),
                lambda:Auth(target.manager).disconnect(foreign['br']),
                lambda:Policy(target.manager).confirm(foreign['preview'])]
    try:
        for operation in operations:
            with pytest.raises(FeishuError) as rejected:operation()
            assert rejected.value.code=='conflict'
            assert snapshot(target)==before
            assert len(target.calls)==reads
    finally:
        first.manager.close()
        if target is not first:target.manager.close()
