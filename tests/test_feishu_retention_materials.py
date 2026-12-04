"""Bot clipping keeps canonical linked material identity, never arbitrary URL tails."""
import json
import sqlite3
from urllib.parse import urlsplit,parse_qs

from smm_local.core import Archive
from smm_local.feishu_knowledge import Knowledge
from feishu_fixture import Rig,message
from feishu_retention_scan import scan_db,scan_files
from test_feishu_storage_frames import wire

ANCHOR='forbiddenprivatebottail'


def test_retention_scanner_calibration(tmp_path):
    path=tmp_path/'probe.sqlite3';con=sqlite3.connect(path)
    con.execute('CREATE TABLE early(value TEXT)');con.execute('CREATE TABLE late(value BLOB)')
    con.execute('INSERT INTO early VALUES(?)',(ANCHOR,));con.execute('INSERT INTO late VALUES(?)',(wire(ANCHOR),))
    con.commit();con.close()
    assert {row[0] for row in scan_db(path,ANCHOR)}=={'early','late'}
    assert scan_db(path,'no-such-unique-anchor')==[]


def test_bot_tail_locators_keep_materials_without_hidden_body(tmp_path):
    root=tmp_path/'candidate';root.mkdir()
    rig=Rig(Archive(root/'archive.sqlite3'),root/'cli')
    links=' https://tenant.feishu.cn/docx/documentOne?noise='+ANCHOR+' https://tenant.feishu.cn/sheets/spreadsheetOne?sheet=tab2&noise='+ANCHOR+' https://tenant.feishu.cn/base/baseOne?table=tbl2&noise='+ANCHOR
    text='保留开头 '*100+ANCHOR+links
    raw=message('bot-resource','group-a',text,1000)
    raw['sender']={'id':'fixture-app','id_type':'app_id','sender_type':'app'}
    rig.state['chat']['group-a']=[raw];rig.state['thread']={}
    rig.configure();source=rig.choose('group-a')[0]
    assert rig.sync(full=True)['status']=='complete'
    assert rig.db.read(source['conversation_id'])['messages'][0]['text']==text[:300]
    state=Knowledge(rig.db,rig.manager).materials()
    assert {(r['type'],a['target_token'],a['message_id']) for r in state['resources'] for a in r['associations']}=={
        ('docx','documentOne','bot-resource'),('sheets','spreadsheetOne','bot-resource'),('bitable','baseOne','bot-resource')}
    assert len(state['resources'])==3
    assert all(resource['status']=='unread' for resource in state['resources'])
    with rig.db.connect() as con:
        actual={r['target_type']:json.loads(r['locators']) for r in con.execute('SELECT target_type,locators FROM feishu_resource_links')}
        assert con.execute('SELECT count(*) FROM feishu_retention_prefixes').fetchone()[0]==0
    assert len(actual['docx'])==len(actual['sheets'])==len(actual['bitable'])==1
    assert parse_qs(urlsplit(actual['docx'][0]).query)=={}
    assert parse_qs(urlsplit(actual['sheets'][0]).query)=={'sheet':['tab2']}
    assert parse_qs(urlsplit(actual['bitable'][0]).query)=={'table':['tbl2']}
    assert scan_db(rig.db.db_path,ANCHOR)==[]
    assert scan_files(root,ANCHOR)==[]
