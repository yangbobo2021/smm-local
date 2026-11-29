"""Identity-aware evidence for Windows test-process cleanup, never product code."""
import errno
import socket
import time


SNAPSHOT = (
    "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); "
    "$ErrorActionPreference='Stop'; $all=@(Get-CimInstance Win32_Process); "
    "ConvertTo-Json -Compress -InputObject @($all|ForEach-Object {"
    "@{pid=[int]$_.ProcessId; parent=[int]$_.ParentProcessId; "
    "created=$(if ($null -ne $_.CreationDate) {$_.CreationDate.ToUniversalTime().Ticks} else {$null}); name=$_.Name; "
    "exe=$_.ExecutablePath; argv=$_.CommandLine}})"
)


def indexed(rows):
    assert isinstance(rows, list) and rows, 'incomplete Windows process snapshot'
    found = {}
    for row in rows:
        assert isinstance(row, dict)
        pid = row['pid']
        assert type(pid) is int and pid >= 0 and pid not in found
        assert type(row['parent']) is int and row['parent'] >= 0
        assert row['created'] is None or type(row['created']) is int and row['created'] >= 0
        found[pid] = row
    return found


def owned_tree(rows, root):
    found = indexed(rows)
    assert root in found, ('root identity unavailable before stop', root)
    assert found[root]['created'] is not None, ('root creation unavailable', root)
    tree = [found[root]]
    seen = {root}
    for parent in tree:
        for row in rows:
            # ParentProcessId alone survives PID reuse. An older process cannot
            # be a child of this particular, later-created parent identity.
            if row['pid'] not in seen and row['parent'] == parent['pid']:
                assert row['created'] is not None, ('child creation unavailable', row)
                if row['created'] >= parent['created']:
                    tree.append(row)
                    seen.add(row['pid'])
    return tree


def port_state(ports, deadline):
    result = []
    for host, port in ports:
        row = {'host': host, 'port': port, 'connect_ex': None, 'listening': None, 'error': None}
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('cleanup deadline exhausted before port observation')
            with socket.socket() as sock:
                # A Windows loopback refusal can take over one second. Keep one
                # connection attempt within the existing shared deadline.
                sock.settimeout(remaining)
                code = sock.connect_ex((host, port))
            row.update(connect_ex=code, listening=True if code == 0 else False if code in {errno.ECONNREFUSED, 10061} else None)
        except OSError as error:
            row['error'] = {'type': type(error).__name__, 'message': str(error)}
        result.append(row)
    return result


def wait_stopped(members, read_snapshot, ports, save, *, deadline):
    """All identities and ports must close within the caller's existing deadline.

    A new process at an old PID proves the old identity exited; it is recorded,
    never signalled. Snapshot errors are unknown and never count as exit.
    """
    remaining = {(r['pid'], r['created']): r for r in members}
    assert remaining and len(remaining) == len(members)
    history = []
    try:
        while True:
            observation = {'at': time.monotonic(), 'processes': [], 'snapshot_error': None}
            try:
                current = indexed(read_snapshot())
            except Exception as error:
                observation['snapshot_error'] = {'type': type(error).__name__, 'message': str(error)}
            else:
                for key, old in list(remaining.items()):
                    pid = old['pid']
                    actual = current.get(pid)
                    state = 'gone' if actual is None else 'unknown' if actual['created'] is None or actual['created'] < old['created'] else 'same' if actual['created'] == old['created'] else 'reused'
                    observation['processes'].append({'expected': old, 'actual': actual, 'state': state})
                    if state in {'gone', 'reused'}:
                        del remaining[key]
            # Do not short-circuit port evidence when any process remains.
            observation['ports'] = port_state(ports, deadline)
            observation['finished'] = time.monotonic()
            history.append(observation)
            if not remaining and not observation['snapshot_error'] and all(p['listening'] is False for p in observation['ports']):
                assert observation['finished'] <= deadline, 'Windows cleanup deadline exceeded'
                return history
            assert observation['finished'] < deadline, ('Windows cleanup not confirmed', list(remaining), observation)
            time.sleep(min(.05, deadline - observation['finished']))
    finally:
        save(history)
