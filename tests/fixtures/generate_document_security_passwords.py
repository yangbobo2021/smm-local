"""Generate synthetic encrypted Office/ZIP inputs; never uses user documents.

Run with the project's test extra (msoffcrypto-tool==6.1.0). Encryption uses
random salts, so regeneration deliberately creates a new manifest and bytes.
API: https://msoffcrypto-tool.readthedocs.io/en/latest/
"""
from io import BytesIO
from importlib.metadata import version
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_STORED

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from document_formats_fixtures import docx_fixture
from msoffcrypto.format.ooxml import OOXMLFile
from msoffcrypto.exceptions import InvalidKeyError


def generate(destination):
    if destination.exists(): assert not any(destination.iterdir()), 'refuse to overwrite existing fixtures'
    else: destination.mkdir()
    password = 'SMM008-synthetic-only-password-36'
    plain, truth = docx_fixture('PASSWORDOFFICE008')
    # A real package beyond the CFB mini-stream threshold also keeps this
    # fixture distinct from a tiny ZIP-header/password-flag negative control.
    stream = BytesIO()
    with ZipFile(BytesIO(plain)) as source, ZipFile(stream, 'w', ZIP_STORED) as target:
        for name in source.namelist(): target.writestr(name, source.read(name))
        target.writestr('opaque-synthetic-padding.bin', bytes(range(256))*64)
    plain = stream.getvalue()
    encrypted = BytesIO();OOXMLFile(BytesIO(plain)).encrypt(password, encrypted)
    protected = encrypted.getvalue();assert protected.startswith(bytes.fromhex('d0cf11e0a1b11ae1'))
    reader = OOXMLFile(BytesIO(protected));assert reader.is_encrypted()
    reader.load_key(password=password, verify_password=True)
    decoded = BytesIO();reader.decrypt(decoded, verify_integrity=True)
    assert decoded.getvalue() == plain
    try: OOXMLFile(BytesIO(protected)).load_key(password='deliberately-wrong', verify_password=True)
    except InvalidKeyError: pass
    else: raise AssertionError('wrong password accepted by fixture verifier')
    with tempfile.TemporaryDirectory(prefix='smm-008-encrypted-synthetic-') as folder:
        root = Path(folder)
        with ZipFile(BytesIO(plain)) as source:
            names = source.namelist()
            for name in names:
                path = root/name;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(source.read(name))
        archive = root/'protected.docx'
        process = subprocess.run(['zip', '-q', '-P', password, str(archive), *names], cwd=root, capture_output=True, timeout=20)
        assert process.returncode == 0, process.stderr
        zip_bytes = archive.read_bytes()
    with ZipFile(BytesIO(zip_bytes)) as secured, ZipFile(BytesIO(plain)) as unprotected:
        assert all(info.flag_bits & 1 for info in secured.infolist())
        assert secured.namelist() == unprotected.namelist()
        for name in secured.namelist(): assert secured.read(name, pwd=password.encode()) == unprotected.read(name)
    files = {'plain.docx': plain, 'password-office.docx': protected, 'password-zip.docx': zip_bytes}
    for name, body in files.items(): (destination/name).write_bytes(body)
    manifest = {'kind': 'synthetic-encrypted-inputs-not-user-secrets', 'password': password,
        'generator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'msoffcrypto_tool': version('msoffcrypto-tool'), 'olefile': version('olefile'),
        'cryptography': version('cryptography'), 'truth': {k: v for k, v in truth.items() if k != 'parts'},
        'verified': {'correct_password_full_plaintext': True, 'agile_hmac': True,
            'wrong_password_rejected': True, 'zip_all_members_decrypt_exactly': True},
        'files': {name: {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()} for name, body in files.items()}}
    (destination/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__': generate(Path(__file__).with_name('document-security-passwords'))
