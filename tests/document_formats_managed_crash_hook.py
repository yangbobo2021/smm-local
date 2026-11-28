"""Task-only gates around real creator upload domain acceptance."""
import json
import os
from pathlib import Path
import time


def install():
    folder=os.environ.get('SMM_008_MANAGED_CRASH_GATE')
    if not folder:return
    from smm_local.managed_document_uploads import ManagedDocumentUploads
    gate=Path(folder);install_raw=ManagedDocumentUploads._install_raw;commit=ManagedDocumentUploads.commit
    def checkpoint(self,binding,phase,receipt=None):
        armed=gate/'armed.json'
        if not armed.exists():return
        target=json.loads(armed.read_bytes())
        if target!={'sha256':binding['sha256'],'phase':phase}:return
        import psutil
        process=psutil.Process()
        value={'phase':phase,'binding':binding,'receipt':receipt,'pid':process.pid,
            'created':process.create_time(),'argv':process.cmdline(),'monotonic':time.monotonic()}
        pending=gate/'checkpoint.pending';pending.write_text(json.dumps(value),encoding='utf-8');pending.replace(gate/'checkpoint.json')
        deadline=time.monotonic()+30
        while not (gate/'release').exists():
            if time.monotonic()>=deadline:raise RuntimeError('managed crash checkpoint deadline')
            time.sleep(.01)
    def installing(self,binding,raw,fingerprint):
        checkpoint(self,binding,'before-domain')
        result=install_raw(self,binding,raw,fingerprint)
        checkpoint(self,binding,'after-domain',result)
        return result
    def committing(self,uid,body):
        result=commit(self,uid,body)
        checkpoint(self,self.transfers.binding(uid),'after-accept',result)
        return result
    ManagedDocumentUploads._install_raw=installing;ManagedDocumentUploads.commit=committing
