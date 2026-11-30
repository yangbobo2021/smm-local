"""A completed pooled HTTPS request cannot prevent a normal Hub stop."""
import sys
import pytest
from document_formats_hub_shutdown import run_case


@pytest.mark.skipif(
    sys.platform == 'win32' and not __import__('ctypes').windll.shell32.IsUserAnAdmin(),
    reason='Configured Windows service Hub requires administrator setup; these exact controls run in SCM administrator calibration, not the standard-account C1 lane')
@pytest.mark.parametrize('held_peer',[False,True],ids=['closed-connection-control','completed-pooled-connection'])
def test_hub_stops_within_existing_cli_wait_for_both_archives(tmp_path,held_peer):
    identities=[]
    for label in ['alpha','beta']:
        value=run_case(tmp_path/label,held_peer,label)
        identities.append((value['hub_id'],value['document_epoch']))
    assert len(set(identities))==2
