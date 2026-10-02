"""Stemma answers a fair-test task pack from exactly what an LLM analyst gets (docs/design/Q4_FAIR_TEST.md).

Input: the pack (swarm folder + TASK.md). Stemma ingests the folder through the Hugging Face adapter, builds each
claim's seed from its TASK.md description (no answer-key information), traces it rules-only, and writes answer.json
in the same format the analyst must use. Its own "claim" lineage is the answer.

    python -m stemma.fairtest.answer out/fairtest/<pack>
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

from stemma.adapters import aivillage
from stemma.engine import trace as trace_mod
from stemma.engine.sources import independent_sources
from stemma.engine.describe import seed_from_description
from stemma.schema import read_events, read_jsonl

_CLAIM = re.compile(r"^- \*\*(claim_\d+)\*\*: (.+)$", re.M)


def _village(folder: Path) -> str:
    with gzip.open(folder / "agents.jsonl.gz", "rt", encoding="utf-8") as f:
        return json.loads(f.readline())["village_id"]


def _probabilities(edge: dict, mby: dict) -> dict:
    """Link probabilities (stemma/engine/probs.py), when the ledger has them: the chosen parent's, each alternative's
    (same order as `alternatives`), the actor's own earlier belief and independent origin."""
    if "p" not in edge:
        return {}
    return {"p": edge["p"], "alternatives_p": [a.get("p") for a in edge.get("alternatives", []) if a["parent_mention"] in mby],
            "p_own": edge.get("p_own"), "p_independent": edge.get("p_independent"), "p_unlisted": edge.get("p_unlisted")}


def answer(pack: Path, use_llm: bool = False, judge: bool = False, expand: bool = False, match: str = "exact") -> dict:
    folder = pack / "swarm"
    tmp = Path(tempfile.mkdtemp(prefix="stemma_answer_"))
    parquet = tmp / "events.parquet"
    aivillage.ingest(SimpleNamespace(source=str(folder), village=_village(folder), start="1900-01-01",
                                     end="2999-12-31", out=str(parquet), no_cache=True))
    events = read_events(parquet)
    corpus = [e.get("text") or "" for e in events]
    claims = dict(_CLAIM.findall((pack / "TASK.md").read_text()))
    strip = re.compile(r"\s*\(the claim as it circulates in the team that uses board:\S+?\)\s*$")
    seeds = {k: seed_from_description(k, "pack", strip.sub("", d), corpus) for k, d in claims.items()}
    if expand:  # add sentences an LLM judge says refer to the claim, as exact strings
        from stemma.fairtest.expand import judged_sentences
        for k, d in claims.items():
            m = re.search(r"board:(\S+?)\)", d)
            team = {e["actor"] for e in events if m and e["channel"] == f"board:{m.group(1)}"}
            evs = [e for e in events if not team or e["actor"] in team]
            judged = judged_sentences(evs, strip.sub("", d))
            # same decoy gate as exact matches: a judged sentence carrying the claim's number needs a content word
            sd = seeds[k]
            vals = [re.compile(r) for r in sd.regexes[:sd.extra.get("value_patterns", 0)]]
            ctx = re.compile(sd.context_regex) if sd.context_regex else None
            judged = [x for x in judged if not (ctx and any(v.search(x) for v in vals) and not ctx.search(x))]
            # the task names every claim: drop judged sentences that carry another claim's value but not this one's
            others = [re.compile(r) for k2, s2 in seeds.items() if k2 != k
                      for r in s2.regexes[:s2.extra.get("value_patterns", 0)]]
            seeds[k].strings = [x for x in judged if any(v.search(x) for v in vals) or not any(o.search(x) for o in others)]
    # trace() loads its inputs through load_dataset; point it at this pack's events and seeds for the call.
    original, original_find = trace_mod.load_dataset, trace_mod.find_mentions

    def events_for(key: str) -> list[dict]:
        """A description naming a team ("... board:g1") restricts the trace to that team's agents."""
        m = re.search(r"board:(\S+?)\)", claims[key])
        if not m:
            return events
        team = {e["actor"] for e in events if e["channel"] == f"board:{m.group(1)}"}
        return [e for e in events if e["actor"] in team]
    if judge:  # confirm each found mention with an LLM judge before parents are inferred
        from stemma.fairtest.judge import confirm
        trace_mod.find_mentions = lambda ev, seed, **k: confirm(original_find(ev, seed, **k), seed.description)
    out: dict = {"claims": {}}
    try:
        for key in claims:
            ev_k = events_for(key)
            trace_mod.load_dataset = lambda *a, _ev=ev_k, **k: ("pack", _ev, seeds)
            led = trace_mod.trace("pack", key, use_llm=use_llm, quiet=True, out=tmp / f"{key}.jsonl", match=match)
            rows = read_jsonl(led)
            if os.environ.get("STEMMA_LEARN_VALUES", "1") == "1":  # second pass with values learned from corrections
                from stemma.engine.describe import learned_context, learned_values, with_context, with_values
                spans = [r.get("span_text") or "" for r in rows if r["type"] == "mention" and r.get("stance") == "correct"]
                learned = learned_values(seeds[key], spans)
                ctx_words = []
                if os.environ.get("STEMMA_LEARN_CONTEXT", "0") == "1":
                    confident = [r.get("span_text") or "" for r in rows if r["type"] == "mention"]
                    ctx_words = learned_context(seeds[key], confident, [e.get("text") or "" for e in ev_k])
                if learned or ctx_words:
                    seeds[key] = with_context(with_values(seeds[key], learned), ctx_words)
                    led = trace_mod.trace("pack", key, use_llm=use_llm, quiet=True, out=tmp / f"{key}.jsonl", match=match)
                    rows = read_jsonl(led)
            if os.environ.get("STEMMA_ANSWER_LEDGERS"):  # keep each claim's ledger next to the answer (diagnostics)
                (pack / "ledgers").mkdir(exist_ok=True)
                (pack / "ledgers" / f"{key}{'_matchllm' if match == 'llm' else ''}.jsonl").write_text(led.read_text())
            mby = {m["mention_id"]: m for m in rows if m["type"] == "mention"}
            n_src = independent_sources(rows) if os.environ.get("STEMMA_SOURCES", "lineage") != "off" else {}
            sel = {k for k, m in mby.items() if m["cluster"] == "claim"}
            roots = sorted((m for k, m in mby.items() if k in sel and m["is_root"]), key=lambda m: m["ts"])
            actors = sorted({m["actor"] for k, m in mby.items() if k in sel})
            corrected = sorted({m["actor"] for k, m in mby.items() if k in sel and m["stance"] == "correct"})
            cr = next((r for r in rows if r["type"] == "correction_reach"), None)
            if cr and os.environ.get("STEMMA_REACH_EXPOSURE", "1") == "1":
                # the task asks for every agent that SAW or repeated the claim (and saw or made a correction): add
                # the agents the trace's exposure model says were reached, not only those who wrote a mention
                actors = sorted(set(actors) | set(cr.get("claim_actors") or []))
                corrected = sorted((set(corrected) | set(cr.get("corrected_actors") or [])) & set(actors))
            out["claims"][key] = {
                "origin_event": roots[0]["event_id"] if roots else None,
                "edges": [{"child": mby[r["child_mention"]]["event_id"], "parent": mby[r["parent_mention"]]["event_id"],
                           "labels": r["labels"], "label_rationale": r.get("label_rationale", ""),
                           "alternatives": [mby[a["parent_mention"]]["event_id"] for a in r.get("alternatives", [])
                                            if a["parent_mention"] in mby],
                           **({"independent_sources": n_src[r["child_mention"]]} if n_src else {}),
                           **_probabilities(r, mby)}
                          for r in rows if r["type"] == "edge" and r["child_mention"] in sel],
                "claim_actors": actors, "corrected_actors": corrected}
    finally:
        trace_mod.load_dataset, trace_mod.find_mentions = original, original_find
    name = "answer.stemma" + ("_judge" if judge else "") + ("_expand" if expand else "") + \
        ("_matchllm" if match == "llm" else "") + ".json"
    (pack / name).write_text(json.dumps(out, indent=1))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Stemma's answer to a fair-test task pack")
    p.add_argument("pack")
    p.add_argument("--llm", action="store_true", help="also use Stemma's LLM steps (default: rules only)")
    p.add_argument("--judge", action="store_true", help="confirm found mentions with an LLM judge (Haiku, cached)")
    p.add_argument("--expand", action="store_true", help="add mentions an LLM judge finds by meaning (Haiku, cached)")
    p.add_argument("--match", choices=["exact", "llm"], default="exact",
                   help="claim matching (stemma trace --match); llm writes answer.stemma_matchllm.json")
    a = p.parse_args(argv)
    res = answer(Path(a.pack), use_llm=a.llm, judge=a.judge, expand=a.expand, match=a.match)
    print({k: len(v["edges"]) for k, v in res["claims"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
