"""Independent-source agreement before and after the 2 Oct 2026 change (docs/design/INDEPENDENT_SOURCES.md).

    python scripts/sources_report.py ROOT [ROOT ...] --work DIR [--match exact llm] [--md out.md]

Each ROOT is a folder in the layout scripts/heldout_score.py scores (`scripts/dev_packs.py` makes one). For every
root and matching mode the packs are answered twice, in copies under DIR:
- before: Stemma as on main at e00a53e (`STEMMA_ROOM_WRITERS=0`, no `independent_sources` in answers,
  `STEMMA_SOURCES=off`) and the scorer's earlier count (`--sources edges`);
- after: the defaults.
LLM matching is cached (cache/llm/), so the second answer of a pack makes no new calls. Development data only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = {"before": ({"STEMMA_ROOM_WRITERS": "0", "STEMMA_SOURCES": "off"}, ["--sources", "edges"]),
         "after": ({}, [])}


def run(root: Path, work: Path, match: str, mode: str, reuse: bool = False) -> dict:
    dst = work / f"{root.name}-{match}-{mode}"
    if reuse and (dst / "score.json").exists():
        return json.loads((dst / "score.json").read_text())
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(root, dst, ignore=shutil.ignore_patterns("answer*.json", "ledgers"))
    env, extra = MODES[mode]
    out = dst / "score.json"
    subprocess.run([sys.executable, str(HERE / "heldout_score.py"), str(dst), "--run", "--match", match, "--json", str(out),
                    *extra], check=True, env={**os.environ, **env}, stdout=subprocess.DEVNULL)
    return json.loads(out.read_text())


def cell(s: dict, b: str) -> str:
    x = s["src_by_origins"].get(b)
    return f"{x['agree']}/{x['n']} ({x['over']}, {x['under']})" if x else "-"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--work", required=True)
    ap.add_argument("--match", nargs="+", default=["exact"], choices=["exact", "llm"])
    ap.add_argument("--reuse", nargs="*", default=[], choices=list(MODES),
                    help="versions to read from an earlier run's score.json in --work instead of answering again")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    L = ["| data | matching | read log | version | 1 origin: agree / n (over, under) | 2 origins | 3 origins | "
         "lenient F1 | mention recall |", "|---|---|---|---|---|---|---|---|---|"]
    for r in map(Path, a.roots):
        for match in a.match:
            res = {mode: run(r, Path(a.work), match, mode, mode in a.reuse) for mode in MODES}
            for cond in ("reads", "noreads"):
                for mode in MODES:
                    s = res[mode][f"all/{cond}"]["summary"]
                    L.append(f"| {r.name} | {match} | {cond} | {mode} | {cell(s, '1')} | {cell(s, '2')} | {cell(s, '3+')} | "
                             f"{s['lenient_f1']:.3f} | {s['mention_r']:.2f} |")
    text = "\n".join(L)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
