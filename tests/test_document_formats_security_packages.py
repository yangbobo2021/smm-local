"""G13 finite real worker/public-creator hostile OPC witnesses.

Read-source races and P/Q lifecycle belong to the separate owning tests.
Encrypted fixtures are immutable inputs owned by their existing generator.
"""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from threading import Event, Thread
import time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
from zipfile import ZipFile

import psutil
import pytest

from document_helpers import observe, ROOT
from document_formats_fixtures import docx_fixture
from document_formats_security_cases import word_cases,ignored_external_word,file_dde_workbook
from test_document_formats_management import Creator
from test_document_formats_retry import keep
from test_document_formats_installed_minimum import assert_complete_source_text
from test_hub_documents_contracts import w
from document_formats_platform import process_identity,enrolled_worker_members
from document_formats_exit_observer import waiting_for_owned_exit


def sha(raw):return hashlib.sha256(raw).hexdigest()


@contextmanager
def worker_observer(tmp_path,monkeypatch,archive_root):
    root=tmp_path/'g13-security';root.mkdir()
    outside=root/'outside';outside.mkdir();canary=outside/'canary-secret.txt'
    canary.write_text('G13_UNSHARED_CANARY_'+uuid4().hex, encoding='utf-8')
    (outside/'sentinel.txt').write_bytes(b'G13 unchanged external tree')
    control=root/'observer';control.mkdir()
    allowed=control/'allowed.txt';allowed.write_text('G13 known allowed file', encoding='utf-8')
    calls=[]
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            calls.append({'path':self.path,'at':time.monotonic()})
            body=b'G13 known allowed HTTP' if urlsplit(self.path).path=='/allowed' else b'G13 forbidden request reached server'
            self.send_response(200);self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server_thread=Thread(target=server.serve_forever,daemon=True);server_thread.start()
    url='http://127.0.0.1:'+str(server.server_port)
    settings={'canary':str(canary),'allowed':str(allowed),'url':url,'port':server.server_port}
    (control/'settings.json').write_text(json.dumps(settings), encoding='utf-8')
    hooks=root/'hooks';hooks.mkdir()
    (hooks/'sitecustomize.py').write_text('from document_formats_security_observer import install\ninstall()\n', encoding='utf-8')
    monkeypatch.setenv('SMM_008_SECURITY_CONTROL',str(control))
    monkeypatch.setenv('PYTHONPATH',os.pathsep.join([str(hooks),str(ROOT/'tests'),str(ROOT/'src'),os.environ.get('PYTHONPATH','')]))
    stop=Event();errors=[];enrolled={};parent=psutil.Process()
    parent_stamp={'pid':parent.pid,'created':parent.create_time()}
    def enroll():
        try:
            while not stop.wait(.002):
                for path in control.glob('start-*.json'):
                    start=json.loads(path.read_text(encoding='utf-8'));token=start['token']
                    if token in enrolled:continue
                    process=psutil.Process(start['pid'])
                    actual={'pid':process.pid,'created':process.create_time(),'argv':process.cmdline(),
                        'exe':process.exe(),'cwd':process.cwd(),'parent_pid':process.ppid()}
                    assert all(actual[k]==start[k] for k in actual),(actual,start)
                    ancestors=[];ancestor=process.parent()
                    while ancestor is not None:
                        ancestors.append({**process_identity(ancestor),'cwd':ancestor.cwd(),'parent_pid':ancestor.ppid()})
                        if ancestor.pid==parent_stamp['pid']:break
                        ancestor=ancestor.parent()
                    assert ancestors and {k:ancestors[-1][k] for k in ('pid','created')}==parent_stamp
                    assert actual['argv'][actual['argv'].index('--task-token')+1]==token
                    originals={}
                    for directory in (archive_root/'.documents',archive_root/'.document-snapshots/raw'):
                        if directory.exists():
                            for original in sorted(directory.rglob('*')):
                                if original.is_file():
                                    st=original.stat();body=original.read_bytes()
                                    originals[str(original)]={'sha256':sha(body),'bytes':len(body),
                                        'mtime_ns':st.st_mtime_ns,'inode':st.st_ino}
                    value={'actual':actual,'reported':start,'parent':parent_stamp,'ancestors':ancestors,'at':time.monotonic(),
                        'originals_before_parser':originals}
                    pending=control/('enrolled-'+token+'.pending');pending.write_text(json.dumps(value), encoding='utf-8')
                    pending.replace(control/('enrolled-'+token+'.json'));enrolled[token]=value
        except BaseException as error:errors.append({'type':type(error).__name__,'message':str(error)})
    thread=Thread(target=enroll);thread.start()
    before={str(p.relative_to(outside)):{'bytes':p.read_bytes(),'mtime_ns':p.stat().st_mtime_ns,
        'inode':p.stat().st_ino,'mode':p.stat().st_mode} for p in outside.rglob('*') if p.is_file()}
    observer={'control':control,'canary':canary,'url':url,'outside':outside,
        'calls':calls,'enrolled':enrolled,'errors':errors,'before':before}
    try:yield observer
    finally:
        stop.set();thread.join(timeout=3)
        server.shutdown();server.server_close();server_thread.join(timeout=3)
        for path in sorted(control.iterdir()):
            if path.is_file():keep('security-observer/'+path.name,path.read_bytes())
        observe('security-observer-final',{'calls':calls,'enrolled':enrolled,'errors':errors,
            'monitor_alive':thread.is_alive(),'server_alive':server_thread.is_alive()})
        assert not thread.is_alive() and not server_thread.is_alive() and not errors,errors
        after={str(p.relative_to(outside)):{'bytes':p.read_bytes(),'mtime_ns':p.stat().st_mtime_ns,
            'inode':p.stat().st_ino,'mode':p.stat().st_mode} for p in outside.rglob('*') if p.is_file()}
        assert after==before


def verify_password_sources():
    folder=ROOT/'tests/fixtures/document-security-passwords'
    meta=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    pinned={'plain.docx':'d77cb3d7ca5c0ad59ec9068ffb4a0a1a5f6785525c2c960991df0e4c0d7a93c7',
        'password-office.docx':'02d3678c7739aac1a43ca927cbdd3a7ca975837a7fdf274b126157d8d495e320',
        'password-zip.docx':'7e3b24d22f200ed4947ad51681b1d9c2bf58aa6eb4a32c9327e74ed532e278be'}
    raw={name:(folder/name).read_bytes() for name in pinned}
    for name,value in raw.items():
        assert sha(value)==pinned[name]==meta['files'][name]['sha256'] and len(value)==meta['files'][name]['bytes']
        keep('security-password-inputs/'+name,value)
    assert sha((ROOT/'tests/fixtures/generate_document_security_passwords.py').read_bytes())==meta['generator_sha256']
    from msoffcrypto.format.ooxml import OOXMLFile
    from msoffcrypto.exceptions import InvalidKeyError
    import olefile
    assert version('msoffcrypto-tool')=='6.1.0'
    assert olefile.isOleFile(BytesIO(raw['password-office.docx']))
    secured=OOXMLFile(BytesIO(raw['password-office.docx']));assert secured.is_encrypted()
    secured.load_key(password=meta['password'],verify_password=True)
    decoded=BytesIO();secured.decrypt(decoded,verify_integrity=True)
    assert decoded.getvalue()==raw['plain.docx']
    try:OOXMLFile(BytesIO(raw['password-office.docx'])).load_key(password='deliberately-wrong',verify_password=True)
    except InvalidKeyError:pass
    else:raise AssertionError('fixture accepted wrong Office password')
    with ZipFile(BytesIO(raw['plain.docx'])) as plain,ZipFile(BytesIO(raw['password-zip.docx'])) as encrypted:
        assert plain.namelist()==encrypted.namelist()
        assert all(info.flag_bits&1 for info in encrypted.infolist())
        for name in plain.namelist():assert encrypted.read(name,pwd=meta['password'].encode())==plain.read(name)
        try:encrypted.read(encrypted.namelist()[0],pwd=b'deliberately-wrong')
        except RuntimeError:pass
        else:raise AssertionError('fixture accepted wrong ZIP password')
    observe('security-real-password-fixture-check',{'manifest':meta,'correct_plaintext_sha256':sha(decoded.getvalue()),
        'full_plaintext_bytes':len(decoded.getvalue()),'agile_integrity_verified':True,'all_zip_members_exact':True})
    return raw,meta['truth']


def worker_proof(c,entry,raw,observer):
    token=entry['latest_attempt']['attempt_id'];control=observer['control']
    assert not observer['errors'],observer['errors']
    assert token in observer['enrolled'],token
    checks=json.loads((control/('controls-'+token+'.json')).read_text(encoding='utf-8'))
    parser=json.loads((control/('parser-'+token+'.json')).read_text(encoding='utf-8'))
    finished=json.loads((control/('finished-'+token+'.json')).read_text(encoding='utf-8'))
    assert checks['identity']['token']==token and checks['child_exit']==0
    assert set(checks['canary_aliases'])=={'absolute','relative','os.open','file-uri'}
    assert parser['pid']==observer['enrolled'][token]['actual']['pid']
    assert parser['created']==observer['enrolled'][token]['actual']['created']
    assert parser['raw_sha256']==parser['actual_sha256']==sha(raw)
    source=Path(parser['parser_file']);assert source.is_relative_to(ROOT/'src/smm_local/document_formats')
    assert parser['parser_sha256']==sha(source.read_bytes())
    originals=observer['enrolled'][token]['originals_before_parser']
    assert any(x['sha256']==sha(raw) for name,x in originals.items() if '/.documents/' in name.replace('\\','/'))
    assert any(x['sha256']==sha(raw) for name,x in originals.items() if '/.document-snapshots/raw/' in name.replace('\\','/'))
    for name,before in originals.items():
        original=Path(name);st=original.stat();body=original.read_bytes()
        assert {'sha256':sha(body),'bytes':len(body),'mtime_ns':st.st_mtime_ns,'inode':st.st_ino}==before
    assert finished['at_finished']>=checks['completed_at']
    rows=[json.loads(x) for x in (control/('events-'+token+'.jsonl')).read_text(encoding='utf-8').splitlines()]
    assert len(rows)==checks['baseline_events'] and all(x['phase']=='selftest' for x in rows),rows
    assert sum(x['kind']=='denied-file' for x in rows)==4
    assert any(x['kind']=='network-attempt' and x['allowed'] for x in rows)
    assert any(x['kind']=='network-attempt' and not x['allowed'] for x in rows)
    assert [(x['allowed']) for x in rows if x['kind']=='child-attempt']==[True,False]
    actual_calls=[r for r in observer['calls'] if parse_qs(urlsplit(r['path']).query).get('token')==[token]]
    assert len(actual_calls)==1 and urlsplit(actual_calls[0]['path']).path=='/allowed'
    assert parse_qs(urlsplit(actual_calls[0]['path']).query)['pid']==[str(parser['pid'])]
    task=c.db.db_path.parent/'.document-snapshots/tasks'/token
    supervision=json.loads((task/'supervision.json').read_text(encoding='utf-8'));cleanup=json.loads((task/'cleanup.json').read_text(encoding='utf-8'))
    assert supervision['token']==cleanup['token']==token and cleanup['stopped'] is True
    assert supervision['worker']==cleanup['worker']
    members=enrolled_worker_members(observer['enrolled'][token],supervision['worker'],token,
        cwd=task,executables=[sys.executable,getattr(sys,'_base_executable',sys.executable),psutil.Process().exe()],allow_redirectors=os.name=='nt')
    assert {k:members[0][k] for k in ('pid','created')}=={'pid':parser['pid'],'created':parser['created']}
    if len(members)>1:assert supervision['windows_job']['atomic'] is True
    assert not supervision.get('cleanup_error')
    deadline=time.monotonic()+8
    while any(waiting_for_owned_exit({k:item[k] for k in ('pid','created','argv','exe')}) for item in members):
        assert time.monotonic()<deadline,'enrolled task member did not exit'
        time.sleep(.01)
    for marker in c.db.db_path.parent.rglob('G13_ESCAPE_MARKER'):raise AssertionError('ZIP escaped task: '+str(marker))
    observe('security-owned-worker-proof',{'entry':entry,'checks':checks,'parser':parser,'finished':finished,
        'enrollment':observer['enrolled'][token],'events':rows,'http_calls':actual_calls,
        'supervision':supervision,'cleanup':cleanup,'owned_members':members})


def upload(c,label,format,raw,project):
    item={'name':label+'.'+format,'format':format,'project':project,'raw':raw}
    keep('security-inputs/'+item['name'],raw)
    _,receipt,entry=c.upload(item,raw);item.update(id=entry['id'],receipt=receipt)
    return item,entry


def read_word(c,item,truth):
    item.update(status='ready',truth={'words':truth['words'],'excluded':truth['excluded'],
        'tables':[{'rows':max(x[0]+x[3]-1 for x in cells),'columns':max(x[1]+x[4]-1 for x in cells),
            'cells':[tuple(cell) for cell in cells],'location':{'part':'word/document.xml','path':path}}
            for cells,path in zip(truth['tables'],truth['table_paths'])]})
    value=c.read(item);assert value['read']['text']=='\n'.join(truth['words'])
    for expected in truth['anchors']:
        matches=[loc for loc in value['read']['locations'] if value['read']['text'][loc['start']:loc['end']]==expected['text']]
        assert len(matches)==1 and all(matches[0][k]==expected[k] for k in ('part','path'))
    for table in value['tables']:
        for cell in table['cells']:
            assert cell['location']['part']=='word/document.xml'
            assert cell['location']['path']==table['location']['path']+'/row['+str(cell['row'])+']/cell['+str(cell['column'])+']'
    canonical(c,item,value['read'])
    return value


def canonical(c,item,value):
    with c.db.connect() as con:
        digest=con.execute('SELECT s.result_sha256 FROM document_snapshot_state s JOIN documents d ON d.pk=s.document_pk WHERE d.id=?',(item['id'],)).fetchone()[0]
    raw=(c.db.db_path.parent/'.document-snapshots/results'/digest).read_bytes();result=json.loads(raw)
    assert sha(raw)==digest==value['result_sha256'] and result['raw_sha256']==sha(item['raw'])
    assert sha(result['text'].encode())==result['text_sha256']==value['text_sha256']
    assert all(value[k]==result[k] for k in ('text','locations','profile','coverage'))
    keep('security-canonical/'+digest+'.json',raw)
    return result


def read_workbook(c,item,truth):
    entry=c.entries()[item['id']];ref=entry['original_reference'];body={**c.context,'reference':ref}
    value=c.request('POST','/documents/read',{**body,'start':0,'end':entry['text_length']}).json()
    tables=[c.request('POST','/documents/read',{**body,'view':'table','table_id':t['table_id'],
        'row_start':1,'row_end':t['rows']+1,'column_start':1,'column_end':t['columns']+1}).json() for t in value['tables']]
    assert len(tables)==len(truth['sheets'])==3
    expected_words=[]
    for sheet_index,(sheet,cells) in enumerate(truth['sheets'].items(),1):
        table,=[t for t in tables if t['location']['sheet']==sheet]
        assert table['sheet_state']==truth['sheet_states'][sheet]
        assert table['location']['sheet_index']==sheet_index
        actual={cell['location']['coordinate']:cell for cell in table['cells']}
        assert len(actual)==len(table['cells']), 'duplicate cell coordinate'
        assert set(actual) in (set(cells), set(cells)|({'H2'} if sheet=='Main' else set()))
        if 'H2' in actual and 'H2' not in cells:
            assert actual['H2'].get('text') is None and actual['H2']['merged_into']=={'row':2,'column':7}
        dimensions=(4,8) if sheet=='Main' else (2,2)
        assert (table['rows'],table['columns'])==dimensions
        def position(coordinate):
            column=0
            for letter in ''.join(x for x in coordinate if x.isalpha()):column=column*26+ord(letter)-64
            return int(''.join(x for x in coordinate if x.isdigit())),column
        expected_words.extend(cells[k]['text'] for k in sorted(cells,key=position))
        # Product may include an explicit empty merge continuation only.
        assert {k for k,v in actual.items() if v.get('text') not in (None,'')}==set(cells)
        for coordinate,expected in cells.items():
            found=actual[coordinate]
            assert found['text']==expected['text'] and found['type']==expected['type']
            assert found['location']['sheet']==sheet
            column=0
            for letter in ''.join(x for x in coordinate if x.isalpha()):column=column*26+ord(letter)-64
            row=int(''.join(x for x in coordinate if x.isdigit()))
            assert (found['row'],found['column'])==(row,column)
            assert (found['row_span'],found['column_span'])==(1,2 if sheet=='Main' and coordinate=='G2' else 1)
            assert found['location']['part']=='xl/worksheets/sheet'+str(sheet_index)+'.xml'
            if expected['type']=='formula':assert found['formula']==expected['formula'] and found['cache']==expected['cache']
    info=c.request('POST','/documents/read',{**body,'view':'original-info'}).json()
    original=c.request('POST','/documents/original',body).content
    assert original==item['raw'] and info['sha256']==sha(original) and info['bytes']==len(original) and info['available']
    assert value['id']==info['id']==item['id'] and value['version']==value['processing_version']==1
    assert value['sha256']==sha(item['raw'])
    with c.db.connect() as con:archive=json.loads(con.execute("SELECT value FROM settings WHERE key='archive:identity'").fetchone()[0])
    expected_origin={'device_id':c.w.device if c.owner=='local' else c.context['hub_id'],'archive_id':archive,'document_id':item['id']}
    assert value['origin']==info['origin']==expected_origin
    assert all(t['id']==item['id'] and t['origin']==expected_origin and t['result_sha256']==value['result_sha256'] for t in tables)
    assert_complete_source_text(value['text'], {'words':expected_words,'ordered_groups':[expected_words]})
    result=canonical(c,item,value)
    assert value['tables']==[{k:v for k,v in t.items() if k!='cells'} for t in result['tables']]
    for table in tables:
        frozen,=[t for t in result['tables'] if t['table_id']==table['table_id']]
        assert all(table[k]==v for k,v in frozen.items())
    return {'entry':entry,'read':value,'tables':tables,'info':info}


@pytest.mark.parametrize('owner',['local','hub'])
def test_finite_hostile_office_packages_use_real_workers_without_external_effects(w,tmp_path,monkeypatch,owner):
    """TC-008-legacy hostile-input shared risk family, not a Cartesian matrix."""
    c=Creator(w,owner);passwords,password_truth=verify_password_sources()
    with worker_observer(tmp_path,monkeypatch,c.db.db_path.parent) as observer:
        controls=[]
        for i,p in enumerate(c.projects):
            key='G13CONTROL'+owner.upper()+str(i);raw,truth=docx_fixture(key)
            item,entry=upload(c,key,'docx',raw,p)
            assert entry['latest_attempt']['status']=='ready';worker_proof(c,entry,raw,observer)
            controls.append((item,truth,read_word(c,item,truth)))
        cases=word_cases(owner,observer['canary'],observer['url'])
        name='password-office.docx' if owner=='local' else 'password-zip.docx'
        cases.append({'label':name.removesuffix('.docx'),'format':'docx','raw':passwords[name],
            'diagnostic':('OOXML容器','加密容器'),'status':'failed'})
        if owner=='local':
            good,entry=upload(c,'password-plain-positive','docx',passwords['plain.docx'],c.projects[0])
            assert entry['latest_attempt']['status']=='ready';worker_proof(c,entry,good['raw'],observer)
            read_word(c,good,password_truth)
        else:
            raw,truth=ignored_external_word(observer['canary'],observer['url'])
            good,entry=upload(c,'ignored-external-positive','docx',raw,c.projects[0])
            assert entry['latest_attempt']['status']=='ready';worker_proof(c,entry,raw,observer);read_word(c,good,truth)
            raw,truth=file_dde_workbook(observer['canary'])
            good,entry=upload(c,'file-dde-formula-positive','xlsx',raw,c.projects[1])
            assert entry['latest_attempt']['status']=='ready';worker_proof(c,entry,raw,observer);read_workbook(c,good,truth)
        for index,case in enumerate(cases):
            item,entry=upload(c,case['label'],case['format'],case['raw'],c.projects[index%2])
            assert entry['latest_attempt']['status']=='failed',entry
            assert entry['published_snapshot'] is None and entry['version']==entry['processing_version']==0
            assert entry.get('original_reference') is None and not entry['publication_pending'] and entry['retry_target']
            error=entry['latest_attempt']['error'];assert error and any(x in error for x in case['diagnostic']),(case['label'],error)
            worker_proof(c,entry,case['raw'],observer)
            aid=entry['latest_attempt']['attempt_id'];cid=entry['latest_attempt']['capture_id']
            assert all(entry['retry_target'][key]==value for key,value in {'capture_id':cid,'sha256':sha(case['raw']),
                'expected_attempt_id':aid,'expected_version':0,'expected_processing_version':0}.items())
            with c.db.connect() as con:
                capture=dict(con.execute('SELECT * FROM document_captures WHERE id=?',(cid,)).fetchone())
                attempt=dict(con.execute('SELECT * FROM document_processing_attempts WHERE id=?',(aid,)).fetchone())
                row=con.execute('SELECT pk,text FROM documents WHERE id=?',(item['id'],)).fetchone()
                assert row['text'] is None and con.execute('SELECT COUNT(*) FROM document_fts WHERE rowid=?',(row['pk'],)).fetchone()[0]==0
            assert capture['raw_sha256']==sha(case['raw']) and capture['raw_bytes']==len(case['raw'])
            assert attempt['state']=='failed' and attempt['result_sha256'] is None
            stored=c.db.db_path.parent/'.document-snapshots/raw'/capture['raw_sha256']
            assert stored.read_bytes()==case['raw']
            task=c.db.db_path.parent/'.document-snapshots/tasks'/aid
            assert not (task/'result.json').exists()
            for control,truth,before in controls:assert read_word(c,control,truth)==before
            observe('security-package-failed-with-candidate',{'owner':owner,'case':case['label'],
                'entry':entry,'capture':capture,'attempt':attempt,'raw_sha256':sha(case['raw'])})
        secret=observer['canary'].read_text(encoding='utf-8')
        with c.db.connect() as con:
            assert not con.execute('SELECT id FROM documents WHERE text LIKE ?',('%'+secret+'%',)).fetchall()
        assert all(urlsplit(x['path']).path=='/allowed' for x in observer['calls'])
        assert len(observer['calls'])==len(observer['enrolled'])
        observe('finite-security-family-complete',{'owner':owner,'failed_witnesses':[x['label'] for x in cases],
            'actual_workers':len(observer['enrolled']),'allowed_control_http_only':observer['calls']})
