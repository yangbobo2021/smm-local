"""Inspect only isolated installed packages, then execute their real help entrypoints."""
import importlib
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import zipfile

owner = sys.argv[1]
assert not Path.cwd().resolve().is_relative_to(Path(__file__).resolve().parents[1]), 'probe must run outside repository'
assert owner in ('hub', 'local') and sys.flags.isolated == 1
package = 'smm_' + owner
purelib = Path(sysconfig.get_path('purelib')).resolve()
module = importlib.import_module(package)
module_path = Path(module.__file__).resolve()
assert module_path.is_relative_to(purelib), (module_path, purelib)
distribution = importlib.metadata.distribution('smm-' + owner)
assert Path(distribution.locate_file(package + '/__init__.py')).resolve() == module_path
if owner == 'hub':
    assert importlib.util.find_spec('smm_local') is None
    try:
        importlib.metadata.distribution('smm-local')
    except importlib.metadata.PackageNotFoundError:
        pass
    else:
        raise AssertionError('Hub environment contains Local distribution')
wheel = Path(sys.argv[2]).resolve()
wheel_bytes = wheel.read_bytes()
checked = {}
with zipfile.ZipFile(wheel) as archive:
    for name in archive.namelist():
        if name.startswith(package + '/') and not name.endswith('/'):
            raw = archive.read(name)
            assert (purelib / name).read_bytes() == raw, name
            checked[name] = hashlib.sha256(raw).hexdigest()
assert checked, 'wheel has no expected product files'
entries = [('smm_hub.cli', 'serve-hub')] if owner == 'hub' else [('smm_local.cli', 'search'), ('smm_local.mcp_server',)]
results = []
for module_name, *args in entries:
    target = importlib.import_module(module_name)
    target_path = Path(target.__file__).resolve()
    assert target_path.is_relative_to(purelib), target_path
    command = [sys.executable, '-I', '-m', module_name, *args, '--help']
    environment = {key: value for key, value in os.environ.items() if key not in ('PYTHONPATH', 'PYTHONHOME')}
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', env=environment, timeout=30)
    assert result.returncode == 0 and 'usage:' in result.stdout.lower(), (command, result.returncode, result.stdout, result.stderr)
    results.append({'command': command, 'module_file': str(target_path), 'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
print(json.dumps({'package': package, 'cwd': str(Path.cwd()), 'wheel_sha256': hashlib.sha256(wheel_bytes).hexdigest(), 'wheel_product_files': checked, 'version': distribution.version, 'isolated': sys.flags.isolated, 'executable': sys.executable, 'purelib': str(purelib), 'package_file': str(module_path), 'sys_path': sys.path, 'entries': results}, ensure_ascii=False, indent=2))
