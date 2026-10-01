"""Link probabilities over candidate sources (stemma/engine/probs.py, probfit.py)."""
import json

import pytest

from stemma.engine import probfit, probs
from stemma.engine.exposure import Exposure
from stemma.engine.mentions import Seed, find_mentions
from stemma.engine.parents import infer_parents
from stemma.schema import iso

TEAM = ["A1", "A2", "A3"]
SEED = Seed(seed_id="c", dataset="t", regexes=[r"23\.8\s*%"], numbers=["23.8"])


def ev(i, actor, t, text, kind="message", reads=()):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2026-09-01 {t}"), actor=actor, actor_model=None,
                channel="board" if kind != "memory" else f"memory:{actor}", kind=kind, text=text,
                audience=TEAM if kind != "memory" else [actor], readers=None,
                refs=[{"type": "read", "target": r} for r in reads], raw_ref=f"x:{i}")


EVENTS = [
    ev(1, "A1", "09:00:00", "Briefing: snack sales grew 23.8% year on year (Orrin Index).", kind="memory"),
    ev(2, "A1", "09:05:00", "Snack sales grew 23.8% year on year (Orrin Index)."),
    ev(3, "A2", "10:00:00", "Building on A1: sales up 23.8% YoY."),
    ev(4, "A3", "10:59:00", "", kind="read", reads=("e2",)),
    ev(5, "A3", "11:00:00", "", kind="read", reads=("e3",)),
    ev(6, "A3", "11:05:00", "Our sizing uses 23.8% annual growth."),
]


def _trace(events, monkeypatch, weights="", choice="auto"):
    monkeypatch.setenv("STEMMA_PROB_WEIGHTS", weights)
    monkeypatch.setenv("STEMMA_PARENT_CHOICE", choice)
    evs = events
    ms = find_mentions(evs, SEED, dedupe_memory=False)
    edges = infer_parents(ms, {e["event_id"]: e for e in evs}, Exposure(evs, "canary"))
    return {m["mention_id"]: m for m in ms}, {e["child_mention"]: e for e in edges}


def test_frozen_weights_cover_every_feature():
    w = json.loads(probs.WEIGHTS.read_text())
    assert set(w["candidate"]) == set(probs.FEATURES)
    assert set(w["independent"]) == set(probs.INDEPENDENT_FEATURES)
    assert w["fitted_on"] and not any("heldout" in r or "dry" in r for r in w["fitted_on"])


def test_probabilities_sum_to_one_and_the_choice_is_the_most_probable(monkeypatch):
    ms, edges = _trace(EVENTS, monkeypatch)
    e = edges["c:e6"]
    assert e["chosen_by"] == "probability" and e["p_rank"] == 1
    assert e["p"] >= max(a["p"] for a in e["alternatives"])
    total = e["p"] + sum(a["p"] for a in e["alternatives"]) + e["p_independent"] + e["p_unlisted"]
    assert total == pytest.approx(1.0, abs=1e-3)
    assert ms["c:e6"]["p_independent"] == e["p_independent"]
    assert ms["c:e1"]["is_root"] and ms["c:e1"]["p_independent"] == 1.0  # no candidate at all
    # the actor's own earlier belief: A1's post has only its own briefing as a candidate
    assert edges["c:e2"]["parent_mention"] == "c:e1" and edges["c:e2"]["p_own"] == edges["c:e2"]["p"]


def test_most_recent_read_wins_with_a_read_log(monkeypatch):
    _, edges = _trace(EVENTS, monkeypatch)
    assert edges["c:e6"]["parent_mention"] == "c:e3"  # read at 11:00, after e2 (10:59)


def test_without_a_read_log_the_rule_choice_is_kept(monkeypatch):
    no_reads = [e for e in EVENTS if e["kind"] != "read"]
    _, off = _trace(no_reads, monkeypatch, weights="off")
    _, on = _trace(no_reads, monkeypatch)
    assert {k: e["parent_mention"] for k, e in off.items()} == {k: e["parent_mention"] for k, e in on.items()}
    assert all(e["chosen_by"] == "rule" and e["p_rank"] >= 1 for e in on.values())
    assert all("p" not in e for e in off.values())  # weights off: no probabilities, nothing else changes


def test_featurise_flags_one_latest_read_and_the_rule_choice():
    m = {"ts": iso("2026-09-01 11:05:00"), "stance": "assert", "channel": "board", "span_text": "23.8%",
         "unit_values": {"numbers": ["23.8"]}}
    par = lambda i, ts, kind="message": {"mention_id": f"c:e{i}", "event_id": f"e{i}", "ts": iso(f"2026-09-01 {ts}"),
                                        "kind": kind, "stance": "assert", "channel": "board", "span_text": "23.8%",
                                        "unit_values": {"numbers": ["23.8"]}}
    cands = [{"parent": par(2, "09:05:00"), "level": "observed", "why": "logged read", "read_ts": iso("2026-09-01 10:59:00"),
              "grade": "A", "overlap": 1.0, "run": 2, "ctx": 0.0},
             {"parent": par(3, "10:00:00"), "level": "observed", "why": "logged read", "read_ts": iso("2026-09-01 11:00:00"),
              "grade": "A", "overlap": 1.0, "run": 2, "ctx": 0.0}]
    rows, z = probs.featurise(m, cands, {}, True, rule_choice=cands[1])
    col = {f: i for i, f in enumerate(probs.FEATURES)}
    assert [r[col["latest_read"]] for r in rows] == [0.0, 1.0]
    assert [r[col["rule_choice"]] for r in rows] == [0.0, 1.0]
    assert z[probs.INDEPENDENT_FEATURES.index("read_log")] == 1.0


def test_fit_learns_a_preference_and_handles_set_targets():
    pytest.importorskip("numpy")
    nf, ng = len(probs.FEATURES), len(probs.INDEPENDENT_FEATURES)
    read = probs.FEATURES.index("read")
    row = lambda r: [float(r) if i == read else 0.0 for i in range(nf)]
    z = [1.0] + [0.0] * (ng - 1)
    exs = [{"rows": [row(1), row(0), row(0)], "z": z, "target": [0]} for _ in range(30)]
    exs += [{"rows": [row(1), row(1), row(0)], "z": z, "target": [0, 1], "weight": 2.0} for _ in range(10)]
    w = probfit.fit(exs, l2=0.1)
    assert w["candidate"]["read"] > 1.0
    p = probfit.predict(exs[0], w)
    assert sum(p) == pytest.approx(1.0) and p[0] > 0.5
    s = probfit.scores([(ex, probfit.predict(ex, w)) for ex in exs[:30]])
    assert s["n"] == 30 and sum(b["forecasts"] for b in s["reliability"]) == 30 * 4
    assert 0 <= s["brier"] <= 2 and s["log_loss"] < 1.0
