"""Controlled upstream CLI envelopes; no Feishu server writes or real tokens."""
from pathlib import Path
from types import SimpleNamespace
import copy
import json
import subprocess
import sys

from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuCLI

SCOPES = 'im:chat:read im:message:readonly im:message.group_msg:get_as_user im:message.p2p_msg:get_as_user offline_access'


def message(mid, chat, text, created, *, thread=None, root=None, parent=None, kind='text'):
    value = {'message_id': mid, 'chat_id': chat, 'create_time': str(created), 'update_time': str(created),
             'msg_type': kind, 'deleted': False, 'updated': False,
             'sender': {'id_type': 'open_id', 'id': 'sender-'+chat, 'sender_type': 'user'},
             'body': {'content': json.dumps({'text': text}, ensure_ascii=False)}}
    for key, field in [('thread_id', thread), ('root_id', root), ('parent_id', parent)]:
        if field: value[key] = field
    return value


def dataset():
    root_a = message('root-a', 'group-a', '群聊橡树 原始约定 oakrootunique', 1000, thread='thread-a')
    root_b = message('root-b', 'group-b', '群聊白杨 另一约定 poplarrootunique', 1000, thread='thread-b')
    return {'user': 'fixture-user', 'app': 'fixture-app', 'scopes': SCOPES, 'page_size': 2,
            'directory': [{'chat_id': 'group-a', 'name': '同名技术群', 'chat_mode': 'group'},
                          {'chat_id': 'group-b', 'name': '同名技术群', 'chat_mode': 'topic'},
                          {'chat_id': 'human-dm', 'name': '中文单聊', 'chat_mode': 'p2p', 'p2p_target_type': 'user'},
                          {'chat_id': 'bot-dm', 'name': '机器人', 'chat_mode': 'p2p', 'p2p_target_type': 'bot'}],
            'chat': {'group-a': [root_a, message('a-1', 'group-a', '重复锚点 杏树甲 mapleoldunique', 2000), message('a-2', 'group-a', '重复锚点 杏树乙', 2000)],
                     'group-b': [root_b, message('b-1', 'group-b', '重复锚点 松树乙', 2500)],
                     'human-dm': [message('dm-1', 'human-dm', '单聊桦树 私人依据', 1700)]},
            'thread': {'thread-a': [message('reply-a1', 'group-a', '回复雪松 独立回复一', 3000, thread='thread-a', root='root-a', parent='root-a'),
                                    message('reply-a2', 'group-a', '回复雪松 独立回复二', 4000, thread='thread-a', root='root-a', parent='reply-a1'),
                                    message('reply-a3', 'group-a', '回复雪松 独立回复三', 5000, thread='thread-a', root='root-a', parent='reply-a2')],
                       'thread-b': [message('reply-b1', 'group-b', '回复杉树 第二话题', 3500, thread='thread-b', root='root-b', parent='root-b')]}}


def respond(state, argv):
    args = list(argv)
    profile = None
    if args[:1] == ['--profile']:
        profile = args[1]; args = args[2:]
    if args == ['--version']:
        return 0, b'lark-cli version 1.0.58\n', b''
    def ok(data):
        return 0, json.dumps({'ok': True, 'identity': 'user', 'data': data}, ensure_ascii=False).encode(), b''
    def error(code):
        return 1, b'', json.dumps({'ok': False, 'identity': 'user', 'error': {'code': code, 'message': 'secret-fixture-token-never-log'}}).encode()
    if args == ['auth', 'status', '--json']:
        info = {'appId': state['app'], 'brand': 'feishu', 'identity': 'user',
                'identities': {'user': {'status': 'ready', 'openId': state['user'], 'userName': '测试中文用户', 'scope': state['scopes']}}}
        return 0, json.dumps(info, ensure_ascii=False).encode(), b''
    if profile != state['app']:
        return error(20024)
    def flag(name, default=None):
        return args[args.index(name)+1] if name in args else default
    if args[:2] == ['im', '+chat-list']:
        rows = state['directory']; offset = int(flag('--page-token', '0')); size = min(int(flag('--page-size')), state['page_size'])
    elif args[:2] == ['api', 'GET']:
        path = args[2]
        if path == '/open-apis/im/v1/messages':
            params = json.loads(flag('--params')); kind, container = params['container_id_type'], params['container_id']
            token = params.get('page_token')
            if state.get('reject_cursor') == token and token is not None:
                return error(230001)
            rows = state[kind].get(container, [])
            if kind == 'chat':
                rows = [m for m in rows if not (isinstance(m.get('create_time'),str) and m['create_time'].isdecimal()) or int(params.get('start_time','0'))*1000 <= int(m['create_time']) < int(params['end_time'])*1000]
            if not state.get('presorted_messages'):
                rows = sorted(rows, key=lambda m:int(m['create_time']) if isinstance(m.get('create_time'),str) and m['create_time'].isdecimal() else 0, reverse=params.get('sort_type')=='ByCreateTimeDesc')
            offset = int(token or 0); size = state['page_size']
        else:
            mid = path.rsplit('/', 1)[-1]
            rows = [m for kind in ['chat', 'thread'] for values in state[kind].values() for m in values if m['message_id'] == mid]
            if not rows and mid in state.get('point',{}): rows=[state['point'][mid]]
            if not rows:return error(230110)
            return ok({'items': [rows[0]]})
    else:
        raise AssertionError('Unexpected/non-read CLI call: '+str(args))
    page = copy.deepcopy(rows[offset:offset+size]); more = offset+size < len(rows)
    field = 'chats' if args[:1] == ['im'] else 'items'
    return ok({field: page, 'has_more': more, 'page_token': str(offset+size) if more else ''})


class Rig:
    def __init__(self, db, directory):
        self.db = db; self.directory = Path(directory); self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory/'config.json').write_text('{"fixture":true}')
        self.state = dataset(); self.calls = []; self.before = None; self.after = None; self.forbid = False
        self.manager = Feishu(db, client_factory=self.factory)

    def runner(self, command, **kwargs):
        assert not self.forbid, 'Unexpected CLI/network operation while reading local snapshot'
        self.calls.append(list(command))
        if self.before:self.before(command)
        code, stdout, stderr = respond(self.state, command[1:])
        if self.after:self.after(command)
        return subprocess.CompletedProcess(command, code, stdout, stderr)

    def factory(self, config, cancelled=None):
        return FeishuCLI(config, runner=self.runner, cancelled=cancelled)

    def configure(self):
        return self.manager.configure(sys.executable, str(self.directory))

    def choose(self, *ids):
        page = self.manager.chats(limit=50)
        while page['has_more']:
            page = self.manager.chats(page['page_token'], limit=50)
        return [self.manager.add(cid) for cid in ids]

    def sync(self, sid=None, *, full=False):
        job = self.manager.start(sid, full=True) if full else self.manager.start(sid)
        self.manager.run_pending(once=True)
        return self.manager.task(job['id'])

    def expected(self, chat):
        ids = {m['message_id'] for m in self.state['chat'][chat]}
        threads = {m.get('thread_id') for m in self.state['chat'][chat]} - {None}
        for tid in threads:ids.update(m['message_id'] for m in self.state['thread'][tid])
        return ids
