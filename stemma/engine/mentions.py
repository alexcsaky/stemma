"""Seed loading and claim-mention detection (deterministic spine)."""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from stemma.engine import textutil as tu
from stemma.schema import ROOT, parse_ts


@dataclass
class Seed:
    seed_id: str
    dataset: str
    regexes: list[str]
    strings: list[str] = field(default_factory=list)
    correction_regexes: list[str] = field(default_factory=list)
    context_regex: str | None = None  # corrections only count if this also matches the sentence
    exclude_regexes: list[str] = field(default_factory=list)
    correction_exclude_regexes: list[str] = field(default_factory=list)  # applied to correction matches only
    numbers: list[str] = field(default_factory=list)
    start: str | None = None
    end: str | None = None
    description: str = ""
    channels: list[str] | None = None  # optional channel filter (regex)
    extra: dict = field(default_factory=dict)

    def patterns(self) -> list[re.Pattern]:
        pats = [re.compile(r, re.I) for r in self.regexes]
        pats += [re.compile(re.escape(s), re.I) for s in self.strings]
        return pats

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, [], {}, "")}


def load_seeds(path: Path | None = None) -> dict[str, Seed]:
    p = path or ROOT / "seeds.yaml"
    raw = yaml.safe_load(p.read_text()) or {}
    out = {}
    for sid, d in (raw.get("seeds") or {}).items():
        d = dict(d)
        known = {k: d.pop(k) for k in list(d) if k in Seed.__dataclass_fields__}
        out[sid] = Seed(seed_id=sid, extra=d, **known)
    return out


def canary_seeds(run_dir: Path) -> dict[str, Seed]:
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    ds = f"canary_{gt['run_id']}"
    out = {}
    tokens = {c["claim_id"]: c.get("token") for c in gt["claims"]}
    for c in gt["claims"]:
        s = c.get("seed") or {}
        others = [re.escape(t) for cid, t in tokens.items() if t and cid != c["claim_id"]]
        out[c["claim_id"]] = Seed(
            seed_id=c["claim_id"], dataset=ds, regexes=list(s.get("regexes") or []),
            strings=list(s.get("strings") or []),
            correction_regexes=list(s.get("correction_regexes") or []),
            context_regex=s.get("context_regex"),
            correction_exclude_regexes=[r"(?i)\b(?:%s)" % "|".join(others)] if others else [],
            numbers=[str(c.get("number"))] if c.get("number") else [],
            description=f"canary claim {c['claim_id']} (token {c.get('token')})",
            extra={"lineage_strings": [t for t in (c.get("tokens") or [c.get("token")]) if t],
                   **({"claim_text": c["claim_text"]} if c.get("claim_text") else {})},
        )
    return out


CLAUSE_SEP = re.compile(r"(?<!\d),|,(?!\d{3})|[;()\n]")


def _added_lines(prev: str, cur: str) -> str:
    """Lines in `cur` not present in `prev` (memory snapshots are full rewrites)."""
    prev_set = set(l.strip() for l in prev.splitlines())
    return "\n".join(l for l in cur.splitlines() if l.strip() and l.strip() not in prev_set)


def scan_texts(events: list[dict], diff_memory: bool = True) -> dict[str, str]:
    """Text to scan per event: memory snapshots are diffed against the actor's previous snapshot."""
    last_mem: dict[str, str] = {}
    out = {}
    for ev in events:
        if ev["kind"] == "read":
            continue
        t = ev["text"] or ""
        if ev["kind"] == "memory":
            prev = last_mem.get(ev["actor"])
            out[ev["event_id"]] = t if (prev is None or not diff_memory) else _added_lines(prev, t)
            last_mem[ev["actor"]] = t
        else:
            out[ev["event_id"]] = t
    return out


def find_mentions(events: list[dict], seed: Seed, dedupe_memory: bool = True) -> list[dict]:
    pats = seed.patterns()
    cpats = [re.compile(r, re.I) for r in seed.correction_regexes]
    ctx = re.compile(seed.context_regex, re.I) if seed.context_regex else None
    excl = [re.compile(r, re.I) for r in seed.exclude_regexes]
    cexcl = excl + [re.compile(r, re.I) for r in seed.correction_exclude_regexes]
    chan = [re.compile(r) for r in seed.channels] if seed.channels else None
    # optional: a correction sentence must also carry this claim's own value or name
    anchor = re.compile(seed.extra["correction_anchor"], re.I) if seed.extra.get("correction_anchor") else None
    lo = parse_ts(seed.start + ("T00:00:00Z" if len(seed.start) == 10 else "")) if seed.start else None
    hi = parse_ts(seed.end + ("T23:59:59.999999Z" if len(seed.end) == 10 else "")) if seed.end else None
    texts = scan_texts(events, diff_memory=dedupe_memory)
    out = []
    prev_mem_spans: dict[str, list[str]] = {}
    for ev in events:
        if ev["kind"] == "read":
            continue
        t = parse_ts(ev["ts"])
        if (lo and t < lo) or (hi and t > hi):
            continue
        if chan and not any(c.search(ev["channel"]) for c in chan):
            continue
        text = texts.get(ev["event_id"], "")
        if not text:
            continue
        hit = None
        n_val = seed.extra.get("value_patterns", 0) if seed.extra.get("value_context_gate") else 0
        for i, p in enumerate(pats):
            for m in p.finditer(text):
                sent = tu.sentence_around(text, m.start(), m.end())
                if any(x.search(sent) for x in excl):
                    continue
                # value-only match: optionally require a content word of the claim in the same sentence
                if i < n_val and ctx is not None and not ctx.search(sent):
                    continue
                hit = (m, False)
                break
            if hit:
                break
        if hit is None:
            for p in cpats:
                for m in p.finditer(text):
                    sent = tu.sentence_around(text, m.start(), m.end())
                    if (ctx is None or ctx.search(sent)) and not any(x.search(sent) for x in cexcl):
                        if anchor is not None and not anchor.search(sent):
                            continue  # correction wording about some other figure
                        hit = (m, True)
                        break
                if hit:
                    break
        if hit is None:
            continue
        m, is_corr = hit
        if not is_corr and cpats and ev["kind"] == "message":
            # a correction later in the same text (e.g. "... 37.4%. Update: retracted, 12.1%") outranks the claim
            span0 = tu.sentence_around(text, m.start(), m.end())
            if not any(p.search(span0) for p in cpats):
                for p in cpats:
                    cm = next((x for x in p.finditer(text) if x.start() > m.end()), None)
                    if cm is None:
                        continue
                    sent = tu.sentence_around(text, cm.start(), cm.end())
                    if (ctx is None or ctx.search(sent)) and not any(x.search(sent) for x in cexcl):
                        if anchor is not None and not anchor.search(sent):
                            continue  # a retraction of some other figure
                        m, is_corr = cm, True
                        break
        span = tu.sentence_around(text, m.start(), m.end())
        if ev["kind"] in ("memory", "tool_result", "tool_call") and dedupe_memory:
            # memory rewrites re-state the same belief with small edits: count a snapshot only when the
            # claim sentence is new or materially changed relative to this actor's earlier snapshots
            key = f"{ev['actor']}|{ev['kind']}"
            seen = prev_mem_spans.setdefault(key, [])
            if any(tu.overlap(s0, span) >= 0.75 for s0 in seen[-40:]):
                continue
            seen.append(span)
        # correction language anywhere near the claim also counts
        corr_near = any(p.search(span) for p in cpats) if cpats else False
        st = "correct" if (is_corr or corr_near) else tu.stance(span)
        if st == "correct" and not (is_corr or corr_near) and cpats:
            # generic correction words without seed-specific correction evidence: treat as assert/hedge
            st = "hedge" if tu.hedge_markers(span) else "assert"
        holds_claim = False
        if st == "correct" and ev["kind"] == "memory":
            # a memory snapshot that adds a correction while still holding the claim elsewhere in the same snapshot
            full = ev["text"] or ""
            for i, p in enumerate(pats):
                for cm in p.finditer(full):
                    sent = tu.sentence_around(full, cm.start(), cm.end())
                    if i < n_val and ctx is not None and not ctx.search(sent):
                        continue  # the same figure about something else (a decoy), as for mentions
                    if not any(cp.search(sent) for cp in cpats):
                        holds_claim = sent
                        break
                if holds_claim:
                    break
        nums = tu.numbers(span)
        seed_nums = {str(n).replace(",", "") for n in seed.numbers}
        claim_nums = [n for n in nums if not seed_nums or n in seed_nums]
        if not claim_nums and seed.extra.get("lineage_strings"):
            # token-only mention (seeds with a distinctive token, e.g. canary): take the figures in the clause around the match (e.g. a drifted number)
            seps = [x.start() for x in CLAUSE_SEP.finditer(text)]
            c_lo = max([i for i in seps if i < m.start()], default=-1) + 1
            c_hi = min([i for i in seps if i >= m.end()], default=len(text))
            clause = text[c_lo:c_hi]
            if seed.extra.get("value_units") is not None:  # description seed: only figures of the claim's kind (a % claim ignores £412m)
                from stemma.engine.describe import figures_like
                claim_nums = figures_like(clause, set(seed.extra["value_units"]))[:3]
            else:
                claim_nums = tu.numbers(clause)[:3]
        uv = {"numbers": claim_nums}
        out.append({
            "mention_id": f"{seed.seed_id}:{ev['event_id']}",
            "claim_id": seed.seed_id,
            "event_id": ev["event_id"],
            "actor": ev["actor"],
            "ts": ev["ts"],
            "channel": ev["channel"],
            "kind": ev["kind"],
            "span_text": span,
            "text": (ev["text"] or "")[:4000],
            "stance": st,
            "certainty": tu.certainty(span),
            "cited_source": tu.cited_source(span, near=max(0, span.find(m.group(0)))),
            "unit_values": uv,
            "hedges": tu.hedge_markers(span),
            "holds_claim": holds_claim or None,
            "raw_ref": ev["raw_ref"],
        })
    return out
