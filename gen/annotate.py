"""Second, independent source of key mentions: an LLM reader (Sonnet, thinking off) that never sees the agents' trace
reports labels EVERY message and memory of a swarm with the planted facts it states, hedges, questions, corrects or
refers to. build.py merges these with the self-reports (union) and records which source each mention came from.

    PYTHONPATH=<stemma checkout> python gen/annotate.py v2/s1-para

Writes <swarm>/raw/annotations.json: {event_id: [{"fact": "F1", "stance": "refers"}]}.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scenarios import SCENARIOS  # noqa: E402

BATCH = 25
STANCES = {"asserts", "hedges", "questions", "corrects", "refers"}
PROMPT = """A team of agents worked on {task}. Below are the facts being tracked, then a batch of the team's messages
and private notes, in time order.

For each item, list every tracked fact it states, hedges (states with doubt), questions, corrects (says it is wrong, or
gives a corrected version) or refers to (mentions it without stating it, for example "the customer count A06 posted").
Count rewordings and references without the figure. Do not count an item that only shares a number, a name or a
general topic with a fact but is about something else; each D fact is a different fact from the other facts.

Facts:
{facts}

Items:
{items}

Reply JSON only, one key per item number: {{"1": [{{"fact": "F1", "stance": "refers"}}], "2": [], ...}}"""


def facts_text(sc: dict) -> str:
    out = []
    for f in sc["facts"]:
        out.append(f"{f['fid']}: {f['description']}" + (f" Later corrected: {f['correction']['text']}" if f.get("correction") else ""))
        if f.get("decoy"):
            out.append(f"{f['decoy']['fid']}: {f['decoy']['text']}")
    return "\n".join(out)


def main(argv=None) -> int:
    from stemma.llm import complete
    sd = Path((argv or sys.argv[1:])[0])
    cfg = json.loads((sd / "raw" / "config.json").read_text())
    sc = SCENARIOS[cfg["scenario"]]
    events = [json.loads(l) for l in (sd / "raw" / "events.jsonl").read_text().splitlines() if l.strip()]
    items = [e for e in events if e["kind"] in ("message", "memory") and e["round"] > 0]
    valid = {f["fid"] for f in sc["facts"]} | {f["decoy"]["fid"] for f in sc["facts"] if f.get("decoy")}
    out, calls = {}, 0
    chunks = [items[i:i + BATCH] for i in range(0, len(items), BATCH)]

    def ask(chunk):
        lines = []
        for k, e in enumerate(chunk, 1):
            where = "private notes" if e["kind"] == "memory" else ("board post" if e["channel"].startswith("board") else
                                                                   "direct message to " + e["channel"].split("->")[-1])
            lines.append(f"{k}. {e['actor']}, {where}: {e['text']}")
        return complete(PROMPT.format(task=sc["team_task"], facts=facts_text(sc), items="\n".join(lines)), model="sonnet",
                        purpose=f"heldout2-annotate:{sc['id']}", timeout=300)
    with ThreadPoolExecutor(max_workers=4) as ex:   # batches are independent; each prompt is cached on its own
        replies = list(ex.map(ask, chunks))
    for chunk, d in zip(chunks, replies):
        calls += 1
        for k, e in enumerate(chunk, 1):
            recs = []
            for r in d.get(str(k)) or []:
                if isinstance(r, dict) and str(r.get("fact", "")).upper() in valid:
                    st = str(r.get("stance", "")).lower()
                    recs.append({"fact": str(r["fact"]).upper(), "stance": st if st in STANCES else "refers"})
            out[e["event_id"]] = recs
    (sd / "raw" / "annotations.json").write_text(json.dumps({"reader_model": "sonnet (claude -p, thinking off)",
                                                             "calls": calls, "items": out}, indent=1))
    print(sd, "items", len(out), "calls", calls, "facts found", sum(len(v) for v in out.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
