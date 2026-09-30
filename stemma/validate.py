"""`stemma validate <folder>`: check a swarm folder against the default input format.

The default format is the layout of the Hugging Face AI Village release (docs/design/Q1_INPUT_FORMAT.md),
plus two optional extras: `reads.jsonl` and a `reply_to_id` field on chat messages. The check reads only
the first rows of each file, prints what is present and missing, and says what each gap costs.
"""
from __future__ import annotations

import gzip
import json
from itertools import islice
from pathlib import Path

REQUIRED = {
    "agents": ["id", "name", "village_id"],
    "chat_rooms": ["id", "name", "village_id"],
    "chat_messages": ["id", "room_id", "created_at", "content", "speaker_type"],
}
OPTIONAL = {
    "agent_memories": (["id", "agent_id", "created_at", "content"],
                       "no memories: beliefs are inferred from chat only, and 'who believed what, when' is weaker"),
    "events": (["id", "created_at", "data"], "no events: tool calls and computer sessions are not visible, so claims of checking cannot be verified"),
    "reads": (["reader_id", "item_id", "read_at"], "no reads: parent links rest on timing and shared channels (grade C at best), never on a logged read"),
}
SAMPLE = 200


def _find(folder: Path, name: str) -> Path | None:
    for suffix in (".jsonl.gz", ".jsonl"):
        p = folder / f"{name}{suffix}"
        if p.exists():
            return p
    return None


def _rows(path: Path, n: int = SAMPLE) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(ln) for ln in islice((ln for ln in f if ln.strip()), n)]


def check(folder: Path) -> dict:
    """Return {"ok": bool, "lines": [str], "villages": [str]} for a swarm folder."""
    lines: list[str] = []
    ok = True
    villages: set[str] = set()
    for name, fields in REQUIRED.items():
        p = _find(folder, name)
        if p is None:
            ok = False
            lines.append(f"FAIL  {name}: missing (required)")
            continue
        rows = _rows(p)
        missing = sorted({f for f in fields for r in rows if f not in r})
        if not rows or missing:
            ok = False
            lines.append(f"FAIL  {name}: " + ("empty" if not rows else f"rows lack {', '.join(missing)}"))
        else:
            lines.append(f"OK    {name}: {p.name}")
        if p.suffix != ".gz":
            lines.append(f"WARN  {name}: plain .jsonl; `ingest aivillage` currently reads only .jsonl.gz (gzip it first)")
        if name == "chat_messages" and rows:
            if not any(("agent_speaker_id" in r) or ("user_speaker_id" in r) for r in rows):
                ok = False
                lines.append("FAIL  chat_messages: rows need agent_speaker_id or user_speaker_id")
            if not any("reply_to_id" in r for r in rows):
                lines.append("INFO  chat_messages: no reply_to_id; replies are not used as link evidence")
        if name in ("agents", "chat_rooms"):
            villages |= {r["village_id"] for r in rows if r.get("village_id")}
    for name, (fields, cost) in OPTIONAL.items():
        p = _find(folder, name)
        if p is None:
            lines.append(f"INFO  {name}: absent; {cost}")
            continue
        rows = _rows(p)
        missing = sorted({f for f in fields for r in rows if f not in r})
        if missing:
            ok = False
            lines.append(f"FAIL  {name}: rows lack {', '.join(missing)}")
        else:
            lines.append(f"OK    {name}: {p.name}")
    if len(villages) > 1:
        lines.append(f"INFO  several villages found; pass --village to ingest: {', '.join(sorted(villages))}")
    return {"ok": ok, "lines": lines, "villages": sorted(villages)}


def validate_cmd(args) -> int:
    res = check(Path(args.folder))
    print("\n".join(res["lines"]))
    print("VALID" if res["ok"] else "INVALID")
    return 0 if res["ok"] else 1
