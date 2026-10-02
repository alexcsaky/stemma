"""Trace-all grouping on development packs, scored as held-out v2 scores it (docs/design/TRACE_ALL_GROUPING.md).

    python scripts/traceall_grouping_eval.py RUN_DIR [RUN_DIR ...] --tag base [--out out/devscore_grouping]
        [--cond reads] [--md eval/traceall_grouping/base.md] [--json ...]

For each run: packs it (scripts/dev_packs.py, once), runs `stemma trace-all` on each pack's swarm folder into
<pack>/traceall_<tag>/, converts the output (`heldout_score.py --convert-traceall`) to <pack>/answer.traceall.<tag>.json
and scores every pack with `heldout_score.py --traceall`. Grouping settings come from the environment (STEMMA_TRACEALL_*),
so a variant is a tag plus its variables. Development data only; never point this at a held-out set.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import dev_packs  # noqa: E402
import heldout_score as hs  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", default="out/devscore_grouping")
    ap.add_argument("--cond", default="reads,noreads", help="pack conditions to trace (comma separated)")
    ap.add_argument("--workers", default="6")
    ap.add_argument("--md")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    out = Path(a.out)
    conds = a.cond.split(",")
    stats = {}
    for r in a.runs:
        run = Path(r)
        dest = out / run.name
        if not (dest / "key.json").exists():
            dev_packs.make(run, out)
        # keys are rebuilt each time from the run (cheap), so a key fix reaches every score
        key = json.loads((run / "key.json").read_text()) if (run / "key.json").exists() else dev_packs.convert_key(run)
        (dest / "key.json").write_text(json.dumps(key, indent=1))
        for cond in conds:
            pack = dest / "packs" / cond
            to = pack / f"traceall_{a.tag}"
            t0 = time.time()
            parquet = pack / "events.parquet"
            if not parquet.exists():  # the pack is ingested through the AI Village adapter, as held-out v2 was
                from types import SimpleNamespace
                from stemma.adapters import aivillage
                from stemma.fairtest.answer import _village
                aivillage.ingest(SimpleNamespace(source=str(pack / "swarm"), village=_village(pack / "swarm"),
                                                 start="1900-01-01", end="2999-12-31", out=str(parquet), no_cache=True))
            subprocess.run([sys.executable, "-m", "stemma", "trace-all", str(parquet), "--out", str(to),
                            "--workers", a.workers], check=True, cwd=ROOT, env=os.environ.copy(),
                           stdout=subprocess.DEVNULL)
            ans = hs.traceall_from_stemma(to)
            (pack / f"answer.traceall.{a.tag}.json").write_text(json.dumps(ans, indent=1))
            meta = json.loads((to / "claims.jsonl").read_text().splitlines()[0])
            stats[f"{run.name}/{cond}"] = {"seconds": round(time.time() - t0, 1),
                                           **{k: meta.get(k) for k in ("llm", "counts", "seconds") if k in meta}}
            print(f"traced {run.name}/{cond} in {time.time() - t0:.0f}s", flush=True)
    # score only the packs traced here
    tmp = out / f"_score_{a.tag}"
    if tmp.exists():
        import shutil
        shutil.rmtree(tmp)
    for r in a.runs:
        src = out / Path(r).name
        (tmp / src.name / "packs").mkdir(parents=True)
        (tmp / src.name / "key.json").symlink_to((src / "key.json").resolve())
        for cond in conds:
            (tmp / src.name / "packs" / cond).symlink_to((src / "packs" / cond).resolve())
    ns = argparse.Namespace(answer=f"answer.traceall.{a.tag}.json", md=a.md, json=a.json)
    hs.traceall_main(ns, tmp)
    if a.json:
        res = json.loads(Path(a.json).read_text())
        res["_runs"] = stats
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
