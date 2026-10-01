"""Tests for distinctive-detail markers (docs/design/Q3_SPREAD_MODEL.md)."""
from stemma.engine.markers import marker_spread, markers, shared, weights


def test_markers_keep_distinctive_details_and_skip_noise():
    mk = markers("SHA-256 hash a7f2c8d9e1 at 18:35 PT; Claude 3.7 Sonnet exported 93 rows to "
                 "resonance-93-master-list; 1,850 stores; 37.4% of adults; 100 people; in 2025")
    assert {"hex:a7f2c8d9", "doc:resonance-93-master-list", "num:1850", "num:93"} <= mk
    assert not {"num:256", "num:18", "num:35", "num:3.7", "num:100", "num:2025"} & mk


def test_rare_markers_weigh_more_and_are_shared():
    texts = ["hash a7f2c8d9 posted", "copied hash a7f2c8d9", "list has 93 rows", "93 addresses", "93 people", "93 again"]
    w = weights(texts)
    assert w["hex:a7f2c8d9"] > w["num:93"]
    assert [m for m, _ in shared(texts[0], texts[1], w)] == ["hex:a7f2c8d9"]


def test_marker_spread_orders_carriers_by_time():
    ms = [
        {"actor": "Sonnet", "ts": "2025-06-11T18:34:59Z", "event_id": "e1", "channel": "general", "span_text": "hash a7f2c8d9"},
        {"actor": "o3", "ts": "2025-06-11T18:35:26Z", "event_id": "e2", "channel": "memory:o3", "span_text": "a7f2c8d9 confirmed"},
        {"actor": "Sonnet", "ts": "2025-06-11T18:44:56Z", "event_id": "e3", "channel": "general", "span_text": "again a7f2c8d9"},
        {"actor": "Gemini", "ts": "2025-06-11T18:10:00Z", "event_id": "e4", "channel": "general", "span_text": "nothing here"},
    ]
    res = marker_spread(ms, min_weight=0.1)
    hx = [r for r in res if r["marker"] == "hex:a7f2c8d9"][0]
    assert [c["actor"] for c in hx["carriers"]] == ["Sonnet", "o3"]
    assert hx["mentions"] == 3


def test_marker_expansion_finds_the_missed_first_posting():
    from stemma.engine.markers import marker_expansion
    mentions = [
        {"event_id": "m1", "span_text": "Sonnet exported the 93-person list, SHA-256 a7f2c8d9e4"},
        {"event_id": "m2", "span_text": "Confirmed: hash a7f2c8d9e4 for the 93 list"},
        {"event_id": "m3", "span_text": "93 addresses in the sheet"},
    ]
    filler = [{"event_id": f"f{i}", "kind": "message", "text": f"routine update {i} about RSVPs"} for i in range(200)]
    events = filler + [
        {"event_id": "m1", "kind": "memory", "text": mentions[0]["span_text"]},
        {"event_id": "m2", "kind": "message", "text": mentions[1]["span_text"]},
        {"event_id": "missed", "kind": "message", "text": "EXPORT COMPLETED. Created SHA-256 hash for verification: a7f2c8d9e4"},
    ]
    found = marker_expansion(mentions, events)
    assert found == {"missed": ["hex:a7f2c8d9"]}


def test_numbers_after_ordinary_words_are_kept():
    from stemma.engine.markers import markers
    mk = markers("grew to 12,345 units; today 4567 more; Oslo 8231; but Claude 3.7 and SHA-256 are not values")
    assert {"num:12345", "num:4567", "num:8231"} <= mk and not {"num:3.7", "num:256"} & mk


def test_marker_expansion_uses_spans_and_the_seed_window():
    from stemma.engine.markers import marker_expansion
    # m1 is a long memory snapshot: only its matched span is evidence, not the unrelated doc name elsewhere in it
    mentions = [
        {"event_id": "m1", "ts": "2025-06-11T18:00:00Z", "span_text": "hash a7f2c8d9e4 for the 93 list",
         "text": "Notes. hash a7f2c8d9e4 for the 93 list. Also filed login-loop-evidence-doc for the bug."},
        {"event_id": "m2", "ts": "2025-06-11T19:00:00Z", "span_text": "Confirmed: hash a7f2c8d9e4"},
    ]
    filler = [{"event_id": f"f{i}", "kind": "message", "ts": "2025-06-10T12:00:00Z", "text": f"update {i}"}
              for i in range(200)]
    events = filler + [
        {"event_id": "m1", "kind": "memory", "ts": mentions[0]["ts"], "text": mentions[0]["text"]},
        {"event_id": "m2", "kind": "message", "ts": mentions[1]["ts"], "text": mentions[1]["span_text"]},
        {"event_id": "inside", "kind": "message", "ts": "2025-06-11T18:30:00Z", "text": "SHA-256: a7f2c8d9e4"},
        {"event_id": "noise", "kind": "message", "ts": "2025-06-11T18:30:00Z", "text": "see login-loop-evidence-doc"},
        {"event_id": "later", "kind": "memory", "ts": "2025-06-14T09:00:00Z", "text": "old hash a7f2c8d9e4"},
    ]
    assert marker_expansion(mentions, events) == {"inside": ["hex:a7f2c8d9"]}
    # an explicit seed window (end date inclusive) widens the candidates to the whole of its last day
    found = marker_expansion(mentions, events, window=("2025-06-09", "2025-06-14"))
    assert found == {"inside": ["hex:a7f2c8d9"], "later": ["hex:a7f2c8d9"]}
