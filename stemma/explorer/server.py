"""`stemma serve`: the explorer's local HTTP server (standard library only).

JSON API under /api/, the single-page app under /, generated files (exports) under /files/. Binds to 127.0.0.1 by
default: this is a local tool, it serves raw log text in the evidence drawer and has no authentication.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import re
import threading
import time
import traceback
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from stemma.explorer import queries as Q
from stemma.explorer import store
from stemma.explorer.profile import profile
from stemma.explorer.specs import CATALOGUE, QUERY_FIELDS
from stemma.explorer.workspace import Workspace

STATIC = Path(__file__).parent / "static"
VENDOR_MODULES = {"preact": "vendor/preact.mjs", "preact/hooks": "vendor/hooks.mjs", "htm": "vendor/htm.mjs"}
VEGA_SCRIPTS = ["vendor/vega.min.js", "vendor/vega-lite.min.js", "vendor/vega-embed.min.js"]


def app_modules() -> dict[str, str]:
    """Bare specifier -> static path, for the import map (the same map, with data: URLs, makes exports work offline)."""
    mods = dict(VENDOR_MODULES)
    for p in sorted((STATIC / "js").rglob("*.js")):
        rel = p.relative_to(STATIC / "js").with_suffix("").as_posix()
        mods["stemma/" + rel] = "js/" + p.relative_to(STATIC / "js").as_posix()
    return mods


def _json_script(obj) -> str:
    return json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def index_html(boot: dict | None = None, inline: bool = False, include_vega: bool = True, title: str = "Stemma explorer") -> str:
    """The app shell. inline=True embeds every module and stylesheet (a self-contained export)."""
    mods = app_modules()
    if inline:
        imap = {k: "data:text/javascript;base64," + base64.b64encode((STATIC / v).read_bytes()).decode() for k, v in mods.items()}
        css = "<style>" + (STATIC / "css" / "app.css").read_text() + "</style>"
        vega = "".join(f"<script>{(STATIC / s).read_text()}</script>" for s in VEGA_SCRIPTS) if include_vega else ""
    else:
        imap = {k: "/static/" + v for k, v in mods.items()}
        css = '<link rel="stylesheet" href="/static/css/app.css">'
        vega = ""
    boot_js = f"<script>window.__STEMMA_BOOT = {_json_script(boot or {})};</script>"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M3 13 8 3l5 10' fill='none' stroke='%232f5bd3' stroke-width='2'/%3E%3C/svg%3E">
{css}
<script type="importmap">{_json_script({"imports": imap})}</script>
{vega}{boot_js}
</head><body><div id="app"><div class="boot">Loading Stemma explorer…</div></div>
<script type="module">import {{ start }} from "stemma/app"; start(document.getElementById("app"));</script>
</body></html>"""


class Jobs:
    """Background jobs (view generation) with stage logs the browser polls."""

    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()

    def start(self, kind: str, fn, **kw) -> dict:
        jid = uuid.uuid4().hex[:10]
        job = {"id": jid, "kind": kind, "status": "running", "stages": [], "result": None, "error": None,
               "started": time.time()}
        with self.lock:
            self.jobs[jid] = job

        def stage(name: str, detail: str = "") -> None:
            job["stages"].append({"stage": name, "detail": detail, "t": round(time.time() - job["started"], 1)})

        def run():
            try:
                job["result"] = fn(stage=stage, **kw)
                job["status"] = "done"
            except Exception as exc:  # reported to the browser, never raised into the server
                job["status"] = "failed"
                job["error"] = f"{type(exc).__name__}: {exc}"
                traceback.print_exc()

        threading.Thread(target=run, daemon=True).start()
        return job

    def get(self, jid: str) -> dict | None:
        return self.jobs.get(jid)


class App:
    def __init__(self, ws: Workspace):
        self.ws = ws
        self.jobs = Jobs()
        self.drafts: dict[str, dict] = {}
        self.base_url = None  # set when the server is listening

    # ---------------------------------------------------------------- API

    def api(self, method: str, path: str, qs: dict, body: dict | None):
        ws = self.ws
        g = lambda k, d=None: (qs.get(k) or [d])[0]
        swarm, claim = g("swarm"), g("claim") or None
        if path == "/api/swarms":
            return {"swarms": ws.swarms(), "workspace": str(ws.root), "sources": ws.config.get("sources")}
        if path == "/api/catalogue":
            return {"components": {k: {kk: vv for kk, vv in v.items() if kk != "options"} | {
                "options": {o: {"type": t[0], "allowed": t[1], "default": t[2], "desc": t[3]} for o, t in v["options"].items()}}
                for k, v in CATALOGUE.items()}, "filters": Q.FILTERS, "fields": QUERY_FIELDS,
                "labels": Q.LABELS, "grades": Q.GRADES, "stances": Q.STANCES, "kinds": Q.KINDS}
        if path == "/api/swarm":
            e = ws.swarm(swarm)
            s = next(x for x in ws.swarms() if x["swarm"] == swarm)
            return {**s, "default_view": store.default_view(ws, swarm, None)}
        if path == "/api/claim":
            row = ws.claim_row(swarm, claim)
            out = {"swarm": swarm, "claim": claim, "row": row, "label": ws.swarm(swarm)["label"]}
            if row.get("has_ledger"):
                lo = ws.load(swarm, claim)
                out.update({"ledger_hash": lo.hash, "title": lo.title(), "actors": lo.actors,
                            "agents": {a: lo.is_agent.get(a, False) for a in lo.actors},
                            "channels": sorted({m.get("channel") for m in lo.mentions if m.get("channel")}),
                            "first_ts": lo.mentions[0]["ts"] if lo.mentions else None,
                            "last_ts": lo.mentions[-1]["ts"] if lo.mentions else None,
                            "command": trace_command(ws, swarm, claim, row), "load_seconds": lo.load_seconds,
                            "anchors": Q.claim_anchors(lo)})
                out["row"] = lo.row
            return out
        if path == "/api/query":
            f = json.loads(g("filter") or "null")
            params = {"sort": g("sort"), "mention": g("mention"), "limit": int(g("limit")) if g("limit") else None}
            name = g("name")
            if name == "markers" and g("include_weak"):
                lo = ws.load(swarm, claim)
                return Q.q_markers(lo, f, include_weak=True)
            return Q.run(ws, name, swarm, claim, f, **{k: v for k, v in params.items() if v is not None})
        if path == "/api/evidence":
            return Q.run(ws, "evidence", swarm, claim, anchor=g("anchor"))
        if path == "/api/evidence/batch" and method == "POST":
            lo = ws.load(body["swarm"], body["claim"]) if body.get("claim") else None
            out = {}
            for a in body.get("anchors") or []:
                if lo is not None and a.split(":", 1)[0] in ("m", "e", "ev") and Q.resolve(lo, a):
                    out[a] = Q.q_evidence(lo, a)
            return {"evidence": out}
        if path == "/api/anchors" and method == "POST":
            sw, cl = body["swarm"], body.get("claim")
            lo = ws.load(sw, cl) if cl else None
            anchors = sorted(set(body.get("anchors") or []))
            bad = [a for a in anchors if not Q.resolve(lo, a, ws, sw)]
            return {"checked": len(anchors), "unresolved": bad}
        if path == "/api/profile":
            return profile(ws.load(swarm, claim))
        if path == "/api/views":
            views = store.list_views(ws, swarm, claim)
            fixed = {"id": "fixed", "title": "Fixed layout", "kind": "fixed", "stale": False}
            default = store.default_view(ws, swarm, claim)
            return {"views": [fixed] + [{k: v.get(k) for k in ("id", "title", "kind", "question", "pinned", "stale",
                                                                "created", "checks", "made_by")} for v in views],
                    "default": default.get("id")}
        if path == "/api/view":
            vid = g("id") or "default"
            if vid == "default":
                return store.default_view(ws, swarm, claim)
            if vid.startswith("draft-"):
                d = self.drafts.get(vid)
                if not d:
                    raise KeyError(f"no draft {vid}")
                return d
            return store.get(ws, swarm, claim, vid)
        if path == "/api/views/update" and method == "POST":
            allowed = {k: body[k] for k in ("pinned", "deleted", "title") if k in body}
            return store.update(ws, body["swarm"], body.get("claim"), body["id"], **allowed)
        if path == "/api/ask" and method == "POST":
            from stemma.explorer import generate
            q = (body.get("question") or "").strip()
            if not q:
                raise ValueError("empty question")
            job = self.jobs.start("ask", generate.ask, ws=ws, app=self, swarm=body["swarm"], claim=body.get("claim"),
                                  question=q, anchor=body.get("anchor"))
            ws.log_recipe(["python", "-m", "stemma", "views", "ask", str(ws.root), "--swarm", body["swarm"]]
                          + (["--claim", body["claim"]] if body.get("claim") else []) + [q])
            return {"job": job["id"]}
        if path == "/api/views/generate" and method == "POST":
            from stemma.explorer import generate
            job = self.jobs.start("default", generate.default_view, ws=ws, app=self, swarm=body["swarm"],
                                  claim=body["claim"], force=bool(body.get("force")))
            ws.log_recipe(["python", "-m", "stemma", "views", "defaults", str(ws.root), "--swarm", body["swarm"],
                           "--claim", body["claim"]] + (["--force"] if body.get("force") else []))
            return {"job": job["id"]}
        if path == "/api/job":
            job = self.jobs.get(g("id"))
            if not job:
                raise KeyError("no such job")
            return {k: v for k, v in job.items() if k != "started"}
        if path == "/api/export" and method == "POST":
            from stemma.explorer.export import write_export
            p = write_export(ws, body)
            ws.log_recipe(["python", "-m", "stemma", "views", "export", str(ws.root), "--swarm", body["swarm"]]
                          + (["--claim", body["claim"]] if body.get("claim") else []) + ["--view", str(body.get("view_id"))],
                          note=f"wrote {p.name}")
            return {"path": str(p), "url": "/files/exports/" + p.name, "name": p.name}
        if path == "/api/usage":
            return ws.llm_usage()
        if path == "/api/reload" and method == "POST":
            ws.reload()
            return {"ok": True}
        raise KeyError(f"no route {path}")


def trace_command(ws: Workspace, swarm: str, claim: str, row: dict) -> str:
    if row.get("kind") == "trace-all":
        return f"python -m stemma trace-all {swarm if swarm == 'aivillage' else 'runs/.../' + swarm}"
    ds = "aivillage" if swarm == "aivillage" else "wiki" if swarm == "wiki" else "canary"
    run = "" if ds != "canary" else f" --run {swarm}"
    return f"python -m stemma trace --dataset {ds} --seed-id {claim}{run}"


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "stemma-explorer"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet: one line per error only
            if args and str(args[1]).startswith(("4", "5")) and str(args[1]) != "404":
                super().log_message(fmt, *args)

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj).encode(), "application/json; charset=utf-8")

        def _route(self, method: str):
            u = urlparse(self.path)
            path = u.path
            try:
                if path.startswith("/api/"):
                    body = None
                    if method == "POST":
                        n = int(self.headers.get("Content-Length") or 0)
                        body = json.loads(self.rfile.read(n) or b"{}")
                    return self._json(200, app.api(method, path, parse_qs(u.query), body))
                if path in ("/", "/index.html"):
                    return self._send(200, index_html().encode(), "text/html; charset=utf-8")
                if path.startswith("/static/"):
                    return self._file(STATIC, path[len("/static/"):])
                if path.startswith("/files/"):
                    return self._file(app.ws.root, path[len("/files/"):], download=path.endswith(".html") and "dl" in u.query)
                return self._json(404, {"error": f"not found: {path}"})
            except (KeyError, FileNotFoundError) as exc:
                return self._json(404, {"error": str(exc).strip("'\"")})
            except (Q.QueryError, ValueError, json.JSONDecodeError) as exc:
                return self._json(400, {"error": str(exc)})
            except Exception as exc:
                traceback.print_exc()
                return self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def _file(self, base: Path, rel: str, download: bool = False):
            p = (base / rel).resolve()
            if not str(p).startswith(str(base.resolve())) or not p.is_file():
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            if p.suffix in (".js", ".mjs"):
                ctype = "text/javascript; charset=utf-8"
            extra = {"Content-Disposition": f'attachment; filename="{p.name}"'} if download else None
            return self._send(200, p.read_bytes(), ctype, extra)

        def do_GET(self):
            self._route("GET")

        def do_HEAD(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

    return Handler


def start_server(ws: Workspace, host: str = "127.0.0.1", port: int = 0, warm: bool = False) -> tuple[ThreadingHTTPServer, App]:
    app = App(ws)
    if warm:
        threading.Thread(target=ws.warm, daemon=True).start()
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    httpd.daemon_threads = True
    app.base_url = f"http://{host}:{httpd.server_address[1]}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, app


def serve_cmd(args) -> int:
    ws = Workspace(args.workspace, ledgers=args.ledgers, traceall=args.traceall)
    n = sum(s["claims"] for s in ws.swarms())
    httpd, app = start_server(ws, args.host, args.port, warm=True)
    print(f"Stemma explorer: {app.base_url}/   (workspace {ws.root}; {len(ws.swarms())} swarms, {n} claims)")
    print("Press Ctrl+C to stop.")
    ws.log_recipe(["python", "-m", "stemma", "serve", str(ws.root)])
    if not args.no_browser:
        try:
            webbrowser.open(app.base_url + "/")
        except Exception:
            pass
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        httpd.shutdown()
    return 0


_SAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def safe_name(s: str) -> str:
    return _SAFE.sub("-", s).strip("-")[:80] or "view"
