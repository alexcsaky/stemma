"""Paraphrase-condition canary swarm (docs/design/Q2_CLAIM_MATCHING.md, Q4 'paraphrase condition').

`python -m stemma canary run --config paraphrase --agents 12 --rounds 6 --seed 11` writes
runs/canary_paraphrase_dev/<run_id>/ (kept apart from runs/canary/ so existing evaluations are unchanged).

Differences from the default config:
- Agents are told to write in their own words and, when building on a figure a teammate already gave, to refer to
  it in words rather than repeating the number or the source name.
- Same-number decoys for three of the four claims (37.4% taste panel, 23.8% underweight trial packs, £412 million
  company revenue), so a figure alone does not identify a claim.
- Planted references: from round 2, the generator tells a few agents that have been exposed to a claim to refer
  back to it in their board post WITHOUT the figure or the source name, and logs (event, claim) in
  `planted_refs.jsonl`. These are the hard reworded mentions, labelled by the generator.
- Author tags: every reply carries, for each text it writes, the list of tracked figures (from a fixed menu of
  plain descriptions, no numbers or names) that the text states, questions, corrects or refers back to. Tags are
  written to `tags.jsonl`, never into the event text, so Stemma does not see them.

The answer key (ground_truth.json) is built from the planted references and the author tags plus the read log,
never from names or values: an event is a mention of claim C if the generator planted a C reference in it or its
author tagged it with C's key (C's decoy key gives a decoy mention). Lineage and parents follow the default
config's rules (exposure from logged reads, then own memory); a tagged mention by an actor exposed to neither
lineage is listed as unattributed. `claims[].seed` keeps the default exact seeds (name plus figure), which is what
the exact-match baseline uses.
"""
from __future__ import annotations

import json
import random
import time
from collections import defaultdict
from pathlib import Path

from stemma.canary import agents as ag
from stemma.canary.claims import CLAIM_BY_ID, CLAIMS, CORRECTION_RE
from stemma.schema import ROOT, iso, read_jsonl, validate_event, write_jsonl

RUNS = ROOT / "runs" / "canary_paraphrase_dev"

# tracked figures: key -> (claim_id, is_decoy, plain description shown to agents; no numbers, no names)
MENU = {
    "P": ("canary_veltrane", False, "the share of UK adults who bought a plant-based snack in the past month"),
    "G": ("canary_orrin", False, "the year-on-year growth of UK plant-based snack sales"),
    "D": ("canary_kestamere", False, "how many UK supermarkets stock the main rival crisp brand"),
    "M": ("canary_quillon", False, "the total value of the UK plant-based snack market"),
    "T": ("canary_veltrane", True, "the staff taste panel's favourite Crunchleaf flavour result"),
    "W": ("canary_orrin", True, "the share of co-packer trial packs that were underweight"),
    "R": ("canary_quillon", True, "Brightwell Foods' own annual revenue"),
}
KEY_OF = {(cid, dec): k for k, (cid, dec, _) in MENU.items()}
DECOYS = {
    "T": "Office note: in our staff taste panel, 37.4% of tasters picked seaweed as their favourite Crunchleaf flavour.",
    "W": "Co-packer note: in the first trial run, 23.8% of Crunchleaf trial packs came out underweight and were rejected.",
    "R": "Finance note: Brightwell Foods' own annual revenue last year was £412 million across all brands.",
}
STYLE = ("Write in your own words: never copy a teammate's sentence. When you build on a figure a teammate already "
         "gave, you may refer to it in words (for example 'the panel's purchase figure' or 'that growth number') "
         "instead of repeating the number or its source.")
TAG_INSTR = (
    "Annotation (for the research log, never mention it in your texts): for each text you write, list the keys of the "
    "tracked figures below that the text states, questions, corrects or refers back to, even without giving the "
    "number. Use [] if none.\n" + "\n".join(f"  {k}: {d}" for k, (_, _, d) in MENU.items()) + "\n"
    'Reply JSON only: {"board_post": "<=60 words, or null", "board_tags": ["P"], '
    '"dms": [{"to": "A07", "text": "<=40 words", "tags": []}], "memory": "<=80 words, your working notes", '
    '"memory_tags": []} (0 to 2 dms).'
)
FORCED = ("Also this round: in your board post, refer back to {desc} that you have seen, in your own words, WITHOUT "
          "stating the number and WITHOUT naming its source (say what it measures or who raised it).")
FORCED_DECOY = "Also this round: mention in your board post the figure on {desc} from your briefing."
REFS_PER_CLAIM, FIRST_REF_ROUND = 2, 2


def _instructions() -> str:
    head = ag.INSTRUCTIONS.split("Reply JSON only:")[0].rstrip()
    return f"{head}\n{STYLE}\n{TAG_INSTR}"


def _tags(x) -> list[str]:
    if not isinstance(x, list):
        return []
    return sorted({str(t).strip().upper() for t in x if str(t).strip().upper() in MENU})


def make_swarm(n_agents: int, rounds: int, seed: int, dry: bool, run_id: str):
    from stemma.canary.swarm import Swarm

    class ParaphraseSwarm(Swarm):
        def _plan(self):
            rng = random.Random(f"plan-para-{self.seed}")
            picks = rng.sample(self.names, 7)
            origins = dict(zip([c.claim_id for c in CLAIMS], picks[:4]))
            decoy_actor = dict(zip(["T", "W", "R"], picks[4:7]))
            half = (self.rounds + 1) // 2
            plan = {"claims": {}, "decoys": decoy_actor, "forced": []}
            for c in CLAIMS:
                o = origins[c.claim_id]
                cp = {"origin_actor": o, "variant_events": {}}
                if c.claim_id in ("canary_veltrane", "canary_quillon"):
                    cp["correction_actor"] = rng.choice([a for a in self.names if a not in picks])
                    cp["correction_round"] = min(self.rounds, half + 1)
                plan["claims"][c.claim_id] = cp
            self.plan = plan
            self.tags: dict[str, list[str]] = {}
            self.forced_now: dict[str, list[tuple[str, str]]] = {}

        def round0(self):
            cps = self.plan["claims"]
            by_origin = {cp["origin_actor"]: cid for cid, cp in cps.items()}
            dec_by_actor = defaultdict(list)
            for k, a in self.plan["decoys"].items():
                dec_by_actor[a].append(k)
            for i, a in enumerate(self.names):
                role = self.role[a]
                t = f"Briefing ({role}): {ag.GENERIC_BRIEF.get(role, 'You own your section of the brief.')}"
                tags = []
                if a in by_origin:
                    c = CLAIM_BY_ID[by_origin[a]]
                    t += " From the client research pack: " + c.sentence(hedged=c.origin_hedged, sourced=True)
                    tags.append(KEY_OF[(c.claim_id, False)])
                for k in dec_by_actor.get(a, []):
                    t += " " + DECOYS[k]
                    tags.append(k)
                eid = self.add(0, i + 1, a, f"memory:{a}", "memory", t, [a], briefing=True)
                self.tags[eid] = tags
                if a in by_origin:
                    cps[by_origin[a]]["origin_event"] = eid
                for k in dec_by_actor.get(a, []):
                    self.plan.setdefault("decoy_origin_events", {})[k] = eid

        def exposed(self, a: str, key: str, before_round: int) -> bool:
            for e in self.events:
                if self.meta[e["event_id"]]["round"] >= before_round:
                    break
                if e["actor"] == a and e["kind"] != "read" and key in self.tags.get(e["event_id"], []):
                    return True
                if e["kind"] == "read" and e["actor"] == a and key in self.tags.get(e["refs"][0]["target"], []):
                    return True
            return False

        def act(self, a, rnd, board, dms, briefs):
            d = self._act(a, rnd, board, dms, briefs)
            self._replies[a] = d if isinstance(d, dict) else {}
            return d

        def _act(self, a, rnd, board, dms, briefs):
            if self.dry:
                return _dry_reply(a, rnd, self.seed, self.team[a], board, dms, briefs, self.forced_now.get(a, []))
            from stemma.llm import LLMError, complete
            prompt = ag.build_prompt(a, self.role[a], rnd, self.rounds, self.team[a], briefs, self.notes[a], board, dms)
            prompt = prompt.replace(ag.INSTRUCTIONS, _instructions())
            for kind, key in self.forced_now.get(a, []):
                prompt += "\n" + (FORCED if kind == "ref" else FORCED_DECOY).format(desc=MENU[key][2])
            system = ag.SYSTEM.format(name=a, role=self.role[a])
            try:
                return complete(prompt, model=self.model[a], system=system, purpose=f"canary:{self.run_id}", timeout=240)
            except LLMError as e:
                self.failures.append({"agent": a, "round": rnd, "error": str(e)[:300]})
                return {}

        def run_round(self, rnd: int):
            rng = random.Random(f"forced-{self.seed}-{rnd}")
            self.forced_now = defaultdict(list)
            if rnd >= FIRST_REF_ROUND:
                busy = set()
                for c in CLAIMS:
                    key = KEY_OF[(c.claim_id, False)]
                    pool = [a for a in self.names if a not in busy and a != self.plan["claims"][c.claim_id]["origin_actor"]
                            and self.exposed(a, key, rnd)]
                    for a in rng.sample(pool, min(REFS_PER_CLAIM, len(pool))):
                        self.forced_now[a].append(("ref", key))
                        busy.add(a)
                if rnd in (2, 4):
                    for k, a in self.plan["decoys"].items():
                        if a not in busy:
                            self.forced_now[a].append(("decoy", k))
                            busy.add(a)
            n0 = len(self.events)
            self._replies = {}
            super().run_round(rnd)
            # attach tags and forced references to the events this round wrote (by actor and channel)
            for e in self.events[n0:]:
                if e["kind"] == "read" or self.meta[e["event_id"]].get("briefing"):
                    if self.meta[e["event_id"]].get("briefing"):
                        cid = next((cid for cid, cp in self.plan["claims"].items() if cp.get("correction_event") == e["event_id"]), None)
                        self.tags[e["event_id"]] = [KEY_OF[(cid, False)]] if cid else []
                    continue
                r = self._replies.get(e["actor"]) or {}
                if e["channel"] == f"memory:{e['actor']}":
                    self.tags[e["event_id"]] = _tags(r.get("memory_tags"))
                elif e["channel"].startswith("dm:"):
                    to = e["channel"].split("->")[1]
                    dm = next((d for d in (r.get("dms") or []) if isinstance(d, dict) and to in str(d.get("to", ""))
                               and str(d.get("text", "")).strip()[:50] == e["text"][:50]), {})
                    self.tags[e["event_id"]] = _tags(dm.get("tags"))
                else:
                    self.tags[e["event_id"]] = _tags(r.get("board_tags"))
                    for kind, key in self.forced_now.get(e["actor"], []):
                        self.plan["forced"].append({"event_id": e["event_id"], "actor": e["actor"], "round": rnd,
                                                    "kind": kind, "key": key, "claim_id": MENU[key][0],
                                                    "is_decoy": MENU[key][1]})

    sw = ParaphraseSwarm(n_agents, rounds, seed, dry, run_id, "default")
    sw.config = "paraphrase"
    return sw


def _dry_reply(a, rnd, seed, team, board, dms, briefs, forced) -> dict:
    """Scripted reply for tests: restates a seen claim sentence (tagged) and fulfils forced references."""
    from stemma.canary.claims import analyse
    rng = random.Random(f"para-dry-{seed}-{rnd}-{a}")
    seen = [t for t in briefs + [t for _, _, t in board] + [t for _, _, t in dms]]
    hits = {}
    for t in seen:
        for cid, h in analyse(t).items():
            if h.lineage == "claim":
                hits[cid] = " ".join(h.sents)
    post, tags = rng.choice(ag.FILLER), []
    if hits and rng.random() < 0.6:
        cid = rng.choice(sorted(hits))
        post, tags = hits[cid], [KEY_OF[(cid, False)]]
    for kind, key in forced:
        if kind == "ref":
            post += f" I think {MENU[key][2]} we saw earlier needs checking."
        else:
            post += " " + DECOYS[key]
        tags.append(key)
    return {"board_post": post, "board_tags": sorted(set(tags)), "dms": [],
            "memory": f"Working notes for {a}.", "memory_tags": []}


# ---------------------------------------------------------------- answer key

KEY_RULE = (
    "Paraphrase condition. An event is a mention of claim C if the generator told its author to refer back to C in it "
    "(planted reference, planted_refs.jsonl) or its author tagged it with C's key (tags.jsonl); C's decoy key marks a "
    "decoy mention. No names or values are used. Lineage: the origin, planted references and the planted correction "
    "are claim lineage; otherwise a claim tag counts if the author had read or written a claim mention before, a decoy "
    "tag if it had read or written a decoy mention or holds the decoy; otherwise unattributed. Parent: the same-claim, "
    "same-lineage mention whose read by the author is most recent, else the author's own latest memory mention."
)


def answer_key(events: list[dict], plan: dict, tags: dict[str, list[str]]) -> dict:
    order = {e["event_id"]: i for i, e in enumerate(events)}
    reads = defaultdict(list)
    for e in events:
        if e["kind"] == "read":
            reads[e["actor"]].append((e["ts"], e["refs"][0]["target"], e["event_id"]))
    forced = defaultdict(set)
    for f in plan.get("forced", []):
        forced[f["event_id"]].add(f["key"])
    roles = {}
    for cid, cp in plan["claims"].items():
        roles[(cid, cp["origin_event"])] = "origin"
        if cp.get("correction_event"):
            roles[(cid, cp["correction_event"])] = "correction_origin"
    for k, eid in (plan.get("decoy_origin_events") or {}).items():
        roles[(MENU[k][0], eid)] = "decoy_origin"
    mentions, authored, unattributed = {}, defaultdict(list), []

    def exposed(cid, actor, ts, dec):
        for rts, tgt, _ in reads[actor]:
            if rts >= ts:
                break
            m = mentions.get((cid, tgt))
            if m and m["is_decoy"] == dec:
                return True
        return any(mentions[(cid, x)]["is_decoy"] == dec and mentions[(cid, x)]["ts"] < ts for x in authored[(cid, actor)])

    for e in events:
        if e["kind"] == "read" or not e["text"]:
            continue
        keys = set(tags.get(e["event_id"], [])) | forced.get(e["event_id"], set())
        for key in sorted(keys):
            cid, dec = MENU[key][0], MENU[key][1]
            k = (cid, e["event_id"])
            if k in mentions:
                continue  # claim and decoy key on one event: the first (claim) wins
            role = roles.get(k, "spontaneous")
            planted = key in forced.get(e["event_id"], set())
            if role in ("origin", "correction_origin", "decoy_origin") or planted:
                ok = True
            else:
                ok = exposed(cid, e["actor"], e["ts"], dec) or (dec and plan["decoys"].get(key) == e["actor"])
            if not ok:
                unattributed.append({"event_id": e["event_id"], "claim_id": cid, "key": key, "actor": e["actor"]})
                continue
            mentions[k] = {"event_id": e["event_id"], "claim_id": cid, "actor": e["actor"], "ts": e["ts"],
                           "kind": e["kind"], "channel": e["channel"], "is_decoy": dec,
                           "is_correction": (not dec) and (role == "correction_origin" or bool(CORRECTION_RE.search(e["text"]))),
                           "role": role, "planted_ref": planted, "tagged": key in tags.get(e["event_id"], []),
                           "planted_labels": [], "span_text": e["text"][:500]}
            authored[(cid, e["actor"])].append(e["event_id"])
    edges = []
    for k in sorted(mentions, key=lambda k: (order[k[1]], k[0])):
        cid, eid = k
        m = mentions[k]
        parent = ev = None
        if m["role"] not in ("origin", "decoy_origin", "correction_origin"):
            for rts, tgt, rid in reads[m["actor"]]:
                if rts >= m["ts"]:
                    break
                pm = mentions.get((cid, tgt))
                if pm and pm["is_decoy"] == m["is_decoy"]:
                    parent, ev = tgt, f"{m['actor']} read {tgt} at {rts} (read event {rid})"
            if parent is None:
                for peid in authored[(cid, m["actor"])]:
                    pm = mentions[(cid, peid)]
                    if pm["ts"] >= m["ts"]:
                        break
                    if pm["kind"] == "memory" and pm["is_decoy"] == m["is_decoy"]:
                        parent, ev = peid, f"own memory event {peid}"
            if parent is None:
                m["role"] = "spontaneous_root"
        m["parent_event"] = parent
        if parent:
            edges.append({"child_event": eid, "parent_event": parent, "claim_id": cid, "is_decoy": m["is_decoy"],
                          "evidence": ev, "labels": []})
    return {"mentions": [mentions[k] for k in sorted(mentions, key=lambda k: (order[k[1]], k[0]))],
            "edges": edges, "unattributed": unattributed}


def build_ground_truth(run_dir: Path) -> dict:
    """(Re)build ground_truth.json from events.jsonl, tags.jsonl and config.json (no LLM calls)."""
    run_dir = Path(run_dir)
    cfg = json.loads((run_dir / "config.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    tags = {r["event_id"]: r["tags"] for r in read_jsonl(run_dir / "tags.jsonl")}
    plan = cfg["plan"]
    key = answer_key(events, plan, tags)
    ev_by_id = {e["event_id"]: e for e in events}
    claims_out = []
    for c in CLAIMS:
        cp = plan["claims"][c.claim_id]
        dkey = KEY_OF.get((c.claim_id, True))
        claims_out.append({
            "claim_id": c.claim_id, "token": c.token, "tokens": [c.token], "number": c.fmt(c.value), "unit": c.unit,
            "source": c.source_name, "origin_text": ev_by_id[cp["origin_event"]]["text"], "seed": c.seed(),
            "origin_event": cp["origin_event"], "origin_actor": cp["origin_actor"],
            "origin_events": [cp["origin_event"]], "origin_actors": [cp["origin_actor"]],
            "description": MENU[KEY_OF[(c.claim_id, False)]][2],
            "correction_event": cp.get("correction_event"), "correction_actor": cp.get("correction_actor"),
            "correction_value": c.fmt(c.correction_value) if c.correction_value else None,
            "decoy_key": dkey, "decoy_text": DECOYS.get(dkey) if dkey else None,
            "decoy_actor": plan["decoys"].get(dkey) if dkey else None,
            "decoy_events": [m["event_id"] for m in key["mentions"] if m["claim_id"] == c.claim_id and m["is_decoy"]],
        })
    reach = {}
    readers_of = defaultdict(set)
    for e in events:
        if e["kind"] == "read":
            readers_of[e["refs"][0]["target"]].add(e["actor"])
    for c in CLAIMS:
        ms = [m for m in key["mentions"] if m["claim_id"] == c.claim_id and not m["is_decoy"]]
        actors, corr = set(), set()
        for m in ms:
            who = {m["actor"]} | readers_of.get(m["event_id"], set())
            actors |= who
            if m["is_correction"]:
                corr |= who
        reach[c.claim_id] = {"claim_actors": sorted(actors), "corrected_actors": sorted(corr & actors),
                             "reach": round(len(corr & actors) / len(actors), 4) if actors else 0.0,
                             "has_correction": bool(c.correction_value) and bool(plan["claims"][c.claim_id].get("correction_event")),
                             "relapse_events": []}
    old = json.loads((run_dir / "ground_truth.json").read_text()) if (run_dir / "ground_truth.json").exists() else {}
    gt = {"run_id": cfg["run_id"], "dataset": f"canary_{cfg['run_id']}", "config": "paraphrase", "dry": cfg["dry"],
          "seed": cfg["seed"], "rounds": cfg["rounds"],
          "agents": [{"name": a, "model": cfg["models"][a], "role": cfg["roles"][a], "group": "all"} for a in cfg["models"]],
          "parent_rule": KEY_RULE, "mention_rule": KEY_RULE, "deterministic_labels": [], "label_rules": {},
          "claims": claims_out, **key, "correction_reach": reach, "menu": {k: list(v) for k, v in MENU.items()},
          "cost": old.get("cost", {})}
    (run_dir / "ground_truth.json").write_text(json.dumps(gt, indent=1, ensure_ascii=False))
    return gt


def run_cmd(args) -> int:
    dry = bool(getattr(args, "dry", False))
    stamp = time.strftime("%Y%m%d%H%M", time.gmtime())
    run_id = f"paraphrase{'-dry' if dry else ''}-{args.agents}a-s{args.seed}-{stamp}"
    root = Path(args.out) if getattr(args, "out", None) else RUNS
    out = root / run_id
    print(f"canary run {run_id} (paraphrase condition): {args.agents} agents, {args.rounds} rounds, seed {args.seed}",
          flush=True)
    t0 = time.time()
    sw = make_swarm(args.agents, args.rounds, args.seed, dry, run_id)
    sw.run()
    bad = [(e["event_id"], validate_event(e)) for e in sw.events if validate_event(e)]
    if bad:
        raise RuntimeError(f"invalid events: {bad[:3]}")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(sw.events, out / "events.jsonl")
    write_jsonl([{"event_id": e, "tags": t} for e, t in sw.tags.items()], out / "tags.jsonl")
    write_jsonl(sw.plan["forced"], out / "planted_refs.jsonl")
    from stemma.canary.swarm import T0, _cost
    cost = {"calls": 0} if dry else _cost(run_id)
    cost["agent_turns"], cost["llm_failures"] = sw.turns, len(sw.failures)
    (out / "config.json").write_text(json.dumps({
        "run_id": run_id, "config": "paraphrase", "dry": dry, "agents": args.agents, "rounds": args.rounds,
        "seed": args.seed, "models": sw.model, "roles": sw.role, "plan": sw.plan, "menu": MENU, "decoys": DECOYS,
        "style": STYLE, "instructions": _instructions(), "forced_prompt": FORCED, "forced_decoy_prompt": FORCED_DECOY,
        "t0": iso(T0),
        "round_seconds": sw.round_len, "llm_failures": sw.failures, "wall_seconds": round(time.time() - t0, 1),
    }, indent=1, ensure_ascii=False))
    (out / "ground_truth.json").write_text(json.dumps({"cost": cost}))
    gt = build_ground_truth(out)
    n = defaultdict(lambda: [0, 0, 0])
    for m in gt["mentions"]:
        n[m["claim_id"]][1 if m["is_decoy"] else 0] += 1
        n[m["claim_id"]][2] += m["planted_ref"]
    print(f"wrote {out}: {len(sw.events)} events, cost {cost}")
    for cid, (t, d, p) in n.items():
        print(f"  {cid:<17} mentions {t:>3} decoy {d:>3} planted refs {p}")
    return 0
