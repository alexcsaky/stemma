"""Precision of trace-all's attached statements on a development pack: for each planted group's best claim, the
share of events that enter it only through attached statements that the key gives to that group, against the share
for events it holds through its own statements (diagnosis only)."""
import argparse, json, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import heldout_score as hs

ap = argparse.ArgumentParser()
ap.add_argument("packs", nargs="+"); ap.add_argument("--tag", default="base")
a = ap.parse_args()
tot = defaultdict(lambda: [0, 0])
for pk in map(Path, a.packs):
    key = json.loads((pk.parents[1] / "key.json").read_text())
    ans = json.loads((pk / f"answer.traceall.{a.tag}.json").read_text())
    res = hs.score_traceall(ans, key)
    G = {g["group"]: set(g["items"]) for g in key["groups"]}
    rows = {}
    out = pk / f"traceall_{a.tag}"
    for l in (out / "claims.jsonl").read_text().splitlines()[1:]:
        r = json.loads(l)
        rows[r["claim_id"]] = r
    st = {json.loads(l)["statement_id"]: json.loads(l) for l in (out / "statements.jsonl").read_text().splitlines()}
    for r in res["groups"]:
        if r["is_decoy"] or not r["best"]:
            continue
        c = rows[r["best"]]
        own = {st[s]["event_id"] for s in c["statement_ids"]}
        att = {st[s]["event_id"] for s in c["attached_statement_ids"]} - own
        for kind, evs in (("own", own), ("attached only", att)):
            tot[kind][0] += len(evs & G[r["group"]])
            tot[kind][1] += len(evs)
for k, (t, n) in tot.items():
    print(f"{k}: {t}/{n} = {t / max(1, n):.3f} of events are the group's key items")
