"""Parent inference: for each mention, pick the most likely earlier mention it came from.

Candidates are earlier mentions of the same claim that the actor was exposed to (see exposure.py).
Grades (brief section 4):
  A  logged read, explicit in-text citation, or the actor's own earlier statement/memory
  B  verbatim reuse (long shared token run or high overlap) plus inferred exposure
  C  timing plus shared channel (inferred exposure, no verbatim reuse)
  D  verbatim reuse but no known exposure path
Mentions with no candidate are roots (independent origins).
"""
from __future__ import annotations

import math

from stemma.engine import textutil as tu
from stemma.engine.exposure import Exposure
from stemma.schema import parse_ts

GRADE_WEIGHT = {"A": 1.0, "B": 0.7, "C": 0.4, "D": 0.1}
VERBATIM_RUN = 8


def _cites(m: dict, event: dict) -> set[str]:
    c = set()
    if m.get("cited_source"):
        c.add(m["cited_source"])
    for r in event.get("refs") or []:
        if r.get("type") in ("attribution", "mention") and r.get("target"):
            c.add(r["target"])
    return c


def infer_parents(mentions: list[dict], events_by_id: dict[str, dict], expo: Exposure,
                  prefer_observed: bool | None = None, max_alternatives: int = 3,
                  rank_by_read: bool = True) -> list[dict]:
    """Return edges; mutates mentions with is_root and cluster."""
    if prefer_observed is None:
        prefer_observed = expo.has_reads
    ms = sorted(mentions, key=lambda m: (m["ts"], m["mention_id"]))
    edges = []
    cluster: dict[str, str] = {}
    for i, m in enumerate(ms):
        ev = events_by_id.get(m["event_id"], {})
        cited = _cites(m, ev)
        cands = []
        mt = parse_ts(m["ts"])
        for p in ms[:i]:
            if p["ts"] >= m["ts"]:
                continue
            level, why = expo.level(m["actor"], m["ts"], p["event_id"], cited=cited, child_channel=m["channel"])
            run = tu.longest_common_run(p["span_text"], m["span_text"])
            ov = tu.overlap(p["span_text"], m["span_text"])
            verbatim = run >= VERBATIM_RUN or ov >= 0.6
            if level in ("observed", "own"):
                grade = "A"
            elif level == "inferred":
                grade = "B" if verbatim else "C"
            elif verbatim and p["actor"] != m["actor"]:
                grade, why = "D", "verbatim reuse, no known exposure path"
            else:
                continue
            shared_nums = len(set(p["unit_values"].get("numbers", [])) & set(m["unit_values"].get("numbers", [])))
            dt_h = max(0.0, (mt - parse_ts(p["ts"])).total_seconds() / 3600)
            score = (GRADE_WEIGHT[grade] + ov + min(run, 20) / 40 + 0.3 * min(shared_nums, 2)
                     + 0.3 * math.exp(-dt_h / 6)
                     + (0.4 if (p["stance"] == "correct") == (m["stance"] == "correct") else 0.0)
                     + (0.5 if cited and level == "observed" and "cites" in why else 0.0))
            rts = expo.last_read(m["actor"], p["event_id"], m["ts"]) if level == "observed" else None
            cands.append({"parent": p, "grade": grade, "score": round(score, 3), "why": why, "read_ts": rts,
                          "overlap": round(ov, 3), "run": run, "level": level})
        if prefer_observed:
            # complete read log: cross-actor sources come from logged reads; the actor's own state is its
            # memory (own posts written in the same turn are siblings, not parents)
            obs = [c for c in cands if c["level"] == "observed"]
            pool = obs or [c for c in cands if c["level"] == "own" and c["parent"]["kind"] == "memory"] or cands
        else:
            pool = cands
        pool.sort(key=lambda c: (-c["score"], c["parent"]["ts"]))
        if prefer_observed and pool and pool[0]["level"] == "observed" and rank_by_read:
            # with a complete read log, the most recently read mention is the most likely source
            obs = [c for c in pool if c["level"] == "observed"]
            obs.sort(key=lambda c: ((c["parent"]["stance"] == "correct") == (m["stance"] == "correct"),
                                    c["read_ts"] or "", c["score"]), reverse=True)
            pool = obs + [c for c in pool if c["level"] != "observed"]
        if not pool:
            m["is_root"] = True
            cluster[m["mention_id"]] = m["mention_id"]
            m["cluster"] = m["mention_id"]
            continue
        best = pool[0]
        p = best["parent"]
        m["is_root"] = False
        cluster[m["mention_id"]] = cluster.get(p["mention_id"], p["mention_id"])
        m["cluster"] = cluster[m["mention_id"]]
        alts = [{"parent_mention": c["parent"]["mention_id"], "grade": c["grade"], "score": c["score"]}
                for c in sorted(cands, key=lambda c: -c["score"]) if c is not best][:max_alternatives]
        edges.append({
            "child_mention": m["mention_id"],
            "parent_mention": p["mention_id"],
            "grade": best["grade"],
            "score": best["score"],
            "evidence": {"text": f"{best['why']}; token overlap {best['overlap']}, longest shared run {best['run']} tokens",
                         "raw_refs": [p["raw_ref"], m["raw_ref"]]},
            "labels": [],
            "label_rationale": "",
            "labeller": "rule",
            "alternatives": alts,
        })
    # name clusters: the largest lineage is "claim"; others keep their root id
    sizes: dict[str, int] = {}
    for m in ms:
        sizes[m["cluster"]] = sizes.get(m["cluster"], 0) + 1
    if sizes:
        main = max(sizes, key=lambda k: (sizes[k], -ms.index(next(x for x in ms if x["mention_id"] == k))))
        for m in ms:
            m["cluster"] = "claim" if m["cluster"] == main else m["cluster"]
    return edges
