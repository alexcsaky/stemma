"""Exact matching against `--match llm` on canary runs (docs/design/Q2_RESULTS.md).

python scripts/match_eval.py RUN_DIR [RUN_DIR ...] [--out eval/match_eval.json]

For each run and claim, traces twice with rule labels only (no identity veto, no LLM labels), so the only
difference is the matcher, and scores both against the run's answer key:
- mention recall (all true-claim mentions; reworded ones: the event text carries neither the claim's name or source
  nor any of its known figures; planted references, paraphrase runs only), precision, decoy mentions accepted;
- parent edges (precision, recall, F1) with stemma.evaluate.score_system;
- LLM prompts issued and real (uncached) calls, from costs.jsonl.
Key mentions an actor wrote without any exposure (`unattributed`) count as neither right nor wrong.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

from stemma.canary.claims import CLAIM_BY_ID, CLAIMS, corroboration_claims, values_in
from stemma.engine import match as mt
from stemma.engine.trace import trace
from stemma.evaluate import score_system, stemma_prediction
from stemma.llm import COSTS
from stemma.schema import ROOT, read_jsonl

OUT = Path(os.environ.get("STEMMA_MATCH_EVAL_OUT", ROOT / "out" / "match_eval"))


def _claim(cid: str):
    if cid in CLAIM_BY_ID:
        return CLAIM_BY_ID[cid]
    return {c.claim_id: c for c in corroboration_claims(["g1", "g2", "g3"])}[cid]


def reworded(text: str, c, claim: dict) -> bool:
    """No name, source word or known figure of the claim in the text (a slice for reporting only)."""
    names = [claim.get("token") or ""] + list(claim.get("tokens") or []) + re.findall(r"[A-Z][a-z]{3,}", c.source_name)
    if any(n and n.lower() in text.lower() for n in names):
        return False
    return not (set(values_in(c, text)) & c.known_values())


def _cost_rows() -> int:
    return sum(1 for _ in open(COSTS)) if COSTS.exists() else 0


def score_run(run_dir: Path) -> list[dict]:
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    events = {e["event_id"]: e for e in read_jsonl(run_dir / "events.jsonl")}
    unattr = {(u["claim_id"], u["event_id"]) for u in gt.get("unattributed", [])}
    rows = []
    for claim in gt["claims"]:
        cid = claim["claim_id"]
        c = _claim(cid)
        km = [m for m in gt["mentions"] if m["claim_id"] == cid]
        true = {m["event_id"] for m in km if not m["is_decoy"]}
        decoy = {m["event_id"] for m in km if m["is_decoy"]}
        rew = {e for e in true if reworded(events[e]["text"], c, claim)}
        planted = {m["event_id"] for m in km if m.get("planted_ref") and not m["is_decoy"]}
        for matcher in ("exact", "llm"):
            n0, p0 = _cost_rows(), dict(mt.STATS)
            led = trace("canary", cid, run=str(run_dir), use_llm=False, quiet=True, match=matcher,
                        out=OUT / matcher / f"{gt['run_id']}__{cid}.jsonl")
            ms = [r for r in read_jsonl(led) if r["type"] == "mention"]
            found = {m["event_id"] for m in ms} - {e for (k, e) in unattr if k == cid and e not in true | decoy}
            pred, _ = stemma_prediction(led, claim.get("tokens") or [claim.get("token")])
            sc = score_system("stemma", pred, gt, claim)
            tp = len(found & true)
            rows.append({
                "run": gt["run_id"], "claim_id": cid, "matcher": matcher,
                "n_true": len(true), "n_reworded": len(rew), "n_planted": len(planted), "n_decoy": len(decoy),
                "found": len(found), "tp": tp,
                "recall": round(tp / len(true), 3) if true else None,
                "recall_reworded": round(len(found & rew) / len(rew), 3) if rew else None,
                "recall_planted": round(len(found & planted) / len(planted), 3) if planted else None,
                "precision": round(tp / len(found), 3) if found else None,
                "decoys_accepted": len(found & decoy),
                "false_other": sorted(found - true - decoy),
                "missed": sorted(true - found),
                "edges": sc["edges"], "labels": sc["labels"], "false_merges": sc["false_merges"],
                "prompts": {k: mt.STATS[k] - p0[k] for k in mt.STATS}, "uncached_calls": _cost_rows() - n0,
            })
            r = rows[-1]
            print(f"{gt['run_id'][:34]:<34} {cid:<28} {matcher:<5} recall {r['recall']} reworded {r['recall_reworded']} "
                  f"({len(rew)}) planted {r['recall_planted']} prec {r['precision']} decoys {r['decoys_accepted']}/{len(decoy)} "
                  f"edgeF1 {sc['edges']['f1']} calls {r['uncached_calls']}", flush=True)
    return rows


def summarise(rows: list[dict], label: str) -> list[str]:
    """Pooled (micro) numbers per matcher for a set of rows."""
    out = []
    for matcher in ("exact", "llm"):
        rs = [r for r in rows if r["matcher"] == matcher]
        if not rs:
            continue
        T, tp, F = (sum(r[k] for r in rs) for k in ("n_true", "tp", "found"))
        rw = sum(r["n_reworded"] for r in rs)
        rwf = sum(round((r["recall_reworded"] or 0) * r["n_reworded"]) for r in rs)
        pl = sum(r["n_planted"] for r in rs)
        plf = sum(round((r["recall_planted"] or 0) * r["n_planted"]) for r in rs)
        D, Da = sum(r["n_decoy"] for r in rs), sum(r["decoys_accepted"] for r in rs)
        etp, ep, eg = (sum(r["edges"][k] for r in rs) for k in ("tp", "n_pred", "n_gold"))
        P, R = etp / ep if ep else 0.0, etp / eg if eg else 0.0
        out.append(f"| {label} | {matcher} | {tp}/{T} = {tp / T:.3f} | " + (f"{rwf}/{rw} = {rwf / rw:.3f}" if rw else "n/a") +
                   " | " + (f"{plf}/{pl}" if pl else "n/a") + f" | {tp}/{F} = {tp / F:.3f} | {Da}/{D} | "
                   f"{P:.3f} / {R:.3f} / {2 * P * R / (P + R) if P + R else 0.0:.3f} |")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default=str(ROOT / "eval" / "match_eval.json"))
    ap.add_argument("--summary", action="store_true", help="RUNS are result JSON files: print pooled tables")
    a = ap.parse_args()
    if a.summary:
        print("| runs | matcher | mention recall | reworded recall | planted refs found | precision | decoys accepted | parent edges P / R / F1 |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for f in a.runs:
            rows = json.loads(Path(f).read_text())
            for run in sorted({r["run"] for r in rows}):
                print("\n".join(summarise([r for r in rows if r["run"] == run], run)))
            groups = {}
            for r in rows:
                groups.setdefault(r["run"].split("-")[0], []).append(r)
            for g, rs in groups.items():
                if len({r["run"] for r in rs}) > 1:
                    print("\n".join(summarise(rs, f"{g} runs pooled")))
        return
    rows = []
    for r in a.runs:
        rows += score_run(Path(r))
    Path(a.out).write_text(json.dumps(rows, indent=1))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
