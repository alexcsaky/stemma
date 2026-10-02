"""Fair-test packs from development runs, in the layout scripts/heldout_score.py scores (docs/design/FIX_BATCH_1.md).

    python scripts/dev_packs.py RUN_DIR [RUN_DIR ...] [--out out/devscore]
    python scripts/heldout_score.py out/devscore --run [--match llm]

For each run: <out>/<run>/key.json and <out>/<run>/packs/{reads,noreads}/ (swarm folder plus TASK.md, names visible;
the noreads pack has reads.jsonl removed). Runs from `stemma canary run --config dev:...` carry key.json already; other
canary runs (paraphrase, default, pharmacy) get one converted from ground_truth.json: lenient parents from the read
log and own notes (fairtest.pack.acceptable_parents), stance "refers" for planted references and "asserts" otherwise,
one origin per claim unless the run planted more; independent-source counts are the distinct planted origins reachable
through acceptable parents, transitively (devcorr.source_counts). Development data only; never point this at a held-out set.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stemma.canary.devcorr import source_counts  # noqa: E402
from stemma.canary.devswarm import key_groups  # noqa: E402
from stemma.fairtest.pack import acceptable_parents, build  # noqa: E402
from stemma.schema import read_jsonl  # noqa: E402


def convert_key(run_dir: Path, key_file: str = "ground_truth.json") -> dict:
    gt = json.loads((run_dir / key_file).read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    ck = {c["claim_id"]: f"claim_{k}" for k, c in enumerate(gt["claims"], 1)}
    ok = {cid: acceptable_parents(gt, events, cid) for cid in ck}
    origins = {c["claim_id"]: set(c.get("origin_events") or [c["origin_event"]]) for c in gt["claims"]}
    order = {e["event_id"]: i for i, e in enumerate(events)}
    n_src = source_counts(sorted(({**m, "acceptable_parents": sorted(ok[m["claim_id"]].get(m["event_id"], set()))}
                                  for m in gt["mentions"]), key=lambda m: order[m["event_id"]]), origins)
    mentions = []
    for m in gt["mentions"]:
        mentions.append({"event_id": m["event_id"], "actor": m["actor"], "ts": m["ts"], "kind": m.get("kind"),
                         "is_decoy": m["is_decoy"], "is_correction": m.get("is_correction", False),
                         "stance": m.get("stance") or ("refers" if m.get("planted_ref") else "asserts"),
                         "acceptable_parents": sorted(ok[m["claim_id"]].get(m["event_id"], set())),
                         "planted_labels": m.get("planted_labels") or [], "role": m.get("role"),
                         "claim_key": ck[m["claim_id"]],
                         "independent_sources": n_src[(m["claim_id"], m["event_id"])]})
    reach = {ck[cid]: {"has_correction": r.get("has_correction", True), "reach": r.get("reach")}
             for cid, r in (gt.get("correction_reach") or {}).items() if cid in ck}
    return {"run_id": gt["run_id"],
            "claims": [{"claim_key": ck[c["claim_id"]], "claim_id": c["claim_id"],
                        "origin_events": c.get("origin_events") or [c["origin_event"]]} for c in gt["claims"]],
            "mentions": mentions,
            "edges": [{"child_event": e["child_event"], "parent_event": e["parent_event"],
                       "claim_key": ck[e["claim_id"]], "is_decoy": e.get("is_decoy", False),
                       "labels": e.get("labels") or [], "basis": e.get("basis") or "key"} for e in gt["edges"]],
            "reach": reach, "groups": key_groups(gt["mentions"], ck)}


def make(run_dir: Path, out: Path, key_file: str = "ground_truth.json") -> None:
    dest = out / run_dir.name
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "packs").mkdir(parents=True)
    key = json.loads((run_dir / "key.json").read_text()) if (run_dir / "key.json").exists() else convert_key(run_dir, key_file)
    (dest / "key.json").write_text(json.dumps(key, indent=1))
    for cond in ("reads", "noreads"):
        tmp = Path(tempfile.mkdtemp(prefix="devpack_"))
        build(run_dir, tmp / cond, mask=False)
        if cond == "noreads":
            (tmp / cond / "swarm" / "reads.jsonl").unlink()
        shutil.move(str(tmp / cond), str(dest / "packs" / cond))
        shutil.rmtree(tmp)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default="out/devscore")
    ap.add_argument("--key-file", default="ground_truth.json",
                    help="canary runs without key.json: the key to convert (ground_truth.v2.json: the rebuilt key)")
    a = ap.parse_args(argv)
    for r in a.runs:
        make(Path(r), Path(a.out), a.key_file)
        print("packed", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
