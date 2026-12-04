"""Bounded, non-forced detach of the marked macOS acceptance volume."""
import argparse
import json
import plistlib
import re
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
    # 012 may unmount the filesystem before the image can be ejected. Its
    # vanished mountpoint is then unsuitable for a second detach request.
    # Identify the image while mounted and revalidate ownership every turn.
    def images():
        info=subprocess.run(['hdiutil','info','-plist'],capture_output=True,timeout=10)
        assert info.returncode==0
        return plistlib.loads(info.stdout).get('images',[])
    image_path=None;device=None
    if a.acceptance=='012':
        owned=[image for image in images() if any(e.get('mount-point')==str(mount) for e in image.get('system-entities',[]))]
        assert len(owned)==1,'test image ownership is ambiguous'
        image_path=owned[0]['image-path']
        devices=[e['dev-entry'] for e in owned[0]['system-entities'] if re.fullmatch(r'/dev/disk[0-9]+',e.get('dev-entry',''))]
        assert len(devices)==1;device=devices[0]
        (out/'owned-image.json').write_text(json.dumps({'image':image_path,'device':device,'mount':str(mount)}))
    deadline=time.monotonic()+30;attempts=[]
    while True:
        if image_path is not None:
            current=[image for image in images() if image.get('image-path')==image_path]
            if not current:
                assert not mount.is_mount()
                (out/'result.json').write_text(json.dumps({'status':'detached','forced':False,'attempts':len(attempts),'image_absent':True}));return
            assert len(current)==1 and any(e.get('dev-entry')==device for e in current[0].get('system-entities',[])),'test image device identity changed'
        result=subprocess.run(['hdiutil','detach',device or str(mount)],capture_output=True,timeout=15)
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
