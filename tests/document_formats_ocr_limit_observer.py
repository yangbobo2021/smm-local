"""Record actual Tesseract commands; optionally suspend the real image child."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def install():
    if '--task-token' not in sys.orig_argv or not (value := os.environ.get('SMM_008_OCR_LIMIT_CONTROL')): return
    import psutil
    root = Path(value);token = sys.orig_argv[sys.orig_argv.index('--task-token') + 1]
    original_popen = subprocess.Popen;original_run = subprocess.run;children = []
    def image_call(argv):
        return (isinstance(argv, (list, tuple)) and len(argv) > 2
            and Path(argv[0]).resolve() == Path(os.environ['SMM_008_OCR_EXECUTABLE']).resolve()
            and re.fullmatch(r'ocr-page-\d+-region-\d+\.png', Path(argv[1]).name))
    class Popen(original_popen):
        def __init__(self, args, *positional, **kwargs):
            super().__init__(args, *positional, **kwargs)
            if image_call(args):
                process = psutil.Process(self.pid)
                row = {'pid': self.pid, 'created': process.create_time(), 'argv': process.cmdline(),
                    'exe': process.exe(), 'parent_pid': process.ppid(), 'cwd': process.cwd(),
                    'at': time.monotonic(), 'page': int(re.search(r'page-(\d+)', Path(args[1]).name)[1]),
                    'image_sha256': hashlib.sha256(Path(args[1]).read_bytes()).hexdigest(), 'token': token}
                assert row['parent_pid'] == os.getpid() and Path(row['exe']).resolve() == Path(args[0]).resolve()
                if (root / 'stop-real-ocr').exists():
                    process.suspend()
                    deadline = time.monotonic() + 1
                    while process.status() != psutil.STATUS_STOPPED:
                        assert time.monotonic() < deadline;time.sleep(.005)
                    row.update(stopped_at=time.monotonic(), stopped_status=process.status())
                self._ocr_observation = row;children.append(self)
                (root / (token + '-started-' + str(len(children)) + '.json')).write_text(json.dumps(row), encoding='utf-8')
    subprocess.Popen = Popen
    def run(*args, **kwargs):
        argv = args[0] if args else kwargs.get('args')
        if not image_call(argv): return original_run(*args, **kwargs)
        started = time.monotonic();before = len(children);outcome = {}
        frame=sys._getframe(1)
        while frame is not None:
            if frame.f_code.co_name=='page_events' and Path(frame.f_code.co_filename).parts[-2:]==('document_formats','ocr.py'):
                values=frame.f_locals;outer=frame.f_back
                outcome['page_budget']={'started':values['started'],'deadline':values['deadline'],
                    'prepared_image_supplied':values['prepared_image'] is not None,
                    'prepared_image_reused':values['prepared_image'] is not None and values['image'] is values['prepared_image'],
                    'outer_deadline':outer.f_locals.get('ocr_deadline') if outer is not None else None}
                break
            frame=frame.f_back
        frame=outer=values=None  # Do not retain caller frames or page bitmaps.
        try:
            result = original_run(*args, **kwargs)
            body = result.stdout or b''
            name = token + '-' + str(before) + '.tsv'
            (root / name).write_bytes(body)
            outcome.update(returncode=result.returncode, stdout_file=name,
                stdout_bytes=len(body), stdout_sha256=hashlib.sha256(body).hexdigest())
            return result
        except BaseException as error:
            outcome.update(error=type(error).__name__);raise
        finally:
            assert len(children) == before + 1
            child = children[-1];outcome.update(token=token, started_at=started, finished_at=time.monotonic(),
                timeout=kwargs.get('timeout'), child=child._ocr_observation, actual_returncode=child.returncode)
            with (root / (token + '.jsonl')).open('a', encoding='utf-8') as log: log.write(json.dumps(outcome) + '\n')
    subprocess.run = run
