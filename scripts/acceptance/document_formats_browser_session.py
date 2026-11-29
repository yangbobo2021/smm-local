"""Observe the same authenticated Hub page across an actual service restart."""
from contextlib import contextmanager
from uuid import uuid4


class RetainedHubSession:
    def __init__(self, probe, browser, phase):
        self.probe, self.browser, self.phase = probe, browser, phase
        self.page, self.context = browser.page, browser.context
        self.nonce = uuid4().hex
        self.boundary = None
        self.url = self.page.url
        self.page.evaluate('''nonce => {
            const input = document.getElementById('credential');
            if (!input) throw Error('credential input missing');
            if (window.__smm008RetainedHub) throw Error('retained browser marker already exists');
            // The production page clears FileList after reading the token.
            // Observe the input node and later selections, not file retention.
            const marker = {nonce, input, changes: 0};
            window.__smm008RetainedHub = marker;
            input.addEventListener('change', () => marker.changes++);
        }''', self.nonce)
        self.initial = self.snapshot()

    @property
    def browsers(self):
        return {'hub': self.browser}

    def snapshot(self):
        assert self.browser.context is self.context, 'Hub browser context replaced'
        assert self.browser.page is self.page, 'Hub browser page replaced'
        assert not self.page.is_closed() and self.page.url == self.url, 'Hub page closed or navigated'
        value = self.page.evaluate('''() => {
            const marker = window.__smm008RetainedHub;
            const input = document.getElementById('credential');
            return {marker_present: Boolean(marker), nonce: marker?.nonce,
                credential_changes: marker?.changes,
                same_input_element: Boolean(marker && input && marker.input === input),
                files: Array.from(input?.files || [], f => ({name:f.name, bytes:f.size, type:f.type, last_modified:f.lastModified})),
                url: location.href};
        }''')
        assert value['marker_present'] and value.get('nonce') == self.nonce, 'Hub document reloaded or marker changed'
        assert value['credential_changes'] == 0 and value['same_input_element'], 'Hub credentials were selected again or replaced'
        assert len(value['files']) <= 1 and value['url'] == self.url
        if hasattr(self, 'initial'):
            assert value == self.initial, 'Authenticated Hub page identity changed'
        return value

    def document_requests(self, start, end=None):
        events = self.browser.events[start:end]
        paths = {'/v1/documents/search', '/v1/documents/read', '/v1/documents/original'}
        selected = [event for event in events if event['method'] == 'POST' and event['path'] in paths]
        assert {event['path'] for event in selected} == paths, 'Retained Hub page did not itself search/read/download in this phase'
        assert all(event['status'] == 200 and event['authenticated'] for event in selected), 'Retained Hub document request not authenticated or successful'
        return selected

    def before_restart(self):
        assert self.boundary is None, 'Hub restart boundary already recorded'
        self.before = {'identity': self.snapshot(), 'requests': self.document_requests(0)}
        self.boundary = len(self.browser.events)
        self.browser.screenshot('authenticated-before-restart')
        self.probe.save(self.phase + '-before', {**self.before, 'event_boundary': self.boundary})

    def finish(self):
        assert self.boundary is not None, 'Hub pre-restart checkpoint missing'
        after = {'identity': self.snapshot(), 'requests': self.document_requests(self.boundary)}
        self.browser.screenshot('authenticated-after-restart')
        self.probe.save(self.phase + '-verified', {'status': 'passed', 'before': self.before,
            'after': after, 'event_boundary': self.boundary,
            'scope': 'Same real Hub page/context/credential input node, no later credential selection, and authenticated UI JSON/original requests on both sides. The production page may clear its FileList after authentication. Native service identity/restart and full content checks are recorded separately.'})


@contextmanager
def retained_hub_browser(probe, phase):
    attribute = '_smm_retained_playwright'
    existed = hasattr(probe, attribute)
    previous = getattr(probe, attribute, None)
    assert previous is None, 'A retained browser driver is already active'
    with probe.browser('hub', phase) as browser:
        assert browser.pw is not None, 'Retained Hub browser must own its driver'
        setattr(probe, attribute, browser.pw)
        try:
            session = RetainedHubSession(probe, browser, phase)
            yield session
            session.finish()
        finally:
            if existed:setattr(probe, attribute, previous)
            else:delattr(probe, attribute)
