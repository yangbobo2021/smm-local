"""Scoped JBIG2 codec, actual creator OCR and existing PDF compatibility."""
from __future__ import annotations
import argparse,hashlib,importlib.metadata,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
REFERENCE_COMMIT='373c6e7b97f118d6eae0b53609a9509a7feda2f3'
REFERENCE_SHA='3836f0fd40b139800e251a01905d7e06233016dfd144fa1774dcbdca4031047b'
TESTS=['tests/test_document_formats_jbig2.py','tests/test_document_formats_pdf_safety_complete.py','tests/test_document_formats_resources.py','tests/test_document_formats_pdf_native.py']


def main():
    p=argparse.ArgumentParser();p.add_argument('--materials',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--prepare-reference',action='store_true');args=p.parse_args()
    sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'tests')];os.chdir(ROOT)
    if args.prepare_reference:
        from scripts.acceptance.document_formats_prepare import download
        value=download('https://raw.githubusercontent.com/pdfminer/pdfminer.six/'+REFERENCE_COMMIT+'/samples/contrib/pdf-with-jbig2.pdf',args.reference.resolve(),REFERENCE_SHA)
        value['license']=download('https://raw.githubusercontent.com/pdfminer/pdfminer.six/'+REFERENCE_COMMIT+'/LICENSE',args.reference.resolve().with_suffix('.LICENSE'),'f01e5d699a33766b5caf4a5099f2856aba4f3f75ea1df05dc0572b34b4bea8f2')
        print(json.dumps(value));return 0
    raw=args.reference.read_bytes();assert hashlib.sha256(raw).hexdigest()==REFERENCE_SHA
    materials=json.loads(args.materials.read_text(encoding='utf-8-sig'))
    for key in ('ocr_executable','ocr_data_dir'):assert Path(materials[key]).exists()
    os.environ.update(SMM_008_OCR_EXECUTABLE=materials['ocr_executable'],SMM_008_OCR_DATA=materials['ocr_data_dir'],SMM_008_FONT=materials['font']['path'],SMM_008_JBIG2_REFERENCE=str(args.reference.resolve()))
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    from scripts.acceptance.document_formats_source_suite import item_evidence
    import pytest
    files=sorted([*(ROOT/'src').rglob('*.py'),*(ROOT/'tests').glob('*.py'),Path(__file__).resolve(),ROOT/'pyproject.toml',ROOT/'uv.lock'])
    bindings={f.relative_to(ROOT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    import pypdfium2,pypdfium2_raw
    native_files=[f for f in Path(pypdfium2_raw.__file__).parent.iterdir() if 'pdfium' in f.name.lower() and f.suffix in {'.dll','.so','.dylib'}]
    assert len(native_files)==1
    versions={name:importlib.metadata.version(name) for name in ('pypdfium2','pdfminer.six','Pillow','psutil')}
    versions.update(pdfium=str(pypdfium2.PDFIUM_INFO),native_files={f.name:{'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bytes':f.stat().st_size} for f in native_files})
    scope={'versions':versions,'acceptance_id':'AT-SMM-008','head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'scope':'JBIG2 and affected PDF source/worker paths only, not E/H/X','python':sys.version,'platform':platform.platform(),'bindings':bindings,'tests':TESTS,'materials_sha256':hashlib.sha256(args.materials.read_bytes()).hexdigest(),'reference_sha256':REFERENCE_SHA,'reference_commit':REFERENCE_COMMIT}
    (out/'scope.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'materials.json').write_bytes(args.materials.read_bytes())
    result=int(pytest.main(['-q','--tb=short','--junitxml='+str(out/'junit.xml'),*TESTS],plugins=[item_evidence(out)]))
    assert all(hashlib.sha256(f.read_bytes()).hexdigest()==bindings[f.relative_to(ROOT).as_posix()] for f in files)
    (out/'result.json').write_text(json.dumps({'exit':result,'bindings_unchanged':True})+'\n',encoding='utf-8')
    return result


if __name__=='__main__':raise SystemExit(main())
