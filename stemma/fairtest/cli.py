"""`stemma fairtest ...`: the fair test from one command (docs/design/Q4_FAIR_TEST.md).

    stemma fairtest pack <run_dir> <out> [--mask]         task pack: swarm folder + TASK.md (answer key kept outside)
    stemma fairtest answer <pack> [--judge] [--expand]     Stemma's answer.json for a pack
    stemma fairtest score <answer.json> <grading.json> [--key ground_truth.v2.json]
    stemma fairtest causal <run_dir> [--n-mentions 15] [--samples 2]
"""
from __future__ import annotations

import json
from pathlib import Path


def fairtest_cmd(args) -> int:
    if args.action == "pack":
        from stemma.fairtest.pack import build
        print(build(Path(args.path), Path(args.out), mask=args.mask))
    elif args.action == "answer":
        from stemma.fairtest.answer import answer
        res = answer(Path(args.path), judge=args.judge, expand=args.expand)
        print({k: len(v["edges"]) for k, v in res["claims"].items()})
    elif args.action == "score":
        from stemma.fairtest.pack import score_answer
        rows = score_answer(Path(args.path), Path(args.grading), args.key)
        tp = sum(r["edges"]["tp"] for r in rows); n = sum(r["edges"]["n_pred"] for r in rows); g = sum(r["edges"]["n_gold"] for r in rows)
        lt = sum(r["lenient"]["tp"] for r in rows); lc = sum(r["lenient"]["children_ok"] for r in rows); ln = sum(r["lenient"]["children"] for r in rows)
        p, r = tp / max(1, n), tp / max(1, g); lp, lr = lt / max(1, n), lc / max(1, ln)
        print(json.dumps({"strict_f1": round(2 * p * r / max(1e-9, p + r), 3), "lenient_f1": round(2 * lp * lr / max(1e-9, lp + lr), 3),
                          "origin": f"{sum(bool(x.get('origin_correct')) for x in rows)}/{len(rows)}",
                          "decoys_merged": sum(x.get("false_merges") or 0 for x in rows)}))
    elif args.action == "causal":
        from stemma.fairtest.causal import measure
        d = measure(Path(args.path), args.n_mentions, args.samples)
        print({"n": d["n"], "calls": d["calls"]})
    return 0


def add_parser(sub) -> None:
    ft = sub.add_parser("fairtest", help="fair test against an LLM analyst: packs, answers, scoring, causal re-runs")
    ft.add_argument("action", choices=["pack", "answer", "score", "causal"])
    ft.add_argument("path", help="run dir (pack, causal), pack dir (answer) or answer.json (score)")
    ft.add_argument("out", nargs="?", help="pack: output folder")
    ft.add_argument("--mask", action="store_true")
    ft.add_argument("--judge", action="store_true")
    ft.add_argument("--expand", action="store_true")
    ft.add_argument("--grading", help="score: the pack's grading.json")
    ft.add_argument("--key", default="ground_truth.json", help="score: answer key file in the run folder")
    ft.add_argument("--n-mentions", type=int, default=15)
    ft.add_argument("--samples", type=int, default=2)
