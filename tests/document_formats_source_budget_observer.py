"""Task-only, dynamically scoped directory-enumeration audit for saved retry."""
import json
import os
from pathlib import Path
import sys


def install():
    if not (value := os.environ.get('SMM_008_SOURCE_BUDGET_GUARD')): return
    root = Path(value);directory = os.path.normcase(os.path.abspath(os.environ['SMM_008_SOURCE_BUDGET_DIRECTORY']))
    active = root / 'active';log = root / 'enumeration.jsonl'
    def audit(event, args):
        if event not in {'os.scandir', 'os.listdir'} or not isinstance(args[0], (str, bytes, os.PathLike)): return
        if os.path.normcase(os.path.abspath(os.fsdecode(args[0]))) != directory or not active.exists(): return
        with log.open('a', encoding='utf-8') as output:
            output.write(json.dumps({'event': event, 'path': os.fsdecode(args[0]), 'pid': os.getpid()}) + '\n')
        raise AssertionError('saved retry unexpectedly enumerated source')
    sys.addaudithook(audit)
