"""`ingest aivillage`: alias of the Hugging Face layout adapter (stemma/adapters/hf.py) with the AI Village defaults:
dataset name `aivillage` and the 2025 village 00ebc425-074c-466f-ab2d-5aa2efa445aa when `--village` is not given."""
from __future__ import annotations

from stemma.adapters import hf
from stemma.adapters.hf import CACHE_DIR, DATASET, DEFAULT_SOURCE, VILLAGE_ID, villages  # noqa: F401


def ingest(args) -> dict[str, int]:
    return hf.ingest(args, dataset=DATASET, default_village=VILLAGE_ID)
