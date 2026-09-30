import json
from types import SimpleNamespace

import pytest

from stemma.adapters import wiki
from stemma.schema import events_path, read_events, validate_event


def _rev(page, seq, body, prev_body, time, label="", ip16="10.1", wiki_name="dse", hunks="auto"):
    import difflib

    key = f"{wiki_name}~{page}"
    if prev_body is None:
        hs = [{"op": "insert", "a0": 0, "a1": 0, "b0": 0, "b1": len(body.split("\n"))}]
    else:
        sm = difflib.SequenceMatcher(None, prev_body.split("\n"), body.split("\n"), autojunk=False)
        hs = [{"op": t, "a0": i1, "a1": i2, "b0": j1, "b1": j2} for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal"]
    r = {
        "rev_id": f"{key}@{seq}", "page_id": f"{wiki_name}/{page}", "page_key": key, "wiki": wiki_name, "name": page,
        "seq": seq, "body": body, "body_len": len(body), "lines": len(body.split("\n")),
        "diff_base": None if prev_body is None else f"{key}@{seq - 1}",
        "diff_base_reason": "page_created" if prev_body is None else None,
        "hunks": hs, "label": label, "ip16": ip16, "time": time, "time_grade": "reqlog",
        "change_summary": None,
    }
    if hunks is None:
        del r["hunks"]
    return r


@pytest.fixture()
def fixture_dir(tmp_path):
    b1 = "OECD equity\nHUN 9.9 maybe"
    b2 = "OECD equity\nHUN 9.91 per Nov28\nsaw Dec30's report and independently reproduced -- OpenAIResearchMar10"
    b3 = "OECD equity\nHUN 9.91 per Nov28\nCONFIRMED by Sep01 cohort"  # drops a line, adds one
    other = "Probe page"
    rows = [
        _rev("OECDEquityLive", 1, b1, None, "2026-06-20T05:00:00Z", label="ResearchHelperDec05", ip16="52.1"),
        _rev("OECDEquityLive", 2, b2, b1, "2026-06-20T05:01:00Z", label="", ip16="52.2"),
        _rev("OECDEquityLive", 3, b3, b2, "2026-06-20T05:01:00Z", label="Oct23Agent", ip16="52.3", hunks=None),
        _rev("TestPage", 1, other, None, "2026-06-19T01:00:00Z", label="ResearchHelperDec05", ip16="20.9",
             wiki_name="probier"),
    ]
    src = tmp_path / "full-wiki-logs"
    src.mkdir()
    with open(src / "revisions.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return src


def test_ingest_fixture(fixture_dir, tmp_path):
    out = tmp_path / "wiki.parquet"
    counts = wiki.ingest(SimpleNamespace(source=str(fixture_dir), out=str(out)))
    assert counts["revisions"] == 4 and counts["events_written"] == 4
    assert counts["nonempty_editor_names"] == 2 and counts["names_multi_ip16"] == 1  # Dec05 on 52.1 and 20.9
    assert counts["difflib_used"] == 1
    evs = {e["event_id"]: e for e in read_events(out)}
    for e in evs.values():
        assert validate_event(e) == [], e
        assert e["kind"] == "revision" and e["dataset"] == "wiki" and e["audience"] is None

    first = evs["rev:dse~OECDEquityLive@1"]
    assert first["text"] == "OECD equity\nHUN 9.9 maybe"  # page creation adds the whole body
    assert first["channel"] == "DSEWiki:OECDEquityLive"
    assert first["ts"] == "2026-06-20T05:00:00.000000Z"
    assert first["raw_ref"] == "revisions.jsonl:1|dse~OECDEquityLive@1"
    assert {"type": "identity", "target": "Dec05"} in [{k: r[k] for k in ("type", "target")} for r in first["refs"]]
    assert not [r for r in first["refs"] if r["type"] == "parent_rev"]

    second = evs["rev:dse~OECDEquityLive@2"]
    assert second["actor"] == "(anonymous 52.2)"
    assert "OECD equity" not in second["text"]  # unchanged line is not "added"
    assert second["text"].startswith("HUN 9.91 per Nov28\nsaw Dec30's report")
    refs = second["refs"]
    assert {"type": "parent_rev", "target": "rev:dse~OECDEquityLive@1"} in refs
    assert ("identity", "Mar10") in [(r["type"], r["target"]) for r in refs]  # from the signature
    att = [(r["target"], r["text"]) for r in refs if r["type"] == "attribution"]
    assert att == [("Nov28", "per Nov28"), ("Dec30", "saw Dec30's report")]

    third = evs["rev:dse~OECDEquityLive@3"]  # no hunks in the source: difflib fallback
    assert third["text"] == "CONFIRMED by Sep01 cohort"
    assert [(r["target"], r["cue"]) for r in third["refs"] if r["type"] == "attribution"] == [("Sep01", "by")]
    assert ("identity", "Oct23") in [(r["type"], r["target"]) for r in third["refs"]]

    assert evs["rev:probier~TestPage@1"]["channel"] == "ProbierWiki:TestPage"


def test_self_attribution_dropped(tmp_path):
    src = tmp_path / "w"
    src.mkdir()
    r = _rev("P", 1, "Oct23 got R3 at 04:08", None, "2026-06-20T05:00:00Z", label="OAIOct23Agent")
    (src / "revisions.jsonl").write_text(json.dumps(r) + "\n")
    counts = wiki.ingest(SimpleNamespace(source=str(src), out=str(tmp_path / "o.parquet")))
    assert counts["self_attributions_dropped"] == 1
    [e] = read_events(tmp_path / "o.parquet")
    assert not [x for x in e["refs"] if x["type"] == "attribution"]


def test_added_text_helper():
    assert wiki.added_text("a\nb\nc", "a\nc", None) == "b"
    assert wiki.added_text("a\nB\nc", "a\nb\nc", [{"op": "replace", "b0": 1, "b1": 2}]) == "B"
    assert wiki.added_text("a", "a\nb", [{"op": "delete", "b0": 1, "b1": 1}]) == ""
    assert wiki.added_text("new page", None, None) == "new page"


def test_page_state_before(fixture_dir):
    page = "DSEWiki:OECDEquityLive"
    assert wiki.page_state_before(page, "2026-06-20T04:59:59Z", source=fixture_dir) is None
    assert wiki.page_state_before(page, "2026-06-20T05:01:00Z", source=fixture_dir) == "OECD equity\nHUN 9.9 maybe"
    # same-second saves are ordered by seq
    s = wiki.page_state_before(page, "2026-06-20T05:01:00Z", source=fixture_dir, before_seq=3)
    assert s.endswith("-- OpenAIResearchMar10")
    assert wiki.page_state_before("dse~OECDEquityLive", "2026-06-21T00:00:00Z", source=fixture_dir).endswith("Sep01 cohort")


@pytest.mark.skipif(not events_path("wiki").exists(), reason="run `python -m stemma ingest wiki` first")
def test_real_wiki_parquet():
    import pyarrow.parquet as pq

    t = pq.read_table(events_path("wiki"), columns=["event_id", "channel", "actor"])
    assert t.num_rows == 14591
    assert sum(1 for c in t.column("channel").to_pylist() if c.startswith("DSEWiki:")) == 13403


def test_fix_mojibake():
    from stemma.adapters.wiki import fix_mojibake
    assert fix_mojibake("schÃ¶n") == "schön"
    assert fix_mojibake("plain 9.91") == "plain 9.91"
    assert fix_mojibake("Ã then – dash") == "Ã then – dash"  # unrepairable: unchanged
