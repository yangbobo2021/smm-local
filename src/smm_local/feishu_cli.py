"""Read-only business calls through the owner's official Feishu CLI.

Credentials and rotating refresh locks remain in the CLI's existing store.
Raw CLI errors are deliberately not propagated: they can contain credentials.
"""
from __future__ import annotations

import hashlib
import json
import random
import os
from pathlib import Path
import re
import subprocess
import time


SCOPES = frozenset({"im:chat:read", "im:message:readonly",
                    "im:message.group_msg:get_as_user", "im:message.p2p_msg:get_as_user",
                    "offline_access"})
VERSION = "1.0.58"


class FeishuError(ValueError):
    def __init__(self, code: str, message: str, *, retryable: bool = False, details=None):
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.details = dict(details or {})

    def result(self):
        return {"code": self.code, "message": str(self), **self.details}


def identity_key(brand, app_id, user_id):
    return hashlib.sha256(json.dumps([brand, app_id, user_id], separators=(",", ":")).encode()).hexdigest()


class FeishuCLI:
    def __init__(self, config: dict, *, runner=None, cancelled=None):
        self.config = dict(config)
        self.runner = runner or subprocess.run
        self.native_runner = runner is None
        self.cancelled = cancelled or (lambda: False)
        self.latest_identity = None

    def _stamp(self):
        try:
            p = Path(self.config["config_dir"]) / "config.json"
            s = p.stat()
            return (s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size)
        except OSError as exc:
            raise FeishuError("dependency", "无法读取所引用的CLI配置，请在本机终端检查配置目录") from exc

    def _run(self, args, *, profile=True, timeout=60):
        if self.cancelled():
            raise FeishuError("stopped", "飞书任务已中止或服务正在停止")
        command = [self.config["cli"]]
        if profile and self.config.get("profile"):
            command.extend(["--profile", self.config["profile"]])
        command.extend(args)
        env = {**os.environ, "LARKSUITE_CLI_CONFIG_DIR": self.config["config_dir"]}
        if self.config.get("log_dir"):
            env["LARKSUITE_CLI_LOG_DIR"] = self.config["log_dir"]
        details = {'exit_code':None,'signal':None}
        def failure(code, message, *, retryable=False):
            return FeishuError(code,message,retryable=retryable,details=details)
        try:
            if self.native_runner:
                from .feishu_process import run, Cancelled
                try:p=run(command,env=env,cancelled=self.cancelled,timeout=timeout)
                except Cancelled as exc:raise failure('stopped','飞书读取已停止，未发布晚到响应') from exc
            else:
                p = self.runner(command, stdin=subprocess.DEVNULL, capture_output=True,
                                env=env, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise failure("network", "飞书CLI读取超时，已保留进度", retryable=True) from exc
        except OSError as exc:
            raise failure("dependency", "无法执行配置的飞书CLI，请检查绝对路径及当前用户权限") from exc
        details.update(exit_code=p.returncode,signal=-p.returncode if p.returncode < 0 else None,
                       stdout_bytes=len(p.stdout),stderr_bytes=len(p.stderr),
                       stdout_sha256=hashlib.sha256(p.stdout).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr).hexdigest())
        self.last_execution = dict(details)
        try:
            stdout = p.stdout.decode("utf-8")
            stderr = p.stderr.decode("utf-8")
        except UnicodeError as exc:
            raise failure("protocol", "飞书CLI没有返回有效UTF-8输出") from exc
        if p.returncode:
            remote_error = {}
            for stream in (stderr, stdout):
                try:
                    error = json.loads(stream).get("error", {})
                    if isinstance(error, dict) and error:
                        remote_error = error
                        break
                except (ValueError, AttributeError):
                    pass
            code = str(remote_error.get("code") or "")
            if code.isdecimal() and len(code)<=20:details['platform_code']=code
            category = remote_error.get('type')
            if isinstance(category,str) and category in {'network','authentication','authorization','config','api','validation','internal'}:details['remote_type']=category
            subtype = remote_error.get('subtype')
            if isinstance(subtype,str) and subtype in {'rate_limit','unknown','invalid_argument','token_expired','insufficient_scope','permission_denied','identity_not_found','connection_error','timeout'}:details['remote_subtype']=subtype
            for field in ('http_status','status_code'):
                value=remote_error.get(field)
                if type(value) is int and 100<=value<=599:details['http_status']=value
            value=remote_error.get('retry_after')
            if type(value) in (int,float) and 0<=value<2**31:details['retry_after']=value
            if code in {"230001"}:
                raise failure("pagination", "飞书分页已失效，将从已记录范围重新读取")
            if code in {"230002", "230099", "99991672", "99991679"}:
                raise failure("permission", "飞书拒绝读取，请检查当前账号和所选会话权限")
            if code in {"99991663", "99991664", "99991668", "99991669", "20037", "20064", "20073"}:
                raise failure("authorization", "飞书授权不可用，请在配置的CLI中重新授权")
            if code in {"99991400", "99991401", "99991403", "429"}:
                raise failure("rate_limit", "飞书读取受到限流，已保留进度", retryable=True)
            # Official CLI 1.0.58 uses type/subtype for local failures; code
            # only carries upstream numeric errors and may be absent.
            category = remote_error.get("type")
            if category == "network":
                raise failure("network", "飞书CLI网络读取失败，已保留进度",
                                  retryable=remote_error.get("retryable") is True)
            if category == "authentication":
                raise failure("authorization", "飞书授权不可用，请在配置的CLI中重新授权")
            if category == "authorization":
                raise failure("permission", "飞书拒绝读取，请检查当前账号和所选会话权限")
            if category == "config":
                raise failure("dependency", "飞书CLI配置不可用，请在本机终端检查原配置目录和profile")
            if category == "api" and remote_error.get("subtype") == "rate_limit":
                raise failure("rate_limit", "飞书读取受到限流，已保留进度", retryable=True)
            raise failure("upstream", "飞书CLI读取失败，已保留进度；请检查授权、网络和会话可读性")
        return stdout

    def inspect(self):
        before = self._stamp()
        version = self._run(["--version"], profile=False)
        if not re.search(r"\b1\.0\.58\b", version):
            raise FeishuError("dependency", "首版已验证的官方CLI版本为1.0.58，请确认所配置的版本")
        try:
            info = json.loads(self._run(["auth", "status", "--json"]))
            user = info["identities"]["user"]
            brand, app, user_id = info["brand"], info["appId"], user["openId"]
            scopes = set(user.get("scope", "").split())
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise FeishuError("authorization", "无法核验CLI用户身份，请先在终端完成官方CLI配置和授权") from exc
        if not all(isinstance(v, str) and v for v in (brand, app, user_id)) or brand != "feishu":
            raise FeishuError("identity", "需要可核验的飞书用户身份，不能以机器人或其他平台代替")
        if user.get("status") not in {"ready", "needs_refresh"}:
            raise FeishuError("authorization", "飞书用户授权不可用，请在配置的CLI中重新授权")
        if not SCOPES <= scopes:
            raise FeishuError("permission", "缺少飞书群聊、单聊、目录读取或offline_access权限，请按接入说明授权")
        account = identity_key(brand, app, user_id)
        if self.config.get("account_key") and account != self.config["account_key"]:
            raise FeishuError("identity", "绑定profile的账号已变化，请明确重新接入；旧快照仍可读取")
        if self._stamp() != before:
            raise FeishuError("conflict", "检查期间CLI配置发生变化，请重试")
        self.latest_identity = {"account_key": account, "app_id": app, "user_id": user_id,
                                "user_name": str(user.get("userName") or user_id),
                                "brand": brand, "auth_state": user["status"], "cli_version": VERSION, "granted_scopes": sorted(scopes)}
        return dict(self.latest_identity)

    def call(self, args):
        for attempt in range(4):
            execution = None
            try:
                if getattr(self,'before_request',None):self.before_request(args)
                self.inspect()
                before = self._stamp()
                raw = self._run(args)
                execution=dict(self.last_execution)
                if self._stamp() != before:
                    raise FeishuError("identity", "读取期间CLI配置发生变化，未提交本页，请重新检查账号")
                self.inspect()
                value = json.loads(raw)
                if value.get("ok") is not True or value.get("identity") != "user" or not isinstance(value.get("data"), dict):
                    raise FeishuError("protocol", "飞书CLI未返回可核验的用户读取结果", details=execution)
                if getattr(self,'on_success',None):self.on_success(args)
                return value["data"]
            except (json.JSONDecodeError, TypeError, AttributeError) as exc:
                raise FeishuError("protocol", "飞书CLI返回无效结构化结果", details=execution) from exc
            except FeishuError as exc:
                if getattr(self,'on_failure',None) and self.on_failure(args,exc) is False:
                    raise
                maximum = 3 if exc.retryable else 1 if exc.code=='upstream' else 0
                if attempt >= maximum:
                    exc.details.update(request_attempts=attempt+1,last_retry_at=time.time() if attempt else None)
                    raise
                retry_after=exc.details.get('retry_after')
                delay=retry_after if type(retry_after) in (int,float) and 0<=retry_after<2**31 else 2**attempt+random.uniform(0,.1)
                deadline = time.monotonic() + delay
                while time.monotonic() < deadline:
                    if self.cancelled():
                        raise FeishuError("stopped", "飞书任务已中止")
                    time.sleep(0.05)

    def chats(self, token=None, limit=20):
        args = ["im", "+chat-list", "--as", "user", "--types", "group,p2p",
                "--sort", "create_time", "--page-size", str(limit), "--format", "json"]
        if token:
            args += ["--page-token", token]
        data = self.call(args)
        rows = data.get("chats")
        if not isinstance(rows, list) or type(data.get("has_more")) is not bool:
            raise FeishuError("protocol", "飞书会话目录缺少分页或类型信息")
        items = []
        for row in rows:
            if not isinstance(row, dict):
                raise FeishuError("protocol", "飞书会话目录条目无效")
            kind = row.get("chat_mode")
            # Feishu topic groups are groups too, with threads as their main UI.
            if kind == "topic":
                kind = "group"
            if kind == "p2p" and row.get("p2p_target_type") != "user":
                continue
            if kind not in {"group", "p2p"} or not isinstance(row.get("chat_id"), str):
                raise FeishuError("protocol", "无法确认飞书会话类型，未纳入")
            items.append({"chat_id": row["chat_id"], "name": str(row.get("name") or row["chat_id"]), "kind": kind})
        return {"items": items, "has_more": data["has_more"], "page_token": data.get("page_token")}

    def messages(self, kind, container, token=None, upper_ms=None, *, lower_ms=0, sort_type='ByCreateTimeAsc'):
        params = {"container_id_type": kind, "container_id": container,
                  "sort_type": sort_type, "page_size": 50,
                  "card_msg_content_type": "user_card_content"}
        if kind == "chat" and upper_ms is not None:
            params.update(start_time=str(lower_ms // 1000), end_time=str(upper_ms // 1000 + 1))
        if token:
            params["page_token"] = token
        data = self.call(["api", "GET", "/open-apis/im/v1/messages", "--as", "user",
                          "--params", json.dumps(params, separators=(",", ":"))])
        if not isinstance(data.get("items"), list) or type(data.get("has_more")) is not bool:
            raise FeishuError("protocol", "飞书历史返回缺少消息或分页信息")
        return data

    def message(self, message_id):
        from urllib.parse import quote
        data = self.call(["api", "GET", "/open-apis/im/v1/messages/" + quote(message_id, safe=""), "--as", "user",
                          "--params", '{"card_msg_content_type":"user_card_content"}'])
        rows = data.get("items", [])
        if len(rows) != 1 or rows[0].get("message_id") != message_id:
            raise FeishuError("unverified", "无法核验指定消息的当前状态")
        return rows[0]
