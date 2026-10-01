"""Score `stemma trace-all` on development canary runs (docs/design/TRACE_ALL.md). Development data only.

python scripts/traceall_eval.py RUN_DIR [RUN_DIR ...] [--traceall-root out/traceall] [--seeded-llm] [--out FILE]

For each run's planted claims (the answer key's non-decoy mentions, event level):
- best claim: the traced trace-all claim holding most of the key's events; its rank in the index;
- completeness: share of the key's events in the best claim; reachable: share in any statement at all
  (the extraction ceiling);
- purity: share of the best claim's events that are key events of this claim (purity_family: of this claim in any
  group, for corroboration runs, whose isolated groups carry the same claims); impurity split into this claim's
  decoys, other planted claims (or their decoys), and events the key does not tag for any planted claim;
- fragments: other traced claims holding at least 2 of the key's events;
- parent edges of the best claim's ledger against the key (stemma.evaluate.score_system, every lineage), next to the
  seeded trace (`stemma trace`, rules-only labels, exact matching; with --seeded-llm also `--match llm`).
Spurious claims: traced claims that are no planted claim's best claim, split into those holding no key event at all
and those holding some.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from stemma.engine.trace import trace
from stemma.evaluate import score_system, stemma_prediction
from stemma.schema import ROOT, read_jsonl

TMP = ROOT / "out" / "traceall_eval"


def score_run(run_dir: Path, root: Path, seeded_llm: bool = False) -> dict:
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    out = root / run_dir.name
    index = read_jsonl(out / "claims.jsonl")
    meta, claims = index[0], [r for r in index[1:] if r["type"] == "claim"]
    sts = read_jsonl(out / "statements.jsonl")
    ev_claims: dict[str, set[str]] = {}
    for s in sts:
        ev_claims.setdefault(s["event_id"], set()).add(s["claim_id"])
    traced = {c["claim_id"]: c for c in claims}
    events_of = {cid: {m["event_id"] for m in read_jsonl(out / c["ledger"]) if m["type"] == "mention"}
                 for cid, c in traced.items()}
    key_true = {c["claim_id"]: {m["event_id"] for m in gt["mentions"] if m["claim_id"] == c["claim_id"] and not m["is_decoy"]}
                for c in gt["claims"]}
    key_decoy = {c["claim_id"]: {m["event_id"] for m in gt["mentions"] if m["claim_id"] == c["claim_id"] and m["is_decoy"]}
                 for c in gt["claims"]}
    any_key = set().union(*key_true.values(), *key_decoy.values())
    fam = lambda c: re.sub(r"_g\d+$", "", c)  # corroboration runs: the same claim planted in isolated groups
    rows, best_ids = [], set()
    for c in gt["claims"]:
        cid = c["claim_id"]
        T = key_true[cid]
        ov = sorted(((len(T & evs), k) for k, evs in events_of.items()), reverse=True)
        n_best, best = ov[0] if ov else (0, None)
        best_ids.add(best)
        D = events_of.get(best, set())
        other = set().union(*(key_true[o] | key_decoy[o] for o in key_true if o != cid)) - T
        led = out / traced[best]["ledger"] if best else None
        sc = score_system("trace-all", stemma_prediction(led)[0], gt, c) if led else None
        seeded = {}
        for matcher in ("exact",) + (("llm",) if seeded_llm else ()):
            sl = trace("canary", cid, run=str(run_dir), use_llm=False, quiet=True, match=matcher,
                       out=TMP / matcher / f"{gt['run_id']}__{cid}.jsonl")
            seeded[matcher] = score_system("seeded", stemma_prediction(sl, c.get("tokens") or [c.get("token")])[0], gt, c)
        rows.append({
            "run": gt["run_id"], "claim_id": cid, "n_key": len(T), "best": best,
            "best_rank": traced[best]["rank"] if best else None, "best_title": traced[best]["title"] if best else None,
            "completeness": round(n_best / len(T), 3) if T else None,
            "reachable": round(len(T & set(ev_claims)) / len(T), 3) if T else None,
            "best_events": len(D), "purity": round(len(D & T) / len(D), 3) if D else None,
            "purity_family": round(len(D & set().union(*(key_true[o] for o in key_true if fam(o) == fam(cid)))) / len(D), 3)
            if D else None,
            "impure_decoy": len(D & key_decoy[cid] - T), "impure_other_claim": len(D & other - key_decoy[cid]),
            "impure_untagged": len(D - any_key),
            "fragments": sum(1 for n, k in ov[1:] if n >= 2),
            "fragment_events": sum(n for n, k in ov[1:] if n >= 2),
            "edges": sc["edges"] if sc else None, "origin_correct": sc["origin_correct"] if sc else None,
            "false_merges": sc["false_merges"] if sc else None, "reach_error": sc["reach_error"] if sc else None,
            "seeded": {k: {"edges": v["edges"], "origin_correct": v["origin_correct"], "false_merges": v["false_merges"],
                           "reach_error": v["reach_error"]} for k, v in seeded.items()},
        })
    spurious = [k for k in traced if k not in best_ids]
    with_key = [k for k in spurious if events_of[k] & any_key]
    return {"run": gt["run_id"], "meta": meta, "claims": rows,
            "spurious": {"traced": len(traced), "spurious": len(spurious), "with_key_events": len(with_key),
                         "without_key_events": len(spurious) - len(with_key),
                         "spurious_3plus_agents": sum(1 for k in spurious if traced[k]["n_agents"] >= 3)}}


def summary(res: list[dict]) -> str:
    lines = ["| Run | Claim | Key events | Best claim rank | Completeness | Reachable | Purity | Decoy / other / untagged "
             "in best | Fragments | Parent P / R / F1 (trace-all) | Seeded exact P / R / F1 | Seeded llm P / R / F1 |",
             "|" + "---|" * 12]
    f1 = lambda e: f"{e['p']:.3f} / {e['r']:.3f} / {e['f1']:.3f}" if e else "n/a"
    for r in res:
        for c in r["claims"]:
            lines.append(f"| {r['run'][:22]} | {c['claim_id']} | {c['n_key']} | {c['best_rank']} | {c['completeness']} | "
                         f"{c['reachable']} | {c['purity']} | {c['impure_decoy']} / {c['impure_other_claim']} / "
                         f"{c['impure_untagged']} | {c['fragments']} | {f1(c['edges'])} | "
                         f"{f1(c['seeded']['exact']['edges'])} | {f1((c['seeded'].get('llm') or {}).get('edges'))} |")
    lines += ["", "| Run | Statements | Claims | Traced (2+ agents) | Spurious traced | of which hold no key event | "
              "Spurious with 3+ agents | Prompts (extract / group) | Real calls | Seconds |", "|" + "---|" * 10]
    for r in res:
        m, s = r["meta"], r["spurious"]
        lines.append(f"| {r['run'][:22]} | {m['counts']['statements']} | {m['counts']['claims']} | {s['traced']} | "
                     f"{s['spurious']} | {s['without_key_events']} | {s['spurious_3plus_agents']} | "
                     f"{m['llm']['extract_prompts']} / {m['llm']['judge_prompts']} | {m['llm']['calls']} | "
                     f"{m['seconds']['total']} |")
    # pooled
    tot = Counter()
    for r in res:
        for c in r["claims"]:
            for k, v in (("trace-all", c["edges"]), ("exact", c["seeded"]["exact"]["edges"]),
                         ("llm", (c["seeded"].get("llm") or {}).get("edges"))):
                if v:
                    tot[k, "tp"] += v["tp"]
                    tot[k, "pred"] += v["n_pred"]
                    tot[k, "gold"] += v["n_gold"]
            tot["key"] += c["n_key"]
            tot["in_best"] += round(c["completeness"] * c["n_key"])
            tot["best_events"] += c["best_events"]
            tot["best_true"] += round((c["purity"] or 0) * c["best_events"])
    lines.append("")
    lines.append(f"Pooled: completeness {tot['in_best']}/{tot['key']} = {tot['in_best'] / max(1, tot['key']):.3f}; "
                 f"purity {tot['best_true']}/{tot['best_events']} = {tot['best_true'] / max(1, tot['best_events']):.3f}")
    for k in ("trace-all", "exact", "llm"):
        if tot[k, "gold"]:
            p, rc = tot[k, "tp"] / max(1, tot[k, "pred"]), tot[k, "tp"] / tot[k, "gold"]
            lines.append(f"Pooled parent edges, {k}: P {p:.3f} R {rc:.3f} F1 {2 * p * rc / max(1e-9, p + rc):.3f}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*")
    ap.add_argument("--traceall-root", default=str(ROOT / "out" / "traceall"))
    ap.add_argument("--seeded-llm", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--summary", default=None, help="print the tables for a saved result file")
    a = ap.parse_args()
    if a.summary:
        print(summary(json.loads(Path(a.summary).read_text())))
        return
    res = [score_run(Path(r), Path(a.traceall_root), a.seeded_llm) for r in a.runs]
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=1))
    print(summary(res))


if __name__ == "__main__":
    main()
