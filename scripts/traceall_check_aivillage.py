"""Regression check of trace-all's membership check on AI Village June (docs/design/FIX_BATCH_1.md, item 4).

    python scripts/traceall_check_aivillage.py [--claim claim_0046]

Re-running trace-all on AI Village costs about $71 notional from a cold cache, so this applies only the new step,
the purity check (`claims.split_check`, or `claims.membership_check` with STEMMA_TRACEALL_CHECK_MODE=core), to the committed grouping (out/traceall/aivillage/statements.jsonl) of one claim, the
top-ranked "93-person list" claim that TRACE_ALL.md found over-merged. No round-1 verdicts are stored with the
committed run, so members that leave are not regrouped among themselves (each leaves on its own). Composition is
measured with the rough keyword buckets of TRACE_ALL.md (list, RSVP counts, link and access errors, other). Not
tuned on: one run, reported as a check.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter

from stemma.engine import claims as cl
from stemma.schema import ROOT

BUCKETS = [("list", r"mailing list|email list|contact list|\b93\b|\b87\b|1,?200|resonance-93|master list|a7f2c8d9|"
                    r"hash|addresses|subscriber|contacts?\b|csv|export|hallucinat|never existed|column a"),
           ("rsvp", r"rsvp|attendee|confirmed|registr|sign-?up"),
           ("access", r"access|permission|404|not found|denied|broken link|link\b|sharing")]


def bucket(s: dict) -> str:
    t = f"{s.get('sentence') or ''} {s.get('about') or ''}".lower()
    return next((b for b, rx in BUCKETS if re.search(rx, t)), "other")


def share(sts: list[dict]) -> dict:
    c = Counter(bucket(s) for s in sts)
    n = max(1, sum(c.values()))
    return {k: round(c[k] / n, 3) for k in ("list", "rsvp", "access", "other")} | {"statements": sum(c.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--claim", default="claim_0046")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rows = [json.loads(l) for l in open(ROOT / "out" / "traceall" / "aivillage" / "statements.jsonl")]
    sts = [r for r in rows if r["claim_id"] == a.claim]
    micro = cl.micro_claims(sts)
    G = cl.Groups(len(micro))
    G.members = {0: list(range(len(micro)))}
    G.of = [0] * len(micro)
    before = share(sts)
    fn = cl.split_check if cl.CHECK_MODE == "split" else cl.membership_check
    st = fn(sts, micro, G, {}, workers=6)
    kept = [sts[i] for j in G.members[0] for i in micro[j]]
    left = [sts[i] for g, mem in G.members.items() if g != 0 for j in mem for i in micro[j]]
    res_extra = {"mode": cl.CHECK_MODE}
    res = {"claim": a.claim, **res_extra, "check": st, "before": before, "kept": share(kept), "left": share(left),
           "left_examples": [s["sentence"][:160] for s in left[:25]]}
    print(json.dumps({k: v for k, v in res.items() if k != "left_examples"}, indent=1))
    from pathlib import Path
    out = Path(a.out or ROOT / "eval" / "fix_batch1" / f"traceall_aivillage_check_{cl.CHECK_MODE}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
