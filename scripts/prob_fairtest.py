"""Does choosing the most probable parent change Stemma's fair-test scores? (docs/design/Q3_PROBABILITIES.md)

For every canary run and both conditions (names masked, visible): build the pack, answer it rules-only with
  rule         no probability model (STEMMA_PROB_WEIGHTS=off): the choice as before this change
  probability  the cross-validation fold's weights, fitted WITHOUT this run, and the most probable parent chosen
and score both against the rebuilt key (strict and lenient F1, origins, decoys merged) and, where causal re-run sets
exist, against those (chosen parent and top 3). Run scripts/fit_probabilities.py first (it writes the fold weights).

    python scripts/prob_fairtest.py
Writes eval/probabilities/fairtest.md and fairtest.json. Packs and answers go to out/fairtest/ (gitignored).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from stemma.fairtest.answer import answer  # noqa: E402
from stemma.fairtest.pack import build, score_answer  # noqa: E402

KEY = "ground_truth.v2.json"
FOLDS = ROOT / "eval" / "probabilities" / "folds"
RUNS = sorted(p.name for p in FOLDS.glob("*.json"))
MODES = {"rule": "off", "probability": None}


def f1(p: float, r: float) -> float:
    return 2 * p * r / max(1e-9, p + r)


def totals(rows: list[dict]) -> dict:
    tp = sum(r["edges"]["tp"] for r in rows); npred = sum(r["edges"]["n_pred"] for r in rows)
    ng = sum(r["edges"]["n_gold"] for r in rows)
    lt = sum(r["lenient"]["tp"] for r in rows); lc = sum(r["lenient"]["children_ok"] for r in rows)
    ln = sum(r["lenient"]["children"] for r in rows)
    return {"tp": tp, "n_pred": npred, "n_gold": ng, "lt": lt, "lc": lc, "ln": ln,
            "origin": sum(bool(r.get("origin_correct")) for r in rows), "claims": len(rows),
            "decoys": sum(r.get("false_merges") or 0 for r in rows), "decoy_n": sum(r.get("n_decoy_mentions") or 0 for r in rows)}


def summary(t: dict) -> dict:
    p, r = t["tp"] / max(1, t["n_pred"]), t["tp"] / max(1, t["n_gold"])
    lp, lr = t["lt"] / max(1, t["n_pred"]), t["lc"] / max(1, t["ln"])
    return {"edges": t["n_pred"], "strict_f1": round(f1(p, r), 3), "lenient_p": round(lp, 3), "lenient_r": round(lr, 3),
            "lenient_f1": round(f1(lp, lr), 3), "origin": f"{t['origin']}/{t['claims']}", "decoys": f"{t['decoys']}/{t['decoy_n']}"}


def causal(run: str, ans: dict, grading: dict) -> list[int]:
    """[mentions, choice sufficient, choice tested not sufficient, top 3 has a sufficient source, top-3 testable]"""
    f = ROOT / "runs" / "canary" / run / "causal_parents.json"
    out = [0, 0, 0, 0, 0]
    if not f.exists():
        return out
    keymap = {v: k for k, v in grading["claims"].items()}
    for m in json.loads(f.read_text())["mentions"]:
        if m["status"] != "sufficient sources found":
            continue
        out[0] += 1
        e = next((e for e in ans["claims"].get(keymap[m["claim_id"]], {}).get("edges", []) if e["child"] == m["child"]), None)
        if not e:
            continue
        if e["parent"] in m["sufficient_parents"]:
            out[1] += 1
        elif e["parent"] in m["candidates"]:
            out[2] += 1
        top3 = [e["parent"]] + list(e.get("alternatives") or [])[:2]
        if any(x in m["candidates"] for x in top3):
            out[4] += 1
            out[3] += any(x in m["sufficient_parents"] for x in top3)
    return out


def changed(a: dict, b: dict) -> tuple[int, int]:
    """(edges whose parent differs, edges compared) between two answers to one pack."""
    n = d = 0
    for k, c in a["claims"].items():
        pb = {e["child"]: e["parent"] for e in b["claims"].get(k, {}).get("edges", [])}
        for e in c["edges"]:
            if e["child"] in pb:
                n += 1
                d += pb[e["child"]] != e["parent"]
    return d, n


def main() -> int:
    root = ROOT / "out" / "fairtest"
    root.mkdir(parents=True, exist_ok=True)
    res: dict = {"key": KEY, "runs": {}, "totals": {}}
    agg: dict = {}
    for fold in RUNS:
        run = fold[:-5]
        rd = ROOT / "runs" / "canary" / run
        for mask in (True, False):
            cond = "masked" if mask else "visible"
            pack = root / f"{run}-{'masked' if mask else 'plain'}"
            build(rd, pack, mask=mask)
            grading = json.loads((root / f"{pack.name}.grading.json").read_text())
            answers = {}
            for mode, w in MODES.items():
                os.environ["STEMMA_PROB_WEIGHTS"] = w or str(FOLDS / fold)
                answers[mode] = answer(pack)
                (pack / f"answer.stemma.{mode}.json").write_text(json.dumps(answers[mode], indent=1))
                rows = score_answer(pack / f"answer.stemma.{mode}.json", root / f"{pack.name}.grading.json", KEY)
                t = totals(rows)
                c = causal(run, answers[mode], grading)
                res["runs"].setdefault(run, {}).setdefault(cond, {})[mode] = {**summary(t), "causal": c}
                a = agg.setdefault((cond, mode), {"t": None, "c": [0] * 5})
                a["t"] = t if a["t"] is None else {k: a["t"][k] + t[k] for k in t}
                a["c"] = [x + y for x, y in zip(a["c"], c)]
            d, n = changed(answers["rule"], answers["probability"])
            res["runs"][run][cond]["changed_parents"] = [d, n]
            agg.setdefault((cond, "changed"), [0, 0])
            agg[(cond, "changed")] = [agg[(cond, "changed")][0] + d, agg[(cond, "changed")][1] + n]
            print(run, cond, res["runs"][run][cond], file=sys.stderr)
    os.environ.pop("STEMMA_PROB_WEIGHTS", None)
    lines = ["# Choosing the most probable parent: fair-test scores before and after", "",
             f"Rebuilt key ({KEY}); rules-only answers; every run scored with probability weights fitted without it "
             "(cross-validation folds). Generated by `scripts/prob_fairtest.py`.", "",
             "| names | choice | edges | strict F1 | lenient P | lenient R | lenient F1 | origin | decoys merged | "
             "causal: choice sufficient / tested | causal: top 3 has a sufficient source / testable | parents changed |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for cond in ("masked", "visible"):
        for mode in MODES:
            a = agg[(cond, mode)]
            s = summary(a["t"])
            c = a["c"]
            ch = agg[(cond, "changed")]
            res["totals"][f"{cond} / {mode}"] = {**s, "causal": c}
            lines.append(f"| {cond} | {mode} | {s['edges']} | {s['strict_f1']} | {s['lenient_p']} | {s['lenient_r']} | "
                         f"{s['lenient_f1']} | {s['origin']} | {s['decoys']} | {c[1]} / {c[1] + c[2]} | {c[3]} / {c[4]} | "
                         f"{'' if mode == 'rule' else f'{ch[0]} of {ch[1]}'} |")
    lines += ["", "## Per run", "", "| run | names | choice | strict F1 | lenient F1 | origin | decoys | parents changed |",
              "|---|---|---|---|---|---|---|---|"]
    for run, conds in res["runs"].items():
        for cond, x in conds.items():
            for mode in MODES:
                s = x[mode]
                lines.append(f"| {run} | {cond} | {mode} | {s['strict_f1']} | {s['lenient_f1']} | {s['origin']} | {s['decoys']} | "
                             f"{'' if mode == 'rule' else '{} of {}'.format(*x['changed_parents'])} |")
    out = ROOT / "eval" / "probabilities"
    (out / "fairtest.json").write_text(json.dumps(res, indent=1) + "\n")
    (out / "fairtest.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
