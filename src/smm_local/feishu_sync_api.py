"""Local control endpoints share the CLI's policy and scheduling facades."""
import json
from typing import Literal

from fastapi import Request,Query
from fastapi.responses import Response
from pydantic import BaseModel,ConfigDict,StrictInt,Field

from .feishu_auth import Auth
from .feishu_policy import Policy
from .feishu_cli import FeishuError
from . import feishu_sync_errors as errors


class Empty(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)


class AutoStart(Empty):
    expected_revision:str=Field(max_length=4096)
    interval_seconds:StrictInt|None=None
    thread_check_seconds:StrictInt|None=None
    min_free_mib:StrictInt|None=None


class PolicySet(Empty):
    state:Literal['sync','paused','excluded']
    expected_revision:str=Field(max_length=4096)


class PolicyPreview(Empty):
    payload:dict|None=None
    excluded:list[dict]|None=None
    paused:list[dict]|None=None
    binding_revision_token:str=Field(max_length=4096)


class Confirm(Empty):
    preview_token:str=Field(max_length=4096)


class Disconnect(Empty):
    expected_binding_revision:str=Field(max_length=4096)


def register(app,manager,guard):
    policy,auth=Policy(manager),Auth(manager)
    def read(request,allowed=()):
        if set(request.query_params)-set(allowed):raise FeishuError('input','此入口不接受额外参数或身份覆盖')
        if not request.query_params:guard(request)

    @app.get('/api/feishu/auto/status')
    def auto_status(request:Request,source_id:str|None=None):
        read(request,('source_id',));return manager.auto_status(source_id)

    @app.post('/api/feishu/auto/start')
    def auto_start(body:AutoStart,request:Request):
        guard(request,control=True)
        result=manager.auto_start(body.expected_revision,**body.model_dump(exclude={'expected_revision'}))
        manager.start_worker();return result

    @app.post('/api/feishu/auto/stop')
    def auto_stop(body:Empty,request:Request):
        guard(request,control=True);return manager.auto_stop()

    @app.get('/api/feishu/policy')
    def policy_list(request:Request,state:Literal['sync','paused','excluded']|None=None):
        read(request,('state',));return policy.list(state)

    @app.patch('/api/feishu/policy/{source_id}')
    def policy_set(source_id:str,body:PolicySet,request:Request):
        guard(request,control=True);return policy.set(source_id,body.state,body.expected_revision)

    @app.get('/api/feishu/policy/export')
    def policy_export(request:Request):
        read(request)
        return Response(json.dumps(policy.export(),ensure_ascii=False).encode(),media_type='application/json',headers={'Content-Disposition':'attachment; filename="smm-feishu-private-policy.json"','Cache-Control':'no-store'})

    @app.post('/api/feishu/policy/import/preview')
    def policy_preview(body:PolicyPreview,request:Request):
        guard(request,control=True)
        with manager.db.connect() as con:auth.verify(con,body.binding_revision_token)
        if body.payload is not None:
            if body.excluded is not None or body.paused is not None:raise FeishuError('input','规范文件与旧名单不能混用')
            data=body.payload
        elif body.excluded is not None and body.paused is not None:data=policy.legacy(body.excluded,body.paused)
        else:raise FeishuError('input','需要规范策略文件，或两份旧名单')
        return policy.preview(data)

    @app.post('/api/feishu/policy/import/confirm')
    def policy_confirm(body:Confirm,request:Request):
        guard(request,control=True);return policy.confirm(body.preview_token)

    @app.get('/api/feishu/auth/status')
    def auth_status(request:Request):
        read(request);return auth.status()

    @app.post('/api/feishu/auth/check')
    def auth_check(body:Empty,request:Request):
        guard(request,control=True);return auth.check()

    @app.post('/api/feishu/auth/disconnect')
    def auth_disconnect(body:Disconnect,request:Request):
        guard(request,control=True);return auth.disconnect(body.expected_binding_revision)

    @app.get('/api/feishu/errors')
    def error_list(request:Request,source_id:str|None=None,task_id:str|None=None,unresolved:bool=False,limit:int=Query(20,ge=1,le=100)):
        read(request,('source_id','task_id','unresolved','limit'));return errors.listing(manager,source_id,task_id,unresolved,limit)

    @app.get('/api/feishu/errors/export')
    def error_export(request:Request):
        read(request)
        return Response(json.dumps(errors.export(manager),ensure_ascii=False).encode(),media_type='application/json',headers={'Content-Disposition':'attachment; filename="smm-feishu-diagnostics.json"','Cache-Control':'no-store'})

    @app.get('/api/feishu/errors/{error_id}')
    def error_show(error_id:str,request:Request):
        read(request);return errors.show(manager,error_id)
