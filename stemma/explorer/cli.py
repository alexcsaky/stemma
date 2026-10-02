"""`stemma views ...`: generate default views, ask questions, export, and build the gallery from the terminal.
Each command is what the explorer's buttons do, so any result in the app can be reproduced here."""
from __future__ import annotations

import html
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stemma.explorer import store
from stemma.explorer.server import start_server
from stemma.explorer.workspace import Workspace


def _targets(ws: Workspace, swarm: str | None, claim: str | None) -> list[tuple[str, str]]:
    out = ws.all_traces()
    if swarm:
        out = [t for t in out if t[0] == swarm]
    if claim:
        out = [t for t in out if t[1] == claim]
    return out


def _say(prefix: str):
    return lambda name, detail="": print(f"  {prefix}{name}{(': ' + detail) if detail else ''}", flush=True)


def cmd_defaults(ws: Workspace, args) -> int:
    from stemma.explorer import generate
    from stemma.explorer.render import shared
    httpd, app = start_server(ws)
    targets = _targets(ws, args.swarm, args.claim)
    print(f"{len(targets)} traces; server {app.base_url}")
    results = {}

    def one(t):
        s, c = t
        t0 = time.time()
        try:
            if args.no_llm:
                v = store.fixed(ws, s, c)
                info = generate.render_check(ws, app, v, ws.root / "shots" / s / c / "fixed.png")
                r = {"fallback": True, "problems": info["problems"], "fixed": True}
            else:
                r = generate.default_view(ws, app, s, c, stage=_say(f"[{s}/{c}] "), force=args.force)
        except Exception as exc:
            r = {"fallback": True, "error": f"{type(exc).__name__}: {exc}"}
        r["seconds"] = round(time.time() - t0, 1)
        results[f"{s}/{c}"] = r
        print(f"{s}/{c}: {'fixed layout' if r.get('fallback') else 'saved ' + str(r.get('view_id'))} ({r['seconds']} s)"
              + (f" {r.get('error') or r.get('message') or ''}" if r.get("fallback") else ""), flush=True)
        return r

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        list(ex.map(one, targets))
    ok = sum(1 for r in results.values() if not r.get("fallback"))
    (ws.root / "defaults_report.json").write_text(json.dumps(results, indent=1) + "\n")
    print(f"done: {ok} generated defaults saved, {len(results) - ok} on the fixed layout; usage {json.dumps(ws.llm_usage())}")
    shared().close()
    httpd.shutdown()
    return 0


def cmd_ask(ws: Workspace, args) -> int:
    from stemma.explorer import generate
    httpd, app = start_server(ws)
    try:
        r = generate.ask(ws, app, args.swarm, args.claim, args.question, stage=_say(""))
        v = store.get(ws, args.swarm, args.claim, r["view_id"])
        print(json.dumps({"view_id": r["view_id"], "title": v["title"], "log": r["log"]}, indent=1))
        for it in v["layout"]:
            if it["component"] == "takeaway":
                print("\n" + it["text"])
        return 0
    except RuntimeError as exc:
        print(f"no view saved: {exc}")
        return 1
    finally:
        httpd.shutdown()


def cmd_export(ws: Workspace, args) -> int:
    httpd, app = start_server(ws)
    vid = args.view if args.view != "default" else store.default_view(ws, args.swarm, args.claim)["id"]
    url = f"{app.base_url}/#/s/{args.swarm}" + (f"/c/{args.claim}" if args.claim else "") + f"/v/{vid}?render=1"
    from playwright.sync_api import sync_playwright  # export scripts the page, so it drives its own browser
    with sync_playwright() as p:
        from stemma.explorer.render import CHROMIUM
        b = p.chromium.launch(executable_path=CHROMIUM) if Path(CHROMIUM).exists() else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        pg.goto(url)
        pg.wait_for_function("window.__stemmaRender && window.__stemmaRender.ready", timeout=30000)
        out = pg.evaluate("window.__stemmaExport().then(() => window.__stemmaExported)")
        b.close()
    httpd.shutdown()
    if args.out:
        Path(args.out).write_bytes(Path(out).read_bytes())
        out = args.out
    print(out)
    return 0


def cmd_list(ws: Workspace, args) -> int:
    for s, c in _targets(ws, args.swarm, args.claim):
        vs = store.list_views(ws, s, c)
        if vs:
            for v in vs:
                print(f"{s}/{c}\t{v['id']}\t{v.get('kind')}\t{'stale ' if v.get('stale') else ''}{v.get('question') or v.get('title')}")
    return 0


GALLERY_CSS = """body{margin:0;background:#f5f6f8;color:#15181d;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
@media (prefers-color-scheme:dark){body{background:#111317;color:#e8eaed}.g{background:#1a1d22!important;border-color:#30353d!important}.m{color:#a3abb6!important}}
.w{max-width:1400px;margin:0 auto;padding:24px 16px 60px}h1{font-size:22px;margin:0 0 4px}h2{font-size:14px;text-transform:uppercase;letter-spacing:.06em;margin:26px 0 10px;color:#5b6472}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}.g{background:#fff;border:1px solid #dde1e7;border-radius:10px;overflow:hidden;display:block;color:inherit;text-decoration:none}
.g img{display:block;width:100%;aspect-ratio:14/10;object-fit:cover;object-position:top;border-bottom:1px solid #dde1e7}.g div{padding:8px 10px}.m{color:#5b6472;font-size:12px}
.ok{color:#0d7a3c}.bad{color:#c62828}table{border-collapse:collapse;font-size:13px}td,th{padding:3px 10px;text-align:left}"""


def cmd_gallery(ws: Workspace, args) -> int:
    from stemma.explorer.render import shared
    httpd, app = start_server(ws)
    targets = _targets(ws, args.swarm, args.claim)
    out = ws.root / "gallery"
    rows = []
    r = shared()
    for s, c in targets:
        v = store.fixed(ws, s, c) if args.fixed else store.default_view(ws, s, c)
        url = f"{app.base_url}/#/s/{s}/c/{c}" + (f"/v/{v['id']}" if v["id"] != "fixed" else "/v/fixed") + "?render=1"
        info = r.render(url, out / s / f"{c}.jpg")
        rows.append({"swarm": s, "claim": c, "view": v["id"], "kind": v.get("kind"), "title": v.get("title"),
                     "checks": (v.get("checks") or {}).get("passed"), "ready": info.get("ready"),
                     "seconds_to_ready": info.get("seconds_to_ready"), "ms_in_page": info.get("ms"),
                     "anchors": len(info.get("anchors") or []), "unresolved": info.get("unresolved") or [],
                     "components": [(x.get("component"), x.get("status")) for x in info.get("components") or []],
                     "errors": info.get("errors") or [], "image": f"{s}/{c}.jpg"})
        print(f"{s}/{c}: {v.get('kind')} ready {info.get('seconds_to_ready')} s, {rows[-1]['anchors']} anchors, "
              f"{len(rows[-1]['unresolved'])} unresolved", flush=True)
    r.close()
    httpd.shutdown()
    summary = {"traces": len(rows), "rendered": sum(1 for x in rows if x["ready"]),
               "generated_defaults": sum(1 for x in rows if x["kind"] == "default"),
               "anchors": sum(x["anchors"] for x in rows), "unresolved": sum(len(x["unresolved"]) for x in rows),
               "component_errors": sum(1 for x in rows for _, st in x["components"] if st == "error"),
               "empty_components": sum(1 for x in rows for _, st in x["components"] if st == "empty"),
               "max_seconds_to_ready": max((x["seconds_to_ready"] or 0) for x in rows) if rows else None}
    (out / "report.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    parts = [f"<!doctype html><html lang='en-GB'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>Stemma gallery</title><style>{GALLERY_CSS}</style></head><body><div class='w'><h1>Gallery of default views</h1>"
             f"<p class='m'>{summary['traces']} traces, {summary['generated_defaults']} with a generated default (the rest on the fixed layout); "
             f"{summary['anchors']} anchors drawn, {summary['unresolved']} unresolved; slowest view ready in {summary['max_seconds_to_ready']} s.</p>"]
    cur = None
    for x in rows:
        if x["swarm"] != cur:
            if cur is not None:
                parts.append("</div>")
            cur = x["swarm"]
            parts.append(f"<h2>{html.escape(cur)}</h2><div class='grid'>")
        st = "ok" if x["ready"] and not x["unresolved"] else "bad"
        parts.append(f"<a class='g' href='{html.escape(x['image'])}'><img loading='lazy' src='{html.escape(x['image'])}' alt=''>"
                     f"<div><b>{html.escape(str(x['title'])[:90])}</b><div class='m'>{html.escape(x['claim'])} · {x['kind']} · "
                     f"<span class='{st}'>{x['anchors']} anchors, {len(x['unresolved'])} unresolved</span> · {x['seconds_to_ready']} s</div></div></a>")
    parts.append("</div></div></body></html>")
    (out / "index.html").write_text("".join(parts))
    print(json.dumps(summary, indent=1))
    print(out / "index.html")
    return 0 if summary["unresolved"] == 0 and summary["rendered"] == summary["traces"] else 1


def views_cmd(args) -> int:
    ws = Workspace(args.workspace)
    return {"defaults": cmd_defaults, "ask": cmd_ask, "export": cmd_export, "gallery": cmd_gallery,
            "list": cmd_list}[args.views_cmd](ws, args)
