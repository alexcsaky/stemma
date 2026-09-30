"""Canary adapter: runs/canary/<run_id>/events.jsonl -> data/events/canary_<run_id>.parquet (one file per run)."""
from __future__ import annotations

from pathlib import Path

from stemma.schema import EVENTS_DIR, ROOT, read_jsonl, validate_event, write_events


def run_dirs(run: str | None = None, source: str | None = None) -> list[Path]:
    root = Path(source) if source else ROOT / "runs" / "canary"
    if run:
        p = Path(run)
        if not (p / "events.jsonl").exists():
            p = root / run
        if not (p / "events.jsonl").exists():
            raise SystemExit(f"no canary run at {run} (looked in {root})")
        return [p]
    return sorted(p for p in root.glob("*") if (p / "events.jsonl").exists())


def load_run(path: Path) -> list[dict]:
    rows = read_jsonl(path / "events.jsonl")
    ids = set()
    for ev in rows:
        errs = validate_event(ev)
        if errs:
            raise ValueError(f"{path.name}: invalid event {ev.get('event_id')}: {errs}")
        if ev["event_id"] in ids:
            raise ValueError(f"{path.name}: duplicate event_id {ev['event_id']}")
        ids.add(ev["event_id"])
    for ev in rows:
        if ev["kind"] == "read":
            tgt = [r["target"] for r in ev["refs"] if r.get("type") == "read"]
            if len(tgt) != 1 or tgt[0] not in ids:
                raise ValueError(f"{path.name}: read event {ev['event_id']} has a bad target {tgt}")
    return rows


def ingest(args) -> dict[str, int]:
    out_dir = Path(getattr(args, "events_dir", None) or EVENTS_DIR)
    counts: dict[str, int] = {}
    runs = run_dirs(getattr(args, "run", None), getattr(args, "source", None))
    if not runs:
        print("no canary runs found; run `python -m stemma canary run` first")
    for p in runs:
        rows = load_run(p)
        dataset = rows[0]["dataset"] if rows else f"canary_{p.name}"
        n = write_events(rows, out_dir / f"{dataset}.parquet")
        counts[f"{p.name} events"] = n
        counts[f"{p.name} reads"] = sum(1 for r in rows if r["kind"] == "read")
        counts[f"{p.name} messages"] = sum(1 for r in rows if r["kind"] == "message")
        counts[f"{p.name} memory"] = sum(1 for r in rows if r["kind"] == "memory")
    counts["runs"] = len(runs)
    return counts
