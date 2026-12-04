"""Bounded, non-forced detach of the marked macOS acceptance volume."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mount',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--acceptance',choices=['011','012'],default='011',help='owned marker identity; defaults to the existing 011 behavior')
    p.add_argument('--ci-system-diagnostics',action='store_true',help='record read-only system handle diagnostics on an isolated CI runner')
    a=p.parse_args();assert sys.platform=='darwin'
    if a.ci_system_diagnostics:
        import os
        assert os.environ.get('GITHUB_ACTIONS')=='true'
    out=a.output;out.mkdir(parents=True,exist_ok=False);mount=a.mount.resolve()
    if not mount.is_mount():
        (out/'result.json').write_text(json.dumps({'status':'already_absent','mount':str(mount)}));return
    marker=json.loads((mount/('.smm'+a.acceptance+'-volume.json')).read_text(encoding='utf-8'))
    assert marker.get('purpose')==a.acceptance+' isolated bounded-volume acceptance'
    deadline=time.monotonic()+30;attempts=[]
    while True:
        result=subprocess.run(['hdiutil','detach',str(mount)],capture_output=True,timeout=15)
        name=str(len(attempts)+1).zfill(2)
        (out/(name+'.stdout')).write_bytes(result.stdout);(out/(name+'.stderr')).write_bytes(result.stderr)
        attempts.append({'attempt':len(attempts)+1,'exit_code':result.returncode})
        (out/'attempts.json').write_text(json.dumps(attempts,indent=2))
        if result.returncode==0:
            assert not mount.is_mount()
            (out/'result.json').write_text(json.dumps({'status':'detached','forced':False,'attempts':len(attempts)}));return
        if time.monotonic()>=deadline:break
        time.sleep(.5)
    if a.ci_system_diagnostics:
        for label,command in [('disk-info',['diskutil','info','-plist',str(mount)]),('image-info',['hdiutil','info','-plist']),('system-handles',['sudo','-n','/usr/sbin/lsof','-nP','+D',str(mount)])]:
            try:observed=subprocess.run(command,capture_output=True,timeout=10)
            except subprocess.TimeoutExpired as exc:
                (out/(label+'.stdout')).write_bytes(exc.stdout or b'');(out/(label+'.stderr')).write_bytes(exc.stderr or b'');continue
            (out/(label+'.stdout')).write_bytes(observed.stdout);(out/(label+'.stderr')).write_bytes(observed.stderr)
            (out/(label+'.json')).write_text(json.dumps({'exit_code':observed.returncode}))
    handles=subprocess.run(['/usr/sbin/lsof','-nP','+D',str(mount)],capture_output=True,timeout=10)
    (out/'remaining-handles.stdout').write_bytes(handles.stdout);(out/'remaining-handles.stderr').write_bytes(handles.stderr)
    raise RuntimeError('Owned test volume still busy after bounded non-forced detach; inspect original receipts')


if __name__=='__main__':main()
