"""The real service remains observable while its archive is exclusively leased."""
from feishu_storage_actors import python_argv
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import pytest
from urllib.error import HTTPError

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

from smm_local.service import _request
from smm_local.archive_access import maintenance_root
from smm_local.feishu_storage import Storage
from feishu_storage_process import prepare,environment,check_content,recover,export_evidence
from feishu_storage_service import launch_service,wait_barrier,close_service


@pytest.mark.parametrize('failure',['readiness','enrollment'])
def test_service_launch_failure_cleans_owned_tree(tmp_path,monkeypatch,failure):
    import feishu_storage_service as service
    from document_formats_platform import process_tree,spawn_identity
    from document_formats_exit_observer import waiting_for_owned_exit
    import psutil
    db,source,ordinary,coord=prepare(tmp_path)
    original_popen=service.subprocess.Popen
    original_ready=service.running_service
    owned=[];seen=[]
    def popen(*args,**kwargs):
        child=original_popen(*args,**kwargs)
        owned.append(spawn_identity(psutil.Process(child.pid)))
        return child
    def ready(archive):
        endpoint=original_ready(archive)
        if endpoint:
            seen.extend(process_tree(owned[0]))
            if failure=='readiness':raise RuntimeError('controlled readiness failure')
        return endpoint
    def enroll(child,*args,**kwargs):
        raise RuntimeError('controlled enrollment failure')
    monkeypatch.setattr(service.subprocess,'Popen',popen)
    monkeypatch.setattr(service,'running_service',ready)
    if failure=='enrollment':monkeypatch.setattr(service.OwnedPython,'enroll',enroll)
    with pytest.raises(RuntimeError,match='controlled '+failure+' failure'):
        launch_service(db,coord)
    assert seen and all(not waiting_for_owned_exit(stamp) for stamp in seen)
    for name in ('server.stdout','server.stderr'):(coord/name).unlink()


def test_real_busy_status_cli_http_stdio(tmp_path):
    db,source,ordinary,coord=prepare(tmp_path)
    child,endpoint=launch_service(db,coord);task_id=None
    try:
        preview=_request(endpoint,'/api/feishu/storage/preview',method='POST',data={})
        task=_request(endpoint,'/api/feishu/storage/optimize',method='POST',data={'preview_token':preview['preview_token']})
        task_id=task['id'];wait_barrier(child,coord,task_id)
        def cli(label,*argv):
            result=subprocess.run(python_argv('-m','smm_local.cli','--db',str(db.db_path),*argv),
                cwd=coord,env=environment(),capture_output=True,timeout=15)
            (coord/(label+'.stdout')).write_bytes(result.stdout);(coord/(label+'.stderr')).write_bytes(result.stderr)
            return result
        def busy(value):
            assert value['busy'] is True and value['code']=='archive_busy'
            assert value['messages'] is None
            assert any(t['id']==task_id and t['phase']=='converting' for t in value['tasks'])
        status=cli('cli-status','feishu','storage','status');assert status.returncode==0,status.stderr
        busy(json.loads(status.stdout))
        busy(_request(endpoint,'/api/feishu/storage/status'))
        repeated=cli('cli-repeat','feishu','storage','optimize','--preview-token',preview['preview_token'])
        assert repeated.returncode==0,repeated.stderr
        assert json.loads(repeated.stdout)['id']==task_id
        ordinary_query=cli('cli-search','search','oldhumananchor','--local')
        assert ordinary_query.returncode!=0 and b'archive_busy' in ordinary_query.stderr and b'Traceback' not in ordinary_query.stderr
        try:_request(endpoint,'/api/search',method='POST',data={'query':'oldhumananchor','local':True})
        except HTTPError as error:
            assert error.code==503
            assert json.load(error)['error']['code']=='archive_busy'
        else:raise AssertionError('maintenance was reported as an ordinary empty query')
        async def stdio():
            async with asyncio.timeout(12):
                params=StdioServerParameters(command=sys.executable,args=python_argv('-m','smm_local.mcp_server','--db',str(db.db_path))[1:],env=environment())
                with (coord/'mcp.stderr').open('w',encoding='utf-8') as error:
                    async with stdio_client(params,errlog=error) as (reader,writer):
                        async with ClientSession(reader,writer) as session:
                            await session.initialize()
                            result=await session.call_tool('get_feishu_storage_status',{})
                            assert not result.isError,result
                            value=json.loads(result.content[0].text);busy(value)
                            (coord/'mcp-status.json').write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
        asyncio.run(stdio())
    finally:
        close_service(db,child,coord,task_id)
        if task_id is not None:
            result=recover(db,task_id,coord);check_content(result,ordinary)
            assert result['task']['status']=='stopped' and result['task']['cleanup_pending_bytes']==0
            root=maintenance_root(db.db_path);work=root/task_id
            unexpected=[]
            for path in root.rglob('*'):
                if not path.is_file():continue
                with path.open('rb') as stream:header=stream.read(16)
                if header.startswith((b'SQLite format 3',b'SMMC',b'SMMJ')) or path.name.startswith(('candidate.sqlite3','original.sqlite3')):
                    unexpected.append(str(path.relative_to(root)))
            (coord/'cleanup-observation.json').write_text(json.dumps({'actual_work_exists':work.exists(),'unexpected_data_files':unexpected}),encoding='utf-8')
            assert not work.exists() and unexpected==[]
        export_evidence(coord,'busy-service')
