"""Second buckets may arrive out of millisecond order; other seconds may not."""
import json
import subprocess
import pytest
from smm_local.core import Archive
from feishu_fixture import message
from feishu_sync_fixture import IncrementalRig


class OrderedRig(IncrementalRig):
    order=None
    def runner(self,command,**kwargs):
        response=super().runner(command,**kwargs)
        if self.order is not None and '/open-apis/im/v1/messages' in command:
            params=json.loads(command[command.index('--params')+1])
            if params['container_id_type']=='thread' and params['sort_type']=='ByCreateTimeDesc':
                rows={r['message_id']:r for r in self.state['thread']['thread-a']};offset=int(params.get('page_token') or 0);size=2
                selected=[rows[mid] for mid in self.order];more=offset+size<len(selected)
                envelope={'ok':True,'identity':'user','data':{'items':selected[offset:offset+size],'has_more':more,'page_token':str(offset+size) if more else ''}}
                return subprocess.CompletedProcess(command,0,json.dumps(envelope,ensure_ascii=False).encode(),b'')
        return response


@pytest.mark.parametrize('mode',['within_page','across_pages','across_seconds'])
def test_thread_second_buckets_keep_exact_millisecond_bounds(tmp_path,monkeypatch,mode):
    clock={'now':1700000000};monkeypatch.setattr('smm_local.feishu.time.time',lambda:clock['now'])
    rig=OrderedRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure();source=rig.choose('group-a')[0]
    assert rig.sync()['status']=='complete'
    original=rig.originals(source['id']);cutoff=1699999400999
    with rig.db.connect() as con:
        old=dict(con.execute('SELECT * FROM feishu_thread_coverage WHERE source=?',(source['id'],)).fetchone());assert old['upper_ms']==1700000000999
    times={'within_page':(cutoff+3,cutoff+4),'across_pages':(cutoff+1,cutoff),'across_seconds':(cutoff+2000,cutoff+4000)}[mode]
    added=[message('new-a','group-a','secondbucketalpha',times[0],thread='thread-a',root='root-a',parent='root-a'),message('new-b','group-a','secondbucketbravo',times[1],thread='thread-a',root='root-a',parent='root-a')]
    rig.state['thread']['thread-a']+=added
    rig.order=['new-a','new-b','reply-a3']
    if mode=='across_pages':
        rig.state['thread']['thread-a'].append(message('below-ms','group-a','mustnotappear',cutoff-1,thread='thread-a',root='root-a',parent='root-a'))
        rig.order=['new-a','below-ms','new-b','reply-a3']
    clock['now']+=60;result=rig.sync(source['id'])
    if mode=='across_seconds':
        assert result['status']=='failed'
        assert rig.originals(source['id'])==original
        with rig.db.connect() as con:
            assert dict(con.execute('SELECT * FROM feishu_thread_coverage WHERE source=?',(source['id'],)).fetchone())==old
    else:
        assert result['status']=='complete'
        actual=rig.originals(source['id']);expected={mid:value[0] for mid,value in original.items()}|{'new-a':'secondbucketalpha','new-b':'secondbucketbravo'}
        assert {mid:value[0] for mid,value in actual.items()}==expected
        assert all(actual[mid][1]==original[mid][1] for mid in original)
        with rig.db.connect() as con:assert con.execute('SELECT upper_ms FROM feishu_thread_coverage WHERE source=?',(source['id'],)).fetchone()[0]==1700000060999
