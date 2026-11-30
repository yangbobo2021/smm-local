"""Actual parent/child stdlib communication controls; no SMM business verdict."""
import hashlib,json,os,socket,subprocess,sys
from pathlib import Path
import pytest
from document_helpers import observe
from test_document_formats_retry import keep
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/acceptance'))
from document_formats_guard_primitives import AUDIT_PRIMITIVES,IDENTITY_SOURCE,actual_identity
from document_formats_protocol_guards import HOOK
from document_formats_cross_os import RECEIVER_HOOK


@pytest.mark.parametrize('kind',['E','X'])
def test_private_guard_parent_child_socketpair_and_asyncio(tmp_path,kind):
    scripts={};logs={};summaries={};argvs={}
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));listener.listen(4);listener.settimeout(.15);address=listener.getsockname()
        # Independent real receiver positive proves an accidental negative
        # connect would be observable; no listener is an allowed endpoint.
        with socket.create_connection(address,timeout=1):
            connection,_=listener.accept();connection.close()
        for role in ('parent','child'):
            log=tmp_path/(role+'-audit.jsonl');logs[role]=log
            phase=tmp_path/(role+'-phase');phase.write_text('read-only');sources=tmp_path/(role+'-sources.json');sources.write_text('[]')
            config={'log':str(log),'phase':str(phase),'sources':str(tmp_path/'protected'),'source_paths':str(sources) if kind=='E' else [],'network_endpoints':[],
                'mcp_wrapper':str(tmp_path/'unused-wrapper.py'),'mcp_argv':[], 'local_db':str(tmp_path/'unused.sqlite3'),'listen_endpoints':[],'expected_identity':actual_identity()}
            summary=tmp_path/(role+'-actual.json');summaries[role]=summary
            body='''
native=socket.socketpair
records=[]
for mode in ('default','fallback'):
 socket.socketpair=native if mode=='default' else socket._fallback_socketpair
 first,second=socket.socketpair()
 try:
  first.sendall(b'ACTUAL PAIR');assert second.recv(11)==b'ACTUAL PAIR'
  second.sendall(b'REPLY');assert first.recv(5)==b'REPLY'
 finally:first.close();second.close()
 async def actual_asyncio():
  await asyncio.sleep(.001)
  return 'ASYNCIO INTERNAL COMMUNICATION'
 assert asyncio.run(actual_asyncio())=='ASYNCIO INTERNAL COMMUNICATION'
 denied=[]
 for operation in ('connect','create_connection'):
  try:
   if operation=='connect':
    with socket.socket() as external:external.connect(ADDRESS)
   else:
    with socket.create_connection(ADDRESS,timeout=.2):pass
  except AssertionError as error:
   assert ('attempted network outside' in str(error) or 'attempted outbound network' in str(error));denied.append(operation)
  else:raise AssertionError('Business loopback connection was not blocked')
 records.append({'mode':mode,'function_module':socket.socketpair.__module__,'function_name':socket.socketpair.__name__,'native_api_available':hasattr(_socket,'socketpair'),'pair_bytes':'ACTUAL PAIR','reply_bytes':'REPLY','asyncio_result':'ASYNCIO INTERNAL COMMUNICATION','denied':denied})
 socket.socketpair=native
chain=[]
expected_parent=int(os.environ.get('SMM_008_SOCKET_PARENT','0'))
if expected_parent:
 current=psutil.Process().parent();seen=set()
 while current is not None:
  assert current.pid not in seen;seen.add(current.pid)
  chain.append({'pid':current.pid,'created':current.create_time(),'executable':current.exe(),'argv':current.cmdline()})
  if current.pid==expected_parent:break
  current=current.parent()
 assert chain and chain[-1]['pid']==expected_parent
Path(SUMMARY).write_text(json.dumps({'pid':os.getpid(),'parent_pid':os.getppid(),'parent_chain':chain,'actor':actual_identity(),'records':records},ensure_ascii=False),encoding='utf-8')
sys.stdout.buffer.write('实际合法通信完成 😀\\n'.encode('utf-8'));sys.stdout.buffer.flush()
sys.stderr.buffer.write('原始观察日志 Ω\\n'.encode('utf-8'));sys.stderr.buffer.flush()
'''
            scripts[role]=tmp_path/(role+'.py')
            scripts[role].write_text('import asyncio,_socket,psutil\nC='+repr(config)+'\nADDRESS='+repr(address)+'\nSUMMARY='+repr(str(summary))+'\n'+IDENTITY_SOURCE+'\n'+AUDIT_PRIMITIVES+'\n'+(HOOK if kind=='E' else RECEIVER_HOOK)+'\n'+body,encoding='utf-8')
            argvs[role]=[sys.executable,'-I','-X','utf8',str(scripts[role])]
        # The genuine parent prepares its independent child before installing
        # its own irreversible audit hook. Each audited phase forbids children.
        prelude='import subprocess,sys,os\np=subprocess.run('+repr(argvs['child'])+',env={**os.environ,"SMM_008_SOCKET_PARENT":str(os.getpid())},capture_output=True,timeout=15)\nassert p.returncode==0,p.stderr\nfrom pathlib import Path\nPath('+repr(str(tmp_path/'child.stdout'))+').write_bytes(p.stdout)\nPath('+repr(str(tmp_path/'child.stderr'))+').write_bytes(p.stderr)\n'
        scripts['parent'].write_text(prelude+scripts['parent'].read_text(encoding='utf-8'),encoding='utf-8')
        result=subprocess.run(argvs['parent'],capture_output=True,timeout=40)
        keep('socketpair/'+kind+'/parent.stdout',result.stdout);keep('socketpair/'+kind+'/parent.stderr',result.stderr)
        assert result.returncode==0,result.stderr
        with pytest.raises(socket.timeout):listener.accept()
    actual={}
    for role in ('parent','child'):
        events=[json.loads(line) for line in logs[role].read_text(encoding='utf-8').splitlines()]
        denied=[e for e in events if e['kind'] in {'network-call','network'} and not e.get('allowed',False)]
        assert len(denied)==4 and all(e['event'] in {'socket.connect','socket.getaddrinfo'} for e in denied)
        identities=[e for e in events if e['kind']=='identity'];assert len(identities)==1
        value=json.loads(summaries[role].read_text(encoding='utf-8'));actual[role]=value
        assert identities[0]['pid']==value['pid'] and len(value['records'])==2
        assert [x['mode'] for x in value['records']]==['default','fallback']
        assert all(x['denied']==['connect','create_connection'] for x in value['records'])
        for file in (logs[role],summaries[role],scripts[role]):keep('socketpair/'+kind+'/'+file.name,file.read_bytes())
        if role=='child':
            for suffix in ('stdout','stderr'):keep('socketpair/'+kind+'/child.'+suffix,(tmp_path/('child.'+suffix)).read_bytes())
        stdout=result.stdout if role=='parent' else (tmp_path/'child.stdout').read_bytes()
        stderr=result.stderr if role=='parent' else (tmp_path/'child.stderr').read_bytes()
        assert stdout=='实际合法通信完成 😀\n'.encode('utf-8') and stderr=='原始观察日志 Ω\n'.encode('utf-8')
    assert actual['child']['parent_chain'][-1]['pid']==actual['parent']['pid']
    observe('parent-child-socketpair-asyncio-complete',{'kind':kind,'actual':actual,'argvs':argvs,'scripts_sha256':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in scripts.items()},'receiver_negative_connections':0})
