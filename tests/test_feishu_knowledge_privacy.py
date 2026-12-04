"""Actual loopback Hub: positive uploads and local-only knowledge negatives."""
import asyncio
import base64
import json
import os
from pathlib import Path
import socket
import threading
import time
from types import SimpleNamespace

import uvicorn
from smm_local.core import Archive
from smm_local import federation
from smm_local.document_sync import DocumentSync
from smm_local.documents import Documents
from smm_local.feishu_knowledge import Knowledge
from smm_local.feishu_knowledge_jobs import KnowledgeJobs
from smm_hub.hub import create_hub
from smm_hub.projects import HubProjects
from feishu_knowledge_fixture import KnowledgeRig
from test_005_contracts import add_local


def test_real_hub_excludes_days_materials_and_derivatives(tmp_path):
    local=Archive(tmp_path/'local'/'archive.sqlite3');remote=Archive(tmp_path/'hub'/'archive.sqlite3')
    rig=KnowledgeRig(local,tmp_path/'profile');rig.configure();source=rig.choose('group-a')[0];rig.sync(full=True)
    k=Knowledge(local,rig.manager)
    def controls():
        with local.connect() as con:return k.controls(con,k.source(con,source['id']))
    k.start('organize',source['id'],**controls());KnowledgeJobs(local,rig.manager).run_pending(once=True)
    k.set_policy(source['id'],True,**controls());k.start('materials',source['id'],**controls());KnowledgeJobs(local,rig.manager).run_pending(once=True)
    assert all(t['status']=='complete' for t in k.materials()['tasks'])
    for query,kind,text in [('docxcellunique','docx','表内原文 docxcellunique'),
                            ('sheetendunique','sheets','末页末列 sheetendunique\n第二行'),
                            ('bitableendunique','bitable','多维表末页 bitableendunique')]:
        hit=k.search(query,local=True)['results'];assert len(hit)==1 and hit[0]['type']==kind
        assert k.read(hit[0]['reference'])['text'].startswith(text)
    rig.forbid=True
    histories=tmp_path/'history';histories.mkdir();empty=tmp_path/'empty';empty.mkdir()
    local.set_settings(codex_root=str(histories),claude_root=str(empty),sync_paused=False)
    ordinary=add_local(SimpleNamespace(local=local,histories=histories),'ordinary-010','Ordinary','ordinary_upload_positive_010')
    path=tmp_path/'normal.txt';path.write_text('ordinary_document_positive_010',encoding='utf-8')
    docs=Documents(local);entry=docs.add(str(path),project_ids=[ordinary['project_id']]);docs.refresh(entry['id'])
    token='isolated-hub-010-'+('a'*40);token_file=tmp_path/'hub-token';token_file.write_text(token)
    observed=[]
    app=create_hub(remote,token)
    async def tapped(scope,receive,send):
        chunks=[]
        async def incoming():
            event=await receive()
            if event['type']=='http.request':chunks.append(event.get('body',b''))
            return event
        try:await app(scope,incoming,send)
        finally:
            if scope['type']=='http':observed.append({'path':scope['path'],'body':b''.join(chunks).decode('utf-8')})
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(128)
    port=listener.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(tapped,log_level='error',lifespan='on'))
    thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
    deadline=time.monotonic()+10
    while not server.started and thread.is_alive() and time.monotonic()<deadline:time.sleep(.01)
    assert server.started,'isolated Hub did not start'
    try:
        federation.configure_hub(local,f'http://127.0.0.1:{port}','synthetic-010',str(token_file))
        federation.choose_upload(local,'all',[]);federation.push_pending(local)
        transfer=DocumentSync(local)
        cache_source=docs.add(str(local.db_path.parent),project_ids=[rig.manager.project()['id']])
        docs.refresh(cache_source['id'])
        with local.connect() as con:
            assert [r[0] for r in con.execute('SELECT text FROM documents WHERE text IS NOT NULL')]==['ordinary_document_positive_010']
        for project in transfer.status()['projects']:
            transfer.choose(project['project_key'],True,project['hub_id'],project['generation'])
        transfer.sync()
        with remote.connect() as con:
            assert [r[0] for r in con.execute('SELECT text FROM messages')]==['ordinary_upload_positive_010']
            assert [r[0] for r in con.execute('SELECT text FROM documents WHERE text IS NOT NULL')]==['ordinary_document_positive_010']
        # Exercise the new compact format in this same real HTTP federation.
        # Keep all logical non-format data and ordinary upload progress intact.
        from smm_local.feishu_storage import Storage,logical_hashes
        from smm_local.feishu_storage_jobs import StorageJobs
        with local.connect() as con:before_maintenance=logical_hashes(con)
        jobs=StorageJobs(local)
        task=jobs.start(Storage(local).preview()['preview_token']);jobs.run_pending(once=True)
        complete=jobs.storage.task(task['id']);assert complete['status']=='succeeded',json.dumps(complete,ensure_ascii=False)
        with local.connect() as con:assert logical_hashes(con)==before_maintenance
        federation.push_pending(local);transfer.sync()
        assert local.read(ordinary['id'])['messages'][0]['text']=='ordinary_upload_positive_010'
        assert federation.search_archive(local,'ordinary_upload_positive_010')['results']
        # The Hub's direct relation is the common scope authority while online.
        projects=HubProjects(remote);available=projects.list()
        roots={p['source_key']:p['id'] for p in available if p['source']=='device'}
        a=roots[federation._remote_project_key(local,ordinary['project_id'])]
        f=roots[federation._remote_project_key(local,rig.manager.project()['id'])]
        assert k.search('docxcellunique',project_id=ordinary['project_id'])['results']==[]
        projects.link(a,f)
        assert k.search('docxcellunique',project_id=ordinary['project_id'])['results'][0]['type']=='docx'
        projects.link(a,f,linked=False)
        assert k.search('docxcellunique',project_id=ordinary['project_id'])['results']==[]
        local.link_projects(ordinary['project_id'],rig.manager.project()['id'])
        assert k.search('docxcellunique',project_id=ordinary['project_id'],local=True)['results'][0]['type']=='docx'
        # Freeze actual stored outputs and independent source anchors, not only
        # the values a hypothetical uploader is expected to enumerate.
        forbidden={'oakrootunique','mapleoldunique','回复雪松','docxcellunique','sheetendunique','bitableendunique','documentOne','spreadsheetOne','baseOne',
                   'fixture-user','fixture-app','group-a','cloud-links','root-a','reply-a1'}
        with local.connect() as con:
            forbidden.update(str(r[0]) for r in con.execute('SELECT id FROM feishu_days'))
            forbidden.update(r[0] for r in con.execute("SELECT text FROM messages WHERE conversation_id IN (SELECT conversation_id FROM feishu_sources)") if r[0])
            for row in con.execute('SELECT payload FROM feishu_days'):
                forbidden.add(row[0])
            forbidden.update(str(r[0]) for r in con.execute('SELECT id FROM feishu_resources'))
            forbidden.update(str(r[0]) for r in con.execute('SELECT id FROM feishu_sources'))
            for row in con.execute('SELECT payload FROM feishu_resources WHERE payload IS NOT NULL'):
                body=json.loads(row[0]);forbidden.update([body['title'],body['text']])
            forbidden.update(r[0] for r in con.execute('SELECT key FROM archive_text_versions'))
        forbidden.update({'SMMC1','SMMJ1','SMMR1',task['id'],complete['token_hash']})
        for query in ('docxcellunique','sheetendunique','bitableendunique','oakrootunique','mapleoldunique'):
            for hit in k.search(query,local=True)['results']:
                forbidden.add(hit['reference'])
                forbidden.update(msg['reference'] for msg in hit.get('matched_messages',[]))
                body=k.read(hit['reference'])
                forbidden.update(msg['reference'] for msg in body.get('messages',[]))
        def inspect(text):
            for value in forbidden:
                assert value not in text,('private knowledge leaked',value[:40])
            try:value=json.loads(text)
            except (ValueError,TypeError):return
            def walk(item):
                if isinstance(item,dict):
                    for child in item.values():walk(child)
                elif isinstance(item,list):
                    for child in item:walk(child)
                elif isinstance(item,str):
                    for secret in forbidden:assert secret not in item
                    try:decoded=base64.b64decode(item,validate=True).decode('utf-8')
                    except (ValueError,UnicodeError):return
                    for secret in forbidden:assert secret not in decoded
            walk(value)
        for event in observed:inspect(event['body'])
        with remote.connect() as con:dump='\n'.join(con.iterdump())
        inspect(dump)
        assert any(e['path']=='/v1/upload' for e in observed)
        assert any(e['path'].startswith('/v1/documents/') for e in observed)
        server.should_exit=True;thread.join(10);assert not thread.is_alive()
        offline=k.search('docxcellunique',project_id=ordinary['project_id'])
        assert offline['results']==[] and offline['fallback_reason']
        assert k.search('docxcellunique',project_id=ordinary['project_id'],local=True)['results'][0]['type']=='docx'
        output=Path(os.environ.get('ACCEPTANCE_EVIDENCE_DIR',tmp_path/'evidence'));output.mkdir(exist_ok=True,parents=True)
        (output/'hub-requests.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2),encoding='utf-8')
        (output/'hub-data.sql').write_text(dump,encoding='utf-8')
        (output/'forbidden.json').write_text(json.dumps(sorted(forbidden),ensure_ascii=False),encoding='utf-8')
    finally:
        server.should_exit=True;thread.join(10)
        assert not thread.is_alive(),'owned Hub server did not stop'
        listener.close()
