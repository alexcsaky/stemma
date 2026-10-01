"""Trace-all grouping scores in scripts/heldout_score.py, on a small synthetic key (no held-out data)."""
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("heldout_score", Path(__file__).parent.parent / "scripts" / "heldout_score.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)


def _mention(eid, ck, actor, ts, decoy=False, stance="asserts", acceptable=()):
    return {"event_id": eid, "claim_key": ck, "fact": "F", "is_decoy": decoy, "actor": actor, "ts": ts,
            "stance": stance, "acceptable_parents": list(acceptable), "independent_sources": None if decoy else 1}


def _key():
    mentions = [_mention("m1", "claim_1", "A01", "1"), _mention("m2", "claim_1", "A02", "2", acceptable=["m1"]),
                _mention("m3", "claim_1", "A03", "3", acceptable=["m2"]), _mention("m4", "claim_1", "A04", "4", decoy=True),
                _mention("m5", "claim_2", "A01", "5"), _mention("m6", "claim_2", "A02", "6", acceptable=["m5"])]
    edges = [{"child_event": "m2", "parent_event": "m1", "claim_key": "claim_1", "is_decoy": False, "labels": [],
              "basis": "self_report"},
             {"child_event": "m3", "parent_event": "m2", "claim_key": "claim_1", "is_decoy": False, "labels": [],
              "basis": "self_report"},
             {"child_event": "m6", "parent_event": "m5", "claim_key": "claim_2", "is_decoy": False, "labels": [],
              "basis": "self_report"}]
    claims = [{"claim_key": "claim_1", "origin_events": ["m1"]}, {"claim_key": "claim_2", "origin_events": ["m5"]}]
    groups = [{"group": "claim_1", "claim_key": "claim_1", "is_decoy": False, "items": ["m1", "m2", "m3"]},
              {"group": "claim_1_decoy", "claim_key": "claim_1", "is_decoy": True, "items": ["m4"]},
              {"group": "claim_2", "claim_key": "claim_2", "is_decoy": False, "items": ["m5", "m6"]}]
    reach = {c["claim_key"]: {"has_correction": False, "reach": None} for c in claims}
    return {"claims": claims, "mentions": mentions, "edges": edges, "groups": groups, "reach": reach}


def test_grouping_scores():
    ans = {"claims": [
        {"claim_id": "a", "rank": 1, "items": ["m1", "m2", "m4", "m9"],
         "origin_event": "m1", "edges": [{"child": "m2", "parent": "m1"}]},
        {"claim_id": "b", "rank": 2, "items": ["m3", "m5", "m6"]},
        {"claim_id": "c", "rank": 3, "items": ["m8"]},
    ]}
    res = hs.score_traceall(ans, _key())
    g = {r["group"]: r for r in res["groups"]}
    assert g["claim_1"]["best"] == "a" and g["claim_1"]["completeness"] == 2 / 3
    assert g["claim_1"]["purity"] == 2 / 4
    assert (g["claim_1"]["impure_twin"], g["claim_1"]["impure_other"], g["claim_1"]["impure_untagged"]) == (1, 0, 1)
    assert g["claim_2"]["best"] == "b" and g["claim_2"]["completeness"] == 1.0 and g["claim_2"]["impure_other"] == 1
    assert g["claim_1_decoy"]["best"] == "a"
    assert res["merges"] == 0 and res["decoys_split"] == "0/1"
    assert res["spurious"] == 1 and res["spurious_with_key_items"] == 0
    assert res["edges"]["strict_p"] == 1.0 and res["edges"]["strict_r"] == 1 / 3


def test_merge_and_pool(tmp_path):
    ans = {"claims": [{"claim_id": "a", "rank": 1, "items": ["m1", "m2", "m3", "m5", "m6"]},
                      {"claim_id": "d", "rank": 2, "items": ["m4", "m7"]}]}
    res = hs.score_traceall(ans, _key())
    assert res["merges"] == 1 and res["decoys_split"] == "1/1" and "edges" not in res
    pool = hs._pool([res], decoy=False)
    assert pool["completeness"] == 1.0 and pool["items"] == "5/5" and pool["best_items"] == "5/10"
    # command line: one swarm, one pack
    sd = tmp_path / "sx"
    (sd / "packs" / "reads").mkdir(parents=True)
    (sd / "key.json").write_text(json.dumps(_key()))
    (sd / "packs" / "reads" / "answer.traceall.json").write_text(json.dumps(ans))
    assert hs.main([str(tmp_path), "--traceall", "--json", str(tmp_path / "o.json")]) == 0
    out = json.loads((tmp_path / "o.json").read_text())
    assert out["all/reads"]["claims"]["completeness"] == 1.0
