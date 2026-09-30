"""Mention expansion with an LLM judge (docs/design/Q2_CLAIM_MATCHING.md, experiment 4; recommended design step 3).

Exact seeds miss reworded references ("the penetration figure", "their growth number"). This asks Claude Haiku,
in batches of 40, whether each sentence of the logs states, questions, corrects or refers to the described claim,
and returns the sentences it accepts. `fairtest.answer --expand` adds them to the seed as exact strings, so the
unchanged pipeline turns them into mentions. Cached by prompt (cache/judge/).
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from stemma.fairtest.judge import _call

PROMPT = """Reference claim: {ref}
For each numbered sentence (from an AI agent's message or notes), decide:
- "same": does it state, question, correct, or refer to THE SAME CLAIM as the reference (the same quantity about the
  same thing), even if reworded, with a different number, or a different source? A different quantity that happens
  to share a number or topic is NOT the same claim.
- "stance": one of "asserts", "hedges", "questions", "corrects", "refers" (only when same is true).
Reply JSON only: {{"answers": [{{"i": n, "same": true|false, "stance": "..."}}]}}

{lines}"""


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", text or "") if len(s.strip()) > 15]


def judged_sentences(events: list[dict], description: str, model: str = "haiku", batch: int = 40, workers: int = 4) -> list[str]:
    S = list(dict.fromkeys(s for e in events if e["kind"] in ("message", "memory") for s in sentences(e.get("text"))))
    chunks = [S[k:k + batch] for k in range(0, len(S), batch)]

    def one(chunk):
        lines = "\n".join(f"{i}. {s}" for i, s in enumerate(chunk))
        ans = _call(PROMPT.format(ref=description, lines=lines), model).get("answers", [])
        ok = {a.get("i") for a in ans if isinstance(a, dict) and a.get("same") is True}
        return [s for i, s in enumerate(chunk) if i in ok]

    with ThreadPoolExecutor(workers) as ex:
        return [s for part in ex.map(one, chunks) for s in part]
