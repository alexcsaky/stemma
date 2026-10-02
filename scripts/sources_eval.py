"""Independent-source counts against a key, per method (docs/design/INDEPENDENT_SOURCES.md). Development data only.

    STEMMA_ANSWER_LEDGERS=1 python scripts/heldout_score.py ROOT --run [--match llm]   # answers plus ledgers
    python scripts/sources_eval.py ROOT [ROOT ...] [--match exact|llm] [--md out.md]

ROOT holds <swarm>/key.json and <swarm>/packs/<condition>/ with the answer file and ledgers/<claim>.jsonl (kept when
STEMMA_ANSWER_LEDGERS is set). The population is the one scripts/heldout_score.py scores: children of the answer's
edges that are true-lineage key mentions and not planted origins. Methods: `edges` (the scorer's count from the
answer's parent and alternatives, used before 2 Oct 2026), `roots` (sources.py before 2 Oct 2026, on the whole
ledger) and `lineage` with the given settings.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stemma.engine import sources  # noqa: E402

BUCKETS = ("1", "2", "3+")


def bucket(n: int) -> str:
    return "3+" if n >= 3 else str(max(1, n))


def edges_count(edges: list[dict]) -> dict[str, int]:
    parent = {e["child"]: e["parent"] for e in edges}

    def root(x):
        seen = set()
        while x in parent and x not in seen:
            seen.add(x); x = parent[x]
        return x
    return {e["child"]: len({root(x) for x in [e["parent"]] + list(e.get("alternatives") or [])}) for e in edges}


def evaluate(roots: list[Path], match: str, methods: dict) -> dict:
    """{(condition, method): {bucket: Counter(n, agree, over, under)}}"""
    suffix = "_matchllm" if match == "llm" else ""
    res: dict = defaultdict(lambda: defaultdict(Counter))
    for root in roots:
        for sd in sorted(p.parent for p in root.glob("*/key.json")):
            key = json.loads((sd / "key.json").read_text())
            for pack in sorted((sd / "packs").iterdir()):
                ans_p = pack / f"answer.stemma{suffix}.json"
                if not ans_p.exists():
                    continue
                ans = json.loads(ans_p.read_text())["claims"]
                for c in key["claims"]:
                    ck, b = c["claim_key"], bucket(len(c["origin_events"]))
                    kc = {m["event_id"]: m["independent_sources"] for m in key["mentions"]
                          if m["claim_key"] == ck and not m["is_decoy"]}
                    edges = (ans.get(ck) or {}).get("edges") or []
                    led = pack / "ledgers" / f"{ck}{suffix}.jsonl"
                    rows = [json.loads(x) for x in led.read_text().splitlines()] if led.exists() else []
                    ev = {r["mention_id"]: r["event_id"] for r in rows if r.get("type") == "mention"}
                    for name, fn in methods.items():
                        if name == "edges":
                            got = edges_count(edges)
                        elif name == "answer":
                            got = {e["child"]: e["independent_sources"] for e in edges if "independent_sources" in e}
                        else:
                            got = {ev[m]: n for m, n in fn(rows).items()}
                        for e in edges:
                            ch = e["child"]
                            if ch not in kc or ch in c["origin_events"] or ch not in got:
                                continue
                            k, s = kc[ch], got[ch]
                            r = res[(pack.name, name)][b]
                            r["n"] += 1; r["agree"] += s == k; r["over"] += s > k; r["under"] += s < k
    return res


def table(res: dict, methods: list[str]) -> list[str]:
    L = ["| read log | method | 1 origin: agree / n (over, under) | 2 origins | 3 origins |", "|---|---|---|---|---|"]
    for cond in sorted({c for c, _ in res}):
        for m in methods:
            r = res.get((cond, m))
            if r is None:
                continue
            cells = [f"{r[b]['agree']}/{r[b]['n']} ({r[b]['over']}, {r[b]['under']})" if r[b]["n"] else "-" for b in BUCKETS]
            L.append(f"| {cond} | {m} | " + " | ".join(cells) + " |")
    return L


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--match", choices=["exact", "llm"], default="exact")
    ap.add_argument("--grid", action="store_true", help="also try other p_origin / p_alt settings")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    methods = {"edges": None, "answer": None, "roots": lambda r: sources.independent_sources(r, method="roots"),
               "lineage": lambda r: sources.independent_sources(r)}
    if a.grid:
        for po in (0.3, 0.5, 0.7, 0.9, 1.01):
            for pa in (0.0, 0.01, 0.05, 0.2):
                methods[f"lineage po={po} pa={pa}"] = (lambda po, pa: lambda r: sources.independent_sources(
                    r, p_origin=po, p_alt=pa))(po, pa)
    res = evaluate([Path(x) for x in a.roots], a.match, methods)
    text = "\n".join(table(res, list(methods)))
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
