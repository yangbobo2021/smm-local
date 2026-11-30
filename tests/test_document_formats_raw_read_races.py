"""Real mutations after the first raw read cannot produce an authorized capture."""
from copy import deepcopy
import gzip
import os
from pathlib import Path
import subprocess
import sys

import pytest

from document_helpers import Fixture, observe, fingerprint
from document_formats_fixtures import docx_fixture
from test_document_formats_source_budget import padded, read_complete
from test_document_formats_retry import keep
from test_document_formats_installed_minimum import assert_complete_source_text
from scripts.acceptance.document_formats_protocol_positions import text_positions, table_positions

pytestmark = pytest.mark.skipif(os.name != 'posix', reason='actual ordinary POSIX descriptor/path race; not a Windows sharing/ACL claim')


def checked_bundle(f, row, raw, source):
    value, tables = read_complete(f, row, raw)
    truth = {**source, 'ordered_groups': [source['body_order']], 'part_positions': source['anchors']}
    assert_complete_source_text(value['text'], truth);text_positions(value, truth)
    assert not any(word in value['text'] for word in source['excluded'])
    assert value['id'] == row['id'] and value['format'] == 'docx'
    assert len(tables) == len(source['tables']) == 3
    assert {t['location']['path'] for t in tables} == set(source['table_paths'])
    for table in tables:
        expected = source['tables'][source['table_paths'].index(table['location']['path'])]
        assert (table['rows'], table['columns']) == (max(c[0]+c[3]-1 for c in expected), max(c[1]+c[4]-1 for c in expected))
        cells = [(c['row'], c['column'], c['text'], c['row_span'], c['column_span']) for c in table['cells']]
        assert len(cells) == len(expected) and set(cells) == set(expected)
        assert table['id'] == row['id'] and table['origin'] == value['origin']
        assert table['location']['part'] == 'word/document.xml';table_positions(table, truth)
    return value, tables


def source_snapshot(path):
    state = path.lstat()
    result = {'inode': state.st_ino, 'device': state.st_dev, 'mode': state.st_mode,
        'bytes': state.st_size, 'mtime_ns': state.st_mtime_ns, 'is_link': path.is_symlink()}
    if result['is_link']: result['target'] = os.readlink(path)
    else: result.update(fingerprint(path))
    return result


@pytest.mark.parametrize('action', ['in-place', 'replace-same-size-time', 'leaf-link'])
def test_new_format_raw_reads_reject_actual_changes_after_first_block(tmp_path, monkeypatch, action):
    f = Fixture(tmp_path);p = f.project(action);q = f.project('independent control')
    control_raw, control_truth = docx_fixture('RACECONTROL')
    control_source = f.add(f.file('control/unchanged.docx', raw=control_raw), projects=[q]);f.refresh(control_source)
    control, = f.files(control_source);saved_control = checked_bundle(f, control, control_raw, control_truth)
    outside = tmp_path/'outside';outside.mkdir();items = []
    for key in ('RACEALPHA', 'RACEBETA'):
        old, truth = docx_fixture(key+'OLD');new, new_truth = docx_fixture(key+'NEW');replacement, _ = docx_fixture(key+'REPLACED')
        new = padded(new, 256*1024);replacement = padded(replacement, 256*1024)
        path = f.file('targets/'+key+'.docx', raw=old)
        external = outside/(key+'.docx');external.write_bytes(replacement)
        items.append({'key': key, 'path': path, 'old': old, 'old_truth': truth, 'new': new,
            'truth': new_truth, 'replacement': replacement, 'external': external})
        for label, body in [('old', old), ('new', new), ('replacement', replacement)]:
            keep('raw-race/inputs/'+key+'-'+label+'.docx.gz', gzip.compress(body, mtime=0))
    source = f.add(f.root/'docs/targets', projects=[p]);f.refresh(source)
    original = {Path(r['path']).name: r for r in f.files(source)}
    assert len(original) == 2
    for item in items:
        item['row'] = original[item['path'].name]
        item['saved'] = checked_bundle(f, item['row'], item['old'], item['old_truth'])
        assert all(w in item['saved'][0]['text'] for w in item['old_truth']['words'])
        item['path'].write_bytes(item['new']);item['expected'] = item['path'].stat()
    outside_before = {str(p): fingerprint(p) for p in outside.iterdir()}
    with f.db.connect() as db:
        before = {name: db.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in ('document_captures', 'document_processing_attempts')}
        before_rows = {name: [dict(row) for row in db.execute('SELECT * FROM '+name+' ORDER BY id')] for name in before}
    original_read = os.read;events = [];seen = set()
    def observed_read(fd, size):
        actual = original_read(fd, size)
        info = os.fstat(fd)
        matched = [i for i in items if (i['expected'].st_dev, i['expected'].st_ino) == (info.st_dev, info.st_ino)]
        if not matched or matched[0]['key'] in seen: return actual
        item, = matched;seen.add(item['key']);path = item['path'];expected = item['expected']
        position = os.lseek(fd, 0, os.SEEK_CUR)
        assert len(actual) == 65536 and 0 < position < expected.st_size
        if action == 'in-place':
            with path.open('r+b') as output:
                output.seek(70000);output.write(b'changed after a real first block')
            os.utime(path, ns=(expected.st_atime_ns, expected.st_mtime_ns+1_000_000_000))
        elif action == 'replace-same-size-time':
            ready = tmp_path/(item['key']+'.replacement');ready.write_bytes(item['replacement'])
            os.utime(ready, ns=(expected.st_atime_ns, expected.st_mtime_ns));os.replace(ready, path)
            assert path.stat().st_ino != expected.st_ino and path.stat().st_mtime_ns == expected.st_mtime_ns
        else:
            path.unlink();path.symlink_to(item['external'])
            assert path.is_symlink()
        now = path.stat()
        item['after_injected_mutation'] = source_snapshot(path)
        if not path.is_symlink(): keep('raw-race/injected/'+item['key']+'.docx.gz', gzip.compress(path.read_bytes(), mtime=0))
        event = {'key': item['key'], 'fd': fd, 'returned_first_bytes': len(actual), 'position': position,
            'old_inode': expected.st_ino, 'descriptor_inode_after': os.fstat(fd).st_ino,
            'path_inode_after': now.st_ino, 'before_size': expected.st_size, 'after_size': now.st_size,
            'before_mtime_ns': expected.st_mtime_ns, 'after_mtime_ns': now.st_mtime_ns,
            'leaf_is_link': path.is_symlink(), 'action': action}
        events.append(event);observe('raw-race-real-mutation', event)
        return actual
    starts = [];original_popen = subprocess.Popen
    def observed_start(*args, **kwargs):
        child = original_popen(*args, **kwargs);starts.append({'argv': child.args, 'pid': child.pid});return child
    with monkeypatch.context() as hooks:
        hooks.setattr(os, 'read', observed_read);hooks.setattr(subprocess, 'Popen', observed_start)
        probe = subprocess.run([sys.executable, '-c', 'print("spawn-observer-ready")'], capture_output=True, timeout=10)
        assert probe.returncode == 0 and probe.stdout == b'spawn-observer-ready\n' and len(starts) == 1
        start_baseline = deepcopy(starts)
        f.refresh(source)
        assert starts == start_baseline
    assert seen == {i['key'] for i in items} and len(events) == 2
    with f.db.connect() as db:
        assert {name: db.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in before} == before
        after_rows = {name: [dict(row) for row in db.execute('SELECT * FROM '+name+' ORDER BY id')] for name in before}
        assert after_rows == before_rows
    failed = f.source(source);rows = f.files(source)
    assert failed['status'] == 'partial' and failed['error'] is None
    assert failed['counts']['failed'] == 2 and failed['counts']['ready'] == 0
    assert {r['id'] for r in rows} == {i['row']['id'] for i in items}
    for row in rows:
        assert row['status'] == 'failed' and '读取期间' in row['error']
        old = next(i for i in items if i['row']['id'] == row['id'])
        for fields in ({'view': 'text'}, {'view': 'original-info'},
                       *({'view': 'table', 'table_id': t['table_id']} for t in old['saved'][0]['tables'])):
            denied = f.client.post('/api/documents/read', json={'reference': old['row']['original_reference'], **fields})
            assert denied.status_code == 400;observe('raw-race-old-read', {'id': row['id'], 'fields': fields, 'status': denied.status_code, 'response': denied.json()})
        denied = f.client.post('/api/documents/original', json={'reference': old['row']['original_reference']})
        assert denied.status_code == 400;observe('raw-race-old-original', {'id': row['id'], 'status': denied.status_code, 'response': denied.json()})
    assert {str(p): fingerprint(p) for p in outside.iterdir()} == outside_before
    for item in items: assert source_snapshot(item['path']) == item['after_injected_mutation']
    assert checked_bundle(f, control, control_raw, control_truth) == saved_control
    for item in items:
        if item['path'].is_symlink(): item['path'].unlink()
        item['path'].write_bytes(item['new'])
    f.refresh(source);recovered = f.files(source)
    assert f.source(source)['status'] == 'ready' and len(recovered) == 2
    for row in recovered:
        item = next(i for i in items if str(i['path']) == row['path'])
        assert row['version'] == row['processing_version'] == 2
        value, _ = checked_bundle(f, row, item['new'], item['truth'])
        assert all(word in value['text'] for word in item['truth']['words'])
        assert f.client.post('/api/documents/read', json={'reference': item['row']['original_reference']}).status_code == 400
    assert checked_bundle(f, control, control_raw, control_truth) == saved_control
    observe('raw-race-complete', {'action': action, 'mutations': events, 'failed_source': failed,
        'counts_before': before, 'capture_attempt_rows_before': before_rows, 'capture_attempt_rows_after': after_rows,
        'source_state_after_injection': {item['key']: item['after_injected_mutation'] for item in items},
        'recovered': recovered, 'control': control, 'observed_spawns_in_fault_window': starts})
