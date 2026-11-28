"""Regenerate immutable historical *source* fixtures; never opens an archive.

Run from a full Git checkout with the two objects present. Tests consume the
committed bundles and need neither Git nor history. No product is imported.
"""
from pathlib import Path
import gzip
import hashlib
import io
import json
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name('document_legacy_sources')
COMMITS = {
    '006': '83b50fcbbad1f29484aa54104ca0f9e75d0498e3',
    '007': 'd8894d429ebe0915e377513a637b5dfc0fc7ea1a',
}


def generate():
    OUT.mkdir(exist_ok=True)
    result = {'schema': 'historical_source_fixtures_v1', 'generations': {}}
    for generation, commit in COMMITS.items():
        tree = subprocess.check_output(['git', 'ls-tree', '-rz', commit, '--',
            'src', 'pyproject.toml', 'packaging/hub', 'LICENSE'], cwd=ROOT)
        entries = []
        for record in tree.split(b'\0'):
            if not record: continue
            info, name = record.split(b'\t', 1)
            mode, kind, blob = info.decode().split()
            assert kind == 'blob' and mode in {'100644', '100755'}
            name = name.decode(); body = subprocess.check_output(
                ['git', 'show', commit + ':' + name], cwd=ROOT)
            entries.append((name, body, mode, blob))
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            for name, body, mode, blob in sorted(entries):
                member = tarfile.TarInfo(name)
                member.size = len(body); member.mode = int(mode[-3:], 8)
                member.mtime = 0; member.uid = member.gid = 0
                archive.addfile(member, io.BytesIO(body))
        packed = io.BytesIO()
        with gzip.GzipFile(fileobj=packed, mode='wb', filename='', mtime=0) as stream:
            stream.write(buffer.getvalue())
        raw = packed.getvalue()
        filename = 'documents-' + generation + '-' + commit[:12] + '.tar.gz'
        (OUT / filename).write_bytes(raw)
        result['generations'][generation] = {
            'commit': commit, 'bundle': filename,
            'bundle_sha256': hashlib.sha256(raw).hexdigest(),
            'files': {name: {'mode': mode, 'git_blob': blob, 'bytes': len(body),
                'sha256': hashlib.sha256(body).hexdigest()}
                for name, body, mode, blob in sorted(entries)},
        }
    result['generator_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (OUT / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    generate()
