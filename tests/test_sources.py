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


def test_origins_outside_the_claim_lineage_must_state_the_claim():
    seed = {"numbers": ["22"], "description": "Apple yields in the region fell 22% this season (Hollins Growers Survey)."}

    def root(mid, ts, span, nums):
        return {**_m(mid, ts, True, cluster=mid), "span_text": span, "unit_values": {"numbers": nums}}
    rows = [{"type": "meta", "seed": seed},
            {**_m("A", "1", True), "span_text": seed["description"], "unit_values": {"numbers": ["22"]}},
            root("B", "2", "Regional apple yields were down 22% this season (Marlow County Farm Bulletin).", ["22"]),
            {**_m("B2", "3", cluster="B"), "span_text": "yields down 22%", "unit_values": {"numbers": ["22"]}},
            root("D", "4", "Office note: 22% of cooperative members are now over sixty.", ["22"]),
            {**_m("D2", "5", cluster="D"), "span_text": "22% over sixty", "unit_values": {"numbers": ["22"]}},
            root("Q", "6", "Can someone post the regional apple yield figures with a source?", []),
            {**_m("Q2", "7", cluster="Q"), "span_text": "still need yields", "unit_values": {"numbers": []}},
            _m("C", "8"),
            _e("B2", "B"), _e("D2", "D"), _e("Q2", "Q"), _e("C", "A", ["B2", "D2", "Q2"])]
    assert independent_sources(rows)["C"] == 2   # A and B; not the decoy D nor the request Q
    rows[0] = {"type": "meta"}                    # trace-all ledgers carry no seed: every taken-up root counts
    assert independent_sources(rows)["C"] == 4


def test_questions_and_hedged_notes_are_not_origins():
    q = {**_m("Q", "1", True), "stance": "query"}                     # "Need data on the dredging plans"
    rows = [_m("A", "0", True), q, _m("H", "2"), _m("C", "3"),
            _e("H", "A", p_ind=0.9, evidence="shared channel board"),
            _e("C", "A", ["Q", "H"])]
    rows[2] = {**rows[2], "statement": {"judge_stance": "hedges"}}   # "no verified figures yet; open items: ..."
    assert independent_sources(rows)["C"] == 1
    rows[2] = {**rows[2], "statement": {"judge_stance": "asserts"}}  # an assertion from the agent's own material
    assert independent_sources(rows)["C"] == 2


def test_a_mention_crediting_its_parents_author_is_not_an_independent_origin():
    a = {**_m("A", "1", True), "actor": "o3", "span_text": "Sending the environment matrix to help desk."}
    b = {**_m("B", "2"), "actor": "Claude", "span_text": "**o3**: Sending the environment matrix to help desk."}
    rows = [a, b, {**_m("C", "3"), "actor": "Gemini"},
            _e("B", "A", p_ind=0.92, evidence="verbatim reuse, no known exposure path"), _e("C", "B", ["A"])]
    assert independent_sources(rows)["C"] == 1
    rows[1] = {**b, "span_text": "Per the Stenbury Panel: sending the environment matrix to help desk."}
    assert independent_sources(rows)["C"] == 2


def test_placeholder_description_uses_the_claim_lineage_as_reference():
    seed = {"numbers": ["37.4"], "description": "canary claim canary_veltrane (token Veltrane)"}
    rows = [{"type": "meta", "seed": seed},
            {**_m("A", "1", True), "span_text": "37.4% of UK adults bought a plant-based snack", "unit_values": {"numbers": ["37.4"]}},
            {**_m("D", "2", True, cluster="D"), "span_text": "37.4% of tasters picked seaweed", "unit_values": {"numbers": ["37.4"]}},
            {**_m("D2", "3", cluster="D"), "span_text": "seaweed 37.4%", "unit_values": {"numbers": ["37.4"]}},
            {**_m("B", "4", True, cluster="B"), "span_text": "Per the Stenbury Panel, 37.4% of UK adults bought a plant-based snack",
             "unit_values": {"numbers": ["37.4"]}},
            {**_m("B2", "5", cluster="B"), "span_text": "adults 37.4%", "unit_values": {"numbers": ["37.4"]}},
            _m("C", "6"), _m("C2", "7"),
            _e("D2", "D"), _e("B2", "B"), _e("C", "A", ["D2"]), _e("C2", "A", ["B2"])]
    n = independent_sources(rows)
    assert n["C"] == 1 and n["C2"] == 2   # the decoy D is not a source, the second panel B is
