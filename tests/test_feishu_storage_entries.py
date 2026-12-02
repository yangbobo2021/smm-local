"""Public CLI and real MCP stdio, with independently calibrated side-effect probes."""
import asyncio
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from smm_local.core import Archive
from smm_local.feishu import Feishu
from test_feishu_storage import legacy_archive
from feishu_storage_actors import audit_environment,calibrate_audit


def tables(db):
    con=sqlite3.connect(db.db_path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        names=con.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        return {name:{'sql':sql,'rows':[list(r) for r in con.execute('SELECT * FROM "'+name.replace('"','""')+'"')]} for name,sql in names}
    finally:con.close()


def test_child_audit_calibration(tmp_path):
    assert calibrate_audit(tmp_path)['status']=='passed'


def test_storage_cli_readonly_status_and_preview(tmp_path):
    db,source,ordinary=legacy_archive(tmp_path)
    Feishu(db)  # The version/legacy registration precedes the read-only observation.
    before=tables(db);env=audit_environment(tmp_path)
    def call(db_path,*args):
        log=tmp_path/('audit-'+db_path.stem+'-'+args[0]+'.jsonl')
        child_env={**env,'SMM_011_AUDIT':str(log)}
        result=subprocess.run([sys.executable,'-X','utf8','-m','smm_local.cli','--db',str(db_path),'feishu','storage',*args],
                              capture_output=True,text=True,encoding='utf-8',timeout=15,env=child_env)
        assert result.returncode==0,result.stderr
        assert not log.exists() or log.read_text()==''
        return json.loads(result.stdout)
    state=call(db.db_path,'status')
    assert state['messages']=={'user':1,'app':1,'system':0,'unknown':0}
    assert state['legacy_protected']==2
    assert tables(db)==before
    preview=call(db.db_path,'preview')
    assert preview['mode']=='lossless' and isinstance(preview['preview_token'],str)
    assert tables(db)==before
    empty_path=tmp_path/'empty.sqlite3';empty_db=Archive(empty_path);Feishu(empty_db)
    empty_before=tables(empty_db)
    empty=call(empty_path,'status')
    assert empty['messages']=={'user':0,'app':0,'system':0,'unknown':0}
    assert empty['tasks']==[]
    assert tables(empty_db)==empty_before


def test_storage_status_real_stdio_readonly(tmp_path):
    db,source,ordinary=legacy_archive(tmp_path);Feishu(db)
    empty_db=Archive(tmp_path/'empty-stdio.sqlite3')
    env=audit_environment(tmp_path)
    async def scenario():
        for target,counts,protected in [(db,{'user':1,'app':1,'system':0,'unknown':0},2),
                                        (empty_db,{'user':0,'app':0,'system':0,'unknown':0},0)]:
            log=tmp_path/(target.db_path.stem+'-mcp-audit.jsonl')
            params=StdioServerParameters(command=sys.executable,args=['-X','utf8','-m','smm_local.mcp_server','--db',str(target.db_path)],
                                        env={**env,'SMM_011_AUDIT':str(log)})
            with (tmp_path/(target.db_path.stem+'-stdio.stderr')).open('w',encoding='utf-8') as stderr:
                async with stdio_client(params,errlog=stderr) as (reader,writer):
                    async with ClientSession(reader,writer) as session:
                        await session.initialize()
                        tools={t.name:t for t in (await session.list_tools()).tools}
                        assert 'get_feishu_storage_status' in tools
                        tool=tools['get_feishu_storage_status']
                        assert tool.annotations.readOnlyHint is True
                        assert tool.annotations.destructiveHint is False
                        assert not {name for name in tools if 'storage' in name}-{'get_feishu_storage_status'}
                        before=tables(target)
                        result=await session.call_tool('get_feishu_storage_status',{})
                        assert not result.isError,result
                        state=json.loads(result.content[0].text)
                        assert state['messages']==counts
                        assert state['legacy_protected']==protected
                        assert state['tasks']==[]
                        assert tables(target)==before
                        assert not log.exists() or log.read_text()==''
    asyncio.run(scenario())
