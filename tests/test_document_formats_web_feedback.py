"""Real browser cache explanations and empty-upload batch classification."""
import hashlib
import json
import os
from pathlib import Path
import re
import time
from uuid import uuid4

import pytest

from document_formats_managed_empty_fixture import blank_original
from document_formats_web_helpers import Browser
from document_formats_xlsx_fixture import xlsx_fixture
from document_helpers import observe
from test_document_formats_retry import keep
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), reason='requires actual prepared Chromium')


def projects(server):
    ordinary = server.call('POST', '/projects', {**server.context, 'name': 'feedback ordinary',
        **({'kind': 'ordinary'} if server.owner == 'hub' else {})}).json()
    global_project = (server.call('POST', '/projects/global').json() if server.owner == 'local'
        else server.call('POST', '/projects', {**server.context, 'name': 'feedback global', 'kind': 'global'}).json())
    return [ordinary, global_project]


def publish(server, project, name, raw):
    digest = hashlib.sha256(raw).hexdigest()
    binding = {**server.context, 'project_id': project['id'],
        'project_key': project['stable_key'] if server.owner == 'local' else project['source_key'],
        'name': name, 'submission_id': uuid4().hex, 'bytes': len(raw), 'sha256': digest}
    begin = server.call('POST', '/documents/uploads', binding).json()
    for number, start in enumerate(range(0, len(raw), begin['block_bytes'])):
        part = raw[start:start + begin['block_bytes']]
        server.call('PUT', '/documents/uploads/' + begin['upload_id'] + '/parts/' + str(number),
            raw=part, headers={'X-Chunk-SHA256': hashlib.sha256(part).hexdigest()})
    receipt = server.call('POST', '/documents/uploads/' + begin['upload_id'] + '/commit', server.context).json()
    until = time.monotonic() + 35
    while True:
        entry = next(e for e in server.call('GET', '/documents/library').json() if e['id'] == receipt['document_id'])
        assert entry['latest_attempt']['status'] != 'failed', entry
        if entry['published_snapshot'] and not entry['publication_pending']:
            break
        assert time.monotonic() < until, entry
        time.sleep(.02)
    keep('feedback-inputs/' + name, raw)
    return {'id': entry['id'], 'name': name, 'format': 'xlsx', 'raw': raw, 'sha256': digest, 'entry': entry}


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_web_formula_details_explain_existing_missing_and_empty_caches(tmp_path, owner):
    from playwright.sync_api import expect
    server = Server(tmp_path / owner, owner)
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR', tmp_path / 'evidence'))
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        server.start()
        items = []
        for index, project in enumerate(projects(server)):
            key = owner + 'CacheFeedback' + str(index)
            raw, truth = xlsx_fixture(key, updated=bool(index))
            item = publish(server, project, key + '.xlsx', raw)
            item.update(project=project, truth=truth)
            items.append(item)
        with Browser(server, evidence) as browser:
            for item in items:
                result = browser.search(item['project'], item['truth']['title'])
                assert [h['id'] for h in result['results']] == [item['id']]
                value = browser.read()
                table_id = next(t['table_id'] for t in value['tables'] if t['location']['sheet'] == 'Main')
                browser.table(table_id)
                for coordinate, column in [('D2', 4), ('E2', 5), ('F2', 6)]:
                    expected = item['truth']['sheets']['Main'][coordinate]
                    node = browser.page.locator('#' + browser.prefix + '-table-cells [data-row="2"][data-column="' + str(column) + '"] [data-cell-text]')
                    node.click()
                    details = browser.page.locator('#' + browser.prefix + '-cell-details')
                    expect(details).to_be_visible()
                    shown = json.loads(details.inner_text())
                    browser.screenshot(item['name'] + '-' + coordinate)
                    observe('web-formula-cache-detail', {'owner': owner, 'id': item['id'],
                        'coordinate': coordinate, 'expected': expected, 'visible': shown})
                    assert 'formula' in shown and shown['formula'] == expected['formula']
                    assert 'cache' in shown and shown['cache'] == expected['cache']
                    assert shown['location']['sheet'] == 'Main' and shown['location']['coordinate'] == coordinate
                reader = browser.page.locator('#doc-reader' if owner == 'local' else '#hub-reader')
                expect(reader).to_contain_text(re.compile(r'不[^。；\n]*重算'))
                expect(reader).to_contain_text(re.compile(r'可能[^。；\n]*过期|是否最新[^。；\n]*未知'))
                expect(reader).to_contain_text('无缓存')
                info = browser.info()
                assert info['sha256'] == item['sha256'] and info['available']
                browser.download(browser.page.locator('#' + browser.prefix + '-original-download'), item)
    finally:
        server.stop()


def browser_upload(browser, project, items):
    browser.project(project, library=True)
    prefix = browser.prefix
    field = prefix + '-upload-files'
    browser.page.locator('#' + field).set_input_files([
        {'name': item['name'], 'mimeType': 'application/octet-stream', 'buffer': item['raw']} for item in items])
    browser.page.wait_for_function('''args => !document.getElementById(args.input).disabled
        && document.getElementById(args.box).children.length === args.count
        && !document.getElementById('notice').textContent.includes('正在接收')''',
        arg={'input': field, 'box': prefix + '-upload-results', 'count': len(items)}, timeout=40000)
    notice = browser.page.locator('#notice')
    return {'text': notice.inner_text(), 'class': notice.get_attribute('class'),
        'outcomes': browser.page.locator('#' + prefix + '-upload-results').inner_text()}


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_web_empty_success_counts_as_success_in_complete_and_mixed_batches(tmp_path, owner):
    from playwright.sync_api import expect
    server = Server(tmp_path / owner, owner)
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR', tmp_path / 'evidence'))
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        server.start()
        ordinary, global_project = projects(server)
        with Browser(server, evidence) as browser:
            for mixed, project in [(False, ordinary), (True, global_project)]:
                formats = ['xlsx'] if mixed else ['docx', 'xlsx', 'pdf']
                items = []
                for format in formats:
                    name = owner + ('mixed' if mixed else 'empty') + '.' + format
                    raw = blank_original(format, owner + name)
                    keep('feedback-inputs/' + name, raw)
                    items.append({'name': name, 'format': format, 'raw': raw, 'sha256': hashlib.sha256(raw).hexdigest()})
                submissions = list(items)
                if mixed:
                    submissions.append({'name': owner + '-invalid.docx', 'raw': b'not a Word package'})
                summary = browser_upload(browser, project, submissions)
                entries = server.call('GET', '/documents/library?project_id=' + str(project['id'])).json()
                assert len(entries) == len({e['id'] for e in entries})
                for item in items:
                    entry, = [e for e in entries if e['display_name'] == item['name']]
                    item['id'] = entry['id']
                    assert entry['sha256'] == item['sha256'] and entry['text_length'] == 0
                    assert entry['latest_attempt']['status'] == entry['published_snapshot']['status'] == 'empty-success'
                    assert entry['version'] == entry['processing_version'] == 1
                    row = browser.page.locator('#' + browser.prefix + '-library-list .result').filter(has_text=entry['id'])
                    expect(row).to_have_count(1)
                    browser.download(row.get_by_role('button', name='下载采集原件', exact=True), item)
                browser.screenshot(('mixed' if mixed else 'all-empty') + '-batch-summary')
                observe('web-empty-batch-summary', {'owner': owner, 'mixed': mixed,
                    'project': project, 'entries': entries, 'summary': summary})
                if mixed:
                    assert 'error' in (summary['class'] or '')
                    assert re.search(r'1\s*成功[，,]\s*1\s*失败', summary['text']), summary
                else:
                    assert 'error' not in (summary['class'] or ''), summary
                    assert not re.search(r'[1-9][0-9]*\s*失败', summary['text']), summary
                assert summary['outcomes'].count('空内容成功') == len(items)
    finally:
        server.stop()
