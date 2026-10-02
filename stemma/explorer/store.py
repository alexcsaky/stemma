"""Saved view specifications: `views/<swarm>/<claim>/<id>.json` in the workspace.

A view records the ledger hash it was made for; when the ledger changes it is shown as stale. Kinds:
`fixed` (the rule-based default, never stored), `default` (generated from the trace profile), `question`
(answers to "ask a question"; pinned by default).
"""
from __future__ import annotations

import json
import time
from stemma.explorer.specs import fixed_claim_layout, fixed_swarm_layout, view_id
from stemma.explorer.profile import profile
from stemma.explorer.workspace import Workspace, write_atomic


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def save(ws: Workspace, spec: dict) -> dict:
    spec = dict(spec)
    spec.setdefault("created", _now())
    spec["id"] = spec.get("id") or view_id(spec)
    fo = spec["for"]
    d = ws.view_dir(fo["swarm"], fo.get("claim"))
    d.mkdir(parents=True, exist_ok=True)
    if spec.get("kind") == "default":  # one generated default per claim: older ones are kept as history
        for p in d.glob("*.json"):
            try:
                old = json.loads(p.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            if old.get("kind") == "default" and old.get("id") != spec["id"] and not old.get("superseded"):
                old["superseded"] = spec["created"]
                write_atomic(p, json.dumps(old, indent=2) + "\n")
    write_atomic(d / f"{spec['id']}.json", json.dumps(spec, indent=2) + "\n")
    return spec


def _annotate(ws: Workspace, spec: dict) -> dict:
    fo = spec.get("for") or {}
    if fo.get("claim"):
        try:
            cur = ws.ledger_hash(fo["swarm"], fo["claim"])
        except (KeyError, FileNotFoundError):
            cur = None
        spec["stale"] = bool(fo.get("ledger_hash") and cur and fo["ledger_hash"] != cur)
    else:
        spec["stale"] = False
    return spec


def list_views(ws: Workspace, swarm: str, claim: str | None, include_superseded: bool = False) -> list[dict]:
    d = ws.view_dir(swarm, claim)
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            v = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if v.get("deleted") or (v.get("superseded") and not include_superseded):
            continue
        out.append(_annotate(ws, v))
    order = {"default": 0, "question": 1}
    out.sort(key=lambda v: v.get("created") or "", reverse=True)  # newest first, then by kind (stable sort)
    out.sort(key=lambda v: (order.get(v.get("kind"), 2), not v.get("pinned")))
    return out


def fixed(ws: Workspace, swarm: str, claim: str | None) -> dict:
    if not claim:
        v = fixed_swarm_layout(ws, swarm)
    else:
        lo = ws.load(swarm, claim)
        v = fixed_claim_layout(profile(lo), lo)
    v["id"] = "fixed"
    v["stale"] = False
    return v


def get(ws: Workspace, swarm: str, claim: str | None, vid: str) -> dict:
    if vid == "fixed":
        return fixed(ws, swarm, claim)
    p = ws.view_dir(swarm, claim) / f"{vid}.json"
    if not p.exists() or "/" in vid or ".." in vid:
        raise KeyError(f"no view {vid!r}")
    return _annotate(ws, json.loads(p.read_text()))


def default_view(ws: Workspace, swarm: str, claim: str | None) -> dict:
    """The generated default if it passed its checks and is not stale; otherwise the fixed layout."""
    for v in list_views(ws, swarm, claim):
        if v.get("kind") == "default" and (v.get("checks") or {}).get("passed") and not v.get("stale"):
            return v
    return fixed(ws, swarm, claim)


def update(ws: Workspace, swarm: str, claim: str | None, vid: str, **fields) -> dict:
    p = ws.view_dir(swarm, claim) / f"{vid}.json"
    if not p.exists() or "/" in vid or ".." in vid:
        raise KeyError(f"no view {vid!r}")
    v = json.loads(p.read_text())
    v.update(fields)
    write_atomic(p, json.dumps(v, indent=2) + "\n")
    return _annotate(ws, v)

