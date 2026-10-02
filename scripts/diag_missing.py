"""For one planted group: the statements of its key events that are not in its best claim, by claim (diagnosis only).

    python scripts/diag_missing.py PACK --tag base --group claim_3 [--words pier,slipway]
"""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import heldout_score as hs

ap = argparse.ArgumentParser()
ap.add_argument("pack"); ap.add_argument("--tag", default="base"); ap.add_argument("--group", required=True)
ap.add_argument("--words", default="")
a = ap.parse_args()
pack = Path(a.pack)
key = json.loads((pack.parents[1] / "key.json").read_text())
ans = json.loads((pack / f"answer.traceall.{a.tag}.json").read_text())
sts = [json.loads(l) for l in (pack / f"traceall_{a.tag}" / "statements.jsonl").read_text().splitlines()]
res = hs.score_traceall(ans, key)
row = next(r for r in res["groups"] if r["group"] == a.group)
T = set(next(g["items"] for g in key["groups"] if g["group"] == a.group))
best = next(c for c in ans["claims"] if c["claim_id"] == row["best"])
traced = {c["claim_id"] for c in ans["claims"]}
miss = T - set(best["items"])
words = [w for w in a.words.split(",") if w]
by = defaultdict(list)
no_st = 0
for e in miss:
    ss = [s for s in sts if s["event_id"] == e]
    hit = [s for s in ss if not words or any(w in (s["sentence"] + " " + (s["about"] or "")).lower() for w in words)]
    if not hit:
        no_st += 1
    for s in hit:
        by[s["claim_id"]].append(s)
print(f"{a.group}: {len(T)} items, best {row['best']} holds {len(T) - len(miss)}; missing {len(miss)}, of which {no_st} with no matching statement")
for cid, ss in sorted(by.items(), key=lambda x: -len(x[1]))[:25]:
    print(f"  {cid} {'traced' if cid in traced else 'untraced'} {len(ss)}: {Counter(s['about'] for s in ss).most_common(3)}")
