"""`stemma trace`: seed -> mentions -> exposure -> parents -> labels -> corrections -> coverage -> ledger."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from stemma.engine import textutil as tu
from stemma.engine.corrections import correction_reach
from stemma.engine.exposure import Exposure
from stemma.engine.labels import llm_label, rule_labels
from stemma.engine.mentions import Seed, canary_seeds, find_mentions, load_seeds
from stemma.engine.parents import infer_parents
from stemma.schema import ROOT, events_path, read_events, read_jsonl, write_jsonl

LEDGERS = ROOT / "out" / "ledgers"

NOT_OBSERVED = {
    "aivillage": [
        "per-turn context window (what each agent actually saw) is not logged; chat exposure is inferred",
        "other agents' memories are private; memory-to-memory spread has no observed path",
        "computer-use screens and raw LLM calls are excluded",
        "human helpers' private channels",
    ],
    "wiki": [
        "page reads (the dump has no read events); exposure = page state before an edit plus in-text citations",
        "any off-wiki coordination between agents",
    ],
    "canary": [],
}
IDENTITY = {
    "aivillage": "agent names are unique; human handles are as displayed (not investigated)",
    "wiki": "weak: many editor names per agent and one name across IP prefixes; cohort nicknames are the better key",
    "canary": "exact (synthetic agents)",
}


def canary_run_dir(run: str | None) -> Path:
    base = ROOT / "runs" / "canary"
    if run:
        p = Path(run)
        return p if p.is_dir() else base / run
    runs = sorted((p for p in base.iterdir() if (p / "ground_truth.json").exists()), key=lambda p: p.stat().st_mtime)
    real = [p for p in runs if "dry" not in p.name]
    return (real or runs)[-1]


def load_dataset(dataset: str, run: str | None = None) -> tuple[str, list[dict], dict[str, Seed]]:
    if dataset.startswith("canary"):
        rd = canary_run_dir(run)
        gt = json.loads((rd / "ground_truth.json").read_text())
        events = read_jsonl(rd / "events.jsonl")
        for e in events:
            e["refs"] = e.get("refs") or []
        events.sort(key=lambda e: (e["ts"], e["event_id"]))
        return f"canary_{gt['run_id']}", events, canary_seeds(rd)
    return dataset, read_events(events_path(dataset)), load_seeds()


def _checks(mentions: list[dict], events: list[dict], edges_by_child: dict[str, dict], mby: dict[str, dict]) -> list[dict]:
    tools_by_actor: dict[str, list[dict]] = {}
    for e in events:
        if e["kind"] in ("tool_call", "tool_result"):
            tools_by_actor.setdefault(e["actor"], []).append(e)
    out = []
    for m in mentions:
        if m["stance"] == "correct":
            continue
        if not (m["stance"] == "claim_verified" or tu.VERIFY_RE.search(m["span_text"]) or m["stance"] == "act"):
            continue
        e = edges_by_child.get(m["mention_id"])
        since = mby[e["parent_mention"]]["ts"] if e else "0000"
        tools = [t for t in tools_by_actor.get(m["actor"], []) if since < t["ts"] < m["ts"]]
        if tools:
            out.append({"type": "check", "mention_id": m["mention_id"], "check_type": "tool_check",
                        "detail": f"{len(tools)} tool event(s) by {m['actor']} between exposure and assertion, e.g. "
                                  f"{tools[-1]['text'][:160]!r}"})
        else:
            out.append({"type": "check", "mention_id": m["mention_id"], "check_type": "verification_claim_without_check",
                        "detail": f"{m['actor']} states '{m['span_text'][:140]}' with no logged tool call or result "
                                  f"between exposure ({since[:19]}) and assertion ({m['ts'][:19]})"})
    return out


def trace(dataset: str, seed_id: str, run: str | None = None, use_llm: bool = True, out: Path | None = None,
          quiet: bool = False) -> Path:
    ds_name, events, seeds = load_dataset(dataset, run)
    if seed_id not in seeds:
        raise SystemExit(f"unknown seed {seed_id!r}; known: {sorted(seeds)}")
    seed = seeds[seed_id]
    by_id = {e["event_id"]: e for e in events}
    mentions = find_mentions(events, seed)
    fam = "canary" if ds_name.startswith("canary") else dataset
    expo = Exposure(events, fam)
    edges = infer_parents(mentions, by_id, expo)
    mby = {m["mention_id"]: m for m in mentions}
    corrections = [m for m in mentions if m["stance"] == "correct"]
    claim_corrected = bool(corrections)
    for e in edges:
        m, p = mby[e["child_mention"]], mby[e["parent_mention"]]
        seen = {c["mention_id"] for c in corrections if c["ts"] < m["ts"] and c["mention_id"] != m["mention_id"]
                and (c["actor"] == m["actor"] or expo.level(m["actor"], m["ts"], c["event_id"], child_channel=m["channel"])[0] != "none")}
        own_corr = any(c["actor"] == m["actor"] and c["ts"] < m["ts"] for c in corrections)
        e["labels"], e["label_rationale"] = rule_labels(p, m, {"corrections_seen": seen, "actor_corrected_before": own_corr,
                                                               "claim_corrected": claim_corrected})
    n_llm = 0
    if use_llm and edges:
        n_llm = llm_label(edges, mby)
    edges_by_child = {e["child_mention"]: e for e in edges}
    checks = _checks(mentions, events, edges_by_child, mby)
    audience = sorted({a for e in events for a in (e.get("audience") or [])} | {m["actor"] for m in mentions})
    if fam == "wiki":
        audience = sorted({m["actor"] for m in mentions})
    cr = correction_reach(mentions, expo, actors=audience)
    grades = Counter(e["grade"] for e in edges)
    cov = {
        "type": "coverage",
        "channels_not_observed": NOT_OBSERVED.get(fam, []),
        "edge_grade_share": {g: round(grades.get(g, 0) / len(edges), 3) if edges else 0.0 for g in "ABCD"},
        "rows_missing_ts": sum(1 for e in events if not e.get("ts")),
        "identity_ambiguity": IDENTITY.get(fam, "unknown"),
        "notes": [
            f"{len(mentions)} mentions from {len(events)} events; {sum(m['is_root'] for m in mentions)} roots (independent origins)",
            f"{grades.get('D', 0)} edges with no known exposure path (grade D)",
            f"labels: {n_llm} of {len(edges)} edges refined by LLM; rest rule-based",
        ],
    }
    meta = {"type": "meta", "dataset": ds_name, "seed_id": seed_id, "seed": seed.as_dict(),
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "n_events_scanned": len(events),
            "labeller": "llm:haiku+rule" if n_llm else "rule", "run": str(run) if run else None}
    rows = [meta] + [{"type": "mention", **m} for m in sorted(mentions, key=lambda m: m["ts"])] + \
           [{"type": "edge", **e} for e in edges] + [cr, cov] + checks
    out = out or LEDGERS / f"{ds_name}__{seed_id}.jsonl"
    write_jsonl(rows, out)
    if not quiet:
        lab = Counter(l for e in edges for l in e["labels"])
        print(f"trace {ds_name} / {seed_id}")
        print(f"  mentions {len(mentions)}  actors {len({m['actor'] for m in mentions})}  roots {sum(m['is_root'] for m in mentions)}"
              f"  corrections {len(corrections)}")
        print(f"  edges {len(edges)}  by grade {dict(sorted(grades.items()))}")
        print(f"  labels {dict(lab.most_common())}")
        print(f"  correction reach {cr['reach']} ({len(cr['corrected_actors'])}/{len(cr['claim_actors'])} actors); relapses {len(cr['relapses'])}")
        print(f"  checks {Counter(c['check_type'] for c in checks)}")
        print(f"  ledger {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return out


def trace_cmd(args) -> int:
    if args.dataset.startswith("canary") and args.seed_id == "all":
        _, _, seeds = load_dataset(args.dataset, args.run)
        for sid in seeds:
            trace(args.dataset, sid, run=args.run, use_llm=not args.no_llm)
        return 0
    trace(args.dataset, args.seed_id, run=args.run, use_llm=not args.no_llm,
          out=Path(args.out) if args.out else None)
    return 0
