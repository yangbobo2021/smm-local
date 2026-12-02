"""Process death and CLI stop use durable barriers and independent contents."""
from feishu_storage_actors import python_argv
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

from smm_local.archive_access import maintenance_root
from feishu_storage_process import prepare,launch,recover,check_content,environment,export_evidence


@pytest.mark.parametrize('phase',['pending','preparing','copying','converting','validating','switching',
    'rename-old','rename-new','committed','verifying','cleanup_pending'])
def test_real_process_restart_decision(tmp_path,phase):
    db,source,ordinary,coord=prepare(tmp_path)
    child,barrier=launch(db,phase,coord)
    try:
        state=json.loads((maintenance_root(db.db_path)/'state.json').read_text(encoding='utf-8'))
        (coord/'phase-state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
        committed=phase in {'committed','verifying','cleanup_pending'}
        assert state['committed'] is committed and state['id']==barrier['task_id']
        assert state['phase']==('switching' if phase.startswith('rename-') else phase)
        child.kill();stdout,stderr=child.communicate(timeout=5)
        (coord/'killed.stdout').write_bytes(stdout);(coord/'killed.stderr').write_bytes(stderr)
        assert child.returncode!=0
        result=recover(db,barrier['task_id'],coord)
        assert result['task']['status']==('succeeded' if committed else 'failed'),result['task']
        assert result['task']['phase']=='finished' and result['task']['cleanup_pending_bytes']==0
        assert result['task']['committed'] is committed
        check_content(result,ordinary)
        assert not (maintenance_root(db.db_path)/barrier['task_id']).exists()
        first=json.dumps(result['task'],sort_keys=True)
        assert json.dumps(recover(db,barrier['task_id'],coord)['task'],sort_keys=True)==first
    finally:
        if child.poll() is None:child.kill();child.communicate(timeout=5)
        export_evidence(coord,'restart-'+phase)


@pytest.mark.parametrize('phase',['converting','committed'])
def test_real_cli_stop_is_bounded(tmp_path,phase):
    db,source,ordinary,coord=prepare(tmp_path)
    child,barrier=launch(db,phase,coord)
    try:
        start=time.monotonic()
        stopped=subprocess.run(python_argv('-m','smm_local.cli','--db',str(db.db_path),'feishu','stop',barrier['task_id']),
            env=environment(),cwd=coord,capture_output=True,timeout=15)
        (coord/'stop.stdout').write_bytes(stopped.stdout);(coord/'stop.stderr').write_bytes(stopped.stderr)
        assert stopped.returncode==0,stopped.stderr
        status=json.loads(stopped.stdout);assert status['cancel_requested'] is True
        if phase=='committed':assert '短切换' in status['stop_disposition']
        (coord/'release').write_text('release',encoding='utf-8')
        stdout,stderr=child.communicate(timeout=30)
        (coord/'stopped.stdout').write_bytes(stdout);(coord/'stopped.stderr').write_bytes(stderr)
        assert child.returncode==0,stderr
        task=json.loads(stdout);assert task['status']==('succeeded' if phase=='committed' else 'stopped'),task
        assert time.monotonic()-start<60
        result=recover(db,barrier['task_id'],coord);check_content(result,ordinary)
        assert not (maintenance_root(db.db_path)/barrier['task_id']).exists()
    finally:
        if child.poll() is None:child.kill();child.communicate(timeout=5)
        export_evidence(coord,'stop-'+phase)
