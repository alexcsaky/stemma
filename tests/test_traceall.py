"""Tracing every claim without seeds (stemma/engine/claims.py, stemma/engine/traceall.py), with a stubbed LLM."""
import json
from collections import Counter, defaultdict
import re
from argparse import Namespace

from stemma.cli import build_parser
from stemma.engine import claims as cl
from stemma.engine import match as mt
from stemma.engine import traceall as ta
from stemma.schema import iso, read_jsonl

TEAM = ["A01", "A02", "A03"]


def ev(i, actor, t, text, kind="message", refs=None):
    return dict(event_id=f"e{i}", dataset="t", ts=iso(f"2026-09-01 {t}"), actor=actor, actor_model=None,
                channel="board" if kind == "message" else f"memory:{actor}", kind=kind, text=text,
                audience=TEAM if kind == "message" else [actor], readers=None, refs=refs or [], raw_ref=f"x:{i}")


def read(i, actor, t, target):
    return ev(i, actor, t, "", kind="read", refs=[{"type": "read", "target": target}])


EVENTS = [
    ev(1, "A01", "09:00:00", "Preliminary: UK snack sales grew 23.8% year on year (Orrin Retail Index).", kind="memory"),
    ev(2, "A01", "10:00:00", "Sales grew 23.8% year on year per the Orrin Retail Index, still preliminary."),
    read(3, "A02", "10:30:00", "e2"),
    ev(4, "A02", "10:40:00", "Sales growth is 23.8% a year."),
    ev(5, "A03", "10:50:00", "Co-packer note: 23.8% of trial packs came out underweight."),
    read(6, "A03", "10:55:00", "e4"),
    ev(7, "A03", "11:00:00", "Correction: sales growth was 12.0%, not 23.8%."),
    read(8, "A02", "11:05:00", "e5"),
    ev(9, "A02", "11:10:00", "The trial packs were underweight in 23.8% of cases."),
    ev(10, "A01", "11:20:00", "The growth figure equals the underweight rate, which looks like a copy."),
]


def about_of(text):
    if "equals" in text:
        return "UK snack sales growth matching share of trial packs underweight"
    if re.search(r"gr[eo]w", text):
        return "UK snack sales growth year on year"
    if "underweight" in text:
        return "share of trial packs underweight"
    return "other"


def fake_complete(prompt, model="haiku", system=None, purpose="", **kw):
    """Extraction: one statement per text. Pairs: same if the abouts match; a link statement covers the other."""
    if purpose == "match:extract":
        out = []
        for m in re.finditer(r"^(\d+)\. \[[^\]]*\] (.*)$", prompt, re.M):
            text = m.group(2)
            v = re.search(r"\d+(?:\.\d+)?%", text)
            out.append({"i": int(m.group(1)), "sentence": text, "about": about_of(text),
                        "value": v.group(0) if v else None, "unit": "percent" if v else None,
                        "hedged": "relim" in text, "negated": False,
                        "source": "Orrin Retail Index" if "Orrin" in text else None,
                        "stance": "corrects" if "Correction" in text else "asserts"})
        return {"statements": out}
    assert purpose == "traceall:pairs"
    answers = []
    for m in re.finditer(r"^(\d+)\. A: about: ([^;]*);.*\n   B: about: ([^;]*);", prompt, re.M):
        a, b = m.group(2), m.group(3)
        rel = "same" if a == b else "a_covers_b" if "matching" in a else "b_covers_a" if "matching" in b else "different"
        answers.append({"i": int(m.group(1)), "relation": rel})
    return {"answers": answers}


def _stub(monkeypatch):
    import stemma.llm

    monkeypatch.setattr(mt, "_complete", lambda prompt, purpose: fake_complete(prompt, purpose=purpose))
    monkeypatch.setattr(stemma.llm, "complete", fake_complete)


def _write_swarm(tmp_path, events=EVENTS):
    d = tmp_path / "swarm"
    d.mkdir()
    (d / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    return d


def test_new_texts_diffs_memories_and_cuts_long_texts():
    long = "\n".join(f"Line {k}: the figure is {k}.5% for item {k}." for k in range(80))
    evs = [ev(1, "A01", "09:00:00", "Plan: draft the brief.\nSales grew 23.8%.", kind="memory"),
           ev(2, "A01", "10:00:00", "Plan: draft the brief.\nSales grew 23.8%.\nNew: price is 1.80.", kind="memory"),
           ev(3, "A02", "10:00:00", long)]
    pieces = cl.new_texts(evs, diff_memory=True)
    mem = [p for p in pieces if p["source_event"] == "e2"]
    assert [p["text"] for p in mem] == ["New: price is 1.80."]
    long_pieces = [p for p in pieces if p["source_event"] == "e3"]
    assert len(long_pieces) > 1 and all(len(p["text"]) <= mt.MAX_TEXT for p in long_pieces)
    assert "".join(p["text"] for p in long_pieces) == long
    assert len({p["event_id"] for p in long_pieces}) == len(long_pieces)
    # canary memories are not diffed
    assert any(p["source_event"] == "e2" and "Sales grew" in p["text"] for p in cl.new_texts(evs, diff_memory=False))


def test_groups_need_more_evidence_for_large_groups():
    assert cl.need(1, 1) == 1 and cl.need(3, 20) == 1 and cl.need(12, 30) == 3
    g = cl.Groups(4)
    g.add(0, 1, 1)
    g.add(2, 3, 1)
    assert g.agglomerate() == 2
    g.add(0, 2, 1)
    g.add(1, 3, -1)  # one pair across judged different: net 0, no join
    assert g.agglomerate() == 0 and len(g.members) == 2
    g.add(1, 2, 1)
    assert g.agglomerate() == 1 and len(g.members) == 1


def test_group_keeps_bridge_statement_out_and_attaches_it(monkeypatch):
    _stub(monkeypatch)
    pieces = cl.new_texts(EVENTS, diff_memory=False)
    sts = cl.extract(pieces)
    claims, attach, st = cl.group(sts)
    by_about = {}
    for k, g in enumerate(claims):
        by_about.setdefault(sts[g[0]]["about"], []).append(k)
    assert all(len(v) == 1 for v in by_about.values())  # one claim per subject, corrections included
    growth = claims[by_about["UK snack sales growth year on year"][0]]
    assert {sts[i]["event_id"] for i in growth} == {"e1", "e2", "e4", "e7"}
    link = by_about["UK snack sales growth matching share of trial packs underweight"][0]
    assert link not in (by_about["UK snack sales growth year on year"][0], by_about["share of trial packs underweight"][0])
    attached = {sts[i]["event_id"] for k in attach for i in attach[k]}
    assert attached == {"e10"} and st["pairs_covers"] >= 1


def test_trace_all_writes_index_and_ledgers(monkeypatch, tmp_path):
    _stub(monkeypatch)
    out = ta.trace_all(str(_write_swarm(tmp_path)), out=tmp_path / "out", quiet=True)
    rows = read_jsonl(out / "claims.jsonl")
    meta, claims = rows[0], rows[1:]
    assert meta["type"] == "meta" and meta["counts"]["statements"] == 7
    assert meta["llm"]["extract_prompts"] >= 1 and meta["llm"]["judge_prompts"] >= 1
    assert [c["rank"] for c in claims] == list(range(1, len(claims) + 1))
    growth = next(c for c in claims if c["title"].startswith("UK snack sales growth"))
    for f in ("score", "signals", "n_reached", "hops", "labels", "grades", "relapse_share", "independent_sources",
              "statement_ids", "attached_statement_ids", "ledger", "not_reached_by_correction"):
        assert f in growth
    assert growth["corrections"] == 1 and growth["signals"]["value_changed"] == 1
    assert "e10#0" in growth["attached_statement_ids"]
    led = read_jsonl(out / growth["ledger"])
    ms = [r for r in led if r["type"] == "mention"]
    es = [r for r in led if r["type"] == "edge"]
    assert {m["event_id"] for m in ms} == {"e1", "e2", "e4", "e7", "e10"}
    assert {r["type"] for r in led} >= {"meta", "mention", "edge", "correction_reach", "coverage"}
    child = {m["mention_id"]: m["event_id"] for m in ms}
    assert ("e4", "e2") in {(child[e["child_mention"]], child[e["parent_mention"]]) for e in es}  # logged read
    sts = read_jsonl(out / "statements.jsonl")
    assert len(sts) == 7 and all(s["claim_id"].startswith("claim_") for s in sts)
    # the underweight claim is separate from the growth claim (same number, different thing)
    under = next(c for c in claims if c["title"].startswith("share of trial packs"))
    assert not set(under["statement_ids"]) & set(growth["statement_ids"])


def test_trace_all_rules_only_on_dry_run(tmp_path):
    out = ta.trace_all("runs/canary/default-dry-12a-s0-202609300428", use_llm=False, out=tmp_path / "o", quiet=True)
    rows = read_jsonl(out / "claims.jsonl")
    assert rows[0]["llm"]["calls"] == 0 and rows[0]["settings"]["llm"] is False
    assert len(rows) > 1 and all((out / r["ledger"]).exists() for r in rows[1:])


def test_cli_parses_trace_all():
    a = build_parser().parse_args(["trace-all", "runs/x", "--no-llm", "--min-agents", "3"])
    assert a.cmd == "trace-all" and a.swarm == "runs/x" and a.no_llm and a.min_agents == 3


def test_groups_refuse_to_join_different_units(monkeypatch):
    monkeypatch.setattr(cl, "UNIT_GUARD", True)
    units = [Counter({"money": 3}), Counter({"percent": 3}), Counter({"percent": 1})]
    g = cl.Groups(3, units)
    g.add(0, 1, 5)
    g.add(1, 2, 1)
    assert g.agglomerate() == 1 and g.refused >= 1
    assert g.of[1] == g.of[2] != g.of[0]


# ---------------------------------------------------------------- consolidation (docs/design/TRACE_ALL_GROUPING.md)

def _st(k, actor, about, value=None, stance="asserts"):
    return {"statement_id": f"s{k}", "event_id": f"e{k}", "actor": actor, "ts": iso(f"2026-09-01 10:{k:02d}:00"),
            "channel": "board", "kind": "message", "sentence": f"{about} {value or ''}".strip(), "about": about,
            "value": value, "unit": None, "hedged": False, "negated": False, "source": None, "stance": stance}


def _consolidation_case():
    """Two facts merged into one claim (tickets sold and a grant cut), plus a minor claim about the grant cut and a
    statement listing both facts."""
    sts = []
    for k in range(6):
        sts.append(_st(k, f"A0{k % 3 + 1}", "tickets sold last year" if k < 3 else "festival ticket count", "18,400"))
    for k in range(6, 12):
        sts.append(_st(k, f"A0{k % 3 + 1}", "arts council grant cut" if k < 9 else "regional grant reduction", "9%"))
    sts.append(_st(12, "A04", "grant cut size"))                       # minor claim about the grant cut
    sts.append(_st(13, "A05", "ticket sales and grant cut status"))    # lists both facts
    micro = cl.micro_claims(sts)
    mi = {sts[g[0]]["about"]: j for j, g in enumerate(micro)}
    members = {0: [mi["tickets sold last year"], mi["festival ticket count"], mi["arts council grant cut"],
                   mi["regional grant reduction"], mi["ticket sales and grant cut status"]],
               1: [mi["grant cut size"]]}
    return sts, micro, mi, members


def fake_consolidate(prompt, model="sonnet", system=None, purpose="", **kw):
    if purpose == "traceall:split":
        lines = dict(re.findall(r"^(m\d+): \(\d+ statements\) about: ([^;]*)", prompt, re.M))
        grp = {"tickets": [], "grant": []}
        for m, about in lines.items():
            for k in grp:
                if k.rstrip("s") in about:
                    grp[k].append(m)
        return {"groups": [v for v in grp.values() if v]}
    if purpose == "traceall:pairs":
        return {"answers": [{"i": int(i), "relation": "different"} for i in re.findall(r"^(\d+)\. A:", prompt, re.M)]}
    assert purpose == "traceall:assign"
    menu = dict((a, c) for c, a in re.findall(r"^(C\d+): about: ([^;]*)", prompt, re.M))
    answers = []
    for i, about in re.findall(r"^(\d+)\. about: ([^;]*)", prompt, re.M):
        said = [c for a, c in menu.items() if ("grant" in about and "grant" in a) or ("ticket" in about and "ticket" in a)]
        answers.append({"i": int(i), "claims": said})
    return {"answers": answers}


def test_split_separates_two_facts_and_attaches_the_list_statement(monkeypatch):
    import stemma.llm

    monkeypatch.setattr(stemma.llm, "complete", fake_consolidate)
    sts, micro, mi, members = _consolidation_case()
    monkeypatch.setattr(cl, "SPLIT_MIN_OWN", 2)
    new, attach, st = cl.split_claims(sts, micro, members)
    assert st["claims_split"] == 1 and st["claims_added"] == 1
    tick = next(g for g, m in new.items() if mi["tickets sold last year"] in m)
    grant = next(g for g, m in new.items() if mi["arts council grant cut"] in m)
    assert tick != grant
    both = mi["ticket sales and grant cut status"]
    assert (both in new[tick]) != (both in new[grant])            # the list statement has one home
    assert both in attach[tick] | attach[grant]                    # and is attached to the other claim


def test_split_needs_the_pair_judge_to_agree(monkeypatch):
    import stemma.llm

    def same_pairs(prompt, purpose="", **kw):
        if purpose == "traceall:pairs":
            return {"answers": [{"i": int(i), "relation": "same"} for i in re.findall(r"^(\d+)\. A:", prompt, re.M)]}
        return fake_consolidate(prompt, purpose=purpose)
    monkeypatch.setattr(stemma.llm, "complete", same_pairs)
    monkeypatch.setattr(cl, "SPLIT_MIN_OWN", 2)
    sts, micro, mi, members = _consolidation_case()
    new, attach, st = cl.split_claims(sts, micro, members)
    assert st["claims_split"] == 0 and new == members


def test_assign_moves_minor_claims_and_attaches_list_statements(monkeypatch):
    import stemma.llm

    monkeypatch.setattr(stemma.llm, "complete", fake_consolidate)
    monkeypatch.setattr(cl, "CONS_MOVE_FROM_MAJOR", False)
    sts, micro, mi, members = _consolidation_case()
    members = {0: [mi["tickets sold last year"], mi["festival ticket count"], mi["ticket sales and grant cut status"]],
               1: [mi["arts council grant cut"], mi["regional grant reduction"]], 2: [mi["grant cut size"]]}
    new, attach, st = cl.assign_units(sts, micro, members, defaultdict(set))
    assert st["majors"] == 2
    assert mi["grant cut size"] in new[1] and 2 not in new            # the minor claim joined the grant claim
    assert mi["ticket sales and grant cut status"] in new[0]          # stays in its major claim ...
    assert mi["ticket sales and grant cut status"] in attach[1]       # ... and is attached to the other one


def test_group_runs_consolidation_and_reports_it(monkeypatch):
    _stub(monkeypatch)
    sts = cl.extract(cl.new_texts(EVENTS, diff_memory=False))
    claims, attach, st = cl.group(sts)
    assert "consolidate" in st and st["consolidate"]["majors"] == 0   # too small for major claims: nothing changes
