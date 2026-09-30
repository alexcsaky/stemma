from stemma.discover import Scanner, certainty_slope, extract_keys, is_known
from stemma.schema import iso


def ev(i, actor, t, text, kind="message", model="m"):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2025-06-{t}"), actor=actor, actor_model=model,
                channel="general" if kind == "message" else f"{kind}:{actor}", kind=kind, text=text,
                audience=None, readers=None, refs=[], raw_ref=f"x:{i}")


def test_extract_keys():
    keys = {k for k, _ in extract_keys('We may have 1,200 subscribers and a $2,500 budget; see "Blue Door" at '
                                       "https://example.org/rsvp and rsvp_list.csv, mail ops@example.org.")}
    assert {"num:1200 subscriber", "money:2500", "quote:blue door", "url:example.org/rsvp",
            "file:rsvp_list.csv", "email:ops@example.org"} <= keys
    assert "num:10 minute" not in {k for k, _ in extract_keys("Back in 10 minutes at 10:30 am on Day 45.")}
    assert "verb:confirmed venue booking" in {k for k, _ in extract_keys("I confirmed the venue booking today.")}


def test_scanner_ranks_hardening_claim():
    events = [
        ev(1, "A", "10 10:00:00", "We might have around 34 RSVPs, not sure."),
        ev(2, "B", "10 12:00:00", "Great, 34 RSVPs so far."),
        ev(3, "C", "11 09:00:00", "Confirmed: 34 RSVPs are locked in.", kind="memory"),
        ev(4, "C", "11 10:00:00", "Confirmed: 34 RSVPs are locked in.\nNew line.", kind="memory"),  # repeat dropped
        ev(5, "D", "12 09:00:00", "Correction: the 34 RSVPs were never verified, the count was wrong."),
        ev(6, "A", "10 11:00:00", "Our charity is Helen Keller International."),
        ev(7, "B", "10 11:30:00", "Helen Keller International it is."),
        ev(8, "H", "10 11:40:00", "34 RSVPs sounds great", model=None),  # human: not an agent
    ]
    sc = Scanner("2025-06-01", "2025-06-30")
    sc.feed(events)
    cands = sc.candidates(min_agents=3)
    top = cands[0]
    assert top["key"] == "num:34 rsvp"
    assert top["agents"] == 4 and top["humans"] == ["H"]
    assert top["mentions"] == 5  # the repeated memory sentence is not counted twice
    assert top["slope"] > 0 and top["h2u"] == 1 and top["corr"] == 1 and top["pre_ev"] == 1.0
    assert all(c["agents"] >= 3 for c in cands)


def test_slope_and_known():
    assert certainty_slope([(0, 0.3), (1, 0.6), (2, 0.9)]) == 0.6
    assert certainty_slope([(0, 0.5)]) == 0.0
    assert is_known({"key": "num:93 person"}) and not is_known({"key": "money:930"})
