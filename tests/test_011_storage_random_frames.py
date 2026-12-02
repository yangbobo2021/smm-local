"""Random inputs exercise the encoder's real raw/deflate choice, not a wire fixture."""
import hashlib
import json
import random
import sqlite3
import struct
import zlib

from smm_local import references
from smm_local.feishu_storage import Storage
from smm_local.feishu_storage_jobs import StorageJobs
from feishu_fixture import message
from feishu_storage_process import export_evidence
from test_feishu_retention import rig_for


def test_random_incompressible_text_keeps_raw_frames_and_exact_body(tmp_path):
    expected={}
    for size in (32,64):
        rng=random.Random(11000+size)
        expected['random-'+str(size)]=''.join(chr(rng.randrange(33,127)) for _ in range(size))
    expected['compressible']='可压缩正控制 repeatanchor '*256
    for mid,text in expected.items():
        raw=text.encode('utf-8')
        assert (len(zlib.compress(raw,6))<len(raw)) is (mid=='compressible')
    rig,source=rig_for(tmp_path,[message(mid,'group-a',text,1000+i) for i,(mid,text) in enumerate(expected.items())])
    assert rig.sync()['status']=='complete'
    before=rig.db.read(source['conversation_id'],include_message_ids=True)
    assert {m['feishu']['message_id']:m['text'] for m in before['messages']}==expected
    reference=references.issue(rig.db,source['conversation_id'],before['messages'])
    rig.forbid=True;calls=len(rig.calls)
    jobs=StorageJobs(rig.db);task=jobs.start(Storage(rig.db).preview()['preview_token']);jobs.run_pending(once=True)
    task=jobs.storage.task(task['id'])
    assert task['status']=='succeeded' and task['mode']=='lossless' and task['committed'] is True
    assert rig.db.read(source['conversation_id'],include_message_ids=True)==before
    assert {m['feishu']['message_id']:m['text'] for m in references.read(rig.db,reference)['messages']}==expected
    assert len(rig.calls)==calls
    con=sqlite3.connect(rig.db.db_path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    observed={}
    try:
        rows=con.execute('SELECT f.message_id,m.text FROM messages m JOIN feishu_message_metadata f ON f.id=m.id ORDER BY f.message_id').fetchall()
        assert {mid for mid,_ in rows}==set(expected)
        for mid,stored in rows:
            raw=expected[mid].encode('utf-8');key=hashlib.sha256(raw).hexdigest()
            assert stored==b'SMMR1'+key.encode('ascii')
            frames,characters=con.execute('SELECT frames,characters FROM archive_text_versions WHERE key=?',(key,)).fetchone()
            assert frames[:9]==b'SMMC1'+struct.pack('>I',1) and characters==len(expected[mid])
            codec,length,size,sha=struct.unpack_from('>BII32s',frames,9)
            assert length==len(raw) and sha==hashlib.sha256(raw).digest() and len(frames)==50+size
            payload=frames[50:];compressed=zlib.compress(raw,6)
            assert codec==int(mid=='compressible')
            assert payload==(compressed if mid=='compressible' else raw)
            assert size==len(payload)
            observed[mid]={'codec':codec,'raw_bytes':length,'stored_bytes':size,'sha256':sha.hex(),'frames_hex':frames.hex()}
    finally:con.close()
    coord=tmp_path/'codec-evidence';coord.mkdir()
    (coord/'random-frames.json').write_text(json.dumps({'expected':expected,'frames':observed,'task':task},ensure_ascii=False,indent=2),encoding='utf-8')
    export_evidence(coord,'random-incompressible-frames')
