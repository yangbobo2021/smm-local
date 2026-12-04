"""Actual byte/grid/block boundaries plus durable independent-resource counts."""
import json
import pytest
from smm_local.feishu_cloud import Capture, RESOURCE_BYTES, ROUND_BYTES
from smm_local.feishu_cli import FeishuError
from test_feishu_cloud_documents import cloud, controls, refresh


def size(value):return len(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())


def test_actual_raw_byte_boundary_and_round_carry():
    assert RESOURCE_BYTES==32*1024*1024 and ROUND_BYTES==256*1024*1024
    payload={'s':'x'*(RESOURCE_BYTES-8)}
    assert size(payload)==RESOURCE_BYTES
    class Client:
        def call(self,args):return payload
    committed=[]
    capture=Capture(Client(),round_bytes=ROUND_BYTES-RESOURCE_BYTES,checkpoint=lambda state:committed.append((state['raw_bytes'],state['round_bytes'])))
    capture.response(['synthetic-read'],'synthetic',None)
    assert committed==[(RESOURCE_BYTES,ROUND_BYTES)]
    assert capture.raw_bytes==RESOURCE_BYTES and capture.round_bytes==ROUND_BYTES
    payload={'s':'x'*(RESOURCE_BYTES-7)}
    with pytest.raises(FeishuError) as error:Capture(Client()).response(['synthetic-read'],'synthetic',None)
    assert error.value.code=='budget'
    payload={'s':''}
    with pytest.raises(FeishuError) as error:Capture(Client(),round_bytes=ROUND_BYTES).response(['synthetic-read'],'synthetic',None)
    assert error.value.code=='budget' and len(committed)==1


def test_normalized_result_exact_limit_and_one_byte_over(monkeypatch):
    monkeypatch.setattr('smm_local.feishu_cloud.utcnow',lambda:'2024-01-01T00:00:00+00:00')
    capture=Capture(None);empty=capture.finish('',1,1)
    padding='x'*(RESOURCE_BYTES-size(empty))
    result=capture.finish(padding,1,1)
    assert size(result)==RESOURCE_BYTES
    with pytest.raises(FeishuError) as error:capture.finish(padding+'x',1,1)
    assert error.value.code=='budget'


def test_sheets_million_grid_cells_and_one_column_over(cloud):
    first=cloud.cloud['sheets'][0];cloud.cloud['sheets']=[first]
    first['grid_properties']={'row_count':1000,'column_count':1000}
    capture=Capture(cloud.manager._client());result=capture.sheets('spreadsheetOne')
    assert capture.values==1_000_000 and (result['tables'][0]['rows'],result['tables'][0]['columns'])==(1000,1000)
    assert len(capture.raw_digests)==103  # two metadata, one layout, 50 value/formula pairs.
    first['grid_properties']['column_count']=1001
    before=len(cloud.calls)
    with pytest.raises(FeishuError) as error:Capture(cloud.manager._client()).sheets('spreadsheetOne')
    assert error.value.code=='budget'
    business=[args for args in cloud.calls[before:] if 'sheets' in args or any('/values/' in str(a) for a in args)]
    assert len(business)==1 and '+workbook-info' in business[0]  # Identity checks may still run.


def test_docx_twenty_thousand_blocks_and_one_over():
    count=20000
    block_calls=0
    class Client:
        def call(self,args):
            nonlocal block_calls
            path=args[2]
            if not path.endswith('/blocks'):return {'document':{'document_id':'bounded','title':'bounded','revision_id':1}}
            block_calls+=1
            params=json.loads(args[args.index('--params')+1]);start=int(params.get('page_token',0));end=min(start+100,count)
            blocks=[]
            for i in range(start,end):
                blocks.append({'block_id':str(i),'text':{'elements':[{'text_run':{'content':'last_block_unique' if i==count-1 else 'row '+str(i)}}]}})
            return {'items':blocks,'has_more':end<count,'page_token':str(end) if end<count else ''}
    result=Capture(Client()).docx('bounded')
    assert len(result['units'])==20000
    assert {u['location']['block_id'] for u in result['units']}=={str(i) for i in range(20000)}
    assert result['units'][-1]['text']=='last_block_unique'
    count=20001
    with pytest.raises(FeishuError) as error:Capture(Client()).docx('bounded')
    assert error.value.code=='budget'
    count=40000;block_calls=0
    with pytest.raises(FeishuError) as error:Capture(Client()).docx('bounded')
    assert error.value.code=='budget' and block_calls==201


def test_thousand_independent_resources_and_cumulative_pages(cloud):
    tokens=['boundedDoc'+str(i).zfill(4) for i in range(1000)]
    raw=next(m for m in cloud.state['chat']['group-a'] if m['message_id']=='cloud-links')
    raw['body']['content']=json.dumps({'text':' '.join('https://tenant.feishu.cn/docx/'+t for t in tokens)})
    cloud.sync(full=True);cloud.k.set_policy(cloud.source['id'],True,**controls(cloud))
    task=refresh(cloud);assert task['status']=='complete'
    with cloud.db.connect() as con:
        rows=con.execute('SELECT token,status,payload FROM feishu_resources WHERE payload IS NOT NULL').fetchall()
        assert {r['token'] for r in rows}==set(tokens)
        assert all(r['status']=='ready' for r in rows)
        budget=dict(con.execute('SELECT * FROM feishu_capture_budget WHERE task=?',(task['id'],)).fetchone())
        pages=con.execute('SELECT response,raw_size FROM feishu_capture_pages WHERE task=?',(task['id'],)).fetchall()
        assert budget['resources']==con.execute('SELECT count(*) FROM feishu_capture_attempted WHERE task=?',(task['id'],)).fetchone()[0]==1000
        assert con.execute('SELECT count(*) FROM feishu_capture_done WHERE task=?',(task['id'],)).fetchone()[0]==1000
        assert budget['raw_bytes']==sum(size(json.loads(r['response'])) for r in pages)==sum(r['raw_size'] for r in pages)
        assert budget['result_bytes']==sum(size(json.loads(r['payload'])) for r in rows)
    result=cloud.k.search('docxtailunique',local=True,limit=50)
    assert result['candidate_counts']['resource']==100 and len(result['results'])==50
    raw['body']['content']=json.dumps({'text':json.loads(raw['body']['content'])['text']+' https://tenant.feishu.cn/docx/overflowDoc'})
    cloud.sync(full=True);task=refresh(cloud);assert task['status']=='failed'
    resources=cloud.k.materials()['resources']
    failed=[r for r in resources if r['status']=='failed']
    assert len(failed)==1 and json.loads(failed[0]['error'])['code']=='budget'
    with cloud.db.connect() as con:
        assert con.execute('SELECT count(*) FROM feishu_capture_attempted WHERE task=?',(task['id'],)).fetchone()[0]==1000


def test_bitable_cumulative_field_value_boundary(cloud):
    # Isolate the counter's cumulative boundary with the full normal record
    # parser; prior records may have consumed all but this page's allowance.
    count=sum(len(v)*len(cloud.cloud['fields']) for v in cloud.cloud['records'].values())
    capture=Capture(cloud.manager._client());capture.values=1_000_000-count
    result=capture.bitable('baseOne')
    assert capture.values==1_000_000
    assert sum(len(t['cells']) for t in result['tables'])==count
    capture=Capture(cloud.manager._client());capture.values=1_000_001-count
    with pytest.raises(FeishuError) as error:capture.bitable('baseOne')
    assert error.value.code=='budget' and capture.values>1_000_000


def test_normalized_round_persisted_counter_boundary(cloud,monkeypatch):
    from smm_local.feishu_knowledge_jobs import KnowledgeJobs
    monkeypatch.setattr('smm_local.feishu_cloud.utcnow',lambda:'2024-01-01T00:00:00+00:00')
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    with cloud.db.connect() as con:
        total=sum(len(r[0].encode()) for r in con.execute('SELECT payload FROM feishu_resources WHERE payload IS NOT NULL'))
    def attempt(initial):
        task=cloud.k.start('materials',cloud.source['id'],**controls(cloud))
        with cloud.db.connect() as con:
            con.execute('INSERT INTO feishu_capture_budget(task,result_bytes) VALUES(?,?)',(task['id'],initial))
        KnowledgeJobs(cloud.db,cloud.manager).run_pending(once=True)
        with cloud.db.connect() as con:
            state=con.execute('SELECT status FROM feishu_knowledge_tasks WHERE id=?',(task['id'],)).fetchone()[0]
            used=con.execute('SELECT result_bytes FROM feishu_capture_budget WHERE task=?',(task['id'],)).fetchone()[0]
        return state,used
    assert attempt(ROUND_BYTES-total)==('complete',ROUND_BYTES)
    state,used=attempt(ROUND_BYTES-total+1)
    assert state=='failed' and used<=ROUND_BYTES
    assert any(r['status']=='failed' and json.loads(r['error'])['code']=='budget' for r in cloud.k.materials()['resources'])
    for query in ('docxcellunique','sheetendunique','bitableendunique'):
        assert cloud.k.read(cloud.k.search(query,local=True)['results'][0]['reference'])['text']
