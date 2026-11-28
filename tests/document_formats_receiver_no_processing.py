"""Task-Hub receive guard covers direct parsers as well as processing facades."""
import builtins
import json
import os
from pathlib import Path


def install():
    if not (value := os.environ.get('SMM_008_RECEIVER_NO_PROCESSING')): return
    log = Path(value)
    from smm_local.document_formats import word, spreadsheet, pdf, ocr, pdf_guard, ooxml
    from smm_local.documents import Documents
    from smm_local.document_snapshots import Snapshots
    from smm_local import document_processing
    def forbidden(label):
        def call(*args, **kwargs):
            with log.open('a', encoding='utf-8') as output:
                output.write(json.dumps({'label': label, 'pid': os.getpid()}) + '\n')
            raise AssertionError('receive-only task Hub attempted ' + label)
        return call
    calls = []
    for module, name in [(word, 'parse'), (spreadsheet, 'parse'), (pdf, 'parse'),
                         (ocr, 'page_events'), (pdf_guard, 'intermediate'), (ooxml.Package, '__init__'),
                         (Documents, '_scan'), (Snapshots, 'process'), (document_processing, 'process')]:
        label = getattr(module, '__name__', '') + '.' + name
        wrapper = forbidden(label);setattr(module, name, wrapper);calls.append((label, wrapper))
    original_import = builtins.__import__
    def no_optional(name, *args, **kwargs):
        if name.split('.')[0] in {'pdfplumber', 'pdfminer', 'pypdfium2', 'PIL', 'defusedxml'}:
            return forbidden('import ' + name)(name)
        return original_import(name, *args, **kwargs)
    builtins.__import__ = no_optional
    from smm_hub import hub
    original = hub.create_hub
    def create(*args, **kwargs):
        app = original(*args, **kwargs)
        @app.post('/__test_direct_receiver_guard')
        def probe():
            blocked = []
            for label, call in calls:
                try: call(None, None, None)
                except AssertionError as error:
                    assert 'receive-only task Hub attempted ' + label in str(error);blocked.append(label)
                else: raise AssertionError('guard did not reject ' + label)
            try: __import__('defusedxml')
            except AssertionError: blocked.append('optional_import')
            else: raise AssertionError('optional import was allowed')
            # JSON and normal storage are positive controls in the same worker.
            assert json.loads('{"allowed":true}') == {'allowed': True}
            positive = log.parent / 'allowed-receiver-probe';positive.write_bytes(b'allowed')
            assert positive.read_bytes() == b'allowed'
            return {'pid': os.getpid(), 'blocked': blocked, 'positive': ['json', 'ordinary_file']}
        return app
    hub.create_hub = create
