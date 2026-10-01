"""Typed queries over ledgers (Q7_EXPLORER.md, section 4).

Views never see raw files: every component binds to one of these queries plus filters from a fixed vocabulary.
Each query returns {"query", "rows", "total", "meta"}; rows carry the ids that anchors use
(`m:<mention_id>`, `e:<child mention id>` for the edge into that mention, `ev:<event_id>`, `c:<claim_id>`).
Raw texts are only returned by `evidence(mark)`.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any

from stemma.engine.markers import markers as markers_in
from stemma.report.html import BENIGN, LABEL_KIND, edge_kind
from stemma.explorer.workspace import Loaded, Workspace

QUERIES = ("claims", "mentions", "edges", "reach", "sources", "checks", "coverage", "markers", "agents", "evidence")
SWARM_QUERIES = ("claims", "agents")
LABELS = tuple(LABEL_KIND)
GRADES = ("A", "B", "C", "D")
STANCES = ("assert", "hedge", "query", "deny", "correct", "act", "claim_verified")
KINDS = ("message", "memory", "revision", "tool_call", "tool_result", "file", "read")
STATES = ("unaware", "exposed", "asserted", "doubted", "corrected", "relapsed")
# filter vocabulary: name -> (type, description)
FILTERS = {
    "time": ("[start, end] ISO timestamps or dates; either may be null", "range"),
    "agents": ("actors (agents or humans) by display name", "list"),
    "channels": ("channels, e.g. general, memory:o3, board", "list"),
    "labels": ("mutation labels on the edge into a mention", "list"),
    "grades": ("edge grades A to D", "list"),
    "stances": ("mention stances", "list"),
    "kinds": ("event kinds", "list"),
    "p_min": ("minimum probability of the chosen source (0 to 1)", "number"),
}
EXCERPT = 220


class QueryError(ValueError):
    pass


def check_filter(f: dict | None) -> list[str]:
    """Problems with a filter, against the fixed vocabulary (values that name agents or channels are checked
    against the data by the data check, not here)."""
    errs = []
    if f is None:
        return errs
    if not isinstance(f, dict):
        return ["filter must be an object"]
    for k, v in f.items():
        if k not in FILTERS:
            errs.append(f"unknown filter {k!r} (allowed: {', '.join(FILTERS)})")
            continue
        if k == "time":
            if not (isinstance(v, list) and len(v) == 2 and all(x is None or isinstance(x, str) for x in v)):
                errs.append("filter time must be [start, end]")
        elif k == "p_min":
            if not isinstance(v, (int, float)) or not 0 <= v <= 1:
                errs.append("filter p_min must be a number from 0 to 1")
        else:
            if not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
                errs.append(f"filter {k} must be a list of strings")
                continue
            vocab = {"labels": LABELS, "grades": GRADES, "stances": STANCES, "kinds": KINDS}.get(k)
            bad = [x for x in v if vocab and x not in vocab]
            if bad:
                errs.append(f"filter {k}: unknown value(s) {bad} (allowed: {', '.join(vocab)})")
    return errs


def merge_filters(*fs: dict | None) -> dict:
    """Intersection of filters (view-wide filter bar and a component's own filter)."""
    out: dict[str, Any] = {}
    for f in fs:
        for k, v in (f or {}).items():
            if v in (None, [], ""):
                continue
            if k not in out:
                out[k] = v
            elif k == "time":
                a, b = out[k]
                c, d = v
                out[k] = [max(x for x in (a, c) if x) if (a or c) else None,
                          min(x for x in (b, d) if x) if (b or d) else None]
            elif k == "p_min":
                out[k] = max(out[k], v)
            else:
                out[k] = [x for x in out[k] if x in set(v)]
    return out


def _in_time(ts: str | None, rng) -> bool:
    if not rng:
        return True
    a, b = rng
    t = ts or ""
    if a and t < a:
        return False
    if b:
        hi = b + "￿" if len(b) < 27 else b
        if t > hi:
            return False
    return True


def mention_passes(lo: Loaded, m: dict, f: dict) -> bool:
    if not f:
        return True
    if not _in_time(m.get("ts"), f.get("time")):
        return False
    for k, field in (("agents", "actor"), ("channels", "channel"), ("stances", "stance"), ("kinds", "kind")):
        if f.get(k) and m.get(field) not in f[k]:
            return False
    if f.get("labels") or f.get("grades") or f.get("p_min") is not None:
        ed = lo.edge.get(m["mention_id"])
        if not ed:
            return False
        if f.get("labels") and not set(ed.get("labels") or []) & set(f["labels"]):
            return False
        if f.get("grades") and ed.get("grade") not in f["grades"]:
            return False
        if f.get("p_min") is not None and (ed.get("p") is None or ed["p"] < f["p_min"]):
            return False
    return True


def excerpt(s: str | None, n: int = EXCERPT) -> str:
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _figures(m: dict) -> list[str]:
    return list((m.get("unit_values") or {}).get("numbers") or [])


def mention_row(lo: Loaded, m: dict) -> dict:
    mid = m["mention_id"]
    ed = lo.edge.get(mid)
    st = m.get("statement") or {}
    return {
        "mention_id": mid, "event_id": m["event_id"], "actor": m["actor"], "ts": m.get("ts"),
        "channel": m.get("channel"), "kind": m.get("kind"), "stance": m.get("stance"),
        "certainty": m.get("certainty"), "figures": _figures(m), "cited_source": m.get("cited_source"),
        "is_root": bool(m.get("is_root")) or ed is None, "lineage": m.get("cluster") or "claim",
        "span": excerpt(m.get("span_text") or m.get("text")),
        "value": st.get("value"), "hedged": st.get("hedged"),
        "parent": ed["parent_mention"] if ed else None, "parent_actor": lo.m[ed["parent_mention"]]["actor"] if ed else None,
        "grade": ed.get("grade") if ed else None, "labels": (ed.get("labels") or []) if ed else [],
        "p": ed.get("p") if ed else None, "p_independent": m.get("p_independent"),
        "is_correction": mid in lo.corrections or m.get("stance") == "correct",
        "is_relapse": mid in lo.relapses, "key_hop": mid in lo.key_hops, "main_chain": mid in lo.main_set,
        "n_sources": lo.n_sources.get(mid, 1),
    }


def edge_row(lo: Loaded, ed: dict) -> dict:
    c, p = lo.m[ed["child_mention"]], lo.m[ed["parent_mention"]]
    labels = ed.get("labels") or []
    return {
        "edge_id": ed["child_mention"], "child": ed["child_mention"], "parent": ed["parent_mention"],
        "child_actor": c["actor"], "parent_actor": p["actor"], "child_ts": c.get("ts"), "parent_ts": p.get("ts"),
        "ts": c.get("ts"), "actor": c["actor"], "grade": ed.get("grade"), "score": ed.get("score"),
        "labels": labels, "change": edge_kind(labels), "mutations": [x for x in labels if x not in BENIGN],
        "cross_actor": c["actor"] != p["actor"], "labeller": ed.get("labeller"), "p": ed.get("p"), "p_rank": ed.get("p_rank"), "p_own": ed.get("p_own"),
        "p_independent": ed.get("p_independent"), "p_unlisted": ed.get("p_unlisted"), "chosen_by": ed.get("chosen_by"),
        "n_alternatives": len(ed.get("alternatives") or []),
        "key_hop": ed["child_mention"] in lo.key_hops, "main_chain": ed["child_mention"] in lo.main_set,
        "lineage": c.get("cluster") or "claim",
    }


def _result(name: str, rows: list, total: int, meta: dict | None = None) -> dict:
    return {"query": name, "rows": rows, "total": total, "meta": meta or {}}


# ----------------------------------------------------------------------------------------------- swarm queries


CLAIM_FIELDS = ("claim_id", "title", "kind", "score", "swarm_rank", "rank", "n_agents", "n_reached", "mentions",
                "statements", "hops", "roots", "first_ts", "last_ts", "values", "certainty_trend", "labels",
                "grades", "corrections", "correction_reach", "relapses", "relapse_share", "unbacked_verifications",
                "independent_sources", "signals", "has_ledger", "agents")
CLAIM_SORTS = ("score", "mentions", "n_reached", "relapses", "corrections", "hops", "first_ts", "independent_sources",
               "unbacked_verifications")


def q_claims(ws: Workspace, swarm: str, f: dict | None = None, sort: str = "score", limit: int | None = None) -> dict:
    e = ws.swarm(swarm)
    rows = list(e["claims"].values())
    total = len(rows)
    f = f or {}
    out = []
    for r in rows:
        if f.get("agents") and not set(r.get("agents") or []) & set(f["agents"]):
            continue
        if f.get("labels") and not set((r.get("labels") or {})) & set(f["labels"]):
            continue
        if f.get("grades") and not set((r.get("grades") or {})) & set(f["grades"]):
            continue
        if f.get("time"):
            a, b = f["time"]
            if a and (r.get("last_ts") or "") < a:
                continue
            if b and (r.get("first_ts") or "") > b + "￿":
                continue
        row = {k: r.get(k) for k in CLAIM_FIELDS}
        row["not_reached_by_correction"] = len(r.get("not_reached_by_correction") or [])
        row["anchor"] = "c:" + r["claim_id"]
        out.append(row)
    if sort not in CLAIM_SORTS:
        raise QueryError(f"unknown sort {sort!r} (allowed: {', '.join(CLAIM_SORTS)})")
    if sort == "first_ts":
        out.sort(key=lambda r: (r.get(sort) is None, r.get(sort) or ""))
    else:
        out.sort(key=lambda r: (r.get(sort) is not None, r.get(sort) or 0), reverse=True)
    if limit:
        out = out[:limit]
    return _result("claims", out, total, {"swarm": swarm, "sort": sort})


def q_agents(ws: Workspace, swarm: str, f: dict | None = None) -> dict:
    """Per-agent profile across the swarm's claims (from the claim rows; no ledger needs to be loaded)."""
    e = ws.swarm(swarm)
    prof: dict[str, dict] = {}
    for r in e["claims"].values():
        for a in r.get("agents") or []:
            p = prof.setdefault(a, {"actor": a, "claims_stated": 0, "claims_reached": 0, "missed_corrections": 0,
                                    "claims": []})
            p["claims_stated"] += 1
            if len(p["claims"]) < 8:
                p["claims"].append(r["claim_id"])
        for a in r.get("agents_reached") or []:
            if a in prof:
                prof[a]["claims_reached"] += 1
        for a in r.get("not_reached_by_correction") or []:
            if a in prof:
                prof[a]["missed_corrections"] += 1
    from stemma.report.html import AGENT_RE
    rows = sorted(prof.values(), key=lambda p: (-p["claims_stated"], p["actor"]))
    for p in rows:
        p["is_agent"] = bool(AGENT_RE.match(p["actor"])) or bool(re.match(r"^A\d+$", p["actor"]))
    if f and f.get("agents"):
        rows = [p for p in rows if p["actor"] in f["agents"]]
    return _result("agents", rows, len(prof), {"swarm": swarm})


# ----------------------------------------------------------------------------------------------- claim queries


def q_mentions(lo: Loaded, f: dict | None = None) -> dict:
    f = f or {}
    rows = [mention_row(lo, m) for m in lo.mentions if mention_passes(lo, m, f)]
    return _result("mentions", rows, len(lo.mentions), _claim_meta(lo))


def q_edges(lo: Loaded, f: dict | None = None) -> dict:
    f = f or {}
    rows = [edge_row(lo, ed) for c, ed in lo.edge.items() if mention_passes(lo, lo.m[c], f)]
    rows.sort(key=lambda r: (r["ts"] or "", r["edge_id"]))
    # nodes: every mention an edge touches plus filtered roots, so a tree can be drawn from this result alone
    keep = {r["child"] for r in rows} | {r["parent"] for r in rows}
    keep |= {m["mention_id"] for m in lo.mentions if m["mention_id"] not in lo.edge and mention_passes(lo, m, {
        k: v for k, v in f.items() if k not in ("labels", "grades", "p_min")})}
    nodes = [mention_row(lo, m) for m in lo.mentions if m["mention_id"] in keep]
    meta = _claim_meta(lo)
    meta["nodes"] = nodes
    return _result("edges", rows, len(lo.edge), meta)


def _claim_meta(lo: Loaded) -> dict:
    return {"swarm": lo.swarm, "claim": lo.claim, "ledger_hash": lo.hash, "actors": lo.actors,
            "main_chain": lo.main_chain, "first_ts": lo.mentions[0]["ts"] if lo.mentions else None,
            "last_ts": lo.mentions[-1]["ts"] if lo.mentions else None}


def first_mention_by_actor(lo: Loaded) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in lo.mentions:
        out.setdefault(m["actor"], m["mention_id"])
    return out


def claim_anchors(lo: Loaded) -> dict[str, str]:
    """Anchors for headline numbers: the first of each kind of thing a stat tile counts."""
    out = {}
    roots = [m["mention_id"] for m in lo.mentions if m["mention_id"] not in lo.edge]
    if roots:
        out["roots"] = "m:" + roots[0]
        out["mentions"] = "m:" + roots[0]
    corr = sorted((c for c in lo.corrections if c in lo.m), key=lambda c: lo.m[c].get("ts") or "")
    if corr:
        out["corrections"] = "m:" + corr[0]
        out["correction_reach"] = "m:" + corr[0]
    rel = sorted((r for r in lo.relapses if r in lo.m), key=lambda c: lo.m[c].get("ts") or "")
    if rel:
        out["relapses"] = "m:" + rel[0]
    chk = [c["mention_id"] for c in lo.checks if c.get("check_type") == "verification_claim_without_check" and c.get("mention_id") in lo.m]
    if chk:
        out["unbacked_verifications"] = "m:" + min(chk, key=lambda c: lo.m[c].get("ts") or "")
    hop = next((c for c, ed in sorted(lo.edge.items(), key=lambda kv: lo.m[kv[0]].get("ts") or "")
                if lo.m[c]["actor"] != lo.m[ed["parent_mention"]]["actor"]), None)
    if hop:
        out["hops"] = "e:" + hop
    return out


def q_reach(lo: Loaded, f: dict | None = None) -> dict:
    r = lo.reach or {}
    mx = r.get("matrix") or {"actors": [], "times": [], "states": []}
    f = f or {}
    actors = list(mx.get("actors") or [])
    states = list(mx.get("states") or [])
    times = list(mx.get("times") or [])
    keep_t = [i for i, t in enumerate(times) if _in_time(t, f.get("time"))]
    rows = []
    for a, row in zip(actors, states):
        if f.get("agents") and a not in f["agents"]:
            continue
        rows.append({"actor": a, "states": [row[i] for i in keep_t] if row else [],
                     "final": row[keep_t[-1]] if row and keep_t else None,
                     "corrected": a in set(r.get("corrected_actors") or []),
                     "relapsed": any(x.get("actor") == a for x in r.get("relapses") or [])})
    first_corr = sorted((lo.m[c] for c in r.get("corrections") or [] if c in lo.m), key=lambda m: m.get("ts") or "")
    rel = [x for x in r.get("relapses") or [] if isinstance(x, dict) and x.get("mention_id") in lo.m]
    first_rel: dict[str, str] = {}
    for x in sorted(rel, key=lambda x: x.get("ts") or ""):
        first_rel.setdefault(x["actor"], x["mention_id"])
    first_c: dict[str, str] = {}
    for m in first_corr:
        first_c.setdefault(m["actor"], m["mention_id"])
    meta = {**_claim_meta(lo), "times": [times[i] for i in keep_t], "reach": r.get("reach"),
            "claim_actors": r.get("claim_actors") or [], "corrected_actors": r.get("corrected_actors") or [],
            "corrections": len(r.get("corrections") or []), "relapses": len(rel),
            "first_correction": first_corr[0]["mention_id"] if first_corr else None,
            "first_correction_by_actor": first_c, "first_relapse_by_actor": first_rel,
            "first_mention_by_actor": first_mention_by_actor(lo),
            "not_reached": [a for a in (r.get("claim_actors") or []) if a not in set(r.get("corrected_actors") or [])]
            if r.get("corrections") else []}
    return _result("reach", rows, len(actors), meta)


def sources_for(lo: Loaded, mid: str) -> dict:
    """Candidate sources of one mention with probabilities, including own earlier belief and independent origin."""
    m = lo.m[mid]
    ed = lo.edge.get(mid)
    cands = []
    if ed:
        own_actor = m["actor"]
        cands.append({"mention_id": ed["parent_mention"], "chosen": True, "grade": ed.get("grade"), "p": ed.get("p")})
        for a in ed.get("alternatives") or []:
            if a.get("parent_mention") in lo.m:
                cands.append({"mention_id": a["parent_mention"], "chosen": False, "grade": a.get("grade"), "p": a.get("p")})
        for c in cands:
            pm = lo.m[c["mention_id"]]
            c.update({"actor": pm["actor"], "ts": pm.get("ts"), "channel": pm.get("channel"), "own": pm["actor"] == own_actor,
                      "span": excerpt(pm.get("span_text") or pm.get("text"), 160)})
    p_ind = ed.get("p_independent") if ed else m.get("p_independent", 1.0)
    has_p = ed is not None and ed.get("p") is not None
    return {"mention_id": mid, "actor": m["actor"], "ts": m.get("ts"), "span": excerpt(m.get("span_text") or m.get("text"), 200),
            "candidates": cands, "p_own": ed.get("p_own") if ed else None, "p_independent": p_ind if (has_p or not ed) else None,
            "p_unlisted": ed.get("p_unlisted") if ed else None, "chosen_by": ed.get("chosen_by") if ed else None,
            "p_rank": ed.get("p_rank") if ed else None, "has_probabilities": has_p or ed is None,
            "roots": lo.candidate_roots(mid), "n_sources": lo.n_sources.get(mid, 1)}


def q_sources(lo: Loaded, f: dict | None = None, mention: str | None = None) -> dict:
    """Independent roots per mention; with `mention`, that mention's candidate sources."""
    f = f or {}
    roots = [m["mention_id"] for m in lo.mentions if m["mention_id"] not in lo.edge]
    desc: dict[str, list[str]] = defaultdict(list)
    for mid in lo.m:
        desc[lo.root_of[mid]].append(mid)
    rows = []
    for m in lo.mentions:
        if not mention_passes(lo, m, f):
            continue
        mid = m["mention_id"]
        rows.append({"mention_id": mid, "actor": m["actor"], "ts": m.get("ts"), "root": lo.root_of[mid],
                     "roots": lo.candidate_roots(mid), "n_sources": lo.n_sources.get(mid, 1),
                     "p_independent": (lo.edge[mid].get("p_independent") if mid in lo.edge else m.get("p_independent")),
                     "p_own": lo.edge[mid].get("p_own") if mid in lo.edge else None})
    root_rows = []
    for r in roots:
        rm = lo.m[r]
        ds = desc.get(r, [])
        root_rows.append({"mention_id": r, "actor": rm["actor"], "ts": rm.get("ts"), "lineage": rm.get("cluster") or "claim",
                          "descendants": len(ds) - 1, "actors": sorted({lo.m[d]["actor"] for d in ds}),
                          "is_correction": r in lo.corrections or rm.get("stance") == "correct",
                          "span": excerpt(rm.get("span_text") or rm.get("text"), 160),
                          "p_independent": rm.get("p_independent")})
    root_rows.sort(key=lambda r: (-r["descendants"], r["ts"] or ""))
    meta = {**_claim_meta(lo), "roots": root_rows,
            "multi_source": sum(1 for r in rows if r["n_sources"] > 1)}
    if mention:
        if mention not in lo.m:
            raise QueryError(f"unknown mention {mention!r}")
        meta["focus"] = sources_for(lo, mention)
    return _result("sources", rows, len(lo.mentions), meta)


def q_checks(lo: Loaded, f: dict | None = None) -> dict:
    f = f or {}
    rows = []
    for c in lo.checks:
        m = lo.m.get(c.get("mention_id"))
        if m is None or not mention_passes(lo, m, f):
            continue
        rows.append({"mention_id": c["mention_id"], "actor": m["actor"], "ts": m.get("ts"), "check_type": c.get("check_type"),
                     "detail": excerpt(c.get("detail"), 400), "channel": m.get("channel")})
    rows.sort(key=lambda r: r["ts"] or "")
    return _result("checks", rows, len(lo.checks), {**_claim_meta(lo), "by_type": dict(Counter(r["check_type"] for r in rows))})


def exposure_inferred(lo: Loaded) -> bool:
    cov = lo.coverage or {}
    return any("inferred" in str(x) for x in cov.get("channels_not_observed") or [])


def q_coverage(lo: Loaded, f: dict | None = None) -> dict:
    cov = lo.coverage or {}
    rows = [{"item": x, "kind": "not observed"} for x in cov.get("channels_not_observed") or []]
    rows += [{"item": x, "kind": "note"} for x in cov.get("notes") or []]
    meta = {**_claim_meta(lo), "edge_grade_share": cov.get("edge_grade_share") or {},
            "rows_missing_ts": cov.get("rows_missing_ts"), "identity_ambiguity": cov.get("identity_ambiguity"),
            "exposure": "inferred" if exposure_inferred(lo) else "observed",
            "labeller": lo.meta.get("labeller"), "matcher": lo.meta.get("matcher") or "seeded"}
    return _result("coverage", rows, len(rows), meta)


def strong_marker(mk: str) -> bool:
    """The rule `marker_expansion` uses: small whole numbers and short quoted phrases are everyday, not distinctive."""
    if mk.startswith("num:") and mk[4:].isdigit() and int(mk[4:]) < 1000:
        return False
    if mk.startswith("quote:") and len(mk[6:].split()) < 3:
        return False
    return True


def q_markers(lo: Loaded, f: dict | None = None, include_weak: bool = False) -> dict:
    f = f or {}
    rows = []
    allm = lo.markers(getattr(lo, "cache_dir", None))
    for r in allm:
        if not include_weak and not strong_marker(r["marker"]):
            continue
        carriers = [c for c in r["carriers"] if c.get("mention_id") and mention_passes(lo, lo.m[c["mention_id"]], f)]
        if len(carriers) < 2:
            continue
        kind, _, val = r["marker"].partition(":")
        rows.append({"marker": r["marker"], "kind": kind, "value": val, "weight": r["weight"], "mentions": r["mentions"],
                     "carriers": carriers, "n_carriers": len(carriers)})
    return _result("markers", rows, len(allm), _claim_meta(lo))


# ----------------------------------------------------------------------------------------------- evidence


def _spans(text: str, span: str | None, extra: list[str]) -> list[list[int]]:
    """Character ranges to highlight in `text`: the matched span, then distinctive details shared with the other side."""
    out = []
    if span:
        i = text.find(span)
        if i < 0:
            i = text.lower().find(span.lower())
        if i >= 0:
            out.append([i, i + len(span), "span"])
    for x in extra:
        for mm in re.finditer(re.escape(x), text):
            out.append([mm.start(), mm.end(), "shared"])
    return out


def _mention_evidence(lo: Loaded, mid: str, shared: list[str] | None = None) -> dict:
    m = lo.m[mid]
    text = m.get("text") or m.get("span_text") or ""
    return {"mention_id": mid, "event_id": m["event_id"], "actor": m["actor"], "ts": m.get("ts"),
            "channel": m.get("channel"), "kind": m.get("kind"), "stance": m.get("stance"), "certainty": m.get("certainty"),
            "figures": _figures(m), "cited_source": m.get("cited_source"), "raw_ref": m.get("raw_ref"),
            "text": text, "truncated": len(text) >= 4000, "span_text": m.get("span_text"),
            "spans": _spans(text, m.get("span_text"), shared or []), "statement": m.get("statement"),
            "span_outside": bool(m.get("span_text")) and m.get("span_text") not in text and m.get("span_text").lower() not in text.lower(),
            "lineage": m.get("cluster") or "claim", "is_root": mid not in lo.edge,
            "is_correction": mid in lo.corrections or m.get("stance") == "correct", "is_relapse": mid in lo.relapses}


def _shared_details(a: str, b: str) -> list[str]:
    """Figures and distinctive details both texts contain, as they are written in the first."""
    out = []
    common = markers_in(a) & markers_in(b)
    for mk in common:
        v = mk.partition(":")[2]
        if v and v.lower() in a.lower():
            i = a.lower().find(v.lower())
            out.append(a[i:i + len(v)])
    return out[:12]


def q_evidence(lo: Loaded, anchor: str) -> dict:
    kind, _, ident = anchor.partition(":")
    if kind == "m":
        if ident not in lo.m:
            raise QueryError(f"unresolved anchor {anchor}")
        out = {"anchor": anchor, "type": "mention", "mention": _mention_evidence(lo, ident)}
        ed = lo.edge.get(ident)
        out["edge"] = _edge_evidence(lo, ed) if ed else None
        out["sources"] = sources_for(lo, ident)
        out["checks"] = [c for c in lo.checks if c.get("mention_id") == ident]
        return out
    if kind == "e":
        ed = lo.edge.get(ident)
        if not ed:
            raise QueryError(f"unresolved anchor {anchor}")
        return {"anchor": anchor, "type": "edge", **_edge_evidence(lo, ed), "sources": sources_for(lo, ident)}
    if kind == "ev":
        ids = lo.by_event.get(ident)
        if not ids:
            raise QueryError(f"unresolved anchor {anchor}")
        out = q_evidence(lo, "m:" + ids[0])
        out.update({"anchor": anchor, "type": "event", "event_id": ident, "mentions_of_event": ids})
        return out
    raise QueryError(f"unknown anchor kind in {anchor!r} (m:, e:, ev:)")


def _edge_evidence(lo: Loaded, ed: dict) -> dict:
    c, p = lo.m[ed["child_mention"]], lo.m[ed["parent_mention"]]
    ct, pt = c.get("text") or c.get("span_text") or "", p.get("text") or p.get("span_text") or ""
    shared_c = _shared_details(ct, pt)
    shared_p = _shared_details(pt, ct)
    labels = ed.get("labels") or []
    return {"edge_id": ed["child_mention"], "grade": ed.get("grade"), "score": ed.get("score"), "labels": labels,
            "change": edge_kind(labels), "label_rationale": ed.get("label_rationale"), "labeller": ed.get("labeller"),
            "evidence": (ed.get("evidence") or {}).get("text"), "raw_refs": (ed.get("evidence") or {}).get("raw_refs") or [],
            "p": ed.get("p"), "p_rank": ed.get("p_rank"), "p_own": ed.get("p_own"), "p_independent": ed.get("p_independent"),
            "p_unlisted": ed.get("p_unlisted"), "chosen_by": ed.get("chosen_by"),
            "child": _mention_evidence(lo, ed["child_mention"], shared_c),
            "parent": _mention_evidence(lo, ed["parent_mention"], shared_p)}


def resolve(lo: Loaded | None, anchor: str, ws: Workspace | None = None, swarm: str | None = None) -> bool:
    kind, _, ident = anchor.partition(":")
    if kind == "c":
        return ws is not None and swarm is not None and ident in ws.swarm(swarm)["claims"]
    if lo is None:
        return False
    if kind == "m":
        return ident in lo.m
    if kind == "e":
        return ident in lo.edge
    if kind == "ev":
        return ident in lo.by_event
    return False


# ----------------------------------------------------------------------------------------------- dispatch


def run(ws: Workspace, name: str, swarm: str, claim: str | None = None, f: dict | None = None, **params) -> dict:
    if name not in QUERIES:
        raise QueryError(f"unknown query {name!r}")
    errs = check_filter(f)
    if errs:
        raise QueryError("; ".join(errs))
    if name == "claims":
        return q_claims(ws, swarm, f, sort=params.get("sort") or "score", limit=params.get("limit"))
    if name == "agents":
        return q_agents(ws, swarm, f)
    if not claim:
        raise QueryError(f"query {name} needs a claim")
    lo = ws.load(swarm, claim)
    if name == "evidence":
        return q_evidence(lo, params["anchor"])
    if name == "sources":
        return q_sources(lo, f, mention=params.get("mention"))
    return {"mentions": q_mentions, "edges": q_edges, "reach": q_reach, "checks": q_checks,
            "coverage": q_coverage, "markers": q_markers}[name](lo, f)


def pct(x: float | None) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{round(100 * x)}%"
