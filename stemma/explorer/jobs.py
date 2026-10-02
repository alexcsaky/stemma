"""Jobs: load logs, validate, discover, trace one claim and trace every claim from the explorer (phase 2 of
docs/design/Q7_EXPLORER.md; what was built and how it behaves: docs/design/EXPLORER_PHASE2.md).

A job is one `python -m stemma ...` command. The explorer builds the command's arguments from a form, writes the
command to recipe.log, and runs exactly that command in a child process, so the job uses the same library functions
as the terminal (there is no second code path) and any result can be reproduced by pasting the line from recipe.log.
The child writes progress reports to a file (stemma/progress.py, through STEMMA_PROGRESS), which the job manager
reads and passes to the browser as server-sent events, together with every line the command prints.

- Queue: jobs run in order, up to `STEMMA_JOBS` at a time (default 2); a job can wait for others (`after`), and is
  skipped if one of them fails or is cancelled.
- Cancel: a queued job is dropped; a running one gets SIGTERM, then SIGKILL after 5 s, to its whole process group
  (which includes any `claude -p` calls in flight).
- Cost: an estimate before running (stemma/explorer/estimate.py); while running, the notional cost of every real
  LLM call is added up from the progress reports, and an optional budget stops the job when the spend passes it.
- Errors: a failed job shows the command's own error message (the last line of a traceback, or what the command
  printed before exiting), with the full log one click away.
- Storage: <workspace>/jobs/<id>/job.json, log.txt and progress.jsonl, so the history survives a restart; jobs that
  were running when the server stopped are marked "interrupted".
- Outputs go into the workspace: swarms/ (imported or converted swarm folders), maps/ (field mappings), events/
  (ingested event tables), discover/, ledgers/ (seeded traces) and traceall/ (trace-all output). The workspace reads
  ledgers/ and traceall/ as trace sources, so a finished trace appears in the explorer without a restart.
"""
from __future__ import annotations

import gzip
import json
import os
import queue
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from stemma.explorer.workspace import EXCLUDED, Workspace, write_atomic
from stemma.schema import EVENTS_DIR

FORMATS = ["auto", "otel", "inspect", "langsmith", "autogen", "crewai"]
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,59}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?$")
FINAL = ("done", "failed", "cancelled", "interrupted")


class JobError(ValueError):
    """A job request the explorer refuses (shown to the researcher as is)."""


def _now() -> str:
    """UTC with milliseconds, so jobs made in the same second still sort in order."""
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t * 1000) % 1000:03d}Z"


# ------------------------------------------------------------------------------------------------- parameters

def _name(p: dict, key: str = "name") -> str:
    v = str(p.get(key) or "").strip()
    if not NAME_RE.match(v):
        raise JobError(f"{key}: use 1 to 60 letters, digits, '.', '_' or '-' (starting with a letter or digit)")
    if EXCLUDED.search(v):
        raise JobError("Operon data is out of scope for Stemma")
    return v


def _file(p: dict, key: str) -> str:
    v = str(p.get(key) or "").strip()
    if not v:
        raise JobError(f"{key}: give a file path")
    path = Path(v).expanduser().resolve()
    if not path.is_file():
        raise JobError(f"{key}: no such file: {path}")
    if EXCLUDED.search(str(path)):
        raise JobError("Operon data is out of scope for Stemma")
    return str(path)


def _folder(p: dict, key: str) -> str:
    v = str(p.get(key) or "").strip()
    if not v:
        raise JobError(f"{key}: give a folder path")
    path = Path(v).expanduser().resolve()
    if not path.is_dir():
        raise JobError(f"{key}: no such folder: {path}")
    if EXCLUDED.search(str(path)):
        raise JobError("Operon data is out of scope for Stemma")
    return str(path)


def _opt(p: dict, key: str, rx: re.Pattern, what: str) -> str | None:
    v = str(p.get(key) or "").strip()
    if not v:
        return None
    if not rx.match(v):
        raise JobError(f"{key}: expected {what}, got {v!r}")
    return v


def _int(p: dict, key: str, default: int, lo: int, hi: int) -> int:
    v = p.get(key)
    if v in (None, ""):
        return default
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise JobError(f"{key}: expected a whole number") from None
    if not lo <= n <= hi:
        raise JobError(f"{key}: expected {lo} to {hi}")
    return n


def folder_window(folder: str | Path) -> tuple[str, str]:
    """First and last UTC date of the chat messages in a swarm folder (for `ingest hf --start/--end`)."""
    from stemma.validate import _find
    p = _find(Path(folder), "chat_messages")
    if p is None:
        return "1900-01-01", "2999-12-31"
    opener = gzip.open if p.suffix == ".gz" else open
    lo = hi = None
    with opener(p, "rt", encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            try:
                t = str(json.loads(ln).get("created_at") or "")[:10]
            except json.JSONDecodeError:
                continue
            if DATE_RE.match(t):
                lo, hi = min(lo or t, t), max(hi or t, t)
    return (lo, hi) if lo else ("1900-01-01", "2999-12-31")


# ------------------------------------------------------------------------------------------------- datasets

_DS_CACHE: dict[str, tuple] = {}


def dataset_info(path: Path) -> dict:
    """Event count and time range of an event table, cached by size and time."""
    st = path.stat()
    key = str(path)
    c = _DS_CACHE.get(key)
    if c and c[0] == (st.st_size, st.st_mtime):
        return c[1]
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    try:
        t = pq.read_table(path, columns=["ts"])
        ts = t.column("ts")
        info = {"events": t.num_rows, "first_ts": pc.min(ts).as_py() if t.num_rows else None,
                "last_ts": pc.max(ts).as_py() if t.num_rows else None}
    except Exception as exc:  # a broken table is listed with its error rather than hidden
        info = {"events": None, "first_ts": None, "last_ts": None, "error": str(exc)}
    _DS_CACHE[key] = ((st.st_size, st.st_mtime), info)
    return info


def datasets(ws: Workspace) -> dict[str, dict]:
    """Event tables a job can read: the workspace's own (<workspace>/events, from `ingest` jobs) first, then the
    repository's data/events (from `stemma ingest` in the terminal). Operon is never listed."""
    out: dict[str, dict] = {}
    for source, d in (("workspace", ws.root / "events"), ("data", EVENTS_DIR)):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.parquet")):
            name = p.stem
            if EXCLUDED.search(name) or name in out:
                continue
            out[name] = {"name": name, "path": str(p), "source": source, **dataset_info(p)}
    return out


def _dataset(ws: Workspace, p: dict) -> dict:
    name = str(p.get("dataset") or "").strip()
    ds = datasets(ws).get(name)
    if ds is None:
        raise JobError(f"dataset: no event table called {name!r}; load logs and ingest them first")
    return ds


# ------------------------------------------------------------------------------------------------- job kinds
# Each kind: check(ws, params) -> clean params (raises JobError); argv(ws, params, parents) -> the stemma arguments;
# outputs(ws, params) -> what the job makes (for refreshing the explorer and for follow-up jobs).

def _ws_path(ws: Workspace, *parts: str) -> str:
    p = ws.root.joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


def check_import(ws, p):
    fmt = str(p.get("format") or "auto")
    if fmt not in FORMATS:
        raise JobError(f"format: one of {', '.join(FORMATS)}")
    return {"format": fmt, "log": _file(p, "log"), "name": _name(p), "ingest": bool(p.get("ingest", True))}


def argv_import(ws, p, parents):
    return ["import", p["format"], p["log"], _ws_path(ws, "swarms", p["name"]), "--swarm", p["name"]]


def check_map(ws, p):
    model = str(p.get("model") or "sonnet")
    if model not in ("sonnet", "haiku"):
        raise JobError("model: sonnet or haiku")
    return {"sample": _file(p, "sample"), "name": _name(p), "no_llm": bool(p.get("no_llm")), "model": model,
            "rows": _int(p, "rows", 6, 1, 40)}


def map_path(ws: Workspace, name: str) -> Path:
    return ws.root / "maps" / f"{name}.yaml"


def argv_map(ws, p, parents):
    out = ["map", p["sample"], "--out", _ws_path(ws, "maps", f"{p['name']}.yaml"), "--rows", str(p["rows"])]
    return out + (["--no-llm"] if p["no_llm"] else ["--model", p["model"]])


def check_map_confirm(ws, p):
    name = _name(p)
    if not map_path(ws, name).exists():
        raise JobError(f"no mapping called {name}; draft one first")
    return {"sample": _file(p, "sample"), "name": name}


def argv_map_confirm(ws, p, parents):
    m = str(map_path(ws, p["name"]))
    return ["map", p["sample"], "--mapping", m, "--out", m, "--yes"]


def check_convert(ws, p):
    name = _name(p)
    m = map_path(ws, name)
    if not m.exists():
        raise JobError(f"no mapping called {name}; draft and confirm one first")
    return {"log": _file(p, "log"), "name": name, "ingest": bool(p.get("ingest", True))}


def argv_convert(ws, p, parents):
    return ["convert", p["log"], str(map_path(ws, p["name"])), _ws_path(ws, "swarms", p["name"])]


def check_validate(ws, p):
    return {"folder": _folder(p, "folder")}


def argv_validate(ws, p, parents):
    return ["validate", p["folder"]]


def check_ingest(ws, p):
    folder = str(p.get("folder") or "").strip()
    if not p.get("pending_folder"):
        folder = _folder(p, "folder")
    return {"folder": folder, "name": _name(p), "start": _opt(p, "start", DATE_RE, "a date YYYY-MM-DD"),
            "end": _opt(p, "end", DATE_RE, "a date YYYY-MM-DD"),
            "village": (str(p.get("village")).strip() or None) if p.get("village") else None}


def argv_ingest(ws, p, parents):
    start, end = p["start"], p["end"]
    if not (start and end):  # from the folder's own messages (an imported folder exists only once its job ran)
        lo, hi = folder_window(p["folder"])
        start, end = start or lo, end or hi
    out = ["ingest", "hf", "--source", p["folder"], "--name", p["name"], "--start", start, "--end", end,
           "--out", _ws_path(ws, "events", f"{p['name']}.parquet")]
    return out + (["--village", p["village"]] if p["village"] else [])


def check_discover(ws, p):
    ds = _dataset(ws, p)
    return {"dataset": ds["name"], "events_file": ds["path"], "start": _opt(p, "start", DATE_RE, "a date YYYY-MM-DD"),
            "end": _opt(p, "end", DATE_RE, "a date YYYY-MM-DD"), "llm": bool(p.get("llm")),
            "min_agents": _int(p, "min_agents", 3, 2, 100), "top": _int(p, "top", 20, 1, 200)}


def argv_discover(ws, p, parents):
    start, end = p["start"], p["end"]
    if not (start and end):
        info = dataset_info(Path(p["events_file"]))
        start = start or (info["first_ts"] or "1900-01-01")[:10]
        end = end or (info["last_ts"] or "2999-12-31")[:10]
    out = ["discover", "--events", p["events_file"], "--start", start, "--end", end, "--top", str(p["top"]),
           "--min-agents", str(p["min_agents"]), "--out", _ws_path(ws, "discover", f"{p['dataset']}_{start}_{end}.json")]
    return out + (["--llm"] if p["llm"] else [])


def check_trace(ws, p):
    from stemma.engine.trace import claim_slug
    ds = _dataset(ws, p)
    describe = " ".join(str(p.get("describe") or "").split())
    seed_id = str(p.get("seed_id") or "").strip()
    if not describe and not seed_id:
        raise JobError("describe the claim (or give a seed id from seeds.yaml)")
    claim = str(p.get("claim_id") or "").strip() or (claim_slug(describe) if describe else seed_id)
    if not NAME_RE.match(claim):
        raise JobError("claim_id: use letters, digits, '.', '_' or '-'")
    match = str(p.get("match") or "exact")
    if match not in ("exact", "llm"):
        raise JobError("match: exact or llm")
    return {"dataset": ds["name"], "events_file": ds["path"] if ds["source"] == "workspace" else None,
            "describe": describe or None, "seed_id": None if describe else seed_id, "claim_id": claim,
            "no_llm": bool(p.get("no_llm")), "match": match,
            "default_views": bool(p.get("default_views")) and not p.get("no_llm")}


def argv_trace(ws, p, parents):
    out = ["trace", "--dataset", p["dataset"]]
    if p["events_file"]:
        out += ["--events", p["events_file"]]
    out += ["--describe", p["describe"], "--seed-id", p["claim_id"]] if p["describe"] else ["--seed-id", p["seed_id"]]
    out += ["--out", _ws_path(ws, "ledgers", f"{p['dataset']}__{p['claim_id']}.jsonl")]
    if p["no_llm"]:
        out.append("--no-llm")
    if p["match"] == "llm":
        out += ["--match", "llm"]
    return out


def check_trace_all(ws, p):
    ds = _dataset(ws, p)
    return {"dataset": ds["name"], "events_file": ds["path"] if ds["source"] == "workspace" else None,
            "no_llm": bool(p.get("no_llm")), "min_agents": _int(p, "min_agents", 2, 1, 100),
            "start": _opt(p, "start", TS_RE, "a date or timestamp"), "end": _opt(p, "end", TS_RE, "a date or timestamp"),
            "workers": _int(p, "workers", 4, 1, 8),
            "default_views": bool(p.get("default_views")) and not p.get("no_llm")}


def argv_trace_all(ws, p, parents):
    out = ["trace-all", p["events_file"] or p["dataset"], "--out", _ws_path(ws, "traceall", p["dataset"]),
           "--min-agents", str(p["min_agents"]), "--workers", str(p["workers"])]
    for k in ("start", "end"):
        if p[k]:
            out += [f"--{k}", p[k]]
    return out + (["--no-llm"] if p["no_llm"] else [])


def check_views(ws, p):
    swarm = _name(p, "swarm")
    claim = str(p.get("claim") or "").strip() or None
    if claim and not NAME_RE.match(claim):
        raise JobError("claim: use letters, digits, '.', '_' or '-'")
    return {"swarm": swarm, "claim": claim, "force": bool(p.get("force")), "n_traces": _int(p, "n_traces", 1, 1, 100000)}


def argv_views(ws, p, parents):
    out = ["views", "defaults", str(ws.root), "--swarm", p["swarm"]]
    if p["claim"]:
        out += ["--claim", p["claim"]]
    return out + (["--force"] if p["force"] else [])


KINDS = {
    "import": {"title": "Import logs", "check": check_import, "argv": argv_import},
    "map": {"title": "Draft a field mapping", "check": check_map, "argv": argv_map},
    "map-confirm": {"title": "Check and confirm a mapping", "check": check_map_confirm, "argv": argv_map_confirm},
    "convert": {"title": "Convert a flat log", "check": check_convert, "argv": argv_convert},
    "validate": {"title": "Validate a swarm folder", "check": check_validate, "argv": argv_validate},
    "ingest": {"title": "Ingest a swarm folder", "check": check_ingest, "argv": argv_ingest},
    "discover": {"title": "Discover claims", "check": check_discover, "argv": argv_discover},
    "trace": {"title": "Trace one claim", "check": check_trace, "argv": argv_trace},
    "trace-all": {"title": "Trace every claim", "check": check_trace_all, "argv": argv_trace_all},
    "views": {"title": "Generate default views", "check": check_views, "argv": argv_views},
}


def follow_ups(ws: Workspace, kind: str, p: dict) -> list[tuple[str, dict]]:
    """Jobs that run after this one when it succeeds: ingest an imported or converted folder; generate default
    views for a new trace."""
    out = []
    if kind in ("import", "convert") and p.get("ingest"):
        out.append(("ingest", {"folder": str(ws.root / "swarms" / p["name"]), "name": p["name"], "pending_folder": True}))
    if kind == "trace" and p.get("default_views"):
        out.append(("views", {"swarm": p["dataset"], "claim": p["claim_id"]}))
    if kind == "trace-all" and p.get("default_views"):
        out.append(("views", {"swarm": p["dataset"]}))
    return out


def command_line(argv: list[str]) -> str:
    return " ".join(shlex.quote(a) for a in ["python", "-m", "stemma", *argv])


def preview(ws: Workspace, kind: str, params: dict) -> dict:
    """Validated parameters, the command (when it can be built before the job's parents ran) and the estimate."""
    from stemma.explorer import estimate
    if kind not in KINDS:
        raise JobError(f"unknown job kind {kind!r}")
    p = KINDS[kind]["check"](ws, params)
    try:
        cmd = command_line(KINDS[kind]["argv"](ws, p, {}))
    except (OSError, ValueError):
        cmd = None
    est = estimate.estimate(kind, p)
    chained = []
    for k2, p2 in follow_ups(ws, kind, p):
        p2c = KINDS[k2]["check"](ws, p2)
        e2 = estimate.estimate(k2, p2c)
        chained.append({"kind": k2, "title": KINDS[k2]["title"], "params": p2c, "estimate": e2})
        for f in ("usd_low", "usd_high", "prompts_low", "prompts_high"):
            est = {**est, f: round(est[f] + e2[f], 4)}
    return {"kind": kind, "title": KINDS[kind]["title"], "params": p, "command": cmd, "estimate": est,
            "follow_ups": chained}


# ------------------------------------------------------------------------------------------------- events

class Broker:
    """Fan-out of job events to server-sent-event subscribers."""

    def __init__(self):
        self.subs: list[queue.Queue] = []
        self.lock = threading.Lock()
        self.closed = False

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=5000)
        with self.lock:
            self.subs.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self.subs:
                self.subs.remove(q)

    def publish(self, event: str, data: dict) -> None:
        with self.lock:
            subs = list(self.subs)
        for q in subs:
            try:
                q.put_nowait((event, data))
            except queue.Full:  # a stalled client: drop it rather than block the jobs
                self.unsubscribe(q)

    def close(self) -> None:
        self.closed = True
        self.publish("bye", {})


# ------------------------------------------------------------------------------------------------- manager

PUBLIC = ("id", "kind", "title", "params", "argv", "command", "status", "created", "started", "finished", "seconds",
          "after", "estimate", "budget_usd", "spent", "stage", "stages", "step", "result", "error", "exit_code",
          "log_lines", "outputs", "cancel_requested", "parent_of")


class JobManager:
    def __init__(self, ws: Workspace, parallel: int | None = None, on_output=None):
        self.ws = ws
        self.dir = ws.root / "jobs"
        self.dir.mkdir(exist_ok=True)
        self.parallel = parallel or int(os.environ.get("STEMMA_JOBS", "2"))
        self.broker = Broker()
        self.on_output = on_output  # called with (job) after a job that makes traces succeeds
        self.jobs: dict[str, dict] = {}
        self.procs: dict[str, subprocess.Popen] = {}
        self.cv = threading.Condition()
        self._lock_file = self._take_lock()
        self._load()
        self._stop = False
        self.workers = [threading.Thread(target=self._worker, daemon=True, name=f"stemma-job-{i}")
                        for i in range(self.parallel)]
        for t in self.workers:
            t.start()

    # -------------------------------------------------------------- storage

    def _take_lock(self):
        """One job runner per workspace: a second `stemma serve` on the same folder would run the queue twice and
        mark the first one's jobs as interrupted. The lock is released when the process ends, even on a crash."""
        import fcntl
        f = open(self.dir / "runner.lock", "a+")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.seek(0)
            other = f.read().strip() or "another process"
            f.close()
            raise RuntimeError(f"another `stemma serve` ({other}) is running this workspace's jobs; stop it, or use "
                               "another workspace folder") from None
        f.seek(0)
        f.truncate()
        f.write(f"pid {os.getpid()}")
        f.flush()
        return f

    def _load(self) -> None:
        for jp in sorted(self.dir.glob("*/job.json")):
            try:
                job = json.loads(jp.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            if job.get("status") not in FINAL:
                job["status"] = "interrupted"
                job["error"] = "the explorer stopped while this job was " + ("running" if job.get("started") else "queued")
                job["finished"] = job.get("finished") or _now()
                self._save(job)
            self.jobs[job["id"]] = job

    def _save(self, job: dict) -> None:
        d = self.dir / job["id"]
        d.mkdir(exist_ok=True)
        write_atomic(d / "job.json", json.dumps({k: job.get(k) for k in PUBLIC}, indent=1, default=str))

    def public(self, job: dict) -> dict:
        return {k: job.get(k) for k in PUBLIC}

    def list(self) -> list[dict]:
        return [self.public(j) for j in sorted(self.jobs.values(), key=lambda j: j["created"], reverse=True)]

    def get(self, jid: str) -> dict:
        job = self.jobs.get(jid)
        if job is None:
            raise KeyError(f"no job {jid}")
        return self.public(job)

    def log(self, jid: str, since: int = 0) -> dict:
        if jid not in self.jobs:
            raise KeyError(f"no job {jid}")
        p = self.dir / jid / "log.txt"
        lines = p.read_text(errors="replace").splitlines() if p.exists() else []
        return {"id": jid, "lines": lines[since:], "next": len(lines)}

    # -------------------------------------------------------------- submit, cancel

    def submit(self, kind: str, params: dict, after: list[str] | None = None, budget_usd: float | None = None,
               _checked: bool = False) -> dict:
        from stemma.explorer import estimate
        if kind not in KINDS:
            raise JobError(f"unknown job kind {kind!r}")
        p = params if _checked else KINDS[kind]["check"](self.ws, params)
        for a in after or []:
            if a not in self.jobs:
                raise JobError(f"after: no job {a}")
        if budget_usd not in (None, ""):
            try:
                budget_usd = float(budget_usd)
            except (TypeError, ValueError):
                raise JobError("budget_usd: expected a number of dollars") from None
            if budget_usd <= 0:
                raise JobError("budget_usd: expected more than 0")
        else:
            budget_usd = None
        try:
            est = estimate.estimate(kind, p)
        except Exception as exc:  # an estimate that cannot be made must not stop the job; say so instead
            est = {"usd_low": None, "usd_high": None, "prompts_low": None, "prompts_high": None, "stages": [],
                   "method": f"no estimate: {type(exc).__name__}: {exc}", "notes": [], "llm": None}
        jid = time.strftime("%Y%m%d-%H%M%S-", time.gmtime()) + uuid.uuid4().hex[:6]
        job = {"id": jid, "kind": kind, "title": KINDS[kind]["title"], "params": p, "argv": None, "command": None,
               "status": "queued", "created": _now(), "started": None, "finished": None, "seconds": None,
               "after": list(after or []), "estimate": est, "budget_usd": budget_usd,
               "spent": {"usd": 0.0, "calls": 0, "cached": 0, "errors": 0, "by_model": {}},
               "stage": None, "stages": [], "step": None, "result": None, "error": None, "exit_code": None,
               "log_lines": 0, "outputs": self._outputs(kind, p), "cancel_requested": False, "parent_of": []}
        if not job["after"]:
            try:  # the command is known now unless it depends on what an earlier job makes
                job["argv"] = KINDS[kind]["argv"](self.ws, p, {})
                job["command"] = command_line(job["argv"])
            except (OSError, ValueError):
                pass
        with self.cv:
            self.jobs[jid] = job
            for a in job["after"]:
                self.jobs[a].setdefault("parent_of", []).append(jid)
            self._save(job)
            self.cv.notify_all()
        self._publish(job)
        for k2, p2 in follow_ups(self.ws, kind, p):
            self.submit(k2, p2, after=[jid], budget_usd=None)
        return self.public(job)

    def rerun(self, jid: str) -> dict:
        old = self.jobs.get(jid)
        if old is None:
            raise KeyError(f"no job {jid}")
        p = dict(old["params"])
        p.pop("pending_folder", None)
        return self.submit(old["kind"], p, budget_usd=old.get("budget_usd"))

    def cancel(self, jid: str, reason: str = "cancelled by the researcher") -> dict:
        with self.cv:
            job = self.jobs.get(jid)
            if job is None:
                raise KeyError(f"no job {jid}")
            if job["status"] in FINAL:
                return self.public(job)
            job["cancel_requested"] = True
            job["cancel_reason"] = reason
            if job["status"] == "queued":
                self._finish(job, "cancelled", error=reason)
            self.cv.notify_all()
        proc = self.procs.get(jid)
        if proc is not None:
            self._kill(proc)
        return self.public(job)

    def _kill(self, proc: subprocess.Popen) -> None:
        def go():
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                return
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        threading.Thread(target=go, daemon=True).start()

    def shutdown(self) -> None:
        self._stop = True
        for jid, proc in list(self.procs.items()):
            self.cancel(jid, reason="the explorer was stopped")
        with self.cv:
            self.cv.notify_all()
        self.broker.close()
        if self._lock_file is not None:
            self._lock_file.close()  # releases the lock
            self._lock_file = None

    # -------------------------------------------------------------- running

    def _outputs(self, kind: str, p: dict) -> dict:
        if kind == "trace":
            return {"swarm": p["dataset"], "claim": p["claim_id"], "makes_traces": True}
        if kind == "trace-all":
            return {"swarm": p["dataset"], "makes_traces": True}
        if kind in ("import", "convert"):
            return {"folder": str(self.ws.root / "swarms" / p["name"])}
        if kind == "ingest":
            return {"dataset": p["name"], "makes_dataset": True}
        if kind in ("map", "map-confirm"):
            return {"mapping": str(map_path(self.ws, p["name"]))}
        if kind == "views":
            return {"swarm": p["swarm"], "claim": p.get("claim"), "makes_views": True}
        return {}

    def _next(self) -> dict | None:
        """The oldest queued job whose prerequisites are done; jobs whose prerequisites failed are skipped."""
        for job in sorted(self.jobs.values(), key=lambda j: j["created"]):
            if job["status"] != "queued":
                continue
            parents = [self.jobs.get(a) for a in job["after"]]
            bad = [a for a in parents if a is None or a["status"] in ("failed", "cancelled", "interrupted")]
            if bad:
                why = f"skipped: job {bad[0]['id'] if bad[0] else '?'} ({bad[0]['title'] if bad[0] else '?'}) " \
                      f"{bad[0]['status'] if bad[0] else 'is missing'}"
                self._finish(job, "cancelled", error=why)
                continue
            if all(a["status"] == "done" for a in parents):
                return job
        return None

    def _worker(self) -> None:
        while not self._stop:
            with self.cv:
                job = self._next()
                while job is None and not self._stop:
                    self.cv.wait(1.0)
                    job = self._next()
                if self._stop:
                    return
                job["status"] = "running"
                job["started"] = _now()
                job["_t0"] = time.time()
                self._save(job)
            self._publish(job)
            try:
                self._run(job)
            except Exception as exc:  # a fault in the runner is reported on the job, never raised into the server
                import traceback
                traceback.print_exc()
                with self.cv:
                    self._finish(job, "failed", error=f"the job runner failed: {type(exc).__name__}: {exc}")
            with self.cv:
                self.cv.notify_all()

    def _append_log(self, job: dict, line: str) -> None:
        with open(self.dir / job["id"] / "log.txt", "a", encoding="utf-8") as f:
            f.write(line + "\n")
        n = job["log_lines"]
        job["log_lines"] = n + 1
        self.broker.publish("log", {"id": job["id"], "n": n, "line": line})

    def _run(self, job: dict) -> None:
        d = self.dir / job["id"]
        d.mkdir(exist_ok=True)
        parents = {a: self.jobs[a] for a in job["after"]}
        try:
            job["argv"] = KINDS[job["kind"]]["argv"](self.ws, job["params"], parents)
        except (OSError, ValueError) as exc:
            with self.cv:
                self._finish(job, "failed", error=f"could not build the command: {exc}")
            return
        job["command"] = command_line(job["argv"])
        self.ws.log_recipe(["python", "-m", "stemma", *job["argv"]], note=f"job {job['id']}")
        prog = d / "progress.jsonl"
        prog.write_text("")
        env = {**os.environ, "STEMMA_PROGRESS": str(prog), "PYTHONUNBUFFERED": "1"}
        self._append_log(job, "$ " + job["command"])
        proc = subprocess.Popen([sys.executable, "-m", "stemma", *job["argv"]], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, text=True,
                                errors="replace", bufsize=1, start_new_session=True)
        self.procs[job["id"]] = proc
        if job.get("cancel_requested"):  # cancelled between leaving the queue and starting
            self._kill(proc)

        def read_out():
            for line in proc.stdout:
                self._append_log(job, line.rstrip("\n"))
        reader = threading.Thread(target=read_out, daemon=True)
        reader.start()
        pos = 0
        last_pub = 0.0
        dirty = False
        while True:
            done = proc.poll() is not None
            pos, changed = self._read_progress(job, prog, pos)
            dirty = dirty or changed
            if job["budget_usd"] is not None and job["spent"]["usd"] > job["budget_usd"] and not job["cancel_requested"]:
                self.cancel(job["id"], reason=f"stopped: spent ${job['spent']['usd']:.2f}, over the budget of "
                                              f"${job['budget_usd']:.2f}")
            if dirty and time.time() - last_pub > 0.2:  # at most five updates a second, and never one held back
                self._publish(job)
                self._save(job)
                last_pub, dirty = time.time(), False
            if done:
                break
            time.sleep(0.15)
        reader.join(5)
        pos, _ = self._read_progress(job, prog, pos)
        self.procs.pop(job["id"], None)
        code = proc.returncode
        job["exit_code"] = code
        if code == 0 and not job.get("cancel_requested") and self.on_output is not None:
            # refresh the explorer before the job reads as done, so whoever reacts to "done" sees the new traces
            try:
                self.on_output(job)
            except Exception as exc:
                self._append_log(job, f"(the explorer could not refresh after this job: {exc})")
        with self.cv:
            if job.get("cancel_requested"):
                self._finish(job, "cancelled", error=job.get("cancel_reason") or "cancelled")
            elif code == 0:
                self._finish(job, "done")
            else:
                self._finish(job, "failed", error=self._error_text(job, code))

    def _read_progress(self, job: dict, path: Path, pos: int) -> tuple[int, bool]:
        try:
            with open(path, encoding="utf-8") as f:
                f.seek(pos)
                chunk = f.read()
        except OSError:
            return pos, False
        if not chunk:
            return pos, False
        # only whole lines; a partial last line is read next time
        cut = chunk.rfind("\n") + 1
        for line in chunk[:cut].splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            self._apply(job, r)
        return pos + len(chunk[:cut].encode("utf-8")), cut > 0

    def _apply(self, job: dict, r: dict) -> None:
        t = round(r.get("t", time.time()) - job.get("_t0", time.time()), 1)
        k = r.get("kind")
        if k == "stage":
            job["stage"] = {"name": r.get("name"), "detail": r.get("detail") or "", "t": t}
            job["stages"].append(job["stage"])
            job["step"] = None
        elif k == "step":
            job["step"] = {"name": r.get("name"), "done": r.get("done"), "total": r.get("total"), "t": t}
        elif k == "llm":
            s = job["spent"]
            m = s["by_model"].setdefault(str(r.get("model")), {"calls": 0, "cached": 0, "usd": 0.0})
            if r.get("cached"):
                s["cached"] += 1
                m["cached"] += 1
            else:
                usd = float(r.get("notional_usd") or 0.0)
                s["calls"] += 1
                s["usd"] = round(s["usd"] + usd, 4)
                s["errors"] += int(bool(r.get("is_error")))
                m["calls"] += 1
                m["usd"] = round(m["usd"] + usd, 4)
        elif k == "result":
            job["result"] = {**(job["result"] or {}), **{kk: v for kk, v in r.items() if kk not in ("t", "kind")}}

    def _error_text(self, job: dict, code: int) -> str:
        """The command's own error: the last line of a traceback, or the last lines it printed."""
        lines = [ln for ln in self.log(job["id"])["lines"][1:] if ln.strip()]
        if code < 0:
            return f"the command was stopped by signal {-code}"
        tb = max((i for i, ln in enumerate(lines) if ln.startswith("Traceback (most recent call last)")), default=None)
        if tb is not None:
            tail = [ln for ln in lines[tb:] if ln and not ln.startswith((" ", "\t", "Traceback"))]
            if tail:
                return tail[-1]
        fails = [ln.strip() for ln in lines if ln.startswith(("FAIL", "MISSING", "INVALID:"))]
        if fails:  # validate, import and map report what is wrong as FAIL / MISSING lines
            return " / ".join(fails)[:600]
        if lines:
            return " / ".join(lines[-3:])[-600:]
        return f"the command exited with code {code} and printed nothing"

    def _finish(self, job: dict, status: str, error: str | None = None) -> None:
        finished = _now()
        seconds = round(time.time() - job["_t0"], 1) if job.get("_t0") else None
        sp = job["spent"]
        if job.get("started"):  # the recipe line first, so whoever sees the final status also finds the line
            note = f"job {job['id']} {status} after {seconds} s; {sp['calls']} LLM calls ({sp['cached']} cached), " \
                   f"${sp['usd']:.2f} notional" + (f"; {error[:200]}" if error else "")
            self.ws.log_recipe("# " + note)
        job["finished"], job["seconds"] = finished, seconds
        if error:
            job["error"] = error
        job["status"] = status
        self._save(job)
        self._publish(job)
        if status != "done":  # jobs waiting for this one will not run: say so now, not when a worker is free
            for cid in job.get("parent_of") or []:
                child = self.jobs.get(cid)
                if child is not None and child["status"] == "queued":
                    self._finish(child, "cancelled", error=f"skipped: job {job['id']} ({job['title']}) {status}")

    def _publish(self, job: dict) -> None:
        self.broker.publish("job", self.public(job))
