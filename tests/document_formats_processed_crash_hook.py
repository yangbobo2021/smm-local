"""Task-only checkpoint after real blob commit, before domain staging."""
import json
import os
from pathlib import Path
import sys
import time


def install():
    if not (folder := os.environ.get('SMM_008_PROCESSED_CRASH_GATE')): return
    from smm_hub.processed_documents import ProcessedDocuments
    original = ProcessedDocuments._stage
    gate = Path(folder)
    def stage(self, binding):
        armed = gate / 'armed'
        after = (gate / 'phase').exists() and (gate / 'phase').read_text(encoding='ascii') == 'after-domain'
        accepted = original(self, binding) if after else None
        if armed.exists() and armed.read_text(encoding='ascii') == binding['submission_id']:
            import psutil
            me = psutil.Process()
            value = {'pid': os.getpid(), 'created': me.create_time(), 'argv': me.cmdline(),
                'binding': binding, 'entered_at': time.time(), 'monotonic': time.monotonic(),
                'checkpoint': 'domain transaction committed; accept bookkeeping not called' if after else
                    'real blob commit returned; original domain stage has not been called'}
            pending = gate / 'checkpoint.pending';pending.write_text(json.dumps(value), encoding='utf-8')
            pending.replace(gate / 'checkpoint.json')
            deadline = time.monotonic() + 30
            while not (gate / 'release').exists() and not (gate / 'abort').exists():
                if time.monotonic() >= deadline: raise RuntimeError('task checkpoint deadline')
                time.sleep(.01)
        return accepted if after else original(self, binding)
    ProcessedDocuments._stage = stage
