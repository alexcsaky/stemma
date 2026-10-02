"""Helpers for the explorer job tests: a fake `claude` executable (the stubbed LLM), a workspace with only its own
trace folders, and a running `stemma serve` app with the job runner."""
from __future__ import annotations

import json
import os
import stat
import time
import urllib.error
import urllib.request
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "importers" / "otel_relay.json"
CLAIM = "Halvorsen survey: churn rate 37.4%"

FAKE_CLAUDE = r'''#!/usr/bin/env python3
"""Stub of `claude -p` for tests: answers every prompt with an empty JSON list (an empty mapping for `stemma map`),
reports FAKE_CLAUDE_USD notional dollars, can sleep FAKE_CLAUDE_SLEEP seconds, and records its pid."""
import json, os, sys, time
prompt = sys.stdin.read()
d = os.environ.get("FAKE_CLAUDE_PIDS")
if d:
    open(os.path.join(d, str(os.getpid())), "w").write(prompt[:200])
time.sleep(float(os.environ.get("FAKE_CLAUDE_SLEEP") or 0))
result = json.dumps({"mapping": {}, "notes": ["stub reply"]}) if "Mapping keys:" in prompt else "[]"
print(json.dumps({"type": "result", "is_error": False, "result": result,
                  "total_cost_usd": float(os.environ.get("FAKE_CLAUDE_USD") or 0.01),
                  "usage": {"input_tokens": len(prompt) // 4, "output_tokens": 2}}))
'''


def install_fake_claude(tmp: Path, monkeypatch) -> Path:
    """Put the stub first on PATH and keep the LLM cache and cost log inside `tmp` (never the real ones)."""
    from stemma import llm
    from stemma.explorer import estimate
    bindir = tmp / "bin"
    bindir.mkdir(exist_ok=True)
    exe = bindir / "claude"
    exe.write_text(FAKE_CLAUDE)
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    pids = tmp / "pids"
    pids.mkdir(exist_ok=True)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("STEMMA_LLM_CACHE", str(tmp / "llmcache"))
    monkeypatch.setenv("STEMMA_COSTS", str(tmp / "costs.jsonl"))
    monkeypatch.setenv("FAKE_CLAUDE_PIDS", str(pids))
    monkeypatch.setenv("FAKE_CLAUDE_USD", "0.01")
    monkeypatch.delenv("FAKE_CLAUDE_SLEEP", raising=False)
    monkeypatch.delenv("STEMMA_LLM_OFFLINE", raising=False)
    monkeypatch.setattr(llm, "CACHE_DIR", tmp / "llmcache")
    monkeypatch.setattr(llm, "COSTS", tmp / "costs.jsonl")
    monkeypatch.setattr(estimate, "_AVG", None)
    return pids


def start(tmp: Path):
    """A workspace that reads only its own ledgers/ and traceall/ folders, served with the job runner."""
    from stemma.explorer.server import start_server
    from stemma.explorer.workspace import Workspace
    root = tmp / "ws"
    root.mkdir(exist_ok=True)
    (root / "workspace.json").write_text(json.dumps({"created": "test", "sources": {"ledgers": [], "traceall": []}}))
    ws = Workspace(root)
    httpd, app = start_server(ws, run_jobs=True)
    return ws, httpd, app


def stop(httpd, app) -> None:
    app.runner.shutdown()
    httpd.shutdown()


def call(app, path: str, body=None):
    req = urllib.request.Request(app.base_url + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def wait(app, jid: str, statuses=("done", "failed", "cancelled", "interrupted"), timeout: float = 60) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        job = app.runner.get(jid)
        if job["status"] in statuses:
            return job
        time.sleep(0.1)
    raise AssertionError(f"job {jid} still {app.runner.get(jid)['status']} after {timeout} s")


def wait_all(app, timeout: float = 90) -> list[dict]:
    t0 = time.time()
    while time.time() - t0 < timeout:
        jobs = app.runner.list()
        if all(j["status"] not in ("queued", "running") for j in jobs):
            return jobs
        time.sleep(0.1)
    raise AssertionError("jobs still running")


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie (finished, not yet reaped) counts as gone
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
    except OSError:
        return False
