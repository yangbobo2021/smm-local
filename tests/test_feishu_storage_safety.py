"""Independent original/new ledgers for interrupted publication and history."""
import json
import shutil

import pytest

from smm_local.archive_access import maintenance_root,save_state,recover_switch,exclusive
from smm_local.archive_protocol import atomic_json
from smm_local.core import Archive
from smm_local.feishu_storage import Storage


def prepared(tmp_path):
    db=Archive(tmp_path/'archive.sqlite3')
    db.create_project('ORIGINAL project')
    root=maintenance_root(db.db_path);work=root/('st_'+'a'*32);work.mkdir(parents=True)
    with db.connect() as con:con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    shutil.copy2(db.db_path,work/'original.sqlite3')
    db.create_project('UNCOMMITTED project')
    with db.connect() as con:con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    return db,root,work


@pytest.mark.parametrize("committed",[False,True])
def test_cleanup_does_not_decide_commit(tmp_path,committed):
    db,root,work=prepared(tmp_path)
    state={'id':work.name,'status':'cleanup_pending','phase':'cleanup_pending','committed':committed,
           'cleanup_pending_bytes':1,'error':{'code':'space','message':'precommit failure'},
           'before_space':{'managed_total_bytes':1}}
    save_state(db.db_path,state)
    with exclusive(db.db_path):recover_switch(db.db_path)
    names={p['name'] for p in db.projects()}
    assert ('UNCOMMITTED project' in names) is committed
    assert 'ORIGINAL project' in names
    task=Storage(db).task(work.name)
    assert task['committed'] is committed and task['status']==('succeeded' if committed else 'failed')
    if committed:
        assert task['after_space']['managed_total_bytes']>0
        assert isinstance(task['net_saved_bytes'],int)
    assert task['phase']=='finished' and task['cleanup_pending_bytes']==0
    assert not work.exists()


def test_current_checkpoint_preserves_task_identity(tmp_path):
    db=Archive(tmp_path/'archive.sqlite3');root=maintenance_root(db.db_path)
    first={'id':'st_'+'1'*32,'token_hash':'first-token','status':'succeeded','phase':'finished','committed':True}
    save_state(db.db_path,first)
    # Exact crash boundary: durable phase decision exists, optional history write did not.
    second={'id':'st_'+'2'*32,'token_hash':'second-token','status':'pending','phase':'pending','committed':False}
    atomic_json(root/'state.json',second)
    assert Storage(db).task(second['id'])==second
    third={'id':'st_'+'3'*32,'token_hash':'third-token','status':'pending','phase':'pending','committed':False}
    save_state(db.db_path,third)
    assert set(Storage(db).tasks())=={first['id'],second['id'],third['id']}
    assert Storage(db).task(second['id'])['token_hash']=='second-token'
