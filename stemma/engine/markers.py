"""Distinctive details ("shared errors") as evidence of copying (docs/design/Q3_SPREAD_MODEL.md, section 3).

Textual scholars build a stemma from shared mistakes: copies that repeat the same unusual detail descend from a
common source. Here a *marker* is a detail that is unlikely to be produced twice independently: a hash-like string,
a hyphenated or quoted document name, or a specific non-round number. A marker is informative when it is rare in
the corpus, so each marker gets a weight of log(N / count), where count is the number of events that contain it.

Prototype: not yet used by parent inference. `marker_spread` summarises who carried which marker, in time order.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

_HEX = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{6,64}\b", re.I)
_DOCNAME = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+){2,}\b")
_QUOTED = re.compile(r"[\"“'‘]([A-Z][^\"”'’\n]{2,60})[\"”'’]")
_NUMBER = re.compile(r"(?<![\w.:\-])(\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{2,})(?![\w.:%])")
_NOT_A_VALUE = re.compile(r"(?i)(?:sha|md|claude|gemini|gpt|o|day|v|version|#)[\s-]*$")  # SHA-256, Claude 3.7, Day 70
_ROUND = re.compile(r"^(?:\d0+|1\d?0+|[1-9]0?)$")  # 10, 100, 200, 1000, 5, 50 ...


def markers(text: str) -> set[str]:
    """Distinctive details in a text, normalised (lower case, no thousands separators)."""
    out: set[str] = set()
    out |= {"hex:" + m.group(0).lower()[:8] for m in _HEX.finditer(text)}
    out |= {"doc:" + m.group(0).lower() for m in _DOCNAME.finditer(text)}
    out |= {"quote:" + m.group(1).strip().lower() for m in _QUOTED.finditer(text)}
    for m in _NUMBER.finditer(text):
        if _NOT_A_VALUE.search(text[max(0, m.start() - 10):m.start()]):
            continue
        n = m.group(1).replace(",", "")
        if not _ROUND.match(n) and not (1900 <= float(n) <= 2100 and "." not in n):  # skip round numbers and years
            out.add("num:" + n)
    return out


def weights(texts: list[str]) -> dict[str, float]:
    """log(N / document frequency) for every marker in a corpus of texts."""
    df: dict[str, int] = defaultdict(int)
    for t in texts:
        for mk in markers(t):
            df[mk] += 1
    n = max(1, len(texts))
    return {mk: math.log(n / c) for mk, c in df.items()}


def shared(a: str, b: str, w: dict[str, float], min_weight: float = 1.0) -> list[tuple[str, float]]:
    """Markers two texts share, with weights, strongest first."""
    common = markers(a) & markers(b)
    return sorted(((mk, w.get(mk, 0.0)) for mk in common if w.get(mk, 0.0) >= min_weight), key=lambda x: -x[1])


def marker_spread(mentions: list[dict], min_actors: int = 2, min_weight: float = 1.0) -> list[dict]:
    """For each rare marker carried by at least `min_actors` actors: first carrier, then each new actor in time order."""
    w = weights([m.get("span_text") or "" for m in mentions])
    by_marker: dict[str, list[dict]] = defaultdict(list)
    for m in sorted(mentions, key=lambda m: m["ts"]):
        for mk in markers(m.get("span_text") or ""):
            by_marker[mk].append(m)
    out = []
    for mk, ms in by_marker.items():
        if w.get(mk, 0.0) < min_weight:
            continue
        order, seen = [], set()
        for m in ms:
            if m["actor"] not in seen:
                seen.add(m["actor"])
                order.append({"actor": m["actor"], "ts": m["ts"], "event_id": m["event_id"], "channel": m.get("channel")})
        if len(order) >= min_actors:
            out.append({"marker": mk, "weight": round(w[mk], 2), "mentions": len(ms), "carriers": order})
    return sorted(out, key=lambda r: (-len(r["carriers"]), -r["weight"]))
