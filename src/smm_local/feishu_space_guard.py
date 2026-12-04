"""A preallocated marker survives even when SQLite diagnostics cannot grow.

Only explicit continue clears it. No message, identity or credential is stored.
"""
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from .feishu_cli import FeishuError

SIZE=4096
PREFIX=b'SMM-FEISHU-SPACE-1\n'


def _path(manager):
    return Path(str(manager.db.db_path.resolve())+'.feishu-space')


def _header(manager):
    return PREFIX+hashlib.sha256(str(manager.db.db_path.resolve()).encode()).digest()


def ensure(manager):
    path=_path(manager)
    if path.exists():return path
    from .feishu_sync_errors import private_file
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    header=_header(manager)
    try:
        private_file(temporary,header+bytes(SIZE-len(header)))
        try:os.link(temporary,path)
        except FileExistsError:pass
        if os.name!='nt':
            fd=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
    finally:temporary.unlink(missing_ok=True)
    return path


def blocked(manager):
    path=_path(manager)
    try:
        with path.open('rb') as stream:data=stream.read(SIZE+1)
    except FileNotFoundError:return False
    header=_header(manager)
    return data!=header+bytes(SIZE-len(header))


def set_blocked(manager,value):
    path=ensure(manager)
    with path.open('r+b',buffering=0) as stream:
        # Truncation releases the preallocated block. Unlike overwriting a bit,
        # this does not need a fresh data extent on copy-on-write filesystems.
        stream.truncate(0)
        if not value:
            header=_header(manager)
            stream.write(header+bytes(SIZE-len(header)))
        os.fsync(stream.fileno())
