"""Installed-service lifecycle observation; never edits product task state."""
import json
import sys
import time


def verify_timezones(*, root, env, run, py, cli, source, wait):
    """Change the actual child's timezone, restoring the isolated CI host."""
    import os
    previous = env.get('TZ')
    windows = os.name == 'nt'
    if windows:
        assert os.environ.get('GITHUB_ACTIONS') == 'true', 'Windows timezone changes require an isolated CI host'
        original = run('timezone-original', ['tzutil', '/g']).decode('utf-8').strip()
        zones = ['UTC', 'China Standard Time']
    else:
        original = None
        zones = ['UTC', 'Asia/Shanghai']
    observations = []
    try:
        for i, zone in enumerate(zones):
            cli('stop-on-demand')
            if windows:
                run('timezone-set-' + str(i), ['tzutil', '/s', zone])
                assert run('timezone-get-' + str(i), ['tzutil', '/g']).decode('utf-8').strip() == zone
            else:
                env['TZ'] = zone
            state = py('timezone-child-' + str(i), 'import time,json;print(json.dumps({"local_hour":time.localtime(1704124800).tm_hour,"timezone":time.tzname}))')
            observations.append({'zone': zone, 'child': state})
            wait(cli('feishu', 'organize', '--source-id', source['id']), True)
            for query, date in [('beforemidnightprobe','2024-01-01'),('aftermidnightprobe','2024-01-02')]:
                hits = cli('feishu','search',query,'--local')['results']
                assert len(hits) == 1 and hits[0]['date'] == date
        assert [v['child']['local_hour'] for v in observations] == [16, 0]
    finally:
        try:
            cli('stop-on-demand')
        finally:
            if windows:
                run('timezone-restore', ['tzutil','/s',original])
                assert run('timezone-restored', ['tzutil','/g']).decode('utf-8').strip() == original
            elif previous is None:
                env.pop('TZ',None)
            else:
                env['TZ'] = previous
    (root / 'timezones.json').write_text(json.dumps({'status':'passed','observations':observations},indent=2),encoding='utf-8')
    return ['actual_child_timezone_variation']


def verify(*, repo, root, profile, db, cli, py, refs, expected, wait):
    import psutil
    # Helpers belong only to the orchestrator, never the installed child path.
    sys.path.insert(0, str(repo / 'tests'))
    from document_formats_platform import process_identity, process_tree, matching_process
    from document_formats_exit_observer import waiting_for_owned_exit

    def until(predicate, seconds=30):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            result = predicate()
            if result:
                return result
            time.sleep(.05)
        raise AssertionError('installed lifecycle condition timed out')

    def control(**value):
        target = profile / 'fixture-control.json'
        temporary = target.with_suffix('.next')
        temporary.write_text(json.dumps(value), encoding='utf-8')
        temporary.replace(target)

    def service():
        matches = {}
        for process in psutil.process_iter():
            try:
                argv = process.cmdline()
                if (argv[1:3] == ['-m', 'smm_local.cli'] and '--db' in argv
                        and argv[argv.index('--db') + 1] == str(db) and 'serve' in argv):
                    matches[process.pid] = process_identity(process)
            except (psutil.NoSuchProcess, psutil.ZombieProcess, psutil.AccessDenied):
                continue
        # Windows may retain a venv redirector and its Python child. Both must
        # be members of the same uniquely identified, exact-archive task tree.
        roots = [stamp for pid, stamp in matches.items()
                 if psutil.Process(pid).ppid() not in matches]
        assert len(roots) == 1, 'service root must be unique for our isolated archive'
        return roots[0]

    def ensure(label):
        return py(label, 'import sys,json;from smm_local.core import Archive;from smm_local.service import ensure_service;print(json.dumps(ensure_service(Archive(sys.argv[1]),sync_on_start=False)))', str(db))

    def barrier():
        path = profile / 'barrier.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None

    def committed(task_id):
        code='''import sys,json
from smm_local.core import Archive
d=Archive(sys.argv[1])
with d.connect() as c:
 t=dict(c.execute("SELECT * FROM feishu_knowledge_tasks WHERE id=?",(sys.argv[2],)).fetchone())
 n=c.execute("SELECT count(*) FROM feishu_capture_pages WHERE task=?",(sys.argv[2],)).fetchone()[0]
 b=dict(c.execute("SELECT * FROM feishu_capture_budget WHERE task=?",(sys.argv[2],)).fetchone())
print(json.dumps({"task":t,"raw_pages":n,"budget":b}))'''
        value = py('checkpoint-' + task_id,code,str(db),task_id)
        assert value['task']['status'] == 'running' and value['raw_pages'] >= 2, value
        assert value['budget']['resources']==3, value
        return value

    control(hold_blocks=True)
    task = cli('feishu', 'materials', 'refresh')
    held = until(barrier)
    before = committed(task['id'])
    original = service()
    owned = process_tree(original)
    assert held['pid'] in {p['pid'] for p in owned}, 'barrier must belong to the service tree'
    # Model abrupt service loss. SIGTERM is a graceful ASGI shutdown: killing
    # its CLI simultaneously can legitimately finish as an upstream failure
    # before lifespan teardown. Kill only the enrolled service images first,
    # observe them gone, then reap their enrolled fixture descendants.
    services = [p for p in owned if p['argv'][1:3] == ['-m', 'smm_local.cli']
                and '--db' in p['argv'] and p['argv'][p['argv'].index('--db') + 1] == str(db)
                and 'serve' in p['argv']]
    assert services
    for stamp in services:
        current = matching_process(stamp)
        if current is not None:
            current.kill()
    until(lambda: not any(waiting_for_owned_exit(p) for p in services), seconds=30)
    for stamp in owned:
        if stamp in services:
            continue
        current = matching_process(stamp)
        if current is not None:
            current.terminate()
    until(lambda: not any(waiting_for_owned_exit(p) for p in owned), seconds=30)
    control()
    ensure('ensure-after-active-interruption')
    resumed = wait(task, True)
    budget_after=py('budget-after-resume','import sys,json;from smm_local.core import Archive;d=Archive(sys.argv[1]);\nwith d.connect() as c:\n b=dict(c.execute("SELECT * FROM feishu_capture_budget WHERE task=?",(sys.argv[2],)).fetchone());n=c.execute("SELECT count(*) FROM feishu_capture_done WHERE task=?",(sys.argv[2],)).fetchone()[0]\nprint(json.dumps({"budget":b,"completed_resources":n}))',str(db),task['id'])
    assert budget_after['budget']['resources']==budget_after['completed_resources']==3
    replacement = service()
    assert (original['pid'], original['created']) != (replacement['pid'], replacement['created'])
    for kind, ref in refs.items():
        assert cli('feishu', 'read', '--reference', ref)['text'].startswith(expected[kind][1])

    (profile / 'barrier.json').unlink()
    control(hold_blocks=True)
    stopped_task = cli('feishu', 'materials', 'refresh')
    held_again = until(barrier)
    before_stop = committed(stopped_task['id'])
    child = process_identity(psutil.Process(held_again['pid']))
    stopped_at = time.monotonic()
    assert cli('feishu', 'stop', stopped_task['id'])['status'] == 'stopped'
    # Observe the actual owned CLI child exit, not only a task status flag.
    # Keep its response barrier blocked: only product cancellation may stop it.
    until(lambda: not waiting_for_owned_exit(child), seconds=59)
    assert time.monotonic() - stopped_at < 60
    control()
    for kind, ref in refs.items():
        assert cli('feishu', 'read', '--reference', ref)['text'].startswith(expected[kind][1])
    cli('stop-on-demand')
    count_before = len(cli('feishu', 'status')['knowledge']['tasks'])
    ensure('ensure-after-explicit-stop')
    time.sleep(.4)
    after = cli('feishu', 'status')['knowledge']['tasks']
    assert len(after) == count_before
    assert next(t for t in after if t['id'] == stopped_task['id'])['status'] == 'stopped'
    result = {'status': 'passed', 'scope': 'material task actual service interruption and explicit stop',
              'before': before, 'original': original, 'owned_members': owned,
              'replacement': replacement, 'resumed': resumed, 'budget_after_resume':budget_after,'before_stop': before_stop,
              'stopped_task_id': stopped_task['id'], 'after_tasks': after}
    (root / 'lifecycle.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return ['active_material_restart', 'active_material_stop', 'no_stopped_task_revival']
