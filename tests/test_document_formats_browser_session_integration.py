"""Actual replay/installed-browser integration, not document or OS-service proof."""
import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import threading

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.x509.oid import NameOID
import pytest

from test_document_formats_browser_session import calibration, document_requests
import test_document_formats_browser_session as controls
from document_formats_browser_session import retained_hub_browser
from document_formats_installed_protocols import FormatProbe
from document_formats_lifecycle_readback import replay

pytestmark = controls.pytestmark


def installed_probe(calibration, monkeypatch):
    # Use the production acceptance browser factory against a controlled page.
    # TLS/service/document semantics remain the responsibility of actual H.
    monkeypatch.setattr(controls, 'HTML', controls.HTML + b'<nav><button data-tab="documents">Documents</button></nav><select id="doc-limit"><option>50</option></select><select id="hub-limit"><option>50</option></select>')
    probe = FormatProbe.__new__(FormatProbe)
    probe.ports = {role: calibration.server.port for role in ('a', 'hub')}
    probe.address = {role: 'http://127.0.0.1:' + str(calibration.server.port) for role in ('a', 'hub')}
    probe.token, probe.config, probe.out = controls.TOKEN, {}, calibration.evidence
    probe.save = calibration.save
    probe.ca = calibration.evidence / 'component-ca.pem'
    key = ed25519.Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'SMM component calibration only')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(1).not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
        .sign(key, None))
    probe.ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    calls = []

    async def mcp(role, steps):
        # Exercise real async subprocess I/O, including the worker-thread event
        # loop; the echoed values are controls, not SMM tool responses.
        child = await asyncio.create_subprocess_exec(sys.executable, '-B', '-c',
            'import sys;sys.stdout.write(sys.stdin.read())', stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        raw, errors = await child.communicate(json.dumps(steps).encode())
        assert child.returncode == 0 and not errors
        value = json.loads(raw)
        calls.append({'role': role, 'steps': steps, 'thread': threading.get_ident(),
            'child_pid': child.pid, 'child_exit': child.returncode, 'output': value})
        calibration.save('actual-component-stdio-' + str(len(calls)), calls[-1])
        return value

    probe.mcp = mcp
    return probe, calls


def test_actual_replay_can_run_mcp_and_local_browser_while_hub_page_is_retained(calibration, monkeypatch):
    probe, calls = installed_probe(calibration, monkeypatch)
    main_thread = threading.get_ident()
    with retained_hub_browser(probe, 'retained-replay') as session:
        document_requests(session.page)
        session.before_restart()
        # Empty document data isolates the actual orchestration: this must
        # still run both real stdio subprocess batches and both browser roles.
        result = replay(probe, [], 'actual-combined-replay', browsers=session.browsers)
        assert result == {'cli': {}, 'mcp': {}, 'web': {}}
        assert len(calls) == 2 and all(c['thread'] != main_thread for c in calls)
        document_requests(session.page)
    assert calibration.records['retained-replay-verified']['status'] == 'passed'


def test_secondary_installed_browser_does_not_close_the_retained_hub_runtime(calibration, monkeypatch):
    probe, _ = installed_probe(calibration, monkeypatch)
    with retained_hub_browser(probe, 'retained-local') as session:
        document_requests(session.page)
        session.before_restart()
        with probe.browser('a', 'actual-borrowed-local') as local:
            assert local.page is not session.page and local.context is not session.context
            assert local.pw is None, 'borrowed browser must not own or stop the retained driver'
            assert local.page.evaluate('1 + 1') == 2
        document_requests(session.page)
    assert calibration.records['retained-local-verified']['status'] == 'passed'
