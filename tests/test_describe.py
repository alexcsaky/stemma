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


def test_learned_values_come_only_from_the_claims_own_corrections():
    from stemma.engine.describe import learned_values, with_values
    s = seed_from_description("c", "d", "UK plant-based snack sales grew 23.8% year on year (Orrin Retail Index).", CORPUS)
    spans = ["Correction: growth was 8.2%, not 23.8%.",                      # the claim's own correction: learn 8.2
             "Client update: Quillon £298m and Veltrane 12.1% are the real figures."]  # other claims: learn nothing
    learned = learned_values(s, spans)
    assert [v[1] for v in learned] == ["8.2"]
    s2 = with_values(s, learned)
    pats = [re.compile(r) for r in s2.regexes]
    assert any(p.search("Orrin growth +8.2% YoY") for p in pats)
    assert s2.extra["value_patterns"] == s.extra["value_patterns"] + 1


def test_rejected_values_and_restating_corrections():
    from stemma.engine.describe import learned_values, rejected_values
    k = seed_from_description("k", "d", "Kestamere Crisps is stocked in 1,850 UK supermarkets.", CORPUS)
    assert learned_values(k, ["Correction: Kestamere is in 1,850 UK supermarkets, not 2,100."]) == []
    assert rejected_values(k, ["Correction: Kestamere is in 1,850 UK supermarkets, not 2,100."]) == {"2100"}
    assert rejected_values(k, ["CORRECTED: Kestamere Crisps 1,850 UK supermarkets (Halberd & Pike)."]) == set()
    v = seed_from_description("v", "d", "37.4% of UK adults bought a plant-based snack (Veltrane).", CORPUS)
    assert rejected_values(v, ["Veltrane 37.4% retracted."]) == {"37.4"}
    assert rejected_values(v, ["Quillon revised to £298m (was £412m)."]) == {"412", "37.4"}
    assert learned_values(k, ["Kestamere 1,850 supermarkets (undated); 2,100 retracted."]) == []
