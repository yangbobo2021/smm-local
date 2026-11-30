"""Verify new codec bytes in both wheels and execute the private Hub import."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[2]


def run(argv,out,name):
    result=subprocess.run(list(map(str,argv)),capture_output=True,text=True,encoding='utf-8',timeout=180)
    (out/(name+'.stdout')).write_text(result.stdout,encoding='utf-8');(out/(name+'.stderr')).write_text(result.stderr,encoding='utf-8')
    assert result.returncode==0,(argv,result.stdout,result.stderr)


def main():
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    wheels=list((ROOT/'dist/packages').glob('*.whl'));rows=[];hub=None
    for wheel in wheels:
        prefix='smm_local/' if wheel.name.startswith('smm_local') else 'smm_hub/_archive/'
        if wheel.name.startswith('smm_hub'):hub=wheel
        with ZipFile(wheel) as z:
            assert z.testzip() is None
            for name in ('pdf.py','pdf_guard.py','pdf_jbig2.py'):
                member=prefix+'document_formats/'+name;source=ROOT/'src/smm_local/document_formats'/name
                assert z.read(member)==source.read_bytes()
                rows.append({'wheel':wheel.name,'member':member,'sha256':hashlib.sha256(source.read_bytes()).hexdigest()})
    assert len(rows)==6 and hub is not None
    (out/'members.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
    uv=shutil.which('uv');assert uv
    envdir=out/'hub-env';run([uv,'venv',envdir],out,'venv')
    python=envdir/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    run([uv,'pip','install','--python',python,str(hub)+'[documents]'],out,'install')
    code='''import sys,json,importlib.util,hashlib
from pathlib import Path
import pypdfium2,pypdfium2_raw
import smm_hub._archive.document_formats.pdf_guard as guard
import smm_hub._archive.document_formats.pdf_jbig2 as codec
assert importlib.util.find_spec('smm_local') is None
raw=Path(sys.argv[1]).read_bytes();report=guard.intermediate(raw,Path(sys.argv[2]))
assert report['jbig2_decodes']==1
native={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(pypdfium2_raw.__file__).parent.iterdir() if 'pdfium' in p.name.lower() and p.suffix in {'.dll','.so','.dylib'}}
print(json.dumps({'python':sys.version,'pdfium':str(pypdfium2.PDFIUM_INFO),'native_files':native,'module':codec.__file__,'codec_sha256':hashlib.sha256(Path(codec.__file__).read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(raw).hexdigest(),'report':report,'local_package_installed':False}))
'''
    run([python,'-I','-c',code,args.reference.resolve(),out/'installed-decoded.pdf'],out,'installed-guard')
    # The fresh environment is an execution fixture, not business evidence.
    # Keep commands/logs, exact wheel member hashes and the actual decoded PDF.
    shutil.rmtree(envdir)


if __name__=='__main__':main()
