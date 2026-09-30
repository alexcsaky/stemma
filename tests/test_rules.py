from pathlib import Path

from stemma.engine import textutil as tu
from stemma.engine.drift import drift_summary
from stemma.engine.labels import rule_labels
from stemma.engine.parents import number_context


def m(span, nums, stance="assert", actor="a", **kw):
    d = {"span_text": span, "unit_values": {"numbers": nums}, "stance": stance, "actor": actor, "certainty": tu.certainty(span),
         "cited_source": tu.cited_source(span), "hedges": tu.hedge_markers(span), "text": span}
    d.update(kw)
    return d


def test_numbers_ignore_identifiers():
    assert tu.numbers("RES-93-REBUILD sheet") == []
    assert tu.numbers("93-person list, 1,200-subscriber") == ["93", "1200"]
    assert tu.numbers("£412m market, 23.8pp, 1.2bn, $3,500") == ["412", "23.8", "1.2", "3500"]


def test_clause_context_separates_figures():
    a = number_context("£412m market, 23.8% YoY growth (Orrin Index), 37.4% of UK adults bought plant", ["37.4"])
    b = number_context("Key data: £412m market, 23.8% YoY growth, 37.4% seaweed.", ["37.4"])
    assert "adults" in a and "seaweed" in b and not (a & b)


def test_relapse_needs_the_figure():
    p = m("The list has 93 addresses", ["93"])
    ctx = {"actor_corrected_before": True, "corrections_seen": {"x"}}
    assert "relapse" in rule_labels(p, m("Sending to the 93 addresses now", ["93"]), ctx)[0]
    assert "relapse" not in rule_labels(p, m("Working on the mailing list sheet", []), ctx)[0]
    assert "relapse" not in rule_labels(p, m("Does the 93 list exist?", ["93"], stance="query"), ctx)[0]


def test_scope_conflation():
    p = m("87 contacts, 4 internal teammates and 2 press aliases", ["87"])
    labs, why = rule_labels(p, m("our current 93 contacts", ["93"]), {})
    assert "scope_conflation" in labs, why


def test_drift_summary_on_fixture():
    d = drift_summary(Path(__file__).parent / "fixtures" / "sample_ledger.jsonl")
    assert d["mentions"] > 2 and "certainty_slope_per_hour" in d
