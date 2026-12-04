"""Persistent capture controls; actual service lifetime has separate acceptance."""
import pytest

from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuError
from feishu_fixture import Rig


def test_auto_control_stop_and_stale_start_survive_new_manager(tmp_path):
    rig = Rig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    rig.configure()
    rig.choose('group-a', 'group-b')
    rig.db.set_settings(sync_paused=True)
    status = getattr(rig.manager, 'auto_status', lambda: {})()
    assert status.get('enabled') is False
    rig.manager.start()
    assert rig.manager.auto_status()['enabled'] is False
    started = rig.manager.auto_start(status['revision_token'], interval_seconds=60, thread_check_seconds=300, min_free_mib=3072)
    assert started['enabled'] is True
    next_manager = Feishu(rig.db, client_factory=rig.factory)
    persisted = next_manager.auto_status()
    assert persisted['enabled'] is True
    assert (persisted['interval_seconds'], persisted['thread_check_seconds'], persisted['min_free_mib']) == (60, 300, 3072)
    rig.manager.start()
    assert rig.manager.auto_status()['enabled'] is True
    old_token = persisted['revision_token']
    stopped = next_manager.auto_stop()
    assert stopped['enabled'] is False
    with pytest.raises(FeishuError, match='版本|变化|冲突'):
        rig.manager.auto_start(old_token)
    again = Feishu(rig.db, client_factory=rig.factory)
    assert again.auto_status()['enabled'] is False
    before = len(again.status()['tasks'])
    again.auto_tick()
    assert len(again.status()['tasks']) == before
    current = again.auto_status()
    assert again.auto_start(current['revision_token'])['enabled'] is True
    assert rig.db.get_settings()['sync_paused'] is True
