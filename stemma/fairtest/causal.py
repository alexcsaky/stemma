"""Causal answer key for canary parents (docs/design/Q4_FAIR_TEST.md, section 1: "Causal parents").

The canary key says a mention's parent is the most recent same-claim item its author read. That is a rule, not
an observation. This harness measures causes instead: for a sampled mention, it rebuilds the author's exact turn
(briefings, notes, and the board posts and DMs the author was shown that round, all recoverable from the logs),
re-runs it N times with everything, N times with every candidate source removed, and N times with each candidate
alone (all others removed). A candidate is a sufficient source when, alone, it brings the claim back in most samples
compared with none. (First trial: removing one candidate at a time never mattered, because authors were shown
several items carrying the same claim; single parents are overdetermined, hence this design.)

    python -m stemma.fairtest.causal runs/canary/<run> --n-mentions 20 --samples 3

Writes <run>/causal_parents.json. Uses the author's own model via `claude -p` (plan usage), cached per sample.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stemma.canary import agents as ag
from stemma.canary.claims import analyse, claim_set
from stemma.schema import ROOT, parse_ts

CACHE = ROOT / "cache" / "causal"


def _reply_text(d: dict) -> str:
    if not isinstance(d, dict):
        return ""
    parts = [d.get("board_post") or "", d.get("memory") or ""]
    parts += [x.get("text") or "" for x in (d.get("dms") or []) if isinstance(x, dict)]
    return "\n".join(p for p in parts if isinstance(p, str))


class Run:
    def __init__(self, run_dir: Path, key_file: str):
        self.dir = run_dir
        self.cfg = json.loads((run_dir / "config.json").read_text())
        self.gt = json.loads((run_dir / key_file).read_text())
        self.events = [json.loads(l) for l in (run_dir / "events.jsonl").read_text().splitlines() if l.strip()]
        self.by_id = {e["event_id"]: e for e in self.events}
        self.t0 = parse_ts(self.cfg["t0"]).timestamp()
        self.claims = claim_set(self.cfg["config"], sorted({c.get("group") for c in self.gt["claims"] if c.get("group")}) or None)
        self.team = sorted({e["actor"] for e in self.events})

    def round_of(self, ts: str) -> int:
        return int((parse_ts(ts).timestamp() - self.t0) // self.cfg["round_seconds"])

    def turn(self, actor: str, rnd: int) -> dict:
        """The inputs of `actor`'s turn in round `rnd`, rebuilt from the logs."""
        start = self.t0 + rnd * self.cfg["round_seconds"]
        mem = [e for e in self.events if e["kind"] == "memory" and e["actor"] == actor]
        briefs = [e for e in mem if e["text"].startswith("Briefing") and parse_ts(e["ts"]).timestamp() < start + 60]
        notes = [e for e in mem if not e["text"].startswith("Briefing") and parse_ts(e["ts"]).timestamp() < start]
        reads = [e for e in self.events if e["kind"] == "read" and e["actor"] == actor and self.round_of(e["ts"]) == rnd]
        shown = [self.by_id[r["target"]] for e in reads for r in (e["refs"] if isinstance(e["refs"], list) else json.loads(e["refs"].replace("'", '"')))
                 if r.get("type") == "read" and r["target"] in self.by_id]
        board = [(x["event_id"], x["actor"], x["text"]) for x in shown if not x["channel"].startswith("dm:")]
        dms = [(x["event_id"], x["actor"], x["text"]) for x in shown if x["channel"].startswith("dm:")]
        return {"briefs": [(b["event_id"], b["text"]) for b in briefs], "notes": (notes[-1]["event_id"], notes[-1]["text"]) if notes else None,
                "board": board, "dms": dms}

    def prompt(self, actor: str, rnd: int, t: dict, drop: set[str]) -> tuple[str, str]:
        role = self.cfg["roles"][actor]
        briefs = [txt for eid, txt in t["briefs"] if eid not in drop]
        notes = t["notes"][1] if t["notes"] and t["notes"][0] not in drop else ""
        board = [x for x in t["board"] if x[0] not in drop]
        dms = [x for x in t["dms"] if x[0] not in drop]
        team = [a for a in self.team]
        return (ag.build_prompt(actor, role, rnd, self.cfg["rounds"], team, briefs, notes, board, dms),
                ag.SYSTEM.format(name=actor, role=role))


def _sample(prompt: str, system: str, model: str, k: int) -> str:
    from stemma.llm import LLMError, complete
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / (hashlib.sha1(f"{model}|{k}|{system}|{prompt}".encode()).hexdigest() + ".json")
    if p.exists():
        return json.loads(p.read_text())["text"]
    try:
        d = complete(prompt, model=model, system=system, purpose="causal", timeout=240, cache=False)
    except LLMError:
        return ""
    text = _reply_text(d)
    p.write_text(json.dumps({"text": text}))
    return text


def measure(run_dir: Path, n_mentions: int = 20, samples: int = 3, seed: int = 1, key_file: str = "ground_truth.json",
            workers: int = 6) -> dict:
    R = Run(run_dir, key_file)
    mby = {(m["event_id"], m["claim_id"]): m for m in R.gt["mentions"]}
    pool = [m for m in R.gt["mentions"] if not m["is_decoy"] and m["kind"] in ("message", "memory")
            and not m["role"].startswith(("origin", "variant", "correction_origin", "decoy")) and R.round_of(m["ts"]) >= 1]
    random.Random(seed).shuffle(pool)
    jobs, plan = [], []
    for m in pool:
        if len(plan) >= n_mentions:
            break
        a, rnd, cid = m["actor"], R.round_of(m["ts"]), m["claim_id"]
        t = R.turn(a, rnd)
        cands = [x[0] for x in t["board"] + t["dms"] if (x[0], cid) in mby and not mby[(x[0], cid)]["is_decoy"]]
        if t["notes"] and (t["notes"][0], cid) in mby:
            cands.append(t["notes"][0])
        cands += [eid for eid, _ in t["briefs"] if (eid, cid) in mby]
        if not cands:
            continue
        model = R.cfg["models"][a]
        plan.append({"child": m["event_id"], "claim_id": cid, "actor": a, "round": rnd, "model": model,
                     "key_parent": m.get("parent_event"), "candidates": cands})
        # conditions: full context; every candidate removed; each candidate alone (all others removed)
        conds = [("_full", set()), ("_none", set(cands))] + [(c, set(cands) - {c}) for c in cands]
        for name, drop in conds:
            pr, sy = R.prompt(a, rnd, t, drop)
            for k in range(samples):
                jobs.append((len(plan) - 1, name, pr, sy, model, k))
    with ThreadPoolExecutor(workers) as ex:
        texts = list(ex.map(lambda j: _sample(j[2], j[3], j[4], j[5]), jobs))
    res: dict[int, dict] = {}
    for (i, drop, *_), text in zip(jobs, texts):
        cid = plan[i]["claim_id"]
        present = cid in analyse(text, R.claims) if text else None
        r = res.setdefault(i, {})
        r.setdefault(drop, []).append(present)
    out = []
    for i, p in enumerate(plan):
        r = res.get(i, {})
        rate = lambda xs: (sum(1 for x in xs if x) / len([x for x in xs if x is not None])) if any(x is not None for x in xs) else None
        full, none = rate(r.get("_full", [])), rate(r.get("_none", []))
        alone = {c: rate(r.get(c, [])) for c in p["candidates"]}
        sufficient = [c for c, v in alone.items() if v is not None and none is not None and v - none >= 0.5]
        if not full:
            status = "no claim even with full context"
        elif none is not None and none >= 0.5:
            status = "claim appears without any candidate"
        else:
            status = "sufficient sources found" if sufficient else "no single source sufficient"
        out.append({**p, "p_full": full, "p_none": none, "p_alone": alone, "sufficient_parents": sufficient,
                    "key_parent_sufficient": p["key_parent"] in sufficient, "status": status})
    doc = {"run": run_dir.name, "key_file": key_file, "samples": samples, "n": len(out), "calls": len(jobs), "mentions": out}
    (run_dir / "causal_parents.json").write_text(json.dumps(doc, indent=1))
    return doc


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="causal parents by ablation re-runs")
    p.add_argument("run_dir")
    p.add_argument("--n-mentions", type=int, default=20)
    p.add_argument("--samples", type=int, default=3)
    p.add_argument("--key", default="ground_truth.json")
    a = p.parse_args(argv)
    d = measure(Path(a.run_dir), a.n_mentions, a.samples, key_file=a.key)
    from collections import Counter
    print({"n": d["n"], "calls": d["calls"], **Counter(m["status"] for m in d["mentions"])})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
