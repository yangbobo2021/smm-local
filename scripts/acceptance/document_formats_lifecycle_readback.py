"""Real CLI, stdio and Web readbacks of the lifecycle driver's saved states."""
from __future__ import annotations
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json


TEXT = ('origin', 'format', 'version', 'processing_version', 'sha256', 'text_sha256',
        'result_sha256', 'processing_status', 'profile', 'coverage', 'locations', 'tables',
        'text', 'text_length', 'start', 'end', 'start_line', 'end_line')
TABLE = ('origin', 'format', 'version', 'processing_version', 'sha256', 'result_sha256',
         'table_id', 'location', 'rows', 'columns', 'header_rows', 'sheet_state', 'cells',
         'window', 'window_origin', 'header_context')
INFO = ('origin', 'format', 'version', 'processing_version', 'sha256', 'result_sha256', 'available', 'bytes')


def fields(value, keys):
    return {key: value[key] for key in keys if key in value}


def visible_table(browser, table):
    """Verify source information and the displayed row groups/window geometry."""
    from playwright.sync_api import expect
    all_cells = [*table['cells'], *table['header_context']['cells']]
    columns_end = table.get('columns', max((c['column'] + c.get('column_span', 1) - 1 for c in all_cells), default=1)) + 1
    source_rows = table.get('rows', max((c['row'] + c.get('row_span', 1) - 1 for c in all_cells), default=1))
    window = table.get('window', {})
    first_column, last_column = window.get('column_start', 1), window.get('column_end', columns_end)
    details = browser.page.locator('#' + browser.prefix + '-cell-details')
    expect(details).to_have_count(1)

    def section(suffix, values, *, body):
        root = browser.page.locator('#' + browser.prefix + '-' + suffix)
        if body:expect(root).to_be_visible()
        cells = [c for c in values if not c.get('merged_into')
                 and min(c['column'] + c['column_span'], last_column) > max(c['column'], first_column)]
        assert root.locator('[data-row][data-column]').count() == len(cells)
        # Read source-row labels from the actual row groups. Empty source rows
        # may be displayed or omitted; neither requires a particular DOM span.
        rows = []
        for row in root.locator(':scope > tr').all():
            claimed = set(row.locator('[data-row][data-column]').evaluate_all('(nodes)=>nodes.map(n=>Number(n.dataset.row))'))
            axis = row.locator(':scope > th[scope="row"]')
            if axis.count():
                assert axis.count() == 1
                claimed.add(int(axis.inner_text()))
            assert len(claimed) == 1, 'Displayed table row has no unique source coordinate'
            number = claimed.pop()
            assert type(number) is int and 1 <= number <= source_rows
            if body:assert window.get('row_start', 1) <= number < window.get('row_end', source_rows + 1)
            assert not rows or rows[-1] < number, 'Displayed source rows changed order'
            rows.append(number)
        boxes = []
        for cell in cells:
            node = root.locator('[data-row="' + str(cell['row']) + '"][data-column="' + str(cell['column']) + '"]')
            expect(node).to_have_count(1)
            index = rows.index(cell['row'])
            source_coverage = sum(cell['row'] <= row < cell['row'] + cell['row_span'] for row in rows)
            declared = node.evaluate('(node)=>node.rowSpan')
            # HTML clips a rowspan to its own row group; zero means all rows
            # remaining in that group. Equivalent visual spellings are valid.
            effective = min(declared or len(rows) - index, len(rows) - index)
            assert effective == source_coverage, 'Displayed merge covers the wrong source rows'
            start = max(cell['column'], first_column)
            end = min(cell['column'] + cell['column_span'], last_column)
            assert node.evaluate('(node)=>node.colSpan') == end - start
            button = node.locator('[data-cell-text]')
            expect(button).to_be_visible()
            assert button.text_content() == (cell.get('text') or '')
            boxes.append({'cell': cell, 'column_start': start, 'column_end': end})
            button.click()
            expect(details).to_be_visible()
            source = json.loads(details.inner_text())
            for key in ('row', 'column', 'row_span', 'column_span', 'location'):
                if key in cell:assert source.get(key) == cell[key], 'Source cell detail changed: ' + key
        # Clicking details may scroll the page. Measure all cells in one
        # snapshot after those interactions, never mix viewport coordinates.
        rectangles = root.locator('[data-row][data-column]').evaluate_all('''nodes=>nodes.map(node=>{
            const rect=node.getBoundingClientRect();return {row:Number(node.dataset.row),column:Number(node.dataset.column),
                x:rect.x,y:rect.y,right:rect.right,bottom:rect.bottom,width:rect.width,height:rect.height};})''')
        positions = {(value['row'], value['column']): value for value in rectangles}
        for box in boxes:
            position = positions[box['cell']['row'], box['cell']['column']]
            assert position['width'] > 0 and position['height'] > 0
            box.update({key: position[key] for key in ('x', 'y', 'right', 'bottom')})
        # Independent layout relations catch cells shifted while retaining
        # plausible data attributes. Do not compare OS-specific pixel sizes.
        for left in boxes:
            for right in boxes:
                a, b = left['cell'], right['cell']
                if left['column_start'] == right['column_start']:
                    assert abs(left['x'] - right['x']) <= 1, 'Same source column moved horizontally'
                if a['row'] == b['row']:
                    assert abs(left['y'] - right['y']) <= 1, 'Same source row moved vertically'
                columns_overlap = left['column_start'] < right['column_end'] and right['column_start'] < left['column_end']
                if columns_overlap and a['row'] + a['row_span'] <= b['row']:
                    assert left['bottom'] <= right['y'] + 1, 'Source merge overlaps a later cell'
                rows_overlap = a['row'] < b['row'] + b['row_span'] and b['row'] < a['row'] + a['row_span']
                if rows_overlap and left['column_end'] <= right['column_start']:
                    assert left['right'] <= right['x'] + 1, 'Source columns overlap in the displayed grid'
        return boxes

    body = section('table-cells', table['cells'], body=True)
    header = section('table-header', table['header_context']['cells'], body=False)
    # A separately correct header can still be shifted relative to its body.
    # Re-measure both only after ALL clicks, in the same viewport snapshot.
    grid = browser.page.evaluate('''prefix=>{
        const result={cells:[],axes:[]};
        for(const part of ['table-cells','table-header']){
            const group=document.getElementById(prefix+'-'+part);
            for(const node of group.querySelectorAll('[data-row][data-column]')){
                const rect=node.getBoundingClientRect();result.cells.push({part,row:Number(node.dataset.row),
                    column:Number(node.dataset.column),x:rect.x,right:rect.right});
            }
            for(const node of group.querySelectorAll('th[scope="row"]')){
                const rect=node.getBoundingClientRect();result.axes.push({part,x:rect.x,right:rect.right});
            }
        }
        return result;
    }''', browser.prefix)
    positions = {(value['part'],value['row'],value['column']):value for value in grid['cells']}
    for part,boxes in [('table-cells',body),('table-header',header)]:
        for box in boxes:
            value=positions[part,box['cell']['row'],box['cell']['column']]
            box.update(x=value['x'],right=value['right'])
    for heading in header:
        for value in body:
            if heading['column_start'] == value['column_start']:
                assert abs(heading['x']-value['x']) <= 1, 'Header and body source column starts differ'
            if heading['column_end'] == value['column_end']:
                assert abs(heading['right']-value['right']) <= 1, 'Header and body source column ends differ'
            if heading['column_start'] <= value['column_start'] and value['column_end'] <= heading['column_end']:
                assert heading['x'] <= value['x']+1 and value['right'] <= heading['right']+1, 'Body cell moved outside its source header span'
    body_axes=[axis for axis in grid['axes'] if axis['part']=='table-cells']
    header_axes=[axis for axis in grid['axes'] if axis['part']=='table-header']
    for heading in header_axes:
        for value in body_axes:
            assert abs(heading['x']-value['x']) <= 1 and abs(heading['right']-value['right']) <= 1, 'Header and body row axes moved apart'
    label = {'explicit_header': '显式表头', 'first_content_row': '首内容行', 'none': '无表头'}[table['header_context']['role']]
    expect(browser.page.locator('#' + browser.prefix + '-table-meta')).to_contain_text(label)

def failed_detail(probe, item, entry, stage):
    """Inspect the actual visible failure and the exact retry comparison values."""
    from playwright.sync_api import expect
    from document_formats_lifecycle_visual import capture
    from test_document_formats_web_uploads import assert_ui_snapshot
    role = item['role']
    submitted_name = item['label'] + '.' + item['format']
    if entry.get('display_name') is not None:
        assert entry['display_name'] == submitted_name
    # Local files metadata omits the managed display name. The submitted name
    # is an independent expectation for the actual visible library row.
    entry = {**entry, 'display_name': submitted_name}
    with probe.browser(role, stage + '-' + item['label']) as browser:
        browser.project(item['project'], library=True)
        selector = '#doc-library-list .result' if role == 'a' else '#hub-library-list .result'
        owner = 'local' if role == 'a' else 'hub'
        row = assert_ui_snapshot(browser.page, owner, entry, item['format'])
        expect(row.locator(':scope > p').first).to_contain_text(' · 文档 ' + item['id'] + ' · ')
        latest = {key: entry['latest_attempt'][key] for key in ('capture_id', 'attempt_id', 'status', 'config_revision', 'error')}
        assert latest['status'] == 'failed' and latest['error']
        expect(row).to_contain_text('版本 ' + str(entry['version']) + ' · 处理版本 ' + str(entry['processing_version']))
        button = row.get_by_role('button', name='下载采集原件', exact=True)
        if entry['published_snapshot'] is None:
            expect(button).to_be_disabled()
        else:
            expect(button).to_be_enabled()
            browser.download(button, item)
        proof = capture(browser.page, owner, entry, item['format'], browser.evidence / (stage + '-target.png'))
        assert_ui_snapshot(browser.page, owner, entry, item['format'])
        probe.save(stage + '-visible-' + item['label'], {'role': role, 'document_id': item['id'],
            'expected_details': {'published_snapshot': entry['published_snapshot'], 'latest_attempt': latest,
                'retry_target': entry['retry_target']},
            'actual_visible_details_evidence': 'web-visible-row-snapshot observation attachments before and after capture',
            'capture': proof, 'browser_events': browser.events})


def targets(probe):
    from document_formats_installed_lifecycle import snapshot
    projected_rows = probe.request('hub', '/v1/documents/files')
    cases = []
    for original in probe.items:
        item = {**original, 'version': original.get('version', 1), 'processing_version': original.get('processing_version', 1)}
        canonical = snapshot(probe, item)
        if item['role'] == 'a':
            cases.append({'role': 'a', 'remote': False, 'project': item['project'], 'item': item, 'canonical': canonical})
            own = [row for row in projected_rows if row['origin'] == probe.expected_origin(item)]
            if own:
                assert len(own) == 1 and len(own[0]['project_ids']) == 1
                project = {'id': own[0]['project_ids'][0]}
                for role in ('hub', 'a'):
                    cases.append({'role': role, 'remote': role == 'a', 'project': project,
                                  'item': item, 'canonical': canonical})
        else:
            for role in ('hub', 'a'):
                cases.append({'role': role, 'remote': role == 'a', 'project': item['project'],
                              'item': item, 'canonical': canonical})
    for case in cases:
        case['key'] = case['role'] + '-' + ('remote' if case['remote'] else 'native') + '-' + case['item']['id']
    assert len(cases) == len({case['key'] for case in cases})
    return cases


def plans(case):
    canonical = case['canonical']
    result = [({'start': 0, 'end': canonical['hit']['text_length']}, canonical['text'], TEXT),
              ({'view': 'original-info'}, canonical['info'], INFO)]
    for table in canonical['tables']:
        result.append(({'view': 'table', 'table_id': table['table_id'], 'row_start': 1,
            'row_end': table['rows'] + 1, 'column_start': 1, 'column_end': table['columns'] + 1}, table, TABLE))
    return result


def checked_hit(probe, case, result):
    own = [hit for hit in result['results'] if hit['origin'] == probe.expected_origin(case['item'])]
    assert len(own) == 1
    for key in ('origin', 'format', 'version', 'processing_version', 'sha256', 'result_sha256'):
        assert own[0][key] == case['canonical']['hit'][key]
    return own[0]


def mcp_readback(probe, requests):
    def run():
        return asyncio.run(probe.mcp('a', requests))
    if getattr(probe, '_smm_retained_playwright', None) is None:
        return run()
    # Sync Playwright owns the calling thread's event loop while the Hub page
    # stays open. Keep stdio's async subprocess loop on its own thread; finish
    # that batch before the controller proceeds to any other operation.
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix='smm-stdio-readback') as pool:
        return pool.submit(run).result()


def replay(probe, cases, phase, saved=None, *, browsers=None):
    """Each entry uses its own search reference, then that reference after restart."""
    refs = {'cli': {}, 'mcp': {}, 'web': {}}
    for case in cases:
        role, item, key = case['role'], case['item'], case['key']
        args = ['documents', 'search', item['query'], '--scope', 'project',
                '--hub-project-id' if case['remote'] else '--project-id', case['project']['id'], '--limit', 50]
        if role == 'a' and not case['remote']:
            args.append('--local')
        hit = checked_hit(probe, case, probe.cli(role, *args))
        reference = saved['cli'][key] if saved else hit['reference']
        refs['cli'][key] = reference
        for body, expected, keys in plans(case):
            arguments = ['documents', 'read', '--reference', reference]
            for name, value in body.items():
                arguments.extend(['--' + name.replace('_', '-'), value])
            actual = probe.cli(role, *arguments)
            assert fields(actual, keys) == fields(expected, keys), (key, body)
        output = probe.out / (phase + '-cli-' + key + '.' + item['format'])
        downloaded = probe.cli(role, 'documents', 'read', '--reference', reference, '--original-output', output)
        assert output.read_bytes() == item['raw'] and downloaded['sha256'] == item['sha256']
    local = [case for case in cases if case['role'] == 'a']
    requests = [('search_documents', {'query': case['item']['query'], 'scope': 'project', 'limit': 50,
        **({'hub_project_id': case['project']['id']} if case['remote'] else {'project_id': case['project']['id'], 'local': True})})
        for case in local]
    hits = mcp_readback(probe, requests)
    requests, expected = [], []
    for case, result in zip(local, hits, strict=True):
        hit = checked_hit(probe, case, result)
        reference = saved['mcp'][case['key']] if saved else hit['reference']
        refs['mcp'][case['key']] = reference
        for body, wanted, keys in plans(case):
            requests.append(('read_document', {'reference': reference, **body}))
            expected.append((wanted, keys))
    actual = mcp_readback(probe, requests)
    for value, (wanted, keys) in zip(actual, expected, strict=True):
        assert fields(value, keys) == fields(wanted, keys)
    for case in local:
        reference = refs['mcp'][case['key']]
        assert probe.raw_original('a', reference) == case['item']['raw']
        output = probe.out / (phase + '-mcp-' + case['key'] + '.' + case['item']['format'])
        probe.cli('a', 'documents', 'read', '--reference', reference, '--original-output', output)
        assert output.read_bytes() == case['item']['raw']
    for role in ('a', 'hub'):
        retained = browsers is not None and role in browsers
        with (nullcontext(browsers[role]) if retained else probe.browser(role, phase)) as browser:
            event_start = len(browser.events) if retained else 0
            browser.page.locator('#' + browser.prefix + '-limit').select_option('50')
            for case in (case for case in cases if case['role'] == role):
                item, key = case['item'], case['key']
                result = browser.search(case['project'], item['query'], remote=case['remote'])
                hit = checked_hit(probe, case, result)
                reference = saved['web'][key] if saved else hit['reference']
                refs['web'][key] = reference
                selector = '#doc-results .result' if role == 'a' else '#hub-results .result'
                row = browser.page.locator(selector).filter(has_text=item['id'])
                assert row.count() == 1
                default = browser.action('text', row.get_by_role('button', name='读取原文', exact=True).click)
                assert (default['start'], default['end']) == (hit['start'], hit['end'])
                assert default['text'] == case['canonical']['text']['text'][default['start']:default['end']]
                for body, wanted, keys in plans(case):
                    if body.get('view') == 'original-info':
                        value = browser.info()
                    elif body.get('view') == 'table':
                        browser.page.locator('#' + browser.prefix + '-table-select').select_option(body['table_id'])
                        value = browser.table_range((body['row_start'], body['row_end'] - 1,
                            body['column_start'], body['column_end'] - 1))
                        visible_table(browser, wanted)
                    else:
                        value = browser.text_range(body['start'], body['end'])
                        from playwright.sync_api import expect
                        node = browser.page.locator('#doc-reader-text' if role == 'a' else '#hub-read-text')
                        expect(node).to_be_visible()
                        assert node.text_content() == wanted['text']
                    assert fields(value, keys) == fields(wanted, keys), (key, body)
                browser.download(browser.page.locator('#' + browser.prefix + '-original-download'), item)
                if saved:
                    # The page UI has no opaque-reference paste control. Use
                    # this authenticated real browser's same public HTTP route
                    # to read its earlier reference as well as the new UI hit.
                    # No product state/response/DOM is changed by the probe.
                    headers = {'Content-Type': 'application/json', 'X-SMM-UI': '1'}
                    if role == 'hub':
                        headers['Authorization'] = 'Bearer ' + probe.token
                    for body, wanted, keys in plans(case):
                        value = browser.page.evaluate('''async ({url,headers,body})=>{
                            const response=await fetch(url,{method:'POST',headers,body:JSON.stringify(body)});
                            return {status:response.status,value:await response.json()};
                        }''', {'url': probe.path(role, '/documents/read'), 'headers': headers,
                               'body': probe.body(role, reference=reference, **body)})
                        assert value['status'] == 200
                        assert fields(value['value'], keys) == fields(wanted, keys), (key, 'old Web ref', body)
                    value = browser.page.evaluate('''async ({url,headers,body})=>{
                        const response=await fetch(url,{method:'POST',headers,body:JSON.stringify(body)});
                        return {status:response.status,bytes:Array.from(new Uint8Array(await response.arrayBuffer()))};
                    }''', {'url': probe.path(role, '/documents/original'), 'headers': headers,
                           'body': probe.body(role, reference=reference)})
                    assert value['status'] == 200 and bytes(value['bytes']) == item['raw']
                    probe.save(phase + '-old-browser-reference-' + key,
                        {'reference': reference, 'views': [body for body, _, _ in plans(case)],
                         'raw_sha256': item['sha256'], 'transport': 'actual authenticated browser fetch, public read/original API',
                         'fresh_ui_hit_reference': hit['reference'], 'same_reference_required': False})
                browser.screenshot(key + '-verified')
            probe.save(phase + '-browser-' + role, {'events': browser.events[event_start:], 'errors': browser.errors,
                **({'retained_context': True, 'event_start': event_start} if retained else {})})
    probe.save(phase + '-protocol-references', refs)
    return refs
