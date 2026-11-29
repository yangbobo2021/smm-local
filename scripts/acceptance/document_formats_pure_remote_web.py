"""Real Local Web with an empty reader: saved Hub/other-device originals.

Source C1 Mac supplement. No product response, parser or source is mocked.
The installed E matrix and pure-remote CLI/API/stdio remain separate evidence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]


def bindings():
    paths = {p for base in ('src', 'tests', 'scripts/acceptance')
             for p in (ROOT / base).rglob('*') if p.is_file() and p.suffix in {'.py', '.html', '.ps1'}}
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def metadata(value, item, expected):
    assert value['id'] == item['hub_id'] and value['origin'] == item['origin']
    assert value['archive_scope'] == 'hub', 'Must actually use saved Hub member, never a Local mirror'
    assert value['version'] == value['processing_version'] == 1
    assert value['format'] == item['format'] and value['sha256'] == item['sha256']
    for key in ('text_sha256', 'result_sha256', 'profile'):
        assert value[key] == expected[key]


def assert_complete_tables(tables, truths):
    """Every independent source table must occur exactly once."""
    from test_document_formats_installed_minimum import source_tables_match
    assert len(tables) == len({t['table_id'] for t in tables}) == len(truths)
    for truth in truths:
        assert sum(source_tables_match(table, truth) and
            all(table['location'].get(k) == v for k, v in truth.get('location', {}).items())
            for table in tables) == 1


def execute(materials_path, browsers, output):
    assert sys.platform == 'darwin' and os.getuid() == os.geteuid() != 0
    output.mkdir(parents=True, exist_ok=False)
    material = json.loads(materials_path.read_text(encoding='utf-8-sig'))
    assert Path(material['font']['path']).is_file() and browsers.is_dir()
    os.environ.update(SMM_008_OCR_EXECUTABLE=material['ocr_executable'],
        SMM_008_OCR_DATA=material['ocr_data_dir'], SMM_008_FONT=material['font']['path'],
        PLAYWRIGHT_BROWSERS_PATH=str(browsers), ACCEPTANCE_EVIDENCE_DIR=str(output / 'observations'))
    sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'src')]
    import pytest
    from playwright.sync_api import expect
    from document_formats_remote_fixture import remote_world
    from document_formats_web_helpers import Browser
    from document_helpers import observe
    from test_document_formats_installed_minimum import assert_complete_source_text, source_tables_match
    from test_document_formats_remote_original import assert_remote_info
    from test_document_formats_web_views import critical_state
    frozen = bindings()
    (output / 'frozen-runner.py').write_bytes(Path(__file__).read_bytes())
    (output / 'source-bindings.json').write_text(json.dumps(frozen, indent=2) + '\n')
    (output / 'fixture').mkdir()
    evidence = output / 'browser'; evidence.mkdir()
    verified = []
    try:
        with pytest.MonkeyPatch.context() as monkeypatch:
            with remote_world(output / 'fixture', monkeypatch) as world:
                assert len(world.items) == 24 and len({tuple(i['origin'].values()) for i in world.items}) == 24
                expected = {}
                for item in world.items:
                    found = world.hub.call('POST', '/documents/search', {**world.hub.context,
                        'query': item['query'], 'scope': 'all', 'limit': 50}).json()
                    assert len(found['results']) == 1
                    target = found['results'][0]
                    assert target['origin'] == item['origin'] and target['text_length'] <= 16000
                    value = world.hub.call('POST', '/documents/read', {**world.hub.context,
                        'reference': target['reference'], 'start': 0, 'end': target['text_length']}).json()
                    # Fixture texts are below the unchanged read ceiling.
                    assert value['end'] == value['text_length'] and value['text_length'] <= 16000
                    assert value['origin'] == item['origin'] and value['sha256'] == item['sha256']
                    assert_complete_source_text(value['text'], item['truth'])
                    expected[item['key']] = value
                world.freeze_query_services()
                env, log, before = world.query_environment()
                assert world.reader.call('GET', '/documents/files').json() == []
                state = {s.root.name: critical_state(s) for s in (world.reader, world.hub)}
                with Browser(world.reader, evidence) as browser:
                    browser.page.locator('#doc-archive-mode').select_option('combined')
                    browser.page.locator('#doc-scope').select_option('all')
                    browser.page.locator('#doc-limit').select_option('50')
                    for item in world.items:
                        canonical = expected[item['key']]
                        browser.page.locator('#doc-query').fill(item['query'])
                        result = browser.action(None, browser.page.locator('#doc-search-submit').click, '/documents/search')
                        assert result['coverage']['hub'] == 'complete' and not result['candidate_failures']
                        assert len(result['results']) == 1
                        hit = result['results'][0]; metadata(hit, item, canonical)
                        shown = browser.read(); metadata(shown, item, canonical)
                        value = browser.text_range(0, canonical['text_length']); metadata(value, item, canonical)
                        for key in ('text', 'text_length', 'tables', 'coverage', 'locations'):
                            assert value[key] == canonical[key]
                        assert_complete_source_text(value['text'], item['truth'])
                        expect(browser.page.locator('#doc-reader-text')).to_have_text(value['text'])
                        for token in (item['sha256'], *item['origin'].values()):
                            expect(browser.page.locator('#doc-reader-meta')).to_contain_text(token)
                        browser.screenshot(item['key'] + '-text')
                        tables = []
                        for summary in value['tables']:
                            browser.table(summary['table_id'])
                            table = browser.table_range((1, summary['rows'], 1, summary['columns']))
                            metadata(table, item, canonical)
                            assert table['table_id'] == summary['table_id'] and table['location'] == summary['location']
                            matches = [t for t in item['truth']['tables'] if source_tables_match(table, t)
                                and all(table['location'].get(k) == v for k, v in t.get('location', {}).items())]
                            assert len(matches) == 1
                            cells = browser.page.locator('#doc-table-cells [data-row][data-column]')
                            expect(cells).to_have_count(len(table['cells']))
                            for cell in table['cells']:
                                node = browser.page.locator('#doc-table-cells [data-row="' + str(cell['row']) + '"][data-column="' + str(cell['column']) + '"]')
                                expect(node).to_have_count(1)
                                assert node.locator('[data-cell-text]').text_content() == cell['text']
                                assert node.evaluate('(e)=>[e.rowSpan,e.colSpan]') == [cell['row_span'], cell['column_span']]
                            tables.append(table)
                        assert_complete_tables(tables, item['truth']['tables'])
                        info = browser.info(); metadata(info, item, canonical); assert_remote_info(info, item, hit)
                        item_for_download = {**item, 'id': item['hub_id']}
                        downloaded_ref = browser.download(browser.page.locator('#doc-original-download'), item_for_download)
                        assert downloaded_ref == hit['reference']
                        browser.screenshot(item['key'] + '-original')
                        observe('pure-remote-web-verified-target', {'key': item['key'], 'kind': item['kind'],
                            'origin': item['origin'], 'project': item['project'], 'hub_id': item['hub_id'],
                            'expected': canonical, 'hit': hit, 'full_text': value, 'full_tables': tables, 'original_info': info})
                        world.query_unchanged(log, before)
                        verified.append(item['key'])
                    assert len(browser.downloads) == 24
                assert world.reader.call('GET', '/documents/files').json() == []
                assert {s.root.name: critical_state(s) for s in (world.reader, world.hub)} == state
                world.query_unchanged(log, before)
                for server in reversed(world.servers):
                    stopped = server.stop()
                    if stopped is not None: assert stopped['forced'] is False
        assert bindings() == frozen
    except BaseException:
        (output / 'failure.txt').write_text(traceback.format_exc()); raise
    (output / 'result.json').write_text(json.dumps({'status': 'passed', 'scope': 'Mac source C1 pure-remote Local Web supplement only, not installed E/H/X/matrix',
        'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
        'actor': {'platform': platform.platform(), 'python': sys.executable, 'uid': os.getuid(), 'euid': os.geteuid()},
        'source_unchanged': True, 'verified_keys': verified, 'empty_reader_before_and_after': True}, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--materials', type=Path, required=True)
    parser.add_argument('--browsers', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    execute(args.materials.resolve(), args.browsers.resolve(), args.output.resolve())
