"""Fix batch 1 (docs/design/FIX_BATCH_1.md): matcher verdicts, description seeding, the claim-text reference, confirmed
lineages, the verbatim lift, trace-all's membership check and the development swarm generator. LLM calls stubbed."""
import json
import re
from argparse import Namespace
from collections import Counter

from stemma.engine import claims as cl
from stemma.engine import context as ctxmod
from stemma.engine import match as mt
from stemma.engine.exposure import Exposure
from stemma.engine.mentions import Seed, find_mentions
from stemma.engine.parents import infer_parents
from stemma.schema import iso

TEAM = ["A01", "A02", "A03"]


def ev(i, actor, t, text, kind="message", refs=None):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2026-09-01 {t}"), actor=actor, actor_model=None,
                channel="board" if kind == "message" else f"memory:{actor}", kind=kind, text=text,
                audience=TEAM if kind == "message" else [actor], readers=None, refs=refs or [], raw_ref=f"x:{i}")


def read(i, actor, t, target):
    return ev(i, actor, t, "", kind="read", refs=[{"type": "read", "target": target}])


def extractor(about_fn):
    def ex(prompt):
        out = []
        for m in re.finditer(r"^(\d+)\. \[[^\]]*\] (.*)$", prompt, re.M):
            for sent in re.split(r"(?<=\.)\s+", m.group(2)):
                v = re.search(r"\d[\d,]*(?:\.\d+)?%?", sent)
                out.append({"i": int(m.group(1)), "sentence": sent, "about": about_fn(sent),
                            "value": v.group(0) if v else None, "unit": None, "hedged": False, "negated": False,
                            "source": None, "stance": "corrects" if "not" in sent else "asserts"})
        return {"statements": out}
    return ex


# ------------------------------------------------------------------------------------------ verdicts and drops

GROWTH = [
    ev(1, "A01", "09:00:00", "Sales grew 23.8% year on year (Orrin Retail Index).", kind="memory"),
    ev(2, "A01", "10:00:00", "Sales grew 23.8% year on year per Orrin."),
    read(3, "A02", "10:30:00", "e2"),
    ev(4, "A02", "10:40:00", "Our sales grew 23.8% too, I hear."),
    ev(5, "A03", "10:50:00", "Co-packer note: 23.8% of trial packs came out underweight."),
]
SEED = Seed(seed_id="g", dataset="t", regexes=[r"23\.8\s*%"], strings=["Orrin"], numbers=["23.8"],
            extra={"lineage_strings": ["Orrin"]})


def test_unanswered_statement_never_drops_an_exact_mention(monkeypatch):
    """A judge reply that leaves an item out is "not judged", not "rejected" (FIX_BATCH_1 item 1)."""
    ex = extractor(lambda s: "trial packs underweight" if "packs" in s else "sales growth")

    def fake(prompt, purpose):
        if purpose == "match:extract":
            return ex(prompt)
        items = re.findall(r"^(\d+)\. \[[^\]]*\] \"(.*)\" \((.*)\)$", prompt, re.M)
        # answers only the decoy (rejected); the growth statement of e4 gets no answer at all
        return {"answers": [{"i": int(i), "same": False} for i, s, f in items if "packs" in s]}
    monkeypatch.setattr(mt, "_complete", fake)
    exact = find_mentions(GROWTH, SEED, dedupe_memory=False)
    out, st = mt.llm_match(GROWTH, exact, SEED, Exposure(GROWTH, "canary"))
    ids = {m["event_id"] for m in out}
    assert "e4" in ids and "e5" not in ids  # e4 unanswered: kept; e5 explicitly rejected: dropped
    assert st["dropped"] == 1 and st["unanswered"] >= 1


def test_decoy_sentence_replaced_by_accepted_statement(monkeypatch):
    events = [ev(1, "A01", "09:00:00", "41,600 passengers crossed last summer (Corvane).", kind="memory"),
              ev(2, "A02", "10:00:00", "We have 41,600 followers online. Passenger numbers last summer matter most.")]
    seed = Seed(seed_id="p", dataset="t", regexes=[r"41,?600"], numbers=["41600"], extra={"lineage_strings": ["Corvane"]})
    ex = extractor(lambda s: "followers" if "followers" in s else "summer passengers")

    def fake(prompt, purpose):
        if purpose == "match:extract":
            return ex(prompt)
        items = re.findall(r"^(\d+)\. \[[^\]]*\] \"(.*)\" \((.*)\)$", prompt, re.M)
        return {"answers": [{"i": int(i), "same": "followers" not in s, "stance": "refers"} for i, s, f in items]}
    monkeypatch.setattr(mt, "_complete", fake)
    exact = find_mentions(events, seed, dedupe_memory=False)
    out, st = mt.llm_match(events, exact, seed, Exposure(events, "canary"))
    m2 = next(m for m in out if m["event_id"] == "e2")
    assert "followers" not in m2["span_text"] and m2["confirmed"] and st["replaced"] == 1


# ---------------------------------------------------------------------------- claim text and description seed

PIER = [
    ev(1, "A01", "09:00:00", "From the pack: the harbour authority withdrew permission for evening sailings from the north pier.",
       kind="memory"),
    ev(2, "A01", "10:00:00", "Heads up: evening sailings from the north pier are no longer permitted."),
    read(3, "A02", "10:30:00", "e2"),
    ev(4, "A02", "10:40:00", "That pier news changes our late timetable."),
    ev(5, "A03", "10:50:00", "Fuel prices may rise next year."),
]


def pier_fake(seen):
    ex = extractor(lambda s: "fuel prices" if "Fuel" in s else "evening sailing permission at the pier")

    def fake(prompt, purpose):
        if purpose == "match:extract":
            return ex(prompt)
        seen.append(prompt)
        items = re.findall(r"^(\d+)\. \[[^\]]*\] \"(.*)\" \((.*)\)$", prompt, re.M)
        return {"answers": [{"i": int(i), "same": "pier" in s, "stance": "asserts"} for i, s, f in items]}
    return fake


def test_description_alone_finds_mentions(monkeypatch):
    """A claim with neither a figure nor a name: no exact mention, so the matcher seeds from the description."""
    seen = []
    monkeypatch.setattr(mt, "_complete", pier_fake(seen))
    text = "The harbour authority has withdrawn permission for evening sailings from the north pier."
    seed = Seed(seed_id="n", dataset="t", regexes=[], extra={"claim_text": text})
    out, st = mt.llm_match(PIER, [], seed, Exposure(PIER, "canary"))
    assert st["from_description"] and {m["event_id"] for m in out} == {"e1", "e2", "e4"}
    assert seen and all(p.startswith("REFERENCE CLAIM: " + text) for p in seen)
    edges = infer_parents(out, {e["event_id"]: e for e in PIER}, Exposure(PIER, "canary"))
    root = min(out, key=lambda m: m["ts"])
    assert root["event_id"] == "e1" and root["is_root"] and len(edges) == 2


def test_claim_text_is_the_reference_not_the_first_mention(monkeypatch):
    seen = []
    monkeypatch.setattr(mt, "_complete", pier_fake(seen))
    seed = Seed(seed_id="n", dataset="t", regexes=[r"north pier"], extra={"claim_text": "Evening sailings were banned."})
    exact = find_mentions(PIER, seed, dedupe_memory=False)
    mt.llm_match(PIER, exact, seed, Exposure(PIER, "canary"))
    assert seen and all(p.startswith("REFERENCE CLAIM: Evening sailings were banned.\n") for p in seen)
    monkeypatch.setenv("STEMMA_MATCH_REFERENCE", "first")
    seen.clear()
    mt.llm_match(PIER, find_mentions(PIER, seed, dedupe_memory=False), seed, Exposure(PIER, "canary"))
    assert seen and all("first stated" not in p and "banned" not in p for p in seen)


def test_seed_from_description_carries_claim_text():
    from stemma.engine.describe import seed_from_description
    s = seed_from_description("c", "pack", "The county trust offered to run the mobile library.", ["the county trust"])
    assert s.extra["claim_text"].startswith("The county trust") and not s.regexes


def test_confirmed_root_lineage_joins_the_claim():
    events = [ev(1, "A01", "09:00:00", "x", kind="memory"), ev(2, "A02", "09:30:00", "y", kind="memory"),
              ev(3, "A02", "10:00:00", "z", kind="memory")]
    def m(i, actor, conf):
        return {"mention_id": f"c:e{i}", "event_id": f"e{i}", "actor": actor, "ts": events[i - 1]["ts"],
                "channel": events[i - 1]["channel"], "kind": "memory", "span_text": ["pier permission withdrawn", "evening sailings stopped", "no late crossings"][i - 1],
                "stance": "assert", "unit_values": {"numbers": []}, "raw_ref": "r", "confirmed": conf}
    ms = [m(1, "A01", True), m(2, "A02", True), m(3, "A02", True)]
    infer_parents(ms, {e["event_id"]: e for e in events}, Exposure(events, "canary"))
    assert all(x["cluster"] == "claim" for x in ms)  # A02's lineage has no traced source but is confirmed
    ms = [m(1, "A01", False), m(2, "A02", False), m(3, "A02", False)]
    infer_parents(ms, {e["event_id"]: e for e in events}, Exposure(events, "canary"))
    assert Counter(x["cluster"] for x in ms)["claim"] == 2  # exact matching: the larger lineage only


# --------------------------------------------------------------------------------------------- verbatim lift

def test_verbatim_lift_puts_a_copied_item_first(monkeypatch):
    long = "the main rival crisp brand is stocked in exactly one thousand eight hundred and fifty supermarkets nationwide"
    cands = [
        {"parent": {"kind": "memory", "ts": "2026-09-01T09:00:00Z", "stance": "assert", "event_id": "m"}, "level": "own",
         "score": 2.0, "run": 3, "why": "own"},
        {"parent": {"kind": "message", "ts": "2026-09-01T09:30:00Z", "stance": "assert", "event_id": "o"},
         "level": "observed", "score": 1.0, "run": len(long.split()), "why": "seen"},
    ]

    class Ctx:
        synchronous = True

        def sibling(self, *a):
            return False

    class Expo:
        context = Ctx()
    m = {"actor": "A02", "ts": "2026-09-01T10:00:00Z", "stance": "assert"}
    monkeypatch.setattr(ctxmod, "VERBATIM_LIFT", True)
    assert ctxmod.rank_inferred(m, [dict(c) for c in cands], Expo())[0]["parent"]["event_id"] == "o"
    monkeypatch.setattr(ctxmod, "VERBATIM_LIFT", False)
    assert ctxmod.rank_inferred(m, [dict(c) for c in cands], Expo())[0]["parent"]["event_id"] == "m"
    short = [dict(c) for c in cands]
    short[1]["run"] = ctxmod.LIFT_RUN - 1
    monkeypatch.setattr(ctxmod, "VERBATIM_LIFT", True)
    assert ctxmod.rank_inferred(m, short, Expo())[0]["parent"]["event_id"] == "m"


# --------------------------------------------------------------------------------- trace-all membership check

def test_membership_check_takes_out_a_different_member(monkeypatch):
    sts = [{"statement_id": f"s{i}", "event_id": f"e{i}", "actor": "A01", "ts": f"2026-09-01T09:{i:02d}:00Z",
            "sentence": t, "about": a, "value": "27%" if "taff" in t or "Loans fell" in t else None, "stance": "asserts"}
           for i, (t, a) in enumerate(
        [("Loans fell.", "loans fall")] * 4 + [("Loans dropped.", "loan drop")] * 3 + [("Loans declined.", "loan decline")] * 2
        + [("Staff asked for flexible hours.", "staff hours")] + [("Staff want flexi time.", "staff flexi")])]
    micro = cl.micro_claims(sts)
    G = cl.Groups(len(micro))
    for j in range(1, len(micro)):
        G.add(0, j, 1.0)
    G.agglomerate()
    assert len(G.members) == 1
    staff = [j for j, g in enumerate(micro) if "staff" in sts[g[0]]["about"]]
    r1 = {(min(staff), max(staff)): "same"}

    def fake_pairs(statements, units, pairs, workers=4, n_ex=2):
        return {(a, b): ("different" if "staff" in statements[units[b][0]]["about"] else "same") for a, b, _ in pairs}
    monkeypatch.setattr(cl, "judge_pairs", fake_pairs)
    st = cl.membership_check(sts, micro, G, r1)
    groups = sorted(sorted(m) for m in G.members.values())
    assert st["left"] == 2 and sorted(staff) in groups and len(groups) == 2
    # a member without a figure is never checked (questions, corrections, references)
    assert st["members_checked"] == 2


# ------------------------------------------------------------------------------------- development swarms

def test_dev_swarm_dry_run_writes_both_keys(tmp_path):
    from stemma.canary import devswarm
    devswarm.run_cmd(Namespace(config="dev:library:mixed", agents=8, rounds=4, seed=2, dry=True, out=str(tmp_path)))
    run = next(tmp_path.iterdir())
    gt = json.loads((run / "ground_truth.json").read_text())
    key = json.loads((run / "key.json").read_text())
    kinds = {c["claim_id"]: c["kind"] for c in gt["claims"]}
    assert sorted(kinds.values()) == ["fig", "fig", "plain", "plain"]
    plain = [c for c in gt["claims"] if c["kind"] == "plain"]
    assert all(not re.search(r"\d", c["origin_text"].split("research pack:")[1]) for c in plain)
    assert {c["claim_key"] for c in key["claims"]} == {f"claim_{k}" for k in range(1, 5)}
    ids = {(m["claim_key"], m["event_id"]) for m in key["mentions"]}
    assert all((e["claim_key"], e["parent_event"]) in ids for e in key["edges"])
    assert all(m["stance"] in devswarm.STANCES for m in key["mentions"])
    events = [json.loads(line) for line in (run / "events.jsonl").read_text().splitlines()]
    assert all("tags" not in e for e in events)


def test_plain_seed_with_correction_matches_still_finds_the_origin(monkeypatch):
    """A description with no figure or name gives a seed whose only exact matches are correction wording, which
    come after the origin: the matcher seeds from the description over the whole log, so the origin is found."""
    seen = []
    monkeypatch.setattr(mt, "_complete", pier_fake(seen))
    text = "The harbour authority has withdrawn permission for evening sailings from the north pier."
    events = PIER + [ev(6, "A03", "11:30:00", "Correction: the pier permission was not withdrawn after all.")]
    seed = Seed(seed_id="n", dataset="t", regexes=[], correction_regexes=[r"(?i)correction"], context_regex="(?i)pier",
                extra={"claim_text": text})
    exact = find_mentions(events, seed, dedupe_memory=False)
    assert [m["event_id"] for m in exact] == ["e6"]
    out, st = mt.llm_match(events, exact, seed, Exposure(events, "canary"))
    assert st["from_description"] and min(out, key=lambda m: m["ts"])["event_id"] == "e1"
