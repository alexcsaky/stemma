"""Per-label agreement between Stemma's mutation labels and the canary answer key, on the fair-test packs
(Stemma's own seeds). Two views: all key labels (mostly produced by the canary's own labelling rules), and
planted labels only (variants and corrections the swarm planted: true by construction).
Usage: python scripts/label_eval.py [key_file] [masked|plain] [--same-parent]"""
import json, sys
from collections import Counter
from pathlib import Path

KEY = sys.argv[1] if len(sys.argv) > 1 else "ground_truth.json"
COND = sys.argv[2] if len(sys.argv) > 2 else "plain"
SAME = "--same-parent" in sys.argv  # only edges where Stemma chose the key's parent: labelling alone, not parent choice
idx = json.loads(Path("eval/fairtest/grading/index.json").read_text())
tp, fp, fn = Counter(), Counter(), Counter()
ptp, pfn = Counter(), Counter()
for name, run, cond in idx:
    if not run.startswith("default") or (cond == "masked") != (COND == "masked"):
        continue
    g = json.loads(Path(f"eval/fairtest/grading/{name}.grading.json").read_text())
    gt = json.loads((Path(g["run_dir"]) / KEY).read_text())
    ans = json.loads((Path("out/fairtest") / f"{run}-{COND}" / "answer.stemma.json").read_text())["claims"]
    planted = {(m["event_id"], m["claim_id"]) for m in gt["mentions"] if m.get("label_source") == "planted"}
    for key, cid in g["claims"].items():
        gold = {e["child_event"]: set(e["labels"]) for e in gt["edges"] if e["claim_id"] == cid and not e["is_decoy"]}
        gpar = {e["child_event"]: e["parent_event"] for e in gt["edges"] if e["claim_id"] == cid}
        pred = {e["child"]: set(e.get("labels") or []) for e in ans.get(key, {}).get("edges", [])
                if not SAME or gpar.get(e["child"]) == e["parent"]}
        for child in set(gold) & set(pred):
            g_, p_ = gold[child], pred[child]
            for l in g_ & p_: tp[l] += 1
            for l in p_ - g_: fp[l] += 1
            for l in g_ - p_: fn[l] += 1
            if (child, cid) in planted:
                for l in g_:
                    (ptp if l in p_ else pfn)[l] += 1
labels = sorted(set(tp) | set(fp) | set(fn), key=lambda l: -(tp[l] + fn[l]))
print(f"Key {KEY}, {COND} packs, edges whose child both found{' and whose parent agrees' if SAME else ''}\n")
print("| label | key count | Stemma count | precision | recall | planted: found / total |")
print("|---|---|---|---|---|---|")
for l in labels:
    n_k, n_s = tp[l] + fn[l], tp[l] + fp[l]
    print(f"| {l} | {n_k} | {n_s} | {tp[l] / max(1, n_s):.2f} | {tp[l] / max(1, n_k):.2f} | {ptp[l]} / {ptp[l] + pfn[l]} |")
T, F, N = sum(tp.values()), sum(fp.values()), sum(fn.values())
print(f"\nmicro precision {T / max(1, T + F):.2f}, recall {T / max(1, T + N):.2f}")
