"""Test-only installed child guard; loaded by a unique .pth, never sitecustomize."""
import json
import os
from pathlib import Path
import sys

if os.environ.get('SMM010_AUDIT_ROOT'):
    from document_formats_platform import internal_socketpair
    root=Path(os.environ['SMM010_AUDIT_ROOT'])
    archive=Path(os.environ['SMM010_AUDIT_DB'])
    def allowed(address):
        if not isinstance(address,tuple) or len(address)<2 or address[0] not in {'127.0.0.1','localhost','::1'}:
            return False
        try:
            endpoint=json.loads(Path(str(archive)+'.service.json').read_text(encoding='utf-8'))
            from urllib.parse import urlsplit
            return address[1]==urlsplit(endpoint['url']).port
        except (OSError,ValueError,KeyError):
            return False
    def audit(event,args):
        if event not in {'socket.connect','socket.getaddrinfo'}:
            return
        address=args[1] if event=='socket.connect' else (args[0],args[1])
        internal=(event=='socket.connect' and internal_socketpair(sys._getframe(1),args[0],address))
        accepted=internal or allowed(address)
        value={'pid':os.getpid(),'ppid':os.getppid(),'event':event,'address':address,
               'accepted':accepted,'internal_socketpair':bool(internal),
               'selftest':os.environ.get('SMM010_AUDIT_SELFTEST')=='1'}
        with (root/'network-audit.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(value,ensure_ascii=False)+'\n')
        if not accepted:
            raise OSError('SMM010 isolated probe denied external network')
    sys.addaudithook(audit)
