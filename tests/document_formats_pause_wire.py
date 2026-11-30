"""Observe actual Local-to-task-Hub HTTP bytes without changing transport."""
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time


def install():
    if not (folder := os.environ.get('SMM_008_PAUSE_WIRE')): return
    root = Path(folder);root.mkdir(exist_ok=True)
    port = int(os.environ['SMM_008_PAUSE_HUB_PORT'])
    def audit(event, args):
        if event != 'http.client.send' or args[0].host != '127.0.0.1' or args[0].port != port: return
        assert isinstance(args[1], (bytes, bytearray, memoryview)), 'unobserved HTTP body representation'
        raw = bytes(args[1]);digest = hashlib.sha256(raw).hexdigest();target = root / digest
        if not target.exists():
            temporary = root / (digest + '.' + str(os.getpid()) + '.' + str(threading.get_ident()) + '.pending')
            temporary.write_bytes(raw);temporary.replace(target)
        else: assert target.read_bytes() == raw
        with (root / 'events.jsonl').open('a', encoding='utf-8') as output:
            output.write(json.dumps({'pid': os.getpid(), 'argv': sys.argv, 'time_ns': time.monotonic_ns(),
                'host': args[0].host, 'port': port, 'bytes': len(raw), 'sha256': digest}) + '\n')
    sys.addaudithook(audit)
