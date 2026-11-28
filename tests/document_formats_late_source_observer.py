"""Task-only dynamic original-source guard in actual server and CLI callers."""
import json
import os
from pathlib import Path
import sys
from document_formats_platform import path_key


def install():
    if not (value := os.environ.get('SMM_008_LATE_SOURCE_ROOT')): return
    root = Path(value);sources = Path(path_key(root / 'sources'))
    active = root / 'late-source-protect';log = root / 'late-source-opens.jsonl'
    def audit(event, args):
        if event != 'open' or not isinstance(args[0], (str, bytes, os.PathLike)): return
        path = Path(path_key(args[0]))
        if path.is_relative_to(sources) and active.exists():
            with log.open('a', encoding='utf-8') as output:
                output.write(json.dumps({'event': event, 'path': str(path), 'pid': os.getpid()}) + '\n')
            raise AssertionError('late source must not reopen')
    sys.addaudithook(audit)
    def instrument(factory):
        def create(*args, **kwargs):
            app = factory(*args, **kwargs)
            @app.post('/__test_late_source_probe')
            def probe():
                assert (root / 'late-source-allowed').read_bytes() == b'allowed'
                try: (root / 'sources' / 'observer-probe.txt').read_bytes()
                except AssertionError as error:
                    assert 'late source must not reopen' in str(error)
                else: raise AssertionError('source guard negative control was not blocked')
                return {'pid': os.getpid(), 'blocked': 'source', 'allowed': 'ordinary-file'}
            return app
        return create
    from smm_local import api
    from smm_hub import hub
    api.create_app = instrument(api.create_app);hub.create_hub = instrument(hub.create_hub)
