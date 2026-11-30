"""Observe real worker enumeration and invalid complete candidates without changing them."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def install():
    if '--task-token' not in sys.orig_argv or not (value := os.environ.get('SMM_008_CELL_LIMIT_CONTROL')): return
    control = Path(value);config = json.loads((control / 'targets.json').read_bytes())
    from smm_local import document_results
    original = document_results.validate
    token = sys.orig_argv[sys.orig_argv.index('--task-token') + 1]
    def identity():
        import psutil
        p = psutil.Process()
        return {'pid': p.pid, 'created': p.create_time(), 'argv': p.cmdline(), 'parent_pid': p.ppid(),
                'cwd': p.cwd(), 'token': token, 'at': time.monotonic()}
    def validate(candidate):
        raw_sha = candidate.get('raw_sha256')
        if raw_sha in config:
            encoded = document_results.encode(candidate)
            (control / (raw_sha + '.candidate.json.gz')).write_bytes(gzip.compress(encoded, mtime=0))
            row = {'identity': identity(), 'raw_sha256': raw_sha, 'candidate_bytes': len(encoded),
                   'candidate_sha256': hashlib.sha256(encoded).hexdigest(),
                   'cells': sum(len(t['cells']) for t in candidate['tables'])}
            (control / (raw_sha + '.candidate-observed.json')).write_text(json.dumps(row), encoding='utf-8')
        return original(candidate)
    document_results.validate = validate
    def trace(frame, event, arg):
        if event == 'exception' and frame.f_code.co_name == 'parse' and frame.f_code.co_filename.endswith('spreadsheet.py'):
            raw_sha = frame.f_locals.get('raw_sha')
            if raw_sha in config and isinstance(arg[1], ValueError) and '超过100000' in str(arg[1]):
                row = {'identity': identity(), 'raw_sha256': raw_sha, 'total': frame.f_locals['total'],
                       'current_sheet_entries': len(frame.f_locals['entries']),
                       'prior_sheet_entries': sum(len(t[5]) for t in frame.f_locals['targets']), 'error': str(arg[1])}
                (control / (raw_sha + '.structural-rejection.json')).write_text(json.dumps(row), encoding='utf-8')
        return trace
    sys.settrace(trace)
