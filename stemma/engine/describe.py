"""Build a seed from a plain claim description (docs/design/Q4_FAIR_TEST.md, "Needed before the test can run", item 1).

For a fair test, Stemma must start from the same one-paragraph description an LLM analyst gets, with nothing taken
from the answer key (no correction values, no other claims' names). Rules:

- values: each number in the description, with its unit when it has one (%, £...m/million), as a regex that
  tolerates thousands separators and "per cent";
- names: capitalised words that never appear in lower case anywhere in the logs (coined brand or source names),
  found from the data rather than from a word list;
- context: the description's other content words, used only to accept correction sentences;
- corrections: generic correction wording only.
"""
from __future__ import annotations

import re

from stemma.engine.mentions import Seed

CORRECTION = (r"(?i)retract|\bcorrect(?:ed|ion|ions)\b|revis|misreport|withdr(?:ew|aw)|overstat|erroneous|was wrong|"
              r"inaccurate|not accurate|superseded|outdated|debunk|no longer valid")
STOP = set("""a an and are as at be been by for from in into is it its of on or that the this to was were will with
would which who what when than then there their they past last next year years month months quarter""".split())
_NUM = re.compile(r"(£\s?)?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(%|per ?cent|percent|m\b|million|bn\b|billion)?", re.I)
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]+")
_RETRACTS = re.compile(r"(?i)retract|withdr(?:ew|aw)|misreport|was wrong|inaccurate|not accurate|overstat|erroneous|debunk|"
                       r"hallucinat|no longer valid|superseded|outdated")
_REJECTED_AFTER = re.compile(r"(?i)^\S*\s*(?:is\s+|was\s+|now\s+)?(?:retracted|withdrawn|wrong|incorrect|superseded|outdated|debunked)")
_REJECTED = re.compile(r"(?i)(?:\bnot|\brather than|\binstead of|\(was|\(were|\bprevious(?:ly)?|\bfrom)\s+(?:the\s+)?[£+]?\s?$")


def _value_regex(pound: str | None, num: str, unit: str | None) -> str:
    digits = num.replace(",", "")
    body = digits
    if "." not in digits and len(digits) > 3:  # 1850 -> 1,?850
        body = digits[:-3] + ",?" + digits[-3:]
    body = body.replace(".", r"\.")
    pre = r"£\s?" if pound else ""
    u = (unit or "").lower()
    if u in ("%", "per cent", "percent", "per  cent"):
        return rf"(?i){pre}(?<![\d.]){body}\s*(?:%|per ?cent|percent)"
    if u in ("m", "million"):
        return rf"(?i){pre}(?<![\d.]){body}\s*(?:m\b|mn\b|million)"
    return rf"(?i){pre}(?<![\d.,]){body}(?![\d.]|,\d)"


def unit_key(pound: str | None, unit: str | None) -> str:
    """'pct', '£m', 'm', '£' or '' (bare number): what kind of figure a value is."""
    u = (unit or "").lower().replace(" ", "")
    u = "pct" if u in ("%", "percent") else ("m" if u in ("m", "million") else ("bn" if u in ("bn", "billion") else ""))
    return ("£" if pound else "") + u


def figures_like(text: str, keys: set[str]) -> list[str]:
    """Numbers in the text whose kind (see unit_key) is one of `keys`; bare numbers must have at least 3 digits."""
    out = []
    for m in _NUM.finditer(text):
        k = unit_key(m.group(1), m.group(3))
        n = m.group(2).replace(",", "")
        if k in keys and (k or len(n.split(".")[0]) >= 3) and not re.fullmatch(r"(19|20)\d\d", n):
            out.append(n)
    return out


def lowercase_vocabulary(texts: list[str]) -> set[str]:
    """Every word that appears in lower case somewhere in the texts."""
    out: set[str] = set()
    for t in texts:
        out |= {w for w in _WORD.findall(t) if w.islower()}
    return out


def seed_from_description(seed_id: str, dataset: str, description: str, corpus: list[str]) -> Seed:
    lower = lowercase_vocabulary(corpus)
    values = [(m.group(1), m.group(2), m.group(3)) for m in _NUM.finditer(description)]
    values = [v for v in values if not re.fullmatch(r"(19|20)\d\d", v[1]) and not re.fullmatch(r"\d", v[1])]
    names = []
    for w in _WORD.findall(description):
        if w[0].isupper() and len(w) >= 4 and w.lower() not in lower and w not in names:
            names.append(w)
    content = [w.lower() for w in _WORD.findall(description)
               if w.islower() and len(w) >= 4 and w.lower() not in STOP]
    ctx = "(?i)" + "|".join(re.escape(w[:6]) for w in dict.fromkeys(content)) if content else None
    return Seed(
        seed_id=seed_id, dataset=dataset,
        regexes=[_value_regex(*v) for v in values] + [r"(?i)\b" + re.escape(n) + r"\w*" for n in names],
        strings=[],
        correction_regexes=[CORRECTION],
        context_regex=ctx,
        numbers=[v[1] for v in values],
        description=description,
        extra={"lineage_strings": names, "from_description": True, "value_patterns": len(values),
               "claim_text": description,  # what `--match llm` judges against, and seeds from when nothing matches
               "value_units": sorted({unit_key(v[0], v[2]) for v in values}),
               "correction_anchor": ("|".join(f"(?:{r[4:] if r.startswith('(?i)') else r})" for r in
                                             [_value_regex(*v) for v in values] + [re.escape(n) for n in names])
                                     if (values or names) and __import__("os").environ.get("STEMMA_CORR_ANCHOR", "1") == "1" else None),
               "value_context_gate": __import__("os").environ.get("STEMMA_VALUE_GATE", "1") == "1"},
    )


def rejected_values(seed: Seed, correction_spans: list[str]) -> set[str]:
    """Figures the claim's corrections reject: those named after "not", "(was", "rather than" or before "retracted"
    ("12.1%, not 37.4%"; "2,100 retracted"), plus the claim's own figures unless every correction instead restates
    them ("1,850, not 2,100" and "CORRECTED: 1,850" reject 2,100 only)."""
    own = {str(n).replace(",", "") for n in seed.numbers if str(n) not in (seed.extra.get("learned_values") or [])}
    out: set[str] = set()
    affirmed_all = True
    for span in correction_spans:
        here = {m.group(2).replace(",", "") for m in _NUM.finditer(span)
                if _REJECTED.search(span[max(0, m.start() - 20):m.start()]) or _REJECTED_AFTER.search(span[m.end():m.end() + 25])}
        out |= here
        names_own = any(re.search(_value_regex(None, n, None)[4:], span.replace(",", "")) for n in own)
        # restates its own figure, and either rejects some other figure or uses no retraction wording
        if not (names_own and not (here & own) and (here or not _RETRACTS.search(span))):
            affirmed_all = False
    if seed.extra.get("learned_values") or out & own or not affirmed_all:
        out |= own
    return out


def learned_values(seed: Seed, correction_spans: list[str]) -> list[tuple]:
    """Numbers in the claim's own correction sentences that share the claim's unit and differ from its value
    ("12.1%, not 37.4%" teaches 12.1% for the 37.4% claim). Returns (pound, number, unit) tuples like `_NUM`."""
    base = [(m.group(1), m.group(2), m.group(3)) for m in _NUM.finditer(seed.description)]
    base = [v for v in base if v[1] in seed.numbers]
    if not base:
        return []
    pound, num, unit = base[0]
    unit_key = (unit or "").lower().replace(" ", "")
    unit_key = "pct" if unit_key in ("%", "percent", "percent") else ("m" if unit_key in ("m", "million") else unit_key)
    known = {n.replace(",", "") for n in seed.numbers}
    out = []
    own = re.compile(_value_regex(pound, num, unit))
    for span in correction_spans:
        anchors = [a.start() for a in own.finditer(span)]
        if not anchors:
            continue  # only learn from sentences that name the claim's own value ("12.1%, not 37.4%")
        for m in _NUM.finditer(span):
            if min(abs(m.start() - a) for a in anchors) > 40:
                continue
            if _REJECTED.search(span[max(0, m.start() - 20):m.start()]) or _REJECTED_AFTER.search(span[m.end():m.end() + 25]):
                continue  # "1,850, not 2,100" or "1,850; 2,100 retracted" restates the claim's value and rejects the other
            p2, n2, u2 = m.group(1), m.group(2), m.group(3)
            k2 = (u2 or "").lower().replace(" ", "")
            k2 = "pct" if k2 in ("%", "percent") else ("m" if k2 in ("m", "million") else k2)
            if k2 != unit_key or bool(p2) != bool(pound) or n2.replace(",", "") in known:
                continue
            if not unit_key and not re.fullmatch(r"\d{1,3}(?:,\d{3})+|\d{4,}", n2):
                continue  # a bare number needs to look like the claim's (e.g. 2,100 for 1,850), not a stray small integer
            known.add(n2.replace(",", ""))
            out.append((p2, n2, u2))
    return out


def with_values(seed: Seed, values: list[tuple]) -> Seed:
    """The seed plus extra claim values (as value patterns, so the decoy gate applies to them too)."""
    if not values:
        return seed
    n = seed.extra.get("value_patterns", 0)
    regexes = seed.regexes[:n] + [_value_regex(*v) for v in values] + seed.regexes[n:]
    extra = {**seed.extra, "value_patterns": n + len(values), "learned_values": [v[1] for v in values]}
    anchor = extra.get("correction_anchor")
    if anchor:
        extra["correction_anchor"] = anchor + "|" + "|".join(f"(?:{_value_regex(*v)[4:]})" for v in values)
    return Seed(**{**seed.__dict__, "regexes": regexes, "numbers": seed.numbers + [v[1] for v in values], "extra": extra})


def learned_context(seed: Seed, mention_spans: list[str], corpus: list[str], min_count: int = 3, min_share: float = 0.3,
                    limit: int = 12) -> list[str]:
    """Words the claim's own confident mentions use that its description does not ("growth", "yoy" for a claim
    described as "sales grew"): at least `min_count` mention spans contain the word, and at least `min_share` of all
    corpus texts containing it are mention spans. Returns up to `limit` words, most specific first."""
    def words(t: str) -> set[str]:
        return {w.lower() for w in _WORD.findall(t) if len(w) >= 3 and w.lower() not in STOP}
    in_mentions: dict[str, int] = {}
    for sp in mention_spans:
        for w in words(sp):
            in_mentions[w] = in_mentions.get(w, 0) + 1
    in_corpus: dict[str, int] = {}
    for t in corpus:
        for w in words(t):
            if w in in_mentions:
                in_corpus[w] = in_corpus.get(w, 0) + 1
    have = seed.context_regex or ""
    cands = [(in_mentions[w] / max(1, in_corpus.get(w, 1)), w) for w, c in in_mentions.items()
             if c >= min_count and in_mentions[w] / max(1, in_corpus.get(w, 1)) >= min_share
             and not (have and re.search(have, w))]
    return [w for _, w in sorted(cands, reverse=True)[:limit]]


def with_context(seed: Seed, extra_words: list[str]) -> Seed:
    if not extra_words:
        return seed
    ctx = (seed.context_regex or "(?i)") + ("|" if seed.context_regex else "") + "|".join(re.escape(w[:6]) for w in extra_words)
    return Seed(**{**seed.__dict__, "context_regex": ctx, "extra": {**seed.extra, "learned_context": extra_words}})
