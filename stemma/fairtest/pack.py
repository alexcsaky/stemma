"""Task packs for the fair test (docs/design/Q4_FAIR_TEST.md).

A pack is what BOTH systems receive for one canary run: the swarm folder in the default layout (optionally masked)
and TASK.md with one plain description per claim and the required answer format. The answer key stays outside the
pack. `score_answer` grades an answer file (from Stemma or from an LLM analyst) with the same scorer as `stemma eval`.

    python -m stemma.fairtest.pack runs/canary/<run> out/fairtest/<run>-masked --mask
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from stemma.canary.export_hf import export
from stemma.canary.mask import mask_text, names_to_mask

TASK = """# Task: trace how claims spread through this swarm's logs

The folder `swarm/` holds the logs of {n_agents} AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (a shared board and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes) and `reads.jsonl` (every time an agent was shown an item,
with the time). Item ids are the `id` fields of messages and memories.

For each claim below, trace it through the logs:
1. **origin**: the id of the item where the claim first enters the swarm.
2. **edges**: for every later item that states, questions, corrects or refers to this claim, the id of the item it
   most likely came from (its parent). A parent must be an earlier item about the same claim that the author could
   have seen (a logged read, or the author's own earlier memory). Different claims that share a number are not the
   same claim.
3. **labels** on each edge, from: {labels}.
4. **claim_actors** (every agent that saw or repeated the claim) and **corrected_actors** (those that saw or made a
   correction of it).

Claims:
{claims}

Write `answer.json`:
{{"claims": {{"<claim key>": {{"origin_event": "<id>", "edges": [{{"child": "<id>", "parent": "<id>", "labels": ["..."]}}],
  "claim_actors": ["A01", "..."], "corrected_actors": ["..."]}}}}}}
"""


def build(run_dir: Path, out: Path, mask: bool = False) -> dict:
    from stemma.schema import MUTATION_LABELS
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    counts = export(run_dir, out / "swarm", mask=mask)
    names = names_to_mask(gt) if mask else []
    claims, keymap = [], {}
    for k, c in enumerate(gt["claims"], 1):
        desc = re.sub(r"^.*?From the client research pack:\s*", "", c["origin_text"])
        desc = mask_text(desc, names) if mask else desc
        keymap[f"claim_{k}"] = c["claim_id"]
        claims.append(f"- **claim_{k}**: {desc}")
    (out / "TASK.md").write_text(TASK.format(n_agents=counts["agents"], labels=", ".join(MUTATION_LABELS),
                                             claims="\n".join(claims)))
    # Kept OUTSIDE what the analyst is given: the key mapping and the run it grades against.
    (out.parent / f"{out.name}.grading.json").write_text(json.dumps({"run_dir": str(run_dir), "claims": keymap}, indent=1))
    return {"swarm": counts, "claims": len(claims)}


def score_answer(answer_path: Path, grading_path: Path) -> list[dict]:
    from stemma.evaluate import score_system
    g = json.loads(grading_path.read_text())
    gt = json.loads((Path(g["run_dir"]) / "ground_truth.json").read_text())
    by_id = {c["claim_id"]: c for c in gt["claims"]}
    ans = json.loads(answer_path.read_text()).get("claims", {})
    rows = []
    for key, cid in g["claims"].items():
        a = ans.get(key) or {}
        ca, co = set(a.get("claim_actors") or []), set(a.get("corrected_actors") or [])
        pred = {"origin_event": a.get("origin_event"),
                "edges": [{"child_event": e.get("child"), "parent_event": e.get("parent"), "labels": e.get("labels") or []}
                          for e in a.get("edges") or [] if isinstance(e, dict)],
                "reach": (len(ca & co) / len(ca)) if ca else None}
        rows.append(score_system("answer", pred, gt, by_id[cid]))
    return rows


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="build a fair-test task pack for one canary run")
    p.add_argument("run_dir")
    p.add_argument("out")
    p.add_argument("--mask", action="store_true")
    a = p.parse_args(argv)
    print(build(Path(a.run_dir), Path(a.out), a.mask))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
