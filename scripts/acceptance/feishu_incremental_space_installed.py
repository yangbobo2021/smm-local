"""Install a frozen candidate then exhaust only a separately bounded volume."""
import argparse,getpass,hashlib,json,os,shutil,subprocess,sys,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--wheels',type=Path,required=True);p.add_argument('--mount',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();root=a.output.resolve();root.mkdir(parents=True,exist_ok=False);repo=Path(__file__).resolve().parents[2];env={k:v for k,v in os.environ.items() if k!='PYTHONPATH'};env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8');commands=[]
def run(name,args,cwd=None):
 r=subprocess.run(list(map(str,args)),cwd=cwd or root,env=env,capture_output=True,timeout=300)
 (root/(name+'.stdout')).write_bytes(r.stdout);(root/(name+'.stderr')).write_bytes(r.stderr);commands.append({'name':name,'argv':list(map(str,args)),'exit_code':r.returncode});(root/'commands.json').write_text(json.dumps(commands));assert r.returncode==0,(name,r.stderr[-2000:]);return r.stdout
prefix=root/'environment';run('venv',['uv','venv','--python',sys.executable,prefix]);python=prefix/('Scripts/python.exe' if os.name=='nt' else 'bin/python');requirements=root/'requirements.txt';run('lock',['uv','export','--frozen','--no-emit-project','--no-hashes','--output-file',requirements],cwd=repo);run('base',['uv','pip','sync','--python',python,requirements]);inputs=root/'input-wheels';inputs.mkdir();wheel=next(a.wheels.resolve().glob('smm_local-*.whl'));shutil.copyfile(wheel,inputs/wheel.name);wheel=inputs/wheel.name;run('candidate',['uv','pip','install','--no-deps','--python',python,wheel]);fixture=root/'fixture';shutil.copytree(repo/'scripts/acceptance/feishu_fixture_package',fixture)
for name in ['feishu_fixture.py','feishu_knowledge_fixture.py','document_formats_platform.py']:shutil.copyfile(repo/'tests'/name,fixture/name)
run('fixture',['uv','pip','install','--no-deps','--python',python,fixture]);identity_code='import ctypes,getpass,json,os,smm_local,sys;user=getpass.getuser();\nif os.name=="nt":\n buf=ctypes.create_unicode_buffer(257);size=ctypes.c_ulong(len(buf));assert ctypes.windll.advapi32.GetUserNameW(buf,ctypes.byref(size));user=buf.value\nprint(json.dumps({"user":user,"module":smm_local.__file__,"prefix":sys.prefix}))'
identity=json.loads(run('identity',[python,'-I','-c',identity_code]));assert str(prefix) in identity['module']
# Inspect every installed product member, not only the import entry module.
with zipfile.ZipFile(wheel) as z:
 installed=Path(identity['module']).parent.parent
 for name in z.namelist():
  if name.startswith('smm_local/') and not name.endswith('/'):assert hashlib.sha256(z.read(name)).hexdigest()==hashlib.sha256((installed/name).read_bytes()).hexdigest()
run('bounded-business',[python,'-I',repo/'scripts/acceptance/feishu_incremental_space.py','--mount',a.mount.resolve(),'--output',root/'business']);business=json.loads((root/'business/result.json').read_text());assert business['status']=='passed';(root/'result.json').write_text(json.dumps({'status':'passed','installed':identity,'wheel_sha256':hashlib.sha256(wheel.read_bytes()).hexdigest(),'business':business},indent=2))
