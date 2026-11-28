"""Read an atomically replaced observation file within its existing deadline.

Every failed open remains evidence. A persistent denial is never accepted as
an absent task, a successful task, or permission to alter the product's ACL.
"""
import hashlib
import json
import os
from contextlib import contextmanager
import time


@contextmanager
def observation_file(path):
    """An observation must not prevent the owner's atomic replacement."""
    if os.name!='nt':
        with path.open('rb') as stream:yield stream
        return
    import ctypes
    from ctypes import wintypes
    import msvcrt
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    handle=create(str(path),0x80000000,0x1|0x2|0x4,None,3,0x80,None)
    if handle==wintypes.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except BaseException:
        close(handle);raise
    # open_osfhandle transfers handle ownership to the fd; fdopen closes it.
    try:stream=os.fdopen(fd,'rb')
    except BaseException:
        os.close(fd);raise
    with stream:yield stream


def _read_bytes(path):
    with observation_file(path) as stream:return stream.read()


def read_live_json(path, deadline, *, observe, current):
    attempts = []
    while True:
        current()  # The original enrolled task must still be the target.
        started = time.monotonic()
        try:
            raw = _read_bytes(path)
        except (PermissionError, FileNotFoundError) as error:
            attempts.append({'started': started, 'finished': time.monotonic(),
                'type': type(error).__name__, 'errno': error.errno,
                'winerror': getattr(error, 'winerror', None), 'filename': str(error.filename),
                'message': str(error)})
            observe({'path': str(path), 'status': 'open_failed', 'attempts': list(attempts)})
            if time.monotonic() >= deadline: raise
            time.sleep(min(.01, max(0, deadline - time.monotonic())))
            continue
        # A complete but invalid JSON snapshot is not an atomic-open race.
        # Preserve the original parser failure instead of retrying it away.
        try: result = json.loads(raw)
        except (ValueError, UnicodeError):
            observe({'path': str(path), 'status': 'invalid_json', 'attempts': list(attempts),
                     'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
            raise
        current()
        if time.monotonic() > deadline:
            observe({'path': str(path), 'status': 'deadline_exceeded', 'attempts': list(attempts),
                     'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
            raise TimeoutError('live snapshot observation exceeded its original deadline')
        observe({'path': str(path), 'status': 'read', 'attempts': list(attempts),
                 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
                 'started': started, 'finished': time.monotonic()})
        if time.monotonic() > deadline:
            raise TimeoutError('live snapshot evidence exceeded its original deadline')
        return result
