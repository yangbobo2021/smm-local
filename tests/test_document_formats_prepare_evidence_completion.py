"""Actual pre-business failures keep raw diagnostics through canonical recovery."""
import hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
import psutil,pytest
from test_document_formats_evidence import E,preserve_control,ROOT


@pytest.mark.parametrize('runner',['document_formats_source_suite.py','document_formats_installed_protocols.py'])
def test_real_preparation_failure_stderr_context_and_bytes_survive_recovery(tmp_path,runner):
    source=tmp_path/'originals';source.mkdir()
    missing=tmp_path/'deliberately-missing-config.json';output=tmp_path/'not-started'
    argv=[sys.executable,'-I','-X','utf8',str(ROOT/'scripts/acceptance'/runner),'--target-config',str(missing),'--output',str(output)]
    child=subprocess.Popen(argv,cwd=tmp_path,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:created=psutil.Process(child.pid).create_time()
    except psutil.NoSuchProcess:created=None
    stdout,stderr=child.communicate(timeout=30)
    assert child.returncode!=0 and b'FileNotFoundError' in stderr and missing.name.encode() in stderr
    assert stdout==b'' and not list(output.rglob('recovered-verified.json'))
    if created is not None:
        try:assert psutil.Process(child.pid).create_time()!=created
        except psutil.NoSuchProcess:pass
    (source/'actual.stdout').write_bytes(stdout);(source/'actual.stderr').write_bytes(stderr)
    (source/'context.json').write_text(json.dumps({'argv':argv,'pid':child.pid,'created':created,'exit_code':child.returncode,'runner_sha256':hashlib.sha256((ROOT/'scripts/acceptance'/runner).read_bytes()).hexdigest(),'cwd':str(tmp_path),'phase':'real prepare-before-business failure'},ensure_ascii=False),encoding='utf-8')
    (source/'cleanup.json').write_text(json.dumps({'status':'verified','checks':[{'name':'owned-preparation-child','before':{'pid':child.pid},'after':{'exited':child.poll() is not None},'passed':child.poll() is not None}]}),encoding='utf-8')
    original={p.name:p.read_bytes() for p in source.iterdir()}
    # Synthetic task-only evidence keys; never the actual CI custody private key.
    keys=tmp_path/'synthetic-keys';E.keygen(keys)
    context={'run_id':7315,'job_key':runner,'commit':'a'*40,'artifact_name':'synthetic-preparation-failure'}
    envelope=tmp_path/'actual.smm-evidence';E.pack(source,keys/'public.pem',context,envelope)
    archive=tmp_path/'synthetic-artifact.zip'
    with zipfile.ZipFile(archive,'w') as z:z.write(envelope,envelope.name)
    copies=[]
    for number in (1,2):
        copied=tmp_path/('download-'+str(number)+'.zip');copied.write_bytes(archive.read_bytes());copies.append(copied)
        assert copied.read_bytes()==archive.read_bytes()
    metadata={'id':715,'workflow_run':{'id':context['run_id'],'head_sha':context['commit']},'name':context['artifact_name'],'digest':'sha256:'+E.sha(archive),'size_in_bytes':archive.stat().st_size,'expired':False}
    destination=tmp_path/'verified';receipt=E.verify(copies[0],metadata,keys/'private.pem',context,destination,'cleanup.json')
    assert receipt['status']=='recovered_verified'
    for name,raw in original.items():assert (destination/name).read_bytes()==raw and (source/name).read_bytes()==raw
    preserve_control('real-preparation-failure-'+runner,[source,archive,*copies,envelope],{'actual_context':json.loads((source/'context.json').read_bytes()),'metadata':metadata,'context':context,'verified':receipt,'originals':{n:{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} for n,raw in original.items()}},destination)
