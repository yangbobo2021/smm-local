"""Independent read-only decoder/scanner for the fixed 011 frame format."""
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import zlib


def decode(data):
    if data.startswith(b'SMMJ1'):data=data[5:]
    if not data.startswith(b'SMMC1'):return data.decode('utf-8',errors='ignore')
    count=struct.unpack('>I',data[5:9])[0];position=9;result=[]
    for _ in range(count):
        tag,original,size,expected=struct.unpack_from('>BII32s',data,position);position+=41
        assert original<=4*1024*1024 and size<=4*1024*1024
        value=data[position:position+size];position+=size
        if tag==1:
            decompressor=zlib.decompressobj();value=decompressor.decompress(value,original+1)
            assert decompressor.eof and not decompressor.unused_data and not decompressor.unconsumed_tail
        else:assert tag==0
        assert len(value)==original and hashlib.sha256(value).digest()==expected
        result.append(value)
    assert position==len(data)
    return b''.join(result).decode('utf-8')


def scan_db(path,anchor):
    findings=[];anchor=anchor.lower()
    con=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    try:
        tables=[r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            for number,row in enumerate(con.execute('SELECT * FROM "'+table.replace('"','""')+'"')):
                for index,value in enumerate(row):
                    if isinstance(value,bytes):value=decode(value)
                    if isinstance(value,str) and anchor in value.lower():findings.append((table,number,index))
    finally:con.close()
    return findings


def scan_files(root,anchor):
    findings=[];needle=anchor.lower().encode()
    for path in Path(root).rglob('*'):
        if not path.is_file():continue
        value=path.read_bytes()
        if value.startswith((b'SMMC1',b'SMMJ1')):value=decode(value).encode()
        if needle in value.lower():findings.append(str(path.relative_to(root)))
    return findings
