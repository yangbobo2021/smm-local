"""Finite real worker stalls; original parser, clocks and budgets are preserved."""
import builtins
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def write(path, value):
    temp = path.with_suffix('.pending');temp.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8');temp.replace(path)


def install():
    if not (value := os.environ.get('SMM_008_TOTAL_TIME_CONTROL')): return
    control = Path(value)
    if '--task-token' not in sys.orig_argv:
        if '--watch' in sys.orig_argv: return
        from smm_local import document_supervisor
        original_stop = document_supervisor.stop_tree
        def stop(stamp, token, *args, **kwargs):
            if (control / ('parsed-start-' + token + '.json')).exists():
                with (control / 'stop-events.jsonl').open('a', encoding='utf-8') as log:
                    log.write(json.dumps({'pid': os.getpid(), 'token': token, 'worker': stamp, 'at': time.monotonic()}) + '\n')
            return original_stop(stamp, token, *args, **kwargs)
        document_supervisor.stop_tree = stop
        return
    original_import = builtins.__import__
    def imported(name, globals=None, locals=None, fromlist=(), level=0):
        module = original_import(name, globals, locals, fromlist, level)
        if not getattr(module, '__name__', '').endswith('.document_formats.word') or 'parse' not in (fromlist or ()):
            return module
        if getattr(module.parse, '_total_time_test', False): return module
        original = module.parse
        def parse(raw, raw_sha, profile):
            arm = control / 'arm.json'
            if not arm.exists(): return original(raw, raw_sha, profile)
            setup = json.loads(arm.read_bytes())
            if setup['raw_sha256'] != raw_sha: return original(raw, raw_sha, profile)
            import psutil
            token = sys.orig_argv[sys.orig_argv.index('--task-token') + 1]
            me = psutil.Process();started = time.monotonic()
            identity = {'pid': me.pid, 'created': me.create_time(), 'argv': me.cmdline(),
                'exe': me.exe(), 'cwd': me.cwd(), 'parent_pid': me.ppid(), 'token': token,
                'nonce': setup['nonce'], 'raw_sha256': raw_sha, 'profile': profile, 'at': started,
                'parser_file': str(Path(original.__code__.co_filename).resolve()),
                'parser_sha256': hashlib.sha256(Path(original.__code__.co_filename).read_bytes()).hexdigest(),
                'sys_path': sys.path, 'pythonpath': os.environ.get('PYTHONPATH')}
            write(control / ('parsed-start-' + token + '.json'), identity)
            def stall(seconds):
                end = time.monotonic() + seconds
                while time.monotonic() < end:
                    if (control / 'abort').exists(): raise RuntimeError('test-owned stall aborted')
                    if time.monotonic() - started > 335: raise RuntimeError('test-owned finite stall deadline')
                    time.sleep(.05)
            stall(160)
            result = original(raw, raw_sha, profile)
            from smm_local.document_results import encode
            encoded = encode(result);path = control / (token + '-actual-unpublished-result.json.gz')
            path.write_bytes(gzip.compress(encoded, mtime=0))
            write(control / ('actual-parse-' + token + '.json'), {'identity': identity,
                'at': time.monotonic(), 'bytes': len(encoded), 'result_sha256': hashlib.sha256(encoded).hexdigest(),
                'raw_sha256': result['raw_sha256'], 'status': result['status']})
            stall(160)
            return result
        parse._total_time_test = True;module.parse = parse
        return module
    builtins.__import__ = imported
