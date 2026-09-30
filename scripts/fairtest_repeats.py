"""Analyst repeat runs (3 per standard pack) against Stemma: per-run scores, mean and range.
Usage: python scripts/fairtest_repeats.py [key_file]"""
import json, statistics, sys
from pathlib import Path
from stemma.fairtest.pack import score_answer

KEY = sys.argv[1] if len(sys.argv) > 1 else "ground_truth.v2.json"
B = Path("eval/fairtest")
idx = json.loads((B / "grading" / "index.json").read_text())

def agg(rows):
    tp = sum(r["edges"]["tp"] for r in rows); n = sum(r["edges"]["n_pred"] for r in rows); g = sum(r["edges"]["n_gold"] for r in rows)
    lt = sum(r["lenient"]["tp"] for r in rows); lc = sum(r["lenient"]["children_ok"] for r in rows); ln = sum(r["lenient"]["children"] for r in rows)
    p, r = tp / max(1, n), tp / max(1, g); lp, lr = lt / max(1, n), lc / max(1, ln)
    return (2 * p * r / max(1e-9, p + r), 2 * lp * lr / max(1e-9, lp + lr),
            sum(bool(x.get("origin_correct")) for x in rows), sum(x.get("false_merges") or 0 for x in rows))

by_cond = {}
for name, run, cond in idx:
    if not run.startswith("default"):
        continue
    g = B / "grading" / f"{name}.grading.json"
    st = agg(score_answer(Path("out/fairtest") / f"{run}-{'masked' if cond == 'masked' else 'plain'}" / "answer.stemma.json", g, KEY))
    runs = [agg(score_answer(B / "answers" / f"{name}{sfx}.answer.json", g, KEY)) for sfx in ("", "-r2", "-r3")]
    by_cond.setdefault(cond, []).append((run, st, runs))

print(f"Key: {KEY}; standard runs s1-s3; analyst = 3 independent Opus runs per pack\n")
print("| names | pack run | Stemma strict / lenient | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |")
print("|---|---|---|---|---|")
for cond, items in by_cond.items():
    for run, st, runs in items:
        print(f"| {cond} | {run[12:14]} | {st[0]:.3f} / {st[1]:.3f} | " + ", ".join(f"{x[0]:.3f}" for x in runs) + " | " + ", ".join(f"{x[1]:.3f}" for x in runs) + " |")
print("\n| names | system | strict F1 mean (range) | lenient F1 mean (range) | origins | decoys merged (mean per run) |")
print("|---|---|---|---|---|---|")
for cond, items in by_cond.items():
    s_strict = [st[0] for _, st, _ in items]; s_len = [st[1] for _, st, _ in items]
    # analyst: mean over the 3 runs of each pack, then over packs; range = min and max of the per-run averages across packs
    per_run = [[runs[k] for _, _, runs in items] for k in range(3)]
    a_strict = [statistics.mean(r[0] for r in rs) for rs in per_run]; a_len = [statistics.mean(r[1] for r in rs) for rs in per_run]
    a_orig = [sum(r[2] for r in rs) for rs in per_run]; a_dec = [sum(r[3] for r in rs) for rs in per_run]
    print(f"| {cond} | Stemma | {statistics.mean(s_strict):.3f} | {statistics.mean(s_len):.3f} | {sum(st[2] for _, st, _ in items)}/12 | {sum(st[3] for _, st, _ in items)}/32 |")
    print(f"| {cond} | analyst (3 runs) | {statistics.mean(a_strict):.3f} ({min(a_strict):.3f} to {max(a_strict):.3f}) | "
          f"{statistics.mean(a_len):.3f} ({min(a_len):.3f} to {max(a_len):.3f}) | {', '.join(f'{o}/12' for o in a_orig)} | {statistics.mean(a_dec):.1f}/32 |")
