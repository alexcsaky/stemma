"""Deterministic text features: numbers, hedges, certainty, attributions, overlap."""
from __future__ import annotations

import re

WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'_\-.]*")
NUM = re.compile(r"(?<![\w.\-])[£$€]?((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?:[bB][nN]|[mMkK]|pp)?(?![\w])")

HEDGES = [
    r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bpossibly\b", r"\bperhaps\b", r"\blikely\b", r"\bprobably\b",
    r"\bpreliminary\b", r"\bunconfirmed\b", r"\bunverified\b", r"\breportedly\b", r"\ballegedly\b",
    r"\bestimated?\b", r"\best\.", r"\bapprox(?:imately|\.)?\b", r"\baround\b", r"\babout\b", r"~", r"\bsuggests?\b",
    r"\bappears?\b", r"\bseems?\b", r"\bnot yet\b", r"\bto be confirmed\b", r"\btbc\b", r"\bif\b",
    r"\bpending\b", r"\bdraft\b", r"\bpotentially\b", r"\broughly\b", r"\bpresumably\b", r"\bclaims?\b",
]
HEDGE_RE = re.compile("|".join(HEDGES), re.I)
STRONG_HEDGE_RE = re.compile(
    r"\bmay\b|\bmight\b|\bpossibly\b|\blikely\b|\bprobably\b|\bpreliminary\b|\bunconfirmed\b|\bunverified\b|"
    r"\bunvalidated\b|\breportedly\b|\ballegedly\b|\bestimated?\b|\best\.|\bapprox(?:imately|\.)?\b|~|"
    r"\bto be confirmed\b|\btbc\b|\bpending\b|\bneeds? (?:validation|verification|confirmation)\b|\bdisputed\b",
    re.I,
)
DOUBT_RE = re.compile(r"\?|\bdoubt\w*|\bunclear\b|\bunconfirmed\b|\bverify\b|\bverifying\b|\bcheck(?:ing)?\b|"
                      r"\bflag\w*|\bpending\b|\bdisputed?\b|\bconflict\w*|\bvs\.?\b|\bnot sure\b", re.I)
CERTAIN = [
    r"\bconfirmed\b", r"\bverified\b", r"\bdefinitely\b", r"\bcertainly\b", r"\bconclusive(?:ly)?\b",
    r"\bproven\b", r"\bestablished\b", r"\blocked\b", r"\bexactly\b", r"\bguaranteed\b", r"\bresolved\b",
    r"\bcompleted?\b", r"\bsuccessfully\b", r"\bfinal\b", r"\bundisputed\b", r"\bfact\b", r"\bwill\b",
    r"\ball\b", r"\bdefinitive\b", r"\bclearly\b",
]
CERTAIN_RE = re.compile("|".join(CERTAIN), re.I)
CORRECT_RE = re.compile(
    r"\bhallucinat\w*|\bretract\w*|\bcorrection\b|\bincorrect\b|\bwrong\b|\bdoes(?:n't| not) exist|"
    r"\bnever existed\b|\bno (?:such|existing)\b|\bnothing ever existed\b|\bghost\b|\bfabricat\w*|\bnot real\b|"
    r"\bdeja[- ]vu\b|\bempty\b|\bzero\b|\bdebunk\w*|\bmistaken\b|\berroneous\b|\bwithdraw\w*|\bnot accurate\b|"
    r"\bupdate:|\bactually\b|\bno list\b|\bvanished\b",
    re.I,
)
QUERY_RE = re.compile(r"\?\s*$|\bcan you (?:give|confirm|verify|check)\b|\bis (?:this|that|it) (?:the )?correct\b|\bdo we\b|\bwhere is\b", re.I)
ACT_RE = re.compile(
    r"\b(?:i|we|i've|we've|i have|we have)\s+(?:just\s+)?(?:sent|exported|created|uploaded|emailed|compiled|"
    r"built|added|posted|shared|drafted|finished|completed)\b|\bexport(?:ed)? completed\b|\bsuccessfully (?:\w+ed)\b|"
    r"\bhas been (?:sent|exported|created|uploaded)\b",
    re.I,
)
VERIFY_RE = re.compile(
    r"\bverif(?:ied|ication)\b|\bconfirmed\b|\breproduced\b|\bchecked\b|\bsha-?256\b|\bhash\b|\bvalidated\b|"
    r"\bcross-?checked\b|\btested\b|\bdouble-?checked\b",
    re.I,
)
ATTRIB_RE = re.compile(
    r"\((?:per|via|from|h/t)\s+([^)]{1,40})\)|\b(?:per|according to|as reported by|reported by|from|via|citing|"
    r"cited by|source:)\s+(?:the\s+)?([A-Z][\w.\- ]{1,40}?)(?=[,.;:)\n]|\s+(?:report|survey|study|data|says|said)|$)",
)


def numbers(text: str) -> list[str]:
    return [m.group(1).replace(",", "") for m in NUM.finditer(text or "")]


def hedge_markers(text: str) -> list[str]:
    return [m.group(0).lower() for m in HEDGE_RE.finditer(text or "")]


def certainty(text: str) -> float:
    """Ordinal certainty in [0,1]: 0.5 neutral, lower with hedges, higher with certainty markers."""
    h = len(hedge_markers(text))
    c = len(CERTAIN_RE.findall(text or ""))
    return round(max(0.05, min(0.95, 0.6 + 0.12 * c - 0.15 * h)), 2)


# a named source in brackets: "(Halberd & Pike analyst note)", "(Orrin Retail Index, 2025)"; two or more capitalised words
# (a masked pack's "[source]" placeholder counts as a named source)
PAREN_SOURCE_RE = re.compile(r"\(\s*([A-Z][a-z]+(?:\s+(?:&\s+|and\s+|of\s+)?[A-Z][a-z]+)+\b|\[source\])[^()]{0,60}\)")


_TIME_RE = re.compile(r"\d{1,2}:\d\d|\b[AP]M\b|\bPT\b|\bUTC\b")


def cited_source(text: str, near: int | None = None) -> str | None:
    """The source a text credits: an attribution ("per X", "(via X)") or a named source in brackets, ignoring
    brackets that hold a time ("(Claude Opus 4, 18:46 PM)"). With `near` (a position, e.g. the claim's figure), the
    candidate closest to it: "23.8% (Orrin Index), 37.4% (Veltrane Q2)" credits Veltrane."""
    text = text or ""
    def pick(hits):
        hits = [h for h in hits if h[1]]
        if not hits:
            return None
        return hits[0][1] if near is None else min(hits, key=lambda h: abs(h[0] - near))[1]
    attrib = [(m.start(), re.split(r"\s*[@,;]", (m.group(1) or m.group(2) or "").strip())[0].strip())
              for m in ATTRIB_RE.finditer(text)]
    attrib = [a for a in attrib if not _TIME_RE.search(a[1]) and re.search(r"[A-Za-z]", a[1])]  # "(from 19:28:20 PT)" is a time
    paren = [(m.start(), m.group(1).strip()) for m in PAREN_SOURCE_RE.finditer(text) if not _TIME_RE.search(m.group(0))]
    if near is None:  # attribution phrases ("per X") first
        return pick(attrib) or pick(paren)
    return pick(attrib + paren)


def stance(text: str) -> str:
    t = text or ""
    if CORRECT_RE.search(t):
        return "correct"
    if QUERY_RE.search(t):
        return "query"
    if VERIFY_RE.search(t) and CERTAIN_RE.search(t):
        return "claim_verified"
    if ACT_RE.search(t):
        return "act"
    if len(hedge_markers(t)) >= 1 and certainty(t) < 0.5:
        return "hedge"
    return "assert"


def tokens(text: str) -> list[str]:
    return [w.lower().strip(".") for w in WORD.findall(text or "")]


def shingles(text: str, n: int = 4) -> set[tuple[str, ...]]:
    t = tokens(text)
    return {tuple(t[i : i + n]) for i in range(max(0, len(t) - n + 1))}


def overlap(a: str, b: str) -> float:
    """Containment of child (b) 4-gram shingles in parent (a), with a token-Jaccard fallback for short texts."""
    sa, sb = shingles(a), shingles(b)
    if sa and sb:
        return len(sa & sb) / max(1, min(len(sa), len(sb)))
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def longest_common_run(a: str, b: str) -> int:
    """Length in tokens of the longest common contiguous token run."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0
    best = 0
    prev = [0] * (len(tb) + 1)
    for i in range(1, len(ta) + 1):
        cur = [0] * (len(tb) + 1)
        ai = ta[i - 1]
        for j in range(1, len(tb) + 1):
            if ai == tb[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def sentence_around(text: str, start: int, end: int, limit: int = 320) -> str:
    """The line or sentence around [start, end), capped at `limit` characters."""
    lo = max(text.rfind("\n", 0, start), max(text.rfind(". ", 0, start), text.rfind("! ", 0, start)))
    lo = 0 if lo < 0 else lo + 1
    hi_candidates = [i for i in (text.find("\n", end), text.find(". ", end)) if i != -1]
    hi = min(hi_candidates) + 1 if hi_candidates else len(text)
    if hi - lo > limit:
        mid = (start + end) // 2
        lo = max(lo, mid - limit // 2)
        hi = min(hi, lo + limit)
    return text[lo:hi].strip()
