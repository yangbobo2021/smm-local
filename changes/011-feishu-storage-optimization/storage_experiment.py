#!/usr/bin/env python3
"""Read-only-input exploratory SQLite storage comparison; never a product migration.
Run with Python >=3.11, matching SMM checkout and a work dir under this intent.
No private row contents or query strings are written to the result JSON.
"""
import argparse, base64, collections, hashlib, json, os, platform, random
import shutil, socket, sqlite3, statistics, struct, subprocess, sys, time, zlib
from pathlib import Path

D = b'D11\0'; V = b'V11\0'; S = b'S11\0'; Z = b'Z11\0'
MAX_RECORD = 64 * 1024 * 1024
PARAMETERS = dict(zlib_level=6, queries=30, top_k=5, fts_limit=100,
                  repeats=3, message_reads=64, day_reads=16, seed=11002,
                  screening_reduction=0.30, temporary_limit=1024**3)
START = time.monotonic()
WORK = None

def dump(x): return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
def sha(x): return hashlib.sha256(x).hexdigest()
def utc():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def connect(p, ro=False):
    c = sqlite3.connect(p.resolve().as_uri() + '?mode=ro' if ro else p)
    c.row_factory = sqlite3.Row
    return c

def budget():
    if WORK is None: return
    size = sum(p.stat().st_size for p in WORK.rglob('*') if p.is_file())
    if size > PARAMETERS['temporary_limit'] or shutil.disk_usage(WORK).free < 2*1024**3:
        raise RuntimeError('Experiment disk budget exceeded')
    if time.monotonic()-START > 1200: raise RuntimeError('Experiment time budget exceeded')

def sizes(p):
    return {q.name.removeprefix(p.name) or 'db': q.stat().st_size
            for q in [p, Path(str(p)+'-wal'), Path(str(p)+'-shm'), Path(str(p)+'-journal')]
            if q.exists()}

def compact(p):
    with connect(p) as c:
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        c.execute('PRAGMA journal_mode=DELETE')
        c.execute('VACUUM')
    budget()

def backup(src, dst):
    with connect(src, True) as a, connect(dst) as b: a.backup(b)

def compress(data):
    b = data.encode() if isinstance(data, str) else data
    coded = Z + struct.pack('>Q',len(b)) + hashlib.sha256(b).digest() + zlib.compress(b,6)
    return coded if len(coded) < len(b) else data

def unpack(data):
    if not isinstance(data, bytes) or not data.startswith(Z): return data
    size = struct.unpack('>Q',data[4:12])[0]
    if size > MAX_RECORD: raise ValueError('record exceeds bound')
    dec = zlib.decompressobj()
    b = dec.decompress(data[44:], size+1)
    if len(b) != size or not dec.eof or dec.unused_data or dec.unconsumed_tail:
        raise ValueError('compressed record length/framing mismatch')
    if hashlib.sha256(b).digest() != data[12:44]: raise ValueError('compressed record digest mismatch')
    return b

def as_text(value):
    value = unpack(value)
    return value.decode() if isinstance(value, bytes) else value

def flatten(value, path=()):
    if isinstance(value,dict) and value:
        result={}
        for k,v in value.items(): result.update(flatten(v,path+(k,)))
        return result
    return {path:value}

def inflate(value):
    result={}
    for path,v in value.items():
        cur=result
        for key in path[:-1]: cur=cur.setdefault(key,{})
        cur[path[-1]]=v
    return result

def reference_parts(token):
    prefix,encoded,signature=token.split('.')
    raw=base64.urlsafe_b64decode(encoded+'='*(-len(encoded)%4))
    payload=json.loads(raw)
    assert prefix=='r1' and dump(payload).encode()==raw
    return {'payload':payload,'signature':signature}

def reference_restore(parts):
    return 'r1.'+base64.urlsafe_b64encode(dump(parts['payload']).encode()).decode().rstrip('=')+'.'+parts['signature']

def add_version(c, source, mid, version, text):
    found=c.execute('SELECT id,text FROM exp_versions WHERE source=? AND mid=? AND version=?',(source,mid,version)).fetchone()
    if found:
        assert as_text(found['text'])==text, 'same identity/version has different text'
        return found['id']
    return c.execute('INSERT INTO exp_versions(source,mid,version,text) VALUES(?,?,?,?)',(source,mid,version,text)).lastrowid

def version_text(c,key):
    found=c.execute('SELECT text FROM exp_versions WHERE id=?',(key,)).fetchone()
    if found is None: raise ValueError('missing immutable version')
    return as_text(found[0])

def message_text(c,value):
    value=unpack(value)
    if isinstance(value,bytes) and value.startswith(V): return version_text(c,int.from_bytes(value[4:],'big'))
    return value.decode() if isinstance(value,bytes) else value

def pack_day(c, source, raw):
    payload=json.loads(raw); original=payload.pop('messages'); rows=[]
    for item in original:
        m=dict(item); text=m.pop('text'); f=m['feishu']
        m['_011_v']=add_version(c,source,f['message_id'],f['version'],text)
        m['reference']=reference_parts(m['reference'])
        rows.append(flatten(m))
    if not rows: return raw
    paths=sorted(set().union(*(r.keys() for r in rows)))
    # Require identical object shape; heterogeneous shape safely stays literal.
    if any(set(row)!=set(paths) for row in rows): return raw
    common=[]
    for path in paths:
        counts=collections.Counter(dump(row[path]) for row in rows)
        common.append(json.loads(counts.most_common(1)[0][0]))
    delta=[[[i,row[p]] for i,p in enumerate(paths) if row[p]!=common[i]] for row in rows]
    result=D+dump({'rest':payload,'paths':paths,'common':common,'rows':delta}).encode()
    # Confirm reconstruction before publishing any storage change.
    assert read_day(c,result)==raw
    return result

def read_day(c, value):
    value=unpack(value)
    if not isinstance(value,bytes) or not value.startswith(D): return as_text(value)
    obj=json.loads(value[4:]); messages=[]
    for delta in obj['rows']:
        vals=list(obj['common'])
        for i,v in delta: vals[i]=v
        m=inflate({tuple(p):v for p,v in zip(obj['paths'],vals)})
        m['text']=version_text(c,m.pop('_011_v'))
        m['reference']=reference_restore(m['reference'])
        messages.append(m)
    return dump({**obj['rest'],'messages':messages})

def tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'exp_%' ORDER BY name")]

def transform_b(p):
    t=time.perf_counter(); stages=[]
    with connect(p) as c:
        c.execute('CREATE TABLE exp_versions(id INTEGER PRIMARY KEY,source TEXT NOT NULL,mid TEXT NOT NULL,version TEXT NOT NULL,text TEXT NOT NULL,UNIQUE(source,mid,version))')
        rows=c.execute('SELECT m.id,m.text,f.source,f.message_id,f.version FROM messages m JOIN feishu_message_metadata f ON f.id=m.id ORDER BY m.id').fetchall()
        for r in rows:
            key=add_version(c,r['source'],r['message_id'],r['version'],r['text'])
            c.execute('UPDATE messages SET text=? WHERE id=?',(V+key.to_bytes(8,'big'),r['id']))
        # Only replace exactly derivable concatenations; leave anything else literal.
        derivable=0
        for r in c.execute('SELECT id,search_text FROM conversations WHERE source=\'feishu\'').fetchall():
            text='\n'.join(message_text(c,m[0]) for m in c.execute('SELECT text FROM messages WHERE conversation_id=? ORDER BY position,id',(r['id'],)))
            if text==r['search_text']:
                c.execute('UPDATE conversations SET search_text=? WHERE id=?',(S,r['id']));derivable+=1
        if 'feishu_days' in tables(c):
            for row in c.execute('SELECT id,source,payload FROM feishu_days ORDER BY id').fetchall():
                c.execute('UPDATE feishu_days SET payload=? WHERE id=?',(pack_day(c,row['source'],row['payload']),row['id']))
    stages.append({'stage':'B_before_vacuum','bytes':sum(sizes(p).values())})
    compact(p)
    return {'seconds':time.perf_counter()-t,'derivable_conversations':derivable,'stages':stages}

COMPRESS_COLUMNS={'exp_versions':['text'],'feishu_message_metadata':['raw'],
                  'feishu_days':['payload'],'feishu_resources':['payload'],
                  'feishu_capture_pages':['request','response']}
def transform_c(p):
    t=time.perf_counter();saved=0;records=0
    with connect(p) as c:
        existing={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table,columns in COMPRESS_COLUMNS.items():
            if table not in existing: continue
            for column in columns:
                for row in c.execute(f'SELECT rowid,{column} FROM {table} WHERE {column} IS NOT NULL').fetchall():
                    value=row[1];new=compress(value)
                    if new!=value:
                        c.execute(f'UPDATE {table} SET {column}=? WHERE rowid=?',(new,row[0]));records+=1
                        saved+=len(value.encode() if isinstance(value,str) else value)-len(new)
    observed=sum(sizes(p).values()); compact(p)
    return {'seconds':time.perf_counter()-t,'compressed_cells':records,'cell_bytes_saved':saved,'bytes_before_vacuum':observed}

def logical_value(c,table,column,row):
    v=row[column]
    if table=='messages' and column=='text': return message_text(c,v)
    if table=='conversations' and column=='search_text' and v==S:
        return '\n'.join(message_text(c,m[0]) for m in c.execute('SELECT text FROM messages WHERE conversation_id=? ORDER BY position,id',(row['id'],)))
    if table=='feishu_days' and column=='payload': return read_day(c,v)
    if column in COMPRESS_COLUMNS.get(table,[]) and v is not None: return as_text(v)
    return v.hex() if isinstance(v,bytes) else v

def inventory(p):
    out={};fts={};counts={}
    with connect(p,True) as c:
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        for table in tables(c):
            h=hashlib.sha256();count=0
            columns=c.execute(f'PRAGMA table_info("{table}")').fetchall()
            primary=[r['name'] for r in sorted(columns,key=lambda r:r['pk']) if r['pk']]
            ordering=','.join('\"'+k+'\"' for k in primary) if primary else 'rowid'
            for row in c.execute(f'SELECT * FROM "{table}" ORDER BY {ordering}'):
                h.update(dump([logical_value(c,table,k,row) for k in row.keys()]).encode()+b'\n');count+=1
            out[table]=h.hexdigest();counts[table]=count
            if table=='conversation_fts' or table.startswith('conversation_fts_') or table=='feishu_knowledge_fts' or table.startswith('feishu_knowledge_fts_'):fts[table]=h.hexdigest()
        pages={r[0]:r[1] for r in c.execute('SELECT name,SUM(pgsize) FROM dbstat GROUP BY name')}
        fk=[list(r) for r in c.execute('PRAGMA foreign_key_check')]
    return {'logical_sha256':sha(dump(out).encode()),'table_sha256':out,'counts':counts,'fts_sha256':fts,'table_page_bytes':pages,'foreign_key_violations':len(fk),'files':sizes(p)}

def query_set(p):
    from smm_local.core import tokens
    with connect(p,True) as c:
        counter=collections.Counter()
        for table,column in [('conversation_fts','terms'),('feishu_knowledge_fts','text')]:
            if table not in tables(c):continue
            for r in c.execute(f'SELECT {column} FROM {table}'):counter.update(r[0].split())
    ordered=sorted(counter,key=lambda x:(-counter[x],x))
    selected=[]
    # Prespecified strata, not chosen after candidate results.
    for subset in [ordered,[t for t in ordered if any('\u3400'<=v<='\u9fff' for v in t)],[t for t in ordered if t.isascii() and not t.isdigit()],[t for t in ordered if t.isdigit()]]:
        for q in subset[:4]+subset[len(subset)//2:len(subset)//2+2]+subset[-2:]:
            if q not in selected:selected.append(q)
    selected=selected[:27]
    if len(ordered)>2: selected.append(ordered[0]+' '+ordered[-1])
    selected.append('exp011nonexistentword9f236a')
    return [{'id':f'Q{i+1:02d}','terms':tokens(q),'sha256':sha(q.encode())} for i,q in enumerate(selected)]

def fts_hits(c,q):
    expression=' OR '.join('"'+t.replace('"','""')+'"' for t in q['terms'])
    result={}
    for table in ['conversation_fts','feishu_knowledge_fts']:
        if table not in tables(c):continue
        cols='rowid' if table=='conversation_fts' else 'rowid,key,kind'
        rows=[list(r) for r in c.execute(f'SELECT {cols} FROM {table} WHERE {table} MATCH ? ORDER BY bm25({table}),rowid LIMIT 100',(expression,))]
        total=c.execute(f'SELECT count(*) FROM {table} WHERE {table} MATCH ?',(expression,)).fetchone()[0]
        result[table]={'rows':rows,'count':total}
    return result

def hydrate(c,hits):
    result=[]
    for _,key,kind in hits.get('feishu_knowledge_fts',{}).get('rows',[])[:PARAMETERS['top_k']]:
        table='feishu_days' if kind=='day' else 'feishu_resources'
        row=c.execute(f'SELECT payload FROM {table} WHERE id=?',(key,)).fetchone()
        if row and row[0] is not None:result.append(read_day(c,row[0]) if kind=='day' else as_text(row[0]))
    return result

def percentile(values,p=.95):
    values=sorted(values);return values[max(0,__import__('math').ceil(len(values)*p)-1)]

def timing(values):
    values=list(values)
    return {'n':len(values),'median_ms':statistics.median(values),'p95_ms':percentile(values),'max_ms':max(values)}

def benchmark(paths,queries):
    raw={k:[] for k in paths}; references={};order=['A','B','C'];point={k:[] for k in paths}
    # A reference is independently generated from unchanged baseline.
    with connect(paths['A'],True) as c:
        for q in queries:references[q['id']]={'hits':fts_hits(c,q),'hydrated':sha(dump(hydrate(c,fts_hits(c,q))).encode())}
        ids=[r[0] for r in c.execute('SELECT id FROM messages ORDER BY id')]
        rng=random.Random(PARAMETERS['seed']);chosen=sorted(rng.sample(ids,min(len(ids),64)))
        day_ids=[r[0] for r in c.execute('SELECT id FROM feishu_days ORDER BY id')]
        day_ids=sorted(rng.sample(day_ids,min(len(day_ids),16)))
        resource_ids=[r[0] for r in c.execute('SELECT id FROM feishu_resources WHERE payload IS NOT NULL ORDER BY id')]
    ref_reads={}
    for repeat in range(3):
        for name in order[repeat:]+order[:repeat]:
            with connect(paths[name],True) as c:
                # Exclude first query from measured cache warm-up, still check it.
                if queries:fts_hits(c,queries[0])
                for q in queries:
                    t=time.perf_counter_ns();hits=fts_hits(c,q);data=hydrate(c,hits)
                    ms=(time.perf_counter_ns()-t)/1e6
                    assert hits==references[q['id']]['hits'],'FTS candidate/order changed'
                    assert sha(dump(data).encode())==references[q['id']]['hydrated'],'hydrated top-k changed'
                    raw[name].append({'repeat':repeat,'query':q['id'],'milliseconds':ms,'hits':sum(v['count'] for v in hits.values())})
                for table, keys in [('messages',chosen),('feishu_days',day_ids),('feishu_resources',resource_ids)]:
                    for key in keys:
                        t=time.perf_counter_ns()
                        r=c.execute(f'SELECT * FROM {table} WHERE id=?',(key,)).fetchone()
                        values=[logical_value(c,table,k,r) for k in r.keys()]
                        ms=(time.perf_counter_ns()-t)/1e6; digest=sha(dump(values).encode())
                        case=(table,key)
                        if case in ref_reads:assert digest==ref_reads[case]
                        else:ref_reads[case]=digest
                        point[name].append({'repeat':repeat,'kind':table,'milliseconds':ms})
        budget()
    return {'queries':[{'id':q['id'],'sha256':q['sha256'],'match_counts':{k:v['count'] for k,v in references[q['id']]['hits'].items()}} for q in queries],
            'search':{k:{'summary':timing(vv['milliseconds'] for vv in v),'observations':v} for k,v in raw.items()},
            'point_reads':{k:{'by_kind':{kind:timing([r['milliseconds'] for r in v if r['kind']==kind]) for kind in sorted({r['kind'] for r in v})},'observations':v} for k,v in point.items()},
            'fts_and_hydration_equal':True}

def boundary():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE exp_versions(id INTEGER PRIMARY KEY,source TEXT,mid TEXT,version TEXT,text TEXT,UNIQUE(source,mid,version))')
    ids=[add_version(c,'one','m','old','旧正文\n😀'),add_version(c,'one','m','new','新正文'),add_version(c,'two','m','old','旧正文\n😀'),add_version(c,'one','empty','v','')]
    assert len(set(ids))==4 and version_text(c,ids[0])=='旧正文\n😀'
    template=lambda v,text:{'messages':[{'text':text,'feishu':{'message_id':'m','version':v},'reference':'r1.'+base64.urlsafe_b64encode(dump({'messages':[{'version':v}],'fixed':'same'}).encode()).decode().rstrip('=')+'.'+'a'*64}], 'coverage':'local_snapshot'}
    before=dump(template('old','旧正文\n😀')); packed=pack_day(c,'one',before)
    assert read_day(c,packed)==before
    # Moving the current pointer cannot redirect the retained old snapshot.
    pointer=ids[1];assert version_text(c,pointer)=='新正文' and read_day(c,packed)==before
    long='长内容😀\n'*10000; assert as_text(compress(long))==long
    bad=bytearray(compress(long));bad[-1]^=1
    rejected=0
    for candidate in [bytes(bad),compress(long)[:-2],Z+struct.pack('>Q',MAX_RECORD+1)+b'0'*32+b'x']:
        try:unpack(candidate)
        except (ValueError,zlib.error):rejected+=1
    assert rejected==3
    # Negative control: an incorrect decoder that uses latest instead of pinned version differs.
    assert version_text(c,ids[1])!=json.loads(read_day(c,packed))['messages'][0]['text']
    c.execute('UPDATE exp_versions SET text=? WHERE id=?',(compress('旧正文\n😀'),ids[0]))
    assert read_day(c,compress(packed))==before
    return {'old_version_pinned':True,'identity_separated':True,'unicode_empty_long_roundtrip':True,'corrupt_truncated_oversize_rejected':rejected,'wrong_latest_version_detected':True}

def dataset(name,src,out,organize):
    out.mkdir();paths={k:out/(k+'.sqlite3') for k in 'ABC'}
    source_before={q.name:sha(q.read_bytes()) for q in [src,Path(str(src)+'-wal')] if q.exists()}
    backup(src,paths['A']); prep={}
    if organize:
        from smm_local.core import Archive
        from smm_local.feishu_knowledge import Knowledge
        from smm_local.feishu_segments import organize as run_organize
        db=Archive(paths['A']);k=Knowledge(db)
        with db.connect() as c:sids=[r[0] for r in c.execute('SELECT id FROM feishu_sources WHERE active=1 AND visible=1 ORDER BY id')]
        total=0;t=time.perf_counter()
        for sid in sids:
            with db.connect() as c:fence=k.controls(c,k.source(c,sid))
            total+=run_organize(k,sid,fence)
        prep={'days_generated_with_product_code':total,'sources':len(sids),'seconds':time.perf_counter()-t}
    uncompacted=sum(sizes(paths['A']).values());compact(paths['A'])
    measurements={'A':{'build_seconds':0,'files':sizes(paths['A'])}}
    t=time.perf_counter();backup(paths['A'],paths['B']);b=transform_b(paths['B']);b['build_seconds']=time.perf_counter()-t
    b['files']=sizes(paths['B']);measurements['B']=b
    t=time.perf_counter();backup(paths['B'],paths['C']);cc=transform_c(paths['C']);cc['incremental_seconds']=time.perf_counter()-t
    cc['cumulative_seconds']=b['build_seconds']+cc['incremental_seconds'];cc['files']=sizes(paths['C']);measurements['C']=cc
    fingerprints={key:inventory(path) for key,path in paths.items()}
    assert fingerprints['A']['logical_sha256']==fingerprints['B']['logical_sha256']==fingerprints['C']['logical_sha256'],'logical content changed'
    assert fingerprints['A']['fts_sha256']==fingerprints['B']['fts_sha256']==fingerprints['C']['fts_sha256']
    assert len({f['foreign_key_violations'] for f in fingerprints.values()})==1
    bench=benchmark(paths,query_set(paths['A']))
    source_after={q.name:sha(q.read_bytes()) for q in [src,Path(str(src)+'-wal')] if q.exists()}
    assert source_before==source_after,'input changed'
    safe_fingerprint=sha(dump(sorted(source_before.items())).encode())
    return {'dataset':name,'input_db_sha256':sha(src.read_bytes()),'input_set_sha256':safe_fingerprint,
            'input_database_bytes':src.stat().st_size,'source_unchanged':True,'preparation':prep,'A_before_compact_bytes':uncompacted,
            'measurements':measurements,'integrity':fingerprints,'benchmark':bench}

def main():
    global WORK
    a=argparse.ArgumentParser();a.add_argument('--repo',type=Path,required=True);a.add_argument('--work',type=Path,required=True)
    a.add_argument('--input-009',type=Path,required=True);a.add_argument('--input-010',type=Path,required=True);a.add_argument('--design',type=Path,required=True)
    opt=a.parse_args();WORK=opt.work.resolve()
    if not WORK.is_relative_to((opt.repo/'changes/011-feishu-storage-optimization').resolve()):raise ValueError('work must be under intent 011')
    WORK.mkdir(parents=True,exist_ok=False);os.chmod(WORK,0o700)
    sys.path.insert(0,str(opt.repo/'src'));budget()
    info={'format':1,'started_at':utc(),'parameters':PARAMETERS,'protocol_sha256':sha(opt.design.read_bytes()),
          'runner_sha256':sha(Path(__file__).read_bytes()),'environment':{'python':sys.version,'sqlite':sqlite3.sqlite_version,'zlib':zlib.ZLIB_RUNTIME_VERSION,'platform':platform.platform(),'machine':platform.machine()},
          'repository':{'source_files_sha256':{str(p.relative_to(opt.repo)):sha(p.read_bytes()) for p in sorted((opt.repo/'src/smm_local').rglob('*.py'))}}}
    # Guards also cover baseline preparation: no subprocess or external network is needed.
    def deny(*args,**kwargs):raise RuntimeError('external I/O forbidden during experiment')
    socket.socket.connect=deny;socket.socket.connect_ex=deny;subprocess.Popen=deny
    info['boundary']=boundary()
    info['datasets']=[]
    for name,src,organized in [('D009',opt.input_009,True),('D010',opt.input_010,False)]:
        print(json.dumps({'event':'start','dataset':name}),flush=True)
        info['datasets'].append(dataset(name,src.resolve(),WORK/name,organized))
        print(json.dumps({'event':'complete','dataset':name,'bytes':{k:sum(v['files'].values()) for k,v in info['datasets'][-1]['measurements'].items()}}),flush=True)
    info['finished_at']=utc();info['elapsed_seconds']=time.monotonic()-START
    info['observed_directory_bytes_at_end']=sum(p.stat().st_size for p in WORK.rglob('*') if p.is_file())
    (WORK/'result.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'event':'complete','seconds':info['elapsed_seconds']}),flush=True)

if __name__=='__main__':main()
