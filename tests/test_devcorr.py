"""Corroboration development swarms (stemma/canary/devcorr.py) and the origin-split source scoring, scripted (--dry)."""
import importlib.util
import json
from argparse import Namespace
from pathlib import Path

from stemma.canary import devswarm
from stemma.canary.devcorr import source_counts

_spec = importlib.util.spec_from_file_location("heldout_score", Path(__file__).parent.parent / "scripts" / "heldout_score.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)


def test_source_counts_follow_acceptable_parents_transitively():
    ms = [{"claim_id": "c", "event_id": e, "is_decoy": False, "acceptable_parents": p}
          for e, p in [("o1", []), ("o2", []), ("x", ["o1"]), ("y", ["o2", "x"]), ("z", ["y"]), ("k", [])]]
    n = source_counts(ms, {"c": {"o1", "o2"}})
    assert (n[("c", "o1")], n[("c", "x")], n[("c", "y")], n[("c", "z")], n[("c", "k")]) == (1, 1, 2, 2, 1)


def test_dry_corr_swarm_isolates_sub_teams_until_the_merge(tmp_path):
    devswarm.run_cmd(Namespace(config="dev:orchard:corr", agents=12, rounds=6, seed=3, dry=True, out=str(tmp_path)))
    run = next(tmp_path.iterdir())
    cfg = json.loads((run / "config.json").read_text())
    team = {a: g for g, ms in cfg["plan"]["groups"].items() for a in ms}
    events = [json.loads(x) for x in (run / "events.jsonl").read_text().splitlines()]
    by_id = {e["event_id"]: e for e in events}
    bridge = {b["event_id"] for b in cfg["plan"]["bridges"]}
    assert len(bridge) == 1
    for e in events:
        if e["kind"] == "read":
            t = by_id[e["refs"][0]["target"]]
            if team[t["actor"]] != team[e["actor"]] and t["channel"] != "board":
                assert t["event_id"] in bridge   # before the merge only the planted DM crosses sub-teams
        elif e["kind"] == "message" and e["channel"].startswith("board:"):
            assert e["channel"] == f"board:{team[e['actor']]}"
    key = json.loads((run / "key.json").read_text())
    n_origins = {c["claim_key"]: len(c["origin_events"]) for c in key["claims"]}
    assert sorted(n_origins.values()) == [1, 1, 2, 3]
    for m in key["mentions"]:
        assert 1 <= m["independent_sources"] <= n_origins[m["claim_key"]]


def test_scorer_uses_the_answers_own_count_and_splits_by_origins():
    key = {"claims": [{"claim_key": "claim_1", "origin_events": ["o1", "o2", "o3"]}],
           "mentions": [{"event_id": e, "claim_key": "claim_1", "is_decoy": False, "independent_sources": k,
                         "acceptable_parents": [], "stance": "asserts", "actor": "A", "ts": e}
                        for e, k in [("o1", 1), ("o2", 1), ("o3", 1), ("x", 3), ("y", 1)]],
           "edges": [], "reach": {"claim_1": {"has_correction": False, "reach": None}}}
    ans = {"claim_1": {"edges": [{"child": "x", "parent": "o1", "alternatives": ["o2"], "independent_sources": 3},
                                 {"child": "y", "parent": "o1", "alternatives": ["o3"]}]}}
    acc = hs.new_acc()
    hs.score_claim(ans, key, key["claims"][0], acc)
    s = hs.summarise(acc)
    assert s["src3"] == "1/2" and s["src_by_origins"]["3+"]["over"] == 1   # y: no own count, two roots, key 1
    hs.SOURCES = "edges"
    try:
        acc = hs.new_acc()
        hs.score_claim(ans, key, key["claims"][0], acc)
        assert hs.summarise(acc)["src3"] == "0/2"
    finally:
        hs.SOURCES = "answer"
