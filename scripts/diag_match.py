"""Where do key mentions go between exact and LLM matching? (docs/design/FIX_BATCH_1.md, item 1). Development data only.

    python scripts/diag_match.py out/devscore_tune [--cond reads] [--json out.json]

For every pack claim, traces with `--match exact` and `--match llm` exactly as `stemma.fairtest.answer` does (seed
from the TASK.md description; LLM calls cached), then counts the key's true-lineage mentions (key.json):
- in the ledger at all, and in the claim lineage the answer reports (cluster "claim");
- exact mentions the LLM path dropped (split into key mentions and others), and whether every dropped mention's
  figure statements had an explicit "different" verdict, or some had no verdict (left out of the judge's reply);
- key mentions that are in the LLM ledger but outside the claim lineage, and why (their lineage's root);
- judge replies shorter than their batch.
Run it with PYTHONPATH pointing at another checkout to diagnose that version.
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

from stemma.adapters import aivillage
from stemma.engine import match as mt
from stemma.engine import trace as trace_mod
from stemma.engine.describe import seed_from_description
from stemma.fairtest.answer import _CLAIM, _village
from stemma.schema import read_events, read_jsonl

REPLIES: list[tuple[int, int]] = []


def _wrap():
    orig = mt._complete

    def rec(prompt, purpose):
        res = orig(prompt, purpose)
        if purpose.startswith("match:judge"):
            n = int(re.search(r"(\d+) answers in all", prompt).group(1))
            ans = res.get("answers") if isinstance(res, dict) else None
            REPLIES.append((n, len(ans or [])))
        return res
    mt._complete = rec


def run_pack(pack: Path, key: dict) -> list[dict]:
    tmp = Path(tempfile.mkdtemp(prefix="diag_"))
    aivillage.ingest(SimpleNamespace(source=str(pack / "swarm"), village=_village(pack / "swarm"), start="1900-01-01",
                                     end="2999-12-31", out=str(tmp / "e.parquet"), no_cache=True))
    events = read_events(tmp / "e.parquet")
    corpus = [e.get("text") or "" for e in events]
    claims = dict(_CLAIM.findall((pack / "TASK.md").read_text()))
    rows = []
    for ck, desc in claims.items():
        seeds = {ck: seed_from_description(ck, "pack", desc, corpus)}
        trace_mod.load_dataset = lambda *a, **k: ("pack", events, seeds)
        led = {}
        for matcher in ("exact", "llm"):
            p = trace_mod.trace("pack", ck, use_llm=False, quiet=True, out=tmp / f"{ck}_{matcher}.jsonl", match=matcher)
            led[matcher] = [r for r in read_jsonl(p) if r["type"] == "mention"]
        T = {m["event_id"] for m in key["mentions"] if m["claim_key"] == ck and not m["is_decoy"]}
        D = {m["event_id"] for m in key["mentions"] if m["claim_key"] == ck and m["is_decoy"]} - T
        E = {m["event_id"]: m for m in led["exact"]}
        L = {m["event_id"]: m for m in led["llm"]}
        Ec = {e for e, m in E.items() if m["cluster"] == "claim"}
        Lc = {e for e, m in L.items() if m["cluster"] == "claim"}
        dropped = set(E) - set(L)
        out_claim = (set(L) - Lc) & T
        roots = {}
        for e in out_claim:
            c = L[e]["cluster"]
            roots[c] = roots.get(c, 0) + 1
        root_kind = {c: ("llm" if any(m["mention_id"] == c and m.get("match") == "llm" for m in led["llm"]) else "exact")
                     for c in roots}
        rows.append({"pack": f"{pack.parent.parent.name}/{pack.name}", "claim": ck, "desc": desc[:70],
                     "key": len(T), "exact_all": len(set(E) & T), "exact_claim": len(Ec & T),
                     "llm_all": len(set(L) & T), "llm_claim": len(Lc & T),
                     "dropped": len(dropped), "dropped_key": len(dropped & T), "dropped_decoy": len(dropped & D),
                     "added": len(set(L) - set(E)), "added_key": len((set(L) - set(E)) & T),
                     "key_outside_claim_llm": len(out_claim), "key_outside_claim_exact": len((set(E) - Ec) & T),
                     "outside_lineages": len(roots), "outside_roots_llm_matched": sum(1 for c in roots if root_kind[c] == "llm"),
                     "llm_roots": sum(1 for m in led["llm"] if m["is_root"]), "exact_roots": sum(1 for m in led["exact"] if m["is_root"]),
                     "decoys_in_claim_exact": len(Ec & D), "decoys_in_claim_llm": len(Lc & D)})
        print(json.dumps(rows[-1]), flush=True)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--cond", default="reads")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    _wrap()
    rows = []
    for kp in sorted(Path(a.root).glob("*/key.json")):
        rows += run_pack(kp.parent / "packs" / a.cond, json.loads(kp.read_text()))
    short = [(n, k) for n, k in REPLIES if k < n]
    print(f"judge replies: {len(REPLIES)}, shorter than their batch: {len(short)} "
          f"({sum(n - k for n, k in short)} items unanswered)")
    if a.json:
        Path(a.json).write_text(json.dumps({"rows": rows, "replies": REPLIES}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
