"""Bot runs stay separate for identically named chats and different accounts."""
import json

from smm_local.core import Archive
from feishu_fixture import Rig
from test_feishu_retention_runs import bot


def test_same_names_and_shared_message_ids_do_not_join_accounts_or_chats(tmp_path):
    rig=Rig(Archive(tmp_path/'boundaries.sqlite3'),tmp_path/'cli')
    # Each same-name chat has three bots, so neither may be treated as a
    # combined six-message run. Sender/app identities intentionally overlap.
    a=[bot(i,1000+i)[0] for i in range(3)]
    b=[bot(i+10,1000+i,chat='group-b')[0] for i in range(3)]
    rig.state['chat']={'group-a':a,'group-b':b};rig.state['thread']={}
    rig.configure();first=rig.choose('group-a','group-b')
    assert first[0]['name']==first[1]['name']
    assert rig.sync()['status']=='complete'
    ledger={s['id']:{r['message_id']:json.loads(r['body']['content'])['text'][:300] for r in rows}
            for s,rows in zip(first,[a,b])}
    # A second account can see the same real chat/message identities. It is
    # still a different archive source; its three bots cannot extend the old
    # account's three-bot run.
    rig.state['user']='second-account';rig.configure()
    second=rig.choose('group-a')[0];assert second['id'] not in ledger
    assert rig.sync()['status']=='complete'
    ledger[second['id']]=dict(ledger[first[0]['id']])
    rig.forbid=True
    with rig.db.connect() as con:
        rows=con.execute('SELECT f.source,f.message_id,m.text,r.state,r.author_type FROM feishu_message_metadata f JOIN messages m ON m.id=f.id JOIN feishu_retention r ON r.id=f.id').fetchall()
    assert len(rows)==9
    actual={source:{r['message_id']:r['text'] for r in rows if r['source']==source} for source in ledger}
    assert actual==ledger
    assert all(r['state']=='truncated' and r['author_type']=='app' for r in rows)
