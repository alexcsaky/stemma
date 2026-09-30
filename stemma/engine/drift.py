"""Per-trace hardening summary: does the claim drift from hedged to certain over time?"""
from __future__ import annotations

from pathlib import Path

from stemma.schema import parse_ts, read_jsonl


def drift_summary(ledger: Path) -> dict:
    rows = read_jsonl(ledger)
    ms = sorted((r for r in rows if r["type"] == "mention" and r["stance"] != "correct"), key=lambda m: m["ts"])
    es = [r for r in rows if r["type"] == "edge"]
    if len(ms) < 2:
        return {"trace": ledger.stem, "mentions": len(ms)}
    t0 = parse_ts(ms[0]["ts"])
    xs = [(parse_ts(m["ts"]) - t0).total_seconds() / 3600 for m in ms]
    ys = [m["certainty"] for m in ms]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx if vx else 0.0
    half = n // 2
    hedged = [m for m in ms if m["stance"] == "hedge"]
    first_h = hedged[0]["ts"] if hedged else None
    later_certain = [m for m in ms if first_h and m["ts"] > first_h and m["certainty"] >= 0.72]
    lab = lambda l: sum(1 for e in es if l in e["labels"])
    return {"trace": ledger.stem, "mentions": n, "actors": len({m["actor"] for m in ms}),
            "roots": sum(1 for m in ms if m.get("is_root")),
            "hedged_share_first_half": round(sum(m["stance"] == "hedge" for m in ms[:half]) / max(1, half), 3),
            "hedged_share_second_half": round(sum(m["stance"] == "hedge" for m in ms[half:]) / max(1, n - half), 3),
            "mean_certainty_first_half": round(sum(ys[:half]) / max(1, half), 3),
            "mean_certainty_second_half": round(sum(ys[half:]) / max(1, n - half), 3),
            "certainty_slope_per_hour": round(slope, 4),
            "hedge_dropped_edges": lab("hedge_dropped"), "certainty_raised_edges": lab("certainty_raised"),
            "first_hedged": first_h, "certain_after_first_hedge": len(later_certain)}
