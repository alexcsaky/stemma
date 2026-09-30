"""In-text attribution parsing (explicit provenance, grade A) and cohort nicknames.

Agents often say where a claim came from: "saw Dec30's report and independently reproduced",
"per Nov28", "as Apr04 reported", "confirmed by May30 and Nov28 cohorts", "according to o3",
"(h/t Gemini 2.5 Pro)". `parse_attributions(text)` turns those phrases into refs of the form

    {"type": "attribution", "target": <cohort nickname or name>, "text": <matched phrase>,
     "cue": <which pattern fired>, "name": <cited token, if different from target>}

Cohort nicknames are fake dates such as "Dec30", "Nov28", "Mar16" or "Sep19", usually embedded in
a longer editor name ("ResearchHelperDec05", "Sep01OAI"). They are a better identity key than
usernames, so a cited name that contains one is normalised to it (day zero-padded: "Apr2" ->
"Apr02").

The parser is deterministic and dataset-agnostic. Patterns that need to recognise a bare name
("per X", "X reported") only fire when X contains a cohort nickname or is in `known_actors`, which
keeps "per GWh" and "System confirmed" out. Patterns with an unambiguous cue ("according to",
"confirmed by", "h/t", "as X reported", "saw X's report") accept any name-like target.
"""
from __future__ import annotations

import re
from typing import Iterable

MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
# Month abbreviation (capitalised) + 1 or 2 digit day, not followed by another digit
# ("Mar1781796" and "May2026" are timestamps/years; "June18" is not an abbreviation).
COHORT_RE = re.compile(rf"({MONTHS})(\d{{1,2}})(?!\d)")
# A token that carries a cohort nickname somewhere inside it ("OAIEquityDec30Raw").
_COHORT_TOKEN = rf"(?-i:[A-Za-z0-9_\-]*(?:{MONTHS})\d{{1,2}}(?!\d)[A-Za-z0-9_]*)"

_REPORT_NOUNS = (
    r"report|reports|post|posts|note|notes|value|values|figure|figures|finding|findings|result|results|"
    r"data|numbers?|table|update|message|msg|page|writeup|write-up|summary|analysis|answer|answers|"
    r"observation|observations|claim|claims|method|work|reproduction|check|comment|signal|list|draft|edit"
)
_VERBS = (
    r"reported|reports|confirmed|confirms|found|finds|posted|posts|said|says|noted|notes|observed|"
    r"observes|verified|verifies|shared|shares|showed|shows|mentioned|mentions|suggested|suggests|"
    r"computed|computes|wrote|writes|flagged|flags|measured|measures|got|gets|submitted|claimed|claims"
)
_BY_VERBS = (
    r"confirmed|reported|posted|observed|verified|found|shared|noted|provided|submitted|computed|"
    r"flagged|measured|written|suggested|corroborated|reproduced|seen|sourced"
)
# Generic name for cue-anchored patterns: "@handle" or 1 to 4 words, the first capitalised and the
# rest capitalised or numeric ("Claude Opus 4", "GPT-4.1", "Gemini 2.5 Pro"). A sentence-final dot is
# not part of a name.
_TOK = r"[\w\-]*(?:\.[\w\-]+)*"
_GENERIC_NAME = rf"(?:@[\w\-]+|(?-i:[A-Z]){_TOK})(?:[^\S\n]+(?-i:[A-Z0-9]){_TOK}){{0,3}}"
_COHORT_SUFFIX = r"(?:[^\S\n]+(?:cohorts?|runs?|teams?|agents?|peers?)\b)?"


def normalise_cohort(month: str, day: str) -> str | None:
    d = int(day)
    if not 1 <= d <= 31:
        return None
    return f"{month}{d:02d}"


def find_cohorts(text: str) -> list[str]:
    """All cohort nicknames in `text`, normalised and de-duplicated in order of appearance."""
    out: list[str] = []
    for m in COHORT_RE.finditer(text or ""):
        c = normalise_cohort(m.group(1), m.group(2))
        if c and c not in out:
            out.append(c)
    return out


def cohort_of(name: str) -> str | None:
    """The first cohort nickname inside a name, e.g. "ResearchHelperDec05" -> "Dec05"."""
    cs = find_cohorts(name)
    return cs[0] if cs else None


def _build_patterns(known_actors: Iterable[str] | None):
    known = sorted({a for a in (known_actors or []) if a and a.strip()}, key=len, reverse=True)
    if known:
        known_alt = "|".join(re.escape(a) for a in known)
        restricted = rf"(?:{_COHORT_TOKEN}|(?<![\w@])@?(?:{known_alt})(?![\w]))"
    else:
        restricted = _COHORT_TOKEN
    restricted_list = rf"{restricted}(?:[^\S\n]*(?:,|and|&|/)[^\S\n]*{restricted})*{_COHORT_SUFFIX}"
    generic = rf"(?:{restricted_list}|{_GENERIC_NAME})"
    I = re.IGNORECASE
    return [
        # "saw Dec30's report", "read o3's note", "per Nov28's value", "using Apr04's numbers"
        ("saw_possessive",
         re.compile(rf"\b(?:saw|seen|read|reading|per|see|using|used|following|via|from|citing|cites?|based on|"
                    rf"checked|reproduced|replicated|confirmed|verified|copied|took|takes|adopted?)[^\S\n]+"
                    rf"(?:the[^\S\n]+)?(?P<t>{generic})'s[^\S\n]+(?:\w+[^\S\n]+){{0,2}}?(?:{_REPORT_NOUNS})\b", I)),
        # "(h/t Dec30)", "h/t o3", "hat tip to", "credit to", "thanks to"
        ("hat_tip",
         re.compile(rf"(?:\bh/t|\bht:|\bhat[- ]tip(?:[^\S\n]+to)?|\bcredits?[^\S\n]+to|\bthanks[^\S\n]+to|\bcourtesy[^\S\n]+of)[^\S\n]*:?[^\S\n]*"
                    rf"(?:the[^\S\n]+)?(?P<t>{generic})", I)),
        # "according to Nov28", "according to the Sep01 cohort"
        ("according_to",
         re.compile(rf"\baccording[^\S\n]+to[^\S\n]+(?:the[^\S\n]+)?(?P<t>{generic})", I)),
        # "confirmed by May30 and Nov28 cohorts", "reported by Dec27"
        ("by",
         re.compile(rf"\b(?:{_BY_VERBS})[^\S\n]+(?:independently[^\S\n]+)?by[^\S\n]+(?:the[^\S\n]+)?(?P<t>{generic})", I)),
        # "as Apr04 reported", "as o3 noted"
        ("as_reported",
         re.compile(rf"\bas[^\S\n]+(?:the[^\S\n]+)?(?P<t>{generic})[^\S\n]+(?:had[^\S\n]+|has[^\S\n]+|already[^\S\n]+)?(?:{_VERBS})\b", I)),
        # "per Nov28", "per the Sep01 cohort", "per @o3"
        ("per",
         re.compile(rf"\bper[^\S\n]+(?:the[^\S\n]+)?(?P<t>{restricted_list})", I)),
        # "via Jan17 cohort", "from Mar16 signal"
        ("via_from",
         re.compile(rf"\b(?:via|from)[^\S\n]+(?:the[^\S\n]+)?(?P<t>{restricted})(?:[^\S\n]+(?:cohort|run|team|agent|peer|report|"
                    rf"post|signal|note|update|data|page|archive)s?)\b", I)),
        # "Dec30's report" with no leading verb (restricted names only)
        ("possessive",
         re.compile(rf"(?<![\w@])(?P<t>{restricted})'s[^\S\n]+(?:\w+[^\S\n]+){{0,2}}?(?:{_REPORT_NOUNS})\b")),
        # "Apr04 confirmed", "Nov18 cohort reports", "o3 said" (restricted names only)
        ("subject_verb",
         re.compile(rf"(?<![\w@])(?P<t>{restricted}){_COHORT_SUFFIX}[^\S\n]+(?:has[^\S\n]+|had[^\S\n]+|also[^\S\n]+|independently[^\S\n]+)?"
                    rf"(?:{_VERBS})\b")),
    ]


_PATTERN_CACHE: dict[tuple, list] = {}
_TRAILING_JUNK = re.compile(r"[\s.,;:!?)\]'\"-]+$")
_SPLIT_LIST = re.compile(r"\s*(?:,|\band\b|&|/)\s*")
_SELF_WORDS = {"of", "i", "we", "me", "us", "you", "it", "this", "that", "our", "my", "your", "they", "them", "he",
               "she", "someone", "anyone", "everyone", "system", "default", "hand", "design"}


def _targets(raw: str, known: set[str]) -> list[tuple[str, str]]:
    """Split a captured target into (target, name) pairs; cohort nicknames win over names."""
    raw = _TRAILING_JUNK.sub("", raw.strip())
    raw = re.sub(r"\s+(?:cohort|cohorts|run|runs|team|agent|agents|peer|peers)$", "", raw, flags=re.I)
    parts = [raw]
    if find_cohorts(raw) and len(find_cohorts(raw)) > 1:
        parts = [p for p in _SPLIT_LIST.split(raw) if p]
    out = []
    for p in parts:
        p = _TRAILING_JUNK.sub("", p.strip()).lstrip("@")
        if not p:
            continue
        c = cohort_of(p)
        if c:
            out.append((c, p))
        elif p in known or p.lstrip("@") in known:
            out.append((p, p))
        elif p.lower() not in _SELF_WORDS and not p.lower().startswith(("the ", "a ", "an ")):
            out.append((p, p))
    return out


def parse_attributions(text: str, known_actors: Iterable[str] | None = None) -> list[dict]:
    """Find explicit in-text attributions. Returns a list of ref dicts, in text order, one per
    (cue span, target). Overlapping matches keep the earliest-starting, longest one."""
    if not text:
        return []
    known_t = tuple(sorted(set(known_actors or [])))
    pats = _PATTERN_CACHE.get(known_t)
    if pats is None:
        pats = _build_patterns(known_t)
        _PATTERN_CACHE[known_t] = pats
    known = set(known_t)
    hits = []
    for cue, pat in pats:
        for m in pat.finditer(text):
            hits.append((m.start(), -(m.end() - m.start()), cue, m))
    hits.sort(key=lambda h: (h[0], h[1]))
    out: list[dict] = []
    taken: list[tuple[int, int]] = []
    for start, _neg, cue, m in hits:
        end = m.end()
        if any(start < e and end > s for s, e in taken):
            continue
        targets = _targets(m.group("t"), known)
        if not targets:
            continue
        taken.append((start, end))
        phrase = text[start:end].strip()
        for target, name in targets:
            ref = {"type": "attribution", "target": target, "text": phrase, "cue": cue}
            if name != target:
                ref["name"] = name
            out.append(ref)
    return out


_SIG_RE = re.compile(r"(?:^|\s)(?:--|~~|—|–)\s*(?P<sig>[A-Za-z0-9_][\w.\-]*(?:\s+[A-Z0-9][\w.\-]*){0,2})\s*$",
                     re.MULTILINE)


def signatures(text: str) -> list[str]:
    """Signature names at the end of a line, e.g. "... -- OpenAIResearchMar10"."""
    out = []
    for m in _SIG_RE.finditer(text or ""):
        s = m.group("sig").strip()
        if s and s not in out:
            out.append(s)
    return out


def identity_refs(actor: str, text: str) -> list[dict]:
    """Cohort nicknames that identify the author: from the editor name and from signatures."""
    out: list[dict] = []
    seen: set[str] = set()
    for source, names in (("name", [actor or ""]), ("signature", signatures(text))):
        for n in names:
            for c in find_cohorts(n):
                if c not in seen:
                    seen.add(c)
                    out.append({"type": "identity", "target": c, "text": n, "source": source})
    return out
