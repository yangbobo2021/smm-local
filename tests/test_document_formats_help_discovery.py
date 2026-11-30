"""G12: real command help, frozen documentation, and no state side effects.

Only source-component discovery. Installed E workflows separately establish
actual business input provenance and the complete user path.
"""
from __future__ import annotations
import atexit
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

import pytest

ROOT=Path(__file__).resolve().parents[1]
DOCUMENTS=('README.md','TRIAL_GUIDE.md','skills/smm-search/SKILL.md','scripts/acceptance/README.md')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def anchors(text):
    seen={};values=set()
    for match in re.finditer(r'^#{1,6}\s+(.+?)\s*#*\s*$',text,re.M):
        name=re.sub(r'\[([^]]+)\]\([^)]*\)',r'\1',match[1])
        name=html.unescape(re.sub(r'<[^>]*>','',name))
        name=re.sub(r'[^\w\- ]','',name.lower()).replace(' ','-')
        index=seen.get(name,0);seen[name]=index+1
        values.add(name+('-'+str(index) if index else ''))
    # Published guides retain explicit anchors for stable legacy links.
    # Heading slugs alone miss those real targets and falsely report broken links.
    values.update(html.unescape(value) for value in re.findall(
        r"""<a\s+(?:id|name)=["']([^"']+)["']\s*>\s*</a>""", text, re.I))
    return values


def test_documentation_anchor_inventory_preserves_explicit_targets():
    document = '<a id="旧入口"></a>\n<a name="legacy-name"></a>\n## 新标题\n## 新标题\n'
    found = anchors(document)
    assert {'旧入口', 'legacy-name', '新标题', '新标题-1'} <= found
    assert '不存在的入口' not in found
    assert '虚构入口' not in anchors('旧入口文字 [链接](#虚构入口)')


def freeze_documents(root, keep):
    # These are the actual Markdown links used in the four current entry
    # documents; external URLs are recorded, never fetched by this node.
    frozen={};links=[]
    for name in DOCUMENTS:
        path=root/name;raw=path.read_bytes();text=raw.decode('utf-8')
        keep('documents/'+name,raw);frozen[name]={'bytes':len(raw),'sha256':sha(raw)}
        for match in re.finditer(r'\[([^\]\n]+)\]\(([^)\n]+)\)',text):
            target=match[2];url=urlsplit(target)
            if url.scheme or url.netloc:
                links.append({'from':name,'label':match[1],'href':target,'kind':'external_not_requested'});continue
            dest=(path.parent/unquote(url.path)).resolve() if url.path else path
            assert dest.is_relative_to(root),target
            assert dest.exists(),(name,target)
            item={'from':name,'label':match[1],'href':target,'kind':'local',
                'resolved':str(dest.relative_to(root)),'fragment':unquote(url.fragment)}
            if dest.is_file():
                body=dest.read_bytes();item.update(bytes=len(body),sha256=sha(body))
                if url.fragment:
                    assert dest.suffix=='.md',target
                    assert unquote(url.fragment) in anchors(body.decode('utf-8')),(name,target)
            else:assert not url.fragment,target
            links.append(item)
    assert any(x['from']=='README.md' and x.get('resolved')=='TRIAL_GUIDE.md'
        and x['fragment']=='wordexcelpdf008开发中尚未发布' for x in links)
    # Version/ownership boundaries are part of discoverability, not new tools.
    guide=(root/'TRIAL_GUIDE.md').read_text(encoding='utf-8');skill=(root/'skills/smm-search/SKILL.md').read_text(encoding='utf-8')
    assert all(word in guide for word in ('processing-status','processing-configure','retry_target','--original-output','--view table'))
    assert all(word in skill for word in ('list_document_sources','search_documents','read_document',
        'three read-only MCP','original-info','never through MCP base64'))
    return {'documentation_root':str(root),'files':frozen,'links':links}


def state_snapshot(root):
    if not root.exists():return {'exists':False,'files':{},'databases':{}}
    files={};databases={}
    for path in [root,*sorted(root.rglob('*'))]:
        assert not path.is_symlink(),path
        stat=path.stat();item={'kind':'directory' if path.is_dir() else 'file',
            'mode':stat.st_mode,'mtime_ns':stat.st_mtime_ns,'inode':stat.st_ino}
        if path.is_file():
            raw=path.read_bytes();item.update(bytes=len(raw),sha256=sha(raw))
        files[str(path.relative_to(root))]=item
        if path.is_file() and path.suffix=='.sqlite3':
            # No other process holds these task databases. Immutable read-only
            # inspection itself cannot create WAL/SHM or initialize a schema.
            with sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True) as con:
                con.row_factory=sqlite3.Row
                names={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                tables={}
                for name in sorted(names):
                    if name.startswith('sqlite_') or '_fts' in name:continue
                    values=[dict(r) for r in con.execute('SELECT * FROM "'+name+'"')]
                    tables[name]=sorted(values,key=lambda row:json.dumps(row,sort_keys=True))
                databases[str(path.relative_to(root))]=tables
    return {'exists':True,'files':files,'databases':databases}


def help_child(payload, receipt):
    """Audit real CLI startup; no product function/parser result is replaced."""
    product=Path(payload['product_root']).resolve()
    sys.path.insert(0,str(product/'src'))
    source=Path(payload['source']).resolve();watched=Path(payload['state']).resolve()
    allowed=Path(payload['allowed']).resolve()
    import psutil
    process=psutil.Process()
    data={'pid':process.pid,'created':process.create_time(),'argv':sys.orig_argv,
        'cwd':str(Path.cwd()),'sys_path':list(sys.path),'module':payload['module'],
        'utf8_mode':sys.flags.utf8_mode,'stdout_encoding':sys.stdout.encoding,
        'business_argv':payload['argv'],'product_root':str(product),
        'driver_sha256':sha(Path(__file__).read_bytes()),'events':[]}
    evidence=Path(receipt)
    def emit(kind,**value):data['events'].append({'kind':kind,**value})
    def save():
        modules={}
        for name,module in list(sys.modules.items()):
            if name in {'smm_local','smm_hub'} or name.startswith(('smm_local.','smm_hub.')):
                filename=getattr(module,'__file__',None)
                if filename:
                    path=Path(filename).resolve()
                    modules[name]={'file':str(path),'sha256':sha(path.read_bytes())}
        data['modules']=modules
        evidence.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    atexit.register(save)
    home=Path.home()
    protected=(source.parent,watched/'sources',home/'.codex',home/'.claude')
    def is_below(path, roots):
        if not isinstance(path,(str,bytes,os.PathLike)):return False
        path=Path(os.path.abspath(os.fsdecode(path)))
        return any(path==r or path.is_relative_to(r) for r in roots)
    def audit(event,values):
        if event=='open' and is_below(values[0],protected):
            emit('denied-source-open',path=os.fsdecode(values[0]))
            raise PermissionError('G12 source read guard')
        if event in {'os.listdir','os.scandir'} and is_below(values[0],protected):
            emit('denied-source-scan',path=os.fsdecode(values[0]))
            raise PermissionError('G12 source scan guard')
        if event=='sqlite3.connect':
            emit('denied-database-connect',path=str(values[0]))
            raise PermissionError('G12 help must finish before archive initialization')
        if event=='subprocess.Popen':
            emit('denied-child',argv=str(values[1]))
            raise PermissionError('G12 child/probe guard')
        if event=='socket.connect':
            emit('denied-network',address=str(values[1]))
            raise PermissionError('G12 network guard')
        if event=='open' and is_below(values[0],(watched,)):
            # Reads are permitted except original inputs. Record any attempt to
            # write even if a product catches the exception and still exits0.
            mode=values[1];flags=values[2]
            writable=(isinstance(mode,str) and any(x in mode for x in 'wax+')) or (
                isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)))
            if writable:
                emit('denied-state-write',path=os.fsdecode(values[0]))
                raise PermissionError('G12 help state-write guard')
        if event in {'os.mkdir','os.remove','os.rmdir','os.rename','os.chmod'} and any(
            is_below(v,(watched,)) for v in values if isinstance(v,(str,bytes,os.PathLike))):
            emit('denied-state-mutation',event=event,args=list(map(str,values)))
            raise PermissionError('G12 help state-mutation guard')
    sys.addaudithook(audit)
    assert allowed.read_text(encoding='utf-8')=='known allowed fixture'
    probes=[('source',lambda:source.read_bytes()),('scan',lambda:list(source.parent.iterdir())),
        ('database',lambda:sqlite3.connect(str(watched/'must-not-exist.sqlite3'))),
        ('child',lambda:subprocess.run([sys.executable,'-c','pass']))]
    for name,probe in probes:
        try:probe()
        except PermissionError:pass
        else:raise AssertionError('G12 '+name+' guard self-test was inactive')
    for address in [('127.0.0.1',9),('203.0.113.1',9)]:
        try:
            with socket.socket() as sock:sock.connect(address)
        except PermissionError:pass
        else:raise AssertionError('G12 network guard self-test was inactive')
    data['selftest_events']=len(data['events'])
    assert data['selftest_events']==6
    expected_entry=Path(importlib.util.find_spec(payload['module']).origin).resolve()
    def entered(frame,event,arg):
        if event=='call' and frame.f_code.co_name=='main' and Path(frame.f_code.co_filename).resolve()==expected_entry:
            data['actual_cli_entry']={'file':str(expected_entry),'sha256':sha(expected_entry.read_bytes()),
                'function':frame.f_code.co_name,'module':frame.f_globals.get('__name__')}
            sys.setprofile(None)
    sys.setprofile(entered)
    sys.argv=[payload['program'],*payload['argv']]
    try:runpy.run_module(payload['module'],run_name='__main__')
    except SystemExit as result:
        data['exit']=result.code or 0
        if data['exit']!=0:raise
    else:data['exit']=0
    sys.setprofile(None)
    assert 'actual_cli_entry' in data
    assert len(data['events'])==data['selftest_events'],data['events']
    save()


def commands(owner,state):
    common=[('documents',('documents',),('processing-status','processing-configure','reprocess','read')),
        ('processing-status',('documents','processing-status','--check'),('--check',)),
        ('processing-configure',('documents','processing-configure'),('--expected-revision','--ocr-executable','--ocr-data-dir','--languages')),
        ('reprocess',('documents','reprocess'),('--document-id','--capture-id','--expected-attempt-id','--expected-version','--expected-processing-version')),
        ('read',('documents','read'),('--reference','--view','text','table','original-info','--table-id','--original-output')),
        ('table-view',('documents','read','--view','table'),('--row-start','--row-end','--column-start','--column-end')),
        ('original-info',('documents','read','--view','original-info'),('original-info','--original-output')),
        ('original-output',('documents','read','--original-output',str(state/'export-must-not-exist.pdf')),('--original-output',))]
    top=[('top',[],('documents',) if owner=='local' else ('hub','serve-hub'))]
    prefix=[] if owner=='local' else ['hub','--state-dir',str(state)]
    if owner=='hub':top.append(('hub',prefix,('documents','--state-dir')))
    return top+[(name,[*prefix,*path],tokens) for name,path,tokens in common]


def seed_existing(state,owner):
    from smm_local.core import Archive
    from smm_local.documents import Documents
    state.mkdir();sources=state/'sources';sources.mkdir()
    ready=sources/'ready.txt';ready.write_bytes('helpcontrol 中文\r\nUnchanged Ω'.encode())
    pending=sources/'pending.txt';pending.write_text('must not be scanned', encoding='utf-8')
    database=state/('archive.sqlite3' if owner=='local' else 'smm-hub.sqlite3')
    archive=Archive(database)
    archive.set_settings(codex_root=str(sources),claude_root=str(sources),sync_paused=True)
    if owner=='local':
        project=archive.create_project('help existing');documents=Documents(archive)
        source=documents.add(str(ready),project_ids=[project['id']]);documents.refresh(source['id'])
        documents.add(str(pending),project_ids=[project['id']])
        from smm_local.document_sync import DocumentSync
        DocumentSync(archive)  # A real default-off document protection record.
    else:
        from smm_hub.documents import HubDocuments
        documents=HubDocuments(archive);context=documents.context()
        project=documents.project_create({**context,'name':'help existing','kind':'ordinary'})
        source=documents.native('add',{**context,'path':str(ready),'project_ids':[project['id']]})
        documents.native('refresh',context,source['id'])
        documents.native('add',{**context,'path':str(pending),'project_ids':[project['id']]})
    # Ensure a durable main database before immutable read-only observations.
    with archive.connect() as con:con.execute('PRAGMA wal_checkpoint(TRUNCATE)')


@pytest.mark.parametrize('owner',['local','hub'])
@pytest.mark.parametrize('existing',[False,True],ids=['new-path','existing-archive'])
def test_document_formats_help_and_documentation_have_no_business_side_effects(tmp_path,owner,existing):
    """TC-008-legacy/discoverability: G12 help only, not full installed E."""
    evidence=tmp_path/'evidence';evidence.mkdir()
    def keep(name,raw):
        dest=evidence/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        if directory:=os.environ.get('ACCEPTANCE_EVIDENCE_DIR'):
            copy=Path(directory)/'help-discovery'/(owner+'-'+('existing' if existing else 'new'))/name
            copy.parent.mkdir(parents=True,exist_ok=True);copy.write_bytes(raw)
    def record(name,value):keep(name+'.json',(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())
    docroot=Path(os.environ.get('SMM_008_DOCUMENTATION_ROOT',str(ROOT))).resolve()
    ledger=freeze_documents(docroot,keep);record('frozen-documentation',ledger)
    assert anchors('# Same\n# Same\n## Word、Excel、PDF（008，开发中，尚未发布）\n')=={
        'same','same-1','wordexcelpdf008开发中尚未发布'}
    assert 'absent-heading' not in anchors('# Real heading\n')
    state=tmp_path/'state'
    if existing:seed_existing(state,owner)
    traps=tmp_path/'source-traps';traps.mkdir();source=traps/'secret.txt';source.write_text('known protected fixture', encoding='utf-8')
    allowed=tmp_path/'allowed.txt';allowed.write_text('known allowed fixture', encoding='utf-8')
    before=state_snapshot(state);record('before-state',before)
    module='smm_local.cli' if owner=='local' else 'smm_hub.cli'
    database=state/('archive.sqlite3' if owner=='local' else 'smm-hub.sqlite3')
    env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','PYTHONHOME','VIRTUAL_ENV'}}
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',COLUMNS='120',PYTHONUTF8='1')
    try:
        for number,(name,path,tokens) in enumerate(commands(owner,state),1):
            label=f'{number:02d}-{name}'
            payload={'product_root':str(ROOT),'module':module,'program':'smm' if owner=='local' else 'smm-hub',
                'argv':['--db',str(database),*path,'--help'],'source':str(source),
                'state':str(state),'allowed':str(allowed)}
            request=evidence/(label+'-request.json');request.write_text(json.dumps(payload), encoding='utf-8')
            receipt=evidence/(label+'-receipt.json')
            argv=[sys.executable,'-I','-X','utf8','-B',str(Path(__file__).resolve()),'--g12-child',str(request),str(receipt)]
            start=time.monotonic();result=subprocess.run(argv,cwd=tmp_path,env=env,capture_output=True,timeout=30)
            keep(label+'.stdout',result.stdout);keep(label+'.stderr',result.stderr)
            record(label+'-process',{'argv':argv,'business_argv':payload['argv'],'cwd':str(tmp_path),
                'returncode':result.returncode,'seconds':time.monotonic()-start,'module':module})
            if receipt.exists():keep(label+'-receipt.json',receipt.read_bytes())
            assert result.returncode==0,result.stderr.decode(errors='replace')
            assert not result.stderr,result.stderr.decode(errors='replace')
            text=result.stdout.decode('utf-8');assert 'usage:' in text.lower()
            normalized=''.join(text.split())
            for token in tokens:assert ''.join(token.split()) in normalized,(name,token,text)
            if name=='documents':
                choices=[set(group.split(',')) for group in re.findall(r'\{([^{}]+)\}',text)]
                assert any('read' in group and 'reprocess' in group and not {'table','original'}&group for group in choices)
            data=json.loads(receipt.read_text(encoding='utf-8'));assert data['exit']==0 and data['selftest_events']==6
            assert data['utf8_mode']==1 and data['stdout_encoding'].lower().replace('_','-') in {'utf-8','utf8'}
            assert len(data['events'])==6 and data['module']==module
            assert data['driver_sha256']==sha(Path(__file__).read_bytes())
            entry=ROOT/'src'/(module.replace('.','/')+'.py')
            assert data['actual_cli_entry']['file']==str(entry)
            assert data['actual_cli_entry']['sha256']==sha(entry.read_bytes())
            assert data['modules'],data
            for imported,item in data['modules'].items():
                filename=Path(item['file']);assert filename.is_relative_to(ROOT/'src'),(imported,item)
                assert sha(filename.read_bytes())==item['sha256']
            after=state_snapshot(state);record(label+'-after-state',after)
            assert after==before,(name,'help changed state files/DB/settings/guards')
        for name,expected in ledger['files'].items():
            assert sha((docroot/name).read_bytes())==expected['sha256']
        for link in ledger['links']:
            if link['kind']=='local' and 'sha256' in link:
                assert sha((docroot/link['resolved']).read_bytes())==link['sha256']
        record('complete',{'owner':owner,'existing':existing,'commands':len(commands(owner,state)),
            'unchanged':True,'documentation':ledger,'scope':'source help/docs only; full installed business provenance belongs to E'})
    finally:
        for path in sorted(evidence.rglob('*')):
            if path.is_file():keep('retained/'+str(path.relative_to(evidence)),path.read_bytes())


if __name__=='__main__':
    assert sys.argv[1]=='--g12-child'
    help_child(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')),sys.argv[3])
