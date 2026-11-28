"""New-format raw128MiB source budget is separate from the legacy16MiB budget."""
from io import BytesIO
from datetime import datetime
import gzip
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from zipfile import ZipFile, ZIP_STORED

import pytest

from document_helpers import Fixture, observe, deny_source_reads
from document_formats_fixtures import docx_fixture
from test_document_formats_ocr_page_limit import sha
from test_document_formats_retry import keep, child_source_guard, cli, retry_args

pytest.importorskip('defusedxml')
MIB = 1024**2


def padded(raw, size):
    with ZipFile(BytesIO(raw)) as z: files = {n: z.read(n) for n in z.namelist()}
    def build(payload):
        stream = BytesIO()
        with ZipFile(stream, 'w', ZIP_STORED) as z:
            for name, body in files.items(): z.writestr(name, body)
            z.writestr('opaque-budget-padding.bin', payload)
        return stream.getvalue()
    base = build(b'');value = build(b'\0' * (size - len(base)));assert len(value) == size
    with ZipFile(BytesIO(value)) as z: assert sum(n.file_size for n in z.infolist()) < 100*MIB
    return value


def read_complete(f, row, raw, ref=None):
    ref = {'reference': ref or row['original_reference']}
    value = f.read(ref, start=0, end=row['text_length'])
    assert value['sha256'] == sha(raw) and (value['version'], value['processing_version']) == (row['version'], row['processing_version'])
    tables = [f.read(ref, view='table', table_id=t['table_id'], row_start=1, row_end=t['rows']+1,
                     column_start=1, column_end=t['columns']+1) for t in value['tables']]
    info = f.read(ref, view='original-info');assert info['available'] and info['bytes'] == len(raw) and info['sha256'] == sha(raw)
    original = f.client.post('/api/documents/original', json=ref)
    assert original.status_code == 200 and original.content == raw
    keep('source-budget/downloads/' + sha(raw) + '.bin.gz', gzip.compress(original.content, mtime=0))
    return value, tables


@pytest.mark.parametrize('key', ['ALPHABUDGET', 'BETABUDGET'])
def test_new_format_raw_source_budget_names_128mib_and_rejects_whole_refresh(tmp_path, key):
    if shutil.disk_usage(tmp_path).free < 1024**3: pytest.skip('needs1GiB test-only disk headroom')
    f = Fixture(tmp_path);project = f.project(key);other = f.project(key + 'control')
    new_base, new_truth = docx_fixture(key + 'NEW')
    large = padded(new_base, 20*MIB);over = padded(new_base, 20*MIB + 1)
    keep('source-budget/input-exact20MiB.docx.gz', gzip.compress(large, mtime=0))
    keep('source-budget/input-over20MiB.docx.gz', gzip.compress(over, mtime=0))
    positive = f.file('positive/exact.docx', raw=large);positive_source = f.add(positive, projects=[other]);f.refresh(positive_source)
    good, = f.files(positive_source)
    assert good['latest_attempt']['status'] == 'ready' and good['published_snapshot']['raw_bytes'] == 20*MIB
    positive_view = read_complete(f, good, large)
    assert all(w in positive_view[0]['text'] for w in new_truth['words'])
    oversized = f.file('oversize/over.docx', raw=over);oversized_source = f.add(oversized, projects=[other]);f.refresh(oversized_source)
    rejected, = f.files(oversized_source)
    assert '20MiB' in rejected['error'] and rejected.get('published_snapshot') is None and not rejected['original_available']
    assert rejected.get('latest_attempt') is None and rejected.get('retry_target') is None
    with f.db.connect() as c:
        assert c.execute('SELECT count(*) FROM document_captures c JOIN documents d ON d.pk=c.document_pk WHERE d.id=?', (rejected['id'],)).fetchone()[0] == 0
    items = []
    for index in range(7):
        raw, truth = docx_fixture(key + 'OLD' + str(index));path = f.file('source/item' + str(index) + '.docx', raw=raw)
        items.append({'raw': raw, 'truth': truth, 'path': path})
        keep('source-budget/old/' + path.name, raw)
    source = f.add(f.root / 'docs/source', projects=[project]);f.refresh(source)
    overlap = f.add(items[0]['path'], projects=[project]);f.refresh(overlap)
    rows = {Path(row['path']).name: row for row in f.files(source)}
    assert len(rows) == 7
    for item in items:
        item['row'] = rows[item['path'].name]
        item['saved'] = read_complete(f, item['row'], item['raw'])
        assert all(w in item['saved'][0]['text'] for w in item['truth']['words'])
    with f.db.connect() as c:
        before = {t: c.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ('document_captures', 'document_processing_attempts')}
    for item in items: item['path'].write_bytes(large)
    f.refresh(source);failed = f.source(source)
    observe('new-raw-source-whole-rejection', {'source': failed, 'files': f.files(source),
        'actual_source_sizes': [i['path'].stat().st_size for i in items], 'capture_attempt_counts_before': before})
    assert failed['status'] == 'failed'
    assert failed['counts']['candidates'] == 7 and failed['counts']['new_raw_bytes'] == 140*MIB
    assert failed['counts']['billed_bytes'] == 0
    assert '128MiB' in failed['error'], 'new-format raw source failure reports the wrong legacy budget'
    with f.db.connect() as c:
        assert {t: c.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in before} == before
    assert f.search(new_truth['words'][0].split()[0], scope='project', project_id=project, local=True)['results'] == []
    for index, item in enumerate(items):
        row = item['row'];ref = row['original_reference']
        if index == 0:
            value, tables = read_complete(f, row, item['raw'], ref)
            for field in ('text', 'tables', 'locations', 'coverage', 'profile', 'version', 'processing_version', 'sha256', 'result_sha256'):
                assert value[field] == item['saved'][0][field]
            for current, saved in zip(tables, item['saved'][1], strict=True):
                assert {k: v for k, v in current.items() if k != 'source_ids'} == {k: v for k, v in saved.items() if k != 'source_ids'}
        else:
            for fields in ({'view': 'text'}, {'view': 'original-info'},
                           *({'view': 'table', 'table_id': t['table_id']} for t in item['saved'][0]['tables'])):
                response = f.client.post('/api/documents/read', json={'reference': ref, **fields})
                observe('source-budget-oldref-withdrawn', {'id': row['id'], 'fields': fields, 'status': response.status_code})
                assert response.status_code == 400
            assert f.client.post('/api/documents/original', json={'reference': ref}).status_code == 400
    assert read_complete(f, good, large) == positive_view
    observe('new-raw-source-budget-complete', {'key': key, 'budget': 128*MIB, 'actual': 140*MIB,
        'whole_source_failed': failed, 'positive_exact_file': good, 'over_file': rejected,
        'continuous_other_source': overlap['id'], 'target_ids': [i['row']['id'] for i in items]})


@pytest.mark.parametrize('key', ['EXACTALPHA', 'EXACTBETA'])
def test_exact_raw_128mib_then_saved_retry_is_separate_from_over_budget_refresh(tmp_path, monkeypatch, request, key):
    if shutil.disk_usage(tmp_path).free < 1024**3: pytest.skip('needs1GiB test-only disk headroom')
    f = Fixture(tmp_path);p = f.project(key);q = f.project(key + 'control')
    base, truth = docx_fixture(key);large = padded(base, 20*MIB);small = padded(base, 8*MIB)
    over = padded(base, 8*MIB+1)
    for name, raw in [('20MiB', large), ('8MiB', small), ('8MiB-plus-one', over)]:
        keep('source-budget-exact/inputs/' + name + '.docx.gz', gzip.compress(raw, mtime=0))
    paths = [f.file('exact/item' + str(i) + '.docx', raw=large if i < 6 else small) for i in range(7)]
    control_raw, control_truth = docx_fixture(key + 'CONTROL')
    control_source = f.add(f.file('control/independent.docx', raw=control_raw), projects=[q]);f.refresh(control_source)
    control, = f.files(control_source);control_saved = read_complete(f, control, control_raw)
    source = f.add(f.root / 'docs/exact', projects=[p]);f.refresh(source)
    state = f.source(source);rows = f.files(source)
    assert state['status'] == 'ready' and state['counts']['candidates'] == len(rows) == 7
    assert state['counts']['new_raw_bytes'] == sum(path.stat().st_size for path in paths) == 128*MIB
    assert {Path(r['path']).name for r in rows} == {p.name for p in paths}
    per_row = {row['id']: read_complete(f, row, large if Path(row['path']).name != 'item6.docx' else small) for row in rows}
    target = next(r for r in rows if Path(r['path']).name == 'item0.docx')
    assert {os.path.normcase(os.path.abspath(r['path'])) for r in rows} == {os.path.normcase(os.path.abspath(path)) for path in paths}
    assert {str(Path(r['path']).resolve()) for r in rows} == {str(path.resolve()) for path in paths}
    saved = read_complete(f, target, large);old_attempt = target['latest_attempt']['attempt_id']
    paths[-1].write_bytes(over)
    actual_sizes = [path.stat().st_size for path in paths]
    assert sum(actual_sizes) == 128*MIB+1
    # There has been no refresh since the source exceeded its cumulative quota.
    # A one-document saved-byte retry must neither enumerate nor read the source.
    child_log = child_source_guard(tmp_path, paths, monkeypatch)
    enum = tmp_path / 'enumeration-guard';enum.mkdir();flag = enum / 'active'
    monkeypatch.setenv('SMM_008_SOURCE_BUDGET_GUARD', str(enum))
    monkeypatch.setenv('SMM_008_SOURCE_BUDGET_DIRECTORY', str(paths[0].parent))
    with (tmp_path / 'source-audit/sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_source_budget_observer import install\ninstall()\n')
    from document_formats_source_budget_observer import install
    install();request.addfinalizer(lambda: flag.unlink(missing_ok=True));flag.touch()
    # Both directory APIs are real audit events in parent and a fresh child.
    for operation in (os.listdir, lambda p: list(os.scandir(p))):
        assert operation(tmp_path / 'source-audit')
        with pytest.raises(AssertionError, match='unexpectedly enumerated'): operation(paths[0].parent)
    for index, expression in enumerate(('list(__import__("os").scandir(p))', '__import__("os").listdir(p)')):
        accepted = subprocess.run([sys.executable, '-c', 'import sys;p=sys.argv[1];assert ' + expression, str(tmp_path / 'source-audit')], capture_output=True, timeout=10)
        assert accepted.returncode == 0
        observed = subprocess.run([sys.executable, '-c', 'import sys;p=sys.argv[1];' + expression, str(paths[0].parent)], capture_output=True, timeout=10)
        assert observed.returncode != 0 and b'unexpectedly enumerated source' in observed.stderr
        keep('source-budget-exact/enumeration-' + str(index) + '.stderr', observed.stderr)
        observe('source-budget-exact-enumeration-controls', {'index': index, 'expression': expression,
            'allowed': {'argv': accepted.args, 'exit': accepted.returncode, 'stdout': accepted.stdout.decode(), 'stderr': accepted.stderr.decode()},
            'denied': {'argv': observed.args, 'exit': observed.returncode, 'stderr': observed.stderr.decode()}})
    enum_log = enum / 'enumeration.jsonl';enum_before = enum_log.read_bytes();assert len(enum_before.splitlines()) == 4
    allowed = tmp_path / 'allowed-probe';allowed.write_bytes(b'ordinary allowed control')
    positive = subprocess.run([sys.executable, '-c', 'from pathlib import Path;import sys;assert Path(sys.argv[1]).read_bytes()==b"ordinary allowed control"', str(allowed)], capture_output=True, timeout=10)
    negative = subprocess.run([sys.executable, '-c', 'from pathlib import Path;import sys;Path(sys.argv[1]).read_bytes()', str(paths[0])], capture_output=True, timeout=10)
    assert positive.returncode == 0 and negative.returncode != 0 and b'forbidden original source read' in negative.stderr
    keep('source-budget-exact/guard-negative.stderr', negative.stderr)
    child_baseline = child_log.read_bytes();assert len(child_baseline.splitlines()) == 1
    reads = deny_source_reads(monkeypatch, *paths)
    with pytest.raises(AssertionError, match='unexpectedly opened'): paths[0].read_bytes()
    parent_baseline = list(reads);assert len(parent_baseline) == 1
    with f.db.connect() as db:
        before_retry = {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ('document_captures', 'document_processing_attempts')}
    try:
        retried = cli(f, *retry_args(target, target['retry_target']))
        assert enum_log.read_bytes() == enum_before
    finally:
        flag.unlink(missing_ok=True)
    keep('source-budget-exact/enumeration.jsonl', enum_log.read_bytes())
    current = next(r for r in f.files(source) if r['id'] == target['id'])
    assert current['latest_attempt']['attempt_id'] != old_attempt
    assert current['latest_attempt']['status'] == 'ready' and not current['publication_pending']
    with f.db.connect() as db:
        after_retry = {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in before_retry}
    assert after_retry == {**before_retry, 'document_processing_attempts': before_retry['document_processing_attempts'] + 1}
    assert (current['version'], current['processing_version']) == (1, 1)
    assert current['latest_attempt']['capture_id'] == target['latest_attempt']['capture_id']
    after_bundle = read_complete(f, current, large, target['original_reference'])
    for actual, original in zip((after_bundle[0], *after_bundle[1]), (saved[0], *saved[1]), strict=True):
        assert datetime.fromisoformat(actual['captured_at']) >= datetime.fromisoformat(original['captured_at'])
        assert {k: v for k, v in actual.items() if k != 'captured_at'} == {k: v for k, v in original.items() if k != 'captured_at'}
    assert reads == parent_baseline and child_log.read_bytes() == child_baseline
    with f.db.connect() as db:
        before = {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in ('document_captures', 'document_processing_attempts')}
    f.refresh(source);failed = f.source(source)
    assert failed['status'] == 'failed' and '128MiB' in failed['error']
    assert failed['counts']['new_raw_bytes'] == 128*MIB+1 and failed['counts']['candidates'] == 7
    with f.db.connect() as db:
        assert {t: db.execute('SELECT count(*) FROM ' + t).fetchone()[0] for t in before} == before
    assert f.search(truth['words'][0].split()[0], scope='project', project_id=p, local=True)['results'] == []
    for row in rows:
        body = {'reference': row['original_reference']}
        for fields in ({'view': 'text'}, {'view': 'original-info'},
                       *({'view': 'table', 'table_id': t['table_id']} for t in per_row[row['id']][0]['tables'])):
            response = f.client.post('/api/documents/read', json={**body, **fields})
            assert response.status_code == 400
            observe('exact-source-revoked-read', {'id': row['id'], 'fields': fields, 'status': response.status_code, 'response': response.json()})
        response = f.client.post('/api/documents/original', json=body);assert response.status_code == 400
        observe('exact-source-revoked-original', {'id': row['id'], 'status': response.status_code, 'response': response.json()})
    assert read_complete(f, control, control_raw) == control_saved
    assert control_truth['words'][0] in control_saved[0]['text']
    assert reads == parent_baseline and child_log.read_bytes() == child_baseline
    keep('source-budget-exact/child-source-audit.jsonl', child_log.read_bytes())
    observe('exact-source-and-saved-retry-complete', {'key': key, 'exact': state, 'failed': failed,
        'actual_sizes_after': actual_sizes, 'old': target, 'retried': retried, 'new': current,
        'capture_attempt_counts_before_rejected_refresh': before, 'control': control,
        'source_body_reads': reads, 'parent_guard_baseline': parent_baseline, 'child_guard_baseline': child_baseline.decode(),
        'enumeration_baseline': enum_before.decode(), 'source_directory': str(paths[0].parent),
        'actual_source_paths': list(map(str, paths)), 'resolved_source_paths': [str(path.resolve()) for path in paths]})
