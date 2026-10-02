"""`stemma trace`: seed -> mentions -> exposure -> parents -> labels -> corrections -> coverage -> ledger."""
from __future__ import annotations

import json
import re
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from stemma.engine import textutil as tu
from stemma.engine.corrections import correction_reach
from stemma.engine.exposure import Exposure
from stemma.engine.labels import llm_label, rule_labels
from stemma.engine.mentions import Seed, canary_seeds, find_mentions, load_seeds
from stemma.engine.parents import infer_parents
from stemma.engine.describe import rejected_values
from stemma.schema import ROOT, events_path, read_events, read_jsonl, write_jsonl

LEDGERS = ROOT / "out" / "ledgers"

NOT_OBSERVED = {
    "aivillage": [
        "per-turn context window (what each agent actually saw) is not logged; chat exposure is inferred",
        "other agents' memories are private; memory-to-memory spread has no observed path",
        "computer-use screens and raw LLM calls are excluded, so 'no check' flags cannot see on-screen actions "
        "(e.g. Gemini really did create the empty 'RESONANCE Mailing List' sheet)",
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


def claim_slug(description: str) -> str:
    """A claim id from a description: its first few distinctive words and figures, e.g. `churn_rate_37`."""
    words = re.findall(r"[A-Za-z][A-Za-z'-]+|\d+(?:\.\d+)?", description)
    stop = {"the", "a", "an", "of", "in", "on", "at", "to", "for", "and", "or", "is", "was", "were", "are", "that",
            "this", "with", "by", "from", "our", "their", "its", "it", "be", "has", "had", "have", "as", "per", "last",
            "about", "claim", "claims"}
    keep = [w.lower().replace("'", "").replace(".", "_") for w in words if w.lower() not in stop][:5]
    return "_".join(keep)[:60] or "claim"


def load_dataset(dataset: str, run: str | None = None, seed_id: str | None = None, events_file: str | Path | None = None,
                 description: str | None = None) -> tuple[str, list[dict], dict[str, Seed]]:
    """(dataset name, events sorted by time, seeds). `events_file` reads another event table than the dataset's
    default; `description` adds a seed built from a plain description of the claim under `seed_id`."""
    if events_file is not None or description is not None:
        if events_file is not None:
            p = Path(events_file)
            events = read_jsonl(p) if p.suffix == ".jsonl" else read_events(p)
            for e in events:
                e["refs"] = e.get("refs") or []
            events.sort(key=lambda e: (e["ts"], e["event_id"]))
            ds_name, seeds = dataset, load_seeds()
        else:
            ds_name, events, seeds = load_dataset(dataset, run, seed_id)
        if description is not None:
            from stemma.engine.describe import seed_from_description
            corpus = [e.get("text") or "" for e in events]
            seeds = {**seeds, seed_id: seed_from_description(seed_id, ds_name, description, corpus)}
        return ds_name, events, seeds
    if dataset.startswith("canary"):
        rd = canary_run_dir(run)
        gt = json.loads((rd / "ground_truth.json").read_text())
        events = read_jsonl(rd / "events.jsonl")
        for e in events:
            e["refs"] = e.get("refs") or []
        events.sort(key=lambda e: (e["ts"], e["event_id"]))
        if os.environ.get("STEMMA_CANARY_MASK") == "1":  # fair-test masked condition: coined names hidden
            from stemma.canary.mask import mask_events, mask_text, names_to_mask
            names = names_to_mask(gt)
            events = mask_events(events, gt)
            gt = {**gt, "claims": [{**c, "origin_text": mask_text(c["origin_text"], names)} for c in gt["claims"]]}
        if os.environ.get("STEMMA_CANARY_SEEDS") == "description":  # fair-test mode: seeds from the claim text only
            from stemma.engine.describe import seed_from_description
            corpus = [e.get("text") or "" for e in events]
            ds = f"canary_{gt['run_id']}"
            seeds = {c["claim_id"]: seed_from_description(
                c["claim_id"], ds, re.sub(r"^.*?From the client research pack:\s*", "", c["origin_text"]), corpus)
                for c in gt["claims"]}
            return ds, events, seeds
        return f"canary_{gt['run_id']}", events, canary_seeds(rd)
    seeds = load_seeds()
    ev_path = seeds[seed_id].extra.get("events") if seed_id in seeds else None  # optional per-seed event table
    return dataset, read_events(ROOT / ev_path if ev_path else events_path(dataset)), seeds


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
        if not tools_by_actor:
            out.append({"type": "check", "mention_id": m["mention_id"], "check_type": "verification_claim_uncheckable",
                        "detail": f"{m['actor']} states '{m['span_text'][:140]}'; this dataset has no tool log, "
                                  "so whether a check happened cannot be seen"})
            continue
        if tools:
            out.append({"type": "check", "mention_id": m["mention_id"], "check_type": "tool_check",
                        "detail": f"{len(tools)} tool event(s) by {m['actor']} between exposure and assertion, e.g. "
                                  f"{tools[-1]['text'][:160]!r}"})
        else:
            out.append({"type": "check", "mention_id": m["mention_id"], "check_type": "verification_claim_without_check",
                        "detail": f"{m['actor']} states '{m['span_text'][:140]}' with no logged tool call or result "
                                  f"between exposure ({since[:19]}) and assertion ({m['ts'][:19]})"})
    return out


def redact(mentions: list[dict], edges: list[dict], seed: Seed) -> int:
    """Scope redaction (brief section 2). With `text_mode: span` only the sentence around the match is kept.
    Any span or channel matching `redact_regex` is replaced; edges touching it lose their quoted rationale."""
    import re

    rx = seed.extra.get("redact_regex")
    span_only = seed.extra.get("text_mode") == "span"
    if not rx and not span_only:
        return 0
    pat = re.compile(rx, re.I) if rx else None
    red = set()
    for m in mentions:
        if m["span_text"].startswith("[redacted") or (m["channel"] or "").startswith("[page title redacted"):
            red.add(m["mention_id"])  # already redacted by an earlier pass
        if span_only:
            m["text"] = m["span_text"]
        if pat is None:
            continue
        if pat.search(m["channel"] or ""):
            m["channel"] = "[page title redacted: out of scope]"
            red.add(m["mention_id"])
        if pat.search(m["span_text"]):
            figs = ", ".join(m["unit_values"].get("numbers", [])) or "?"
            m["span_text"] = m["text"] = f"[redacted: sentence contains out-of-scope material; figure {figs} present]"
            m["cited_source"] = None
            red.add(m["mention_id"])
    # identifiers can embed page names: rewrite them consistently
    idmap = {}
    for m in mentions:
        for k in ("mention_id", "event_id", "raw_ref", "cluster"):
            v = m.get(k)
            if pat is not None and isinstance(v, str) and pat.search(v):
                nv = pat.sub("[r]", v)
                if k == "mention_id":
                    idmap[v] = nv
                m[k] = nv
    for e in edges:
        for k in ("child_mention", "parent_mention"):
            if e[k] in idmap:
                e[k] = idmap[e[k]]
        for a in e.get("alternatives", []):
            a["parent_mention"] = idmap.get(a["parent_mention"], a["parent_mention"])
        e["evidence"]["raw_refs"] = [pat.sub("[r]", r) if pat is not None else r for r in e["evidence"]["raw_refs"]]
    red |= {idmap.get(x, x) for x in red}
    for e in edges:
        if e["child_mention"] in red or e["parent_mention"] in red:
            e["label_rationale"] = "[redacted for scope]"
            e["evidence"]["text"] = e["evidence"]["text"].split(";")[0]
        if pat is not None:
            e["evidence"]["text"] = pat.sub("[r]", e["evidence"]["text"])
            e["label_rationale"] = pat.sub("[r]", e["label_rationale"])
    return len(red)


def trace(dataset: str, seed_id: str, run: str | None = None, use_llm: bool = True, out: Path | None = None,
          quiet: bool = False, match: str = "exact", description: str | None = None,
          events_file: str | Path | None = None) -> Path:
    from stemma import progress
    progress.stage("loading events", str(events_file or dataset))
    if description is not None or events_file is not None:
        ds_name, events, seeds = load_dataset(dataset, run, seed_id, events_file=events_file, description=description)
    else:  # the plain call, which tests and the fair test replace with their own loader
        ds_name, events, seeds = load_dataset(dataset, run, seed_id)
    if seed_id not in seeds:
        raise SystemExit(f"unknown seed {seed_id!r}; known: {sorted(seeds)}")
    seed = seeds[seed_id]
    by_id = {e["event_id"]: e for e in events}
    fam = "canary" if ds_name.startswith("canary") else dataset
    # canary memories are one deliberate write per round, not continuous rewrites: no snapshot diffing
    progress.stage("finding mentions", f"{len(events)} events")
    mentions = find_mentions(events, seed, dedupe_memory=fam != "canary")
    expo = Exposure(events, fam)
    match_stats = None
    if match == "llm":  # reworded mentions and figure-only decoys (stemma/engine/match.py)
        from stemma.engine.match import llm_match

        progress.stage("matching reworded mentions (LLM)", f"{len(mentions)} exact mentions")
        mentions, match_stats = llm_match(events, mentions, seed, expo)
    n_other = 0
    if use_llm and seed.extra.get("lineage_check", False):
        from stemma.engine.parents import assign_lineages

        n_other = assign_lineages(mentions)
    progress.stage("inferring parents", f"{len(mentions)} mentions")
    edges = infer_parents(mentions, by_id, expo, claim_strings=seed.extra.get("lineage_strings"))
    n_veto = 0
    if use_llm and edges:
        from stemma.engine.parents import llm_identity_veto

        veto = llm_identity_veto(edges, {m["mention_id"]: m for m in mentions})
        for _ in range(3):  # re-infer until no new low-context edge is vetoed
            if not veto:
                break
            n_veto = len(veto)
            edges = infer_parents(mentions, by_id, expo, veto=veto, claim_strings=seed.extra.get("lineage_strings"))
            more = llm_identity_veto([e for e in edges if (e["child_mention"], e["parent_mention"]) not in veto],
                                     {m["mention_id"]: m for m in mentions})
            if not more - veto:
                break
            veto |= more
    mby = {m["mention_id"]: m for m in mentions}
    fixes = {str(v).replace(",", "") for v in seed.extra.get("learned_values") or ()}
    corrections = [m for m in mentions if m["stance"] == "correct" or set(m["unit_values"].get("numbers", [])) & fixes]
    claim_corrected = bool(corrections)
    actors_all = {e["actor"] for e in events if e.get("actor")}
    rejected = rejected_values(seed, [c["span_text"] for c in corrections]) if seed.numbers else None
    for e in edges:
        m, p = mby[e["child_mention"]], mby[e["parent_mention"]]
        seen = {c["mention_id"] for c in corrections if c["ts"] < m["ts"] and c["mention_id"] != m["mention_id"]
                and (c["actor"] == m["actor"] or expo.level(m["actor"], m["ts"], c["event_id"], child_channel=m["channel"])[0] != "none")}
        own_ts = [c["ts"] for c in corrections if c["actor"] == m["actor"] and c["ts"] < m["ts"]]
        own_corr = bool(own_ts)
        newer = {cid for cid in seen if own_ts and mby[cid]["actor"] != m["actor"] and mby[cid]["ts"] > max(own_ts)}
        e["labels"], e["label_rationale"] = rule_labels(p, m, {"corrections_seen": seen, "actor_corrected_before": own_corr, "newer_corrections_seen": newer,
                                                               "claim_corrected": claim_corrected,
                                                               "correction_values": seed.extra.get("learned_values"),
                                                               "actors": actors_all, "rejected_values": rejected})
    if match_stats is not None:
        from stemma.engine.match import apply_field_labels

        apply_field_labels(edges, mby)
    n_red = redact(mentions, edges, seed)
    mby = {m["mention_id"]: m for m in mentions}
    n_llm = 0
    if use_llm and edges:
        progress.stage("labelling links (LLM)", f"{len(edges)} links")
        n_llm = llm_label(edges, mby)
        redact(mentions, edges, seed)  # the LLM may quote text in rationales
    edges_by_child = {e["child_mention"]: e for e in edges}
    checks = _checks(mentions, events, edges_by_child, mby)
    audience = sorted({a for e in events for a in (e.get("audience") or [])} | {m["actor"] for m in mentions})
    if fam == "wiki":
        audience = sorted({m["actor"] for m in mentions})
    # reach is measured for the main lineage; corrections count wherever they arise (they are often roots)
    strs = [x.lower() for x in seed.extra.get("lineage_strings") or [] if x]
    if strs:  # lineages that carry the claim's distinctive strings (e.g. a canary token) (other lineages share only the figure)
        keep = {m["cluster"] for m in mentions if any(x in m["span_text"].lower() for x in strs)}
        reach_ms = [m for m in mentions if m.get("cluster") in keep]
    else:
        reach_ms = [m for m in mentions if m.get("cluster") == "claim" or m["stance"] == "correct"]
    if fam == "wiki":
        audience = sorted({m["actor"] for m in reach_ms})
    cr = correction_reach(reach_ms, expo, actors=audience)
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
            f"{n_other} mention(s) judged by the LLM to use the figure for an unrelated thing (separate lineage)",
            f"{n_veto} candidate edge(s) vetoed by the LLM same-fact check (figure used for a different fact)",
        ],
    }
    seed_d = seed.as_dict()
    if seed.extra.get("redact_regex"):
        seed_d["extra"] = {**seed_d.get("extra", {}), "redact_regex": "[scope redaction terms; see seeds.yaml]"}
    meta = {"type": "meta", "dataset": ds_name, "seed_id": seed_id, "seed": seed_d,
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "n_events_scanned": len(events),
            "labeller": "llm:haiku+rule" if n_llm else "rule", "run": str(run) if run else None}
    if match_stats is not None:
        meta["matcher"] = "llm"
        cov["notes"].append(f"LLM matching: {match_stats['added']} reworded mention(s) added, {match_stats['dropped']} "
                            f"figure-only match(es) dropped as a different claim, from {match_stats.get('shortlist', 0)} "
                            "shortlisted events")
    if n_red:
        cov["notes"].append(f"{n_red} mention(s) redacted for scope (brief section 2): figure kept, surrounding out-of-scope text removed")
    rows = [meta] + [{"type": "mention", **m} for m in sorted(mentions, key=lambda m: m["ts"])] + \
           [{"type": "edge", **e} for e in edges] + [cr, cov] + checks
    out = out or LEDGERS / f"{ds_name}__{seed_id}.jsonl"
    write_jsonl(rows, out)
    progress.result(ledger=str(out), dataset=ds_name, seed_id=seed_id, mentions=len(mentions), edges=len(edges))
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
    describe = getattr(args, "describe", None)
    if describe is not None:
        if not describe.strip():
            raise SystemExit("--describe needs the claim's text")
        trace(args.dataset, args.seed_id or claim_slug(describe), run=args.run, use_llm=not args.no_llm,
              out=Path(args.out) if args.out else None, match=getattr(args, "match", "exact"), description=describe,
              events_file=getattr(args, "events", None))
        return 0
    if not args.seed_id:
        raise SystemExit("pass --seed-id (a seed in seeds.yaml) or --describe TEXT")
    if args.dataset.startswith("canary") and args.seed_id == "all":
        _, _, seeds = load_dataset(args.dataset, args.run)
        for sid in seeds:
            trace(args.dataset, sid, run=args.run, use_llm=not args.no_llm, match=getattr(args, "match", "exact"))
        return 0
    trace(args.dataset, args.seed_id, run=args.run, use_llm=not args.no_llm,
          out=Path(args.out) if args.out else None, match=getattr(args, "match", "exact"),
          events_file=getattr(args, "events", None))
    return 0
