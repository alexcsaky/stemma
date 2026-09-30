"""Tests for `stemma validate` (docs/design/Q1_INPUT_FORMAT.md)."""
import gzip
import json
from pathlib import Path

from stemma.validate import check


def _write(path: Path, rows: list[dict]) -> None:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _minimal(folder: Path) -> None:
    _write(folder / "agents.jsonl.gz", [{"id": "a1", "name": "o3", "village_id": "v1"}])
    _write(folder / "chat_rooms.jsonl.gz", [{"id": "r1", "name": "general", "village_id": "v1"}])
    _write(folder / "chat_messages.jsonl", [{"id": "m1", "room_id": "r1", "created_at": "2025-06-10T19:48:20Z",
                                            "content": "93 addresses", "speaker_type": "agent", "agent_speaker_id": "a1"}])


def test_minimal_folder_is_valid_and_reports_gaps(tmp_path):
    _minimal(tmp_path)
    res = check(tmp_path)
    assert res["ok"], res["lines"]
    text = "\n".join(res["lines"])
    assert "reads: absent" in text and "grade C at best" in text
    assert "WARN  chat_messages: plain .jsonl" in text
    assert res["villages"] == ["v1"]


def test_missing_required_file_fails(tmp_path):
    _minimal(tmp_path)
    (tmp_path / "chat_rooms.jsonl.gz").unlink()
    res = check(tmp_path)
    assert not res["ok"]
    assert any(l.startswith("FAIL  chat_rooms") for l in res["lines"])


def test_bad_reads_file_fails(tmp_path):
    _minimal(tmp_path)
    _write(tmp_path / "reads.jsonl", [{"reader_id": "a1", "item_id": "m1"}])
    res = check(tmp_path)
    assert not res["ok"]
    assert any("reads: rows lack read_at" in l for l in res["lines"])


def test_several_villages_are_listed(tmp_path):
    _minimal(tmp_path)
    _write(tmp_path / "agents.jsonl.gz", [{"id": "a1", "name": "o3", "village_id": "v1"},
                                          {"id": "a2", "name": "x", "village_id": "v2"}])
    res = check(tmp_path)
    assert res["villages"] == ["v1", "v2"]
    assert any("--village" in l for l in res["lines"])
