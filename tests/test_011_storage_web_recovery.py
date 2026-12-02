"""A reloaded browser can recover cleanup and read actual object-shaped errors."""
import json
import os
from pathlib import Path
import socket
import threading
import time

import pytest
import uvicorn

from smm_local.api import create_app
from smm_local.archive_access import maintenance_root
from smm_local.archive_protocol import atomic_json
from smm_local.feishu_cli import FeishuCLI
from smm_local.feishu_storage import Storage
from smm_local.feishu_storage_jobs import StorageJobs
from test_011_storage_cleanup_api import actual_pending_cleanup


@pytest.mark.parametrize('focus',['errors','retry'])
def test_reloaded_storage_page_has_readable_errors_and_cleanup_retry(tmp_path,monkeypatch,focus):
    pw=pytest.importorskip('playwright.sync_api')
    out=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',str(tmp_path/'evidence')))/focus;out.mkdir(parents=True,exist_ok=True)
    with actual_pending_cleanup(tmp_path/'business') as (db,source,ordinary,coord,pending,block,user_ref):
        messages=['测试磁盘空间不足 <b>只显示文字</b>','测试输入版本发生变化','测试旧错误数组信息','测试普通字符串错误']
        values=[{'code':'space','message':messages[0]},json.dumps({'code':'conflict','message':messages[1]}),[{'code':'input','message':messages[2]}],messages[3]]
        root=maintenance_root(db.db_path);(root/'tasks').mkdir(exist_ok=True)
        for i,value in enumerate(values,1):
            tid='st_'+str(i)*32
            atomic_json(root/'tasks'/(tid+'.json'),{'id':tid,'status':'failed','phase':'finished','mode':'lossless','error':value,'cleanup_pending_bytes':0})
        ids=set(Storage(db).tasks());calls=[];runs=[];original=StorageJobs._run
        def no_upstream(*args,**kwargs):calls.append(True);raise AssertionError('Web recovery called upstream')
        def observe(self,task):runs.append(task['id']);return original(self,task)
        monkeypatch.setattr(FeishuCLI,'_run',no_upstream);monkeypatch.setattr(StorageJobs,'_run',observe)
        app=create_app(db,auto_sync=False,sync_on_start=False);errors=[]
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));port=listener.getsockname()[1];listener.listen()
            server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
            thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
            try:
                with pw.sync_playwright() as play:
                    browser=play.chromium.launch(**({'executable_path':os.environ['SMM011_BROWSER_EXECUTABLE']} if os.environ.get('SMM011_BROWSER_EXECUTABLE') else {}))
                    context=browser.new_context(viewport={'width':1440,'height':1200});context.tracing.start(screenshots=True,snapshots=True,sources=True)
                    try:
                        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                        page.goto(f'http://127.0.0.1:{port}');page.locator('nav button[data-tab="feishu"]').click()
                        page.locator('[data-storage-task="'+pending['id']+'"]').wait_for(timeout=3000)
                        page.reload();page.locator('nav button[data-tab="feishu"]').click()
                        target=page.locator('[data-storage-task="'+pending['id']+'"]');target.wait_for(timeout=3000)
                        if focus=='errors':
                            for i,text in enumerate(messages,1):page.locator('[data-storage-task="st_'+str(i)*32+'"]').get_by_text(text,exact=True).wait_for(timeout=2000)
                            assert '[object Object]' not in page.locator('#fs-tasks').inner_text()
                            assert page.locator('#fs-tasks b').count()==0
                            page.locator('#fs-tasks').screenshot(path=str(out/'readable-errors.png'))
                        else:
                            button=target.get_by_role('button',name='重试清理',exact=True);button.wait_for(timeout=2000)
                            target.screenshot(path=str(out/'01-reloaded-pending.png'))
                            path='/api/feishu/storage/task/'+pending['id']+'/cleanup'
                            def click_retry():
                                with page.expect_response(lambda r:r.url.endswith(path)) as event:button.click()
                                response=event.value
                                assert response.status==200 and response.request.post_data_json=={}
                                assert response.json()['id']==pending['id']
                            click_retry()
                            deadline=time.monotonic()+15
                            while Storage(db).task(pending['id']).get('cleanup_requested'):
                                assert time.monotonic()<deadline;page.wait_for_timeout(30)
                            assert Storage(db).task(pending['id'])['status']=='cleanup_pending'
                            block.release();click_retry()
                            while Storage(db).task(pending['id'])['status']!='succeeded':
                                assert time.monotonic()<deadline;page.wait_for_timeout(30)
                            page.locator('#fs-refresh').click();target.get_by_text('成功，已清理 (succeeded)',exact=True).wait_for(timeout=3000)
                            assert target.get_by_role('button',name='重试清理',exact=True).count()==0
                            target.screenshot(path=str(out/'02-same-task-cleaned.png'))
                            assert set(Storage(db).tasks())==ids and runs==[] and not block.work.exists()
                            original_token=json.loads((coord/'inputs.json').read_text())['preview_token']
                            assert original_token not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
                        assert calls==[] and errors==[]
                        (out/'browser-result.json').write_text(json.dumps({'status':'passed','focus':focus,'task_id':pending['id'],'task_ids':sorted(ids),'new_maintenance_runs':runs,'upstream_calls':calls,'page_errors':errors},ensure_ascii=False),encoding='utf-8')
                    finally:
                        context.tracing.stop(path=str(out/'browser-trace.zip'));context.close();browser.close()
            finally:
                server.should_exit=True;thread.join(10);assert not thread.is_alive()
