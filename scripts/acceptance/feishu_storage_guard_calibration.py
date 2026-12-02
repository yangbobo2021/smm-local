"""Calibrate the actual installed offline guard, including fresh environments."""
import argparse
import hashlib,importlib.util,json,os,socket,subprocess,sys
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--guard',type=Path,required=True);options=parser.parse_args()
root=options.output.resolve();root.mkdir(parents=True,exist_ok=False);guard=options.guard.resolve()
for key in ('SMM011_OFFLINE','SMM011_AUDIT_FILE'):os.environ.pop(key,None)
scope=guard.with_name('smm011_offline_scope.json');assert not scope.exists(),'offline scope already belongs to another probe';scope.write_text(json.dumps({'offline':True,'audit_file':str(root/'audit.jsonl')}),encoding='utf-8')
try:
 spec=importlib.util.spec_from_file_location('smm011_offline_guard',guard);module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);assert module.enabled
 a,b=socket.socketpair();a.send(b'positive');assert b.recv(8)==b'positive';a.close();b.close()
 result=subprocess.run([sys.executable,'-I','-X','utf8','-c','print(123)'],capture_output=True);assert result.returncode==0 and result.stdout.strip()==b'123'
 if os.name=='nt':
  result=subprocess.run('"'+sys.executable+'" -I -X utf8 -c "print(123)"',capture_output=True);assert result.returncode==0 and result.stdout.strip()==b'123'
 denied=[]
 for name,action in [('dns',lambda:socket.getaddrinfo('external.example',443)),('upstream-cli',lambda:subprocess.run('lark-cli --version' if os.name=='nt' else ['lark-cli','--version']))]:
  try:action()
  except PermissionError:denied.append(name)
  else:raise AssertionError('negative control was not denied: '+name)
 assert denied==['dns','upstream-cli']
 events=[json.loads(line) for line in (root/'audit.jsonl').read_text(encoding='utf-8').splitlines()]
 assert sum(not e['accepted'] for e in events)==2
 result={'status':'passed','platform':sys.platform,'python':sys.version,'guard_sha256':hashlib.sha256(guard.read_bytes()).hexdigest(),'custom_environment_removed':True,'scope_fallback_active':True,'internal_socketpair':True,'list_subprocess':True,'quoted_string_subprocess':os.name=='nt','negative_controls':denied,'events':len(events)}
 (root/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
finally:scope.unlink()
