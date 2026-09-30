"""Effective number of independent sources per mention."""
from stemma.engine.sources import independent_sources


def test_copies_of_one_origin_count_once_and_two_origins_count_twice():
    rows = [{"type": "mention", "mention_id": x, "is_root": x in ("A", "B")} for x in "ABCDE"]
    rows += [
        {"type": "edge", "child_mention": "C", "parent_mention": "A", "alternatives": []},
        {"type": "edge", "child_mention": "D", "parent_mention": "C", "alternatives": [{"parent_mention": "A"}]},  # both lead to A
        {"type": "edge", "child_mention": "E", "parent_mention": "C", "alternatives": [{"parent_mention": "B"}]},  # A and B
    ]
    n = independent_sources(rows)
    assert (n["A"], n["C"], n["D"], n["E"]) == (1, 1, 1, 2)
