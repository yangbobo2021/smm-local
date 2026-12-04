"""Explicit scope-union authorization uses controlled CLI envelopes only."""
import json
import subprocess

import pytest

from smm_local.core import Archive
from smm_local.feishu_auth import Auth
from smm_local.feishu_cli import FeishuError,SCOPES
from feishu_fixture import Rig,respond


class AuthRig(Rig):
    fresh=False
    unknown_scope=False
    grant_user=None

    def runner(self,command,**kwargs):
        args=command[1:]
        if args[:1]==['--profile']:args=args[2:]
        if args[:2]==['auth','status']:
            self.calls.append(list(command))
            normalized=[x for x in command[1:] if x!='--verify']
            code,out,err=respond(self.state,normalized)
            value=json.loads(out)
            if self.fresh:value['identities']['user']={'status':'missing'}
            elif self.unknown_scope:value['identities']['user'].pop('scope')
            return subprocess.CompletedProcess(command,code,json.dumps(value).encode(),err)
        if args[:2]==['auth','login']:
            self.calls.append(list(command))
            if '--no-wait' in args:
                self.requested=set(args[args.index('--scope')+1].split())
                return subprocess.CompletedProcess(command,0,b'{"device_code":"synthetic-device-only","verification_url":"https://accounts.feishu.cn/synthetic-authorization","expires_in":300}',b'')
            assert args==['auth','login','--device-code','synthetic-device-only','--json']
            self.state['scopes']=' '.join(sorted(self.requested));self.fresh=False
            if self.grant_user:self.state['user']=self.grant_user
            return subprocess.CompletedProcess(command,0,b'{"event":"authorization_success"}',b'')
        return super().runner(command,**kwargs)


def test_authorization_union_preserves_shared_grants_and_does_not_resume(tmp_path):
    rig=AuthRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile')
    rig.state['scopes']+=' drive:drive:readonly'
    rig.configure();rig.choose('human-dm')
    auth=Auth(rig.manager)
    rig.state['scopes']=' '.join(sorted((SCOPES-{'offline_access'})|{'drive:drive:readonly'}))
    token=auth.status()['binding_revision_token'];events=[]
    result=auth.authorize(expected_binding_revision=token,notify=events.append)
    assert rig.requested==SCOPES|{'drive:drive:readonly'}
    assert result['state']=='ready' and result['missing_scopes']==[] and result['authorization_started'] is True
    assert len(events)==1 and events[0]['event']=='authorization_required' and 'device_code' not in events[0]
    assert rig.manager.auto_status()['enabled'] is False
    before=len([c for c in rig.calls if 'login' in c])
    assert auth.authorize(expected_binding_revision=auth.status()['binding_revision_token'])['authorization_started'] is False
    assert len([c for c in rig.calls if 'login' in c])==before
    assert rig.manager.config()['account_key']


def test_unknown_old_scopes_wrong_account_and_cancel_never_replace_binding(tmp_path):
    rig=AuthRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.configure()
    auth=Auth(rig.manager);old=rig.manager.config();token=auth.status()['binding_revision_token']
    rig.unknown_scope=True
    with pytest.raises(FeishuError,match='已有授权'):auth.authorize(expected_binding_revision=token)
    assert not any('login' in c for c in rig.calls)
    rig.unknown_scope=False;rig.state['scopes']=' '.join(sorted(SCOPES-{'offline_access'}))
    def cancel(_):raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):auth.authorize(expected_binding_revision=token,notify=cancel)
    assert rig.manager.config()==old
    rig.grant_user='synthetic-other-user'
    with pytest.raises(FeishuError,match='账号|profile'):auth.authorize(expected_binding_revision=token,notify=lambda _:None)
    assert rig.manager.config()==old


def test_first_authorization_and_disconnect_keep_shared_cli_and_monotonic_binding(tmp_path):
    rig=AuthRig(Archive(tmp_path/'archive.sqlite3'),tmp_path/'profile');rig.fresh=True
    auth=Auth(rig.manager)
    result=auth.authorize(cli=__import__('sys').executable,config_dir=str(rig.directory),notify=lambda _:None)
    assert result['state']=='authorized' and rig.manager.config() is None
    assert rig.requested==SCOPES
    rig.configure();source=rig.choose('human-dm')[0];rig.sync()
    token=auth.status()['binding_revision_token'];policy=rig.manager.policy_list()
    assert auth.disconnect(token)['shared_cli_logged_out'] is False
    assert rig.manager.config() is None and rig.db.read(source['conversation_id'])['messages']
    assert not any('logout' in c for c in rig.calls)
    rig.configure()
    assert rig.manager.policy_list()[0]['state']==policy[0]['state']
    with pytest.raises(FeishuError,match='版本'):auth.disconnect(token)
