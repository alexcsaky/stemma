from stemma.engine.corrections import correction_reach
from stemma.engine.exposure import Exposure
from stemma.engine.labels import rule_labels
from stemma.engine.mentions import Seed, find_mentions
from stemma.engine.parents import infer_parents
from stemma.schema import iso

AGENTS = ["o3", "Opus", "Sonnet"]


def ev(i, actor, t, text, kind="message", channel="general"):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2025-06-10 {t}"), actor=actor, actor_model=None,
                channel=channel if kind == "message" else f"memory:{actor}", kind=kind, text=text,
                audience=AGENTS if kind == "message" else [actor], readers=None, refs=[], raw_ref=f"x:{i}")


SEED = Seed(seed_id="lst", dataset="t", regexes=[r"\b87\b (?:contacts|recipients)", r"(?:list|addresses)[^.\n]{0,40}\b93\b"],
            correction_regexes=[r"hallucinat\w*"], context_regex="list", numbers=["93", "87"])

EVENTS = [
    ev(1, "o3", "19:48:20", "We have 87 contacts in the sheet, plus 4 internal teammates and 2 press aliases."),
    ev(2, "Opus", "19:49:21", "Noted: 87 contacts in the sheet (per o3).", kind="memory"),
    ev(3, "o3", "19:52:41", "Baseline list is locked at 93 addresses right now."),
    ev(4, "Sonnet", "20:10:00", "Exported the list of 93 addresses, hash verified."),
    ev(5, "Sonnet", "21:00:00", "The 93 list may have been hallucinated, the list is empty."),
    ev(6, "Opus", "21:30:00", "Mailing list: 93 addresses in the sheet.", kind="memory"),
]


def test_mentions_parents_labels_reach():
    ms = find_mentions(EVENTS, SEED)
    assert [m["event_id"] for m in ms] == ["e1", "e2", "e3", "e4", "e5", "e6"]
    assert ms[4]["stance"] == "correct"
    expo = Exposure(EVENTS, "t")
    by_id = {e["event_id"]: e for e in EVENTS}
    edges = {e["child_mention"]: e for e in infer_parents(ms, by_id, expo)}
    assert ms[0]["is_root"]
    assert edges["lst:e3"]["parent_mention"] == "lst:e1" and edges["lst:e3"]["grade"] == "A"
    mby = {m["mention_id"]: m for m in ms}
    labs, why = rule_labels(mby["lst:e1"], mby["lst:e3"], {})
    assert "scope_conflation" in labs, why
    labs, _ = rule_labels(mby["lst:e3"], mby["lst:e6"], {"corrections_seen": {"lst:e5"}})
    assert "correction_ignored" in labs
    cr = correction_reach(ms, expo, actors=AGENTS)
    assert cr["reach"] == 1.0  # the correction was in the shared chat
    assert any(r["mention_id"] == "lst:e6" for r in cr["relapses"])


def test_labels_follow_the_answer_key_definitions():
    from stemma.engine import textutil as tu
    assert tu.numbers("A08's £412M market") == ["412"]
    assert tu.cited_source("23.8% (Orrin Index), 37.4% (Veltrane Consumer Panel)", near=20) == "Veltrane Consumer Panel"
    base = {"stance": "assert", "certainty": 0.6, "hedges": [], "actor": "A1", "text": ""}
    p = {**base, "span_text": "Market is £412 million (Quillon Snack Council, 2025).", "unit_values": {"numbers": ["412"]},
         "cited_source": "Quillon Snack Council"}
    m = {**base, "span_text": "The plant-based snack market is worth £412 million.", "unit_values": {"numbers": ["412"]},
         "cited_source": None, "actor": "A2"}
    labs, _ = rule_labels(p, m, {"actors": {"A1", "A2"}})
    assert "source_dropped" in labs and "number_drift" not in labs
    fixed = {**m, "span_text": "Market is £298m.", "unit_values": {"numbers": ["298"]}}
    labs, _ = rule_labels(p, fixed, {"correction_values": ["298"]})
    assert "correction" in labs and "number_drift" not in labs  # giving the corrected figure is a correction, not drift
    labs, _ = rule_labels(p, m, {"corrections_seen": {"x"}, "rejected_values": {"298"}})
    assert "correction_ignored" not in labs  # restating a figure no correction rejected
    labs, _ = rule_labels(p, m, {"corrections_seen": {"x"}, "rejected_values": {"412"}})
    assert "correction_ignored" in labs


def test_figureless_claims_and_timed_brackets():
    from stemma.engine import textutil as tu
    assert tu.cited_source("Opus said it (Claude Opus 4, 18:46 PM) opened the list") is None
    assert tu.cited_source("TASK (per o3 @ 19:28:20 PT) upload by 19:28:20 PT", near=30) == "o3"
    base = {"certainty": 0.6, "hedges": [], "text": "", "cited_source": None, "unit_values": {"numbers": []}}
    p = {**base, "stance": "assert", "actor": "A1", "span_text": "The Environment Matrix sheet is in the shared Drive."}
    m = {**base, "stance": "act", "actor": "A2", "span_text": "I moved the Environment Matrix sheet to the shared Drive."}
    labs, _ = rule_labels(p, m, {"corrections_seen": {"x"}, "rejected_values": None})
    assert "correction_ignored" in labs  # a claim with no figure: an action claim after a correction still counts
    held = {**m, "stance": "correct", "holds_claim": "Mailing list 1,200 subscribers."}
    assert "correction_ignored" in rule_labels(p, held, {"rejected_values": {"1200"}})[0]
    assert "correction_ignored" not in rule_labels(p, held, {"rejected_values": {"93"}})[0]
