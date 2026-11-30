"""Real Chromium/HTTP calibration; these controls do not certify a service."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import sys
from threading import Thread
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/acceptance'))
from document_formats_browser_session import retained_hub_browser
from document_formats_web_helpers import Browser
from document_helpers import observe

pytestmark = pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), reason='requires actual prepared Chromium')
TOKEN = '008-calibration-only-credential'
HTML = b'<!doctype html><title>Credential observation calibration</title><input id="credential" type="file"><div id="workspace">Component calibration, not SMM business</div>'


class CalibrationProbe:
    def __init__(self, port, evidence):
        self.server = SimpleNamespace(owner='hub', port=port, prefix='/v1', token=TOKEN)
        self.evidence, self.records = evidence, {}

    def browser(self, role, phase):
        assert role == 'hub'
        folder = self.evidence / phase
        folder.mkdir(parents=True)
        return Browser(self.server, folder)

    def save(self, label, value):
        assert label not in self.records
        self.records[label] = value
        (self.evidence / (label + '.json')).write_text(json.dumps(value, indent=2), encoding='utf-8')


def evidence_directory_name(nodeid):
    # Native Windows ACL tools also visit these artifacts during cleanup.
    return 'control-'+hashlib.sha256(nodeid.encode('utf-8')).hexdigest()[:24]


def test_calibration_directory_names_are_short_stable_and_distinct():
    labels=['x'*300+'alpha','x'*300+'beta']
    names=[evidence_directory_name(label) for label in labels]
    assert len(set(names))==2 and names[0]==evidence_directory_name(labels[0])
    assert all(len(name)<=40 and name.isascii() and all(c.isalnum() or c=='-' for c in name) for name in names)


@pytest.fixture
def calibration(tmp_path, request):
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(HTML)))
            self.end_headers()
            self.wfile.write(HTML)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            authenticated = self.headers.get('Authorization') == 'Bearer ' + TOKEN
            paths = {'/v1/documents/search', '/v1/documents/read', '/v1/documents/original'}
            status = 200 if authenticated and self.path in paths else 401
            raw = b'calibration-original' if self.path.endswith('/original') else b'{"component_control":true}'
            calls.append({'path': self.path, 'authenticated': authenticated, 'body': body.decode(), 'status': status})
            self.send_response(status)
            self.send_header('Content-Type', 'application/octet-stream' if self.path.endswith('/original') else 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR', tmp_path / 'evidence')) / evidence_directory_name(request.node.nodeid)
    evidence.mkdir(parents=True, exist_ok=True)
    probe = CalibrationProbe(server.server_port, evidence)
    try:
        yield probe
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()
        (evidence / 'actual-component-http.json').write_text(json.dumps(calls, indent=2), encoding='utf-8')
        observe('retained-browser-component-control', {'case': request.node.name, 'requests': calls,
            'scope': 'Real local Chromium and controlled HTTP only; no SMM/native-service business granted.'})


def document_requests(page):
    statuses = page.evaluate('''async () => {
        const credential = await document.getElementById('credential').files[0].text();
        const statuses = [];
        for (const suffix of ['search','read','original']) {
            const response = await fetch('/v1/documents/' + suffix, {method:'POST',
                headers:{Authorization:'Bearer ' + credential,'Content-Type':'application/json'}, body:'{}'});
            await response.arrayBuffer();statuses.push(response.status);
        }
        return statuses;
    }''')
    assert statuses == [200, 200, 200]


def test_same_authenticated_page_is_required_on_both_sides(calibration):
    with retained_hub_browser(calibration, 'positive') as session:
        document_requests(session.page)
        session.before_restart()
        document_requests(session.page)
    record = calibration.records['positive-verified']
    assert record['status'] == 'passed' and record['before']['identity'] == record['after']['identity']


@pytest.mark.parametrize('mutation,reason', [
    ('reload', 'Hub document reloaded or marker changed'),
    ('same-file-reselect', 'Hub credentials were selected again or replaced'),
    ('missing-checkpoint', 'Hub pre-restart checkpoint missing'),
    ('different-page-requests', 'Retained Hub page did not itself search/read/download in this phase'),
])
def test_changed_realm_credential_or_unused_retained_page_cannot_pass(calibration, mutation, reason):
    with pytest.raises(AssertionError, match=reason):
        with retained_hub_browser(calibration, 'negative') as session:
            page = session.page
            document_requests(page)
            if mutation != 'missing-checkpoint':session.before_restart()
            if mutation == 'reload':
                page.reload(wait_until='networkidle')
            elif mutation == 'same-file-reselect':
                page.locator('#credential').set_input_files({'name': 'synthetic-token.txt', 'mimeType': 'text/plain', 'buffer': TOKEN.encode()})
            elif mutation == 'different-page-requests':
                other = session.context.new_page()
                try:
                    other.goto(page.url, wait_until='networkidle')
                    other.locator('#credential').set_input_files({'name': 'synthetic-token.txt', 'mimeType': 'text/plain', 'buffer': TOKEN.encode()})
                    document_requests(other)
                finally:
                    other.close()
            else:
                document_requests(page)
    assert 'negative-verified' not in calibration.records


def test_changed_context_alias_is_rejected_even_while_original_page_lives(calibration):
    with retained_hub_browser(calibration, 'context-control') as session:
        document_requests(session.page)
        session.before_restart()
        original = session.browser.context
        other = session.browser.browser.new_context()
        try:
            session.browser.context = other
            with pytest.raises(AssertionError, match='Hub browser context replaced'):
                session.snapshot()
        finally:
            session.browser.context = original
            other.close()
        document_requests(session.page)
    assert calibration.records['context-control-verified']['status'] == 'passed'
