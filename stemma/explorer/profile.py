"""Deterministic trace profile (Q7_EXPLORER.md, section 5, "How the default view is chosen").

The profile is what the LLM sees instead of the data: size, exposure, grade mix, corrections and their reach,
relapses, independent sources, number changes, hedging, checks, markers, and a short list of notable mentions with
their anchors and excerpts (the only things a takeaway may cite). It also feeds the fixed default layout.
"""
from __future__ import annotations

from collections import Counter

from stemma.explorer.queries import excerpt, exposure_inferred, q_markers
from stemma.explorer.workspace import Loaded, is_benign
from stemma.schema import parse_ts

LARGE = 300  # above this many mentions a view should open on aggregates


def _hours(a: str | None, b: str | None) -> float | None:
    try:
        return round((parse_ts(b) - parse_ts(a)).total_seconds() / 3600, 1)
    except (TypeError, ValueError):
        return None


def note(lo: Loaded, mid: str, what: str) -> dict:
    m = lo.m[mid]
    return {"anchor": "m:" + mid, "what": what, "actor": m["actor"], "ts": m.get("ts"),
            "excerpt": excerpt(m.get("span_text") or m.get("text"), 180)}


def profile(lo: Loaded) -> dict:
    ms, edges = lo.mentions, list(lo.edge.values())
    row = lo.row or {}
    labels = Counter(lb for ed in edges for lb in ed.get("labels") or [])
    grades = Counter(ed.get("grade") for ed in edges)
    n_e = max(1, len(edges))
    reach = lo.reach or {}
    claim_actors = list(reach.get("claim_actors") or [])
    corrected = list(reach.get("corrected_actors") or [])
    corr_ids = sorted((c for c in lo.corrections if c in lo.m), key=lambda c: lo.m[c].get("ts") or "")
    rel = sorted((r for r in reach.get("relapses") or [] if isinstance(r, dict) and r.get("mention_id") in lo.m),
                 key=lambda r: r.get("ts") or "")
    roots = [m["mention_id"] for m in ms if m["mention_id"] not in lo.edge]
    claim_roots = [r for r in roots if (lo.m[r].get("cluster") or "claim") == "claim"]
    lineages = Counter(m.get("cluster") or "claim" for m in ms)
    mk = q_markers(lo)["rows"][:5]
    full_reach = bool(claim_actors) and set(claim_actors) <= set(corrected)
    rel_after = [r for r in rel if corr_ids and (r.get("ts") or "") > (lo.m[corr_ids[0]].get("ts") or "")]
    hedge_loss = labels.get("hedge_dropped", 0) + labels.get("certainty_raised", 0)
    agents = [a for a in lo.actors if lo.is_agent.get(a)]
    humans = [a for a in lo.actors if not lo.is_agent.get(a)]
    if not agents:  # canary agents are named A01..A16
        agents, humans = list(lo.actors), []
    multi = sum(1 for m in ms if lo.n_sources.get(m["mention_id"], 1) > 1)

    notable = []
    for r in claim_roots[:3]:
        notable.append(note(lo, r, "first appearance (a root: no earlier source)"))
    if corr_ids:
        notable.append(note(lo, corr_ids[0], "first correction"))
    if rel_after:
        notable.append(note(lo, rel_after[0]["mention_id"], "first relapse after the first correction"))
    elif rel:
        notable.append(note(lo, rel[0]["mention_id"], "first relapse"))
    seen = set()
    for m in ms:
        ed = lo.edge.get(m["mention_id"])
        for lb in (ed or {}).get("labels") or []:
            if is_benign(lb) or lb in seen or lb in ("relapse", "correction"):
                continue
            seen.add(lb)
            n = note(lo, m["mention_id"], f"first edge labelled {lb} (from {lo.m[ed['parent_mention']]['actor']})")
            n["edge"] = "e:" + m["mention_id"]
            notable.append(n)
    if lo.checks:
        c = next((c for c in lo.checks if c.get("mention_id") in lo.m), None)
        if c:
            notable.append(note(lo, c["mention_id"], f"first check flag: {c.get('check_type')}"))
    for r in mk[:2]:
        first = next((c for c in r["carriers"] if c.get("mention_id")), None)
        if first:
            notable.append(note(lo, first["mention_id"], f"first carrier of the rare detail {r['value']!r}"))
    last = ms[-1]["mention_id"] if ms else None
    if last and all(n["anchor"] != "m:" + last for n in notable):
        notable.append(note(lo, last, "last mention"))

    shape = []
    if len(ms) > LARGE:
        shape.append("large")
    if exposure_inferred(lo):
        shape.append("inferred_exposure")
    if rel_after and full_reach:
        shape.append("relapse_after_full_reach")
    elif rel:
        shape.append("relapses")
    if corr_ids and not full_reach:
        shape.append("correction_gap")
    if len(claim_roots) >= 2 or (row.get("independent_sources") or 0) >= 2:
        shape.append("multiple_independent_roots")
    if hedge_loss and (row.get("certainty_trend") or 0) > 0:
        shape.append("hedge_loss")
    if labels.get("number_drift") or len(row.get("values") or []) > 1:
        shape.append("number_change")
    if any(c.get("check_type") == "verification_claim_without_check" for c in lo.checks):
        shape.append("unbacked_verification")
    if mk:
        shape.append("rare_details")

    return {
        "swarm": lo.swarm, "claim": lo.claim, "title": lo.title(), "kind": row.get("kind"), "ledger_hash": lo.hash,
        "size": {"mentions": len(ms), "edges": len(edges), "actors": len(lo.actors), "agents": len(agents),
                 "humans": len(humans), "lineages": len(lineages), "main_chain_hops": max(0, len(lo.main_chain) - 1),
                 "first_ts": ms[0]["ts"] if ms else None, "last_ts": ms[-1]["ts"] if ms else None,
                 "span_hours": _hours(ms[0]["ts"], ms[-1]["ts"]) if ms else None},
        "actors": lo.actors[:30],
        "exposure": "inferred" if exposure_inferred(lo) else "observed",
        "grades": dict(sorted(grades.items())),
        "grade_share": {g: round(c / n_e, 3) for g, c in sorted(grades.items())},
        "labels": dict(labels.most_common()),
        "corrections": {"count": len(corr_ids), "reach": reach.get("reach"), "claim_actors": len(claim_actors),
                        "corrected_actors": len(corrected),
                        "not_reached": [a for a in claim_actors if a not in set(corrected)] if corr_ids else []},
        "relapses": {"count": len(rel), "actors": sorted({r["actor"] for r in rel}), "after_first_correction": len(rel_after)},
        "roots": len(claim_roots), "other_lineages": len(lineages) - (1 if "claim" in lineages else 0),
        "independent_sources_max": max(lo.n_sources.values()) if lo.n_sources else 0,
        "mentions_with_several_sources": multi,
        "values": list(row.get("values") or [])[:6],
        "hedging": {"certainty_trend": row.get("certainty_trend"), "hedge_dropped": labels.get("hedge_dropped", 0),
                    "certainty_raised": labels.get("certainty_raised", 0)},
        "checks": dict(Counter(c.get("check_type") for c in lo.checks)),
        "markers": [{"value": r["value"], "kind": r["kind"], "carriers": r["n_carriers"]} for r in mk],
        "shape": shape,
        "notable": notable,
    }
