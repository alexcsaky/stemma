"""Dataset adapters. Each module exposes `ingest(args) -> dict[str, int]` (row counts) and
writes `data/events/<dataset>.parquet` using stemma.schema.write_events."""
from __future__ import annotations

import importlib


def ingest_cmd(args) -> int:
    mod = importlib.import_module(f"stemma.adapters.{args.dataset}")
    counts = mod.ingest(args)
    width = max((len(k) for k in counts), default=10)
    print(f"ingest {args.dataset}:")
    for k, v in counts.items():
        print(f"  {k:<{width}}  {v}")
    return 0
