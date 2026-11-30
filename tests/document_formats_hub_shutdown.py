"""A real Hub TLS server, with only its SCM-style stop signal controlled."""
from pathlib import Path
import datetime
import hashlib
import http.client
import ipaddress
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
CLI_STOP_SECONDS = 25  # Existing Service.stop Windows wait; not a new timeout.


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def serve(state):
    sys.path.insert(0, str(ROOT/'src'))
    from smm_hub.hub_admin import Hub
    server = Hub(state).server()
    def stop_control():
        while not server.started:time.sleep(.02)
        write(state/'ready.json', {'pid':os.getpid(), 'started':time.monotonic(),
            'graceful_shutdown_seconds':server.config.timeout_graceful_shutdown})
        while not (state/'stop.json').exists():time.sleep(.02)
        server.smm_stop_documents()
        server.should_exit = True
    threading.Thread(target=stop_control, daemon=True).start()
    server.run()
    write(state/'stopped.json', {'pid':os.getpid(), 'stopped':time.monotonic()})


def run_case(state, held_peer, label):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    from document_helpers import observe
    from test_document_formats_retry import keep
    state.mkdir(mode=0o700)
    if sys.platform == 'win32':
        # Initialize only this case's new state through the real service policy,
        # before creating keys, tokens, or the archive. Never relax that policy.
        from smm_hub.hub_os import Service
        service = Service(state)
        service.preflight()
        service.protect_state()
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'SMM owned shutdown test')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(hours=1))
        .not_valid_after(now+datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),False)
        .sign(key,hashes.SHA256()))
    (state/'tls.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (state/'tls-key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    os.chmod(state/'tls-key.pem',0o600)
    token = secrets.token_hex(32);(state/'hub-token').write_text(token);os.chmod(state/'hub-token',0o600)
    with socket.socket() as port_socket:
        port_socket.bind(('127.0.0.1',0));port = port_socket.getsockname()[1]
    write(state/'hub.json',{'address':'https://127.0.0.1:'+str(port),
        'bind':'127.0.0.1','port':port,'enabled':True})
    prefix='hub-shutdown/'+('held' if held_peer else 'closed')+'/'+label
    record = {'label':label,'held_peer':held_peer,'port':port,'cli_stop_seconds':CLI_STOP_SECONDS,
        'scope':'Source TLS stop component only, not actual SCM/H3 platform acceptance'}
    peer = None;child = None
    with (state/'server.stdout').open('wb') as stdout,(state/'server.stderr').open('wb') as stderr:
        try:
            child = subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'--serve',str(state)],
                cwd=ROOT,stdout=stdout,stderr=stderr)
            record['pid'] = child.pid
            deadline = time.monotonic()+20
            while not (state/'ready.json').exists():
                assert child.poll() is None, 'Hub exited before readiness'
                assert time.monotonic()<deadline, 'Hub was not ready'
                time.sleep(.05)
            record['ready'] = json.loads((state/'ready.json').read_text())
            # A normal standard-library connection pool holds an already read
            # response; it does not need another request to close the service.
            peer = http.client.HTTPSConnection('127.0.0.1',port,timeout=5,
                context=ssl._create_unverified_context())
            peer.request('GET','/v1/info',headers={'Authorization':'Bearer '+token})
            response = peer.getresponse();raw = response.read();response.close()
            info = json.loads(raw);assert response.status==200 and info['protocol']==1
            record.update(info_status=response.status,info_sha256=hashlib.sha256(raw).hexdigest(),
                hub_id=info['hub_id'],document_epoch=info['document_epoch'])
            keep(prefix+'/info-response.json',raw)
            assert peer.sock is not None and child.poll() is None
            if not held_peer:peer.close();peer=None
            started = time.monotonic();write(state/'stop.json',{'at':started})
            try:record['exit_within_cli_wait'] = child.wait(timeout=CLI_STOP_SECONDS)
            except subprocess.TimeoutExpired:record['exit_within_cli_wait'] = None
            record['observed_seconds'] = time.monotonic()-started
            observe('hub-source-stop-before-peer-close',record)
            assert record['exit_within_cli_wait']==0, 'Hub remains alive beyond its CLI stop wait with a completed HTTPS connection'
            assert record['observed_seconds']<CLI_STOP_SECONDS+.5
        finally:
            if peer is not None:peer.close()
            if child is not None:
                try:record['final_exit_code'] = child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    record['forced_owned_cleanup'] = True;child.terminate()
                    try:record['final_exit_code'] = child.wait(timeout=5)
                    except subprocess.TimeoutExpired:child.kill();record['final_exit_code']=child.wait(timeout=5)
            write(state/'observation.json',record)
            stdout.flush();stderr.flush()
            for name in ['ready.json','stop.json','stopped.json','observation.json','server.stdout','server.stderr','tls.pem','hub.json']:
                path=state/name
                if path.exists():keep(prefix+'/'+name,path.read_bytes())
    assert record['final_exit_code']==0 and not record.get('forced_owned_cleanup')
    return record


if __name__=='__main__':
    assert sys.argv[1]=='--serve'
    serve(Path(sys.argv[2]))
