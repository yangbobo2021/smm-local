"""Retained observation must work with the real Hub clearing its file input."""
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path

import pytest

from document_formats_fixtures import docx_fixture
from document_formats_web_helpers import Browser
from document_helpers import observe
from test_document_formats_browser_session import CalibrationProbe
from document_formats_browser_session import retained_hub_browser
from test_document_formats_web_feedback import projects, publish
from test_document_formats_upload_restart import Server

pytestmark = pytest.mark.skipif(not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), reason='requires real prepared Chromium')


class ProductionProbe(CalibrationProbe):
    def __init__(self, server, evidence):
        self.server, self.evidence, self.records = server, evidence, {}

    @contextmanager
    def browser(self, role, phase):
        assert role == 'hub'
        folder = self.evidence / phase
        folder.mkdir(parents=True)
        with Browser(self.server, folder) as browser:
            count = browser.page.locator('#credential').evaluate('(el) => el.files.length')
            visible = browser.page.locator('#workspace').is_visible()
            observe('real-hub-authentication-cleared-input', {'files': count, 'workspace_visible': visible})
            assert count == 0 and visible
            browser.screenshot('production-authenticated-cleared-input')
            yield browser


def use_authenticated_document(browser, project, item, key):
    result = browser.search(project, key)
    assert [hit['id'] for hit in result['results']] == [item['id']]
    value = browser.read()
    assert key in value['text'] and value['id'] == item['id']
    info = browser.info()
    assert info['available'] and info['sha256'] == item['sha256']
    browser.download(browser.page.locator('#hub-original-download'), item)


@pytest.mark.parametrize('reselect', [False, True], ids=['production-empty-input', 'production-reselect-clears-again'])
def test_retained_observation_handles_real_authenticated_hub_page(tmp_path, reselect):
    server = Server(tmp_path / 'real-hub', 'hub')
    evidence = Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR', tmp_path / 'evidence')) / str(reselect)
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        server.start()
        project = projects(server)[0]
        key = 'RetainedProductionAlpha'
        raw, _ = docx_fixture(key)
        item = publish(server, project, key + '.docx', raw)
        item['format'] = 'docx'
        probe = ProductionProbe(server, evidence)
        outcome = pytest.raises(AssertionError, match='Hub credentials were selected again or replaced') if reselect else nullcontext()
        with outcome:
            with retained_hub_browser(probe, 'production') as session:
                use_authenticated_document(session.browser, project, item, key)
                session.before_restart()
                if reselect:
                    session.page.locator('#credential').set_input_files({'name': 'same-synthetic-token.txt',
                        'mimeType': 'text/plain', 'buffer': server.token.encode()})
                    session.page.wait_for_function("document.getElementById('credential').files.length === 0", timeout=10000)
                    session.page.wait_for_load_state('networkidle')
                    assert session.page.locator('#credential').evaluate('(el) => el.files.length') == 0
                use_authenticated_document(session.browser, project, item, key)
        assert ('production-verified' in probe.records) == (not reselect)
    finally:
        server.stop()
