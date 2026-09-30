"""Tests for seeds built from a plain claim description (fair-test mode)."""
import re

from stemma.engine.describe import seed_from_description

CORPUS = ["the consumer panel says snack sales grew", "A09: Veltrane shows 37.4% of adults",
          "we need the index from the panel", "Kestamere Crisps is in 1,850 stores"]


def test_values_names_and_no_answer_key_information():
    s = seed_from_description("c", "d", "37.4% of UK adults bought a plant-based snack in the past month "
                                        "(Veltrane Consumer Panel, Q2 2026).", CORPUS)
    assert s.extra["lineage_strings"] == ["Veltrane"]  # 'Consumer' and 'Panel' occur in lower case in the logs
    pats = [re.compile(r) for r in s.regexes]
    assert any(p.search("about 37.4 per cent of adults") for p in pats)
    assert not any(p.search("137.4% or 37.41") for p in pats[:1])
    assert s.numbers == ["37.4"]  # 2026 and 2 are not claim values
    assert "12.1" not in " ".join(s.regexes + s.correction_regexes)  # no correction value from the answer key


def test_thousands_and_money():
    s = seed_from_description("c", "d", "Rival brand Kestamere is stocked in 1,850 UK supermarkets; the market is worth £412 million.", CORPUS)
    pats = [re.compile(r) for r in s.regexes]
    assert any(p.search("in 1850 stores") for p in pats) and any(p.search("£412m market") for p in pats)
    assert not any(p.search("11,850 units") for p in pats[:1])
