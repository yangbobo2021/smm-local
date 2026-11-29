"""Source row gaps must not displace visible merged-table columns."""
import json
import os
from pathlib import Path

import pytest

from document_formats_table_fixture import workbook
from document_formats_web_helpers import Browser
from document_helpers import observe
from test_document_formats_retry import keep
from test_document_formats_web_feedback import projects, publish
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), reason='requires prepared real Chromium')


def sparse_workbook(key, dense, continuations):
    values = {(1, 1): key + 'Anchor', (1, 2): key + 'Heading',
              (3, 2): key + 'Third', (4, 1): key + 'FourthA', (4, 2): key + 'FourthB'}
    if dense:
        values[2, 2] = key + 'Second'
    cells = [{'row': r, 'column': c, 'text': value} for (r, c), value in values.items()]
    if continuations:
        cells.extend({'row': row, 'column': 1, 'text': ''} for row in (2, 3))
    raw, _ = workbook([{'name': 'Main', 'merges': ['A1:A3'], 'cells': cells}])
    text = '\n'.join(value for _, value in sorted(values.items()))
    return raw, {'values': values, 'text': text, 'rows': 4, 'columns': 2, 'merge': 'A1:A3'}


def geometry(browser, item, truth, table, label):
    from playwright.sync_api import expect
    prefix = browser.prefix
    expect(browser.page.locator('#' + prefix + '-table-meta')).to_contain_text(table['table_id'])
    fourth = browser.page.locator('#' + prefix + '-table-cells [data-row="4"][data-column="1"] [data-cell-text]')
    expect(fourth).to_have_text(truth['values'][4, 1])
    browser.page.locator('#' + prefix + '-table-cells').scroll_into_view_if_needed()
    records = browser.page.locator('#' + prefix + '-table-cells [data-cell-text]').evaluate_all('''buttons => buttons.map(button => {
        const td = button.closest('td,th'), b = td.getBoundingClientRect();
        return {row:Number(td.dataset.row), column:Number(td.dataset.column), text:button.textContent,
            x:b.x, y:b.y, width:b.width, height:b.height, rowspan:td.rowSpan, colspan:td.colSpan};
    })''')
    browser.page.screenshot(path=str(browser.evidence / (browser.owner + '-' + item['name'] + '-' + label + '.png')), full_page=False)
    expect_values = {key: value for key, value in truth['values'].items()
                     if table['window']['row_start'] <= key[0] < table['window']['row_end']}
    visible = [record for record in records if record['text']]
    assert len(visible) == len(expect_values)
    assert {(r['row'], r['column']): r['text'] for r in visible} == expect_values
    boxes = {chr(64 + r['column']) + str(r['row']): r for r in visible}
    observe('sparse-merge-real-geometry', {'owner': browser.owner, 'id': item['id'], 'phase': label,
        'table': table, 'geometry': records, 'expected_values': [[r, c, text] for (r, c), text in expect_values.items()]})
    assert abs(boxes['B4']['x'] - boxes['B3']['x']) <= 1
    assert abs(boxes['A4']['y'] - boxes['B4']['y']) <= 1
    assert boxes['A4']['x'] < boxes['B4']['x']
    assert boxes['A4']['y'] >= boxes['B3']['y'] + boxes['B3']['height'] - 1
    if 'A1' in boxes:
        assert abs(boxes['A4']['x'] - boxes['A1']['x']) <= 1
        assert abs(boxes['B4']['x'] - boxes['B1']['x']) <= 1
        assert boxes['A4']['y'] >= boxes['A1']['y'] + boxes['A1']['height'] - 1
        browser.page.locator('#' + prefix + '-table-cells [data-row="1"][data-column="1"] [data-cell-text]').click()
        details = json.loads(browser.page.locator('#' + prefix + '-cell-details').inner_text())
        assert (details['row'], details['column'], details['row_span'], details['column_span']) == (1, 1, 3, 1)
        assert details['location']['sheet'] == 'Main' and details['location']['coordinate'] == 'A1'


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('dense', [False, True], ids=['sparse-source-row', 'dense-control'])
@pytest.mark.parametrize('continuations', [False, True], ids=['omitted-empty-continuations', 'stored-empty-continuations'])
def test_web_sparse_rows_preserve_source_merge_and_following_cell_columns(tmp_path, owner, dense, continuations):
    server = Server(tmp_path / owner, owner)
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR', tmp_path / 'evidence')) / owner / str(dense) / str(continuations)
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        server.start()
        items = []
        for group, project in enumerate(projects(server)):
            for number in (1, 2):
                key = owner + ('Dense' if dense else 'Sparse') + ('Stored' if continuations else 'Omitted') + str(group) + str(number)
                raw, truth = sparse_workbook(key, dense, continuations)
                item = publish(server, project, key + '.xlsx', raw)
                item.update(project=project, truth=truth)
                keep('sparse-merge/truth/' + key + '.json', json.dumps({**truth,
                    'values': [[r, c, value] for (r, c), value in truth['values'].items()]}).encode())
                items.append(item)
        with Browser(server, evidence) as browser:
            for item in items:
                truth = item['truth']
                result = browser.search(item['project'], next(iter(truth['values'].values())))
                assert [h['id'] for h in result['results']] == [item['id']]
                value = browser.read()
                assert value['text'] == truth['text']
                summary, = value['tables']
                view = browser.table(summary['table_id'])
                assert (view['rows'], view['columns']) == (4, 2)
                populated = [cell for cell in view['cells'] if cell['text'] not in (None, '')]
                assert len(populated) == len(truth['values'])
                assert {(c['row'], c['column']): c['text'] for c in populated} == truth['values']
                empty = [cell for cell in view['cells'] if cell['text'] in (None, '')]
                assert all((cell['row'], cell['column']) in {(2, 1), (3, 1)} for cell in empty)
                assert len(empty) <= (2 if continuations else 0)
                a1, = [cell for cell in view['cells'] if (cell['row'], cell['column']) == (1, 1)]
                assert (a1['row_span'], a1['column_span']) == (3, 1)
                geometry(browser, item, truth, view, 'default')
                bounded = browser.table_range((3, 4, 1, 2))
                geometry(browser, item, truth, bounded, 'later-window')
                info = browser.info()
                assert info['available'] and info['sha256'] == item['sha256']
                browser.download(browser.page.locator('#' + browser.prefix + '-original-download'), item)
        assert len({i['id'] for i in items}) == 4
    finally:
        server.stop()
