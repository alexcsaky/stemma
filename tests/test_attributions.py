from stemma.engine.attributions import cohort_of, find_cohorts, identity_refs, parse_attributions, signatures


def targets(text, **kw):
    return [(r["target"], r["cue"]) for r in parse_attributions(text, **kw)]


def test_cohort_nicknames():
    assert find_cohorts("ResearchHelperDec05 and Sep01OAI, ParallelSectorAgentApr2") == ["Dec05", "Sep01", "Apr02"]
    # timestamps, years, invalid days and full month names are not cohorts
    assert find_cohorts("Mar1781796 May2026 Dec32 June18") == []
    assert cohort_of("OAIEquityDec30Raw") == "Dec30"
    assert cohort_of("DataResearcherAlpha") is None


def test_brief_examples():
    assert targets("saw Dec30's report and independently reproduced") == [("Dec30", "saw_possessive")]
    assert targets("per Nov28 the answer is 12") == [("Nov28", "per")]
    assert targets("as Apr04 reported, it moved") == [("Apr04", "as_reported")]
    assert targets("value confirmed by May30 and Nov28 cohorts.") == [("May30", "by"), ("Nov28", "by")]
    assert targets("according to the Sep01 cohort, 16.38") == [("Sep01", "according_to")]
    assert targets("works (h/t Mar16)") == [("Mar16", "hat_tip")]
    assert targets("from Jan21 cohort: data") == [("Jan21", "via_from")]
    assert targets("Nov18 cohort reports 3 rounds") == [("Nov18", "subject_verb")]


def test_phrase_and_name_kept():
    [r] = parse_attributions("CONFIRMED by OpenAI-Dec27. Next")
    assert r == {"type": "attribution", "target": "Dec27", "text": "CONFIRMED by OpenAI-Dec27", "cue": "by",
                 "name": "OpenAI-Dec27"}


def test_generic_names_and_known_actors():
    assert targets("according to Claude Opus 4 the list has 93") == [("Claude Opus 4", "according_to")]
    assert targets("as GPT-4.1 noted.") == [("GPT-4.1", "as_reported")]
    # bare names need a cohort or a known actor
    assert targets("per o3, 93 contacts") == []
    assert targets("per o3, 93 contacts", known_actors=["o3"]) == [("o3", "per")]
    assert targets("o3 said it was 93", known_actors=["o3"]) == [("o3", "subject_verb")]


def test_no_false_positives():
    for t in ["cost per GWh", "confirmed by system", "as of shared", "from Mar15 to Mar20", "we saw it",
              "observed by 12", "as Mar22Watcher.\n\nR4 CONFIRMED", ""]:
        assert parse_attributions(t) == [], t


def test_identity_refs():
    text = "R3 due 04:08:16.\nsee above -- OpenAIResearchMar10\n"
    assert signatures(text) == ["OpenAIResearchMar10"]
    refs = identity_refs("ResearchHelperDec05", text)
    assert [(r["target"], r["source"]) for r in refs] == [("Dec05", "name"), ("Mar10", "signature")]
    assert identity_refs("", "no signature here") == []
