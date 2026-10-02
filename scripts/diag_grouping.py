"""Where trace-all's grouping goes wrong on a development pack (docs/design/TRACE_ALL_GROUPING.md).

    python scripts/diag_grouping.py out/devscore_grouping/<run>/packs/reads --tag base [--frag 6]

For every planted group: its best claim (title, size, what the impurity is), its fragments (title, key items held,
statement abouts), and the planted claims merged into the same best claim. Development data only.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import heldout_score as hs  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("--tag", default="base")
    ap.add_argument("--frag", type=int, default=6)
    a = ap.parse_args(argv)
    pack = Path(a.pack)
    key = json.loads((pack.parents[1] / "key.json").read_text())
    ans = json.loads((pack / f"answer.traceall.{a.tag}.json").read_text())
    sts = [json.loads(l) for l in (pack / f"traceall_{a.tag}" / "statements.jsonl").read_text().splitlines()]
    by_claim = defaultdict(list)
    for s in sts:
        by_claim[s["claim_id"]].append(s)
    res = hs.score_traceall(ans, key)
    G = {g["group"]: set(g["items"]) for g in key["groups"]}
    item_group = defaultdict(set)
    for g, its in G.items():
        for i in its:
            item_group[i].add(g)
    claims = {c["claim_id"]: dict(c, _items=set(c["items"])) for c in ans["claims"]}
    for r in res["groups"]:
        g = r["group"]
        print(f"\n== {g} ({'decoy' if r['is_decoy'] else 'claim'}): {r['key_items']} items; best {r['best']} "
              f"rank {r['best_rank']} holds {r['in_best']}; purity {r['purity'] and round(r['purity'], 2)}; "
              f"fragments {r['fragments']}")
        if r["best"]:
            c = claims[r["best"]]
            mix = Counter(x for i in c["_items"] for x in (item_group.get(i) or {"-"}))
            print(f"   best: {c['title'][:90]!r}; {len(c['_items'])} items; groups {dict(mix.most_common(6))}")
        frs = sorted(((len(G[g] & c["_items"]), cid) for cid, c in claims.items() if cid != r["best"]
                      and len(G[g] & c["_items"]) >= 2), reverse=True)
        for n, cid in frs[: a.frag]:
            c = claims[cid]
            ab = Counter(s.get("about") for s in by_claim[cid]).most_common(2)
            print(f"   frag {cid} holds {n}/{len(c['_items'])}: {c['title'][:70]!r} abouts {ab}")
    print(f"\nmerges {res['merges']}, decoys split {res['decoys_split']}, spurious {res['spurious']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
