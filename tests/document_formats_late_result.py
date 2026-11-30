"""Real creator result gate and full independent reads for late-action cases."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

import psutil

from document_helpers import ROOT, observe
from document_formats_platform import utf8_environment, spawn_identity, process_tree, terminate_verified
from document_formats_partial_fixture import partial_pdf
from document_formats_fixtures import docx_fixture
from scripts.acceptance.document_formats_protocol_positions import text_positions, table_positions
from test_document_formats_installed_minimum import assert_complete_source_text
from test_document_formats_retry import ENGINE, DATA, FONT, keep
from test_document_formats_upload_restart import Server


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class LateCreator:
    def __init__(self, tmp_path, owner, monkeypatch):
        self.owner = owner
        self.server = Server(tmp_path / owner, owner)
        if owner == 'hub': self.server.db = self.server.root / 'smm-hub.sqlite3'
        self.gate = self.server.root / 'publication-gate';self.gate.mkdir()
        monkeypatch.setenv('SMM_008_PUBLICATION_GATE', str(self.gate))
        for key in ('SMM_008_WEB_PROCESSING_GATE', 'SMM_008_WEB_READ_ONLY'):
            monkeypatch.delenv(key, raising=False)
        (self.server.hooks / 'sitecustomize.py').write_text(
            'from document_formats_restart_server import install_audit\ninstall_audit()\n'
            'from document_formats_publication_hook import install\ninstall()\n', encoding='utf-8')
        self.prefix = ([sys.executable, '-B', '-m', 'smm_local.cli', '--db', str(self.server.db)]
                       if owner == 'local' else [sys.executable, '-B', '-m', 'smm_hub.cli',
                                                'hub', '--state-dir', str(self.server.root)]) + ['documents']
        self.env = utf8_environment(os.environ, PYTHONPATH=os.pathsep.join(
            [str(self.server.hooks), str(ROOT / 'tests'), str(ROOT / 'src')]),
            SMM_008_RESTART_AUDIT=str(self.server.root / 'cli-audit.jsonl'))
        self.children = [];self.items = [];self.controls = []

    def start(self):
        self.server.start()
        revision = self.cli('processing-status')['config']['revision']
        configured = self.cli('processing-configure', '--expected-revision', revision,
            '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
        assert configured['ocr']['ready']
        with sqlite3.connect(self.server.db.as_uri() + '?mode=ro', uri=True) as connection:
            self.archive_id = json.loads(connection.execute(
                "SELECT value FROM settings WHERE key='archive:identity'").fetchone()[0])
        self.device_id = self.server.context['hub_id'] if self.owner == 'hub' else self.archive_id
        self.projects = ([self.call('POST', '/projects', {'name': 'late ordinary'}),
                          self.call('POST', '/projects/global')]
                         if self.owner == 'local' else [self.call('POST', '/projects',
                             {**self.server.context, 'name': 'late ' + kind, 'kind': kind})
                             for kind in ('ordinary', 'global')])

    def call(self, method, path, body=None):
        return self.server.call(method, path, body).json()

    def cli(self, *args, success=True):
        child, _ = self.start_cli(*args)
        return self.finish_cli(child, success=success)

    def start_cli(self, *args):
        tag = uuid4().hex;out = self.server.root / (tag + '.stdout');err = self.server.root / (tag + '.stderr')
        argv = self.prefix + list(map(str, args))
        with out.open('wb') as a, err.open('wb') as b:
            child = subprocess.Popen(argv, cwd=self.server.root, env=self.env,
                stdout=a, stderr=b, start_new_session=os.name != 'nt')
        stamp = spawn_identity(psutil.Process(child.pid))
        self.children.append({'child': child, 'stamp': stamp, 'out': out, 'err': err})
        return child, stamp

    def finish_cli(self, child, *, success):
        child.wait(timeout=35)
        record, = [r for r in self.children if r['child'] is child]
        out = record['out'].read_bytes();err = record['err'].read_bytes()
        keep('late-result/cli/' + record['out'].name, out)
        keep('late-result/cli/' + record['err'].name, err)
        observe('late-result-cli', {'argv': child.args, 'exit': child.returncode,
            'stdout_sha256': sha(out), 'stderr_sha256': sha(err)})
        assert (child.returncode == 0) if success else child.returncode != 0, err
        return json.loads(out) if success else {'exit': child.returncode, 'stderr': err.decode('utf-8')}

    def library(self):
        return self.call('GET', '/documents/library')

    def entry(self, item):
        rows = [r for r in self.library() if r['id'] == item['id']]
        assert len(rows) == 1
        return rows[0]

    def project(self, item):
        p = item['project']
        return {**self.server.context, 'project_id': p['id'],
                'project_key': p['stable_key'] if self.owner == 'local' else p['source_key']}

    @staticmethod
    def comparison(entry):
        latest = entry['latest_attempt']
        return {'expected_version': entry['version'], 'expected_revision': entry['source_revision'],
                'expected_processing_version': entry['processing_version'],
                'capture_id': latest['capture_id'], 'expected_attempt_id': latest['attempt_id']}

    def material(self, status, key):
        if status == 'ready':
            raw, source = docx_fixture(key)
            truth = {'words': source['words'], 'excluded': source['excluded'],
                'part_positions': source['anchors'], 'tables': [
                    {'rows': max(c[0] + c[3] - 1 for c in cells),
                     'columns': max(c[1] + c[4] - 1 for c in cells), 'cells': cells,
                     'location': {'part': 'word/document.xml', 'path': path}}
                    for cells, path in zip(source['tables'], source['table_paths'])]}
            truth['ordered_groups'] = [[key + 'Before', key + 'Inserted', key + 'After']]
            return raw, truth
        raw, truth = partial_pdf(key, FONT)
        return raw, {'words': [truth['anchor']], 'excluded': [], 'tables': [], 'reason': truth['known_failure']}

    def make_item(self, project, key, status):
        item = {'key': key, 'project': project, 'status': status,
                'format': 'pdf' if status == 'partial' else 'docx',
                'versions': {v: self.material(status, key + 'v' + str(v)) for v in (1, 2, 3)}}
        self.items.append(item)
        for version, (raw, truth) in item['versions'].items():
            keep('late-result/inputs/' + key + '-' + str(version) + '.' + item['format'], raw)
            keep('late-result/truth/' + key + '-' + str(version) + '.json', json.dumps(truth).encode())
        return item

    def upload(self, item, version, *, update=False):
        raw, _ = item['versions'][version]
        body = {**self.project(item), 'submission_id': uuid4().hex,
                'name': item['key'] + '.' + item['format'], 'bytes': len(raw), 'sha256': sha(raw)}
        if update: body.update(document_id=item['id'], **self.comparison(self.entry(item)))
        begin = self.call('POST', '/documents/uploads', body)
        for index, offset in enumerate(range(0, len(raw), begin['block_bytes'])):
            part = raw[offset:offset + begin['block_bytes']]
            self.server.call('PUT', '/documents/uploads/' + begin['upload_id'] + '/parts/' + str(index),
                raw=part, headers={'X-Chunk-SHA256': sha(part)})
        receipt = self.call('POST', '/documents/uploads/' + begin['upload_id'] + '/commit', self.server.context)
        if update: assert receipt['document_id'] == item['id']
        item['id'] = receipt['document_id']
        item.setdefault('capture_raw', {})[receipt['capture_id']] = sha(raw)
        item['last_transfer'] = {'begin': begin, 'body': body, 'receipt': receipt, 'raw': raw}
        return receipt

    def arm(self, item, version):
        (self.gate / 'armed').write_text(sha(item['versions'][version][0]), encoding='utf-8')

    def release(self, marker):
        (self.gate / (marker['attempt_id'] + '.release')).touch()

    def wait_gate(self, item, version, attempt):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            path = self.gate / (attempt + '.json')
            if path.exists():
                marker = json.loads(path.read_bytes())
                assert marker['capture_id'] == self.entry(item)['latest_attempt']['capture_id']
                assert marker['attempt_id'] == attempt and marker['raw_sha256'] == sha(item['versions'][version][0])
                owners = [self.server.serving_stamp]
                for record in self.children:
                    if record['child'].poll() is None: owners.extend(process_tree(record['stamp']))
                assert any(p['pid'] == marker['pid'] and p['created'] == marker['created']
                           and p['argv'] == marker['argv'] for p in owners)
                raw = (self.server.root / '.document-snapshots/results' / marker['result_sha256']).read_bytes()
                assert sha(raw) == marker['result_sha256']
                result = json.loads(raw)
                assert result['status'] == item['status'] == marker['result_status']
                assert result['raw_sha256'] == marker['raw_sha256'] and result['profile'] == marker['profile']
                keep('late-result/results/' + marker['result_sha256'] + '.json', raw)
                observe('late-result-held', marker)
                assert self.entry(item)['publication_pending']
                return marker
            time.sleep(.02)
        raise AssertionError({'missing_gate': attempt, 'entry': self.entry(item)})

    def wait(self, predicate, label):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            value = predicate()
            if value: return value
            time.sleep(.02)
        raise AssertionError(label)

    def published(self, item, receipt, version, processing):
        def done():
            e = self.entry(item);a = e['latest_attempt'];p = e['published_snapshot']
            if a['attempt_id'] == receipt['attempt_id'] and a['status'] == 'failed':
                raise AssertionError({'phase': 'unexpected terminal failure', 'entry': e})
            return e if p and a['attempt_id'] == receipt['attempt_id'] and a['status'] == item['status'] and not e['publication_pending'] and (e['version'], e['processing_version']) == (version, processing) else None
        e = self.wait(done, 'new complete publication did not arrive')
        assert e['published_snapshot']['capture_id'] == receipt['capture_id']
        digest = item['capture_raw'][receipt['capture_id']]
        assert e['published_snapshot']['sha256'] == digest
        item.setdefault('expected_publications', {})[digest] = {
            'capture_id': receipt['capture_id'], 'version': version, 'processing_version': processing}
        return e

    def jobs(self):
        with sqlite3.connect(self.server.db) as c:
            c.row_factory = sqlite3.Row
            names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            return {name: [dict(r) for r in c.execute('SELECT * FROM ' + name + ' ORDER BY rowid')]
                    for name in ('document_upload_jobs', 'hub_document_processing_jobs') if name in names}

    def full(self, item, version, *, reference=None):
        e = self.entry(item);raw, truth = item['versions'][version]
        expected = item['expected_publications'][sha(raw)]
        with sqlite3.connect(self.server.db.as_uri() + '?mode=ro', uri=True) as connection:
            row, = connection.execute('SELECT s.result_sha256 FROM document_snapshot_state s '
                'JOIN documents d ON d.pk=s.document_pk WHERE d.id=? AND s.published_capture=?',
                (item['id'], expected['capture_id'])).fetchall()
        result_bytes = (self.server.root / '.document-snapshots/results' / row[0]).read_bytes()
        result = json.loads(result_bytes)
        assert sha(result_bytes) == row[0] and result['raw_sha256'] == sha(raw)
        keep('late-result/results/' + row[0] + '.json', result_bytes)
        assert result['text_sha256'] == sha(result['text'].encode('utf-8'))
        identity = {'id': item['id'], 'origin': {'device_id': self.device_id,
            'archive_id': self.archive_id, 'document_id': item['id']},
            'version': expected['version'], 'processing_version': expected['processing_version'],
            'sha256': sha(raw), 'text_sha256': result['text_sha256'],
            'result_sha256': sha(result_bytes), 'format': item['format']}
        def matches_identity(value):
            assert all(value[key] == wanted for key, wanted in identity.items())
        reference = reference or e['original_reference'];body = {**self.server.context, 'reference': reference}
        text = self.call('POST', '/documents/read', {**body, 'start': 0, 'end': e['text_length']})
        matches_identity(text)
        assert text['processing_status'] == item['status']
        for field in ('text', 'locations', 'coverage', 'profile'):
            assert text[field] == result[field]
        assert text['tables'] == [{k: v for k, v in t.items() if k != 'cells'} for t in result['tables']]
        assert_complete_source_text(text['text'], truth)
        assert all(word not in text['text'] for word in truth['excluded'])
        text_positions(text, truth)
        if item['status'] == 'partial':
            from reportlab.pdfbase.pdfmetrics import stringWidth
            locs = [loc for loc in text['locations'] if text['text'][loc['start']:loc['end']] == truth['words'][0]]
            assert len(locs) == 1
            loc = locs[0]
            assert (loc['page'], loc['method'], loc['page_width'], loc['page_height']) == (1, 'native', 300, 200)
            wanted = [30 / 300, 90.484 / 200,
                      (30 + stringWidth(truth['words'][0], 'Helvetica', 12)) / 300, 102.484 / 200]
            assert len(loc['bbox']) == 4 and all(abs(a - b) <= .002 for a, b in zip(loc['bbox'], wanted))
        tables = [];used = set()
        for table in text['tables']:
            view = self.call('POST', '/documents/read', {**body, 'view': 'table', 'table_id': table['table_id'],
                'row_start': 1, 'row_end': table['rows'] + 1, 'column_start': 1, 'column_end': table['columns'] + 1})
            matches_identity(view)
            source_table, = [t for t in result['tables'] if t['table_id'] == table['table_id']]
            assert all(view[k] == v for k, v in source_table.items())
            table_positions(view, truth)
            cells = [(c['row'], c['column'], c['text'], c['row_span'], c['column_span']) for c in view['cells']]
            matches = [i for i, t in enumerate(truth['tables']) if (view['rows'], view['columns']) == (t['rows'], t['columns'])
                       and len(cells) == len(t['cells']) and set(cells) == set(t['cells'])
                       and all(view['location'].get(k) == v for k, v in t['location'].items())]
            assert len(matches) == 1 and matches[0] not in used;used.add(matches[0]);tables.append(view)
        assert len(tables) == len(truth['tables'])
        if item['status'] == 'partial':
            assert any(err['page'] == 2 and truth['reason']['reason_contains'] in err['reason'] for err in text['coverage']['errors'])
        info = self.call('POST', '/documents/read', {**body, 'view': 'original-info'})
        matches_identity(info)
        assert info['available'] and info['bytes'] == len(raw) and info['sha256'] == sha(raw)
        assert all(info[k] == text[k] for k in ('id', 'origin', 'version', 'processing_version', 'format'))
        original = self.server.call('POST', '/documents/original', body).content
        assert original == raw;keep('late-result/downloads/' + sha(original), original)
        hits = self.call('POST', '/documents/search', {**self.server.context, 'query': truth['words'][0].split()[0],
            'scope': 'project', 'project_id': item['project']['id'], 'limit': 50,
            **({'local': True} if self.owner == 'local' else {})})['results']
        assert [h['id'] for h in hits] == [item['id']]
        matches_identity(hits[0])
        return {'text': text, 'tables': tables, 'info': info, 'reference': reference, 'original_sha256': sha(original)}

    def close(self):
        (self.gate / 'abort').touch()
        for record in self.children:
            child = record['child']
            if child.poll() is None:
                try: child.wait(timeout=10)
                except subprocess.TimeoutExpired: terminate_verified(process_tree(record['stamp']), owner=child)
        self.server.stop()
