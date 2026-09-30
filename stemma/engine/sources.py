"""Effective number of independent sources (docs/design/Q3_SPREAD_MODEL.md, section 4).

For each mention in a ledger: take its candidate sources (the chosen parent and the ranked alternatives), follow
each back through chosen parents to a root, and count distinct roots. Three agents repeating one origin count as one
source; a mention whose candidates lead back to two independently planted origins counts as two.
"""
from __future__ import annotations

from collections import Counter


def independent_sources(rows: list[dict]) -> dict[str, int]:
    """{mention_id: number of distinct roots reachable through its candidate sources} (roots count as 1)."""
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}

    def root(mid: str) -> str:
        seen = set()
        while mid in edges and mid not in seen:
            seen.add(mid)
            mid = edges[mid]["parent_mention"]
        return mid

    out = {}
    for r in rows:
        if r.get("type") != "mention":
            continue
        e = edges.get(r["mention_id"])
        if not e:
            out[r["mention_id"]] = 1
            continue
        cands = [e["parent_mention"]] + [a["parent_mention"] for a in e.get("alternatives", [])]
        out[r["mention_id"]] = len({root(c) for c in cands})
    return out


def summary(rows: list[dict]) -> dict:
    n = independent_sources(rows)
    c = Counter(n.values())
    return {"mentions": len(n), "by_sources": dict(sorted(c.items())), "roots": sum(1 for r in rows if r.get("type") == "mention" and r.get("is_root"))}
