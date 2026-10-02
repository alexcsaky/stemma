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


def _m(mid, ts, root=False, cluster="claim", stance="assert"):
    return {"type": "mention", "mention_id": mid, "ts": ts, "is_root": root, "cluster": cluster, "stance": stance}


def _e(child, parent, alts=(), p_ind=None, evidence="logged read by X", alt_grade="A", alt_p=None):
    return {"type": "edge", "child_mention": child, "parent_mention": parent, "p_independent": p_ind,
            "evidence": {"text": evidence},
            "alternatives": [{"parent_mention": a, "grade": alt_grade, "p": alt_p} for a in alts]}


def test_origins_are_followed_through_alternatives_transitively():
    # A and B planted separately; C read both; D read only C: D inherits both origins (the earlier count gave 1)
    rows = [_m("A", "1", True), _m("B", "2", True, cluster="B"), _m("B2", "3", cluster="B"), _m("C", "4"),
            _m("D", "5"),
            _e("B2", "B"), _e("C", "A", ["B2"]), _e("D", "C")]
    assert independent_sources(rows)["D"] == 2
    assert independent_sources(rows, method="roots")["D"] == 1


def test_stray_roots_and_corrections_are_not_sources():
    # S: a root nobody took up, listed only as an alternative; K: a planted correction
    rows = [_m("A", "1", True), _m("S", "2", True, cluster="S"), _m("K", "3", True, cluster="K", stance="correct"),
            _m("K2", "4", cluster="K", stance="correct"), _m("C", "5"),
            _e("K2", "K"), _e("C", "A", ["S", "K2"])]
    n = independent_sources(rows)
    assert n["C"] == 1 and n["K2"] == 1
    assert independent_sources(rows, min_lineage=1)["C"] == 2


def test_probable_independent_origin_counts_as_its_own_source():
    rows = [_m("A", "1", True), _m("B", "2"), _m("C", "3"),
            _e("B", "A", p_ind=0.92, evidence="shared channel board"), _e("C", "A", ["B"], evidence="shared channel board",
                                                                        alt_grade="C", alt_p=0.3)]
    assert independent_sources(rows)["C"] == 2
    assert independent_sources(rows, p_origin=1.01)["C"] == 1


def test_without_reads_unlikely_alternatives_are_not_followed():
    rows = [_m("A", "1", True), _m("B", "2", True, cluster="B"), _m("B2", "3", cluster="B"), _m("C", "4"),
            _e("B2", "B", evidence="shared channel board"),
            _e("C", "A", ["B2"], evidence="shared channel board", alt_grade="C", alt_p=0.001)]
    assert independent_sources(rows)["C"] == 1
    assert independent_sources(rows, p_alt=0.0)["C"] == 2
    # with a read log only alternatives the author read or wrote (grade A) are followed, whatever their probability
    rows[-1] = _e("C", "A", ["B2"], alt_grade="C", alt_p=0.9)
    assert independent_sources(rows)["C"] == 1
