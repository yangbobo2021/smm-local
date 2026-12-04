"""An independent wire-format fixture exercises Archive, not the codec's encoder."""
import hashlib
import struct
import zlib

import pytest

from smm_local.core import Archive
from feishu_fixture import Rig, message


FRAME = 4 * 1024 * 1024


def wire(text, *, compressed=True):
    raw = text.encode('utf-8')
    chunks = [raw[i:i+FRAME] for i in range(0, len(raw), FRAME)] or [b'']
    data = bytearray(b'SMMC1'+struct.pack('>I',len(chunks)))
    for chunk in chunks:
        encoded = zlib.compress(chunk,6) if compressed else chunk
        data.extend(struct.pack('>BII32s',int(compressed),len(chunk),len(encoded),hashlib.sha256(chunk).digest()))
        data.extend(encoded)
    return bytes(data)


def test_archive_reads_multiframe_and_rejects_corruption(tmp_path):
    rig = Rig(Archive(tmp_path/'frames.sqlite3'),tmp_path/'cli')
    rig.state['chat']['group-a'] = [message('frame-user','group-a','original',1000)]
    rig.state['thread'] = {}
    rig.configure();source=rig.choose('group-a')[0]
    assert rig.sync(full=True)['status']=='complete'
    with rig.db.connect() as con:
        mid=con.execute("SELECT id FROM feishu_message_metadata WHERE message_id='frame-user'").fetchone()[0]
    def read_encoded(data):
        with rig.db.connect() as con:
            con.execute('UPDATE messages SET text=? WHERE id=?',(data,mid))
        return rig.db.read(source['conversation_id'])['messages'][0]['text']
    # The UTF-8 character starts immediately before the 4MiB frame boundary.
    text='a'*(FRAME-1)+'中👩🏽\u200d💻'+('跨帧用户 ' * 120000)
    actual=read_encoded(wire(text))
    assert isinstance(actual,str), type(actual)
    assert len(actual)==len(text)
    assert hashlib.sha256(actual.encode()).digest()==hashlib.sha256(text.encode()).digest()
    assert read_encoded(wire('原编码\0正文',compressed=False))=='原编码\0正文'
    good=wire('a')
    broken=[good[:4]+b'9'+good[5:],good[:9]+b'\x7f'+good[10:],
            good[:10]+struct.pack('>I',FRAME+1)+good[14:],
            good[:10]+struct.pack('>I',2)+good[14:],
            good[:18]+b'x'*32+good[50:], good[:-1],good+b'extra']
    # A valid digest and declared output do not excuse a missing zlib EOF.
    raw=b'a'; encoded=zlib.compress(raw)[:-1]
    broken.append(b'SMMC1'+struct.pack('>I',1)+struct.pack('>BII32s',1,1,len(encoded),hashlib.sha256(raw).digest())+encoded)
    for data in broken:
        with pytest.raises(ValueError,match='存储|编码|校验|损坏|帧'):
            read_encoded(data)
