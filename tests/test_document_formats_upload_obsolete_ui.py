"""A removed upload finishes its own outcome without ending its live peers."""
import json
import os
from pathlib import Path
import re
import time
from uuid import uuid4

import pytest

from document_helpers import observe
from document_formats_web_helpers import Browser
from test_document_formats_management import native_input
from test_document_formats_retry import keep
from test_document_formats_received_validation import sha
from test_document_formats_upload_restart import Server
from test_document_formats_web_uploads import verify_original

pytestmark=pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'),reason='requires prepared real Chromium; skipped is not Web acceptance')

def outcome_retired(locator):
    if locator.count()==0:return True
    if locator.count()!=1:return False
    text=locator.inner_text();primary=text.split('：',1)[-1].split(' · ',1)[0].strip()
    reason=re.search('移除|删除|失效|不存在|取代|替代|移出|不在.*项目|不再可用|已取消|removed|deleted|obsolete|cancelled',text,re.I)
    active=re.search(r'pending|processing|publishing|等待|\bready\b|正在|删除中|取消中|处理中',primary,re.I) or primary in {'成功','处理成功','上传成功'}
    return bool(reason) and not active


def test_retired_outcome_observer_rejects_waiting_and_accepts_equivalent_terminal_views():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            page=browser.new_page();target=page.locator('li').filter(has_text='file.docx')
            for status,expected in [('pending',False),('processing',False),('publishing',False),('成功',False),('正在删除',False),('资料已删除',True),('文档不存在',True),('已移除',True),('移除成功',True),('已成功移除',True),('already deleted',True)]:
                page.set_content('<ul><li>file.docx：'+status+' · 资料已移除</li></ul>')
                assert outcome_retired(target) is expected
            page.set_content('<ul><li>peer.docx：pending</li></ul>');assert outcome_retired(target)
            page.set_content('<ul><li>file.docx：pending · 已移除</li><li>file.docx：已移除</li></ul>');assert not outcome_retired(target)
            observe('retired-outcome-observer-controls',{'active_and_success_rejected':5,'equivalent_terminal_accepted':6,'retired_row_removal_accepted':True,'duplicates_rejected':True})
        finally:browser.close()


def send(server,project,name,raw):
    key=project['stable_key'] if server.owner=='local' else project['source_key']
    body={**server.context,'project_id':project['id'],'project_key':key,'name':name,
          'submission_id':uuid4().hex,'sha256':sha(raw),'bytes':len(raw)}
    begun=server.call('POST','/documents/uploads',body).json()
    for index,offset in enumerate(range(0,len(raw),begun['block_bytes'])):
        chunk=raw[offset:offset+begun['block_bytes']]
        server.call('PUT','/documents/uploads/'+begun['upload_id']+'/parts/'+str(index),raw=chunk,headers={'X-Chunk-SHA256':sha(chunk)})
    return server.call('POST','/documents/uploads/'+begun['upload_id']+'/commit',server.context).json()


def await_row(server,ident,status):
    deadline=time.monotonic()+30
    while True:
        rows=server.call('GET','/documents/library').json();own=[r for r in rows if r['id']==ident]
        if own and own[0]['latest_attempt']['status']==status and (status!='ready' or (own[0].get('original_reference') and not own[0].get('publication_pending'))):return own[0]
        assert time.monotonic()<deadline,(ident,status,rows)
        time.sleep(.02)


@pytest.mark.parametrize('owner',['local','hub'])
@pytest.mark.parametrize('removed_index',[0,1])
def test_removed_upload_has_terminal_outcome_and_remaining_batch_can_finish(tmp_path,monkeypatch,owner,removed_index):
    server=Server(tmp_path/owner,owner);gate=tmp_path/'release';gate.touch()
    monkeypatch.setenv('SMM_008_WEB_PROCESSING_GATE',str(gate))
    evidence=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',str(tmp_path)))/'obsolete-upload';evidence.mkdir(parents=True)
    try:
        server.start()
        project=server.call('POST','/projects',{'name':'upload observer'} if owner=='local' else {**server.context,'name':'upload observer','kind':'ordinary'}).json()
        other=server.call('POST','/projects/global').json() if owner=='local' else server.call('POST','/projects',{**server.context,'name':'other','kind':'global'}).json()
        raw,truth=native_input('docx','OBSOLETECONTROL'+owner)
        saved=send(server,project,'control.docx',raw);control=await_row(server,saved['document_id'],'ready')
        stable={'entry':control,'raw':raw,'truth':truth,'format':'docx','sha256':sha(raw),'other':other}
        verify_original(server,stable,project)
        old=server.call('POST','/documents/read',{**server.context,'reference':control['original_reference'],'start':0,'end':control['text_length']}).json()
        gate.unlink();items=[]
        for index in (1,2):
            raw,truth=native_input('docx','OBSOLETETARGET'+owner+str(index));name='waiting-'+str(index)+'.docx'
            items.append({'name':name,'raw':raw,'truth':truth});keep('obsolete-upload/inputs/'+name,raw)
        from playwright.sync_api import expect
        with Browser(server,evidence) as web:
            web.project(project,library=True);prefix=web.prefix
            with web.page.expect_file_chooser() as chooser:web.page.locator('#'+prefix+'-upload-files').click()
            chooser.value.set_files([{'name':i['name'],'mimeType':'application/octet-stream','buffer':i['raw']} for i in items])
            expect(web.page.locator('#'+prefix+'-upload-results li')).to_have_count(2,timeout=15000)
            deadline=time.monotonic()+15
            while True:
                rows=server.call('GET','/documents/library').json();targets={r['display_name']:r for r in rows if r['display_name'] in {i['name'] for i in items}}
                if len(targets)==2:break
                assert time.monotonic()<deadline,rows;web.page.wait_for_timeout(30)
            receipts=[json.loads(web.responses[e['sha256']]) for e in web.events if e['method']=='POST' and e['path'].endswith('/commit')]
            assert len(receipts)==2 and {r['document_id'] for r in receipts}=={r['id'] for r in targets.values()}
            for item in items:
                row=targets[item['name']];receipt,=[r for r in receipts if r['document_id']==row['id']]
                assert row['latest_attempt']['status']=='pending' and row['published_snapshot'] is None
                assert row['version']==row['processing_version']==0
                assert (row['latest_attempt']['capture_id'],row['latest_attempt']['attempt_id'])==(receipt['capture_id'],receipt['attempt_id'])
                item.update(entry=row,receipt=receipt)
            removed_item=items[removed_index];peer=items[1-removed_index]
            removed=removed_item['entry'];key=project['stable_key'] if owner=='local' else project['source_key']
            body={**server.context,'project_id':project['id'],'project_key':key,'expected_version':0,'expected_processing_version':0,
                  'expected_revision':removed['source_revision'],'capture_id':removed['latest_attempt']['capture_id'],'expected_attempt_id':removed['latest_attempt']['attempt_id']}
            server.call('DELETE','/documents/library/'+removed['id'],body)
            assert all(r['id']!=removed['id'] for r in server.call('GET','/documents/library').json())
            first=web.page.locator('#'+prefix+'-upload-results li').filter(has_text=removed_item['name'])
            deadline=time.monotonic()+10
            while not outcome_retired(first):
                assert time.monotonic()<deadline,first.all_text_contents()
                web.page.wait_for_timeout(50)
            second=web.page.locator('#'+prefix+'-upload-results li').filter(has_text=peer['name'])
            expect(second).to_contain_text(re.compile('pending|processing|等待'))
            expect(web.page.locator('#'+prefix+'-upload-files')).to_be_disabled()
            web.screenshot('removed-with-live-peer');gate.touch()
            ready=await_row(server,peer['entry']['id'],'ready')
            assert ready['latest_attempt']['capture_id']==peer['receipt']['capture_id']
            assert ready['latest_attempt']['attempt_id']==peer['receipt']['attempt_id']
            expect(second).to_contain_text('成功',timeout=15000)
            expect(web.page.locator('#'+prefix+'-upload-files')).to_be_enabled(timeout=15000)
            web.screenshot('finished-batch')
            verify_original(server,{'entry':ready,'raw':peer['raw'],'truth':peer['truth'],'format':'docx','sha256':sha(peer['raw']),'other':other},project)
            next_raw,next_truth=native_input('docx','OBSOLETENEXT'+owner)
            web.page.locator('#'+prefix+'-upload-files').set_input_files({'name':'next.docx','mimeType':'application/octet-stream','buffer':next_raw})
            expect(web.page.locator('#'+prefix+'-upload-results li')).to_have_count(1,timeout=15000)
            expect(web.page.locator('#'+prefix+'-upload-results li')).to_contain_text('成功',timeout=30000)
            expect(web.page.locator('#'+prefix+'-upload-files')).to_be_enabled()
            next_row,=[r for r in server.call('GET','/documents/library').json() if r['display_name']=='next.docx']
            verify_original(server,{'entry':next_row,'raw':next_raw,'truth':next_truth,'format':'docx','sha256':sha(next_raw),'other':other},project)
            assert server.call('POST','/documents/read',{**server.context,'reference':control['original_reference'],'start':0,'end':control['text_length']}).json()==old
            verify_original(server,stable,project)
            observe('obsolete-upload-complete',{'owner':owner,'removed':removed,'remaining':ready,'next':next_row,'control':control,'browser_events':web.events})
    finally:
        gate.touch();server.stop()
