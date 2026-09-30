from stemma.schema import iso, read_events, validate_event, write_events, MUTATION_LABELS


def make(**kw):
    ev = dict(event_id="e1", dataset="t", ts=iso("2025-06-10 19:48:20.590"), actor="o3", actor_model=None,
              channel="general", kind="message", text="hello", audience=["a"], readers=None, refs=[], raw_ref="x:1")
    ev.update(kw)
    return ev


def test_iso_formats():
    assert iso("2025-06-10 19:48:20.590") == "2025-06-10T19:48:20.590000Z"
    assert iso(1749584969650) == "2025-06-10T19:49:29.650000Z"


def test_validate_and_roundtrip(tmp_path):
    assert validate_event(make()) == []
    assert validate_event(make(kind="nope"))
    assert validate_event(make(refs=None))
    p = tmp_path / "t.parquet"
    write_events([make(), make(event_id="e2", refs=[{"type": "reply", "target": "e1"}])], p)
    rows = read_events(p)
    assert [r["event_id"] for r in rows] == ["e1", "e2"]
    assert rows[1]["refs"][0]["target"] == "e1"
    assert rows[0]["audience"] == ["a"] and rows[0]["readers"] is None


def test_labels_fixed():
    assert len(MUTATION_LABELS) == 15 and "scope_conflation" in MUTATION_LABELS
