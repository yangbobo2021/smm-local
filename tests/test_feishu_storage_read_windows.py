"""Window access is checked with independent content-version identities."""
import hashlib
import json

import pytest

from smm_local.archive_codec import Reader
from smm_local.feishu_knowledge import Knowledge
from feishu_fixture import message
from test_feishu_retention import rig_for
from test_feishu_retention_recovery import organize
from test_feishu_cloud_documents import cloud,controls,refresh


def sha(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()


def observe(monkeypatch,forbidden):
    original=Reader.versions;original_window=Reader.window;seen=set()
    def check(keys):
        assert not set(keys)&forbidden,'window decoded an unselected body version'
    check(['0'*64])
    with pytest.raises(AssertionError,match='unselected'):check([next(iter(forbidden))])
    def versions(self,keys):
        keys=list(keys);check(keys);seen.update(keys);return original(self,keys)
    def window(self,key,start,end):
        check([key]);seen.add(key);return original_window(self,key,start,end)
    monkeypatch.setattr(Reader,'versions',versions)
    monkeypatch.setattr(Reader,'window',window)
    return seen


def test_daily_read_only_materializes_selected_bodies(tmp_path,monkeypatch):
    texts=[f'windowanchor{i} '+('完整用户 👩🏽\u200d💻 '+str(i)+' ')*700 for i in range(3)]
    rows=[message('window-'+str(i),'group-a',text,1000+i) for i,text in enumerate(texts)]
    rig,source=rig_for(tmp_path,rows);assert rig.sync(full=True)['status']=='complete'
    k=Knowledge(rig.db,rig.manager);organize(rig,source,k)
    references=[]
    for i in range(3):
        hits=k.search('windowanchor'+str(i),local=True)['results'];assert len(hits)==1
        references.append(hits[0]['reference'])
    for i in range(3):
        with monkeypatch.context() as patch:
            observe(patch,{sha(text) for n,text in enumerate(texts) if n!=i})
            body=k.read(references[i],limit=1)
            assert (body['start'],body['end'],body['total_messages'])==(i,i+1,3)
            assert [(m['feishu']['message_id'],m['text']) for m in body['messages']]==[('window-'+str(i),texts[i])]
            assert body['messages'][0]['feishu']['create_time_ms']==1000+i
            assert body['messages'][0]['feishu']['sender']==rows[i]['sender']
            assert bool(body['previous_page_token']) is (i>0)
            assert bool(body['next_page_token']) is (i<2)


@pytest.mark.parametrize('view',['text','table'])
def test_resource_window_avoids_other_values(cloud,monkeypatch,view):
    selected='selectedcellanchor '+('目标格完整文字 '*500)
    outside1='outsidecellanchor1 '+('不应解码的其他行 '*500)
    outside2='outsidecellanchor2 '+('不应解码的其他表 '*500)
    for sheet in cloud.cloud['sheets']:
        sheet['grid_properties']={'row_count':3,'column_count':2}
        sheet['merges']=[];sheet['hidden_rows']=[];sheet['hidden_columns']=[]
    cloud.cloud['cells']={('sheet-first',1,1):selected,('sheet-first',2,2):outside1,('sheet-last',1,1):outside2}
    cloud.k.set_policy(cloud.source['id'],True,**controls(cloud));assert refresh(cloud)['status']=='complete'
    hits=cloud.k.search('selectedcellanchor',local=True)['results'];assert len(hits)==1 and hits[0]['type']=='sheets'
    ref=hits[0]['reference']
    with cloud.db.connect() as con:
        payload=json.loads(con.execute('SELECT payload FROM feishu_resources WHERE id=?',(hits[0]['id'],)).fetchone()[0])
    assert selected in payload['text'] and outside1 in payload['text'] and outside2 in payload['text']
    assert payload['text']!=selected
    # The aggregate's identity is only a read-observation target; actual output
    # expectations below come directly from the independent input values.
    forbidden={sha(outside1),sha(outside2),sha(payload['text'])}
    observe(monkeypatch,forbidden)
    if view=='table':
        body=cloud.k.read(ref,view='table',table_id='sheet-first',row_start=1,row_end=2,column_start=1,column_end=2)
        assert body['table']['id']=='sheet-first' and (body['table']['rows'],body['table']['columns'])==(3,2)
        assert [(c['row'],c['column'],c['value']) for c in body['table']['cells']]==[(1,1,selected)]
        assert body['window']=={'row_start':1,'row_end':2,'column_start':1,'column_end':2}
    else:
        body=cloud.k.read(ref,start=0,end=30)
        assert body['text']==selected[:30] and (body['start'],body['end'])==(0,30)
        assert len(body['locations'])==1 and body['locations'][0]['text']==selected
        assert body['locations'][0]['location']=={'table_id':'sheet-first','sheet_id':'sheet-first','row':1,'column':1}
    assert {t['id'] for t in body['tables']}=={'sheet-first','sheet-last'}
    assert outside1 not in json.dumps(body,ensure_ascii=False) and outside2 not in json.dumps(body,ensure_ascii=False)
