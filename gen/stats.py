"""Sizes, key composition, reader agreement and LLM cost of each v2 swarm; writes STATS.md.

    PYTHONPATH=<stemma checkout> python gen/stats.py v2/s1-para ... [--costs <stemma>/costs.jsonl]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("swarms", nargs="+")
    ap.add_argument("--costs", default=None)
    a = ap.parse_args(argv)
    L = ["# Held-out v2: swarm statistics", "",
         "| swarm | agents (models) | rounds | messages | notes | reads | LLM failures | id leaks stripped | key mentions "
         "(planted / self-report only / reader only / both) | decoy mentions | edges (self_report / fallback / reader / planted) | "
         "labels on edges | groups (items) |", "|" + "---|" * 13]
    for s in a.swarms:
        sd = Path(s)
        cfg = json.loads((sd / "raw" / "config.json").read_text())
        ev = [json.loads(l) for l in (sd / "raw" / "events.jsonl").read_text().splitlines() if l.strip()]
        k = json.loads((sd / "key.json").read_text())
        kinds = Counter(e["kind"] for e in ev)
        models = Counter(cfg["models"].values())
        fb = Counter(m["found_by"] for m in k["mentions"] if not m["is_decoy"])
        bs = Counter(e["basis"] for e in k["edges"] if not e["is_decoy"])
        grp = ", ".join(g["group"] + " " + str(len(g["items"])) for g in k["groups"])
        labs = Counter(l for e in k["edges"] if not e["is_decoy"] for l in e["labels"])
        L.append(f"| {cfg['scenario']} | {cfg['agents']} ({', '.join(f'{n} {m}' for m, n in sorted(models.items()))}) | "
                 f"{cfg['rounds']} | {kinds['message']} | {kinds['memory']} | {kinds['read']} | {len(cfg['llm_failures'])} | "
                 f"{cfg['id_leaks_stripped']} | {sum(fb.values())} ({fb['planted']} / {fb['self_report']} / {fb['annotator']} / "
                 f"{fb['both']}) | {sum(1 for m in k['mentions'] if m['is_decoy'])} | {sum(bs.values())} "
                 f"({bs['self_report']} / {bs['fallback_most_recent']} / {bs['annotator_most_recent_seen']} / {bs['planted']}) | "
                 f"{', '.join(f'{l} {n}' for l, n in labs.most_common())} | "
                 f"{grp} |")
    L += ["", "Reader agreement: of the non-planted mentions the agents self-reported, the share the independent reader "
          "also found ('both'); of the reader's mentions, the share also self-reported. Low agreement on one side means the "
          "key leans on the other source for that swarm.", "", "| swarm | self-reports also found by reader | reader mentions also self-reported |",
          "|---|---|---|"]
    for s in a.swarms:
        k = json.loads((Path(s) / "key.json").read_text())
        fb = Counter(m["found_by"] for m in k["mentions"])
        sr, an, both = fb["self_report"], fb["annotator"], fb["both"]
        L.append(f"| {Path(s).name} | {both}/{sr + both} = {both / max(1, sr + both):.2f} | {both}/{an + both} = {both / max(1, an + both):.2f} |")
    if a.costs:
        calls, usd, toks = Counter(), defaultdict(float), Counter()
        for line in Path(a.costs).read_text().splitlines():
            r = json.loads(line)
            p = str(r.get("purpose", ""))
            if not p.startswith("heldout2"):
                continue
            key = (p.split(":")[0], r["model"])
            calls[key] += 1
            usd[key] += r.get("notional_usd") or 0.0
            toks[key] += r.get("output_tokens", 0)
        L += ["", "LLM calls (`claude -p`, `--tools \"\"`, thinking off; real calls including retries, cache hits not counted; "
              "notional cost as reported by the CLI; the plan pays, not the API):", "",
              "| step | model | calls | output tokens | notional USD |", "|---|---|---|---|---|"]
        for key in sorted(calls):
            L.append(f"| {key[0]} | {key[1]} | {calls[key]} | {toks[key]} | {usd[key]:.2f} |")
        L.append(f"| **total** | | {sum(calls.values())} | {sum(toks.values())} | {sum(usd.values()):.2f} |")
    (HERE / "STATS.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
