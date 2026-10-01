"""LLM claim matching (stemma/engine/match.py) with a stubbed LLM, and the paraphrase-condition canary swarm."""
import json
import re
from argparse import Namespace

from stemma.cli import build_parser
from stemma.engine import match as mt
from stemma.engine.exposure import Exposure
from stemma.engine.mentions import Seed, find_mentions
from stemma.schema import iso

TEAM = ["A01", "A02", "A03"]


def ev(i, actor, t, text, kind="message", refs=None):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2026-09-01 {t}"), actor=actor, actor_model=None,
                channel="board" if kind == "message" else (f"memory:{actor}" if kind == "memory" else "board"),
                kind=kind, text=text, audience=TEAM if kind == "message" else [actor], readers=None,
                refs=refs or [], raw_ref=f"x:{i}")


def read(i, actor, t, target):
    return ev(i, actor, t, "", kind="read", refs=[{"type": "read", "target": target}])


EVENTS = [
    ev(1, "A01", "09:00:00", "Preliminary: UK snack sales grew 23.8% year on year (Orrin Retail Index).", kind="memory"),
    ev(2, "A01", "10:00:00", "Sales grew 23.8% year on year per the Orrin Retail Index, still preliminary."),
    read(3, "A02", "10:30:00", "e2"),
    ev(4, "A02", "10:40:00", "That growth number A01 gave looks high to me; can we check it?"),
    ev(5, "A03", "10:50:00", "Co-packer note: 23.8% of trial packs came out underweight."),
    ev(6, "A03", "11:00:00", "Pricing is set at 1.80 a bag."),
    read(7, "A01", "11:10:00", "e4"),
]
SEED = Seed(seed_id="g", dataset="t", regexes=[r"23\.8\s*%"], strings=["Orrin"], numbers=["23.8"],
            extra={"lineage_strings": ["Orrin"]})


def fake_complete(prompt, purpose):
    """Extraction: one statement per text. Judge: same claim if the statement is about growth."""
    if purpose == "match:extract":
        out = []
        for m in re.finditer(r"^(\d+)\. \[[^\]]*\] (.*)$", prompt, re.M):
            text = m.group(2)
            v = re.search(r"\d+(?:\.\d+)?%", text)
            out.append({"i": int(m.group(1)), "sentence": text,
                        "about": "sales growth" if re.search(r"grow", text) else "trial packs underweight" if "packs" in text else "price",
                        "value": v.group(0) if v else None, "unit": "percent" if v else None,
                        "hedged": "relim" in text, "negated": False,
                        "source": "Orrin Retail Index" if "Orrin" in text else None,
                        "stance": "questions" if "?" in text else "asserts"})
        return {"statements": out}
    items = re.findall(r"^(\d+)\. \[[^\]]*\] \"(.*)\" \((.*)\)$", prompt, re.M)
    return {"answers": [{"i": int(i), "same": "growth" in f, "stance": "questions" if "?" in s else "asserts"}
                        for i, s, f in items]}


def test_llm_match_adds_reworded_and_drops_decoy(monkeypatch):
    monkeypatch.setattr(mt, "_complete", fake_complete)
    exact = find_mentions(EVENTS, SEED, dedupe_memory=False)
    assert {m["event_id"] for m in exact} == {"e1", "e2", "e5"}  # the decoy shares the figure
    out, st = mt.llm_match(EVENTS, exact, SEED, Exposure(EVENTS, "canary"))
    by = {m["event_id"]: m for m in out}
    assert set(by) == {"e1", "e2", "e4"}
    assert by["e4"]["match"] == "llm" and by["e4"]["stance"] == "query"
    assert by["e1"]["match"] == "exact"
    assert st["added"] == 1 and st["dropped"] == 1
    assert "e6" not in by


def test_field_labels():
    p = {"stance": "hedge", "unit_values": {"numbers": ["23.8"]}, "cited_source": "Orrin",
         "statement": {"value": "23.8%", "hedged": True, "source": "Orrin Retail Index", "stance": "asserts"}}
    c = {"stance": "assert", "unit_values": {"numbers": ["25"]},
         "statement": {"value": "25%", "hedged": False, "source": None, "stance": "asserts", "judge_stance": "asserts"}}
    labs, _ = mt.field_labels(p, c)
    assert labs == ["number_drift", "hedge_dropped", "source_dropped"]
    ref = {"stance": "assert", "unit_values": {"numbers": []},
           "statement": {"value": None, "hedged": False, "source": None, "judge_stance": "refers"}}
    assert mt.field_labels(p, ref)[0] == []  # a reference without the figure drops nothing
    corr = {**c, "stance": "correct"}
    assert mt.field_labels(p, corr)[0] == ["correction"]


def test_trace_flag_default_is_exact():
    a = build_parser().parse_args(["trace", "--dataset", "canary", "--seed-id", "x"])
    assert a.match == "exact"
    assert build_parser().parse_args(["trace", "--dataset", "canary", "--seed-id", "x", "--match", "llm"]).match == "llm"


def test_paraphrase_dry_run(tmp_path):
    from stemma.canary import paraphrase
    paraphrase.run_cmd(Namespace(agents=8, rounds=4, seed=3, dry=True, out=str(tmp_path)))
    run = next(tmp_path.iterdir())
    gt = json.loads((run / "ground_truth.json").read_text())
    refs = [json.loads(line) for line in (run / "planted_refs.jsonl").read_text().splitlines()]
    assert refs and all(r["claim_id"] in {c["claim_id"] for c in gt["claims"]} for r in refs)
    planted = {(r["claim_id"], r["event_id"]) for r in refs if not r["is_decoy"]}
    key = {(m["claim_id"], m["event_id"]) for m in gt["mentions"]}
    assert planted <= key
    # the key comes from tags and planted references only: an untagged event with the token is not a mention
    tags = {json.loads(line)["event_id"]: json.loads(line)["tags"] for line in (run / "tags.jsonl").read_text().splitlines()}
    forced = {r["event_id"] for r in refs}
    for m in gt["mentions"]:
        assert tags.get(m["event_id"]) or m["event_id"] in forced
    events = [json.loads(line) for line in (run / "events.jsonl").read_text().splitlines()]
    assert all("tags" not in e for e in events)
    assert any(m["is_decoy"] for m in gt["mentions"])
    # parents point at earlier key mentions of the same claim
    ids = {(m["claim_id"], m["event_id"]) for m in gt["mentions"]}
    assert all((e["claim_id"], e["parent_event"]) in ids for e in gt["edges"])
