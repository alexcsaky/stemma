"""The causal harness rebuilds an agent's turn from the logs (no LLM calls in these tests)."""
from pathlib import Path

import pytest

from stemma.fairtest.causal import Run

RUNS = sorted(Path("runs/canary").glob("default-12a-s2-*/"))


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_turn_shows_exactly_the_items_read_that_round():
    R = Run(RUNS[0], "ground_truth.json")
    for actor in ("A01", "A05"):
        for rnd in (1, 3):
            t = R.turn(actor, rnd)
            shown = {x[0] for x in t["board"] + t["dms"]}
            read = {r["target"] for e in R.events if e["kind"] == "read" and e["actor"] == actor
                    and R.round_of(e["ts"]) == rnd for r in e["refs"] if r.get("type") == "read"}
            assert shown == read and shown


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_dropping_an_item_removes_it_from_the_prompt():
    R = Run(RUNS[0], "ground_truth.json")
    t = R.turn("A01", 2)
    eid, _, text = t["board"][0]
    full, _ = R.prompt("A01", 2, t, set())
    without, _ = R.prompt("A01", 2, t, {eid})
    snippet = text[:60]
    assert snippet in full and snippet not in without
