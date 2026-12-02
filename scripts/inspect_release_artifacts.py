"""Verify release wheel/Skill contents against this checkout without importing it."""
import argparse,base64,csv,email,hashlib,io,json,tomllib,zipfile
from pathlib import Path,PurePosixPath
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checkout',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();root=a.checkout.resolve()
version=tomllib.loads((root/'pyproject.toml').read_text(encoding='utf-8'))['project']['version'];report={'version':version,'wheels':{},'skills':{}}
def sha(b):return hashlib.sha256(b).hexdigest()
def source_files(directory):
 return {f.relative_to(directory).as_posix():f.read_bytes() for f in directory.rglob('*.py') if '__pycache__' not in f.parts}
shared=('core.py','archive_codec.py','archive_access.py','support.py','archive_protocol.py','references.py','documents.py','managed_documents.py','managed_document_uploads.py','document_protocol.py','document_results.py','document_snapshots.py','document_transfers.py','document_processing.py','document_supervisor.py','document_windows.py','document_worker.py')
for package in ['smm_local','smm_hub']:
 wheel=root/'dist/packages'/f'{package}-{version}-py3-none-any.whl'
 expected={package+'/'+n:b for n,b in source_files(root/'src'/package).items()}
 for f in (root/'src'/package/'static').glob('*'):
  if f.is_file() and (package=='smm_local' or f.suffix=='.html'):expected[package+'/static/'+f.name]=f.read_bytes()
 if package=='smm_hub':
  shim=expected.pop('smm_hub/_archive.py').decode().replace('from smm_local.','from .').replace('\r\n','\n').encode()
  expected['smm_hub/_archive/__init__.py']=shim
  for n in shared:expected['smm_hub/_archive/'+n]=(root/'src/smm_local'/n).read_bytes()
  for n in ['document_formats','importers']:
   expected.update({'smm_hub/_archive/'+n+'/'+k:v for k,v in source_files(root/'src/smm_local'/n).items()})
 with zipfile.ZipFile(wheel) as z:
  assert z.testzip() is None
  assert len(z.namelist())==len(set(z.namelist()))
  assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in z.namelist())
  actual={n:z.read(n) for n in z.namelist() if n.startswith(package+'/')}
  assert actual.keys()==expected.keys(),(actual.keys()-expected.keys(),expected.keys()-actual.keys())
  assert all(actual[n]==b for n,b in expected.items())
  metadata_name=f'{package}-{version}.dist-info/METADATA';meta=email.message_from_bytes(z.read(metadata_name));assert meta['Version']==version and meta['Name'].replace('-','_')==package and meta['Requires-Python']=='>=3.11'
  metadata_source=root/('pyproject.toml' if package=='smm_local' else 'packaging/hub/pyproject.toml')
  project=tomllib.loads(metadata_source.read_text(encoding='utf-8'))['project']
  assert meta['Summary']==project['description'] and meta.get_payload().strip()==project['readme']['text'].strip()
  norm=lambda s:''.join(s.split()).replace("'",'"').lower()
  dependencies=project['dependencies']+[dep+'; extra == "'+extra+'"' for extra,deps in project['optional-dependencies'].items() for dep in deps]
  assert sorted(map(norm,meta.get_all('Requires-Dist',[])))==sorted(map(norm,dependencies))
  assert 'documents' in meta.get_all('Provides-Extra',[])
  for name,digest,size in csv.reader(io.StringIO(z.read(f'{package}-{version}.dist-info/RECORD').decode())):
   if digest:
    payload=z.read(name);assert int(size)==len(payload)
    assert digest=='sha256='+base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip('=')
  report['wheels'][package]={'file':wheel.name,'sha256':sha(wheel.read_bytes()),'bytes':wheel.stat().st_size,'source_members':{n:sha(b) for n,b in sorted(actual.items())},'metadata_sha256':sha(z.read(metadata_name)),'record_verified':True}
for skill in ['smm-search','smm-source-adapter']:
 path=root/'dist'/f'{skill}-{version}.zip';directory=root/'skills'/skill
 expected={skill+'/'+f.relative_to(directory).as_posix():f.read_bytes() for f in directory.rglob('*') if f.is_file() and not f.is_symlink() and '__pycache__' not in f.parts and f.suffix!='.pyc'}
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  assert set(z.namelist())==expected.keys()
  assert all(z.read(n)==b for n,b in expected.items())
  if skill=='smm-search':assert f'PACKAGE = "smm-local=={version}"' in z.read(skill+'/scripts/first_use.py').decode()
 report['skills'][skill]={'file':path.name,'sha256':sha(path.read_bytes()),'bytes':path.stat().st_size,'members':{n:sha(b) for n,b in sorted(expected.items())}}
report['status']='passed';a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('Release contents match checkout:',{k:len(v['source_members']) for k,v in report['wheels'].items()})
