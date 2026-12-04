"""Time/range aware synthetic upstream, independent of product pagination."""
import copy
import json
import subprocess

from feishu_fixture import Rig, respond


class IncrementalRig(Rig):
    def runner(self, command, **kwargs):
        assert not self.forbid, 'cached reads must not call upstream'
        self.calls.append(list(command))
        if self.before:
            self.before(command)
        args = command[1:]
        state = self.state
        if '/open-apis/im/v1/messages' in args:
            params = json.loads(args[args.index('--params') + 1])
            if params['container_id_type'] == 'thread' and state.get('deny_thread'):
                return subprocess.CompletedProcess(command, 1, b'', b'{"error":{"code":"99991672"}}')
            state = copy.deepcopy(state)
            kind, key = params['container_id_type'], params['container_id']
            rows = state[kind].get(key, [])
            if kind == 'chat':
                lo = int(params.get('start_time', '0')) * 1000
                hi = int(params['end_time']) * 1000
                rows = [m for m in rows if lo <= int(m['create_time']) < hi]
            reverse = params.get('sort_type') == 'ByCreateTimeDesc'
            rows = sorted(rows, key=lambda m: int(m['create_time']), reverse=reverse)
            if kind == 'thread' and state.get('pin_root'):
                root = next(m for m in state['chat']['group-a'] if m.get('thread_id') == key)
                rows = [copy.deepcopy(root)] + rows
            state[kind][key] = rows
            state['presorted_messages'] = True
        code, out, err = respond(state, args)
        if '/open-apis/im/v1/messages' in args and state.get('overlap_pages') and code == 0:
            params = json.loads(args[args.index('--params') + 1])
            offset = int(params.get('page_token') or 0)
            if offset and state[params['container_id_type']].get(params['container_id']):
                # A progressing next page repeats its preceding item; not a cursor loop.
                envelope = json.loads(out)
                envelope['data']['items'].insert(0, copy.deepcopy(state[params['container_id_type']][params['container_id']][offset - 1]))
                out = json.dumps(envelope, ensure_ascii=False).encode()
        if self.after:
            self.after(command)
        return subprocess.CompletedProcess(command, code, out, err)

    def pages(self, kind=None, container=None):
        result = []
        for command in self.calls:
            if '/open-apis/im/v1/messages' in command:
                params = json.loads(command[command.index('--params') + 1])
                if (kind is None or params['container_id_type'] == kind) and (container is None or params['container_id'] == container):
                    result.append(params)
        return result

    def originals(self, sid):
        with self.db.connect() as con:
            return {r[0]: (r[1], r[2]) for r in con.execute('SELECT f.message_id,m.text,f.version FROM feishu_message_metadata f JOIN messages m ON m.id=f.id WHERE f.source=?', (sid,))}
