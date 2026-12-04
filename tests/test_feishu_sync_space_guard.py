"""Conservative bounded marker with no identity, body or credential payload."""
import os
from pathlib import Path
import pytest
from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_space_guard import blocked,ensure,set_blocked,SIZE


def test_preallocated_guard_truncates_for_full_filesystem_and_never_resets_on_reopen(tmp_path):
    manager=Feishu(Archive(tmp_path/'archive.sqlite3'));path=ensure(manager)
    assert path.stat().st_size==SIZE and not blocked(manager)
    if os.name!='nt':assert path.stat().st_mode&0o777==0o600
    set_blocked(manager,True)
    assert path.stat().st_size==0 and blocked(manager)
    ensure(manager)
    assert blocked(Feishu(manager.db))
    set_blocked(manager,False)
    assert path.stat().st_size==SIZE and not blocked(manager)
    path.write_bytes(b'SYNTHETIC BAD HEADER')
    assert blocked(manager)


def test_pre_failure_start_marker_cannot_clear_a_later_space_block(tmp_path):
    from feishu_fixture import Rig
    from smm_local.feishu_cli import FeishuError
    rig=Rig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();rig.choose('human-dm')
    old=rig.manager.auto_status()['revision_token'];set_blocked(rig.manager,True)
    with pytest.raises(FeishuError,match='变化'):rig.manager.auto_start(old)
    current=rig.manager.auto_status()['revision_token'];assert current!=old
    assert rig.manager.auto_start(current)['blocked'] is None
    with pytest.raises(FeishuError,match='变化'):rig.manager.auto_start(old)
