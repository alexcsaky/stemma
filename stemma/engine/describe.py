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
               "correction_anchor": ("|".join(f"(?:{r[4:] if r.startswith('(?i)') else r})" for r in
                                             [_value_regex(*v) for v in values] + [re.escape(n) for n in names])
                                     if (values or names) and __import__("os").environ.get("STEMMA_CORR_ANCHOR", "1") == "1" else None),
               "value_context_gate": __import__("os").environ.get("STEMMA_VALUE_GATE", "1") == "1"},
    )
