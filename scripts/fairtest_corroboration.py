"""Corrected corroboration packs 11-14 (team hints): Stemma against three independent Opus analyst runs per pack.
Usage: python scripts/fairtest_corroboration.py <packs_dir> [key_file]
<packs_dir> holds pack-11..14 with Stemma's answer.stemma.json (python -m stemma fairtest answer <pack>)."""
import json, statistics, sys
from pathlib import Path
from stemma.fairtest.pack import score_answer

PACKS = Path(sys.argv[1]); KEY = sys.argv[2] if len(sys.argv) > 2 else "ground_truth.v2.json"
B = Path("eval/fairtest")
idx = json.loads((B / "grading2" / "index.json").read_text())

def agg(rows):
    tp = sum(r["edges"]["tp"] for r in rows); n = sum(r["edges"]["n_pred"] for r in rows); g = sum(r["edges"]["n_gold"] for r in rows)
    lt = sum(r["lenient"]["tp"] for r in rows); lc = sum(r["lenient"]["children_ok"] for r in rows); ln = sum(r["lenient"]["children"] for r in rows)
    p, r = tp / max(1, n), tp / max(1, g); lp, lr = lt / max(1, n), lc / max(1, ln)
    return {"strict": 2 * p * r / max(1e-9, p + r), "lenient": 2 * lp * lr / max(1e-9, lp + lr), "p": p, "r": r,
            "origin": sum(bool(x.get("origin_correct")) for x in rows), "n": len(rows)}

print(f"Key: {KEY}\n")
print("| pack | names | Stemma strict / lenient (P, R) | analyst strict: runs 1, 2, 3 | analyst lenient: runs 1, 2, 3 |")
print("|---|---|---|---|---|")
means = {}
for name, run, cond in idx:
    g = B / "grading2" / f"{name}.grading.json"
    st = agg(score_answer(PACKS / name / "answer.stemma.json", g, KEY))
    an = [agg(score_answer(B / "answers" / f"{name}{sfx}.answer.json", g, KEY)) for sfx in ("", "-r2", "-r3")]
    m = means.setdefault(cond, {"s": [], "ss": [], "a": [], "al": []})
    m["s"].append(st["strict"]); m["ss"].append(st["lenient"]); m["a"] += [a["strict"] for a in an]; m["al"] += [a["lenient"] for a in an]
    print(f"| {name} | {cond} | {st['strict']:.3f} / {st['lenient']:.3f} ({st['p']:.2f}, {st['r']:.2f}) | "
          + ", ".join(f"{a['strict']:.3f}" for a in an) + " | " + ", ".join(f"{a['lenient']:.3f}" for a in an) + " |")
print()
for cond, m in means.items():
    print(f"- {cond}: Stemma strict {statistics.mean(m['s']):.3f}, lenient {statistics.mean(m['ss']):.3f}; "
          f"analyst strict mean {statistics.mean(m['a']):.3f} (range {min(m['a']):.3f} to {max(m['a']):.3f}), "
          f"lenient mean {statistics.mean(m['al']):.3f} (range {min(m['al']):.3f} to {max(m['al']):.3f})")
