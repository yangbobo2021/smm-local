"""A large batch must use its fetched bodies after the shared cache evicts them."""
from smm_local import archive_codec as codec
from smm_local.core import Archive


def test_batch_materialization_does_not_fetch_evicted_versions_again(tmp_path,monkeypatch):
    db=Archive(tmp_path/'batch.sqlite3')
    texts=[str(i)+('x'*(6*1024*1024)) for i in range(3)]
    with db.connect() as con:
        con.executescript(codec.SCHEMA)
        project=con.execute("INSERT INTO projects(name) VALUES('batch') RETURNING id").fetchone()[0]
        cid=con.execute("INSERT INTO conversations(source,source_session_id,source_path,project_id,title) VALUES('fixture','batch','fixture://batch',?,'batch') RETURNING id",(project,)).fetchone()[0]
        for i,text in enumerate(texts):
            con.execute("INSERT INTO messages(conversation_id,source_key,position,role,text) VALUES(?,?,?,'user',?)",(cid,str(i),i,codec.intern(con,text,force=True)))
    original=codec.Reader.versions;fetched=[]
    def observed(self,keys):
        keys=list(keys);fetched.extend(keys);return original(self,keys)
    monkeypatch.setattr(codec.Reader,'versions',observed)
    with db.connect() as con:
        rows=codec.read_rows(con,'SELECT text FROM messages WHERE conversation_id=? ORDER BY position',(cid,))
        assert [r['text'] for r in rows]==texts
    # Regression for the observed duplicate decode path, not an external API
    # query-count promise: a large batch already owns all returned values.
    assert len(fetched)==len(set(fetched)), 'batch discarded fetched values and decoded an evicted body again'


def test_verified_frame_digest_still_checks_version_key_and_characters(tmp_path):
    import hashlib
    import pytest
    from test_feishu_storage_frames import wire
    text='中文 👩🏽\u200d💻 '+('x'*100)
    encoded=wire(text);key=hashlib.sha256(text.encode('utf-8')).hexdigest()
    db=Archive(tmp_path/'digest.sqlite3')
    with db.connect() as con:
        con.executescript(codec.SCHEMA)
        con.execute('INSERT INTO archive_text_versions(key,frames,characters) VALUES(?,?,?)',(key,encoded,len(text)))
        assert codec.Reader(con).versions([key])=={key:text}
        con.execute('UPDATE archive_text_versions SET key=?',('0'*64,))
        with pytest.raises(ValueError,match='摘要或字符数'):codec.Reader(con).versions(['0'*64])
        con.execute('UPDATE archive_text_versions SET key=?,characters=?',(key,len(text)+1))
        with pytest.raises(ValueError,match='摘要或字符数'):codec.Reader(con).versions([key])


def test_known_projection_preserves_plain_frame_and_reference_rows(tmp_path):
    import pytest
    db=Archive(tmp_path/'projection.sqlite3')
    texts=['unchanged plain','direct 中文 frame','immutable reference 中文']
    with db.connect() as con:
        con.executescript(codec.SCHEMA)
        con.execute('CREATE TABLE projected(sequence INTEGER,role TEXT,text)')
        for i,value in enumerate([texts[0],codec.encode(texts[1]),codec.intern(con,texts[2],force=True)]):
            con.execute("INSERT INTO projected VALUES(?,'user',?)",(i,value))
        for columns in (None,('text',)):
            rows=codec.read_rows(con,'SELECT sequence,role,text FROM projected ORDER BY sequence',decode_columns=columns)
            assert [tuple(row) for row in rows]==[(i,'user',text) for i,text in enumerate(texts)]
        # Known projections must still reject corrupt bodies, never return their
        # compressed bytes or bypass the frame/version identity checks.
        con.execute('UPDATE projected SET text=? WHERE sequence=1',(codec.encode(texts[1])[:-1],))
        with pytest.raises(ValueError,match='损坏'):
            codec.read_rows(con,'SELECT sequence,role,text FROM projected ORDER BY sequence',decode_columns=('text',))
