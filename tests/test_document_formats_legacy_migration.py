"""G11 real 006/007 sources, normal upgrade and explicit fenced restore.

TC-008-legacy: shared SC9/SC11 evidence. Candidate only until actually run.
No historical database is created by an imported current-product fixture.
"""
from contextlib import contextmanager
from io import BytesIO
import hashlib
import gzip
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import time
from urllib.request import Request, urlopen

import psutil
import pytest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = Path(__file__).with_name('document_formats_legacy_runtime.py')
FIXTURES = Path(__file__).parent / 'fixtures/document_legacy_sources'
COMMITS = {'006': '83b50fcbbad1f29484aa54104ca0f9e75d0498e3',
    '007': 'd8894d429ebe0915e377513a637b5dfc0fc7ea1a'}
BUNDLES = {'006':'cacd056307ab50f8522b8ff53d4e5f16a347e779d7b350f24ca45c411b538144',
    '007':'0837678950ddd1ae807ef48eff70ef65193b9c96d4865c87032d5eb295b69595'}
CASE_PREFIX = ''


def sha(raw): return hashlib.sha256(raw).hexdigest()


def keep(name, raw):
    if directory := os.environ.get('ACCEPTANCE_EVIDENCE_DIR'):
        path=Path(directory)/'legacy-migration'/CASE_PREFIX/name
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)


def record(name, value): keep(name+'.json',(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode())


def historical_source(tmp_path, generation):
    manifest=json.loads((FIXTURES/'manifest.json').read_text(encoding='utf-8'))
    meta=manifest['generations'][generation]
    assert meta['commit']==COMMITS[generation] and meta['bundle_sha256']==BUNDLES[generation]
    raw=(FIXTURES/meta['bundle']).read_bytes();assert sha(raw)==meta['bundle_sha256']
    exported=tmp_path/('source-'+generation);exported.mkdir()
    with tarfile.open(fileobj=BytesIO(raw),mode='r:gz') as archive:
        members=archive.getmembers();assert len(members)==len(meta['files'])
        assert len({m.name for m in members})==len(members)
        for member in members:
            path=PurePosixPath(member.name)
            assert member.isfile() and not path.is_absolute() and '..' not in path.parts
            wanted=meta['files'][member.name];body=archive.extractfile(member).read()
            assert len(body)==wanted['bytes'] and sha(body)==wanted['sha256']
            assert member.mode==int(wanted['mode'][-3:],8)
            dest=exported/member.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(body)
    assert not (exported/'src/smm_local/document_snapshots.py').exists()
    assert (exported/'src/smm_hub/documents.py').exists()==(generation=='007')
    record('historical-source',{'manifest':meta,'exported':str(exported),
        'generator_sha256':manifest['generator_sha256'],'manifest_sha256':sha((FIXTURES/'manifest.json').read_bytes())})
    return exported


class Run:
    def __init__(self, tmp_path, generation):
        global CASE_PREFIX
        CASE_PREFIX=tmp_path.name
        self.root=tmp_path;self.generation=generation
        self.old=historical_source(tmp_path,generation)
        self.state=tmp_path/'state';(self.state/'hub').mkdir(parents=True)
        (self.state/'local').mkdir()
        (self.state/'hub/hub-token').write_text('synthetic-legacy-'+generation+'-'+'x'*48, encoding='utf-8')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        self.url='http://127.0.0.1:'+str(port);self.number=0;self.servers=[]
        self.evidence=tmp_path/'runtime-evidence';self.evidence.mkdir()
        self.env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','VIRTUAL_ENV','PYTHONHOME'}}
        self.env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',SMM_SERVICE_PORT='0',SMM_LOGIN_SERVICE='0')

    def argv(self, product, operation, owner='local'):
        self.number+=1;label=f'{self.number:02d}-{operation}-{owner}'
        receipt=self.evidence/(label+'.json')
        return label,receipt,[sys.executable,'-I','-X','utf8','-B',str(DRIVER),
            '--product-root',str(product),'--state',str(self.state),'--receipt',str(receipt),
            '--generation',self.generation,'--operation',operation,'--owner',owner,'--base-url',self.url]

    def run(self, product, operation, owner='local', expected=0):
        label,receipt,argv=self.argv(product,operation,owner)
        before=time.monotonic()
        result=subprocess.run(argv,cwd=self.root,env=self.env,capture_output=True,timeout=90)
        keep(label+'.stdout',result.stdout);keep(label+'.stderr',result.stderr)
        record(label+'-process',{'argv':argv,'cwd':str(self.root),'returncode':result.returncode,
            'seconds':time.monotonic()-before,'environment':{k:self.env.get(k) for k in ('PYTHONPATH','PYTHONNOUSERSITE','SMM_SERVICE_PORT','SMM_LOGIN_SERVICE')}})
        assert receipt.exists(),result.stderr.decode(errors='replace')
        raw=receipt.read_bytes();keep(label+'-runtime.json',raw);data=json.loads(raw)
        baseline=data['guard_selftest_event_count']
        assert not [e for e in data['events'][baseline:] if e['kind'].startswith('denied-')]
        assert data['product_root']==str(product.resolve())
        assert data['utf8_mode']==1 and data['stdout_encoding'].lower().replace('_','-') in {'utf-8','utf8'}
        assert data['driver_sha256']==sha(DRIVER.read_bytes())
        for name,module in data['modules'].items():
            path=Path(module['file']);assert path.is_relative_to(product.resolve()/'src')
            assert sha(path.read_bytes())==module['sha256'],name
        if expected==0:assert result.returncode==0,result.stderr.decode(errors='replace')
        else:assert result.returncode!=0,result.stdout.decode(errors='replace')
        return data

    @contextmanager
    def server(self, product):
        label,receipt,argv=self.argv(product,'serve','hub')
        output=(self.evidence/(label+'.stdout')).open('wb');errors=(self.evidence/(label+'.stderr')).open('wb')
        process=subprocess.Popen(argv,cwd=self.root,env=self.env,stdout=output,stderr=errors)
        self.servers.append(process);stamp=None;members=[];termination_requests=[]
        try:
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                assert process.poll() is None,'legacy test Hub exited during startup'
                try:
                    p=psutil.Process(process.pid)
                    stamp={'pid':p.pid,'created':p.create_time(),'argv':p.cmdline(),'exe':p.exe(),'cwd':p.cwd()}
                    request=Request(self.url+'/v1/info',headers={'Authorization':'Bearer '+(self.state/'hub/hub-token').read_text(encoding='utf-8')})
                    with urlopen(request,timeout=.5) as response:
                        info=json.load(response)
                    actual=json.loads(receipt.read_text(encoding='utf-8'))
                    assert actual['utf8_mode']==1
                    live=[p,*p.children(recursive=True)]
                    assert any(m.pid==actual['pid'] and m.create_time()==actual['created'] for m in live)
                    record(label+'-server-start',{'argv':argv,'bootstrap':stamp,'http_info':info,
                        'actual_serving':{'pid':actual['pid'],'created':actual['created']}})
                    break
                except (OSError,psutil.NoSuchProcess):time.sleep(.02)
            else:raise AssertionError('task Hub did not become reachable')
            yield info
        finally:
            if process.poll() is None:
                try:
                    parent=psutil.Process(process.pid)
                    for p in [parent,*parent.children(recursive=True)]:
                        members.append({'pid':p.pid,'created':p.create_time(),'argv':p.cmdline(),'exe':p.exe()})
                except psutil.NoSuchProcess:pass
                if os.name=='nt':
                    for member in reversed(members):
                        try:
                            p=psutil.Process(member['pid'])
                            if p.create_time()==member['created']:
                                p.terminate();termination_requests.append({k:member[k] for k in ('pid','created')})
                        except psutil.NoSuchProcess:pass
                else:process.terminate()
            forced=False
            try:process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                forced=True
                # Only task-owned identities; never kill an unverified reused PID.
                for member in reversed(members):
                    try:
                        p=psutil.Process(member['pid'])
                        if p.create_time()==member['created']:p.kill()
                    except psutil.NoSuchProcess:pass
                process.wait(timeout=5)
            remaining=[]
            deadline=time.monotonic()+5
            while True:
                remaining=[]
                for m in members:
                    try:
                        p=psutil.Process(m['pid'])
                        if p.create_time()==m['created'] and p.is_running() and p.status()!=psutil.STATUS_ZOMBIE:remaining.append(m)
                    except psutil.NoSuchProcess:pass
                if not remaining or time.monotonic()>deadline:break
                time.sleep(.01)
            output.close();errors.close()
            if remaining:
                for member in reversed(remaining):
                    try:
                        p=psutil.Process(member['pid'])
                        if p.create_time()==member['created']:p.kill()
                    except psutil.NoSuchProcess:pass
            for suffix in ('stdout','stderr'):keep(label+'.'+suffix,(self.evidence/(label+'.'+suffix)).read_bytes())
            record(label+'-server-stop',{'stamp':stamp,'members':members,'exit':process.returncode,'forced':forced,'remaining':remaining,'termination_requests':termination_requests})
            assert not remaining and not forced
            # Uvicorn's normal signal exit is platform/version dependent; no
            # acceptance by launcher exit alone, actual serving identities end.
            expected={0,1} if os.name=='nt' else {0,-15,143}
            if os.name=='nt' and termination_requests:expected.add(15)  # psutil's explicit TerminateProcess(SIGTERM).
            assert process.returncode in expected,process.returncode
            assert receipt.exists()
            data=json.loads(receipt.read_text(encoding='utf-8'));assert data['product_root']==str(product.resolve())
            baseline=data['guard_selftest_event_count']
            assert not [e for e in data['events'][baseline:] if e['kind'].startswith('denied-')]
            for module in data['modules'].values():
                path=Path(module['file']);assert path.is_relative_to(product.resolve()/'src') and sha(path.read_bytes())==module['sha256']
            keep(label+'-runtime.json',receipt.read_bytes())
            with socket.socket() as probe:
                probe.settimeout(.5)
                reachable=probe.connect_ex(('127.0.0.1',int(self.url.rsplit(':',1)[1])))==0
            assert not reachable,'task Hub listener remains after verified member exit'

    def seed(self):
        with self.server(self.old):self.run(self.old,'seed')
        oracle=json.loads((self.state/'legacy-oracle.json').read_text(encoding='utf-8'))
        keep('legacy-oracle.json',(self.state/'legacy-oracle.json').read_bytes())
        for p in oracle['external_inputs']:
            path=Path(p);keep('inputs/'+path.relative_to(self.state).as_posix(),path.read_bytes());path.unlink()
        self.backup=self.root/'backup';self.backup.mkdir()
        for relative in ('local/archive.sqlite3','hub/smm-hub.sqlite3'):
            target=self.backup/relative;target.parent.mkdir(parents=True)
            with sqlite3.connect(self.state/relative) as source,sqlite3.connect(target) as dest:source.backup(dest)
        for owner in ('local','hub'):
            directory=self.state/owner/'.documents'
            if directory.exists():shutil.copytree(directory,self.backup/owner/'.documents')
        record('consistent-baseline',self.inventory(self.backup))
        self.snapshot('before-upgrade')

    def snapshot(self, label):
        target=self.evidence/label;target.mkdir()
        identities={}
        for relative in ('local/archive.sqlite3','hub/smm-hub.sqlite3'):
            source_path=self.state/relative;copy=target/(relative.split('/')[0]+'.sqlite3')
            with sqlite3.connect('file:'+str(source_path)+'?mode=ro',uri=True) as source,sqlite3.connect(copy) as destination:source.backup(destination)
            raw=copy.read_bytes();packed=gzip.compress(raw,mtime=0)
            keep('sqlite/'+label+'-'+copy.name+'.gz',packed)
            identities[relative]={'snapshot_sha256':sha(raw),'snapshot_bytes':len(raw),
                'gzip_sha256':sha(packed),'gzip_bytes':len(packed)}
        record('sqlite-'+label,identities)

    @staticmethod
    def inventory(directory):
        return {str(p.relative_to(directory)):{'sha256':sha(p.read_bytes()),'bytes':p.stat().st_size}
            for p in sorted(directory.rglob('*')) if p.is_file() and not p.is_symlink()}

    def restore(self, prepared):
        result=next(e['result'] for e in prepared['events'] if e['kind']=='prepare-restore')
        preserved={p:Path(p).read_bytes() for p in result['do_not_restore'] if Path(p).is_file() and not str(p).endswith('.lock')}
        assert preserved and all(p not in result['restore_files'] for p in preserved)
        for relative in ('local/archive.sqlite3','hub/smm-hub.sqlite3'):
            with sqlite3.connect('file:'+str(self.backup/relative)+'?mode=ro',uri=True) as source,sqlite3.connect(self.state/relative) as dest:source.backup(dest)
        for owner in ('local','hub'):
            directory=self.backup/owner/'.documents'
            if directory.exists():shutil.copytree(directory,self.state/owner/'.documents',dirs_exist_ok=True)
        assert all(Path(p).read_bytes()==raw for p,raw in preserved.items())
        record('explicit-consistent-restore',{'manifest':result,'preserved':{p:sha(raw) for p,raw in preserved.items()},'baseline':self.inventory(self.backup)})
        return preserved

    def preserved(self, expected, label):
        observed={}
        for name,raw in expected.items():
            path=Path(name);actual=path.read_bytes()
            keep('guards/'+label+'/'+path.relative_to(self.state).as_posix(),actual)
            observed[name]={'bytes':len(actual),'sha256':sha(actual),'expected_sha256':sha(raw)}
            assert actual==raw, ('retained guard changed',label,name)
        record('preserved-guards-'+label,observed)


@pytest.mark.parametrize('generation',['006','007'])
def test_real_legacy_archives_upgrade_preserving_references(tmp_path,generation):
    """Normal upgrade + restart + real FTS maintenance share the same old refs."""
    run=Run(tmp_path,generation)
    try:
        run.seed()
        with run.server(ROOT):run.run(ROOT,'verify')
        run.snapshot('normal-complete')
        run.run(ROOT,'rebuild')
        with run.server(ROOT):run.run(ROOT,'verify')
        run.snapshot('normal-restarted-rebuilt')
    finally:
        # Preserve partial receipts too; failures must remain reviewable.
        for path in run.evidence.iterdir():
            if path.is_file():keep('runtime/'+path.name,path.read_bytes())


@pytest.mark.parametrize('generation,owner',[('006','local'),('007','hub')])
def test_real_legacy_migration_failure_allows_explicit_fenced_restore(tmp_path,generation,owner):
    """A real new DDL fails; explicit restore retains current safety boundaries."""
    run=Run(tmp_path,generation)
    try:
        run.seed();fault=run.run(ROOT,'fault',owner,expected=1)
        denied=[e for e in fault['events'] if e['kind']=='sqlite-deny']
        assert len(denied)==1 and denied[0]['table']=='document_processing_attempts' and denied[0]['callers']
        for call in denied[0]['callers']:assert Path(call['file'])==ROOT/'src/smm_local/document_snapshots.py'
        traces=[e['sql'] for e in fault['events'] if e['kind']=='sqlite-trace']
        assert any('CREATE TABLE IF NOT EXISTS document_captures' in sql for sql in traces)
        assert any('CREATE TABLE IF NOT EXISTS document_capture_authorizations' in sql for sql in traces)
        assert any(e['kind']=='actual-sqlite-error' for e in fault['events'])
        run.snapshot('failed-migration')
        run.run(run.old,'failure-state',owner)
        # Historical restore initialization accepts harmless new empty tables.
        prepared=run.run(run.old,'prepare-restore',owner);preserved=run.restore(prepared)
        run.run(run.old,'restored',owner)
        run.preserved(preserved,'after-old-restored')
        run.run(ROOT,'fence-check',owner)
        run.preserved(preserved,'after-current-fence-check')
        run.snapshot('restored-and-fenced')
        if generation=='007':
            run.run(ROOT,'recover-explicit',owner)
            upload_guards={p:raw for p,raw in preserved.items() if p.endswith('.upload-guard.json')}
            assert upload_guards
            run.preserved(upload_guards,'after-explicit-document-recovery')
        run.snapshot('restore-complete')
    finally:
        for path in run.evidence.iterdir():
            if path.is_file():keep('runtime/'+path.name,path.read_bytes())
