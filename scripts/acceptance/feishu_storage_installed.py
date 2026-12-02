"""011 installed probes: native user path plus outside-source policy/process tests.

Use --python for an already installed candidate, or --wheels to provision a
fresh environment. Fixture data is synthetic; no live credentials are used.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

TESTS=[
 'test_feishu_retention.py','test_feishu_retention_runs.py','test_feishu_retention_recovery.py',
 'test_feishu_retention_materials.py','test_feishu_retention_mutations.py','test_feishu_storage.py',
 'test_feishu_storage_entries.py','test_feishu_storage_frames.py','test_feishu_storage_retention.py',
 'test_feishu_storage_safety.py','test_feishu_storage_lifecycle.py','test_feishu_storage_access.py',
 'test_feishu_storage_legacy_order.py','test_feishu_storage_read_windows.py','test_feishu_storage_faults.py','test_feishu_retention_history.py',
 'test_011_retention_identity.py','test_011_maintenance_budget.py','test_011_native_handles.py','test_011_batch_reader.py','test_011_source_boundaries.py','test_011_terminal_handoff.py','test_011_storage_edges.py','test_011_storage_random_frames.py','test_011_storage_cleanup_api.py']
EDGE_TESTS=['test_011_storage_edges.py']
CODEC_TESTS=['test_011_storage_random_frames.py']
RECOVERY_TESTS=['test_011_storage_cleanup_api.py','test_feishu_storage_faults.py','test_011_terminal_handoff.py']
HELPERS=['feishu_storage_actors.py','document_formats_platform.py','document_formats_exit_observer.py','conftest.py','feishu_fixture.py','feishu_retention_scan.py','feishu_storage_process.py','feishu_storage_service.py','feishu_knowledge_fixture.py','test_feishu_cloud_documents.py']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--python',type=Path);p.add_argument('--wheels',type=Path)
    p.add_argument('--fixture-manifest',type=Path);p.add_argument('--suite',choices=['all','user','tests','environment','edges','codec','recovery'],default='all')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    repo=Path(__file__).resolve().parents[2];out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    if a.wheels:
        frozen=out/'input-wheels';frozen.mkdir()
        for wheel in a.wheels.resolve().glob('*.whl'):shutil.copyfile(wheel,frozen/wheel.name)
        a.wheels=frozen
    env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'};env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    commands=[]
    def run(name,argv,cwd=None,timeout=600):
        result=subprocess.run([str(v) for v in argv],cwd=cwd or out,env=env,capture_output=True,timeout=timeout)
        (out/(name+'.stdout')).write_bytes(result.stdout);(out/(name+'.stderr')).write_bytes(result.stderr)
        commands.append({'name':name,'argv':[str(v) for v in argv],'cwd':str(cwd or out),'exit_code':result.returncode,
            'stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(result.stderr).hexdigest()})
        (out/'commands.json').write_text(json.dumps(commands,ensure_ascii=False,indent=2),encoding='utf-8')
        assert result.returncode==0,(name,result.stderr.decode('utf-8','replace')[-4000:],result.stdout.decode('utf-8','replace')[-6000:])
        return result.stdout
    original={}
    if a.fixture_manifest:
        raw=a.fixture_manifest.read_bytes();original={'path':str(a.fixture_manifest.resolve()),'sha256':hashlib.sha256(raw).hexdigest()}
    python=a.python.expanduser().absolute() if a.python else None
    if a.suite in {'all','user'}:
        assert a.wheels,'native user path needs --wheels'
        run('native-user-path',[sys.executable,repo/'scripts/acceptance/feishu_knowledge_installed.py','--storage','--wheels',a.wheels.resolve(),'--output',out/'native'],timeout=900)
        python=out/'native/local-env'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    elif python is None:
        assert a.wheels,'provide --python or --wheels'
        run('create-environment',['uv','venv','--python',sys.executable,out/'environment'])
        python=out/'environment'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        wheel=next(a.wheels.resolve().glob('smm_local-*.whl'))
        requirements=out/'locked-base-requirements.txt'
        run('export-base-lock',['uv','export','--frozen','--no-emit-project','--no-hashes','--output-file',requirements],cwd=repo)
        run('install-base-runtime',['uv','pip','sync','--python',python,requirements])
        run('install-candidate',['uv','pip','install','--no-deps','--python',python,wheel])
    identity=json.loads(run('installed-identity',[python,'-I','-X','utf8','-c','import json,sys,os,getpass,smm_local;print(json.dumps({"module":smm_local.__file__,"prefix":sys.prefix,"version":sys.version,"user":getpass.getuser(),"uid":os.getuid() if hasattr(os,"getuid") else None}))']))
    assert str(repo/'src') not in identity['module'],identity
    if os.name=='nt':
        elevated=json.loads(run('ordinary-identity',[python,'-I','-X','utf8','-c','import ctypes,json;name=ctypes.create_unicode_buffer(257);size=ctypes.c_ulong(len(name));assert ctypes.windll.advapi32.GetUserNameW(name,ctypes.byref(size));print(json.dumps({"administrator":bool(ctypes.windll.shell32.IsUserAnAdmin()),"token_user":name.value}))']))
        assert not elevated['administrator'],'011 business probe must run as ordinary Windows user'
        identity['environment_user']=identity['user']
        identity['user']=elevated['token_user']  # getpass may inherit runneradmin's USERNAME.
    else:assert identity['uid']!=0,'011 business probe must run as ordinary user'
    package_hashes=json.loads(run('installed-files',[python,'-I','-X','utf8','-c',
        'import json,hashlib,pathlib,smm_local;p=pathlib.Path(smm_local.__file__).parent;print(json.dumps({f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob("*") if f.is_file() and f.suffix in {".py",".html",".js",".css"}}))']))
    site=Path(json.loads(run('guard-install-location',[python,'-I','-X','utf8','-c','import json,sysconfig;print(json.dumps(sysconfig.get_path("purelib")))'])))
    shutil.copyfile(repo/'scripts/acceptance/feishu_storage_offline_guard.py',site/'smm011_offline_guard.py')
    (site/'smm011_offline_guard.pth').write_text('import smm011_offline_guard\n',encoding='utf-8')
    wheel_identity=None
    if a.wheels:
        wheel=next(a.wheels.resolve().glob('smm_local-*.whl'))
        with zipfile.ZipFile(wheel) as archive:
            expected={n[len('smm_local/'):]:hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()
                      if n.startswith('smm_local/') and Path(n).suffix in {'.py','.html','.js','.css'}}
        assert package_hashes==expected,'installed component does not match the selected wheel'
        wheel_identity={'name':wheel.name,'sha256':hashlib.sha256(wheel.read_bytes()).hexdigest()}
    if a.suite in {'all','tests','edges','codec','recovery'}:
        requirements=out/'locked-test-requirements.txt'
        run('export-test-lock',['uv','export','--frozen','--extra','test','--no-emit-project','--no-hashes','--output-file',requirements],cwd=repo)
        run('install-test-runtime',['uv','pip','install','--python',python,'-r',requirements])
        tests=out/'outside-source-tests';tests.mkdir()
        for name in sorted(set(TESTS+HELPERS)):shutil.copyfile(repo/'tests'/name,tests/name)
        test_hashes={name:hashlib.sha256((tests/name).read_bytes()).hexdigest() for name in sorted(set(TESTS+HELPERS))}
        assert all(value==hashlib.sha256((repo/'tests'/name).read_bytes()).hexdigest() for name,value in test_hashes.items())
        (out/'test-source-sha256.json').write_text(json.dumps(test_hashes,indent=2),encoding='utf-8')
        env['ACCEPTANCE_EVIDENCE_DIR']=str(out/'test-evidence')
        selected={'edges':EDGE_TESTS,'codec':CODEC_TESTS,'recovery':RECOVERY_TESTS}.get(a.suite,TESTS)
        run('installed-policy-process-tests',[python,'-I','-X','utf8','-m','pytest',*['outside-source-tests/'+n for n in selected],'-q','--junitxml=installed-results.xml'],timeout=600)
    if a.wheels:
        hubenv=out/'hub-only-environment'
        run('create-hub-environment',['uv','venv','--python',sys.executable,hubenv])
        hubpython=hubenv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        hubwheel=next(a.wheels.resolve().glob('smm_hub-*.whl'))
        run('install-hub-only',['uv','pip','install','--python',hubpython,hubwheel])
        code='import importlib.util,json,sys;assert importlib.util.find_spec("smm_local") is None;from smm_hub._archive import Archive;from smm_hub.hub import create_hub;d=Archive(sys.argv[1]);app=create_hub(d,"isolated-011-"+"x"*40);p=d.create_project("hub-only-project");print(json.dumps({"local_absent":True,"project":p,"routes":len(app.routes)}))'
        run('hub-base-isolation',[hubpython,'-I','-X','utf8','-c',code,out/'hub-only.sqlite3'])
    scopes={'all':'installed native CLI/HTTP/stdio and declared policy/process tests',
            'user':'installed native CLI/HTTP/stdio user path',
            'tests':'installed declared policy/process tests; no native user-path rerun',
            'edges':'installed added card/preview/preflight/writer boundaries only; no native user-path rerun',
            'codec':'installed random raw-frame selection and exact lossless readback only; no native user-path rerun',
            'recovery':'installed cleanup-retry plus fault/terminal handoff regression only; no native user-path rerun',
            'environment':'installed runtime/identity/component hashes and Hub isolation only; no business-path execution'}
    result={'status':'passed','suite':a.suite,'platform':sys.platform,'installed':identity,'fixture_manifest':original,'product_files_sha256':package_hashes,'wheel':wheel_identity,
        'scope':scopes[a.suite]+'; other business scopes require their own execution records'}
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
