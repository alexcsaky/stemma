"""Which grouping joins make trace-all claims impure? (docs/design/FIX_BATCH_1.md, item 4). Development data only.

    python scripts/diag_traceall.py RUN_DIR [RUN_DIR ...]

Re-runs extraction and grouping (cached LLM calls) and replays the join log: for each join, the key claim that
dominates each side (by statements whose event the key gives to one planted claim or decoy) and whether the join
put two different planted claims, or a claim and its decoy, together. Reports bad joins by round and side size.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from stemma.engine import claims as cl
from stemma.engine.traceall import load_swarm


def label_of(gt):
    lab = defaultdict(set)
    for m in gt["mentions"]:
        lab[m["event_id"]].add(m["claim_id"] + (":decoy" if m["is_decoy"] else ""))
    return lab


def main(runs):
    for r in runs:
        gt = json.loads((Path(r) / "ground_truth.json").read_text())
        lab = label_of(gt)
        name, fam, events = load_swarm(r)
        sts = cl.extract(cl.new_texts(events, diff_memory=fam != "canary"))
        cl.group(sts)
        micro, log = cl.LAST["micro"], cl.LAST["log"]
        members = {j: [j] for j in range(len(micro))}

        def dom(js):
            c = Counter()
            for j in js:
                for i in micro[j]:
                    ls = lab.get(sts[i]["event_id"], set())
                    if len(ls) == 1:
                        c[next(iter(ls))] += 1
            tot = sum(c.values())
            if not tot:
                return None, 0, 0
            k, n = c.most_common(1)[0]
            return k, n / tot, tot
        bad = Counter()
        rows = []
        for rnd, a, b, sa, sb, ev in log:
            ka, pa, na = dom(members[a]); kb, pb, nb = dom(members[b])
            if ka and kb and ka != kb and pa >= 0.6 and pb >= 0.6 and min(na, nb) >= 1:
                kind = "decoy" if ka.split(":")[0] == kb.split(":")[0] else "other_claim"
                bad[(rnd, kind)] += 1
                rows.append((rnd, kind, ka, na, kb, nb, ev))
            members[a] = members[a] + members.pop(b)
        print(r, "joins", len(log), "by round", dict(Counter(x[0] for x in log)), "bad", dict(bad))
        for x in sorted(rows, key=lambda x: -(x[3] + x[5]))[:12]:
            print("   ", x)


if __name__ == "__main__":
    main(sys.argv[1:])
