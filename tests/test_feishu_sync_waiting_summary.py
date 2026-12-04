"""A persistent source wait must be visible without hiding healthy scheduling."""
import json
import subprocess

import pytest

from smm_local.core import Archive
from feishu_sync_fixture import IncrementalRig


@pytest.mark.parametrize('healthy', [False, True])
def test_waiting_summary_distinguishes_all_blocked_from_partial_wait(tmp_path, healthy):
    rig = IncrementalRig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    sources = rig.choose(*(['human-dm', 'group-b'] if healthy else ['human-dm']))
    blocked = sources[0]['id']
    original = rig.runner

    def denied(command, **kwargs):
        if '/open-apis/im/v1/messages' in command:
            params = json.loads(command[command.index('--params') + 1])
            if params['container_id'] == 'human-dm':
                return subprocess.CompletedProcess(command, 17, b'', b'{"error":{"code":"99991672"}}')
        return original(command, **kwargs)

    rig.runner = denied
    rig.manager.auto_start(rig.manager.auto_status()['revision_token'])
    # One task per eligible source; drain both without advancing synthetic time.
    for _ in sources:
        rig.manager.run_pending(once=True)
    status = rig.manager.auto_status()
    assert status['enabled'] is True
    assert status['state'] == ('waiting' if healthy else 'waiting_for_user')
    assert status['waiting_sources'] == [blocked]
    if healthy:
        assert rig.originals(sources[1]['id'])
    policy = next(p for p in rig.manager.policy_list() if p['source_id'] == blocked)
    rig.manager.policy_set(blocked, 'paused', policy['revision_token'])
    status = rig.manager.auto_status()
    assert status['waiting_sources'] == [] and status['state'] == 'waiting'
    rig.manager.close()
