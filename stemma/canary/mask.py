"""Masked condition for the fair test (docs/design/Q4_FAIR_TEST.md, section 2).

Replaces every coined claim name and source name in canary events with a neutral placeholder, so that neither
Stemma nor an LLM analyst can find mentions by exact name. The grader keeps using the original events and ground
truth: event ids and timestamps are unchanged, only `text` is rewritten.
"""
from __future__ import annotations

import re

PLACEHOLDER = "[source]"


def names_to_mask(ground_truth: dict) -> list[str]:
    """Coined tokens and cited source names of every planted claim, longest first."""
    names: set[str] = set()
    for c in ground_truth.get("claims", []):
        names |= {t for t in (c.get("tokens") or [c.get("token")]) if t}
        if c.get("source"):
            names.add(c["source"])
            names |= {p.strip() for p in re.split(r"\s*/\s*", c["source"]) if p.strip()}
    return sorted(names, key=len, reverse=True)


def mask_text(text: str, names: list[str]) -> str:
    if not names or not text:
        return text
    rx = re.compile(r"(?i)\b(?:" + "|".join(re.escape(n) for n in names) + r")\w*")
    return rx.sub(PLACEHOLDER, text)


def mask_events(events: list[dict], ground_truth: dict) -> list[dict]:
    """Copies of the events with coined names masked in `text`."""
    names = names_to_mask(ground_truth)
    return [{**e, "text": mask_text(e.get("text") or "", names)} for e in events]
