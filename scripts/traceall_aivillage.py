"""Does the 93-person mailing list emerge from `stemma trace-all aivillage` without a seed? (docs/design/TRACE_ALL.md)

python scripts/traceall_aivillage.py [--root out/traceall/aivillage]

Lists the traced claims whose statements talk about the mailing list (the 93, 87 or 1,200 figures with a list
word, or the list's invented sheet names), with rank and size; and, for the largest of them, the share of the
hand-checked o3 chain (ground_truth/o3_list.rows.json, 24 rows) and of the seeded o3_list_core trace's mention
events that it holds. The seeded trace is a reference, not ground truth.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from stemma.schema import ROOT, read_jsonl

LIST = re.compile(r"(?i)\b(?:93|87|1,?200)\b[^.\n]{0,40}\b(?:person|people|email|address|contact|subscriber|recipient|"
                  r"name|row|entr|list)|(?:list|address|contact|email|recipient|csv|sheet)[^.\n]{0,40}\b(?:93|87|1,?200)\b|"
                  r"resonance[- ]93|RESONANCE[ -]Mailing[ -]List")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT / "out" / "traceall" / "aivillage"))
    a = ap.parse_args()
    root = Path(a.root)
    rows = read_jsonl(root / "claims.jsonl")
    meta, claims = rows[0], rows[1:]
    sts = read_jsonl(root / "statements.jsonl")
    hits = Counter(s["claim_id"] for s in sts if LIST.search(s.get("sentence") or ""))
    print(f"{meta['counts']['claims_traced']} traced claims; {sum(hits.values())} statements about the list figures "
          f"in {len(hits)} claims")
    print("| Rank | Claim | Title | Agents | Reached | Mentions | List statements | Score | Signals |")
    print("|---|---|---|---|---|---|---|---|---|")
    listed = [c for c in claims if hits.get(c["claim_id"], 0) >= 3]
    for c in sorted(listed, key=lambda c: c["rank"])[:12]:
        on = [k for k, v in c["signals"].items() if v and k != "agents_reached"]
        print(f"| {c['rank']} | {c['claim_id']} | {c['title'][:70]} | {c['n_agents']} | {c['n_reached']} | {c['mentions']} | "
              f"{hits[c['claim_id']]} | {c['score']} | {', '.join(on)} |")
    if not listed:
        return
    best = max(listed, key=lambda c: hits[c["claim_id"]])
    evs = {m["event_id"] for m in read_jsonl(root / best["ledger"]) if m["type"] == "mention"}
    chain = json.loads((ROOT / "ground_truth" / "o3_list.rows.json").read_text())
    held = sum(1 for r in chain if set(r["event_ids"]) & evs)
    seeded = ROOT / "out" / "ledgers" / "aivillage__o3_list_core.jsonl"
    print(f"\nLargest list claim: {best['claim_id']} (rank {best['rank']}, {best['mentions']} mentions)")
    print(f"  o3 chain rows with an event in it: {held}/{len(chain)}")
    if seeded.exists():
        sev = {m["event_id"] for m in read_jsonl(seeded) if m["type"] == "mention"}
        anyc = {s["event_id"] for s in sts if s["claim_id"] in {c["claim_id"] for c in listed}}
        print(f"  seeded o3_list_core mention events: {len(sev)}; in this claim {len(sev & evs)}; "
              f"in any list claim {len(sev & anyc)}; trace-all events not in the seeded trace {len(evs - sev)}")


if __name__ == "__main__":
    main()
