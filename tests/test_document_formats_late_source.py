"""A real completed extraction retains any continuous original authorization."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from document_helpers import observe
from document_formats_late_result import LateCreator, sha
from test_document_formats_late_result import retry_args
from test_document_formats_retry import ENGINE, DATA, FONT, keep

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires real prepared OCR assets')


class PathCreator(LateCreator):
    def library(self):
        return self.call('GET', '/documents/files')

    def entry(self, item):
        rows = [r for r in self.library() if r['id'] == item['id']]
        assert rows and len(rows) == len({r['source_id'] for r in rows})
        fields = ('id', 'path', 'version', 'sha256', 'processing_version', 'published_snapshot',
                  'latest_attempt', 'retry_target', 'original_reference', 'original_available')
        expected = {k: rows[0].get(k) for k in fields}
        assert all({k: r.get(k) for k in fields} == expected for r in rows)
        return rows[0]

    def prepare(self, project, key, status):
        item = self.make_item(project, key, status)
        directory = self.server.root / 'sources' / key;directory.mkdir(parents=True)
        path = directory / (key + '.' + item['format']);path.write_bytes(item['versions'][1][0])
        item['path'] = path;item['sources'] = []
        for root in (path, directory):
            source = self.cli('add', root, '--project-id', project['id'])
            self.cli('refresh', '--source-id', source['id']);item['sources'].append(source['id'])
        rows = [r for r in self.library() if Path(r['path']) == path]
        assert len(rows) == 2 and {r['source_id'] for r in rows} == set(item['sources'])
        item['id'] = rows[0]['id'];e = self.entry(item)
        assert (e['version'], e['processing_version']) == (1, 1)
        assert e['latest_attempt']['status'] == status and not e['publication_pending']
        receipt = {'capture_id': e['latest_attempt']['capture_id'], 'attempt_id': e['latest_attempt']['attempt_id']}
        item['capture_raw'] = {receipt['capture_id']: sha(item['versions'][1][0])}
        self.published(item, receipt, 1, 1)
        return item


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_completed_result_can_publish_with_a_surviving_continuous_source(tmp_path, owner, monkeypatch):
    # TC-008-post-result-continuous-source. Existing original authorization only.
    c = PathCreator(tmp_path, owner, monkeypatch)
    monkeypatch.setenv('SMM_008_LATE_SOURCE_ROOT', str(c.server.root))
    c.env['SMM_008_LATE_SOURCE_ROOT'] = str(c.server.root)
    with (c.server.hooks / 'sitecustomize.py').open('a', encoding='utf-8') as hook:
        hook.write('from document_formats_late_source_observer import install\ninstall()\n')
    try:
        c.start();targets = [];controls = []
        for group, project in enumerate(c.projects):
            control = c.prepare(project, owner[0] + 'sc' + str(group), 'ready')
            controls.append((control, c.full(control, 1), deepcopy(c.entry(control))))
            for status in ('ready', 'partial'):
                for index in (1, 2):
                    item = c.prepare(project, owner[0] + 's' + str(group) + status[0] + str(index), status)
                    item['old'] = c.full(item, 1);targets.append(item)
        revision = c.cli('processing-status')['config']['revision']
        c.cli('processing-configure', '--expected-revision', revision, '--ocr-executable', ENGINE,
              '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
        paths = [item['path'] for item in [*targets, *(x[0] for x in controls)]]
        c.env['SMM_008_RESTART_DENY'] = json.dumps(list(map(str, paths)))
        audit = c.server.root / 'cli-audit.jsonl'
        protected = paths[0]
        r = subprocess.run([sys.executable, '-B', '-c', 'from pathlib import Path;import sys;Path(sys.argv[1]).read_bytes()',
                            str(protected)], env=c.env, capture_output=True, timeout=10)
        keep('late-source/deny.stderr', r.stderr)
        assert r.returncode != 0 and b'restart source read denied' in r.stderr
        def source_opens():
            return [json.loads(line) for line in audit.read_bytes().splitlines()
                    if json.loads(line)['event'] == 'open']
        baseline = source_opens()
        (c.server.root / 'late-source-allowed').write_bytes(b'allowed')
        (c.server.root / 'sources' / 'observer-probe.txt').write_bytes(b'protected')
        (c.server.root / 'late-source-protect').touch()
        probe = c.server.client.post('/__test_late_source_probe')
        assert probe.status_code == 200 and probe.json() == {
            'pid': c.server.serving_stamp['pid'], 'blocked': 'source', 'allowed': 'ordinary-file'}
        guard_log = c.server.root / 'late-source-opens.jsonl'
        guard_baseline = guard_log.read_bytes()
        assert len(guard_baseline.splitlines()) == 1
        observe('late-source-server-guard-control', probe.json())
        for path in paths: path.unlink()
        completed = []
        for item in targets:
            target = c.entry(item)['retry_target'];c.arm(item, 1)
            child, _ = c.start_cli(*retry_args(item, target))
            def new_attempt():
                a = c.entry(item)['latest_attempt']
                return a if a['attempt_id'] != target['expected_attempt_id'] else None
            latest = c.wait(new_attempt, 'new real saved-byte retry did not start')
            marker = c.wait_gate(item, 1, latest['attempt_id'])
            assert marker['config_revision'] > revision
            c.server.call('DELETE', '/documents/sources/' + item['sources'][0], c.server.context if owner == 'hub' else None)
            with sqlite3.connect(c.server.db.as_uri() + '?mode=ro', uri=True) as db:
                auth = db.execute('SELECT a.source_id FROM document_capture_authorizations a JOIN document_sources s '
                    'ON s.id=a.source_id AND s.revision=a.revision WHERE a.capture_id=? AND a.active=1',
                    (target['capture_id'],)).fetchall()
            assert auth == [(item['sources'][1],)]
            assert c.entry(item)['latest_attempt']['attempt_id'] == latest['attempt_id']
            c.full(item, 1, reference=item['old']['reference'])
            c.release(marker);result = c.finish_cli(child, success=True)
            receipt = {'capture_id': latest['capture_id'], 'attempt_id': latest['attempt_id']}
            final = c.published(item, receipt, 1, 2)
            assert final['captured_by_source_id'] == item['sources'][1]
            saved = c.full(item, 1);completed.append((item, saved))
            old_body = {**c.server.context, 'reference': item['old']['reference']}
            for fields in ({'view': 'text'}, {'view': 'original-info'},
                           *({'view': 'table', 'table_id': t['table_id']} for t in item['old']['tables'])):
                response = c.server.client.post(c.server.prefix + '/documents/read', json={**old_body, **fields})
                observe('late-source-oldref-rejected', {'fields': fields, 'status': response.status_code})
                assert response.status_code == 400
            response = c.server.client.post(c.server.prefix + '/documents/original', json=old_body)
            observe('late-source-oldraw-rejected', {'status': response.status_code})
            assert response.status_code == 400
            rows = c.library()
            assert {r['source_id'] for r in rows if r['id'] == item['id']} == {item['sources'][1]}
            assert item['sources'][0] not in {s['id'] for s in c.call('GET', '/documents/sources')}
            for control, old, entry in controls:
                assert c.entry(control) == entry and c.full(control, 1, reference=old['reference']) == old
            for other, old in completed: assert c.full(other, 1, reference=old['reference']) == old
            assert source_opens() == baseline
            assert guard_log.read_bytes() == guard_baseline
            observe('post-result-surviving-source', {'owner': owner, 'id': item['id'], 'status': item['status'],
                'source_removed': item['sources'][0], 'source_continuous': item['sources'][1],
                'original_target': target, 'marker': marker, 'final': final, 'cli_result': result})
        assert len({r['id'] for r in c.library()}) == 10
        observe('post-result-surviving-sources-complete', {'owner': owner, 'targets': [i['id'] for i in targets],
            'controls': [i['id'] for i, _, _ in controls]})
    finally:
        audit = c.server.root / 'cli-audit.jsonl'
        if audit.exists(): keep('late-source/cli-audit.jsonl', audit.read_bytes())
        guard_log = c.server.root / 'late-source-opens.jsonl'
        if guard_log.exists(): keep('late-source/server-and-cli-source-guard.jsonl', guard_log.read_bytes())
        c.close()
