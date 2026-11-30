"""Real current CLI/MCP child with archived-source and processing guards."""
from pathlib import Path
import atexit, hashlib, json, os, runpy, sys, time

root, oracle_path, log, module, *arguments = sys.argv[1:]
root=Path(root).resolve();oracle=json.loads(Path(oracle_path).read_text(encoding='utf-8'));log=Path(log)
protected={os.path.normcase(os.path.abspath(p)) for p in oracle['external_inputs']}
stream=log.open('x',encoding='utf-8',buffering=1)
def event(kind, **fields):
    stream.write(json.dumps({'kind':kind,'pid':os.getpid(),'time':time.time(),**fields},ensure_ascii=False)+'\n')
def audit(kind, values):
    if kind=='open' and isinstance(values[0],(str,bytes)):
        name=os.path.normcase(os.path.abspath(os.fsdecode(values[0])))
        if name in protected:event('denied-source-read',path=name);raise PermissionError('legacy entry source guard')
    if kind=='import' and str(values[0]).startswith('smm_local.document_formats'):
        event('denied-processing-import',name=str(values[0]));raise AssertionError('legacy entry processing guard')
    if kind=='subprocess.Popen':
        event('denied-child',executable=str(values[0]));raise AssertionError('legacy entry child guard')
    if kind in NETWORK_EVENTS:
        allowed,internal,local_name,address,reply=network_decision(kind,values,sys._getframe(1),endpoints,listeners)
        event('network-observation',audit_event=kind,address=address,allowed=allowed,internal_socketpair=internal,local_name_metadata=local_name,server_reply=reply)
        if not allowed:event('denied-network',audit_event=kind);raise AssertionError('legacy entry network guard')
sys.path.insert(0,str(root/'scripts/acceptance'))
from document_formats_guard_primitives import AUDIT_PRIMITIVES
exec(AUDIT_PRIMITIVES)
from urllib.parse import urlsplit
hub=urlsplit(oracle['config']['address'])
assert hub.hostname=='127.0.0.1' and hub.port is not None
endpoints={(hub.hostname,hub.port)}
listeners={('127.0.0.1',int(arguments[1]))} if module=='legacy-local-web' else set()
sys.path.insert(0,str(root/'src'));sys.addaudithook(audit)
# Real positive/negative controls precede product loading and are explicitly
# separated from the actual product-query event window.
control=log.with_suffix('.allowed');control.write_text('LEGACY ENTRY CONTROL',encoding='utf-8')
assert control.read_text(encoding='utf-8')=='LEGACY ENTRY CONTROL'
try:open(oracle['external_inputs'][0],'rb')
except PermissionError:pass
else:raise AssertionError('source guard not effective')
try:__import__('smm_local.document_formats')
except AssertionError:pass
else:raise AssertionError('processing guard not effective')
try:
    with socket.socket() as channel:channel.connect(('127.0.0.1',1))
except AssertionError as error:assert 'legacy entry network guard' in str(error)
else:raise AssertionError('network guard not effective')
event('controls-complete',allowed=str(control))
def finish():
    if getattr(finish,'done',False):return
    finish.done=True
    files={}
    for name,mod in list(sys.modules.items()):
        if name.startswith(('smm_local','smm_hub')) and getattr(mod,'__file__',None):
            p=Path(mod.__file__).resolve();assert p.is_relative_to(root/'src')
            files[name]={'file':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    event('entry-finished',module=module,files=files,utf8_mode=sys.flags.utf8_mode,argv=sys.orig_argv)
    stream.flush()
atexit.register(finish)
sys.argv=[module,*arguments]
if module == 'legacy-local-web':
    import psutil, uvicorn
    from smm_local.core import Archive
    from smm_local.api import create_app
    database, port, nonce = arguments
    app=create_app(Archive(database),auto_sync=False,sync_on_start=False)
    from contextlib import asynccontextmanager
    original_lifespan=app.router.lifespan_context
    @asynccontextmanager
    async def observed_lifespan(app):
        async with original_lifespan(app):yield
        # Uvicorn may restore/re-raise SIGTERM after clean lifespan shutdown.
        # Preserve actual final module/guard records before that native signal.
        finish()
    app.router.lifespan_context=observed_lifespan
    identity={'pid':os.getpid(),'created':psutil.Process().create_time(),'database':database,
        'nonce':nonce,'argv':sys.orig_argv,'executable':psutil.Process().exe()}
    @app.get('/__legacy_entry_identity')
    def actual_identity():return identity
    # Test-owned loopback server only: native TerminateProcess skips lifespan
    # and atexit on Windows. Shut down through Uvicorn's normal exit path.
    from fastapi import Request
    from fastapi.responses import JSONResponse
    @app.post('/__legacy_entry_shutdown')
    async def shutdown(request: Request):
        if (await request.json()).get('nonce') != nonce:
            return JSONResponse({'error': 'wrong test nonce'}, status_code=403)
        server.should_exit=True
        return identity
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=int(port),log_level='warning'))
    event('actual-local-web',**identity)
    server.run()
else:runpy.run_module(module,run_name='__main__')
