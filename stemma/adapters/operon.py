"""Operon adapter: skipped tonight. The owner did not attach Operon files (operator notes item 2)."""
from __future__ import annotations

from stemma.schema import ROOT


def ingest(args) -> dict[str, int]:
    src = ROOT / "local" / "operon"
    files = sorted(p.name for p in src.glob("*")) if src.exists() else []
    print("Operon: not attached for this run (operator notes item 2); skipping. See DECISIONS.md.")
    return {"files_found_in_local/operon": len(files), "events_written": 0}
