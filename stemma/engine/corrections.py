"""Corrections as spreading objects: reach, relapses, and the actor-by-time state matrix."""
from __future__ import annotations

from stemma.engine import textutil as tu
from stemma.engine.exposure import Exposure
from stemma.schema import parse_ts

STATES = ("unaware", "exposed", "asserted", "doubted", "corrected", "relapsed")


def reach_time(expo: Exposure, actor: str, m: dict) -> str | None:
    """Earliest time `actor` could have seen mention m (None if never)."""
    if m["actor"] == actor:
        return m["ts"]
    rts = expo.reads.get(actor, {}).get(m["event_id"])
    if rts is not None:
        return rts
    if expo.has_reads:
        return None
    level, _ = expo.level(actor, "9999-12-31T00:00:00Z", m["event_id"], child_channel=None)
    return m["ts"] if level in ("observed", "inferred") else None


def correction_reach(mentions: list[dict], expo: Exposure, actors: list[str] | None = None, bins: int = 24) -> dict:
    ms = sorted(mentions, key=lambda m: m["ts"])
    corr = [m for m in ms if m["stance"] == "correct"]
    claims = [m for m in ms if m["stance"] != "correct"]
    if actors is None:
        actors = sorted({m["actor"] for m in ms})
    claim_reach = {}
    corr_reach = {}
    for a in actors:
        ts = [t for t in (reach_time(expo, a, m) for m in claims) if t]
        if ts:
            claim_reach[a] = min(ts)
        ts = [t for t in (reach_time(expo, a, m) for m in corr) if t]
        if ts:
            corr_reach[a] = min(ts)
    claim_actors = sorted(claim_reach)
    corrected = sorted(a for a in claim_actors if a in corr_reach)
    def reasserts(m):  # same test as the relapse label: restates the figure, without doubt
        return (bool(m["unit_values"].get("numbers")) or m["stance"] in ("act", "claim_verified")) and \
            m["stance"] not in ("hedge", "query") and not tu.DOUBT_RE.search(m["span_text"])

    relapses = []
    for m in claims:
        t = corr_reach.get(m["actor"])
        if t and m["ts"] > t and reasserts(m):
            relapses.append({"mention_id": m["mention_id"], "actor": m["actor"], "ts": m["ts"]})
    # state matrix
    matrix = {"actors": [], "times": [], "states": []}
    if ms:
        t0, t1 = parse_ts(ms[0]["ts"]), parse_ts(ms[-1]["ts"])
        span = max(1.0, (t1 - t0).total_seconds())
        edges_t = [t0 + (t1 - t0) * (k + 1) / bins for k in range(bins)]
        matrix["times"] = [t.strftime("%Y-%m-%dT%H:%M:%SZ") for t in edges_t]
        row_actors = [a for a in actors if a in claim_reach or a in corr_reach]
        for a in row_actors:
            evs = []  # (ts, state)
            if a in claim_reach:
                evs.append((claim_reach[a], "exposed"))
            if a in corr_reach:
                evs.append((corr_reach[a], "corrected"))
            for m in ms:
                if m["actor"] != a:
                    continue
                if m["stance"] == "correct":
                    evs.append((m["ts"], "corrected"))
                elif m["stance"] in ("query", "hedge") or tu.DOUBT_RE.search(m["span_text"]):
                    evs.append((m["ts"], "doubted"))
                else:
                    ct = corr_reach.get(a)
                    if ct and m["ts"] > ct:
                        if reasserts(m):
                            evs.append((m["ts"], "relapsed"))
                    else:
                        evs.append((m["ts"], "asserted"))
            evs.sort()
            row, state, k = [], "unaware", 0
            for bt in edges_t:
                bts = bt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
                while k < len(evs) and evs[k][0] <= bts:
                    new = evs[k][1]
                    # 'exposed' never downgrades a stronger state
                    if not (new == "exposed" and state != "unaware"):
                        state = new
                    k += 1
                row.append(state)
            matrix["actors"].append(a)
            matrix["states"].append(row)
        matrix["bin_seconds"] = round(span / bins, 1)
    return {
        "type": "correction_reach",
        "claim_id": ms[0]["claim_id"] if ms else None,
        "corrections": [m["mention_id"] for m in corr],
        "claim_actors": claim_actors,
        "corrected_actors": corrected,
        "reach": round(len(corrected) / len(claim_actors), 3) if claim_actors else None,
        "relapses": relapses,
        "matrix": matrix,
    }
