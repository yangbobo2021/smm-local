"""Independent known filesystem controls for the shared state observer."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,os
import pytest
from document_helpers import observe
from test_document_formats_replace import transfer_state


def test_inventory_observes_real_snapshot_members_and_same_length_changes(tmp_path):
    db=SimpleNamespace(db_path=tmp_path/'archive.sqlite3')
    files={'.documents/legacy.txt':b'legacy','.documents-guard.json':b'guard',
        '.document-snapshots/raw/'+'a'*64:b'raw',
        '.document-snapshots/raw/.incoming-'+'b'*64:b'incoming',
        '.document-snapshots/results/'+'c'*64:b'result',
        '.document-snapshots/transfers/'+'d'*32+'/state.json':b'{"bytes":1}',
        '.document-snapshots/reclamation/owners.json':b'{"owner":1}',
        '.document-snapshots/expired-transfers/'+'e'*32:b'{"expired":true}'}
    for name,raw in files.items():
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    (tmp_path/'.document-snapshots/empty').mkdir();(tmp_path/'.document-snapshots/capacity.lock').write_bytes(b'volatile');(tmp_path/'unrelated.txt').write_bytes(b'ignore')
    baseline=transfer_state(db)
    for name,raw in sorted(files.items(),key=lambda pair:not pair[0].startswith('.document-snapshots')):assert baseline[name]=={'kind':'file','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    assert baseline['.document-snapshots/empty']=={'kind':'directory'} and '.document-snapshots/capacity.lock' not in baseline and 'unrelated.txt' not in baseline
    name='.document-snapshots/transfers/'+'d'*32+'/state.json';original=files[name]
    try:
        changed=original.replace(b'1',b'2');assert len(changed)==len(original);(tmp_path/name).write_bytes(changed)
        after=transfer_state(db);assert after!=baseline and after[name]['bytes']==baseline[name]['bytes'] and after[name]['sha256']!=baseline[name]['sha256']
    finally:(tmp_path/name).write_bytes(original)
    assert transfer_state(db)==baseline
    empty=tmp_path/'.document-snapshots/new-empty';empty.mkdir()
    try:assert transfer_state(db)!=baseline
    finally:empty.rmdir()
    assert transfer_state(db)==baseline
    observe('shared-inventory-known-positive-and-negative',{'baseline':baseline,'same_length_metadata_change_detected':True,'new_empty_directory_detected':True,'all_restored':True})


def test_inventory_propagates_unreadable_members(tmp_path,monkeypatch):
    db=SimpleNamespace(db_path=tmp_path/'archive.sqlite3');path=tmp_path/'.document-snapshots/raw/value';path.parent.mkdir(parents=True);path.write_bytes(b'owned')
    original=Path.read_bytes
    def read(self):
        if self==path:raise PermissionError('independent inventory fault control')
        return original(self)
    monkeypatch.setattr(Path,'read_bytes',read)
    with pytest.raises(PermissionError,match='inventory fault control'):transfer_state(db)
    observe('shared-inventory-unreadable-control',{'explicit_error_not_empty_inventory':True})


def test_inventory_records_links_without_following_their_target(tmp_path):
    db=SimpleNamespace(db_path=tmp_path/'archive.sqlite3');outside=tmp_path/'other';outside.mkdir();(outside/'must-not-follow').write_bytes(b'private-control')
    link=tmp_path/'.document-snapshots/linked';link.parent.mkdir()
    try:link.symlink_to(outside,target_is_directory=True)
    except OSError as error:
        if os.name=='nt' and getattr(error,'winerror',None) in {5,50,1314}:pytest.skip('Actual Windows identity lacks symlink capability: '+str(error))
        raise
    result=transfer_state(db)
    assert result['.document-snapshots/linked']=={'kind':'link','target':os.readlink(link)}
    assert not any('must-not-follow' in name for name in result)
    observe('shared-inventory-link-control',{'link_recorded':True,'target_children_not_followed':True,'inventory':result})


def test_inventory_does_not_traverse_an_unrelated_unreadable_tree(tmp_path,monkeypatch):
    db=SimpleNamespace(db_path=tmp_path/'archive.sqlite3');selected=tmp_path/'.document-snapshots/raw/value';selected.parent.mkdir(parents=True);selected.write_bytes(b'owned')
    unrelated=tmp_path/'another-archive';unrelated.mkdir();original=Path.iterdir
    def children(self):
        if self==unrelated:raise PermissionError('unrelated inventory tree must not be visited')
        return original(self)
    monkeypatch.setattr(Path,'iterdir',children)
    result=transfer_state(db);assert result['.document-snapshots/raw/value']['sha256']==hashlib.sha256(b'owned').hexdigest()
    assert not any(name.startswith('another-archive') for name in result)
    observe('shared-inventory-unrelated-tree-control',{'own_snapshot_observed':True,'unrelated_tree_not_visited':True})


@pytest.mark.skipif(not hasattr(os,'mkfifo'),reason='platform has no actual POSIX FIFO; no special-file acceptance claim')
def test_inventory_records_special_lock_members_without_opening(tmp_path):
    import stat
    db=SimpleNamespace(db_path=tmp_path/'archive.sqlite3');path=tmp_path/'.document-snapshots/probe.lock';path.parent.mkdir();os.mkfifo(path)
    import subprocess,sys,json
    code='import sys,json;from pathlib import Path;from types import SimpleNamespace;sys.path[:0]=["tests","src"];from test_document_formats_replace import transfer_state;print(json.dumps(transfer_state(SimpleNamespace(db_path=Path(sys.argv[1])))))'
    child=subprocess.run([sys.executable,'-B','-c',code,str(db.db_path)],capture_output=True,text=True,encoding='utf-8',timeout=15,check=True)
    result=json.loads(child.stdout);assert result['.document-snapshots/probe.lock']=={'kind':'special','mode':stat.S_IFIFO}
    observe('shared-inventory-special-lock-control',{'actual_fifo_recorded_without_open':True,'inventory':result})
