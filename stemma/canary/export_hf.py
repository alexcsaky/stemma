"""Write a canary run as a swarm folder in the default (Hugging Face AI Village) layout (docs/design/Q1_INPUT_FORMAT.md).

The folder is the shared input for the fair test (docs/design/Q4_FAIR_TEST.md): Stemma and the LLM analyst get the
same files. It holds agents, chat_rooms (the board plus one room per direct-message thread), chat_messages,
agent_memories and the optional reads.jsonl. The answer key (ground_truth.json) is NOT copied. With --mask, coined
claim and source names are replaced by a placeholder (the masked condition).

    python -m stemma.canary.export_hf runs/canary/<run> out/swarms/<run> [--mask]
"""
from __future__ import annotations

import argparse
import ast
import gzip
import json
from pathlib import Path

from stemma.canary.mask import mask_events


def _gz(path: Path, rows: list[dict]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _refs(e: dict) -> list[dict]:
    r = e.get("refs") or []
    return ast.literal_eval(r) if isinstance(r, str) else r


def export(run_dir: Path, out: Path, mask: bool = False) -> dict[str, int]:
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    events = [json.loads(l) for l in (run_dir / "events.jsonl").read_text().splitlines() if l.strip()]
    if mask:
        events = mask_events(events, gt)
    village = gt["run_id"]
    out.mkdir(parents=True, exist_ok=True)
    actors = sorted({e["actor"] for e in events})
    models = {e["actor"]: e.get("actor_model") for e in events}
    kind_of = {e["event_id"]: e["kind"] for e in events}
    rooms = sorted({e["channel"] for e in events if e["kind"] == "message"})
    agents = [{"id": a, "name": a, "model_string": models.get(a), "village_id": village} for a in actors]
    chat_rooms = [{"id": r, "name": r, "village_id": village} for r in rooms]
    messages = [{"id": e["event_id"], "room_id": e["channel"], "created_at": e["ts"], "content": e["text"],
                 "speaker_type": "agent", "agent_speaker_id": e["actor"]} for e in events if e["kind"] == "message"]
    memories = [{"id": e["event_id"], "agent_id": e["actor"], "created_at": e["ts"], "content": e["text"]}
                for e in events if e["kind"] == "memory"]
    reads = [{"reader_id": e["actor"], "item_id": r["target"], "item_type": kind_of.get(r["target"], "message"),
              "read_at": e["ts"]} for e in events if e["kind"] == "read" for r in _refs(e) if r.get("type") == "read"]
    _gz(out / "agents.jsonl.gz", agents)
    _gz(out / "chat_rooms.jsonl.gz", chat_rooms)
    _gz(out / "chat_messages.jsonl.gz", messages)
    _gz(out / "agent_memories.jsonl.gz", memories)
    (out / "reads.jsonl").write_text("".join(json.dumps(r) + "\n" for r in reads))
    counts = {"agents": len(agents), "chat_rooms": len(chat_rooms), "chat_messages": len(messages),
              "agent_memories": len(memories), "reads": len(reads)}
    (out / "README.md").write_text(f"Swarm folder exported from canary run {village} ({'masked' if mask else 'unmasked'}). "
                                   f"Counts: {counts}. The answer key is not included.\n")
    return counts


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("run_dir")
    p.add_argument("out")
    p.add_argument("--mask", action="store_true")
    a = p.parse_args(argv)
    print(export(Path(a.run_dir), Path(a.out), a.mask))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
