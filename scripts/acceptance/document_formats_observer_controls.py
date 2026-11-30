"""Keep one complete evidence namespace for each native observer calibration."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import xml.etree.ElementTree as ET

from document_formats_source_suite import ROOT, bindings, item_evidence, write

TESTS = [
    'tests/test_document_formats_hub_shutdown.py',
    'tests/test_document_formats_scm_stop_retry.py',
    'tests/test_document_formats_lifecycle_table_observer.py',
    'tests/test_document_formats_failure_detail_capture.py',
    'tests/test_document_formats_browser_session.py',
    'tests/test_document_formats_browser_session_integration.py',
    'tests/test_document_formats_browser_session_production.py',
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    import pytest
    before = bindings()
    write(output / 'before-bindings.json', before)
    command = ['-q', '-rA', '--junitxml', str(output / 'junit.xml'), *TESTS]
    write(output / 'controller.json', {'argv': command, 'executable': sys.executable,
          'python': sys.version, 'platform': platform.platform(),
          'uid': os.getuid() if hasattr(os, 'getuid') else None,
          'scope': 'Method calibration only; not native service/business acceptance.'})
    # Per-item capture owns the namespace. A session-level directory could
    # overwrite same-named traces/inputs or package case-map before we read it.
    previous = os.environ.pop('ACCEPTANCE_EVIDENCE_DIR', None)
    try:
        code = int(pytest.main(command, plugins=[item_evidence(output)]))
    finally:
        if previous is not None:os.environ['ACCEPTANCE_EVIDENCE_DIR'] = previous
    after = bindings()
    write(output / 'after-bindings.json', after)
    cases = json.loads((output / 'case-map.json').read_text(encoding='utf-8'))
    nodes = list(ET.parse(output / 'junit.xml').getroot().iter('testcase'))
    incomplete = [node.attrib.get('name') for node in nodes
                  if any(node.find(kind) is not None for kind in ('failure', 'error', 'skipped'))]
    ready = code == 0 and before == after and bool(nodes) and len(nodes) == len(cases) and not incomplete
    write(output / 'result.json', {'status': 'ready' if ready else 'failed', 'pytest_exit_code': code,
          'bindings_unchanged': before == after, 'collected_items': len(cases),
          'reported_items': len(nodes), 'failed_error_or_skipped': incomplete,
          'scope': 'Original per-item method controls, not OS service/H3/H/R008 passed.'})
    raise SystemExit(0 if ready else code or 1)


if __name__ == '__main__':main()
