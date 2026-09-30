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
