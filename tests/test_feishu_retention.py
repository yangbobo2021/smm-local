"""011 business checks use literal upstream inputs, not retention helpers as oracles."""
import copy
import json

from smm_local.core import Archive
from feishu_fixture import Rig, message


def rig_for(tmp_path, rows):
    rig = Rig(Archive(tmp_path / 'archive.sqlite3'), tmp_path / 'cli')
    rig.state['chat']['group-a'] = rows
    rig.state['thread'] = {}
    rig.configure()
    source = rig.choose('group-a')[0]
    return rig, source


def test_unicode_retention_boundaries(tmp_path):
    bodies = ['', '甲' * 299, 'A' * 300, '文' * 301,
              ('a\r\n中 👩🏽\u200d💻e\u0301\t' * 45), 'long-user-' * 1000]
    rows, expected = [], {}
    # Interleaved users break runs; length rules must be independent of runs.
    for n, text in enumerate(bodies):
        for author in ['app', 'user', None]:
            mid = f'm-{n}-{author}'
            raw = message(mid, 'group-a', text, 1000 + len(rows))
            raw['sender'] = {'id': f'author-{author}', 'id_type': 'open_id',
                             'sender_type': author, 'is_agent': False}
            rows.append(raw)
            normalized = text.replace('\r\n', '\n').replace('\r', '\n')
            expected[mid] = normalized[:300] if author == 'app' else normalized
    rig, source = rig_for(tmp_path, rows)
    assert rig.sync(full=True)['status'] == 'complete'
    rig.forbid = True
    actual = {m['feishu']['message_id']: m['text']
              for m in rig.db.read(source['conversation_id'])['messages']}
    assert actual == expected
    with rig.db.connect() as con:
        saved = {r['message_id']: json.loads(r['raw']) for r in
                 con.execute('SELECT message_id,raw FROM feishu_message_metadata')}
    # A raw JSON field must not defeat the actual disk-retention rule.
    for mid, raw in saved.items():
        if mid.endswith('-app'):
            content = json.loads(raw['body']['content'])
            assert content['text'] == expected[mid]


def test_card_readable_text_and_request(tmp_path):
    card1 = {'header': {'title': {'tag': 'plain_text', 'content': '标题一'}},
             'elements': [{'tag': 'div', 'text': {'tag': 'lark_md', 'content': '正文一'}},
                          {'tag': 'collapsible_panel', 'elements': [
                              {'tag': 'markdown', 'content': '折叠文字\n- 列表甲\n- 列表乙'}]}]}
    card2 = {'schema': '2.0', 'header': {'title': {'tag': 'plain_text', 'content': '标题二'}},
             'body': {'elements': [{'tag': 'markdown', 'content': '正文二', 'element_id': 'DO_NOT_INDEX_ID', 'text_size':'DO_NOT_INDEX_STYLE', 'behaviors':[{'type':'open_url','default_url':'https://example.invalid/DO_NOT_INDEX_ACTION'}]},
                                   {'tag': 'table', 'columns': [{'name': 'a', 'display_name': '列甲'},
                                                               {'name': 'b', 'display_name': '列乙'}],
                                    'rows': [{'a': '甲一', 'b': '乙一'}, {'a': '甲二', 'b': '乙二'}]}]}}
    values = [('card1', card1, '标题一\n正文一\n折叠文字\n- 列表甲\n- 列表乙'),
              ('card2', card2, '标题二\n正文二\n列甲\t列乙\n甲一\t乙一\n甲二\t乙二')]
    rows = []
    for i, (mid, card, _) in enumerate(values):
        raw = message(mid, 'group-a', '', 1000+i, kind='interactive')
        raw['body']['content'] = json.dumps(card, ensure_ascii=False)
        rows.append(raw)
    robot_card = {'schema': '2.0', 'body': {'elements': [{'tag':'markdown','content':'机器人长卡片 ' + '甲👩🏽\u200d💻 ' * 90}]}}
    robot_text = '机器人长卡片 ' + '甲👩🏽\u200d💻 ' * 90
    robot = message('robot-card', 'group-a', '', 1500, kind='interactive')
    robot['sender'] = {'id':'fixture-app','id_type':'app_id','sender_type':'app'}
    robot['body']['content'] = json.dumps(robot_card, ensure_ascii=False)
    rows.append(robot)
    for i, card in enumerate([{'elements': [{'tag': 'future_node', 'secret': 'DO_NOT_EXTRACT'}]},
                              {'elements': [{'tag': 'div', 'text': {'tag': 'plain_text',
                                                                     'content': '请升级至最新版本客户端，以查看内容'}}]}]):
        raw = message('partial-'+str(i), 'group-a', '', 2000+i, kind='interactive')
        raw['body']['content'] = json.dumps(card, ensure_ascii=False)
        rows.append(raw)
    rig, source = rig_for(tmp_path, rows)
    assert rig.sync(full=True)['status'] == 'complete'
    expected_text = {mid: text for mid, _, text in values}
    expected_text.update({'robot-card': robot_text[:300], 'partial-0': '', 'partial-1': ''})
    def check_cards():
        actual = {m['feishu']['message_id']: m for m in rig.db.read(source['conversation_id'])['messages']}
        assert set(actual) == set(expected_text)
        assert {mid: item['text'] for mid,item in actual.items()} == expected_text
        for mid in ['partial-0', 'partial-1']:
            assert actual[mid]['feishu']['text_coverage'] in {'partial', 'unsupported'}
        for item in actual.values():
            assert not any(marker in item['text'] for marker in ['DO_NOT_INDEX_ID','DO_NOT_INDEX_STYLE','DO_NOT_INDEX_ACTION','DO_NOT_EXTRACT'])
    check_cards()
    rig.state['point'] = {'card1': copy.deepcopy(rows[0])}
    rig.state['chat']['group-a'] = [r for r in rows if r['message_id'] != 'card1']
    assert rig.sync(full=True)['status'] == 'complete'
    calls = [cmd for cmd in rig.calls if any(a.startswith('/open-apis/im/v1/messages') for a in cmd)]
    assert any('/open-apis/im/v1/messages/card1' in cmd for cmd in calls)
    check_cards()
    assert calls
    for cmd in calls:
        assert json.loads(cmd[cmd.index('--params')+1])['card_msg_content_type'] == 'user_card_content'
