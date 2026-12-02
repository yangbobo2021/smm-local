"""Actual browser controls, independent page tokens and visible task outcomes."""
import json
import os
from pathlib import Path
import socket
import threading
import time

import pytest
import uvicorn

from smm_local.api import create_app
from smm_local.feishu_cli import FeishuCLI
from test_feishu_storage import legacy_archive


def test_storage_visible_modes_and_page_tokens(tmp_path,monkeypatch):
    pw=pytest.importorskip('playwright.sync_api')
    db,source,_=legacy_archive(tmp_path)
    calls=[]
    def forbidden(*args,**kwargs):calls.append(args);raise AssertionError('web storage invoked upstream')
    monkeypatch.setattr(FeishuCLI,'_run',forbidden)
    out=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',str(tmp_path/'evidence')));out.mkdir(parents=True,exist_ok=True)
    app=create_app(db,auto_sync=False,sync_on_start=False)
    errors=[]
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));port=listener.getsockname()[1];listener.listen()
        server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
        thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
        try:
            with pw.sync_playwright() as play:
                browser=play.chromium.launch(**({"executable_path":os.environ["SMM011_BROWSER_EXECUTABLE"]} if os.environ.get("SMM011_BROWSER_EXECUTABLE") else {}))
                context=browser.new_context(viewport={'width':1440,'height':1100})
                context.tracing.start(screenshots=True,snapshots=True,sources=True)
                try:
                    a=context.new_page();b=context.new_page()
                    for page in [a,b]:
                        page.on('pageerror',lambda error:errors.append(str(error)))
                        page.goto(f'http://127.0.0.1:{port}')
                        page.locator('nav button[data-tab="feishu"]').click()
                        page.locator('#feishu-storage').wait_for(timeout=2000)
                        assert not page.locator('#fs-retention').is_checked()
                    def preview(page,retention):
                        page.locator('#fs-retention').set_checked(retention)
                        with page.expect_response(lambda r:r.url.endswith('/api/feishu/storage/preview')) as event:
                            page.locator('#fs-preview-button').click()
                        value=event.value.json()
                        assert value['mode']==('retention' if retention else 'lossless')
                        page.locator('#fs-preview').get_by_text('同时缩减旧机器人内容' if retention else '仅无损优化',exact=False).wait_for()
                        assert page.locator('#fs-execute').is_enabled()
                        visible=page.locator('#fs-preview').inner_text()
                        assert str(value['space']['required_free_bytes']) in visible
                        assert str(value['impact']['protected_messages']) in visible
                        assert value['warning'] in visible
                        assert page.locator('#fs-preview-details').inner_text().find('protected_messages')>=0
                        return value['preview_token']
                    ta=preview(a,False);tb=preview(b,True);assert ta!=tb
                    a.locator('#feishu-storage').screenshot(path=str(out/'01-lossless-preview.png'))
                    b.locator('#feishu-storage').screenshot(path=str(out/'02-retention-preview.png'))
                    def execute(page,token,mode):
                        with page.expect_response(lambda r:r.url.endswith('/api/feishu/storage/optimize')) as event:
                            page.locator('#fs-execute').click()
                        response=event.value
                        assert response.request.post_data_json=={'preview_token':token}
                        assert response.status==200,response.text()
                        task=response.json();assert task['mode']==mode
                        target=page.locator('[data-storage-task="'+task['id']+'"]')
                        deadline=time.monotonic()+30
                        while 'succeeded' not in target.inner_text():
                            assert time.monotonic()<deadline,target.inner_text()
                            page.wait_for_timeout(100)
                        target.screenshot(path=str(out/('03-'+mode+'-succeeded.png')))
                        assert page.locator('#fs-execute').is_disabled()
                        return task['id']
                    with a.expect_response(lambda r:r.url.endswith('/api/feishu/storage/optimize')) as rejected:
                        a.locator('#fs-execute').click()
                    assert rejected.value.request.post_data_json=={'preview_token':ta}
                    assert rejected.value.status==409
                    a.wait_for_function("document.getElementById('fs-execute').disabled")
                    assert a.request.get(f'http://127.0.0.1:{port}/api/feishu/storage/status').json()['tasks']==[]
                    a.locator('#feishu-storage').screenshot(path=str(out/'02-stale-preview-rejected.png'))
                    ta=preview(a,False);task_a=execute(a,ta,'lossless')
                    assert {m['feishu']['message_id']:m['text'] for m in db.read(source['conversation_id'])['messages']}=={
                        'legacy-user':'长用户 oldhumananchor '*1500,'legacy-app':'旧机器人 oldbotanchor '*1500}
                    tb=preview(b,True);task_b=execute(b,tb,'retention');assert task_a!=task_b
                    assert {m['feishu']['message_id']:m['text'] for m in db.read(source['conversation_id'])['messages']}=={
                        'legacy-user':'长用户 oldhumananchor '*1500,'legacy-app':('旧机器人 oldbotanchor '*1500)[:300]}
                    assert calls==[] and errors==[]
                    (out/'browser-result.json').write_text(json.dumps({'status':'passed','requests_bound_to_shown_tokens':True,'upstream_calls':calls,'page_errors':errors,'tasks':[task_a,task_b]},ensure_ascii=False),encoding='utf-8')
                finally:
                    context.tracing.stop(path=str(out/'browser-trace.zip'));context.close();browser.close()
        finally:
            server.should_exit=True;thread.join(10)
            assert not thread.is_alive()
