"""SPEC A11: optional Feishu configuration must not break install diagnostics."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from feishu_fixture import Rig
from smm_local import cli
from smm_local.core import Archive
from smm_local.feishu import Feishu
from smm_local.feishu_cli import FeishuCLI


@pytest.mark.parametrize("configured", [False, True], ids=["unconfigured", "configured"])
@pytest.mark.parametrize("service_ready", [False, True], ids=["service-unavailable", "ready-install"])
def test_doctor_reports_optional_feishu_without_probing_it(tmp_path, monkeypatch, capsys,
                                                         configured, service_ready):
    home = tmp_path / "独立诊断 home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    db = Archive(tmp_path / "诊断 archive.sqlite3")
    roots = [tmp_path / "codex", tmp_path / "claude"]
    for root in roots:
        root.mkdir()
    db.set_settings(codex_root=str(roots[0]), claude_root=str(roots[1]))
    manager = Feishu(db)
    if configured:
        rig = Rig(db, tmp_path / "controlled-cli")
        rig.configure()
        rig.choose("group-a")
        rig.sync(full=True)
    expected_config = manager.config()
    with db.connect() as con:
        before = {table: [tuple(row) for row in con.execute(f"SELECT * FROM {table}")]
                  for table in ("feishu_configuration", "feishu_sources", "feishu_tasks", "messages")}

    assert all(bool(rows) is configured for rows in before.values())

    # Installation probes use controlled Codex/MCP/service surfaces. No Feishu
    # executable or real user profile is used by the diagnostic invocation.
    manifest = home / ".local/share/smm-local/install.json"
    manifest.parent.mkdir(parents=True)
    mcp_path = str(home / "mcp entry")
    manifest.write_text(json.dumps({"mcp_path": mcp_path}), encoding="utf-8")
    skill = home / ".agents/skills/smm-search/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("synthetic installed skill", encoding="utf-8")
    agent_path = str(home / "synthetic-codex")
    calls = []

    def which(name):
        calls.append(("which", name))
        assert name in {"codex", "claude"}, "doctor must not discover the optional Feishu CLI"
        return agent_path if name == "codex" else None

    def run(argv, **kwargs):
        calls.append(("run", argv))
        assert argv == [agent_path, "mcp", "get", "smm-local"]
        return subprocess.CompletedProcess(argv, 0, mcp_path, "")

    def forbidden(*args, **kwargs):
        raise AssertionError("doctor must not inspect or synchronize the Feishu upstream")

    monkeypatch.setattr(cli.shutil, "which", which)
    monkeypatch.setattr(cli.subprocess, "run", run)
    monkeypatch.setattr(cli, "running_service", lambda archive:
                        {"url": "http://127.0.0.1:12345"} if service_ready else None)
    monkeypatch.setattr(FeishuCLI, "_run", forbidden)
    monkeypatch.setattr(Feishu, "_client", forbidden)
    monkeypatch.setattr(Feishu, "start", forbidden)
    monkeypatch.setattr(sys, "argv", ["smm", "--db", str(db.db_path), "doctor"])
    cli.main()
    output = capsys.readouterr()
    assert not output.err
    result = json.loads(output.out)
    assert result["database_ok"] is True
    assert result["sources"] == {"codex": True, "claude-code": True}
    assert result["agents"]["codex"] == {"installed": True, "mcp": True}
    assert result["skills"]["codex"] is True
    assert result["service_ok"] is service_ready
    assert result["ready"] is service_ready
    assert result["feishu"] == {"configured": configured}
    assert calls == [("which", "codex"), ("run", [agent_path, "mcp", "get", "smm-local"]),
                     ("which", "claude")]
    assert manager.config() == expected_config
    with db.connect() as con:
        after = {table: [tuple(row) for row in con.execute(f"SELECT * FROM {table}")]
                 for table in before}
    assert after == before
