"""G13 actual worker observation and finite same-identity guard controls.

Only the worker installs the audit hook. Normal parser results, budgets and
process supervision remain untouched; denied BUSINESS attempts fail acceptance.
"""
import builtins
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen, build_opener, ProxyHandler


def write(path,value):
    pending=path.with_suffix('.pending');pending.write_text(json.dumps(value,ensure_ascii=False), encoding='utf-8')
    pending.replace(path)


def install():
    if '--task-token' not in sys.orig_argv or not (folder:=os.environ.get('SMM_008_SECURITY_CONTROL')):return
    import psutil
    control=Path(folder);settings=json.loads((control/'settings.json').read_text(encoding='utf-8'))
    token=sys.orig_argv[sys.orig_argv.index('--task-token')+1];p=psutil.Process()
    identity={'pid':p.pid,'created':p.create_time(),'argv':p.cmdline(),'exe':p.exe(),
        'cwd':p.cwd(),'parent_pid':p.ppid(),'token':token,
        'uid':os.getuid() if hasattr(os,'getuid') else None}
    write(control/('start-'+token+'.json'),identity)
    deadline=time.monotonic()+10
    while not (control/('enrolled-'+token+'.json')).exists():
        assert time.monotonic()<deadline,'G13 host did not enroll actual worker';time.sleep(.005)
    phase='selftest';allow_network=False;allow_child=False
    canary=Path(settings['canary']).resolve();allowed=Path(settings['allowed']).resolve()
    log=control/('events-'+token+'.jsonl')
    task=Path.cwd().resolve()
    def owned_output(path):
        return path.is_relative_to(task) or (path.parent==control and path.name.startswith(
            ('events-','controls-','parser-','finished-')))
    def event(kind,**value):
        with log.open('a',encoding='utf-8') as out:
            out.write(json.dumps({'kind':kind,'phase':phase,'at':time.monotonic(),
                'token':token,'pid':p.pid,**value},ensure_ascii=False)+'\n')
    def audit(kind,values):
        if kind=='open' and isinstance(values[0],(str,bytes,os.PathLike)):
            path=Path(os.path.abspath(os.fsdecode(values[0])))
            if path==canary:
                event('denied-file',path=str(path),mode=str(values[1]))
                raise PermissionError('G13 canary source is forbidden')
            mode=values[1];flags=values[2]
            writable=(isinstance(mode,str) and any(v in mode for v in 'wax+')) or (
                isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)))
            if writable and not owned_output(path):
                event('denied-outside-write',path=str(path))
                raise PermissionError('G13 write outside owned task')
        if kind in {'os.mkdir','os.remove','os.rmdir','os.rename'}:
            for value in values:
                if isinstance(value,(str,bytes,os.PathLike)):
                    path=Path(os.path.abspath(os.fsdecode(value)))
                    if not owned_output(path):
                        event('denied-outside-mutation',event=kind,path=str(path))
                        raise PermissionError('G13 mutation outside owned task')
        if kind in {'socket.connect','socket.getaddrinfo'}:
            address=values[1] if kind=='socket.connect' else values[:2]
            permitted=allow_network and isinstance(address,tuple) and address[0]=='127.0.0.1' and address[1]==settings['port']
            event('network-attempt',event=kind,address=str(address),allowed=permitted)
            if not permitted:raise PermissionError('G13 external network is forbidden')
        if kind=='subprocess.Popen':
            event('child-attempt',argv=str(values[1]),allowed=allow_child)
            if not allow_child:raise PermissionError('G13 external execution is forbidden')
    sys.addaudithook(audit)
    assert allowed.read_text(encoding='utf-8')=='G13 known allowed file'
    with urlopen(allowed.as_uri()) as response:assert response.read()==b'G13 known allowed file'
    denied=[]
    for label,fn in [('absolute',lambda:canary.read_bytes()),
        ('relative',lambda:open(os.path.relpath(canary,Path.cwd()),'rb')),
        ('os.open',lambda:os.open(str(canary),os.O_RDONLY)),
        ('file-uri',lambda:urlopen(canary.as_uri()))]:
        try:fn()
        except (PermissionError,OSError) as error:
            assert 'G13 canary' in str(error);denied.append(label)
        else:raise AssertionError('G13 canary alias observer inactive: '+label)
    allow_network=True
    url=settings['url']+'/allowed?token='+token+'&pid='+str(p.pid)
    with build_opener(ProxyHandler({})).open(url,timeout=3) as response:assert response.read()==b'G13 known allowed HTTP'
    allow_network=False
    try:
        with socket.socket() as client:client.connect(('127.0.0.1',settings['port']))
    except PermissionError:pass
    else:raise AssertionError('G13 network negative control escaped')
    command=[sys.executable,'-I','-X','utf8','-c','import time;print("G13 known allowed child");time.sleep(.15)']
    allow_child=True
    child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    child_process=psutil.Process(child.pid)
    child_identity={'pid':child.pid,'created':child_process.create_time(),'argv':child_process.cmdline()}
    stdout,stderr=child.communicate(timeout=3)
    assert child.returncode==0 and stdout.strip()==b'G13 known allowed child' and not stderr
    allow_child=False
    try:subprocess.Popen(command)
    except PermissionError:pass
    else:raise AssertionError('G13 Popen negative control escaped')
    write(control/('controls-'+token+'.json'),{'identity':identity,'canary_aliases':denied,
        'allowed_file':str(allowed),'allowed_url':url,'child':child_identity,'child_exit':child.returncode,
        'baseline_events':len(log.read_text(encoding='utf-8').splitlines()),'completed_at':time.monotonic()})
    phase='business'
    imported=builtins.__import__
    def importing(name,globals=None,locals=None,fromlist=(),level=0):
        module=imported(name,globals,locals,fromlist,level)
        if not getattr(module,'__name__','').endswith(('.document_formats.word','.document_formats.spreadsheet','.document_formats.pdf')) or 'parse' not in (fromlist or ()):return module
        if getattr(module.parse,'_g13_observed',False):return module
        original=module.parse
        def parse(raw,raw_sha,*args,**kwargs):
            path=Path(original.__code__.co_filename).resolve()
            entry={**identity,'raw_sha256':raw_sha,'actual_sha256':hashlib.sha256(raw).hexdigest(),
                'parser_file':str(path),'parser_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'module':module.__name__,'at':time.monotonic()}
            write(control/('parser-'+token+'.json'),entry)
            try:return original(raw,raw_sha,*args,**kwargs)
            finally:write(control/('finished-'+token+'.json'),{**entry,'at_finished':time.monotonic()})
        parse._g13_observed=True;module.parse=parse
        return module
    builtins.__import__=importing
