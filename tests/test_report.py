import json
import re
from argparse import Namespace
from pathlib import Path

import pytest

from stemma.report import html as rep

FIXTURE = Path(__file__).parent / "fixtures" / "sample_ledger.jsonl"


def _mention_ids(path):
    return [r["mention_id"] for r in map(json.loads, path.read_text().splitlines()) if r.get("type") == "mention"]


def test_render_fixture_offline(tmp_path):
    out = rep.write_report(FIXTURE, tmp_path, png=False)
    assert out == [tmp_path / "sample_ledger.html"]
    page = out[0].read_text()
    for mid in _mention_ids(FIXTURE):
        assert mid in page
    # nothing loaded from the network
    assert not re.search(r"<(script|img|iframe)[^>]*\ssrc\s*=\s*[\"']?https?:", page, re.I)
    assert not re.search(r"<link[^>]*\shref\s*=\s*[\"']?https?:", page, re.I)
    assert "@import" not in page
    # the four views and the caption
    for h in ("1. Stemma tree", "2. Hardening ladder", "3. Correction reach", "4. Coverage"):
        assert h in page
    assert "reached 3 of 6 actors who held the claim" in page
    # raw text with markup is escaped, never injected
    assert "<b>Ship it.</b>" not in page


def test_main_chain_and_robustness(tmp_path):
    tr = rep.Trace(rep.load_ledger(FIXTURE))
    assert [m.split(":")[1] for m in tr.main_chain] == ["c012", "c027", "c035", "c041", "c050", "c081", "c088"]
    # a ledger with only mentions (no edges, reach, coverage or meta) still renders
    p = tmp_path / "bare.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in [
        {"type": "mention", "mention_id": "x:1", "actor": "<script>alert(1)</script>", "ts": None, "text": "a"},
        {"type": "mention", "mention_id": "x:2", "actor": "b", "ts": "2025-06-10T10:00:00.000000Z"},
        {"type": "edge", "child_mention": "x:2", "parent_mention": "x:missing", "grade": "Z"},
    ]) + "\nnot json\n")
    page = rep.write_report(p, tmp_path, png=False)[0].read_text()
    assert "x:1" in page and "<script>alert(1)" not in page


def test_report_cmd_no_png(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rep, "REPORTS_DIR", tmp_path)
    assert rep.report_cmd(Namespace(ledger=str(FIXTURE), no_png=True)) == 0
    assert (tmp_path / "sample_ledger.html").exists()
    assert not (tmp_path / "sample_ledger.png").exists()
    assert "sample_ledger.html" in capsys.readouterr().out


@pytest.mark.skipif(not Path("/opt/pw-browsers").exists(), reason="no preinstalled Chromium")
def test_png(tmp_path):
    out = rep.write_report(FIXTURE, tmp_path, png=True)
    png = tmp_path / "sample_ledger.png"
    assert png in out and png.stat().st_size > 10_000
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
