"""Score the blind LLM analysts and Stemma on the same fair-test packs (docs/design/Q4_FAIR_TEST.md).
Usage: python scripts/fairtest_compare.py <fairtest dir with grading/ and answers/> [key_file]"""
import json, sys
from pathlib import Path
from stemma.fairtest.pack import score_answer

B = Path(sys.argv[1]); KEY = sys.argv[2] if len(sys.argv) > 2 else "ground_truth.json"
ONLY = sys.argv[3] if len(sys.argv) > 3 else ""  # e.g. "default" to skip the corroboration runs
index = json.loads((B / "grading" / "index.json").read_text())
agg = {}
rows_out = []
for name, run, cond in index:
    if ONLY and not run.startswith(ONLY):
        continue
    g = B / "grading" / f"{name}.grading.json"
    if not (Path(json.loads(g.read_text())["run_dir"]) / KEY).exists():
        continue
    stemma_ans = Path("out/fairtest") / f"{run}-{'masked' if cond == 'masked' else 'plain'}" / "answer.stemma.json"
    for system, ans in (("LLM analyst (Opus)", B / "answers" / f"{name}.answer.json"), ("Stemma (rules only)", stemma_ans)):
        rows = score_answer(ans, g, KEY)
        v = [sum(r["edges"]["tp"] for r in rows), sum(r["edges"]["n_pred"] for r in rows), sum(r["edges"]["n_gold"] for r in rows),
             sum(r["lenient"]["tp"] for r in rows), sum(r["lenient"]["children_ok"] for r in rows), sum(r["lenient"]["children"] for r in rows),
             sum(bool(r.get("origin_correct")) for r in rows), len(rows), sum(r.get("false_merges") or 0 for r in rows), sum(r.get("n_decoy_mentions") or 0 for r in rows)]
        a = agg.setdefault((cond, system), [0] * 10)
        for i, x in enumerate(v): a[i] += x
def f1(tp, n, g):
    p = tp / max(1, n); r = tp / max(1, g); return p, r, 2 * p * r / max(1e-9, p + r)
lines = [f"Key: {KEY}" + (f"; runs: {ONLY}*" if ONLY else "; runs: all"), "", "| names | system | edge P | edge R | strict F1 | lenient F1 | origin | decoys merged |", "|---|---|---|---|---|---|---|---|"]
for (cond, system), (tp, n, g, lt, lc, ln, o, k, dm, dn) in sorted(agg.items()):
    p, r, f = f1(tp, n, g); lp = lt / max(1, n); lr = lc / max(1, ln); lf = 2 * lp * lr / max(1e-9, lp + lr)
    lines.append(f"| {cond} | {system} | {p:.3f} | {r:.3f} | **{f:.3f}** | **{lf:.3f}** | {o}/{k} | {dm}/{dn} |")
print("\n".join(lines))
