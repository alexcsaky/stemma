"""Cost estimates for explorer jobs, shown before a job runs (docs/design/EXPLORER_PHASE2.md).

An estimate is a range of LLM prompts per stage, priced at the average notional cost of earlier calls of the same
model and purpose in costs.jsonl (constants when there is no history). Where the job's prompts can be built before
running (statement extraction in trace-all and in `trace --match llm`, the mapping prompt of `stemma map`), they are
built with the same functions the job uses and looked up in the LLM cache, so prompts already answered count as
free. Later stages depend on earlier answers and are given as a range from the counts known so far.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

# notional USD per prompt when costs.jsonl has no history for a model and purpose
FALLBACK = {("haiku", "match"): 0.009, ("sonnet", "match"): 0.018, ("sonnet", "traceall"): 0.023,
            ("haiku", "edge-labels"): 0.006, ("haiku", "identity-check"): 0.004, ("sonnet", "map"): 0.03,
            ("haiku", "discover_judge"): 0.0035, ("haiku", "explorer"): 0.015, ("sonnet", "explorer"): 0.033}
VIEW_USD = (0.04, 0.2)  # a generated default view: two to four calls, a render and a critique (EXPLORER_PHASE1.md)
_AVG: dict | None = None


def _averages() -> dict:
    global _AVG
    if _AVG is None:
        from stemma import llm
        acc: dict = defaultdict(lambda: [0, 0.0])
        try:
            with open(llm.COSTS) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if r.get("notional_usd") is None:
                        continue
                    k = (r.get("model"), (r.get("purpose") or "").split(":")[0])
                    acc[k][0] += 1
                    acc[k][1] += float(r["notional_usd"])
        except OSError:
            pass
        _AVG = {k: round(u / n, 5) for k, (n, u) in acc.items() if n >= 5}
    return _AVG


def per_prompt(model: str, purpose: str) -> float:
    return _averages().get((model, purpose)) or FALLBACK.get((model, purpose)) or 0.02


def cached(prompt: str, model: str, system: str | None = None) -> bool:
    from stemma import llm
    k = llm._key(model, system or llm.DEFAULT_SYSTEM, prompt)
    return (llm.CACHE_DIR / k[:2] / f"{k}.json").exists()


def _stage(name: str, model: str, purpose: str, low: int, high: int, cached_n: int = 0, note: str = "") -> dict:
    usd = per_prompt(model, purpose)
    return {"stage": name, "model": model, "prompts_low": int(low), "prompts_high": int(high), "cached": int(cached_n),
            "usd_per_prompt": usd, "usd_low": round(low * usd, 4), "usd_high": round(high * usd, 4), "note": note}


def _total(stages: list[dict], method: str, notes: list[str] | None = None) -> dict:
    return {"stages": stages, "prompts_low": sum(s["prompts_low"] for s in stages),
            "prompts_high": sum(s["prompts_high"] for s in stages),
            "cached": sum(s["cached"] for s in stages),
            "usd_low": round(sum(s["usd_low"] for s in stages), 4),
            "usd_high": round(sum(s["usd_high"] for s in stages), 4),
            "llm": bool(stages), "method": method, "notes": notes or []}


NO_LLM = "no LLM calls"


def _events(params: dict) -> list[dict]:
    from stemma.engine.traceall import load_swarm
    return load_swarm(params["events_file"] or params["dataset"])[2]


def estimate(kind: str, params: dict) -> dict:
    """Estimate for one job; `params` are the job's validated parameters (see jobs.KINDS)."""
    fn = {"map": _map, "discover": _discover, "trace": _trace, "trace-all": _trace_all, "views": _views}.get(kind)
    if fn is None:
        return _total([], NO_LLM)
    return fn(params)


def _map(p: dict) -> dict:
    if p.get("no_llm"):
        return _total([], NO_LLM + " (rule-based guess)")
    from stemma.mapper import map_prompt, read_sample
    rows = read_sample(Path(p["sample"]))
    if not rows:
        return _total([], "the sample has no JSON object rows; the job will stop with that error")
    hit = cached(map_prompt(rows, p.get("rows") or 6), p.get("model") or "sonnet")
    return _total([_stage("propose a mapping", p.get("model") or "sonnet", "map", 0 if hit else 1, 0 if hit else 1,
                          int(hit))], "one prompt, built and looked up in the cache")


def _discover(p: dict) -> dict:
    if not p.get("llm"):
        return _total([], NO_LLM)
    return _total([_stage("judge the top candidates", "haiku", "discover_judge", 0, 30,
                          note="up to 30, one per top candidate")], "upper bound from the judge's fixed top 30")


def _trace(p: dict) -> dict:
    if p.get("no_llm") and p.get("match") != "llm":
        return _total([], NO_LLM + " (rules-only labels, exact matching)")
    from stemma.engine import match as mt
    from stemma.engine.describe import seed_from_description
    from stemma.engine.mentions import find_mentions, load_seeds
    events = _events(p)
    if p.get("describe"):
        seed = seed_from_description("estimate", p["dataset"], p["describe"], [e.get("text") or "" for e in events])
    else:
        seed = load_seeds().get(p.get("seed_id") or "")
        if seed is None:
            return _total([], f"unknown seed {p.get('seed_id')!r}; the job will stop with that error")
    n = len(find_mentions(events, seed, dedupe_memory=True))
    stages, notes = [], [f"{n} exact mentions found now (names and figures from the description)"]
    if p.get("match") == "llm":
        pool = [e for e in events if e["kind"] in ("message", "memory", "revision", "file") and (e.get("text") or "").strip()]
        chunks = mt.extract_chunks(pool, universe=events)
        hit = sum(cached(mt.extract_prompt(c), mt.MODEL) for c in chunks)
        todo = len(chunks) - hit
        # the shortlist is what the exposure model lets reach the claim: a fraction of the pool, at most all of it
        stages.append(_stage("extract statements", mt.MODEL, "match", min(todo, max(1, math.ceil(todo * 0.1))), todo,
                             hit, f"{len(chunks)} batches of {mt.EXTRACT_BATCH} texts cover the swarm; {hit} cached"))
        stages.append(_stage("judge statements", mt.JUDGE_MODEL, "match", 1, max(1, math.ceil(len(pool) * 2 / mt.JUDGE_BATCH)),
                             note="judge prompts depend on the shortlist; cached answers cost nothing"))
        n = max(n, 2)
    if not p.get("no_llm") and n > 1:
        stages.append(_stage("label links", "haiku", "edge-labels", math.ceil((n - 1) / 6), math.ceil((n - 1) * 2 / 6),
                             note="one prompt per 6 links; reworded mentions add links"))
        stages.append(_stage("check cross-agent links", "haiku", "identity-check", 0, math.ceil((n - 1) * 2 / 8)))
    return _total(stages, "mentions counted now with the job's own seed; later stages as a range", notes)


def _ratio_judge_per_extract() -> tuple[float, float]:
    """Grouping prompts per extraction prompt in earlier trace-all runs (claims.jsonl meta rows)."""
    from stemma.engine.traceall import OUT
    rs = []
    for cj in Path(OUT).glob("*/claims.jsonl"):
        try:
            meta = json.loads(cj.open().readline())
        except (OSError, json.JSONDecodeError):
            continue
        llm = meta.get("llm") or {}
        if (meta.get("settings") or {}).get("llm") and llm.get("extract_prompts"):
            rs.append(llm.get("judge_prompts", 0) / llm["extract_prompts"])
    return (min(rs), max(rs)) if rs else (0.3, 1.5)


def _trace_all(p: dict) -> dict:
    if p.get("no_llm"):
        return _total([], NO_LLM + " (rule-based statements and grouping)")
    from stemma.engine import claims as cl
    from stemma.engine import match as mt
    from stemma.engine.traceall import load_swarm
    name, fam, events = load_swarm(p["events_file"] or p["dataset"])
    if p.get("start"):
        events = [e for e in events if e["ts"] >= p["start"]]
    if p.get("end"):
        events = [e for e in events if e["ts"][:len(p["end"])] <= p["end"]]
    pieces = cl.new_texts(events, diff_memory=fam != "canary")
    chunks = mt.extract_chunks(pieces)
    ta_prompt = cl.WIDE_EXTRACT_PROMPT if cl.EXTRACT_MODE == "wide" else None  # the prompt trace-all sends
    hit = sum(cached(mt.extract_prompt(c, ta_prompt), mt.MODEL) for c in chunks)
    todo = len(chunks) - hit
    lo, hi = _ratio_judge_per_extract()
    stages = [_stage("extract statements", mt.MODEL, "match", todo, todo, hit,
                     f"{len(pieces)} texts in {len(chunks)} batches; {hit} cached"),
              _stage("group statements into claims", cl.JUDGE_MODEL, "traceall", 0 if not todo else math.floor(len(chunks) * lo),
                     math.ceil(len(chunks) * hi), note="grouping prompts per extraction prompt in earlier runs: "
                                                       f"{lo:.2f} to {hi:.2f}; a re-run with the same settings reuses its cache")]
    return _total(stages, "extraction prompts built and looked up in the cache; grouping from earlier runs' ratios")


def _views(p: dict) -> dict:
    n = int(p.get("n_traces") or 1)
    lo, hi = VIEW_USD
    s = {"stage": "generate and check default views", "model": "haiku + sonnet", "prompts_low": 2 * n, "prompts_high": 6 * n,
         "cached": 0, "usd_per_prompt": None, "usd_low": round(lo * n, 4), "usd_high": round(hi * n, 4),
         "note": f"{n} trace(s); phase 1 averaged $0.085 a view"}
    return _total([s], "per-view cost observed in phase 1")
