"""References to the official CLI's shared grants; SMM never stores its tokens."""
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit

from . import references
from .feishu_cli import FeishuError, SCOPES, VERSION, identity_key


def initialize(con):
    con.execute('CREATE TABLE IF NOT EXISTS feishu_binding_revision(singleton INTEGER PRIMARY KEY,revision INTEGER NOT NULL)')
    con.execute('INSERT OR IGNORE INTO feishu_binding_revision VALUES(1,0)')
    con.execute('UPDATE feishu_binding_revision SET revision=MAX(revision,COALESCE((SELECT revision FROM feishu_configuration WHERE singleton=1),0))')
    con.execute('CREATE TABLE IF NOT EXISTS feishu_auth_checked(singleton INTEGER PRIMARY KEY,binding INTEGER NOT NULL,checked_at REAL NOT NULL,payload TEXT NOT NULL)')


class Auth:
    def __init__(self,manager):
        self.manager,self.db=manager,manager.db

    def marker(self,con):
        cfg=self.manager.config(con)
        revision=con.execute('SELECT revision FROM feishu_binding_revision WHERE singleton=1').fetchone()[0]
        return self.manager._issue({'kind':'feishu_binding_revision','binding':revision,'account':(cfg or {}).get('account_key')})

    def verify(self,con,token):
        if not isinstance(token,str) or len(token)>4096:raise FeishuError('conflict','请提交刚查看的接入版本')
        try:
            if references.decode(self.db,token)!=references.decode(self.db,self.marker(con)):
                raise ValueError()
        except (ValueError,TypeError) as exc:
            raise FeishuError('conflict','接入版本已变化，请重新查看auth status') from exc

    def status(self):
        with self.db.connect() as con:
            cfg=self.manager.config(con)
            marker=self.marker(con)
            cached=con.execute('SELECT * FROM feishu_auth_checked WHERE singleton=1 AND binding=(SELECT revision FROM feishu_binding_revision WHERE singleton=1)').fetchone()
        scopes=(cfg or {}).get('granted_scopes')
        result={'configured':bool(cfg),'binding_revision_token':marker,'state':(cfg or {}).get('auth_state','unconfigured'),'missing_scopes':sorted(SCOPES-set(scopes)) if isinstance(scopes,list) else None,'granted_scopes':scopes,'last_checked_at':None,'online_checked':False}
        if cached:result.update(json.loads(cached['payload']),last_checked_at=cached['checked_at'])
        return result

    def _status(self,client,*,online=False):
        version=client._run(['--version'],profile=False)
        if not re.search(r'\b1\.0\.58\b',version):
            raise FeishuError('dependency','请引用已验证的官方CLI1.0.58')
        if online and getattr(client,'before_request',None):client.before_request(['auth','status','--json','--verify'])
        raw=client._run(['auth','status','--json']+(['--verify'] if online else []))
        try:
            value=json.loads(raw);user=value['identities']['user']
            if value['brand']!='feishu' or not isinstance(value['appId'],str) or not value['appId'] or not isinstance(user,dict):raise ValueError()
        except (ValueError,KeyError,TypeError) as exc:
            raise FeishuError('authorization','无法核验原CLI身份和旧权限集合，请先检查原profile') from exc
        return value,user

    def check(self):
        before=self.status();cfg=self.manager.config()
        if not cfg:return before
        value,user=self._status(self.manager._client(cfg),online=True)
        oid=user.get('openId')
        if value['appId']!=cfg['app_id'] or oid and identity_key(value['brand'],value['appId'],oid)!=cfg['account_key']:
            raise FeishuError('identity','所引用CLI的账号已变化，旧SMM绑定未覆盖')
        scopes=user.get('scope')
        granted=sorted(set(scopes.split())) if isinstance(scopes,str) else None
        state=user.get('status','unknown')
        result={'state':state,'granted_scopes':granted,'missing_scopes':sorted(SCOPES-set(granted)) if granted is not None else None,'online_checked':True,'cli_version':VERSION}
        if state not in {'ready','needs_refresh'}:result['action']='在原profile修复授权后明确继续'
        elif result['missing_scopes']:result['action']='先确认应用开通缺少的读取权限，再用auth authorize补权'
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE');self.verify(con,before['binding_revision_token'])
            binding=con.execute('SELECT revision FROM feishu_binding_revision WHERE singleton=1').fetchone()[0]
            con.execute('INSERT OR REPLACE INTO feishu_auth_checked VALUES(1,?,?,?)',(binding,time.time(),json.dumps(result,ensure_ascii=False)))
        return self.status()

    def authorize(self, *, cli=None,config_dir=None,profile=None,expected_binding_revision=None,notify=None):
        before=self.status();bound=self.manager.config()
        if bound:
            if any(v is not None for v in (cli,config_dir,profile)):
                raise FeishuError('input','已有绑定时不能通过授权命令覆盖CLI引用')
            with self.db.connect() as con:self.verify(con,expected_binding_revision)
            proposal=bound
        else:
            if not cli:raise FeishuError('input','首次授权需要--cli指定官方原生可执行文件')
            path=Path(cli).expanduser();directory=Path(config_dir or os.environ.get('LARKSUITE_CLI_CONFIG_DIR') or '~/.lark-cli').expanduser()
            if not path.is_absolute() or not path.is_file() or not directory.is_absolute() or os.name=='nt' and path.suffix.lower()!='.exe':
                raise FeishuError('dependency','请核对官方CLI和既有配置目录的本机绝对路径')
            proposal={'cli':str(path.resolve()),'config_dir':str(directory.resolve()),'profile':profile}
        client=self.manager._client(proposal)
        value,user=self._status(client)
        if not proposal.get('profile'):
            proposal={**proposal,'profile':value['appId']};client=self.manager._client(proposal)
            checked,_=self._status(client)
            if checked['appId']!=value['appId']:raise FeishuError('identity','默认profile发生变化，未发起授权')
        old=user.get('scope')
        if not isinstance(old,str):
            if not bound and user.get('status')=='missing' and not user.get('openId'):
                old=''
            else:raise FeishuError('authorization','无法读取已有授权集合；请先核对原profile，不能以最小集合覆盖')
        old=set(old.split());requested=old|SCOPES
        if bound and user.get('openId') and identity_key(value['brand'],value['appId'],user['openId'])!=bound['account_key']:
            raise FeishuError('identity','请使用原绑定账号授权，不自动改绑')
        if requested<=old and user.get('status') in {'ready','needs_refresh'}:
            return dict(self.check() if bound else {'state':'already_authorized','cli_reference':{k:proposal.get(k) for k in ('cli','config_dir','profile')}},authorization_started=False)
        # v1.0.58's --no-wait contract is verified against its pinned official source.
        raw=client._run(['auth','login','--scope',' '.join(sorted(requested)),'--no-wait','--json'])
        try:
            pending=json.loads(raw);code=pending['device_code'];url=pending['verification_url'];expires=pending['expires_in']
            parsed=urlsplit(url)
            if not isinstance(code,str) or not code or parsed.scheme!='https' or not (parsed.hostname or '').endswith(('.feishu.cn','.larksuite.com')) or type(expires) is not int or not 0<expires<=900:raise ValueError()
        except (ValueError,KeyError,TypeError) as exc:
            raise FeishuError('protocol','官方CLI授权响应不完整；未复制任何凭据') from exc
        event={'event':'authorization_required','verification_url':url,'expires_in':expires,'instruction':'使用原账号在官方页面确认；完成后本命令会核验身份和权限。不要公开此临时链接。'}
        if notify:notify(event)
        else:print(json.dumps(event,ensure_ascii=False),file=sys.stderr,flush=True)
        client._run(['auth','login','--device-code',code,'--json'],timeout=expires)
        checked=client.inspect()
        if not requested<=set(checked['granted_scopes']):raise FeishuError('permission','官方CLI未保留所请求的完整旧权限集合，请核对原授权')
        if bound and checked['account_key']!=bound['account_key']:raise FeishuError('identity','授权账号与原绑定不符，SMM旧绑定保留')
        with self.db.connect() as con:self.verify(con,before['binding_revision_token'])
        return dict(self.check() if bound else {'state':'authorized','cli_reference':{k:proposal.get(k) for k in ('cli','config_dir','profile')},'next_action':'用feishu configure验证并绑定以上引用'},authorization_started=True)

    def disconnect(self,token):
        with self.db.connect() as con:
            con.execute('BEGIN IMMEDIATE');self.verify(con,token)
            cfg=self.manager.config(con)
            if cfg:
                con.execute('UPDATE feishu_sync_control SET enabled=0,revision=revision+1 WHERE account=?',(cfg['account_key'],))
                con.execute("UPDATE feishu_tasks SET cancel_requested=1,status=CASE WHEN status IN ('pending','running') THEN 'stopping' ELSE status END WHERE account=? AND status IN ('pending','running','failed','partial')",(cfg['account_key'],))
            con.execute('DELETE FROM feishu_configuration WHERE singleton=1')
            con.execute('UPDATE feishu_binding_revision SET revision=revision+1 WHERE singleton=1')
        self.manager.wake.set()
        return dict(self.status(),shared_cli_logged_out=False,archive_retained=True)
