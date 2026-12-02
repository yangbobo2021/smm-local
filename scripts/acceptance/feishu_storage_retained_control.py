"""Independent retention ledger and plain control for full-product benchmarks.

Only isolated copies are changed. This observer does not import candidate
classification, grouping or decoding helpers to construct its expectations.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import zlib


def framed(value):
    assert value[:5]==b'SMMC1';count=int.from_bytes(value[5:9],'big');offset=9;parts=[]
    assert count>0
    for _ in range(count):
        codec,original,stored,sha=struct.unpack_from('>BII32s',value,offset);offset+=41
        assert original<=4194304 and stored<=4194304 and codec in (0,1)
        payload=value[offset:offset+stored];offset+=stored;assert len(payload)==stored
        if codec:
            decoder=zlib.decompressobj();raw=decoder.decompress(payload,original+1)
            assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
        else:raw=payload
        assert len(raw)==original and hashlib.sha256(raw).digest()==sha;parts.append(raw)
    assert offset==len(value)
    return b''.join(parts).decode('utf-8')


def decoder(con):
    cache={}
    def version(key):
        if key not in cache:
            raw,n=con.execute('SELECT frames,characters FROM archive_text_versions WHERE key=?',(key,)).fetchone()
            text=framed(raw);assert len(text)==n and hashlib.sha256(text.encode()).hexdigest()==key;cache[key]=text
        return cache[key]
    def decode(value):
        if not isinstance(value,bytes):return value
        if value[:5]==b'SMMC1':return framed(value)
        if value[:5]==b'SMMR1':return version(value[5:].decode('ascii'))
        if value[:5]==b'SMMJ1':
            tree=json.loads(framed(value[5:]));data=tree['data']
            for path,key in tree['slots']:
                parent=data
                for step in path[:-1]:parent=parent[step]
                if path:parent[path[-1]]=version(key)
                else:data=version(key)
            return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        return value
    return decode


def ledger(path):
    with sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True) as con:
        con.row_factory=sqlite3.Row
        rows=[dict(row) for row in con.execute('SELECT f.*,m.text FROM feishu_message_metadata f JOIN messages m ON m.id=f.id')]
    groups=defaultdict(list)
    for row in rows:
        sender=json.loads(row['sender']);identity=sender.get('id') or sender.get('sender_id');kind=sender.get('sender_type')
        author='system' if row['msg_type']=='system' else 'unknown'
        if author!='system' and isinstance(identity,str) and identity.strip() and kind in ('app','user'):
            author='unknown' if kind=='user' and sender.get('id_type')=='app_id' else kind
        row['expected_author']=author
        day=datetime.fromtimestamp(row['created_ms']/1000,timezone(timedelta(hours=8))).date().isoformat()
        groups[(row['source'],day,row['thread_id'] or '')].append(row)
    omitted=set()
    for rows_in_group in groups.values():
        run=[]
        def finish():
            if len(run)>=5:omitted.update(row['id'] for row in run[1:-1])
        for row in sorted(rows_in_group,key=lambda r:(r['created_ms'],r['message_id'])):
            if row['expected_author']=='app':run.append(row)
            else:finish();run=[]
        finish()
    for row in rows:
        text=row['text'];app=row['expected_author']=='app'
        expected='' if row['id'] in omitted else text.replace('\r\n','\n').replace('\r','\n')[:300] if app else text
        row.update(expected_text=expected,expected_state='omitted' if row['id'] in omitted else 'truncated' if app and len(text)>len(expected) else 'full')
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('python','input-index','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);shutil.copyfile(__file__,out/'input-driver.py')
    result=[]
    for asset in json.loads(a.input_index.read_text()):
        root=out/asset['id'];root.mkdir();original=Path(asset['path']);sha=hashlib.sha256(original.read_bytes()).hexdigest()
        expected=ledger(original);(root/'independent-ledger.json').write_text(json.dumps(expected,ensure_ascii=False))
        candidate=root/'retained.sqlite3';shutil.copyfile(original,candidate);candidate.chmod(0o600)
        code="import json,sys;from pathlib import Path;from smm_local.core import Archive;from smm_local.feishu import Feishu;from smm_local.feishu_storage import Storage;from smm_local.feishu_storage_jobs import StorageJobs;d=Archive(Path(sys.argv[1]));Feishu(d);j=StorageJobs(d);t=j.start(Storage(d).preview(apply_retention=True)['preview_token']);j.run_pending(once=True);r=j.storage.task(t['id']);print(json.dumps(r));assert r['status']=='succeeded'"
        execution=subprocess.run([str(a.python.absolute()),'-I','-X','utf8','-c',code,str(candidate)],capture_output=True,timeout=300)
        (root/'candidate.stdout').write_bytes(execution.stdout);(root/'candidate.stderr').write_bytes(execution.stderr);assert execution.returncode==0,execution.stderr
        # Verify every identity and every character using the independent wire
        # reader before constructing the plain control.
        con=sqlite3.connect(candidate);con.row_factory=sqlite3.Row;decode=decoder(con)
        actual={r['id']:dict(r) for r in con.execute('SELECT f.id,f.message_id,f.source,m.text,r.author_type,r.state FROM feishu_message_metadata f JOIN messages m ON m.id=f.id JOIN feishu_retention r ON r.id=f.id')}
        assert set(actual)=={r['id'] for r in expected}
        for row in expected:
            got=actual[row['id']];assert (got['message_id'],got['source'],decode(got['text']),got['author_type'],got['state'])==(row['message_id'],row['source'],row['expected_text'],row['expected_author'],row['expected_state'])
        con.close()
        control=root/'plain-control.sqlite3';shutil.copyfile(candidate,control)
        con=sqlite3.connect(control);decode=decoder(con)
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'archive_text_%'").fetchall():con.execute('DROP TRIGGER "'+name+'"')
        targets={'messages':['text'],'conversations':['search_text'],'feishu_message_metadata':['raw'],'feishu_days':['payload'],'feishu_resources':['payload'],'feishu_capture_pages':['request','response']}
        for table,fields in targets.items():
            for field in fields:
                for rid,value in con.execute(f'SELECT rowid,"{field}" FROM "{table}"').fetchall():
                    if isinstance(value,bytes):con.execute(f'UPDATE "{table}" SET "{field}"=? WHERE rowid=?',(decode(value),rid))
        con.execute('DROP TABLE archive_text_versions');con.execute('DROP TABLE archive_text_meta');con.commit();con.execute('VACUUM');con.close()
        assert hashlib.sha256(original.read_bytes()).hexdigest()==sha
        result.append({**asset,'path':str(control),'sha256':hashlib.sha256(control.read_bytes()).hexdigest(),'candidate_path':str(candidate),'candidate_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),'prepared_candidate':True,'source_sha256':sha,'independent_messages':len(expected),'truncated':sum(r['expected_state']=='truncated' for r in expected),'omitted':sum(r['expected_state']=='omitted' for r in expected)})
    (out/'benchmark-inputs.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (out/'result.json').write_text(json.dumps({'status':'passed','assets':[{k:v for k,v in r.items() if k!='queries'} for r in result]},indent=2))


if __name__=='__main__':main()
