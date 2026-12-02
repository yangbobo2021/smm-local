"""Lossless changes preserve the old source order even for tied timestamps."""
from smm_local import references
from smm_local.feishu import Feishu
from smm_local.feishu_storage_jobs import StorageJobs
from test_feishu_storage import legacy_archive


def test_legacy_tie_order_survives_lossless_maintenance(tmp_path):
    db,source,_=legacy_archive(tmp_path)
    with db.connect() as con:
        con.execute('UPDATE messages SET position=1000 WHERE conversation_id=?',(source['conversation_id'],))
        con.execute('UPDATE feishu_message_metadata SET created_ms=1000 WHERE source=?',(source['id'],))
    Feishu(db)
    expected=[('legacy-user',1000,'长用户 oldhumananchor '*1500),('legacy-app',1000,'旧机器人 oldbotanchor '*1500)]
    def values(result):return [(m['feishu']['message_id'],m['position'],m['text']) for m in result['messages']]
    before=db.read(source['conversation_id'],include_message_ids=True)
    assert values(before)==expected
    ref=references.issue(db,source['conversation_id'],before['messages'])
    assert values(references.read(db,ref))==expected
    jobs=StorageJobs(db);preview=jobs.storage.preview();task=jobs.start(preview['preview_token']);jobs.run_pending(once=True)
    assert jobs.storage.task(task['id'])['status']=='succeeded'
    assert values(db.read(source['conversation_id']))==expected
    assert values(references.read(db,ref))==expected
