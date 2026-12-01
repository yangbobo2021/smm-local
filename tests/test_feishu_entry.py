"""Public-entry baseline for the Feishu user journey."""
import json
import os
import subprocess
import sys

from fastapi.testclient import TestClient
from smm_local.api import create_app
from smm_local.core import Archive


# TC-009-ENTRY: a fresh archive must expose a safe, readable unconfigured state.
def test_feishu_unconfigured_entry(tmp_path):
    path = tmp_path / "独立飞书 archive.sqlite3"
    env = {**os.environ, "PYTHONPATH": "src", "PYTHONUTF8": "1"}
    result = subprocess.run(
        [sys.executable, "-m", "smm_local.cli", "--db", str(path), "feishu", "status"],
        env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stderr
    state = json.loads(result.stdout)
    assert state["configured"] is False
    assert state["sources"] == []
    assert state["project"] is None
    db = Archive(path)
    with TestClient(create_app(db, auto_sync=False, sync_on_start=False)) as client:
        response = client.get("/api/feishu/status")
        assert response.status_code == 200
        assert response.json()["configured"] is False
        assert response.json()["sources"] == []
        assert response.json()["project"] is None
        assert client.get("/api/projects").status_code == 200
