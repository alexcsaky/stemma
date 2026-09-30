"""Score parents against the causal key (stemma.fairtest.causal): for each sampled mention, is the parent chosen by
the answer key, Stemma, and the blind analyst one of the sources that alone brings the claim back?
Usage: python scripts/causal_eval.py <run name> [<run name> ...]"""
import json, sys
from pathlib import Path

idx = json.loads(Path("eval/fairtest/grading/index.json").read_text())
tot = {}
for run in sys.argv[1:]:
    d = json.loads((Path("runs/canary") / run / "causal_parents.json").read_text())
    for name, r, cond in idx:
        if r != run:
            continue
        keymap = {v: k for k, v in json.loads(Path(f"eval/fairtest/grading/{name}.grading.json").read_text())["claims"].items()}
        stemma = json.loads((Path("out/fairtest") / f"{run}-{'masked' if cond == 'masked' else 'plain'}" / "answer.stemma.json").read_text())["claims"]
        analyst = json.loads(Path(f"eval/fairtest/answers/{name}.answer.json").read_text())["claims"]
        for m in d["mentions"]:
            if m["status"] != "sufficient sources found":
                continue
            key = keymap[m["claim_id"]]
            picks = {"answer key": m["key_parent"],
                     f"Stemma ({cond})": next((e["parent"] for e in stemma.get(key, {}).get("edges", []) if e["child"] == m["child"]), None),
                     f"analyst ({cond})": next((e["parent"] for e in analyst.get(key, {}).get("edges", []) if e.get("child") == m["child"]), None)}
            st_edge = next((e for e in stemma.get(key, {}).get("edges", []) if e["child"] == m["child"]), None)
            if st_edge:
                top3 = [st_edge["parent"]] + list(st_edge.get("alternatives") or [])[:2]
                t3 = tot.setdefault(f"Stemma top 3 ({cond})", [0, 0, 0, 0, 0])
                t3[0] += 1
                tested = [x for x in top3 if x in m["candidates"]]
                if any(x in m["sufficient_parents"] for x in top3): t3[1] += 1
                elif tested: t3[2] += 1
                else: t3[3] += 1
            for who, p in picks.items():
                if who == "answer key" and cond != "masked":
                    continue  # count the key once per mention
                t = tot.setdefault(who, [0, 0, 0, 0, 0])
                t[0] += 1
                if p is None: t[4] += 1                       # no parent given
                elif p in m["sufficient_parents"]: t[1] += 1  # tested and sufficient
                elif p in m["candidates"]: t[2] += 1          # tested and not sufficient
                else: t[3] += 1                               # not shown in that turn: untestable by this harness
statuses = {}
for run in sys.argv[1:]:
    for m in json.loads((Path("runs/canary") / run / "causal_parents.json").read_text())["mentions"]:
        statuses[m["status"]] = statuses.get(m["status"], 0) + 1
print("sampled mentions by status:", statuses)
print("| who | mentions | sufficient | tested, not sufficient | untestable (earlier-round item) | no parent | sufficient share of tested |")
print("|---|---|---|---|---|---|---|")
for who, (n, ok, bad, unt, none) in tot.items():
    print(f"| {who} | {n} | {ok} | {bad} | {unt} | {none} | {ok / max(1, ok + bad):.0%} |")
