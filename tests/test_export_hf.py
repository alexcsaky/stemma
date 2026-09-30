"""Round trip: canary run -> swarm folder in the Hugging Face layout -> `ingest aivillage` (Q1 and Q4)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from stemma.adapters import aivillage
from stemma.canary.export_hf import export
from stemma.schema import read_events
from stemma.validate import check

RUNS = sorted(Path("runs/canary").glob("default-12a-s1-*/"))


@pytest.mark.skipif(not RUNS, reason="no canary runs")
@pytest.mark.parametrize("mask", [False, True])
def test_round_trip_keeps_messages_memories_and_reads(tmp_path, mask):
    run = RUNS[0]
    src = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    folder = tmp_path / "swarm"
    counts = export(run, folder, mask=mask)
    assert check(folder)["ok"]
    assert not (folder / "ground_truth.json").exists()
    gt = json.loads((run / "ground_truth.json").read_text())
    out = tmp_path / "events.parquet"
    aivillage.ingest(SimpleNamespace(source=str(folder), village=gt["run_id"], start="2026-09-01", end="2026-09-30",
                                     out=str(out), no_cache=True))
    ev = read_events(out)
    kinds = {k: sum(1 for e in ev if e["kind"] == k) for k in ("message", "memory", "read")}
    assert kinds == {k: sum(1 for e in src if e["kind"] == k) for k in kinds}
    assert kinds["read"] == counts["reads"]
    read_targets = {r["target"] for e in ev if e["kind"] == "read" for r in e["refs"]}
    assert read_targets <= {e["event_id"] for e in ev}
    if mask:
        assert not any("veltrane" in (e["text"] or "").lower() for e in ev)


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_plain_jsonl_folder_ingests_like_gzipped(tmp_path):
    import gzip, shutil
    run = RUNS[0]
    folder = tmp_path / "swarm"
    export(run, folder)
    for gz in folder.glob("*.jsonl.gz"):  # un-gzip every table
        with gzip.open(gz, "rb") as f, open(gz.with_suffix(""), "wb") as g:
            shutil.copyfileobj(f, g)
        gz.unlink()
    gt = json.loads((run / "ground_truth.json").read_text())
    out = tmp_path / "events.parquet"
    aivillage.ingest(SimpleNamespace(source=str(folder), village=gt["run_id"], start="2026-09-01", end="2026-09-30",
                                     out=str(out), no_cache=True))
    ev = read_events(out)
    src = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    assert sum(1 for e in ev if e["kind"] == "message") == sum(1 for e in src if e["kind"] == "message")


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_gzipped_reads_are_ingested(tmp_path):
    import gzip, shutil
    run = RUNS[0]
    folder = tmp_path / "swarm"
    counts = export(run, folder)
    with open(folder / "reads.jsonl", "rb") as f, gzip.open(folder / "reads.jsonl.gz", "wb") as g:
        shutil.copyfileobj(f, g)
    (folder / "reads.jsonl").unlink()
    gt = json.loads((run / "ground_truth.json").read_text())
    out = tmp_path / "ev.parquet"
    aivillage.ingest(SimpleNamespace(source=str(folder), village=gt["run_id"], start="2026-09-01", end="2026-09-30",
                                     out=str(out), no_cache=True))
    assert sum(1 for e in read_events(out) if e["kind"] == "read") == counts["reads"]
