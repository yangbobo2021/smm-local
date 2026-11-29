"""Calibrate lifecycle table observation on real creator pages and source grids."""
import json
import os
from pathlib import Path
import sys

import pytest

from document_formats_fixtures import docx_fixture
from document_formats_table_fixture import workbook
from document_formats_web_helpers import Browser
from document_helpers import observe
from test_document_formats_retry import keep
from test_document_formats_sparse_merge_web import sparse_workbook, geometry
from test_document_formats_web_feedback import projects, publish
from test_document_formats_upload_restart import Server

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/acceptance'))
from document_formats_lifecycle_readback import visible_table

pytestmark = pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), reason='requires prepared real Chromium')


def material(key, variant):
    if variant == 'word-vertical-header':
        raw, _ = docx_fixture(key)
        return raw, 'docx', {'values': {(1, 1): key+'Tall', (1, 2): key+'SecondB', (2, 2): key+'SecondD'},
            'path': 'body/table[2]', 'span': 2, 'anchor': key+'Tall'}
    if variant == 'sparse-vertical':
        raw, truth = sparse_workbook(key, False, False)
        return raw, 'xlsx', {**truth, 'span': 3, 'anchor': key+'Anchor'}
    values = {(1, 1): key+'WideHeading', (2, 1): key+'A', (2, 2): key+'B', (2, 3): key+'C'}
    raw, _ = workbook([{'name': 'Main', 'merges': ['A1:C1'],
        'cells': [{'row': r, 'column': c, 'text': value} for (r,c),value in values.items()]}])
    return raw, 'xlsx', {'values': values, 'span': 1, 'anchor': key+'B'}


def targets(server, variant):
    items = []
    for group, project in enumerate(projects(server)):
        for number in (1, 2):
            key = server.owner + variant.replace('-','') + str(group) + str(number)
            raw, fmt, truth = material(key, variant)
            item = publish(server, project, key+'.'+fmt, raw)
            item.update(project=project, truth=truth)
            keep('lifecycle-table/inputs/'+key+'.'+fmt, raw)
            keep('lifecycle-table/truth/'+key+'.json', json.dumps({**truth,
                'values': [[r,c,v] for (r,c),v in truth['values'].items()]}).encode())
            items.append(item)
    return items


def view(browser, item, variant):
    truth = item['truth']
    hits = browser.search(item['project'], truth['anchor'])
    assert [h['id'] for h in hits['results']] == [item['id']]
    value = browser.read()
    summary = next(t for t in value['tables'] if t['location'].get('path') == truth['path']) if 'path' in truth else value['tables'][0]
    table = browser.table(summary['table_id'])
    assert {(c['row'],c['column']):c['text'] for c in table['cells']} == truth['values']
    first = next(c for c in table['cells'] if (c['row'],c['column']) == (1,1))
    assert first['row_span'] == truth['span']
    if variant == 'clipped-horizontal':
        assert first['column_span'] == 3
        table = browser.table_range((2,2,2,3))
        assert [(c['row'],c['column'])for c in table['cells']] == [(2,2),(2,3)]
        assert table['header_context']['cells'][0]['column_span'] == 3
    return table


@pytest.mark.parametrize('owner', ['local','hub'])
@pytest.mark.parametrize('variant', ['word-vertical-header','sparse-vertical','clipped-horizontal'])
def test_lifecycle_observer_accepts_source_spans_with_real_displayed_rows_and_window(tmp_path, owner, variant):
    server = Server(tmp_path/owner, owner)
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',tmp_path/'evidence'))/owner/variant
    evidence.mkdir(parents=True,exist_ok=True)
    try:
        server.start();items = targets(server,variant)
        with Browser(server,evidence) as browser:
            for item in items:
                table = view(browser,item,variant)
                visible_table(browser,table)
                if variant == 'sparse-vertical':geometry(browser,item,item['truth'],table,'observer-positive')
                # Header source span is preserved by the API/details, while its
                # own row group can contain just one displayed row. Both DOM
                # spellings have the same effective HTML row-group extent.
                header = browser.page.locator('#'+browser.prefix+'-table-header [data-row="1"][data-column="1"]')
                if variant != 'clipped-horizontal':
                    header.evaluate('(node,span)=>node.rowSpan=span',item['truth']['span'])
                    visible_table(browser,table)
                    header.evaluate('(node)=>node.rowSpan=1')
                node = header if variant == 'clipped-horizontal' else browser.page.locator('#'+browser.prefix+'-table-cells [data-row="1"][data-column="1"]')
                prop = 'colSpan' if variant == 'clipped-horizontal' else 'rowSpan'
                original = node.evaluate('(node,prop)=>node[prop]',prop)
                wrong = 3 if variant in ('sparse-vertical','clipped-horizontal') else 1
                node.evaluate('(node,args)=>node[args.prop]=args.value',{'prop':prop,'value':wrong})
                with pytest.raises(AssertionError):visible_table(browser,table)
                node.evaluate('(node,args)=>node[args.prop]=args.value',{'prop':prop,'value':original})
                visible_table(browser,table)
                header_group = browser.page.locator('#'+browser.prefix+'-table-header')
                header_group.evaluate('(node)=>node.style.transform="translateX(80px)"')
                browser.screenshot(item['name']+'-header-shift-bad')
                with pytest.raises(AssertionError):visible_table(browser,table)
                header_group.evaluate('(node)=>node.style.transform=""')
                visible_table(browser,table)
                browser.screenshot(item['name']+'-observer-verified')
                observe('lifecycle-table-observer-source-semantics',{'owner':owner,'variant':variant,
                    'id':item['id'],'table':table,'bad_property':prop,'bad_value':wrong,'restored':original})
    finally:server.stop()


@pytest.mark.parametrize('owner', ['local','hub'])
def test_lifecycle_observer_rejects_literal_source_span_that_shifts_real_rows(tmp_path, owner):
    server = Server(tmp_path/owner,owner)
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',tmp_path/'evidence'))/owner/'literal-source-bad'
    evidence.mkdir(parents=True,exist_ok=True)
    try:
        server.start();items = targets(server,'sparse-vertical')
        with Browser(server,evidence) as browser:
            for item in items:
                table = view(browser,item,'sparse-vertical')
                # Reproduce the old literal-source interpretation in both
                # row groups, without changing expected source values/metadata.
                for part in ('table-header','table-cells'):
                    node = browser.page.locator('#'+browser.prefix+'-'+part+' [data-row="1"][data-column="1"]')
                    node.evaluate('(node)=>node.rowSpan=3')
                browser.screenshot(item['name']+'-literal-source-bad')
                with pytest.raises(AssertionError):visible_table(browser,table)
                observe('lifecycle-table-observer-rejected-shift',{'owner':owner,'id':item['id'],'table':table})
    finally:server.stop()
