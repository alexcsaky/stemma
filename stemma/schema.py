"""Shared data model (brief section 4).

Every adapter writes a list of event dicts with EXACTLY the keys in EVENT_FIELDS
to `data/events/<dataset>.parquet` via `write_events`. The engine reads them back
with `read_events`. Mentions and edges are written as JSONL ledgers by `stemma trace`.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EVENTS_DIR = DATA / "events"

EVENT_KINDS = {"message", "memory", "revision", "tool_call", "tool_result", "file", "read"}

# name -> (python type(s), nullable)
EVENT_FIELDS: dict[str, tuple[tuple[type, ...], bool]] = {
    "event_id": ((str,), False),
    "dataset": ((str,), False),
    "ts": ((str,), False),  # ISO 8601 UTC, e.g. 2025-06-10T19:48:20.590000Z
    "actor": ((str,), False),
    "actor_model": ((str,), True),
    "channel": ((str,), False),
    "kind": ((str,), False),
    "text": ((str,), False),
    "audience": ((list,), True),  # actors who could see it (inferred), None if unknown
    "readers": ((list,), True),  # observed reads only, None if not observed
    "refs": ((list,), False),  # list of {"type": "...", "target": "...", "text": "..."}
    "raw_ref": ((str,), False),  # pointer back to the source row
}

STANCES = {"assert", "hedge", "query", "deny", "correct", "act", "claim_verified"}
GRADES = ("A", "B", "C", "D")
MUTATION_LABELS = (
    "number_drift",
    "scope_conflation",
    "hedge_dropped",
    "certainty_raised",
    "source_dropped",
    "source_misattributed",
    "detail_invented",
    "false_action_claim",
    "false_verification_claim",
    "correction",
    "correction_ignored",
    "relapse",
    "verbatim",
    "paraphrase",
    "summary",
)

MENTION_FIELDS = (
    "mention_id", "claim_id", "event_id", "actor", "ts", "span_text", "stance",
    "certainty", "cited_source", "unit_values",
)
EDGE_FIELDS = (
    "child_mention", "parent_mention", "grade", "evidence", "labels",
    "label_rationale", "labeller",
)


def iso(ts: Any) -> str:
    """Normalise a timestamp (datetime, epoch ms, or string) to ISO 8601 UTC with Z."""
    if isinstance(ts, (int, float)):
        dt = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
    elif isinstance(ts, datetime):
        dt = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    else:
        s = str(ts).strip().replace(" ", "T")
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def validate_event(ev: dict) -> list[str]:
    """Return a list of problems (empty if the event is valid)."""
    errs = []
    extra = set(ev) - set(EVENT_FIELDS)
    if extra:
        errs.append(f"unexpected fields {sorted(extra)}")
    for name, (types, nullable) in EVENT_FIELDS.items():
        if name not in ev:
            errs.append(f"missing {name}")
            continue
        v = ev[name]
        if v is None:
            if not nullable:
                errs.append(f"{name} is null")
            continue
        if not isinstance(v, types):
            errs.append(f"{name} has type {type(v).__name__}")
    if ev.get("kind") not in EVENT_KINDS:
        errs.append(f"bad kind {ev.get('kind')!r}")
    try:
        if ev.get("ts"):
            parse_ts(ev["ts"])
    except ValueError:
        errs.append(f"bad ts {ev.get('ts')!r}")
    for r in ev.get("refs") or []:
        if not isinstance(r, dict) or "type" not in r:
            errs.append(f"bad ref {r!r}")
            break
    return errs


def events_path(dataset: str) -> Path:
    return EVENTS_DIR / f"{dataset}.parquet"


def write_events(events: Iterable[dict], path: Path) -> int:
    """Validate and write events to Parquet. List/dict columns are JSON-encoded strings."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    rows = list(events)
    for ev in rows[:1000]:
        errs = validate_event(ev)
        if errs:
            raise ValueError(f"invalid event {ev.get('event_id')}: {errs}")
    cols: dict[str, list] = {k: [] for k in EVENT_FIELDS}
    for ev in rows:
        for k in EVENT_FIELDS:
            v = ev.get(k)
            if k in ("audience", "readers", "refs"):
                v = None if v is None else json.dumps(v, ensure_ascii=False)
            cols[k].append(v)
    table = pa.table({k: pa.array(v, type=pa.string()) for k, v in cols.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)
    return len(rows)


def read_events(path_or_dataset: str | Path) -> list[dict]:
    import pyarrow.parquet as pq

    p = Path(path_or_dataset)
    if not p.suffix:
        p = events_path(str(path_or_dataset))
    rows = pq.read_table(p).to_pylist()
    for ev in rows:
        for k in ("audience", "readers", "refs"):
            if ev[k] is not None:
                ev[k] = json.loads(ev[k])
        if ev["refs"] is None:
            ev["refs"] = []
    rows.sort(key=lambda e: (e["ts"], e["event_id"]))
    return rows


def write_jsonl(rows: Iterable[dict], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
