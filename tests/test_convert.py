"""`stemma convert` with a mapping file, round-tripped through validate and ingest."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from stemma.adapters import aivillage
from stemma.convert import _get, convert
from stemma.schema import read_events
from stemma.validate import check

RUNS = sorted(Path("runs/canary").glob("default-12a-s1-*/"))


def test_get_follows_dotted_paths_and_list_indices():
    row = {"a": {"b": [{"c": 1}, {"c": 2}]}}
    assert _get(row, "a.b[1].c") == 2 and _get(row, "a.x") is None and _get(row, "a.b[5].c") is None


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_canary_log_converts_and_ingests(tmp_path):
    run = RUNS[0]
    log = tmp_path / "log.jsonl"
    rows = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    for r in rows:  # the raw log stores refs as a Python-literal string; a normal log would hold JSON
        r["refs"] = ast.literal_eval(r["refs"]) if isinstance(r["refs"], str) else r["refs"]
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    mapping = yaml.safe_load(Path("docs/examples/stemma-map.canary.yaml").read_text())
    folder = tmp_path / "swarm"
    counts = convert(log, mapping, folder)
    assert check(folder)["ok"]
    want = {k: sum(1 for r in rows if r["kind"] == k) for k in ("message", "memory", "read")}
    assert (counts["chat_messages"], counts["agent_memories"], counts["reads"]) == (want["message"], want["memory"], want["read"])
    out = tmp_path / "ev.parquet"
    aivillage.ingest(SimpleNamespace(source=str(folder), village="canary-converted", start="2026-09-01",
                                     end="2026-09-30", out=str(out), no_cache=True))
    ev = read_events(out)
    assert {k: sum(1 for e in ev if e["kind"] == k) for k in want} == want


def test_kind_without_kinds_uses_default_kind_names(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in [
        {"id": "1", "t": "2026-09-01T09:00:00Z", "who": "A", "body": "hello 37.4%", "k": "message"},
        {"id": "2", "t": "2026-09-01T09:01:00Z", "who": "B", "body": "my notes", "k": "memory"},
    ]) + "\n")
    counts = convert(log, {"id": "id", "time": "t", "sender": "who", "text": "body", "kind": "k"}, tmp_path / "swarm")
    assert counts["chat_messages"] == 1 and counts["agent_memories"] == 1
