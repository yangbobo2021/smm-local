"""Test-only installed guard. Inactive unless explicitly enabled by the probe."""
import hashlib
import json
import os
from pathlib import Path
import sys

if os.environ.get('SMM011_OFFLINE')=='1':
    def observe(event,args):
        if event not in {'socket.connect','socket.getaddrinfo','subprocess.Popen'}:return
        if event=='subprocess.Popen':
            program=Path(os.fsdecode(args[0])).name.lower()
            accepted=program.startswith('python') or program in {'ps','ps.exe','launchctl','taskkill.exe','powershell.exe','pwsh.exe'}
            detail={'program':program,'argv_sha256':hashlib.sha256(repr(args[1]).encode()).hexdigest()}
        else:
            address=args[1] if event=='socket.connect' else (args[0],args[1])
            accepted=(event=='socket.connect' and getattr(args[0],'family',None)==1 or
                      isinstance(address,tuple) and address and address[0] in {'127.0.0.1','localhost','::1'})
            detail={'address':address}
        target=os.environ.get('SMM011_AUDIT_FILE')
        if target:
            with Path(target).open('a',encoding='utf-8') as stream:
                stream.write(json.dumps({'pid':os.getpid(),'event':event,'accepted':bool(accepted),**detail},ensure_ascii=False)+'\n')
        if not accepted:raise PermissionError('SMM011 offline probe denied external access')
    sys.addaudithook(observe)
