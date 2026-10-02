"""Export a view as one self-contained HTML file (Q7_EXPLORER.md, section 2, step 6).

The browser sends the view specification and every query answer and evidence record the view used; the file
embeds them with the app's modules (as data: URLs in an import map), its stylesheet and, when the view has a
chart, Vega. It opens offline, the evidence drawer works for every mark, and it carries its specification and
the command that produced the trace.
"""
from __future__ import annotations

import html
import time
from pathlib import Path

from stemma.explorer.server import _json_script, index_html, safe_name, trace_command
from stemma.explorer.workspace import Workspace


EVIDENCE_ALL = 400


def write_export(ws: Workspace, body: dict, out: Path | None = None) -> Path:
    spec = body["view"]
    swarm, claim = body["swarm"], body.get("claim")
    row = ws.claim_row(swarm, claim) if claim else {}
    emb = body.setdefault("embedded", {})
    ev = emb.setdefault("evidence", {})
    if claim and row.get("has_ledger"):
        # rows on later pages of a table are not drawn, so the browser cannot list their anchors: for traces up to
        # EVIDENCE_ALL mentions, embed the evidence of every mention and edge so every row opens offline
        from stemma.explorer.queries import q_evidence
        lo = ws.load(swarm, claim)
        if len(lo.mentions) <= EVIDENCE_ALL:
            for m in lo.mentions:
                ev.setdefault("m:" + m["mention_id"], q_evidence(lo, "m:" + m["mention_id"]))
                ev.setdefault("ev:" + str(m["event_id"]), q_evidence(lo, "ev:" + str(m["event_id"])))
            for c in lo.edge:
                ev.setdefault("e:" + c, q_evidence(lo, "e:" + c))
    boot = {"embedded": body.get("embedded") or {}, "route": body.get("route") or {"swarm": swarm, "claim": claim, "view": spec.get("id")},
            "view": spec, "exported_at": time.strftime("%d %b %Y %H:%M UTC", time.gmtime()),
            "command": trace_command(ws, swarm, claim, row) if claim else ""}
    has_chart = any(it.get("component") == "chart" for it in spec.get("layout") or [])
    title = f"{spec.get('title') or 'Stemma view'} · Stemma"
    page = index_html(boot, inline=True, include_vega=has_chart, title=html.escape(title))
    page = page.replace("</body>", f'<script type="application/json" id="stemma-spec">{_json_script(spec)}</script>\n</body>')
    if out is None:
        name = safe_name(f"{swarm}__{claim or 'swarm'}__{spec.get('id') or 'view'}") + ".html"
        out = ws.root / "exports" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return out
