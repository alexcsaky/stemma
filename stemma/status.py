"""`stemma status`: environment, data and cost summary."""
from __future__ import annotations

import os
import shutil
import sys

from stemma.llm import cost_summary
from stemma.schema import EVENTS_DIR


def status_cmd(args) -> int:
    print(f"python      {sys.version.split()[0]}")
    print(f"claude CLI  {shutil.which('claude') or 'absent'}")
    keys = [k for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "HF_TOKEN") if os.environ.get(k)]
    print(f"keys set    {', '.join(keys) or 'none'} (names only)")
    du = shutil.disk_usage("/")
    print(f"free disk   {du.free / 1e9:.1f} GB")
    if EVENTS_DIR.exists():
        for p in sorted(EVENTS_DIR.glob("*.parquet")):
            import pyarrow.parquet as pq

            print(f"events      {p.name}: {pq.ParquetFile(p).metadata.num_rows} rows")
    print(f"llm costs   {cost_summary()}")
    return 0
