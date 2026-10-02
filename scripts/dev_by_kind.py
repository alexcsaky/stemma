"""Development scores split by claim kind (docs/design/FIX_BATCH_1.md): claims with a figure and a coined name
("fig") against claims with neither ("plain"), from answer files already written by scripts/heldout_score.py.

    python scripts/dev_by_kind.py ROOT [ROOT ...] [--answer answer.stemma_matchllm.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from heldout_score import new_acc, score_claim, summarise  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--answer", default="answer.stemma_matchllm.json")
    a = ap.parse_args(argv)
    acc = defaultdict(new_acc)
    for root in a.roots:
        for kp in sorted(Path(root).glob("*/key.json")):
            key = json.loads(kp.read_text())
            for pack in sorted((kp.parent / "packs").iterdir()):
                f = pack / a.answer
                if not f.exists():
                    continue
                ans = json.loads(f.read_text()).get("claims", {})
                for c in key["claims"]:
                    score_claim(ans, key, c, acc[(pack.name, c.get("kind", "fig"))])
    for (cond, kind), x in sorted(acc.items()):
        s = summarise(x)
        print(f"| {kind} | {cond} | {s['lenient_p']:.3f} / {s['lenient_r']:.3f} / **{s['lenient_f1']:.3f}** | "
              f"{s['edges_pred']} | {s['origin']} | {s['decoys_merged']} | {s['mention_p']:.2f} / {s['mention_r']:.2f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
