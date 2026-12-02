"""Portable, checked text frames and immutable snapshot text references.

This module has no Feishu/CLI/network dependencies. SQLite indexes remain plain.
"""
from collections import OrderedDict
import hashlib
import codecs
import json
import sqlite3
import struct
import zlib

FRAME_BYTES = 4 * 1024 * 1024
MAGIC = b'SMMC1'
REFERENCE = b'SMMR1'
SNAPSHOT = b'SMMJ1'
HEADER = struct.Struct('>BII32s')
SCHEMA = '''CREATE TABLE IF NOT EXISTS archive_text_versions(
 key TEXT PRIMARY KEY, frames BLOB NOT NULL, characters INTEGER NOT NULL,
 uses INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS archive_text_meta(key TEXT PRIMARY KEY,value INTEGER NOT NULL);'''


def encode(text):
    raw = text.encode('utf-8')
    count = max(1, (len(raw) + FRAME_BYTES - 1) // FRAME_BYTES)
    result = bytearray(MAGIC + struct.pack('>I', count))
    for offset in range(count):
        chunk = raw[offset*FRAME_BYTES:(offset+1)*FRAME_BYTES]
        compressed = zlib.compress(chunk, 6)
        codec = int(len(compressed) < len(chunk))
        stored = compressed if codec else chunk
        result.extend(HEADER.pack(codec, len(chunk), len(stored), hashlib.sha256(chunk).digest()))
        result.extend(stored)
    return bytes(result)


def chunks(value):
    """Validate each frame before exposing any text; never an empty fallback."""
    try:
        if not value.startswith(MAGIC) or len(value) < 9:
            raise ValueError()
        count = struct.unpack('>I', value[5:9])[0]
        if not count or count > (len(value)-9)//HEADER.size:
            raise ValueError()
        offset = 9
        for _ in range(count):
            codec, original, stored, sha = HEADER.unpack_from(value, offset)
            offset += HEADER.size
            if original > FRAME_BYTES or stored > FRAME_BYTES or offset+stored > len(value):
                raise ValueError()
            payload = value[offset:offset+stored]
            offset += stored
            if codec == 0:
                chunk = payload
            elif codec == 1:
                decoder = zlib.decompressobj()
                chunk = decoder.decompress(payload, original+1)
                if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                    raise ValueError()
            else:
                raise ValueError()
            if len(chunk) != original or hashlib.sha256(chunk).digest() != sha:
                raise ValueError()
            yield chunk
        if offset != len(value):
            raise ValueError()

    except (ValueError, UnicodeError, struct.error, zlib.error) as exc:
        raise ValueError('档案存储帧损坏或编码/长度/摘要校验失败') from exc


def decode(value):
    try:
        return b''.join(chunks(value)).decode('utf-8')
    except UnicodeError as exc:
        raise ValueError('档案正文UTF-8编码损坏') from exc



def decoded_version(value):
    """Reuse the verified single-frame digest without re-encoding its text.

    chunks still verifies codec, byte length, SHA and EOF before this returns.
    Multi-frame identities additionally verify the hash of the entire body.
    """
    raw=b''.join(chunks(value))
    try:text=raw.decode('utf-8')
    except UnicodeError as exc:raise ValueError('档案正文UTF-8编码损坏') from exc
    sha=value[18:50].hex() if value[5:9]==b'\0\0\0\1' else hashlib.sha256(raw).hexdigest()
    return text,len(raw),sha


def frame_window(value,start,end):
    """Validate every frame/hash while retaining only the requested characters.

    UTF-8 state crosses frame boundaries; maximum decompressed working chunk
    remains 4MiB, even when a long human message spans many frames.
    """
    decoder=codecs.getincrementaldecoder('utf-8')('strict')
    digest=hashlib.sha256();characters=0;selected=[]
    try:
        for chunk in chunks(value):
            digest.update(chunk);text=decoder.decode(chunk,final=False)
            if characters<end and characters+len(text)>start:
                selected.append(text[max(0,start-characters):max(0,end-characters)])
            characters+=len(text)
        tail=decoder.decode(b'',final=True)
        if tail:
            if characters<end and characters+len(tail)>start:
                selected.append(tail[max(0,start-characters):max(0,end-characters)])
            characters+=len(tail)
    except UnicodeError as exc:
        raise ValueError('档案正文UTF-8编码损坏') from exc
    return ''.join(selected),characters,digest.hexdigest()


def raw_cursor(con):
    cursor = con.cursor()
    cursor.row_factory = sqlite3.Row
    return cursor


def read_rows(con,sql,parameters=(),*,decode_columns=None):
    """Batch checked bodies; known projections can name their encoded columns.

    Unencoded rows are already valid sqlite3.Row objects. Only rows containing
    encoded cells need rebuilding, and each reference is parsed just once.
    """
    cursor=raw_cursor(con)
    rows=cursor.execute(sql,parameters).fetchall()
    reader=getattr(con.row_factory,'__self__',None)
    if not isinstance(reader,Reader):reader=Reader(con)
    columns=range(len(cursor.description)) if decode_columns is None else [
        i for i,description in enumerate(cursor.description) if description[0] in decode_columns]
    encoded=[];keys=set()
    for row_index,row in enumerate(rows):
        for column in columns:
            value=row[column]
            if isinstance(value,bytes):
                key=value[len(REFERENCE):].decode('ascii') if value.startswith(REFERENCE) and len(value)==len(REFERENCE)+64 else None
                if key is not None:keys.add(key)
                encoded.append((row_index,column,value,key))
    values=reader.versions(keys) if keys else {}
    replacements={}
    for row_index,column,value,key in encoded:
        if row_index not in replacements:replacements[row_index]=list(rows[row_index])
        replacements[row_index][column]=values[key] if key is not None else reader.value(value)
    for row_index,row in replacements.items():rows[row_index]=sqlite3.Row(cursor,tuple(row))
    return rows


def intern(con, text, *, force=False):
    if not isinstance(text, str):
        raise ValueError('存储正文必须是文字')
    if len(text) < 128 and not force:
        return text
    key = hashlib.sha256(text.encode('utf-8')).hexdigest()
    framed = encode(text)
    raw_cursor(con).execute('INSERT OR IGNORE INTO archive_text_versions(key,frames,characters) VALUES(?,?,?)',
                            (key, framed, len(text)))
    return REFERENCE + key.encode('ascii')


def roots(value):
    if not isinstance(value,bytes):
        return []
    if value.startswith(b'SMMR'):
        if not value.startswith(REFERENCE) or len(value)!=len(REFERENCE)+64:
            raise ValueError('存储版本引用格式损坏')
        keys=[value[len(REFERENCE):].decode('ascii')]
    elif value.startswith(b'SMMJ'):
        if not value.startswith(SNAPSHOT):
            raise ValueError('快照版本未知')
        keys=[slot[1] for slot in json.loads(decode(value[len(SNAPSHOT):]))['slots']]
    else:
        return []
    if any(not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key) for key in keys):
        raise ValueError('存储版本摘要格式损坏')
    return sorted(set(keys))


def roots_json(value):
    return json.dumps(roots(value),separators=(',',':'))


def initialize(con,targets):
    """Count references through SQL triggers, including deletes and raw writers.

    The provider supplies its table/column list; no provider import is needed.
    Trigger callbacks only parse data and never execute nested SQL.
    """
    con.executescript(SCHEMA)
    con.execute('BEGIN IMMEDIATE')
    columns={r[1] for r in con.execute('PRAGMA table_info(archive_text_versions)')}
    rebuild='uses' not in columns
    if rebuild:
        con.execute('ALTER TABLE archive_text_versions ADD COLUMN uses INTEGER NOT NULL DEFAULT 0')
    available={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table,fields in targets.items():
        if table not in available:
            continue
        for field in fields:
            for event,old,new in [('INSERT',None,'NEW'),('UPDATE','OLD','NEW'),('DELETE','OLD',None)]:
                statements=[]
                if old:
                    statements.append(f'UPDATE archive_text_versions SET uses=uses-1 WHERE key IN (SELECT value FROM json_each(smm_text_roots({old}."{field}")));')
                if new:
                    statements.append(f'UPDATE archive_text_versions SET uses=uses+1 WHERE key IN (SELECT value FROM json_each(smm_text_roots({new}."{field}")));')
                name=f'archive_text_{table}_{field}_{event.lower()}'
                clause=f'UPDATE OF "{field}"' if event=='UPDATE' else event
                when=f' WHEN OLD."{field}" IS NOT NEW."{field}"' if event=='UPDATE' else ''
                con.execute(f'CREATE TRIGGER IF NOT EXISTS "{name}" AFTER {clause} ON "{table}"{when} BEGIN '+''.join(statements)+' END')
    marker=con.execute("SELECT value FROM archive_text_meta WHERE key='counts-v1'").fetchone()
    if rebuild or not marker:
        con.execute('UPDATE archive_text_versions SET uses=0')
        cursor=raw_cursor(con)
        for table,fields in targets.items():
            if table not in available:
                continue
            for field in fields:
                for row in cursor.execute(f'SELECT "{field}" FROM "{table}"'):
                    for key in roots(row[0]):
                        con.execute('UPDATE archive_text_versions SET uses=uses+1 WHERE key=?',(key,))
        con.execute("INSERT OR REPLACE INTO archive_text_meta VALUES('counts-v1',1)")
    con.commit()


def collect(con):
    if con.execute('SELECT 1 FROM archive_text_versions WHERE uses<0 LIMIT 1').fetchone():
        raise ValueError('存储版本引用计数异常，未删除任何版本')
    con.execute('DELETE FROM archive_text_versions WHERE uses=0')


def snapshot(con, payload):
    """Keep immutable text versions in snapshots, preserving exact JSON text.

Only our canonical JSON representation is factored. Other raw responses are
stored byte-for-byte as a normal immutable text version.
"""
    try:
        value = json.loads(payload)
    except (ValueError, TypeError):
        return intern(con, payload)
    dump = lambda obj: json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    if dump(value) != payload:
        return intern(con, payload)
    slots = []

    def visit(item, path):
        # Signed references are immutable metadata, not body versions. Keeping
        # them together lets the snapshot frame compress their shared payload;
        # interning each signature separately destroys that locality.
        is_message_body = len(path)==3 and path[0]=='messages' and path[2]=='text'
        if isinstance(item, str) and item and (is_message_body or len(item)>=256) and (not path or path[-1] != 'reference'):
            reference = intern(con, item, force=True)
            slots.append([path, reference[len(REFERENCE):].decode('ascii')])
            return ''
        if isinstance(item, dict):
            return {key: visit(child, path+[key]) for key, child in item.items()}
        if isinstance(item, list):
            return [visit(child, path+[index]) for index, child in enumerate(item)]
        return item
    skeleton = visit(value, [])
    return SNAPSHOT + encode(dump({'data': skeleton, 'slots': slots})) if slots else intern(con, payload)


class Reader:
    def __init__(self, con):
        self.con = con
        self.cache = OrderedDict()
        self.cache_bytes = 0

    def versions(self, keys):
        keys = set(keys)
        missing = sorted(key for key in keys if key not in self.cache)
        result = {key: self.cache[key] for key in keys if key in self.cache}
        for offset in range(0, len(missing), 500):
            batch = missing[offset:offset+500]
            rows = raw_cursor(self.con).execute('SELECT key,frames,characters FROM archive_text_versions WHERE key IN ('+','.join('?' for _ in batch)+')', batch).fetchall()
            for row in rows:
                text,size,sha = decoded_version(row['frames'])
                if sha != row['key'] or len(text) != row['characters']:
                    raise ValueError('档案存储版本摘要或字符数校验失败')
                result[row['key']] = text
                if size <= 16*1024*1024:
                    self.cache[row['key']] = text
                    self.cache_bytes += size
                    while self.cache_bytes > 16*1024*1024:
                        _, old = self.cache.popitem(last=False)
                        self.cache_bytes -= len(old.encode())
        if set(result) != keys:
            raise ValueError('档案存储版本缺失，不能返回空正文')
        return result

    def value(self, value):
        if not isinstance(value, bytes):
            return value
        if value.startswith(b'SMMC'):
            return decode(value)
        if value.startswith(b'SMMR'):
            if not value.startswith(REFERENCE) or len(value) != len(REFERENCE)+64:
                raise ValueError('档案存储引用格式无效')
            key = value[len(REFERENCE):].decode('ascii')
            cached=self.cache.get(key)
            if cached is not None:
                return cached
            return self.versions([key])[key]
        if value.startswith(b'SMMJ'):
            return json.dumps(self.json_value(value),ensure_ascii=False,sort_keys=True,separators=(',',':'))
        return value

    def version_length(self,key):
        row=raw_cursor(self.con).execute('SELECT characters FROM archive_text_versions WHERE key=?',(key,)).fetchone()
        if row is None or type(row[0]) is not int or row[0]<0:
            raise ValueError('档案正文版本缺失或字符数无效')
        return row[0]

    def window(self,key,start,end):
        cached=self.cache.get(key)
        if cached is not None:return cached[start:end]
        row=raw_cursor(self.con).execute('SELECT frames,characters FROM archive_text_versions WHERE key=?',(key,)).fetchone()
        if row is None:raise ValueError('档案正文版本缺失')
        text,characters,digest=frame_window(row['frames'],start,end)
        if characters!=row['characters'] or digest!=key:
            raise ValueError('档案正文版本摘要或字符数校验失败')
        return text

    def structured(self,value):
        return Structured(self,value)

    def json_value(self,value,*,include=None):
        view=self.structured(value)
        view.restore(include or (lambda _:True))
        return view.data

    def row(self, cursor, row):
        return sqlite3.Row(cursor, tuple(self.value(value) for value in row))


class Structured:
    """Snapshot metadata first; restore only body slots needed by the response."""
    def __init__(self,reader,value):
        self.reader=reader;self.slots={};self.restored=set()
        try:
            if isinstance(value,bytes) and value.startswith(b'SMMJ'):
                if not value.startswith(SNAPSHOT):raise ValueError('档案快照编码版本未知')
                envelope=json.loads(decode(value[len(SNAPSHOT):]))
                self.data=envelope['data']
                if not isinstance(envelope['slots'],list):raise ValueError()
                for path,key in envelope['slots']:
                    if not isinstance(path,list) or any(type(p) not in (str,int) or type(p) is int and p<0 for p in path):raise ValueError()
                    if not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key):raise ValueError()
                    path=tuple(path)
                    if path in self.slots or self.get(path)!='':raise ValueError()
                    self.slots[path]=key
            else:
                self.data=json.loads(reader.value(value))
        except (KeyError,IndexError,TypeError,ValueError) as exc:
            raise ValueError('档案快照存储结构损坏') from exc

    def get(self,path):
        value=self.data
        for step in path:value=value[step]
        return value

    def restore(self,include):
        selected={path:key for path,key in self.slots.items() if path not in self.restored and include(list(path))}
        values=self.reader.versions(selected.values()) if selected else {}
        for path,key in selected.items():
            if not path:self.data=values[key]
            else:
                target=self.get(path[:-1]);target[path[-1]]=values[key]
            self.restored.add(path)
        return self.data

    def string_length(self,path):
        key=self.slots.get(tuple(path))
        return self.reader.version_length(key) if key else len(self.get(path))

    def string_window(self,path,start,end):
        key=self.slots.get(tuple(path))
        return self.reader.window(key,start,end) if key else self.get(path)[start:end]
