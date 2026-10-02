"""Explorer jobs (phase 2) through the HTTP API, with a stubbed LLM (a fake `claude` on PATH): load logs, map with a
person confirming, validate, ingest, discover, trace, trace-all; recipe.log equivalence; estimates and spend;
cancellation; budgets; plain errors; refresh without a restart; server-sent events; restart recovery."""
import json
import shlex
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from jobs_util import CLAIM, FIXTURE, call, install_fake_claude, pid_alive, start, stop, wait, wait_all


@pytest.fixture
def served(tmp_path, monkeypatch):
    pids = install_fake_claude(tmp_path, monkeypatch)
    ws, httpd, app = start(tmp_path)
    yield ws, app, pids
    stop(httpd, app)


def _import(app, name="relay"):
    code, r = call(app, "/api/jobs", {"kind": "import", "params": {"log": str(FIXTURE), "name": name}})
    assert code == 200, r
    assert [f["kind"] for f in r["follow_ups"]] == ["ingest"]
    jobs = wait_all(app)
    assert all(j["status"] == "done" for j in jobs), [(j["kind"], j["error"]) for j in jobs]
    return r


def _recipe_commands(ws) -> list[str]:
    lines = (ws.root / "recipe.log").read_text().splitlines()
    return [ln.split("  ", 1)[1].split("   # job ")[0] for ln in lines if "  python -m stemma " in ln]


def test_import_ingest_trace_rules_only_appears_without_restart(served):
    ws, app, _ = served
    _import(app)
    code, ds = call(app, "/api/datasets")
    assert [d["name"] for d in ds["datasets"]] == ["relay"] and ds["datasets"][0]["events"] == 29
    assert call(app, "/api/swarms")[1]["swarms"] == []
    code, pv = call(app, "/api/jobs/preview", {"kind": "trace", "params": {"dataset": "relay", "describe": CLAIM, "no_llm": True}})
    assert code == 200 and pv["estimate"]["llm"] is False and pv["estimate"]["usd_high"] == 0
    code, r = call(app, "/api/jobs", {"kind": "trace", "params": {"dataset": "relay", "describe": CLAIM, "no_llm": True}})
    job = wait(app, r["job"]["id"])
    assert job["status"] == "done", job["error"]
    assert job["command"] == pv["command"]
    assert [s["name"] for s in job["stages"]] == ["loading events", "finding mentions", "inferring parents"]
    assert job["result"]["mentions"] == 7 and job["spent"]["calls"] == 0
    # the new trace is in the explorer at once, with its fixed default view and the job's command as its recipe
    swarms = call(app, "/api/swarms")[1]["swarms"]
    assert [(s["swarm"], s["claims"]) for s in swarms] == [("relay", 1)]
    claim = job["outputs"]["claim"]
    code, info = call(app, f"/api/claim?swarm=relay&claim={claim}")
    assert code == 200 and info["row"]["mentions"] == 7 and info["command"] == job["command"]
    code, view = call(app, f"/api/view?swarm=relay&claim={claim}&id=default")
    assert code == 200 and view["kind"] == "fixed" and view["layout"]


def test_recipe_lines_are_the_exact_commands_and_reproduce_the_results(served, tmp_path):
    ws, app, _ = served
    _import(app)
    code, r = call(app, "/api/jobs", {"kind": "trace", "params": {"dataset": "relay", "describe": CLAIM, "no_llm": True}})
    job = wait(app, r["job"]["id"])
    cmds = _recipe_commands(ws)
    jobs = {j["command"] for j in app.runner.list()}
    assert len(cmds) == 3 and set(cmds) == jobs
    # paste the trace line into a terminal (output redirected): the same ledger, apart from its creation time
    argv = shlex.split(cmds[-1])
    out = tmp_path / "again.jsonl"
    argv[argv.index("--out") + 1] = str(out)
    subprocess.run([sys.executable] + argv[1:], check=True, capture_output=True)
    strip = lambda p: [{k: v for k, v in json.loads(ln).items() if k != "created"} for ln in Path(p).read_text().splitlines()]
    assert strip(out) == strip(job["result"]["ledger"])


def test_trace_with_stubbed_llm_estimate_then_spend(served):
    ws, app, pids = served
    _import(app)
    params = {"dataset": "relay", "describe": CLAIM, "default_views": False}
    code, pv = call(app, "/api/jobs/preview", {"kind": "trace", "params": params})
    est = pv["estimate"]
    assert est["llm"] and est["prompts_low"] >= 1 and est["usd_high"] > 0
    assert "--no-llm" not in pv["command"]
    code, r = call(app, "/api/jobs", {"kind": "trace", "params": params})
    job = wait(app, r["job"]["id"])
    assert job["status"] == "done", job["error"]
    sp = job["spent"]
    stub_calls = len(list(pids.iterdir()))
    assert sp["calls"] == stub_calls >= 1
    assert sp["usd"] == pytest.approx(0.01 * stub_calls)
    assert sp["by_model"]["haiku"]["calls"] == stub_calls
    assert est["prompts_low"] <= sp["calls"] <= est["prompts_high"]
    # a second identical run answers from the cache: free, and the estimate says so first
    code, r2 = call(app, "/api/jobs", {"kind": "trace", "params": params})
    job2 = wait(app, r2["job"]["id"])
    assert job2["spent"]["calls"] == 0 and job2["spent"]["cached"] == stub_calls
    assert "$0.0" in (ws.root / "recipe.log").read_text()


def test_map_draft_person_confirms_then_convert_and_ingest(served, tmp_path):
    ws, app, _ = served
    log = tmp_path / "flat.jsonl"
    rows = [{"msg_id": f"m{i}", "when": f"2026-09-0{1 + i // 3}T10:0{i % 3}:00Z", "who": ["ana", "ben", "cy"][i % 3],
             "room": "lab", "body": f"Per the Halvorsen survey churn was {37 + i % 2}% in Q3 (note {i})"} for i in range(9)]
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    code, r = call(app, "/api/jobs", {"kind": "map", "params": {"sample": str(log), "name": "flat"}})
    job = wait(app, r["job"]["id"])
    # the stub proposes an empty mapping: the draft fails its checks and stays unconfirmed (exit code 1, reported)
    assert job["status"] == "failed" and "MISSING" in job["error"]
    assert job["result"]["confirmed"] is False and job["spent"]["calls"] == 1
    code, m = call(app, "/api/mapping?name=flat")
    assert "confirmed: false" in m["yaml"]
    # convert refuses an unconfirmed mapping
    code, r = call(app, "/api/jobs", {"kind": "convert", "params": {"log": str(log), "name": "flat", "ingest": False}})
    bad = wait(app, r["job"]["id"])
    assert bad["status"] == "failed" and "unconfirmed draft" in bad["error"]
    # the person writes the mapping in the review box, saves and confirms
    text = "id: msg_id\ntime: when\nsender: who\ntext: body\nchannel: room\nswarm: flat\n"
    assert call(app, "/api/mapping", {"name": "flat", "yaml": text})[0] == 200
    code, r = call(app, "/api/jobs", {"kind": "map-confirm", "params": {"sample": str(log), "name": "flat"}})
    conf = wait(app, r["job"]["id"])
    assert conf["status"] == "done" and conf["result"]["confirmed"] is True and conf["spent"]["calls"] == 0
    assert "confirmed: true" in call(app, "/api/mapping?name=flat")[1]["yaml"]
    code, r = call(app, "/api/jobs", {"kind": "convert", "params": {"log": str(log), "name": "flat"}})
    jobs = [wait(app, x["id"]) for x in [r["job"]] + r["follow_ups"]]
    assert [(j["kind"], j["status"]) for j in jobs] == [("convert", "done"), ("ingest", "done")], [j["error"] for j in jobs]
    assert "flat" in [d["name"] for d in call(app, "/api/datasets")[1]["datasets"]]
    assert "# edited the mapping" in (ws.root / "recipe.log").read_text()


def test_validate_discover_and_trace_all(served):
    ws, app, _ = served
    _import(app)
    code, r = call(app, "/api/jobs", {"kind": "validate", "params": {"folder": str(ws.root / "swarms" / "relay")}})
    v = wait(app, r["job"]["id"])
    assert v["status"] == "done" and v["result"]["valid"] is True
    code, r = call(app, "/api/jobs", {"kind": "discover", "params": {"dataset": "relay", "min_agents": 2}})
    d = wait(app, r["job"]["id"])
    assert d["status"] == "done", d["error"]
    out = call(app, f"/api/jobs/output?id={d['id']}")[1]
    assert out["kind"] == "discover" and isinstance(out["candidates"], list)
    code, r = call(app, "/api/jobs", {"kind": "trace-all", "params": {"dataset": "relay", "no_llm": True}})
    ta = wait(app, r["job"]["id"])
    assert ta["status"] == "done", ta["error"]
    assert ta["result"]["claims_traced"] >= 1
    names = [s["name"] for s in ta["stages"]]
    assert names[0] == "loading events" and "tracing claims" in names
    swarm = call(app, "/api/swarm?swarm=relay")[1]
    assert swarm["claims"] == ta["result"]["claims_traced"]


def test_trace_all_with_llm_estimate_counts_cached_extraction(served):
    ws, app, pids = served
    _import(app)
    p = {"dataset": "relay", "no_llm": False}
    est = call(app, "/api/jobs/preview", {"kind": "trace-all", "params": p})[1]["estimate"]
    extract = est["stages"][0]
    assert extract["prompts_low"] == extract["prompts_high"] >= 1 and extract["cached"] == 0
    job = wait(app, call(app, "/api/jobs", {"kind": "trace-all", "params": p})[1]["job"]["id"])
    assert job["status"] == "done", job["error"]
    assert job["spent"]["by_model"]["haiku"]["calls"] == extract["prompts_high"]
    again = call(app, "/api/jobs/preview", {"kind": "trace-all", "params": p})[1]["estimate"]["stages"][0]
    assert again["prompts_high"] == 0 and again["cached"] == extract["prompts_high"]


def test_cancel_running_job_kills_its_llm_calls(served, monkeypatch):
    ws, app, pids = served
    _import(app)
    monkeypatch.setenv("FAKE_CLAUDE_SLEEP", "60")
    q = app.runner.broker.subscribe()
    code, r = call(app, "/api/jobs", {"kind": "trace-all", "params": {"dataset": "relay"}})
    jid = r["job"]["id"]
    t0 = time.time()
    while not list(pids.iterdir()):  # the job is inside an LLM call
        assert time.time() - t0 < 30, "no LLM call started"
        time.sleep(0.1)
    # the browser was told which stage it is in, although nothing has changed since (no update held back)
    time.sleep(0.5)
    seen = []
    while not q.empty():
        ev, d = q.get_nowait()
        if ev == "job" and d["id"] == jid and d["stage"]:
            seen.append(d["stage"]["name"])
    assert seen and seen[-1].startswith("extracting statements"), seen
    running = [int(p.name) for p in pids.iterdir()]
    assert all(pid_alive(x) for x in running)
    code, c = call(app, "/api/jobs/cancel", {"id": jid})
    assert code == 200 and c["cancel_requested"]
    job = wait(app, jid, timeout=15)
    assert job["status"] == "cancelled" and job["error"] == "cancelled by the researcher"
    assert time.time() - t0 < 30
    t1 = time.time()
    while any(pid_alive(x) for x in running) and time.time() - t1 < 8:
        time.sleep(0.1)
    assert not any(pid_alive(x) for x in running), "claude -p calls survived the cancel"
    assert f"# job {jid} cancelled" in (ws.root / "recipe.log").read_text()
    assert not (ws.root / "traceall" / "relay" / "claims.jsonl").exists()


def test_cancel_queued_job_skips_its_follow_ups(served, monkeypatch):
    ws, app, _ = served
    monkeypatch.setenv("FAKE_CLAUDE_SLEEP", "60")
    # hold the queue with a slow map job, then queue an import (with its ingest) behind it
    flat = ws.root / "sample.jsonl"
    flat.write_text(json.dumps({"id": 1, "ts": "2026-09-01T10:00:00Z", "who": "a", "text": "x"}) + "\n")
    blockers = [call(app, "/api/jobs", {"kind": "map", "params": {"sample": str(flat), "name": f"slow{i}"}})[1]["job"]["id"]
                for i in range(2)]
    code, r = call(app, "/api/jobs", {"kind": "import", "params": {"log": str(FIXTURE), "name": "later"}})
    imp, ing = r["job"]["id"], r["follow_ups"][0]["id"]
    assert app.runner.get(imp)["status"] == "queued" and app.runner.get(ing)["after"] == [imp]
    call(app, "/api/jobs/cancel", {"id": imp})
    assert wait(app, imp)["status"] == "cancelled"
    skipped = wait(app, ing, timeout=10)
    assert skipped["status"] == "cancelled" and skipped["error"].startswith(f"skipped: job {imp}")
    for b in blockers:
        call(app, "/api/jobs/cancel", {"id": b})
    wait_all(app, timeout=20)


def test_budget_stops_a_job_that_spends_too_much(served, monkeypatch):
    ws, app, _ = served
    _import(app)
    monkeypatch.setenv("FAKE_CLAUDE_USD", "0.4")
    code, r = call(app, "/api/jobs", {"kind": "trace-all", "params": {"dataset": "relay"}, "budget_usd": 0.5})
    job = wait(app, r["job"]["id"])
    assert job["status"] == "cancelled" and "over the budget of $0.50" in job["error"]
    assert job["spent"]["usd"] > 0.5


def test_errors_are_plain(served, tmp_path):
    ws, app, _ = served
    # refused before running: unknown dataset, bad name, missing file, Operon
    for kind, params, msg in [
            ("trace", {"dataset": "nope", "describe": "x"}, "no event table called 'nope'"),
            ("import", {"log": str(FIXTURE), "name": "bad name!"}, "name: use 1 to 60"),
            ("import", {"log": str(tmp_path / "missing.json"), "name": "x"}, "no such file"),
            ("import", {"log": str(FIXTURE), "name": "operon_run"}, "out of scope"),
            ("nonsense", {}, "unknown job kind")]:
        code, r = call(app, "/api/jobs", {"kind": kind, "params": params})
        assert code == 400 and msg in r["error"], (kind, r)
    # failed while running: the command's own message, not a traceback
    empty = tmp_path / "notaswarm"
    empty.mkdir()
    job = wait(app, call(app, "/api/jobs", {"kind": "validate", "params": {"folder": str(empty)}})[1]["job"]["id"])
    assert job["status"] == "failed" and job["error"].startswith("FAIL  agents: missing (required)")
    job = wait(app, call(app, "/api/jobs", {"kind": "import", "params": {"log": str(FIXTURE), "name": "x", "format": "crewai"}})[1]["job"]["id"])
    assert job["status"] == "failed" and "Traceback" not in job["error"] and job["error"]
    log = call(app, f"/api/jobs/log?id={job['id']}")[1]
    assert log["lines"][0].startswith("$ python -m stemma import crewai")
    # its ingest follow-up was skipped, saying why
    follow = app.runner.get(job["parent_of"][0])
    assert follow["status"] == "cancelled" and "failed" in follow["error"]


def test_server_sent_events_stream_jobs_logs_and_new_traces(served):
    ws, app, _ = served
    events, ready = [], threading.Event()

    def listen():
        with urllib.request.urlopen(app.base_url + "/api/events", timeout=60) as r:
            ev = None
            for raw in r:
                line = raw.decode().rstrip("\n")
                if line.startswith("event: "):
                    ev = line[7:]
                elif line.startswith("data: "):
                    events.append((ev, json.loads(line[6:])))
                    if ev == "hello":
                        ready.set()
                    d = events[-1][1]
                    if ev == "job" and d.get("kind") == "trace" and d.get("status") == "done":
                        return
    t = threading.Thread(target=listen, daemon=True)
    t.start()
    assert ready.wait(10)
    _import(app)
    call(app, "/api/jobs", {"kind": "trace", "params": {"dataset": "relay", "describe": CLAIM, "no_llm": True}})
    t.join(30)
    kinds = [e for e, _ in events]
    assert kinds[0] == "hello" and "log" in kinds
    statuses = [d["status"] for e, d in events if e == "job" and d["kind"] == "trace"]
    assert statuses[0] == "queued" and statuses[-1] == "done" and "running" in statuses
    # the explorer is refreshed (workspace event) before the job reads as done
    ws_ev = [d for e, d in events if e == "workspace"]
    assert len(ws_ev) == 1 and ws_ev[0]["swarm"] == "relay" and kinds.index("workspace") < len(kinds) - 1
    jid = ws_ev[0]["job"]
    logs = [d for e, d in events if e == "log" and d["id"] == jid]
    assert [d["n"] for d in logs] == list(range(len(logs))) and logs[0]["line"].startswith("$ python -m stemma trace")


def test_restart_marks_running_jobs_interrupted_and_keeps_history(tmp_path, monkeypatch):
    from stemma.explorer.jobs import JobManager
    install_fake_claude(tmp_path, monkeypatch)
    ws, httpd, app = start(tmp_path)
    _import(app)
    done = {j["id"] for j in app.runner.list()}
    stop(httpd, app)
    jd = ws.root / "jobs" / "20990101-000000-abcdef"
    jd.mkdir(parents=True)
    (jd / "job.json").write_text(json.dumps({"id": jd.name, "kind": "trace", "title": "Trace one claim", "status": "running",
                                             "created": "2099-01-01T00:00:00Z", "started": "2099-01-01T00:00:01Z",
                                             "spent": {"usd": 0, "calls": 0, "cached": 0, "by_model": {}}}))
    m = JobManager(ws)
    try:
        assert m.get(jd.name)["status"] == "interrupted" and "stopped while this job was running" in m.get(jd.name)["error"]
        assert {j["id"] for j in m.list()} == done | {jd.name}
        assert all(m.get(j)["status"] == "done" for j in done)
    finally:
        m.shutdown()


def test_cross_site_posts_are_refused(served):
    ws, app, _ = served
    req = lambda headers: urllib.request.Request(app.base_url + "/api/jobs", method="POST", headers=headers,
                                                 data=json.dumps({"kind": "validate", "params": {"folder": "/tmp"}}).encode())
    for headers in ({"Content-Type": "text/plain"},  # what a cross-site form or no-preflight fetch can send
                    {"Content-Type": "application/json", "Origin": "http://evil.example"},
                    {"Content-Type": "application/json", "Host": "evil.example"}):  # DNS rebinding
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req(headers))
        assert e.value.code == 403
    assert app.runner.list() == []


def test_one_job_runner_per_workspace(served):
    from stemma.explorer.server import start_server
    ws, app, _ = served
    h2, app2 = start_server(ws, run_jobs=True)  # a second `stemma serve` on the same folder
    try:
        assert app2.runner is None
        code, r = call(app2, "/api/jobs")
        assert code == 400 and "another `stemma serve` (pid" in r["error"]
        assert call(app2, "/api/swarms")[0] == 200  # exploring still works
    finally:
        h2.shutdown()


def test_render_servers_do_not_touch_the_job_queue(tmp_path, monkeypatch):
    """`stemma views` starts its own server on the workspace; it must not mark the live jobs as interrupted."""
    from stemma.explorer.server import start_server
    install_fake_claude(tmp_path, monkeypatch)
    ws, httpd, app = start(tmp_path)
    monkeypatch.setenv("FAKE_CLAUDE_SLEEP", "30")
    _import(app)
    jid = call(app, "/api/jobs", {"kind": "trace-all", "params": {"dataset": "relay"}})[1]["job"]["id"]
    wait(app, jid, statuses=("running",))
    h2, app2 = start_server(ws)
    assert app2.runner is None and call(app2, "/api/jobs")[0] == 400
    assert json.loads((ws.root / "jobs" / jid / "job.json").read_text())["status"] == "running"
    h2.shutdown()
    call(app, "/api/jobs/cancel", {"id": jid})
    wait(app, jid)
    stop(httpd, app)


def test_missing_claude_is_a_plain_error(served, monkeypatch):
    ws, app, _ = served
    _import(app)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")  # no `claude` anywhere (the stub included)
    job = wait(app, call(app, "/api/jobs", {"kind": "trace", "params": {"dataset": "relay", "describe": CLAIM}})[1]["job"]["id"])
    assert job["status"] == "failed"
    assert job["error"].startswith("the `claude` command was not found") and "--no-llm" in job["error"]


def test_trace_with_default_views_chains_a_views_job(served):
    ws, app, _ = served
    _import(app)
    p = {"dataset": "relay", "describe": CLAIM, "default_views": True}
    pv = call(app, "/api/jobs/preview", {"kind": "trace", "params": p})[1]
    assert [f["kind"] for f in pv["follow_ups"]] == ["views"]
    assert pv["estimate"]["usd_high"] > pv["follow_ups"][0]["estimate"]["usd_high"] > 0
    code, r = call(app, "/api/jobs", {"kind": "trace", "params": p})
    views = r["follow_ups"][0]
    assert views["after"] == [r["job"]["id"]] and views["command"] is None  # built once the trace has run
    call(app, "/api/jobs/cancel", {"id": views["id"]})
    tr = wait(app, r["job"]["id"])
    assert tr["status"] == "done"
    argv = app.runner.jobs[views["id"]]
    assert argv["status"] == "cancelled"
    from stemma.explorer.jobs import KINDS
    cmd = KINDS["views"]["argv"](ws, argv["params"], {})
    assert cmd == ["views", "defaults", str(ws.root), "--swarm", "relay", "--claim", tr["outputs"]["claim"]]
