"""Bounded post-review regressions; historical E/H/X evidence stays separate."""
from __future__ import annotations
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TESTS = [
    'tests/test_document_formats_recovery_identity.py',
    'tests/test_document_formats_overlap.py',
    'tests/test_document_formats_hmerge.py',
    'tests/test_document_formats_received_merges.py',
    'tests/test_document_formats_received_merge_pointers.py',
    'tests/test_document_formats_received_validation.py',
    'tests/test_document_formats_processed_acceptance.py',
    'tests/test_document_formats_transfer_recovery_controls.py',
]


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    os.chdir(ROOT)
    sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'tests')]
    from scripts.acceptance.document_formats_source_suite import item_evidence
    import pytest
    files=[p for p in (ROOT/'src').rglob('*.py')]
    files += [p for p in (ROOT/'tests').glob('*.py')]
    files += [Path(__file__).resolve(),ROOT/'pyproject.toml',ROOT/'uv.lock']
    binding={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    version={name:importlib.metadata.version(name) for name in ('pytest','pdfminer.six','pypdfium2','defusedxml')}
    scope={'schema':'smm-incremental-source-regression-v1',
        'acceptance_id':'AT-SMM-008','head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'scope':'Recovery identity, receiver merge validation and creator Word hMerge only; not E/H/X or JBIG2 acceptance',
        'python':sys.version,'platform':platform.platform(),'versions':version,'tests':TESTS,'bindings':binding}
    (out/'scope.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    code=pytest.main(['-q','--tb=short','--junitxml='+str(out/'junit.xml'),*TESTS],plugins=[item_evidence(out)])
    final_binding={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    if final_binding!=binding:raise RuntimeError('source bindings changed during execution')
    (out/'result.json').write_text(json.dumps({'exit':int(code),'bindings_unchanged':True})+'\n',encoding='utf-8')
    return int(code)


if __name__=='__main__':raise SystemExit(main())
