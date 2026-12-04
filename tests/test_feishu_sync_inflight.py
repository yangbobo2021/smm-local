"""A temporary pause cannot make an already issued page current again."""
import json

from smm_local.core import Archive
from feishu_fixture import Rig


def test_pause_then_resume_rejects_old_response_until_new_request(tmp_path, monkeypatch):
    monkeypatch.setattr('smm_local.feishu.time.time', lambda: 1700000000)
    rig = Rig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'profile')
    for index, raw in enumerate(rig.state['chat']['group-a'] + rig.state['thread']['thread-a']):
        raw['create_time'] = raw['update_time'] = str(1700000000000 - 5000 + index * 500)
    rig.configure()
    source, other = rig.choose('group-a', 'group-b')
    assert rig.sync()['status'] == 'complete'
    original = rig.db.read(source['conversation_id'])['messages'][0]['text']
    rig.state['chat']['group-a'][0]['body']['content'] = json.dumps({'text': 'late-response-new-value'})
    toggled = []
    def toggle(command):
        if '/open-apis/im/v1/messages' not in command or toggled:
            return
        toggled.append(True)
        for state in ['paused', 'sync']:
            p = next(p for p in rig.manager.policy_list() if p['source_id'] == source['id'])
            rig.manager.policy_set(source['id'], state, p['revision_token'])
    rig.after = toggle
    rig.sync(source['id'])
    assert toggled == [True]
    assert rig.db.read(source['conversation_id'])['messages'][0]['text'] == original
    assert rig.db.read(other['conversation_id'])['messages']
    rig.after = None
    assert rig.sync(source['id'])['status'] == 'complete'
    assert rig.db.read(source['conversation_id'])['messages'][0]['text'] == 'late-response-new-value'
