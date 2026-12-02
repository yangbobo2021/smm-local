"""Test-only installed guard. Inactive unless explicitly enabled by the probe."""
import hashlib
import json
import os
import re
from pathlib import Path
import sys

scope_path=Path(__file__).with_name('smm011_offline_scope.json')
scope=json.loads(scope_path.read_text(encoding='utf-8')) if scope_path.exists() else {}
enabled=os.environ.get('SMM011_OFFLINE')=='1' or scope.get('offline') is True
if enabled:
    def observe(event,args):
        if event not in {'socket.connect','socket.getaddrinfo','subprocess.Popen'}:return
        if event=='subprocess.Popen':
            executable=args[0]
            if executable is None:
                argv=args[1]
                if isinstance(argv,(list,tuple)):executable=argv[0] if argv else ''
                elif isinstance(argv,str):
                    first=re.match(r'^\s*(?:"([^"]+)"|([^\s]+))',argv)
                    executable=(first.group(1) or first.group(2)) if first else ''
            program=Path(os.fsdecode(executable or '')).name.lower()
            accepted=program.startswith('python') or program in {'ps','ps.exe','launchctl','taskkill.exe','powershell.exe','pwsh.exe'}
            detail={'program':program,'argv_sha256':hashlib.sha256(repr(args[1]).encode()).hexdigest()}
        else:
            address=args[1] if event=='socket.connect' else (args[0],args[1])
            accepted=(event=='socket.connect' and getattr(args[0],'family',None)==1 or
                      isinstance(address,tuple) and address and address[0] in {'127.0.0.1','localhost','::1'})
            detail={'address':address}
        target=os.environ.get('SMM011_AUDIT_FILE') or scope.get('audit_file')
        if target:
            with Path(target).open('a',encoding='utf-8') as stream:
                stream.write(json.dumps({'pid':os.getpid(),'event':event,'accepted':bool(accepted),**detail},ensure_ascii=False)+'\n')
        if not accepted:raise PermissionError('SMM011 offline probe denied external access')
    sys.addaudithook(observe)
