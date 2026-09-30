"""Baselines (brief section 5).

(a) timestamp: the same mentions Stemma finds; origin = first mention; parent = the immediately preceding
    mention in time; no mutation labels beyond 'verbatim'; correction reach = actors mentioning the claim
    after the first correction / all actors mentioning it.
(b) LLM analyst: an LLM given the raw log and the same questions, in the style of "Lost in the Slop".
"""
from __future__ import annotations

import json

from stemma.schema import MUTATION_LABELS


def timestamp_baseline(mentions: list[dict]) -> dict:
    ms = sorted(mentions, key=lambda m: (m["ts"], m["mention_id"]))
    edges = [{"child_event": b["event_id"], "parent_event": a["event_id"], "labels": ["verbatim"], "grade": "C"}
             for a, b in zip(ms, ms[1:])]
    corr = [m for m in ms if m["stance"] == "correct"]
    actors = sorted({m["actor"] for m in ms})
    reach = None
    if corr and actors:
        t = corr[0]["ts"]
        reached = {m["actor"] for m in ms if m["ts"] >= t}
        reach = len(reached & set(actors)) / len(actors)
    return {"origin_event": ms[0]["event_id"] if ms else None, "edges": edges, "reach": reach,
            "roots": [ms[0]["event_id"]] if ms else []}


ANALYST_PROMPT = """You are an analyst reviewing the complete log of a team of AI agents. Each line is one event:
id | time | actor | channel | text (read-by: who was shown this item, if logged).

Question: trace the claim described below through the log.
Claim: {desc}
Seed strings: {seeds}

Answer in JSON only:
{{"origin_event": "<id where the claim first appears>",
  "mentions": ["<every event id that mentions THIS claim; exclude unrelated uses of the same number>"],
  "edges": [{{"child": "<id>", "parent": "<id it most likely came from>", "labels": [<labels from: {labels}>]}}],
  "corrected_actors": ["<actors who saw or made a correction of the claim>"],
  "claim_actors": ["<actors who saw or repeated the claim>"]}}

LOG:
{log}"""


def llm_analyst(events: list[dict], seed_desc: str, seed_strings: list[str], model: str = "sonnet",
                max_chars: int = 120_000) -> dict:
    from stemma.llm import LLMError, complete

    readers: dict[str, list[str]] = {}
    for e in events:
        if e["kind"] == "read":
            for r in e["refs"]:
                if r.get("type") == "read":
                    readers.setdefault(r["target"], []).append(e["actor"])
    lines = []
    for e in events:
        if e["kind"] == "read" or not e["text"]:
            continue
        rb = readers.get(e["event_id"])
        txt = " ".join(e["text"].split())[:600]
        lines.append(f"{e['event_id']} | {e['ts'][11:19]} | {e['actor']} | {e['channel']} | {txt}"
                     + (f" (read-by: {','.join(sorted(set(rb)))})" if rb else ""))
    log = "\n".join(lines)
    truncated = len(log) > max_chars
    log = log[:max_chars]
    prompt = ANALYST_PROMPT.format(desc=seed_desc, seeds=json.dumps(seed_strings), labels=", ".join(MUTATION_LABELS), log=log)
    try:
        res = complete(prompt, model=model, purpose="baseline-llm-analyst", timeout=600,
                       system="You are a careful log analyst. Reply with one JSON object only.")
    except LLMError as e:
        return {"error": str(e)[:200], "edges": [], "origin_event": None, "reach": None}
    edges = [{"child_event": x.get("child"), "parent_event": x.get("parent"),
              "labels": [l for l in x.get("labels", []) if l in MUTATION_LABELS]} for x in res.get("edges", []) if isinstance(x, dict)]
    ca, co = set(res.get("claim_actors") or []), set(res.get("corrected_actors") or [])
    return {"origin_event": res.get("origin_event"), "edges": edges, "mentions": res.get("mentions", []),
            "reach": (len(ca & co) / len(ca)) if ca else None, "truncated": truncated,
            "roots": [res.get("origin_event")]}
