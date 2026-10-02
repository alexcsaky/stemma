"""`stemma convert`: turn one flat JSON Lines log into a swarm folder in the default layout
(docs/design/Q1_INPUT_FORMAT.md, "Later: a mapping file").

The mapping file (YAML) names the fields of the input rows; only `id`, `time`, `sender` and `text` are required:

    id: event_id            # unique row id (`_row`: the row number)
    time: ts                # ISO 8601 or epoch milliseconds (`_row`: one second per row from 2000-01-01, order only)
    sender: actor
    text: text
    channel: channel        # optional; default "general"
    model: actor_model      # optional
    kind: kind              # optional field telling rows apart
    kinds:                  # optional: which values of `kind` are messages, memories and reads
      message: [message]
      memory: [memory]
      read: [read]
    read_target: refs[0].target   # for read rows: the id of the item read (dotted path, [n] for list items)
    reply_to: parent_id     # optional: id of the message this one replies to (written as reply_to_id)
    swarm: my-swarm         # village id to write
    confirmed: true         # `stemma map` writes false until a person confirms the mapping; false stops convert

    python -m stemma convert log.jsonl stemma-map.yaml out/swarm
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

import yaml

from stemma.schema import iso


ROW_BASE_MS = 946684800000  # 2000-01-01T00:00:00Z: `time: _row` gives one second per row from here


def _get(row: dict, path: str | None):
    if not path:
        return None
    cur = row
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            i = int(part[1:-1])
            cur = cur[i] if isinstance(cur, list) and len(cur) > i else None
        else:
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is None:
            return None
    return cur


def _gz(path: Path, rows: list[dict]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def convert(log: Path, mapping: dict, out: Path) -> dict[str, int]:
    rows = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    default_kinds = {"message": ["message"], "memory": ["memory"], "read": ["read"]}
    kinds = {k: set(v) for k, v in (mapping.get("kinds") or default_kinds).items()}
    swarm = str(mapping.get("swarm") or log.stem)

    def kind_of(r: dict) -> str:
        if not mapping.get("kind"):
            return "message"
        v = _get(r, mapping["kind"])
        return next((k for k, vals in kinds.items() if v in vals), "skip")

    messages, memories, reads, senders, models, rooms = [], [], [], set(), {}, set()
    skipped_no_time = 0
    for n, r in enumerate(rows):
        k = kind_of(r)
        if k == "skip":
            continue
        rid = str(n) if mapping["id"] == "_row" else str(_get(r, mapping["id"]))
        t = ROW_BASE_MS + 1000 * n if mapping["time"] == "_row" else _get(r, mapping["time"])
        if t is None:
            skipped_no_time += 1
            continue
        ts, who = iso(t), str(_get(r, mapping["sender"]))
        senders.add(who)
        if mapping.get("model") and _get(r, mapping["model"]):
            models[who] = _get(r, mapping["model"])
        if k == "read":
            target = _get(r, mapping.get("read_target"))
            if target:
                reads.append({"reader_id": who, "item_id": str(target), "item_type": "message", "read_at": ts})
            continue
        text = _get(r, mapping["text"]) or ""
        if k == "memory":
            memories.append({"id": rid, "agent_id": who, "created_at": ts, "content": text})
            continue
        room = str(_get(r, mapping.get("channel")) or "general")
        rooms.add(room)
        msg = {"id": rid, "room_id": room, "created_at": ts, "content": text,
               "speaker_type": "agent", "agent_speaker_id": who}
        reply = _get(r, mapping.get("reply_to"))
        if reply not in (None, ""):
            msg["reply_to_id"] = str(reply)
        messages.append(msg)
    if skipped_no_time:
        print(f"warning: {skipped_no_time} rows have no time and were skipped")
    if rows and not (messages or memories or reads):
        print(f"warning: all {len(rows)} rows were skipped; check the mapping's `kind` and `kinds`")
    out.mkdir(parents=True, exist_ok=True)
    _gz(out / "agents.jsonl.gz", [{"id": a, "name": a, "model_string": models.get(a), "village_id": swarm} for a in sorted(senders)])
    _gz(out / "chat_rooms.jsonl.gz", [{"id": r, "name": r, "village_id": swarm} for r in sorted(rooms)])
    _gz(out / "chat_messages.jsonl.gz", messages)
    if memories:
        _gz(out / "agent_memories.jsonl.gz", memories)
    if reads:
        (out / "reads.jsonl").write_text("".join(json.dumps(r) + "\n" for r in reads))
    return {"agents": len(senders), "chat_rooms": len(rooms), "chat_messages": len(messages),
            "agent_memories": len(memories), "reads": len(reads)}


def convert_cmd(args) -> int:
    mapping = yaml.safe_load(Path(args.mapping).read_text())
    if mapping.get("confirmed") is False:
        print(f"{args.mapping} is an unconfirmed draft (confirmed: false). Check every field against your log, "
              "then set confirmed: true.")
        return 1
    from stemma import progress

    progress.stage("converting", f"{args.log} with {args.mapping}")
    counts = convert(Path(args.log), mapping, Path(args.out))
    progress.result(counts=counts, out=str(args.out))
    print(counts)
    return 0
