"""View specifications: the component catalogue, the schema check, and the fixed default layouts
(Q7_EXPLORER.md, sections 5 and 6).

A specification is JSON:

    {"title": str, "for": {"swarm": str, "claim": str|null, "ledger_hash": str|null}, "why": str,
     "question": str|null, "filter": {...}, "layout": [{"component", "query", "filter", "options", "title", "text"}],
     "made_by": {...}, "checks": {...}}

Components are fixed and hand-built (static/js/components/); a specification can only choose and configure them.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from stemma.explorer import queries as Q
from stemma.explorer.queries import excerpt, pct

# option spec: name -> (type, allowed values or None, default, description)
CATALOGUE: dict[str, dict[str, Any]] = {
    "stat_tiles": {
        "queries": ["claims"], "scope": "both",
        "desc": "A row of headline numbers from the claim's row in claims() (or swarm totals on the swarm home).",
        "options": {"tiles": ("list", None, None, "fields to show, e.g. mentions, n_agents, n_reached, hops, roots, "
                              "corrections, correction_reach, relapses, unbacked_verifications, independent_sources")}},
    "takeaway": {
        "queries": [], "scope": "both",
        "desc": "Two to four sentences of plain text. Every sentence cites an anchor in square brackets, e.g. [m:<id>]. "
                "Numbers and quotes must come from the data.",
        "options": {}},
    "claim_table": {
        "queries": ["claims"], "scope": "swarm",
        "desc": "The swarm's claims ranked by interest; the swarm home.",
        "options": {"sort": ("enum", list(Q.CLAIM_SORTS), "score", "sort field"),
                    "limit": ("int", None, None, "rows to show")}},
    "agent_profile": {
        "queries": ["agents"], "scope": "swarm",
        "desc": "Per-agent profile across the swarm's claims: claims stated, reached, corrections missed.",
        "options": {}},
    "lineage_tree": {
        "queries": ["edges"], "scope": "claim",
        "desc": "The claim's family tree, left to right in time; edges styled by grade and coloured by strongest change.",
        "options": {"focus": ("enum", ["all", "key_hops", "main_chain"], "all", "which mentions to draw"),
                    "colour_by": ("enum", ["change", "grade"], "change", "edge colour")}},
    "swimlanes": {
        "queries": ["edges", "mentions"], "scope": "claim",
        "desc": "One lane per actor over time, with arrows for cross-actor hops and chips for changes.",
        "options": {"focus": ("enum", ["all", "key_hops"], "all", "draw every mention or only key hops"),
                    "chips": ("enum", ["all", "first_per_actor", "none"], "first_per_actor", "which change chips")}},
    "reach_matrix": {
        "queries": ["reach"], "scope": "claim",
        "desc": "Actor by time: unaware, exposed, asserted, doubted, corrected, relapsed.",
        "options": {"highlight": ("enum", list(Q.STATES) + ["none"], "none", "state to emphasise")}},
    "hardening_ladder": {
        "queries": ["mentions"], "scope": "claim",
        "desc": "Certainty over time along the main chain (or all mentions), marking hedge loss and certainty raised.",
        "options": {"chain": ("enum", ["main", "all"], "main", "the main chain, or every mention as dots")}},
    "sources_panel": {
        "queries": ["sources"], "scope": "claim",
        "desc": "For one mention: candidate sources with probabilities, including own earlier belief and independent origin.",
        "options": {"mention": ("mention", None, None, "mention id; default: the most uncertain cross-actor hop")}},
    "corroboration": {
        "queries": ["sources"], "scope": "claim",
        "desc": "Independent roots and which mentions descend from each; mentions that combine several roots.",
        "options": {}},
    "change_strip": {
        "queries": ["edges"], "scope": "claim",
        "desc": "Mutation labels over time, one row per label.",
        "options": {"include_benign": ("bool", None, False, "also show verbatim, paraphrase, summary")}},
    "marker_trail": {
        "queries": ["markers"], "scope": "claim",
        "desc": "Who carried each rare detail (hash, document name, quoted title, specific figure), in order.",
        "options": {"limit": ("int", None, 8, "markers to show")}},
    "checks": {
        "queries": ["checks"], "scope": "claim",
        "desc": "Verification claims and what (if anything) backs them.",
        "options": {}},
    "coverage": {
        "queries": ["coverage"], "scope": "claim",
        "desc": "What the trace cannot see: unobserved channels, exposure observed or inferred, grade mix.",
        "options": {}},
    "message_table": {
        "queries": ["mentions"], "scope": "claim",
        "desc": "The mentions as a table: time, actor, channel, stance, excerpt, source.",
        "options": {"limit": ("int", None, 60, "rows per page")}},
    "chart": {
        "queries": ["mentions", "edges", "claims", "agents", "checks", "sources", "markers"], "scope": "both",
        "desc": "A generic Vega-Lite chart over a query's rows, with Stemma's colours. Give options.vl with mark and "
                "encoding (fields must be row fields); no data or url.",
        "options": {"vl": ("object", None, None, "Vega-Lite mark, encoding and optional transform")}},
}

QUERY_FIELDS = {
    "mentions": ["mention_id", "event_id", "actor", "ts", "channel", "kind", "stance", "certainty", "figures",
                 "cited_source", "is_root", "lineage", "span", "value", "hedged", "parent", "parent_actor", "grade",
                 "labels", "p", "p_independent", "is_correction", "is_relapse", "key_hop", "main_chain", "n_sources"],
    "edges": ["edge_id", "child", "parent", "child_actor", "parent_actor", "child_ts", "parent_ts", "ts", "actor",
              "grade", "score", "labels", "change", "mutations", "cross_actor", "labeller", "p", "p_rank", "p_own",
              "p_independent", "p_unlisted", "chosen_by", "n_alternatives", "key_hop", "main_chain", "lineage"],
    "claims": list(Q.CLAIM_FIELDS) + ["not_reached_by_correction", "anchor"],
    "agents": ["actor", "claims_stated", "claims_reached", "missed_corrections", "is_agent"],
    "checks": ["mention_id", "actor", "ts", "check_type", "detail", "channel"],
    "sources": ["mention_id", "actor", "ts", "root", "n_sources", "p_independent", "p_own"],
    "markers": ["marker", "kind", "value", "weight", "mentions", "n_carriers"],
}
TILE_FIELDS = ("mentions", "n_agents", "n_reached", "hops", "roots", "corrections", "correction_reach", "relapses",
               "unbacked_verifications", "independent_sources", "score", "statements", "not_reached_by_correction")
SWARM_TILE_FIELDS = ("claims", "with_ledger", "agents", "seeded")
VL_KEYS = {"$schema", "mark", "encoding", "transform", "title", "width", "height", "description", "params", "config",
           "layer", "resolve", "selection"}
MAX_LAYOUT = 12


def view_id(spec: dict) -> str:
    core = {k: spec.get(k) for k in ("title", "for", "question", "filter", "layout")}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:12]


def _walk_urls(x: Any, path: str = "") -> list[str]:
    bad = []
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("url", "data", "datasets", "href") or (isinstance(v, str) and v.startswith(("http:", "https:", "javascript:"))):
                bad.append(f"{path}.{k}")
            bad += _walk_urls(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            bad += _walk_urls(v, f"{path}[{i}]")
    return bad


def _vl_fields(x: Any) -> set[str]:
    out = set()
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "field" and isinstance(v, str):
                out.add(v.split(".")[0])
            else:
                out |= _vl_fields(v)
    elif isinstance(x, list):
        for v in x:
            out |= _vl_fields(v)
    return out


def _vl_derived(vl: dict) -> set[str]:
    """Fields a transform creates (as, aggregate as, fold, ...), which encodings may then use."""
    out = set()
    for t in vl.get("transform") or []:
        if not isinstance(t, dict):
            continue
        a = t.get("as")
        if isinstance(a, str):
            out.add(a)
        elif isinstance(a, list):
            out |= {x for x in a if isinstance(x, str)}
        for key in ("aggregate", "window", "joinaggregate"):
            for item in t.get(key) or []:
                if isinstance(item, dict) and isinstance(item.get("as"), str):
                    out.add(item["as"])
    return out


def check_schema(spec: Any) -> list[str]:
    """Section 6, check 1: the specification parses, components and queries exist, filters use the vocabulary,
    options are valid."""
    errs: list[str] = []
    if not isinstance(spec, dict):
        return ["specification must be a JSON object"]
    if not isinstance(spec.get("title"), str) or not spec["title"].strip():
        errs.append("title must be a non-empty string")
    fo = spec.get("for")
    if not isinstance(fo, dict) or not isinstance(fo.get("swarm"), str):
        errs.append("for.swarm is required")
        fo = {}
    scope = "claim" if fo.get("claim") else "swarm"
    errs += [f"view filter: {e}" for e in Q.check_filter(spec.get("filter"))]
    lay = spec.get("layout")
    if not isinstance(lay, list) or not lay:
        return errs + ["layout must be a non-empty list"]
    if len(lay) > MAX_LAYOUT:
        errs.append(f"layout has {len(lay)} items (at most {MAX_LAYOUT})")
    for i, it in enumerate(lay):
        where = f"layout[{i}]"
        if not isinstance(it, dict):
            errs.append(f"{where} must be an object")
            continue
        comp = it.get("component")
        cat = CATALOGUE.get(comp)
        if not cat:
            errs.append(f"{where}: unknown component {comp!r} (allowed: {', '.join(CATALOGUE)})")
            continue
        where = f"{where} ({comp})"
        if cat["scope"] not in ("both", scope):
            errs.append(f"{where}: component works in a {cat['scope']} view only")
        unknown = set(it) - {"component", "query", "filter", "options", "title", "text", "note"}
        if unknown:
            errs.append(f"{where}: unknown keys {sorted(unknown)}")
        qn = it.get("query")
        if cat["queries"]:
            if qn is None:
                it["query"] = qn = cat["queries"][0]
            if qn not in cat["queries"]:
                errs.append(f"{where}: query {qn!r} not accepted (use {' or '.join(cat['queries'])})")
            if scope == "swarm" and qn not in Q.SWARM_QUERIES:
                errs.append(f"{where}: query {qn!r} needs a claim")
        elif qn:
            errs.append(f"{where}: takes no query")
        errs += [f"{where}: {e}" for e in Q.check_filter(it.get("filter"))]
        opts = it.get("options") or {}
        if not isinstance(opts, dict):
            errs.append(f"{where}: options must be an object")
            continue
        for k, v in opts.items():
            o = cat["options"].get(k)
            if not o:
                errs.append(f"{where}: unknown option {k!r} (allowed: {', '.join(cat['options']) or 'none'})")
                continue
            typ, allowed = o[0], o[1]
            if typ == "enum" and v not in allowed:
                errs.append(f"{where}: option {k} must be one of {allowed}")
            elif typ == "int" and (not isinstance(v, int) or isinstance(v, bool) or v < 1 or v > 1000):
                errs.append(f"{where}: option {k} must be an integer from 1 to 1000")
            elif typ == "bool" and not isinstance(v, bool):
                errs.append(f"{where}: option {k} must be true or false")
            elif typ == "mention" and not isinstance(v, str):
                errs.append(f"{where}: option {k} must be a mention id")
            elif typ == "list":
                fields = TILE_FIELDS if scope == "claim" else SWARM_TILE_FIELDS
                if not isinstance(v, list) or not v or any(x not in fields for x in v):
                    errs.append(f"{where}: option {k} must list fields from {', '.join(fields)}")
            elif typ == "object" and not isinstance(v, dict):
                errs.append(f"{where}: option {k} must be an object")
        if comp == "takeaway":
            t = it.get("text")
            if not isinstance(t, str) or not t.strip():
                errs.append(f"{where}: text is required")
            elif len(t) > 1500:
                errs.append(f"{where}: text is too long ({len(t)} characters, at most 1500)")
        if comp == "chart":
            vl = opts.get("vl")
            if not isinstance(vl, dict):
                errs.append(f"{where}: options.vl is required")
                continue
            extra = set(vl) - VL_KEYS
            if extra:
                errs.append(f"{where}: vl keys not allowed: {sorted(extra)}")
            if "mark" not in vl and "layer" not in vl:
                errs.append(f"{where}: vl needs a mark")
            bad = _walk_urls(vl)
            if bad:
                errs.append(f"{where}: vl may not load data or links ({', '.join(bad)})")
            fields = set(QUERY_FIELDS.get(qn, [])) | _vl_derived(vl)
            missing = sorted(f for f in _vl_fields(vl) if f not in fields)
            if missing:
                errs.append(f"{where}: vl uses fields not in {qn} rows: {missing} (fields: {', '.join(QUERY_FIELDS.get(qn, []))})")
    return errs


# ----------------------------------------------------------------------------------------------- fixed defaults


def _first_ts(prof: dict, anchor: str) -> str | None:
    return next((n["ts"] for n in prof["notable"] if n["anchor"] == anchor), None)


def hhmm(ts: str | None, multi_day: bool) -> str:
    if not ts:
        return "an unknown time"
    d = ts[8:10].lstrip("0")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    mo = months[int(ts[5:7]) - 1]
    return f"{d} {mo} {ts[11:16]}" if multi_day else ts[11:16]


def fixed_takeaway(prof: dict) -> str:
    """A deterministic takeaway from the profile; every figure and anchor comes from it, so it passes the
    provenance check by construction (and is checked anyway)."""
    size, notable = prof["size"], prof["notable"]
    multi = bool(size["first_ts"] and size["last_ts"] and size["first_ts"][:10] != size["last_ts"][:10])
    out = []
    root = next((n for n in notable if n["what"].startswith("first appearance")), None)
    who = f"{size['actors']} actors" if size["actors"] != 1 else "1 actor"
    if root:
        out.append(f"{root['actor']} stated it first at {hhmm(root['ts'], multi)} [{root['anchor']}]; "
                   f"the trace holds {size['mentions']} mentions from {who}.")
    c = prof["corrections"]
    fc = next((n for n in notable if n["what"] == "first correction"), None)
    if fc:
        s = (f"The first correction came from {fc['actor']} at {hhmm(fc['ts'], multi)} [{fc['anchor']}] and reached "
             f"{c['corrected_actors']} of {c['claim_actors']} actors who held the claim")
        if c["not_reached"]:
            s += f"; {len(c['not_reached'])} never got it."
        else:
            s += "."
        out.append(s)
    fr = next((n for n in notable if n["what"].startswith("first relapse")), None)
    r = prof["relapses"]
    if fr and r["count"]:
        out.append(f"{fr['actor']} relapsed at {hhmm(fr['ts'], multi)} [{fr['anchor']}]; "
                   f"{r['count']} relapses in all, by {len(r['actors'])} actors.")
    mut = next((n for n in notable if n.get("edge") and "first edge labelled" in n["what"]), None)
    if mut and len(out) < 4:
        lb = mut["what"].split("labelled ", 1)[1].split(" (", 1)[0].replace("_", " ")
        out.append(f"The first {lb} was {mut['actor']}'s at {hhmm(mut['ts'], multi)} [{mut['edge']}].")
    if prof["exposure"] == "inferred":
        out.append("Exposure here is inferred from shared channels, not observed, so read every source as a likely "
                   "path rather than a logged read.")
    return " ".join(out)


def pick_focus_mention(prof: dict, lo) -> str | None:
    """The mention the sources panel opens on: the first cross-actor hop whose chosen source is most contested
    (probability closest to one half, with alternatives listed)."""
    best, best_key = None, None
    for c, ed in lo.edge.items():
        if ed.get("p") is None or lo.m[c]["actor"] == lo.m[ed["parent_mention"]]["actor"]:
            continue
        k = (len(ed.get("alternatives") or []) > 0, -abs((ed.get("p") or 1.0) - 0.5))
        if best_key is None or k > best_key:
            best, best_key = c, k
    if best:
        return best
    return next(iter(lo.edge), None)


def fixed_claim_layout(prof: dict, lo) -> dict:
    """The fixed default layout: always available, no LLM. Chosen by simple rules from the profile."""
    size, shape = prof["size"], prof["shape"]
    big = "large" in shape
    lay: list[dict] = [{"component": "stat_tiles", "query": "claims"},
                       {"component": "takeaway", "text": fixed_takeaway(prof), "title": "What happened"}]
    if prof["corrections"]["count"] or prof["relapses"]["count"]:
        lay.append({"component": "reach_matrix", "query": "reach",
                    "options": {"highlight": "relapsed" if prof["relapses"]["count"] else "corrected"}})
    if size["mentions"] <= 150:
        lay.append({"component": "lineage_tree", "query": "edges"})
    else:
        lay.append({"component": "swimlanes", "query": "edges", "options": {"focus": "key_hops" if big else "all"}})
    if "hedge_loss" in shape or prof["hedging"]["hedge_dropped"]:
        lay.append({"component": "hardening_ladder", "query": "mentions"})
    if any(not k in ("verbatim", "paraphrase", "summary") for k in prof["labels"]):
        lay.append({"component": "change_strip", "query": "edges"})
    if "multiple_independent_roots" in shape:
        lay.append({"component": "corroboration", "query": "sources"})
    fm = pick_focus_mention(prof, lo)
    if fm:
        lay.append({"component": "sources_panel", "query": "sources", "options": {"mention": fm}})
    if prof["markers"]:
        lay.append({"component": "marker_trail", "query": "markers"})
    if lo.checks:
        lay.append({"component": "checks", "query": "checks"})
    lay.append({"component": "coverage", "query": "coverage"})
    if len(lay) < MAX_LAYOUT:
        lay.append({"component": "message_table", "query": "mentions"})
    lay = lay[:MAX_LAYOUT]
    why = "Fixed layout chosen by rules from the trace profile (" + (", ".join(shape) or "no special shape") + ")."
    return {"title": prof["title"] if len(prof["title"]) <= 90 else prof["claim"], "for": {"swarm": lo.swarm, "claim": lo.claim,
            "ledger_hash": lo.hash}, "why": why, "layout": lay, "kind": "fixed",
            "made_by": {"model": None, "rule": "fixed_claim_layout"}}


def fixed_swarm_layout(ws, swarm: str) -> dict:
    e = ws.swarm(swarm)
    lay = [{"component": "stat_tiles", "query": "claims", "options": {"tiles": ["claims", "with_ledger", "agents", "seeded"]}},
           {"component": "claim_table", "query": "claims", "options": {"sort": "score"}},
           {"component": "agent_profile", "query": "agents"}]
    return {"title": e["label"], "for": {"swarm": swarm, "claim": None, "ledger_hash": None},
            "why": "Swarm home: claims ranked by interest, and agents across claims.", "layout": lay, "kind": "fixed",
            "made_by": {"model": None, "rule": "fixed_swarm_layout"}}


def describe_catalogue() -> str:
    """The catalogue as the LLM sees it."""
    lines = []
    for name, c in CATALOGUE.items():
        q = " or ".join(c["queries"]) or "none"
        opts = "; ".join(f"{k} ({o[0]}{': ' + ', '.join(map(str, o[1])) if o[1] else ''}): {o[3]}" for k, o in c["options"].items())
        lines.append(f"- {name} [query: {q}; {c['scope']} views] {c['desc']}" + (f" Options: {opts}." if opts else ""))
    lines.append("Filters (on the view or on one component): " + "; ".join(f"{k}: {v[0]}" for k, v in Q.FILTERS.items()) + ".")
    lines.append("Labels: " + ", ".join(Q.LABELS) + ". Stances: " + ", ".join(Q.STANCES) + ".")
    lines.append("Chart row fields: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in QUERY_FIELDS.items()) + ".")
    return "\n".join(lines)


__all__ = ["CATALOGUE", "check_schema", "fixed_claim_layout", "fixed_swarm_layout", "view_id", "describe_catalogue",
           "excerpt", "pct"]
