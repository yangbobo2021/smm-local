"""Finite task-owned physical RSS/regular-file loads, with unchanged supervision."""
import builtins
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HELPER = r'''import json,os,sys,time
from pathlib import Path
import psutil
control=Path(sys.argv[1]);token=sys.argv[2];index=sys.argv[3];p=psutil.Process()
value={'pid':p.pid,'created':p.create_time(),'argv':p.cmdline(),'exe':p.exe(),'cwd':p.cwd(),'parent_pid':p.ppid()}
ready=control/('helper-'+token+'-'+index+'.json');pending=ready.with_suffix('.pending')
pending.write_text(json.dumps(value));pending.replace(ready)
deadline=time.monotonic()+45
while not (control/('load-'+token)).exists():
 if (control/'abort').exists() or time.monotonic()>deadline:raise RuntimeError('finite load gate expired')
 time.sleep(.005)
blocks=[];started=time.monotonic()
for number in range(34):
 if (control/'abort').exists():raise RuntimeError('own load aborted')
 block=bytearray(16*1024**2)
 for offset in range(0,len(block),4096):block[offset]=(offset//4096+number+int(index))%251+1
 blocks.append(block)
 with (control/('helper-rss-'+token+'-'+index+'.jsonl')).open('a') as out:
  out.write(json.dumps({'identity':value,'blocks':len(blocks),'allocated':len(blocks)*len(block),'rss':p.memory_info().rss,'at':time.monotonic()})+'\n')
 time.sleep(.01)
while not (control/'abort').exists() and time.monotonic()-started<25:time.sleep(.01)
raise RuntimeError('finite memory load ended without product budget termination')
'''


def write(path, value):
    temp = path.with_suffix('.pending');temp.write_text(json.dumps(value), encoding='utf-8');temp.replace(path)


def install():
    if not (folder := os.environ.get('SMM_008_RESOURCE_CONTROL')): return
    control = Path(folder)
    if '--task-token' not in sys.orig_argv:
        if '--watch' in sys.orig_argv: return
        from smm_local import document_supervisor
        original_bytes = document_supervisor.temporary_bytes;original_stop = document_supervisor.stop_tree
        def temporary(root, *args, **kwargs):
            used = original_bytes(root, *args, **kwargs)
            if (control / ('entered-' + root.name + '.json')).exists():
                inventory = [];error = None
                try:
                    for path in root.rglob('*'):
                        if path.is_file() and not path.is_symlink(): inventory.append({'path': str(path.relative_to(root)), 'bytes': path.stat().st_size})
                except OSError as exc: error = type(exc).__name__
                with (control / 'temporary-samples.jsonl').open('a', encoding='utf-8') as log:
                    log.write(json.dumps({'token': root.name, 'at': time.monotonic(), 'actual_used': used,
                        'inventory': inventory, 'inventory_error': error}) + '\n')
            return used
        def stop(stamp, token, *args, **kwargs):
            if (control / ('entered-' + token + '.json')).exists():
                with (control / 'stop-events.jsonl').open('a', encoding='utf-8') as log:
                    log.write(json.dumps({'token': token, 'worker': stamp, 'pid': os.getpid(), 'at': time.monotonic()}) + '\n')
            return original_stop(stamp, token, *args, **kwargs)
        document_supervisor.temporary_bytes = temporary;document_supervisor.stop_tree = stop
        original_init = subprocess.Popen.__init__
        def spawned(child, *args, **kwargs):
            argv = args[0] if args else kwargs.get('args')
            previous = control / 'target-identity.json'
            if (isinstance(argv, (list, tuple)) and '--task-token' in argv
                    and any(str(v).endswith('.document_worker') for v in argv) and previous.exists()):
                import psutil
                target = json.loads(previous.read_bytes());new_token = argv[argv.index('--task-token') + 1]
                if new_token != target['token']:
                    alive = None;error = None
                    try:
                        old = psutil.Process(target['pid'])
                        alive = old.create_time() == target['created'] and old.is_running() and old.status() != psutil.STATUS_ZOMBIE
                    except (psutil.NoSuchProcess, psutil.ZombieProcess): alive = False
                    except psutil.AccessDenied as exc: error = type(exc).__name__
                    write(control / ('spawn-before-' + new_token + '.json'), {'at': time.monotonic(),
                        'controller_pid': os.getpid(), 'controller_created': psutil.Process().create_time(),
                        'argv': list(argv), 'token': new_token, 'previous': target,
                        'previous_same_process_alive': alive, 'observation_error': error})
            return original_init(child, *args, **kwargs)
        subprocess.Popen.__init__ = spawned
        return
    original_import = builtins.__import__
    def imported(name, globals=None, locals=None, fromlist=(), level=0):
        module = original_import(name, globals, locals, fromlist, level)
        if not getattr(module, '__name__', '').endswith('.document_formats.word') or 'parse' not in (fromlist or ()): return module
        if getattr(module.parse, '_resource_test', False): return module
        original = module.parse
        def parse(raw, raw_sha, profile):
            import psutil
            token = sys.orig_argv[sys.orig_argv.index('--task-token') + 1];p = psutil.Process()
            value = {'pid': p.pid, 'created': p.create_time(), 'argv': p.cmdline(), 'exe': p.exe(),
                'cwd': p.cwd(), 'parent_pid': p.ppid(), 'token': token, 'raw_sha256': raw_sha, 'at': time.monotonic(),
                'parser_file': str(Path(original.__code__.co_filename).resolve()),
                'parser_sha256': hashlib.sha256(Path(original.__code__.co_filename).read_bytes()).hexdigest()}
            lease = Path.cwd().parent / 'active.json'
            if lease.exists(): value['actual_lease'] = json.loads(lease.read_bytes())
            write(control / ('parser-entry-' + token + '.json'), value)
            arm = control / 'arm.json'
            if not arm.exists(): return original(raw, raw_sha, profile)
            setup = json.loads(arm.read_bytes())
            if setup['raw_sha256'] != raw_sha: return original(raw, raw_sha, profile)
            value.update(nonce=setup['nonce'], mode=setup['mode']);children = []
            write(control / ('entered-' + token + '.json'), value)
            try:
                if setup['mode'] == 'rss':
                    for index in (0, 1):
                        child = subprocess.Popen([sys.executable, '-B', '-c', HELPER, str(control), token, str(index)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        children.append(child)
                    deadline = time.monotonic() + 10
                    while not all((control / ('helper-' + token + '-' + str(i) + '.json')).exists() for i in (0, 1)):
                        assert time.monotonic() < deadline and all(c.poll() is None for c in children);time.sleep(.005)
                write(control / ('prepared-' + token + '.json'), value)
                deadline = time.monotonic() + 60
                while not (control / ('release-' + token)).exists():
                    if (control / 'abort').exists() or time.monotonic() > deadline: raise RuntimeError('finite resource gate ended')
                    time.sleep(.005)
                return original(raw, raw_sha, profile)
            finally:
                for child in children:
                    if child.poll() is None:
                        child.terminate()
                        try: child.wait(timeout=2)
                        except subprocess.TimeoutExpired: child.kill();child.wait(timeout=2)
        parse._resource_test = True;module.parse = parse;return module
    builtins.__import__ = imported
