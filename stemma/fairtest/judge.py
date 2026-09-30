"""LLM confirmation of found mentions (docs/design/Q2_CLAIM_MATCHING.md, recommended design step 3).

Given the mentions exact matching found for one claim, ask Claude Haiku in batches whether each sentence states,
questions, corrects or refers to the described claim, and drop the ones it rejects before parents are inferred.
Results are cached on disk by prompt hash (cache/judge/), so re-runs cost nothing.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from stemma.schema import ROOT

CACHE = ROOT / "cache" / "judge"
PROMPT = """Reference claim: {ref}
For each numbered sentence (from an AI agent's message or notes), answer "same": true if it states, questions,
corrects, or refers to THE SAME CLAIM as the reference (the same quantity about the same thing), even if reworded,
with a different number, or a different source; false if it is about a different quantity that merely shares a
number or topic. Reply JSON only: {{"answers": [{{"i": n, "same": true|false}}]}}

{lines}"""


def _call(prompt: str, model: str) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / (hashlib.sha1((model + prompt).encode()).hexdigest() + ".json")
    if p.exists():
        return json.loads(p.read_text())
    for _ in range(3):
        r = subprocess.run(["claude", "-p", "--model", model, "--tools", ""], input=prompt, capture_output=True,
                           text=True, timeout=300, env={**os.environ, "MAX_THINKING_TOKENS": "0"})
        m = re.search(r"\{.*\}", r.stdout, re.S)
        try:
            out = json.loads(m.group(0))
            p.write_text(json.dumps(out))
            return out
        except Exception:
            continue
    return {"answers": []}


def confirm(mentions: list[dict], description: str, model: str = "haiku", batch: int = 40) -> list[dict]:
    """Mentions the judge accepts. A mention it gives no answer for is kept (fail open)."""
    keep = []
    for k in range(0, len(mentions), batch):
        chunk = mentions[k:k + batch]
        lines = "\n".join(f"{i}. {' '.join((m.get('span_text') or '').split())[:400]}" for i, m in enumerate(chunk))
        ans = {a.get("i"): a.get("same") for a in _call(PROMPT.format(ref=description, lines=lines), model).get("answers", [])
               if isinstance(a, dict)}
        keep += [m for i, m in enumerate(chunk) if ans.get(i) is not False]
    return keep
