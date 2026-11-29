"""Complete rectangular scan tables include a single source column."""
import json
import re

import pytest

from document_helpers import observe
from document_formats_late_result import LateCreator, sha
from document_formats_single_column_fixture import scanned_columns
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires prepared real OCR and font')


def normalized(value):
    return re.sub(r'\s+', '', value.replace('\r\n', '\n'))


def assert_box(actual, expected):
    assert len(actual) == 4 and all(0 <= x <= 1 for x in actual)
    assert all(abs(a - b) <= .01 for a, b in zip(actual, expected, strict=True)), (actual, expected)


@pytest.mark.parametrize('owner', ['local', 'hub'])
@pytest.mark.parametrize('columns,narrow', [(1, False), (2, False), (1, True)],
    ids=['single-column', 'two-column-control', 'single-column-narrow'])
def test_clear_scanned_grid_keeps_every_source_row_and_column(tmp_path, owner, columns, narrow, monkeypatch):
    c = LateCreator(tmp_path, owner, monkeypatch)
    try:
        c.start()
        seen = []
        for group, project in enumerate(c.projects):
            for ordinal, key in enumerate((('ALPHA', 'BETA'), ('GAMMA', 'DELTA'))[group]):
                raw, png, truth = scanned_columns(FONT, key, columns, group * 2 + ordinal, narrow=narrow)
                label = owner + '-' + str(columns) + '-' + str(narrow) + '-' + key
                keep('scan-columns/inputs/' + label + '.pdf', raw)
                keep('scan-columns/inputs/' + label + '.png', png)
                keep('scan-columns/truth/' + label + '.json', json.dumps(truth).encode())
                item = {'key': key, 'format': 'pdf', 'project': project, 'status': 'ready', 'versions': {1: (raw, truth)}}
                receipt = c.upload(item, 1)
                entry = c.published(item, receipt, 1, 1)
                body = {**c.server.context, 'reference': entry['original_reference']}
                value = c.call('POST', '/documents/read', {**body, 'start': 0, 'end': entry['text_length']})
                identity = {'id': item['id'], 'origin': {'device_id': c.device_id,
                    'archive_id': c.archive_id, 'document_id': item['id']},
                    'version': 1, 'processing_version': 1, 'sha256': sha(raw), 'format': 'pdf'}
                assert all(value[k] == wanted for k, wanted in identity.items())
                assert normalized(value['text']) == normalized(truth['text'])
                observe('scanned-columns-body', {'owner': owner, 'columns': columns,
                    'truth': truth, 'receipt': receipt, 'entry': entry, 'read': value})
                assert len(value['tables']) == 1
                summary, = value['tables']
                table = c.call('POST', '/documents/read', {**body, 'view': 'table',
                    'table_id': summary['table_id'], 'row_start': 1, 'row_end': 4,
                    'column_start': 1, 'column_end': columns + 1})
                assert all(table[k] == wanted for k, wanted in identity.items())
                assert (table['rows'], table['columns']) == (3, columns)
                assert len(table['cells']) == 3 * columns
                cells = {(cell['row'], cell['column']): cell for cell in table['cells']}
                assert len(cells) == len(table['cells']) and set(cells) == {(r, col) for r in range(1, 4) for col in range(1, columns + 1)}
                for location in (summary['location'], table['location']):
                    assert (location['page'], location['method'], location['page_width'], location['page_height']) == (1, 'ocr', truth['width'], truth['height'])
                    assert_box(location['bbox'], truth['bbox'])
                for expected in truth['cells']:
                    cell = cells[expected['row'], expected['column']]
                    assert normalized(cell['text']) == normalized(expected['text'])
                    assert (cell['row_span'], cell['column_span']) == (1, 1)
                    loc = cell['location']
                    assert (loc['page'], loc['method'], loc['page_width'], loc['page_height']) == (1, 'ocr', truth['width'], truth['height'])
                    assert_box(loc['bbox'], expected['bbox'])
                    hits = c.call('POST', '/documents/search', {**c.server.context, 'query': expected['text'],
                        'scope': 'project', 'project_id': project['id'], 'limit': 50,
                        **({'local': True} if owner == 'local' else {})})['results']
                    own = [hit for hit in hits if hit['id'] == item['id']]
                    assert len(own) == 1 and all(own[0][k] == wanted for k, wanted in identity.items())
                    locs = [loc for loc in own[0]['locations']
                            if normalized(value['text'][loc['start']:loc['end']]) == normalized(expected['text'])]
                    assert len(locs) == 1
                    assert_box(locs[0]['bbox'], expected['bbox'])
                assert table['header_context']['role'] == 'first_content_row'
                assert [(x['row'], x['column'], x['text']) for x in table['header_context']['cells']] == [
                    (1, cell['column'], cell['text']) for cell in truth['cells'] if cell['row'] == 1]
                assert value['processing_status'] == 'ready' and value['coverage']['errors'] == []
                info = c.call('POST', '/documents/read', {**body, 'view': 'original-info'})
                assert info['available'] and info['bytes'] == len(raw) and all(info[k] == wanted for k, wanted in identity.items())
                downloaded = c.server.call('POST', '/documents/original', body).content
                assert downloaded == raw
                keep('scan-columns/downloads/' + label + '.pdf', downloaded)
                observe('scanned-columns-complete', {'owner': owner, 'truth': truth, 'table': table,
                    'original_info': info, 'download_sha256': sha(downloaded)})
                seen.append(item['id'])
        assert len(seen) == len(set(seen)) == 4
    finally:
        audit = c.server.root / 'cli-audit.jsonl'
        if audit.exists():
            keep('scan-columns/' + owner + '/' + str(columns) + '-' + str(narrow) + '/cli-audit.jsonl', audit.read_bytes())
        c.close()
