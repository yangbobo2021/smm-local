"""Identify only the installed service for one exact isolated archive."""
from pathlib import Path


def service_command(argv, db):
    # POSIX uses -m; Windows ensure_service uses its runpy bootstrap through
    # Win32_Process.Create so it can escape the caller's Windows Job Object.
    module = len(argv) > 2 and argv[1:3] == ['-m', 'smm_local.cli']
    bootstrap = (len(argv) > 3 and argv[1] == '-c' and argv[3] == 'smm_local.cli'
                 and "runpy.run_module(sys.argv.pop(1), run_name='__main__')" in argv[2])
    if not (module or bootstrap) or '--db' not in argv or 'serve' not in argv:
        return False
    index = argv.index('--db') + 1
    return index < len(argv) and Path(argv[index]).resolve() == Path(db).resolve()


def owned_service(db):
    import psutil
    from document_formats_platform import process_identity
    matches = {}
    for process in psutil.process_iter():
        try:
            if service_command(process.cmdline(), db):
                matches[process.pid] = process_identity(process)
        except (psutil.NoSuchProcess, psutil.ZombieProcess, psutil.AccessDenied):
            continue
    roots = []
    for pid, stamp in matches.items():
        try:
            if psutil.Process(pid).ppid() not in matches:
                roots.append(stamp)
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
    assert len(roots) == 1, f'expected one exact-archive service tree, observed {len(roots)} roots'
    return roots[0]


def calibrate(db):
    base = ['python', '-m', 'smm_local.cli', '--db', str(db), 'serve']
    bootstrap = ['python', '-c', "import runpy,sys;runpy.run_module(sys.argv.pop(1), run_name='__main__')", 'smm_local.cli', '--db', str(db), 'serve']
    assert service_command(base, db) and service_command(bootstrap, db)
    for command in (['python', '-m', 'another.cli', *base[3:]],
                    [*base[:4], str(Path(db).with_name('other.sqlite3')), 'serve'],
                    [*base[:-1], 'search'],
                    ['python', '-c', 'print(1)', *bootstrap[3:]]):
        assert not service_command(command, db), command
