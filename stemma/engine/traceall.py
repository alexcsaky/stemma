"""`stemma trace-all <swarm>`: find and trace every claim without a seed (docs/design/TRACE_ALL.md).

Pipeline (docs/design/Q3_SPREAD_MODEL.md, section 1):
1. new text only (memory snapshots diffed), 2. statements, 3. claims (stemma/engine/claims.py),
4. a seed-free trace per claim that reached at least `min_agents` agents, through the existing engine: mentions
   (one per event and claim, from the claim's statements), exposure, parents with probabilities, rule labels plus
   field labels (the two statements' values, hedges and sources compared), correction reach, checks, independent
   sources;
5. a ranking for the analyst: agents reached, hardening, value changed, a correction that did not reach everyone,
   a claim of checking with no check in the logs.

Output, under out/traceall/<swarm>/:
- claims.jsonl: a `meta` row (swarm, settings, counts, LLM prompts and calls, models, time), then one `claim` row per
  traced claim in rank order (the fields the explorer's `claims()` query returns, and the claim's statement ids);
- statements.jsonl: every statement with its claim id (claims that reached one agent only are kept here);
- ledgers/<claim_id>.jsonl: one ledger per traced claim, in the format of `stemma trace`.
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from stemma.engine import claims as cl
from stemma.engine import match as mt
from stemma.engine import sources
from stemma.engine import textutil as tu
from stemma.engine.corrections import correction_reach
from stemma.engine.exposure import Exposure
from stemma.engine.labels import rule_labels
from stemma.engine.mentions import Seed
from stemma.engine.parents import infer_parents
from stemma.schema import ROOT, events_path, read_events, read_jsonl, write_jsonl

OUT = ROOT / "out" / "traceall"

# ranking weights (set once by hand, not tuned): each interest signal adds to the agents the claim reached
RANK_WEIGHTS = {"agents_reached": 1.0, "value_changed": 2.0, "hardened": 2.0, "correction_gap": 3.0,
                "unbacked_verification": 2.0, "relapsed": 1.0}


# --------------------------------------------------------------------------------------------------------- loading

def load_swarm(swarm: str) -> tuple[str, str, list[dict]]:
    """(name, family, events). `swarm` is a run folder with events.jsonl (canary layout), an events file, or the
    name of an ingested dataset (data/events/<name>.parquet)."""
    p = Path(swarm)
    if p.is_dir() and (p / "events.jsonl").exists():
        events = read_jsonl(p / "events.jsonl")
        fam = "canary" if (p / "ground_truth.json").exists() or p.parent.name.startswith(("canary", "dev")) else "hf"
        name = p.name
    elif p.is_file():
        events = read_jsonl(p) if p.suffix == ".jsonl" else read_events(p)
        fam, name = "hf", p.stem
    else:
        events = read_events(events_path(swarm))
        fam, name = swarm, swarm
    for e in events:
        e["refs"] = e.get("refs") or []
        e["text"] = e.get("text") or ""
    events.sort(key=lambda e: (e["ts"], e["event_id"]))
    return name, fam, events


# ------------------------------------------------------------------------------------------------------- one claim

def _mentions(cid: str, sts: list[dict], by_id: dict[str, dict]) -> list[dict]:
    """One mention per event: the event's first statement of the claim that carries a value, else its first."""
    seed = Seed(seed_id=cid, dataset="", regexes=[])
    per_event: dict[str, dict] = {}
    for s in sts:
        cur = per_event.get(s["event_id"])
        if cur is None or (not cur.get("value") and s.get("value")):
            per_event[s["event_id"]] = s
    out = []
    for eid, s in per_event.items():
        m = mt._mention(seed, by_id[eid], s, s.get("stance") or "asserts")
        m["statement_id"] = s["statement_id"]
        out.append(m)
    return sorted(out, key=lambda m: (m["ts"], m["mention_id"]))


def trace_claim(cid: str, title: str, sts: list[dict], events: list[dict], by_id: dict[str, dict], expo: Exposure,
                fam: str, swarm: str, marker_w: dict | None = None) -> tuple[list[dict], dict]:
    """Ledger rows for one claim, and its summary row."""
    from stemma.engine.match import apply_field_labels
    from stemma.engine.trace import NOT_OBSERVED, _checks

    mentions = _mentions(cid, sts, by_id)
    edges = infer_parents(mentions, by_id, expo, marker_w=marker_w)
    mby = {m["mention_id"]: m for m in mentions}
    corrections = [m for m in mentions if m["stance"] == "correct"]
    # the claim's own "learned values": figures its corrections give, and earlier figures they replace
    fixes = {v for c in corrections for v in c["unit_values"].get("numbers") or []}
    t_corr = min((c["ts"] for c in corrections), default=None)
    rejected = {v for m in mentions if t_corr and m["ts"] < t_corr and m["stance"] != "correct"
                for v in m["unit_values"].get("numbers") or []} - fixes
    actors_all = {e["actor"] for e in events if e.get("actor")}
    for e in edges:
        m, p = mby[e["child_mention"]], mby[e["parent_mention"]]
        seen = {c["mention_id"] for c in corrections if c["ts"] < m["ts"] and c["mention_id"] != m["mention_id"]
                and (c["actor"] == m["actor"] or expo.level(m["actor"], m["ts"], c["event_id"], child_channel=m["channel"])[0] != "none")}
        own_ts = [c["ts"] for c in corrections if c["actor"] == m["actor"] and c["ts"] < m["ts"]]
        newer = {x for x in seen if own_ts and mby[x]["actor"] != m["actor"] and mby[x]["ts"] > max(own_ts)}
        e["labels"], e["label_rationale"] = rule_labels(p, m, {
            "corrections_seen": seen, "actor_corrected_before": bool(own_ts), "newer_corrections_seen": newer,
            "claim_corrected": bool(corrections), "correction_values": sorted(fixes), "actors": actors_all,
            "rejected_values": rejected or None})
    apply_field_labels(edges, mby)
    edges_by_child = {e["child_mention"]: e for e in edges}
    checks = _checks(mentions, events, edges_by_child, mby)
    audience = sorted({a for e in events for a in (e.get("audience") or [])} | {m["actor"] for m in mentions})
    reach_ms = [m for m in mentions if m.get("cluster") == "claim" or m["stance"] == "correct"]
    cr = correction_reach(reach_ms, expo, actors=audience)
    grades = Counter(e["grade"] for e in edges)
    cov = {"type": "coverage", "channels_not_observed": NOT_OBSERVED.get(fam, []),
           "edge_grade_share": {g: round(grades.get(g, 0) / len(edges), 3) if edges else 0.0 for g in "ABCD"},
           "rows_missing_ts": 0, "identity_ambiguity": "as in the event table",
           "notes": [f"{len(mentions)} mentions from {len(sts)} statements; seed-free claim found by trace-all",
                     f"{grades.get('D', 0)} edges with no known exposure path (grade D)",
                     "labels: rule-based, with field labels (statement values, hedges and sources compared)"]}
    meta = {"type": "meta", "dataset": swarm, "seed_id": cid, "claim": {"title": title},
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "n_events_scanned": len(events),
            "labeller": "rule+fields", "matcher": "traceall"}
    rows = [meta] + [{"type": "mention", **m} for m in mentions] + [{"type": "edge", **e} for e in edges] + \
        [cr, cov] + checks
    return rows, summarise(cid, title, rows, sts)


def _certainty(m: dict) -> float:
    s = m.get("statement") or {}
    if m["stance"] in ("query", "correct"):
        return 0.3 if m["stance"] == "query" else 0.5
    return 0.35 if (s.get("hedged") or m["stance"] == "hedge") else m.get("certainty", 0.6)


def summarise(cid: str, title: str, rows: list[dict], sts: list[dict]) -> dict:
    """The claim's row in claims.jsonl (the explorer's claims() query)."""
    ms = [r for r in rows if r["type"] == "mention"]
    es = [r for r in rows if r["type"] == "edge"]
    cr = next(r for r in rows if r["type"] == "correction_reach")
    checks = [r for r in rows if r["type"] == "check"]
    labels = Counter(l for e in es for l in e["labels"])
    # hardening: certainty of the last third of mentions against the first third, plus hedge-dropping edges
    asserts = [m for m in ms if m["stance"] != "correct"]
    third = max(1, len(asserts) // 3)
    first = sum(_certainty(m) for m in asserts[:third]) / third if asserts else 0.0
    last = sum(_certainty(m) for m in asserts[-third:]) / third if asserts else 0.0
    trend = round(last - first, 3) if len(asserts) >= 3 else 0.0
    hardened = labels.get("hedge_dropped", 0) + labels.get("certainty_raised", 0) > 0 and trend > 0
    vals = Counter(v for m in ms for v in (m["unit_values"].get("numbers") or [])[:1])
    corrected = set(cr.get("corrected_actors") or [])
    reached = list(cr.get("claim_actors") or [])
    has_corr = any(m["stance"] == "correct" for m in ms)
    unreached = sorted(a for a in reached if a not in corrected) if has_corr else []
    unbacked = sum(1 for c in checks if c["check_type"] == "verification_claim_without_check")
    ind = sources.independent_sources(rows)
    actor = {m["mention_id"]: m["actor"] for m in ms}
    hops = sum(1 for e in es if actor[e["child_mention"]] != actor[e["parent_mention"]])
    signals = {"agents_reached": len(reached), "value_changed": int(len(vals) > 1 or labels.get("number_drift", 0) > 0),
               "hardened": int(hardened), "correction_gap": int(bool(unreached)),
               "unbacked_verification": int(unbacked > 0), "relapsed": int(bool(cr.get("relapses")))}
    score = round(sum(RANK_WEIGHTS[k] * (math.log2(1 + v) * 2 if k == "agents_reached" else v)
                      for k, v in signals.items()), 3)
    return {
        "type": "claim", "claim_id": cid, "title": title, "score": score, "signals": signals,
        "agents": sorted({m["actor"] for m in ms}), "n_agents": len({m["actor"] for m in ms}),
        "agents_reached": reached, "n_reached": len(reached), "mentions": len(ms), "statements": len(sts),
        "hops": hops, "roots": sum(1 for m in ms if m.get("is_root")),
        "first_ts": ms[0]["ts"] if ms else None, "last_ts": ms[-1]["ts"] if ms else None,
        "values": [v for v, _ in vals.most_common(6)], "certainty_trend": trend,
        "labels": dict(labels.most_common()),
        "grades": dict(sorted(Counter(e["grade"] for e in es).items())),
        "corrections": sum(1 for m in ms if m["stance"] == "correct"), "correction_reach": cr.get("reach"),
        "not_reached_by_correction": unreached, "relapses": len(cr.get("relapses") or []),
        "relapse_share": round(len(cr.get("relapses") or []) / max(1, len(reached)), 3),
        "unbacked_verifications": unbacked,
        "independent_sources": max(ind.values()) if ind else 0,
        "statement_ids": [s["statement_id"] for s in sts if not s.get("attached")],
        "attached_statement_ids": [s["statement_id"] for s in sts if s.get("attached")],
    }



def _title(sts: list[dict]) -> str:
    """A short name: the most common `about` among the claim's statements, with its most common value."""
    abouts = Counter(" ".join((s.get("about") or "").split()) for s in sts if s.get("about"))
    vals = Counter(v for s in sts for v in sorted(cl.values(s)))
    t = abouts.most_common(1)[0][0] if abouts else (sts[0].get("sentence") or "")[:80]
    return t + (f" ({vals.most_common(1)[0][0]})" if vals else "")


# ------------------------------------------------------------------------------------------------------- the swarm

def trace_all(swarm: str, use_llm: bool = True, min_agents: int = 2, start: str | None = None,
              end: str | None = None, out: Path | None = None, workers: int = 4, quiet: bool = False) -> Path:
    from stemma.llm import CALLS

    from stemma import progress

    t0 = time.time()
    n_cost0 = len(CALLS)
    progress.stage("loading events", str(swarm))
    stats0 = dict(cl.STATS)
    name, fam, events = load_swarm(swarm)
    if start:
        events = [e for e in events if e["ts"] >= start]
    if end:
        events = [e for e in events if e["ts"][:len(end)] <= end]
    by_id = {e["event_id"]: e for e in events}
    pieces = cl.new_texts(events, diff_memory=fam != "canary")
    t1 = time.time()
    progress.stage("extracting statements" + (" (LLM)" if use_llm else " (rules)"), f"{len(pieces)} texts")
    statements = cl.extract(pieces, use_llm=use_llm, workers=workers)
    t2 = time.time()
    progress.stage("grouping statements into claims" + (" (LLM)" if use_llm else " (rules)"), f"{len(statements)} statements")
    groups, attach, gstats = cl.group(statements, use_llm=use_llm, workers=workers)
    t3 = time.time()
    expo = Exposure(events, "canary" if fam == "canary" else fam)
    from stemma.engine import probs
    marker_w = probs.marker_weights(events)  # once per swarm, not per claim
    out = out or OUT / re.sub(r"[^\w.-]+", "_", name)
    (out / "ledgers").mkdir(parents=True, exist_ok=True)
    for old in (out / "ledgers").glob("*.jsonl"):
        old.unlink()
    rows_out, st_rows = [], []
    width = max(4, len(str(len(groups))))
    progress.stage("tracing claims", f"{len(groups)} claims")
    for n, g in enumerate(groups, 1):
        progress.step("tracing claims", n, len(groups))
        cid = f"claim_{n:0{width}d}"
        sts = [statements[i] for i in g]
        for s in sts:
            st_rows.append({"type": "statement", **s, "claim_id": cid})
        if len({s["actor"] for s in sts}) < min_agents:
            continue
        title = _title(sts)
        # statements about several facts that cover this claim (kept in their own claim too)
        extra = [dict(statements[i], attached=True) for i in attach.get(n - 1, [])]
        own = {s["event_id"] for s in sts}
        sts = sorted(sts + [s for s in extra if s["event_id"] not in own], key=lambda s: (s["ts"], s["statement_id"]))
        rows, summary = trace_claim(cid, title, sts, events, by_id, expo, fam, name, marker_w)
        write_jsonl(rows, out / "ledgers" / f"{cid}.jsonl")
        summary["ledger"] = f"ledgers/{cid}.jsonl"
        rows_out.append(summary)
    rows_out.sort(key=lambda r: (-r["score"], -r["n_reached"], r["first_ts"] or ""))
    for rank, r in enumerate(rows_out, 1):
        r["rank"] = rank
    t4 = time.time()
    cost = _cost_since(n_cost0)
    meta = {"type": "meta", "swarm": name, "source": str(swarm), "family": fam,
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "settings": {"llm": use_llm, "min_agents": min_agents, "start": start, "end": end,
                         "extract_model": mt.MODEL if use_llm else None, "judge_model": cl.JUDGE_MODEL if use_llm else None,
                         "k": cl.K, "tau": cl.TAU, "pair_batch": cl.PAIR_BATCH, "extract_batch": mt.EXTRACT_BATCH,
                         "embeddings": cl._embed(["x"]) is not None if use_llm else False,
                         "extract_prompt": cl.EXTRACT_MODE if use_llm else None, "check": cl.CHECK,
                         "consolidate": cl.CONSOLIDATE and use_llm, "consolidate_split": cl.CONS_SPLIT,
                         "consolidate_assign": cl.CONS_ASSIGN, "move_from_major": cl.CONS_MOVE_FROM_MAJOR,
                         "join_share": cl.CONS_JOIN_SHARE,
                         "rank_weights": RANK_WEIGHTS},
            "counts": {"events": len(events), "texts": len(pieces), **gstats, "claims_traced": len(rows_out),
                       "claims_one_agent": len(groups) - len(rows_out)},
            "llm": {"extract_prompts": cl.STATS["extract_prompts"] - stats0["extract_prompts"],
                    "judge_prompts": cl.STATS["judge_prompts"] - stats0["judge_prompts"],
                    "judge_failed": cl.STATS["judge_failed"] - stats0["judge_failed"], **cost},
            "seconds": {"texts": round(t1 - t0, 1), "statements": round(t2 - t1, 1), "grouping": round(t3 - t2, 1),
                        "tracing": round(t4 - t3, 1), "total": round(t4 - t0, 1)}}
    write_jsonl([meta] + rows_out, out / "claims.jsonl")
    write_jsonl(st_rows, out / "statements.jsonl")
    progress.result(out=str(out), swarm=name, claims_traced=len(rows_out), claims=len(groups))
    if not quiet:
        c = meta["counts"]
        print(f"trace-all {name}: {c['events']} events, {c['texts']} texts, {c['statements']} statements, "
              f"{c['claims']} claims ({c['claims_traced']} reached {min_agents}+ agents)")
        print(f"  LLM prompts: {meta['llm']['extract_prompts']} extraction, {meta['llm']['judge_prompts']} grouping; "
              f"{meta['llm']['calls']} real calls; {meta['seconds']['total']} s")
        for r in rows_out[:10]:
            print(f"  {r['rank']:>3}. {r['claim_id']} score {r['score']:>5}  agents {r['n_agents']:>2} reached "
                  f"{r['n_reached']:>2}  mentions {r['mentions']:>3}  {r['title'][:70]}")
        print(f"  index {out / 'claims.jsonl'}")
    return out


def _cost_since(n0: int) -> dict:
    from stemma.llm import CALLS

    rows = CALLS[n0:]
    by_model = Counter(r.get("model") for r in rows)
    return {"calls": len(rows), "calls_by_model": dict(by_model),
            "notional_usd": round(sum(r.get("notional_usd") or 0.0 for r in rows), 4),
            "llm_seconds": round(sum(r.get("seconds") or 0.0 for r in rows), 1)}


def trace_all_cmd(args) -> int:
    trace_all(args.swarm, use_llm=not args.no_llm, min_agents=args.min_agents, start=args.start, end=args.end,
              out=Path(args.out) if args.out else None, workers=args.workers)
    return 0
