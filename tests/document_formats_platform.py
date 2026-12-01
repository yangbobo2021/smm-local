"""Task-only platform boundaries; no production imports or relaxed business checks."""
import ntpath
import os
import socket
import time


def path_key(value):
    return os.path.normcase(os.path.abspath(os.fsdecode(value)))


def windows_target_key(value):
    """Compare ordinary absolute link targets without resolving a broken link.

    Extended paths with special dot/space components retain their namespace:
    stripping that prefix indiscriminately could change the target's meaning.
    """
    original = ntpath.normcase(os.fsdecode(value))
    if original.startswith('\\\\?\\unc\\'):
        candidate = '\\\\' + original[8:]
    elif original.startswith('\\\\?\\'):
        candidate = original[4:]
    else:
        return ntpath.normcase(ntpath.normpath(original))
    drive, tail = ntpath.splitdrive(candidate)
    if not drive or not tail.startswith('\\'):
        return original
    if any(part in {'.', '..'} or part.endswith(('.', ' ')) for part in tail.split('\\') if part):
        return original
    return ntpath.normcase(ntpath.normpath(candidate))


def internal_socketpair(frame, channel, address):
    """Only the real stdlib fallback may connect its csock to its own listener."""
    codes = {getattr(getattr(socket, name, None), '__code__', None)
             for name in ('socketpair', '_fallback_socketpair')} - {None}
    if frame.f_code not in codes or frame.f_globals is not socket.__dict__:
        return False
    listener = frame.f_locals.get('lsock')
    return (channel is frame.f_locals.get('csock') and listener is not None
            and channel.family == listener.family and channel.family in (socket.AF_INET, socket.AF_INET6)
            and isinstance(address, tuple) and len(address) >= 2
            and address[0] in {'127.0.0.1', '::1'}
            and address[:2] == listener.getsockname()[:2])


def utf8_environment(base, **values):
    return dict(base, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', **values)


def process_arguments(value):
    """Preserve native audit argv; Windows strings use Windows quoting rules."""
    if isinstance(value, (list, tuple)):
        return list(value)
    if not isinstance(value, str) or os.name != 'nt':
        raise TypeError('unsupported native process argv')
    import ctypes as c
    from ctypes import wintypes as w
    shell = c.WinDLL('shell32', use_last_error=True)
    kernel = c.WinDLL('kernel32', use_last_error=True)
    shell.CommandLineToArgvW.argtypes = [w.LPCWSTR, c.POINTER(c.c_int)]
    shell.CommandLineToArgvW.restype = c.POINTER(w.LPWSTR)
    kernel.LocalFree.argtypes = [c.c_void_p]
    kernel.LocalFree.restype = c.c_void_p
    count = c.c_int()
    pointer = shell.CommandLineToArgvW(value, c.byref(count))
    if not pointer:
        raise c.WinError(c.get_last_error())
    try:
        return [pointer[i] for i in range(count.value)]
    finally:
        kernel.LocalFree(pointer)


def document_worker_token(argv):
    """Recognize the product's actual module/token layout, never substrings."""
    if (len(argv) < 6 or argv[1:3] != ['-B', '-m']
            or argv[3] not in {'smm_local.document_worker', 'smm_hub._archive.document_worker'}
            or argv[4] != '--task-token'):
        return None
    token = argv[5]
    return token if isinstance(token, str) and len(token) == 32 and all(c in '0123456789abcdef' for c in token) else None


def process_identity(process):
    import psutil
    if not process.is_running():raise psutil.NoSuchProcess(process.pid)
    result = {'pid': process.pid, 'created': process.create_time(),
              'argv': process.cmdline(), 'exe': path_key(process.exe())}
    if not process.is_running():raise psutil.NoSuchProcess(process.pid)
    return result


def spawn_identity(process):
    """Creation identity before a platform launcher has settled its image/argv."""
    assert process.is_running()
    return {'pid': process.pid, 'created': process.create_time()}


def enrolled_worker_members(enrollment, supervised, token, *, cwd, executables, allow_redirectors):
    """Bind the real parser to a live-enrolled OS task root, including Windows venv launchers."""
    chain=[enrollment['actual'],*enrollment.get('ancestors',[])]
    matches=[i for i,item in enumerate(chain) if {k:item[k] for k in ('pid','created')}==supervised]
    assert len(matches)==1,'supervised root was not uniquely enrolled'
    members=chain[:matches[0]+1]
    assert len(members)==1 or allow_redirectors,'unexpected parser launcher on this platform'
    assert len({item['pid'] for item in members})==len(members),'cyclic worker ancestry'
    for item in members:
        assert document_worker_token(item['argv'])==token,'worker task arguments differ'
        assert same_existing_path(item['cwd'],cwd),'worker task directory differs'
        assert any(same_existing_path(item['exe'],candidate) for candidate in executables),'undeclared worker executable'
    for child,parent in zip(members,members[1:]):
        assert child['parent_pid']==parent['pid'],'worker ancestor chain is discontinuous'
    return members


def same_existing_path(left, right):
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def matching_process(stamp):
    import psutil
    try:
        process = psutil.Process(stamp['pid'])
        if not process.is_running() or process.status() == psutil.STATUS_ZOMBIE:
            return None
        assert set(stamp) in ({'pid', 'created'}, {'pid', 'created', 'argv', 'exe'})
        assert process.create_time() == stamp['created'], 'task process creation identity changed'
        if 'argv' in stamp:
            assert process_identity(process) == stamp, 'task process identity changed'
        return process
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return None


def process_tree(stamp):
    import psutil
    parent = matching_process(stamp)
    if parent is None:
        return []
    try:result = [process_identity(parent)]
    except (psutil.NoSuchProcess, psutil.ZombieProcess):return []
    try:children = parent.children(recursive=True)
    except (psutil.NoSuchProcess, psutil.ZombieProcess):children = []
    for child in children:
        try:
            result.append(process_identity(child))
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            pass
    return result


def refresh_owned_records(records, executables):
    """Recheck creation and program before cleanup, allowing declared launchers."""
    import psutil
    result = []
    for stamp in records:
        process = matching_process({'pid': stamp['pid'], 'created': stamp['created']})
        if process is None:
            continue
        try:current = process_identity(process)
        except (psutil.NoSuchProcess, psutil.ZombieProcess):continue
        assert current['argv'][1:] == stamp['argv'][1:], 'task program arguments changed'
        same_image = same_existing_path(current['exe'], stamp['exe'])
        known_transition = (any(same_existing_path(stamp['exe'], p) for p in executables)
                            and any(same_existing_path(current['exe'], p) for p in executables))
        assert same_image or known_transition, 'task executable changed outside declared launchers'
        result.append(current)
    return result


def _enrollment_tree(launcher, retry_until=None, *, events=None, clock=time.monotonic, pause=time.sleep):
    """Only bootstrap may rescan a transiently unreadable complete tree.

    Runtime resource sampling remains strict. Partial trees are never returned;
    an unreadable tree after either deadline is still a verification failure.
    """
    import psutil
    deadline = min(clock() + 2, retry_until) if retry_until is not None else None
    last_denial = None
    while True:
        if deadline is not None and clock() >= deadline:
            if last_denial is not None:
                raise last_denial
            raise TimeoutError('service identity enrollment deadline expired')
        try:
            members = process_tree(launcher)
        except psutil.AccessDenied as error:
            last_denial = error
            now = clock()
            if events is not None:
                events.append({'event':'access_denied','pid':error.pid,'at':now,'deadline':deadline})
            if deadline is None or now >= deadline:
                raise
            pause(min(.01, deadline - now))
        else:
            if deadline is not None and clock() >= deadline:
                if last_denial is not None:
                    raise last_denial
                raise TimeoutError('service identity enrollment deadline expired')
            if events is not None:
                events.append({'event':'complete_tree','members':members})
            return members


def verify_server(launcher, value, *, argv, archive, owner, nonce, cwd, executables,
                  bootstrap_deadline=None, bootstrap_events=None):
    import psutil
    assert set(value) == {'pid', 'archive', 'owner', 'nonce'}
    assert type(value['pid']) is int and value['pid'] > 0
    assert value['nonce'] == nonce and value['owner'] == owner
    assert same_existing_path(value['archive'], archive)
    members = _enrollment_tree(launcher, bootstrap_deadline, events=bootstrap_events)
    stamps = {item['pid']: item for item in members}
    assert value['pid'] in stamps, 'HTTP server is not our launcher or descendant'
    stamp = stamps[value['pid']]
    actual = matching_process(stamp)
    assert actual is not None and stamp['argv'][1:] == argv[1:]
    assert any(same_existing_path(stamp['exe'], p) for p in executables)
    assert same_existing_path(actual.cwd(), cwd)
    return stamp


def terminate_verified(records, *, owner=None):
    """Escalation only: each PID is checked again before the signal is sent."""
    import psutil
    processes = []
    for stamp in reversed(records):
        process = matching_process(stamp)
        if process is not None:
            try:
                process.terminate()
                processes.append((stamp, process))
            except psutil.NoSuchProcess:
                pass
    if owner is not None:
        import subprocess
        try:
            owner.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    watched = [p for _, p in processes if owner is None or p.pid != owner.pid]
    psutil.wait_procs(watched, timeout=2)
    for stamp, _ in processes:
        process = matching_process(stamp)
        if process is not None:
            try:
                process.kill()
            except psutil.NoSuchProcess:
                pass
    if owner is not None:
        owner.wait(timeout=2)
    _, alive = psutil.wait_procs(watched, timeout=2)
    assert not alive, 'task process tree did not exit'


def preserve_diagnostics(root, label):
    """Keep only task logs; never copy databases, credentials or source bodies."""
    import hashlib
    import json
    import stat
    from pathlib import Path
    destination = os.environ.get('ACCEPTANCE_EVIDENCE_DIR')
    if not destination:
        return
    root = Path(root)
    folder = Path(destination) / 'diagnostics'
    blobs = folder / 'blobs'
    blobs.mkdir(parents=True, exist_ok=True)
    rows = []
    paths = []
    for directory, directories, files in os.walk(root, followlinks=False):
        kept = []
        for name in directories:
            path = Path(directory) / name
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400:
                kept.append(name)
        directories[:] = kept
        paths.extend(Path(directory) / name for name in files)
    for path in paths:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            continue
        identity_log = path.suffix == '.json' and path.stem.removeprefix('identity-').isdigit() and path.stem.startswith('identity-')
        if not (path.name.endswith(('.stderr', '.stdout')) or identity_log
                or path.name in {'supervision.json', 'active.json', 'cleanup-incomplete.json'}):
            continue
        try:
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            target = blobs / digest
            if not target.exists():
                target.write_bytes(raw)
            rows.append({'path': path.relative_to(root).as_posix(), 'sha256': digest, 'bytes': len(raw)})
        except OSError as error:
            rows.append({'path': path.relative_to(root).as_posix(), 'error': str(error)})
    key = hashlib.sha256((str(root) + label).encode('utf-8')).hexdigest()
    (folder / (key + '.json')).write_text(json.dumps({'label': label, 'files': rows}, ensure_ascii=False), encoding='utf-8')


def diagnostics_on_failure(function):
    import functools
    @functools.wraps(function)
    def wrapped(self, *args, **kwargs):
        try:
            return function(self, *args, **kwargs)
        except BaseException:
            try:
                preserve_diagnostics(self.root, function.__name__ + '-' + str(self.number))
            except Exception:
                # Diagnostics must never replace the original test failure.
                pass
            raise
    return wrapped
