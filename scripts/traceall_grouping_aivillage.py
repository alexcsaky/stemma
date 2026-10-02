"""Regression check of trace-all's consolidation on AI Village June (docs/design/TRACE_ALL_GROUPING.md).

    python scripts/traceall_grouping_aivillage.py [--claim claim_0046]

Re-running trace-all on AI Village costs about $71 notional from a cold cache (more with the wider extraction), above
the per-experiment limit, so this applies the new steps to the committed grouping (out/traceall/aivillage/
statements.jsonl) around one claim, the top-ranked "93-person list" claim that TRACE_ALL.md found over-merged:
1. the cluster-level split (`claims.split_claims`) of that claim;
2. the cluster-level assignment (`claims.assign_units`) of that claim's micro-claims and of every other micro-claim
   whose candidate menu offers it, against a menu of the major claims of the committed grouping (what a full run would
   judge for this claim; the rest of the swarm is not judged).
Composition is measured with the rough keyword buckets of TRACE_ALL.md (list, RSVP counts, link and access errors,
other), as `scripts/traceall_check_aivillage.py` does. The committed statements came from the old extraction prompt.
Not tuned on: one run, reported as a check.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from stemma.engine import claims as cl
from stemma.schema import ROOT

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from traceall_check_aivillage import bucket, share  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--claim", default="claim_0046")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=str(ROOT / "eval" / "traceall_grouping" / "aivillage_check.json"))
    a = ap.parse_args(argv)
    sts = [json.loads(l) for l in open(ROOT / "out" / "traceall" / "aivillage" / "statements.jsonl")]
    micro = cl.micro_claims(sts)
    ids = sorted({s["claim_id"] for s in sts})
    num = {c: k for k, c in enumerate(ids)}
    members: dict[int, list[int]] = defaultdict(list)
    for j, g in enumerate(micro):
        members[num[sts[g[0]]["claim_id"]]].append(j)
    top = num[a.claim]
    before = [sts[i] for j in members[top] for i in micro[j]]
    # 1. split the top claim
    new, attach, s1 = cl.split_claims(sts, micro, {top: members[top]}, a.workers)
    parts = {g: m for g, m in new.items()}
    for g, m in members.items():
        if g != top:
            parts[g] = m
    part_ids = sorted(g for g in new)
    # 2. assign the top claim's micro-claims against every major claim
    only = {j for g in part_ids for j in new[g]}
    after, attach2, s2 = cl.assign_units(sts, micro, parts, defaultdict(set, attach), a.workers, focus=set(part_ids))
    by_part = {g: [sts[i] for j in after.get(g, []) for i in micro[j]] for g in part_ids}
    listy = max(part_ids, key=lambda g: sum(bucket(s) == "list" for s in by_part[g]))
    moved_out = [sts[i] for j in only for i in micro[j] if not any(j in after.get(g, []) for g in part_ids)]
    moved_in = [sts[i] for g in part_ids for j in after.get(g, []) if j not in only for i in micro[j]]
    attached_in = [sts[i] for g in part_ids for j in attach2.get(g, ()) for i in micro[j]]
    res = {"claim": a.claim, "moved_in": share(moved_in), "attached_in": share(attached_in), "split": s1, "assign": s2, "before": share(before),
           "parts": {str(g): share(by_part[g]) for g in part_ids},
           "list_part": str(listy), "list_part_share": share(by_part[listy]),
           "moved_to_other_claims": share(moved_out),
           "list_statements_kept": f"{sum(bucket(s) == 'list' for s in by_part[listy])}/"
                                   f"{sum(bucket(s) == 'list' for s in before)}",
           "examples_moved_out": [s["sentence"][:160] for s in moved_out[:25]]}
    print(json.dumps({k: v for k, v in res.items() if k != "examples_moved_out"}, indent=1))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
