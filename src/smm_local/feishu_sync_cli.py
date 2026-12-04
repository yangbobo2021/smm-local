"""Human/Agent controls; terminal-only file references never enter Web models."""
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode

from .feishu_auth import Auth
from .feishu_policy import Policy
from .feishu_cli import FeishuError
from .feishu_sync_errors import private_file,listing,show,export


def arguments(actions):
    auth=actions.add_parser('auth',help='查看/核验共享CLI授权，在终端补权或仅断开SMM引用')
    aa=auth.add_subparsers(dest='auth_action',required=True)
    aa.add_parser('status',help='缓存状态；--check才通过官方CLI在线核验').add_argument('--check',action='store_true')
    authorize=aa.add_parser('authorize',help='终端官方设备授权；保留旧scope并集；临时链接在stderr显示，请保持命令运行')
    authorize.add_argument('--cli',help='首次使用的官方原生可执行文件绝对路径；已有绑定禁止覆盖')
    authorize.add_argument('--config-dir',help='首次引用既有CLI配置目录，不复制凭据')
    authorize.add_argument('--profile',help='首次固定官方CLI profile list返回的profile')
    authorize.add_argument('--expected-binding-revision',help='已有绑定必填，原样取auth status.binding_revision_token')
    aa.add_parser('disconnect',help='停止并解除SMM引用，保留缓存/策略，不注销共享CLI').add_argument('--expected-binding-revision',required=True,help='auth status.binding_revision_token')
    auto=actions.add_parser('auto',help='管理飞书自动更新，与普通Agent导入暂停相互独立')
    au=auto.add_subparsers(dest='auto_action',required=True)
    au.add_parser('status',help='本地配置、版本、覆盖/滞后、阻塞和磁盘余量，不拉取')
    start=au.add_parser('start',help='明确开启/继续；默认300秒新消息、86400秒旧话题；不解除会话暂停/排除')
    start.add_argument('--expected-revision',required=True,help='原样取auto status.revision_token，过期拒绝')
    start.add_argument('--interval-seconds',type=int,help='60–86400；首次默认300，省略保留已存值')
    start.add_argument('--thread-check-seconds',type=int,help='300–86400；首次默认86400，实际落后另行显示')
    start.add_argument('--min-free-mib',type=int,help='至少3072且小于卷总量；空间恢复需明确继续')
    au.add_parser('stop',help='持久关闭自动并停止当前账号消息拉取，60秒内收尾，不删除历史')
    policy=actions.add_parser('policy',help='持久会话选择：sync允许、paused保留缓存、excluded撤回读取资格')
    pa=policy.add_subparsers(dest='policy_action',required=True)
    pa.add_parser('list',help='SOURCE_ID、三态、版本和覆盖；不访问飞书').add_argument('--state',choices=['sync','paused','excluded'])
    set_=pa.add_parser('set',help='明确改变会话选择；恢复排除来源使用新资格，旧失效引用不会复活')
    set_.add_argument('source_id',help='policy list中的source_id，不是chats中的chat_id')
    set_.add_argument('--state',required=True,choices=['sync','paused','excluded'])
    set_.add_argument('--expected-revision',required=True,help='对应来源刚查看的revision_token')
    pa.add_parser('export',help='私有策略文件，含来源身份；不要公开；拒绝覆盖已有文件').add_argument('--output',required=True)
    imp=pa.add_parser('import',help='文件先生成预览；再以--preview-token确认，过期整批拒绝，不拉取或删除')
    group=imp.add_mutually_exclusive_group(required=True)
    group.add_argument('--file',help='policy export生成的同账号私有文件')
    group.add_argument('--excluded-file',help='旧排除记录数组，须同时提供--paused-file')
    group.add_argument('--preview-token',help='原样取上次预览的preview_token，确认该份预览')
    imp.add_argument('--paused-file',help='旧暂停记录数组，只能配--excluded-file')
    error=actions.add_parser('errors',help='查看错误阶段、平台/退出码、恢复建议；诊断导出单独脱敏')
    ea=error.add_subparsers(dest='errors_action',required=True)
    ls=ea.add_parser('list',help='默认最近20条；已恢复历史与当前未解决分开')
    ls.add_argument('--source-id');ls.add_argument('--task-id');ls.add_argument('--unresolved',action='store_true');ls.add_argument('--limit',type=int,default=20,help='1–100')
    ea.add_parser('show',help='ERROR_ID取自errors list；不输出原始CLI响应').add_argument('error_id')
    ea.add_parser('export',help='默认匿名诊断，不含私有策略/账号/正文/凭据/路径/真实消息数量；拒绝覆盖').add_argument('--output',required=True)


def request(db,path,*,method='GET',data=None,start=True):
    from .service import ensure_service,running_service,_request
    endpoint=ensure_service(db,sync_on_start=False) if start else running_service(db)
    if not endpoint:return None
    try:return _request(endpoint,path,method=method,data=data,timeout=60)
    except HTTPError as exc:
        try:
            error=json.load(exc)['error']
            if not isinstance(error.get('code'),str) or not isinstance(error.get('message'),str):raise ValueError()
        except (ValueError,KeyError,TypeError):raise FeishuError('operation','本机服务拒绝操作；请检查参数、刚查看的版本及feishu status') from None
        raise FeishuError(error['code'],error['message'],details={k:v for k,v in error.items() if k in {'error_id','exit_code','signal','platform_code','http_status','retry_after'}}) from None


def dispatch(manager,args):
    action=args.feishu_action;db=manager.db
    auth,policy=Auth(manager),Policy(manager)
    if action=='auth':
        if args.auth_action=='status':
            if args.check:return request(db,'/api/feishu/auth/check',method='POST',data={})
            value=request(db,'/api/feishu/auth/status',start=False);return value if value is not None else auth.status()
        if args.auth_action=='authorize':return auth.authorize(cli=args.cli,config_dir=args.config_dir,profile=args.profile,expected_binding_revision=args.expected_binding_revision)
        value=request(db,'/api/feishu/auth/disconnect',method='POST',data={'expected_binding_revision':args.expected_binding_revision},start=False)
        return value if value is not None else auth.disconnect(args.expected_binding_revision)
    if action=='auto':
        if args.auto_action=='status':
            value=request(db,'/api/feishu/auto/status',start=False);return value if value is not None else manager.auto_status()
        if args.auto_action=='stop':
            value=request(db,'/api/feishu/auto/stop',method='POST',data={},start=False);return value if value is not None else manager.auto_stop()
        return request(db,'/api/feishu/auto/start',method='POST',data={k:getattr(args,k) for k in ('expected_revision','interval_seconds','thread_check_seconds','min_free_mib')})
    if action=='policy':
        if args.policy_action=='list':
            value=request(db,'/api/feishu/policy'+('?' + urlencode({'state':args.state}) if args.state else ''),start=False)
            return value if value is not None else policy.list(args.state)
        if args.policy_action=='set':
            value=request(db,'/api/feishu/policy/'+args.source_id,method='PATCH',data={'state':args.state,'expected_revision':args.expected_revision},start=False)
            return value if value is not None else policy.set(args.source_id,args.state,args.expected_revision)
        if args.policy_action=='export':
            private_file(args.output,json.dumps(policy.export(),ensure_ascii=False,indent=2).encode())
            return {'status':'exported','output':str(Path(args.output).resolve()),'private':True}
        if args.preview_token:
            if args.paused_file:raise FeishuError('input','确认标记不能与文件参数混用')
            value=request(db,'/api/feishu/policy/import/confirm',method='POST',data={'preview_token':args.preview_token},start=False)
            return value if value is not None else policy.confirm(args.preview_token)
        if args.file:
            if args.paused_file:raise FeishuError('input','规范文件与旧名单不能混用')
            return policy.preview(json.loads(Path(args.file).read_text(encoding='utf-8')),files=[args.file])
        if not args.paused_file:raise FeishuError('input','旧格式需同时提供excluded-file和paused-file，可以是空数组')
        paths=[args.excluded_file,args.paused_file]
        return policy.preview(policy.legacy(*(json.loads(Path(p).read_text(encoding='utf-8')) for p in paths)),files=paths)
    if action=='errors':
        if args.errors_action=='list':
            query={k:getattr(args,k) for k in ('source_id','task_id','limit') if getattr(args,k) is not None}
            if args.unresolved:query['unresolved']='true'
            value=request(db,'/api/feishu/errors?'+urlencode(query),start=False)
            return value if value is not None else listing(manager,args.source_id,args.task_id,args.unresolved,args.limit)
        if args.errors_action=='show':
            value=request(db,'/api/feishu/errors/'+args.error_id,start=False);return value if value is not None else show(manager,args.error_id)
        value=export(manager);private_file(args.output,json.dumps(value,ensure_ascii=False,indent=2).encode())
        return {'status':'exported','output':str(Path(args.output).resolve()),'fields':value['fields'],'anonymized':True}
    raise FeishuError('input','未知飞书管理操作')
