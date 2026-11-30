"""Exercise the visible Feishu flow with synthetic data; optional Playwright.

Run with PYTHONPATH=src python scripts/acceptance/feishu_web.py --output DIR.
No real Feishu credentials, server writes, or daily SMM instance are used.
"""
import argparse
import json
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from feishu_fixture import Rig
from smm_local.core import Archive
from smm_local.api import create_app
import smm_local.feishu as product


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--browser-channel',default=None);args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='smm-009-web-') as directory:
        root=Path(directory);db=Archive(root/'archive.sqlite3');rig=Rig(db,root/'中文 CLI config');rig.configure()
        original=product.FeishuCLI;product.FeishuCLI=rig.factory
        app=create_app(db,auto_sync=False,sync_on_start=False)
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));port=listener.getsockname()[1];listener.listen()
            server=uvicorn.Server(uvicorn.Config(app,log_level='warning'));thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(channel=args.browser_channel);page=browser.new_page(viewport={'width':1440,'height':1050});page.context.tracing.start(screenshots=True,snapshots=True,sources=True)
                    page.goto(f'http://127.0.0.1:{port}');page.get_by_role('button',name='飞书',exact=True).click()
                    page.screenshot(path=str(out/'01-configured.png'))
                    # IDs are read from the actual UI buttons, never manually invented.
                    page.get_by_role('button',name='刷新会话目录',exact=True).click()
                    page.locator('#feishu').get_by_role('button',name='选择此会话',exact=True).first.click()
                    page.locator('#feishu').get_by_role('button',name='更新/继续',exact=True).first.click()
                    deadline=time.monotonic()+15
                    while time.monotonic()<deadline and rig.manager.status()['sources'][0]['status']!='complete':time.sleep(.05)
                    assert rig.manager.status()['sources'][0]['status']=='complete'
                    page.locator('#feishu-sources').get_by_text('本轮完成',exact=False).wait_for()
                    page.screenshot(path=str(out/'02-updated.png'))
                    page.get_by_role('button',name='检索测试',exact=True).click()
                    page.locator('#query').fill('oakrootunique')
                    page.get_by_role('button',name='搜索',exact=True).click()
                    page.get_by_text('群聊橡树 原始约定 oakrootunique',exact=False).first.wait_for()
                    page.locator('#results').get_by_text('sender-group-a [open_id]',exact=False).wait_for()
                    page.get_by_role('button',name='读取该来源原文',exact=True).first.click()
                    page.get_by_role('button',name='展开飞书上下文',exact=True).first.click()
                    page.get_by_text('独立回复一',exact=False).first.wait_for()
                    assert all(page.locator('#feishu-context-card').get_by_text(text,exact=False).count()==1 for text in ['独立回复一','独立回复二','独立回复三'])
                    page.locator('#feishu-context-card').screenshot(path=str(out/'03-search-context.png'))
                    page.context.tracing.stop(path=str(out/'trace.zip'));browser.close()
                (out/'result.json').write_text(json.dumps({'status':'passed','synthetic':True,'messages':db.status()['messages'],'checks':['directory selection','explicit update','visible search','read','thread context']},ensure_ascii=False))
            finally:
                server.should_exit=True;thread.join(10);product.FeishuCLI=original

if __name__=='__main__':main()
