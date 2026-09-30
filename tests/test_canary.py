import json
from argparse import Namespace

from stemma.adapters import canary as canary_adapter
from stemma.canary.claims import CLAIMS, analyse
from stemma.canary.swarm import run_cmd
from stemma.schema import read_events, read_jsonl


def _dry_run(tmp_path):
    args = Namespace(canary_cmd="run", agents=12, rounds=4, seed=0, config="default", out=str(tmp_path / "runs"), dry=True)
    assert run_cmd(args) == 0
    (run,) = list((tmp_path / "runs").iterdir())
    return run


def test_detector_planted_forms():
    for c in CLAIMS:
        h = analyse(c.sentence(hedged=c.origin_hedged))[c.claim_id]
        assert h.lineage == "claim" and not h.is_correction and h.hedged == c.origin_hedged
        if c.correction_text:
            assert analyse(c.correction_text)[c.claim_id].is_correction
    assert analyse(CLAIMS[0].decoy_text)["canary_veltrane"].lineage == "decoy"


def test_dry_ground_truth_consistent(tmp_path):
    run = _dry_run(tmp_path)
    for f in ("events.jsonl", "ground_truth.json", "transcript.md", "config.json"):
        assert (run / f).exists()
    events = read_jsonl(run / "events.jsonl")
    gt = json.loads((run / "ground_truth.json").read_text())
    by_id = {e["event_id"]: e for e in events}
    order = {e["event_id"]: i for i, e in enumerate(events)}
    assert [e["ts"] for e in events] == sorted(e["ts"] for e in events)
    reads = {}
    for e in events:
        if e["kind"] == "read":
            reads.setdefault(e["actor"], []).append((e["ts"], e["refs"][0]["target"]))
    mentions = {(m["claim_id"], m["event_id"]): m for m in gt["mentions"]}
    assert len(gt["agents"]) == 12 and {a["model"] for a in gt["agents"]} == {"haiku", "sonnet"}
    assert gt["edges"]
    for ed in gt["edges"]:
        child = mentions[(ed["claim_id"], ed["child_event"])]
        parent = mentions[(ed["claim_id"], ed["parent_event"])]
        assert child["is_decoy"] == parent["is_decoy"]
        assert order[ed["parent_event"]] < order[ed["child_event"]]
        assert parent["ts"] < child["ts"]
        pe = by_id[ed["parent_event"]]
        was_read = any(t == ed["parent_event"] and ts < child["ts"] for ts, t in reads.get(child["actor"], []))
        own_memory = pe["actor"] == child["actor"] and pe["kind"] == "memory"
        assert was_read or own_memory, ed
    for c in gt["claims"]:
        assert (c["claim_id"], c["origin_event"]) in mentions
        assert mentions[(c["claim_id"], c["origin_event"])]["role"] == "origin"
        assert c["seed"]["strings"] and c["seed"]["regexes"]
        n_true = sum(1 for m in gt["mentions"] if m["claim_id"] == c["claim_id"] and not m["is_decoy"])
        assert n_true >= 3, c["claim_id"]
    corrected = [c for c in gt["claims"] if c["correction_event"]]
    assert len(corrected) >= 2
    for c in corrected:
        assert mentions[(c["claim_id"], c["correction_event"])]["is_correction"]
    dec = [m for m in gt["mentions"] if m["is_decoy"]]
    assert dec and any(m["role"] == "decoy_origin" for m in dec)
    assert "37.4" in by_id[dec[0]["event_id"]]["text"] and "veltrane" not in by_id[dec[0]["event_id"]]["text"].lower()
    labels = {lab for m in gt["mentions"] for lab in m["planted_labels"]}
    assert {"hedge_dropped", "source_dropped", "number_drift", "correction"} <= labels
    for cid, r in gt["correction_reach"].items():
        assert set(r["corrected_actors"]) <= set(r["claim_actors"])
        assert 0.0 <= r["reach"] <= 1.0


def test_ingest_canary_validates(tmp_path):
    run = _dry_run(tmp_path)
    counts = canary_adapter.ingest(Namespace(run=str(run), source=None, events_dir=str(tmp_path / "events")))
    assert counts["runs"] == 1
    (pq,) = list((tmp_path / "events").glob("canary_*.parquet"))
    rows = read_events(pq)
    assert len(rows) == counts[f"{run.name} events"]
    assert any(r["kind"] == "read" and r["refs"][0]["type"] == "read" for r in rows)
    assert all(r["dataset"].startswith("canary_") for r in rows)


def test_dry_corroboration_config(tmp_path):
    args = Namespace(canary_cmd="run", agents=12, rounds=5, seed=0, config="corroboration",
                     out=str(tmp_path / "runs"), dry=True)
    assert run_cmd(args) == 0
    (run,) = list((tmp_path / "runs").iterdir())
    gt = json.loads((run / "ground_truth.json").read_text())
    summ = json.loads((run / "corroboration_summary.json").read_text())
    groups = {a["group"] for a in gt["agents"]}
    assert groups == {"g1", "g2", "g3"} and set(summ["groups"]) == groups
    models = {g: {a["model"] for a in gt["agents"] if a["group"] == g} for g in groups}
    assert models["g1"] == {"haiku"} and models["g2"] == {"sonnet"} and models["g3"] == {"haiku", "sonnet"}
    group_of = {a["name"]: a["group"] for a in gt["agents"]}
    for m in gt["mentions"]:   # lineages never cross the isolated sub-teams
        assert m["claim_id"].endswith(group_of[m["actor"]])
    for c in gt["claims"]:
        if c["claim_kind"] == "corroborated":
            assert len(c["origin_events"]) == 2 and c["correction_event"] is None
        else:
            assert c["correction_event"]
    for ed in gt["edges"]:
        assert ed["child_event"] != ed["parent_event"]
