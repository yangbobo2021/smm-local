"""Installed native console launcher, with synthetic read-only responses only."""
import json
import os
from pathlib import Path
import sys
import time
from feishu_fixture import dataset, message
from feishu_knowledge_fixture import KnowledgeRig, cloud_data


def main():
    root=Path(os.environ['LARKSUITE_CLI_CONFIG_DIR'])
    control_path=root/'fixture-control.json'
    control=json.loads(control_path.read_text(encoding="utf-8")) if control_path.exists() else {}
    args=sys.argv[1:]
    with (root/'calls.jsonl').open('a',encoding='utf-8') as stream:
        stream.write(json.dumps({'pid':os.getpid(),'ppid':os.getppid(),'time':time.time(),'monotonic_ns':time.monotonic_ns(),'argv':args},ensure_ascii=False)+'\n')
    if control.get('deny_cli'):
        sys.stderr.buffer.write(b'{"error":{"code":"fixture-forbidden"}}');return 1
    if control.get('hold_blocks') and '/open-apis/docx/v1/documents/documentOne/blocks' in args and '--params' in args:
        params=json.loads(args[args.index('--params')+1])
        if params.get('page_token')=='2':
            (root/'barrier.json').write_text(json.dumps({'pid':os.getpid(),'ppid':os.getppid(),'argv':sys.argv}),encoding='utf-8')
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                latest=json.loads(control_path.read_text(encoding="utf-8"))
                if not latest.get('hold_blocks'):break
                time.sleep(.03)
    rig=object.__new__(KnowledgeRig)
    rig.calls=[];rig.before=None;rig.after=None;rig.forbid=False;rig.state=dataset();rig.cloud=cloud_data()
    rig.state['chat']['group-a'] += [
        message('cloud-links','group-a','https://tenant.feishu.cn/docx/documentOne https://tenant.feishu.cn/sheets/spreadsheetOne https://tenant.feishu.cn/base/baseOne',7000),
        message('before-midnight','group-a','beforemidnightprobe',1704124799999),
        message('after-midnight','group-a','aftermidnightprobe',1704124800000)]
    if control.get('organize_chat'):
        chat=control['organize_chat'];rig.state['page_size']=100
        rig.state['directory'].append({'chat_id':chat,'name':'本地合成大日','chat_mode':'group'})
        rig.state['chat'][chat]=[message('organize-'+str(i),chat,'organizeresumetailunique' if i==3999 else 'saved item '+str(i),1704124800000+i) for i in range(4000)]
        if control.get('organize_changed'):
            rig.state['chat'][chat][-1]['body']['content']=json.dumps({'text':'organizestoppedtailunique'})
    if control.get('storage_chat'):
        chat=control['storage_chat']
        rig.state['directory'].append({'chat_id':chat,'name':'存储合成群','chat_mode':'group'})
        rig.state['chat'][chat]=control['storage_messages'];rig.state['page_size']=3
    if control.get('sync_state') is not None:rig.state=control['sync_state']
    normalized=args[2:] if args[:1]==['--profile'] else args
    if normalized==['auth','status','--json','--verify']:
        args=[a for a in args if a!='--verify']
    if '/open-apis/im/v1/messages' in args:
        hold = control.get('hold_thread_page')
        params = json.loads(args[args.index('--params')+1])
        if hold and params.get('container_id_type') == 'thread' and params.get('container_id') == hold['thread'] and params.get('page_token') == hold['page_token']:
            (root/'thread-barrier.json').write_text(json.dumps({'pid':os.getpid(),'ppid':os.getppid(),'params':params}),encoding='utf-8')
            until=time.monotonic()+55
            while time.monotonic()<until:
                if not json.loads(control_path.read_text(encoding='utf-8')).get('hold_thread_page'):break
                time.sleep(.03)
        if control.get('hold_messages'):
            (root/'message-barrier.json').write_text(json.dumps({'pid':os.getpid(),'ppid':os.getppid()}),encoding='utf-8')
            until=time.monotonic()+55
            while time.monotonic()<until:
                latest=json.loads(control_path.read_text(encoding='utf-8'))
                if not latest.get('hold_messages'):break
                time.sleep(.03)
        fault=control.get('message_error')
        if fault:
            sys.stderr.buffer.write(json.dumps({'error':fault}).encode());return 17
        if control.get('malformed_message'):
            sys.stdout.buffer.write(b'SYNTHETIC MALFORMED MESSAGE');return 0
    result=rig.runner(['lark-cli-fixture',*args])
    sys.stdout.buffer.write(result.stdout);sys.stderr.buffer.write(result.stderr)
    return result.returncode
