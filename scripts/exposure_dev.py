"""Exposure without a read log, on development data only (docs/design/EXPOSURE_NO_READS.md).

Builds a fair-test pack for each real canary run (names visible) twice: as exported, and with reads.jsonl removed,
so exposure must be inferred. Stemma answers each pack (rules only, fairtest.answer defaults) and the answers are
scored against the run's key: strict and lenient parent precision and recall, decoy mentions merged into the true
lineage, origins and correction reach error. The read log of the run is always used for the lenient key, so the
no-reads condition is scored against what the agents were actually shown.

    python scripts/exposure_dev.py [--key ground_truth.v2.json] [--runs default-12a-s1,...] [--md out.md] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stemma.fairtest.answer import answer  # noqa: E402
from stemma.fairtest.pack import build, score_answer  # noqa: E402


def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if p + r else 0.0


def score(rows: list[dict]) -> dict:
    tp = sum(r["edges"]["tp"] for r in rows)
    npred = sum(r["edges"]["n_pred"] for r in rows)
    ng = sum(r["edges"]["n_gold"] for r in rows)
    lt = sum(r["lenient"]["tp"] for r in rows)
    lc = sum(r["lenient"]["children_ok"] for r in rows)
    ln = sum(r["lenient"]["children"] for r in rows)
    reach = [r["reach_error"] for r in rows if r.get("reach_error") is not None]
    sp, sr, lp, lr = tp / max(1, npred), tp / max(1, ng), lt / max(1, npred), lc / max(1, ln)
    return {"strict_p": sp, "strict_r": sr, "strict_f1": _f1(sp, sr), "lenient_p": lp, "lenient_r": lr,
            "lenient_f1": _f1(lp, lr), "edges_pred": npred, "edges_gold": ng,
            "origin": sum(bool(r.get("origin_correct")) for r in rows), "claims": len(rows),
            "decoys_merged": sum(r.get("false_merges") or 0 for r in rows),
            "decoys": sum(r.get("n_decoy_mentions") or 0 for r in rows),
            "reach_err": sum(reach) / len(reach) if reach else None, "reach_n": len(reach)}


def line(name: str, cond: str, s: dict) -> str:
    re_ = "n/a" if s["reach_err"] is None else f"{s['reach_err']:.2f}"
    return (f"| {name} | {cond} | {s['strict_p']:.3f} / {s['strict_r']:.3f} / {s['strict_f1']:.3f} | "
            f"{s['lenient_p']:.3f} / {s['lenient_r']:.3f} / **{s['lenient_f1']:.3f}** | {s['edges_pred']} | "
            f"{s['origin']}/{s['claims']} | {s['decoys_merged']}/{s['decoys']} | {re_} |")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--key", default="ground_truth.v2.json")
    ap.add_argument("--runs", default="", help="comma-separated run name prefixes (default: every real canary run)")
    ap.add_argument("--root", default="runs/canary")
    ap.add_argument("--out", default="out/exposure_dev")
    ap.add_argument("--conditions", default="no,yes")
    ap.add_argument("--md")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    runs = [d for d in sorted(Path(a.root).glob("*/")) if (d / "events.jsonl").exists() and "-dry-" not in d.name]
    if a.runs:
        runs = [d for d in runs if any(d.name.startswith(p) for p in a.runs.split(","))]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    conds = a.conditions.split(",")
    allrows: dict[str, list] = {c: [] for c in conds}
    L = ["| run | read log | strict P / R / F1 | lenient P / R / F1 | edges | origin | decoys merged | reach error |",
         "|---|---|---|---|---|---|---|---|"]
    res = {}
    for rd in runs:
        for cond in conds:
            pack = out / f"{rd.name}-{'reads' if cond == 'yes' else 'noreads'}"
            if pack.exists():
                shutil.rmtree(pack)
            build(rd, pack, mask=False)
            if cond == "no":
                (pack / "swarm" / "reads.jsonl").unlink()
            answer(pack)
            key = a.key if (rd / a.key).exists() else "ground_truth.json"  # new development runs have no rebuilt key
            rows = score_answer(pack / "answer.stemma.json", out / f"{pack.name}.grading.json", key)
            allrows[cond] += rows
            s = score(rows)
            res[f"{rd.name}/{cond}"] = s
            L.append(line(rd.name, cond, s))
            print(L[-1], flush=True)
    for cond in conds:
        s = score(allrows[cond])
        res[f"all/{cond}"] = s
        L.append(line("**all**", cond, s))
    text = "\n".join(L)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
