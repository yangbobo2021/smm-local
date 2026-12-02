"""Runtime bytes must enforce the accepted budget even with ample free space."""
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

import pytest

from smm_local.archive_access import maintenance_root
from smm_local.feishu_storage import Storage,fingerprint
from feishu_storage_process import prepare,launch,export_evidence
from test_feishu_storage_faults import finish,check_original


def test_actual_runtime_growth_exceeding_budget_is_not_published(tmp_path):
    location=os.environ.get('SMM011_BOUNDED_VOLUME')
    if not location:pytest.skip('requires an owned bounded test volume')
    volume=Path(location).resolve();marker=json.loads((volume/'.smm011-volume.json').read_text(encoding='utf-8'))
    assert marker['purpose']=='011 isolated bounded-volume acceptance'
    assert 384*1024**2<=shutil.disk_usage(volume).total<=2*1024**3
    owned=volume/('smm011-budget-'+uuid4().hex);owned.mkdir();child=None
    try:
        db,source,ordinary,coord=prepare(owned/'business');before=fingerprint(db)
        child,barrier=launch(db,'converting',coord)
        task=Storage(db).task(barrier['task_id']);budget=task['execution_budget']['required_free_bytes']
        work=maintenance_root(db.db_path)/task['id'];path=work/'observed-extra-work.bin'
        assert budget<512*1024**2 and shutil.disk_usage(volume).free>budget+32*1024**2
        size=sum(p.stat().st_size for p in work.rglob('*') if p.is_file())
        allocation=budget-size+1;remaining=allocation;chunk=b'W'*(1024*1024)
        with path.open('wb',buffering=0) as stream:
            while remaining:
                written=stream.write(chunk[:min(len(chunk),remaining)]);assert written>0;remaining-=written
            os.fsync(stream.fileno())
        observed=sum(p.stat().st_size for p in work.rglob('*') if p.is_file())
        assert observed>budget and shutil.disk_usage(volume).free>16*1024**2
        result=finish(child,coord)
        assert result['status']=='failed' and result['committed'] is False and result['error']['code']=='space',result
        assert fingerprint(db)==before;check_original(db,source)
        assert not work.exists()
        (tmp_path/'runtime-budget.json').write_text(json.dumps({'accepted_budget':budget,'actual_work_bytes':observed,'task':result}),encoding='utf-8')
    finally:
        if child is not None and child.poll() is None:child.kill();child.communicate(timeout=5)
        shutil.rmtree(owned)
        export_evidence(tmp_path,'runtime-byte-budget')
