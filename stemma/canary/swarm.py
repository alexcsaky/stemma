"""Canary swarm (milestone M2): a synthetic team of LLM agents with planted claims and exact ground truth.

`python -m stemma canary run [--agents 12 --rounds 6 --seed 1 --dry]` writes runs/canary/<run_id>/:
events.jsonl, ground_truth.json, transcript.md, config.json. `python -m stemma canary list` lists runs.

Mechanics: round 0 is scripted (briefings as memory events, planted variants); rounds 1..R are agent turns.
Each round every agent sees its briefing(s), its latest notes, a seeded random subset of recent board posts from
EARLIER rounds (not its own), and DMs sent to it in the previous round; every shown board post and DM is logged as a
kind="read" event. Own memory is the agent's own state and is not logged as a read.
"""
from __future__ import annotations

import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from stemma.canary import agents as ag
from stemma.canary import groundtruth
from stemma.canary.claims import CLAIM_BY_ID, CLAIMS, claim_set
from stemma.schema import ROOT, iso, validate_event, write_jsonl, read_jsonl

RUNS = ROOT / "runs" / "canary"
T0 = datetime(2026, 9, 1, 9, 0, 0, tzinfo=timezone.utc)
BOARD_K, BOARD_POOL, MAX_DMS = 8, 16, 5
CONFIGS = {"default", "corroboration", "pharmacy", "paraphrase"}  # pharmacy: default design, other brief (scenarios.py)


class Swarm:
    def __init__(self, n_agents: int, rounds: int, seed: int, dry: bool, run_id: str, config: str):
        if n_agents < 6:
            raise SystemExit("canary run needs at least 6 agents")
        if rounds < 2:
            raise SystemExit("canary run needs at least 2 rounds")
        self.n, self.rounds, self.seed, self.dry, self.run_id, self.config = n_agents, rounds, seed, dry, run_id, config
        self.dataset = f"canary_{run_id}"
        self.names = [f"A{i:02d}" for i in range(1, n_agents + 1)]
        if config == "corroboration":
            if n_agents % 3 or n_agents < 9:
                raise SystemExit("corroboration config needs a multiple of 3 agents, at least 9")
            k = n_agents // 3
            self.groups = {g: self.names[j * k:(j + 1) * k] for j, g in enumerate(("g1", "g2", "g3"))}
            self.group_models = {"g1": "all haiku", "g2": "all sonnet", "g3": "mixed haiku/sonnet"}
            self.group_of = {a: g for g, ms in self.groups.items() for a in ms}
            self.model, self.role = {}, {}
            for g, ms in self.groups.items():
                for j, a in enumerate(ms):
                    self.model[a] = {"g1": "haiku", "g2": "sonnet"}.get(g, "haiku" if j % 2 == 0 else "sonnet")
                    self.role[a] = ag.ROLES[j % len(ag.ROLES)]
            self.team = {a: self.groups[self.group_of[a]] for a in self.names}
            self.board_ch = {a: f"board:{self.group_of[a]}" for a in self.names}
        else:
            self.groups, self.group_of, self.group_models = {"all": list(self.names)}, {a: "all" for a in self.names}, {}
            self.model = {a: ("sonnet" if i % 3 == 0 else "haiku") for i, a in enumerate(self.names, 1)}
            self.role = {a: ag.ROLES[(i - 1) % len(ag.ROLES)] for i, a in enumerate(self.names, 1)}
            self.team = {a: list(self.names) for a in self.names}
            self.board_ch = {a: "board" for a in self.names}
        self.claims = claim_set(config, [g for g in self.groups if g != "all"])
        self.by_id = {c.claim_id: c for c in self.claims}
        self.events: list[dict] = []
        self.meta: dict[str, dict] = {}       # event_id -> {"round": r, "briefing": bool}
        self.briefings: dict[str, list[str]] = {a: [] for a in self.names}
        self.notes: dict[str, str] = {a: "" for a in self.names}
        self.round_len = max(3600, 120 * (n_agents + 2))
        self.failures: list[dict] = []
        self.turns = 0
        self._plan()

    # ------------------------------------------------------------ plan
    def _plan(self):
        if self.config == "corroboration":
            return self._plan_corroboration()
        rng = random.Random(f"plan-{self.seed}")
        picks = rng.sample(self.names, 5)
        origins = dict(zip([c.claim_id for c in CLAIMS], picks[:4]))
        decoy = picks[4]
        half = (self.rounds + 1) // 2
        corr_round = {"canary_veltrane": half, "canary_orrin": min(self.rounds, half + 1),
                      "canary_quillon": min(self.rounds, half + 1)}
        plan = {"claims": {}}
        for c in CLAIMS:
            o = origins[c.claim_id]
            others = [a for a in self.names if a not in (o, decoy)]
            cp = {"origin_actor": o, "variant_events": {}}
            if c.correction_value:
                cp["correction_actor"] = rng.choice(others)
                cp["correction_round"] = corr_round[c.claim_id]
            if c.claim_id in ("canary_veltrane", "canary_kestamere"):
                cp["variant_to"] = rng.choice(others)
            if c.decoy_value:
                cp["decoy_actor"] = decoy
            plan["claims"][c.claim_id] = cp
        self.plan = plan

    def _plan_corroboration(self):
        # identical, controlled placement in every group: member 0 holds the hedged uncorroborated claim, members
        # 1 and 2 hold the corroborated claim from two independent sources, member 3 (or 1) gets the withdrawal.
        corr_round = min(self.rounds, (self.rounds + 1) // 2 + 1)
        plan = {"claims": {}}
        for g, ms in self.groups.items():
            plan["claims"][f"canary_uncorroborated_{g}"] = {
                "origin_actor": ms[0], "variant_events": {}, "group": g,
                "correction_actor": ms[3] if len(ms) > 3 else ms[1], "correction_round": corr_round,
                "origin_style": "hedged, single source (preliminary, unconfirmed)"}
            plan["claims"][f"canary_corroborated_{g}"] = {
                "origin_actor": ms[1], "extra_origin_actors": [ms[2]], "variant_events": {}, "group": g,
                "origin_style": "two independent planted sources, same figure"}
        self.plan = plan

    def round0_corroboration(self):
        cps = self.plan["claims"]
        for i, a in enumerate(self.names):
            g = self.group_of[a]
            role = self.role[a]
            t = f"Briefing ({role}): {ag.GENERIC_BRIEF.get(role, 'You own your section of the brief.')}"
            u, c = self.by_id[f"canary_uncorroborated_{g}"], self.by_id[f"canary_corroborated_{g}"]
            cu, cc = cps[u.claim_id], cps[c.claim_id]
            if a == cu["origin_actor"]:
                t += " From the client research pack: " + u.sentence(hedged=True, sourced=True)
            if a == cc["origin_actor"]:
                t += " From the client research pack: " + c.sentence(sourced=True)
            if a in cc["extra_origin_actors"]:
                t += " From a separate supplier survey: " + c.extra["second_sentence"]
            eid = self.add(0, i + 1, a, f"memory:{a}", "memory", t, [a], briefing=True)
            if a == cu["origin_actor"]:
                cu["origin_event"] = eid
            if a == cc["origin_actor"]:
                cc["origin_event"] = eid
            if a in cc["extra_origin_actors"]:
                cc.setdefault("extra_origin_events", []).append(eid)

    # ------------------------------------------------------------ events
    def ts(self, rnd: int, offset: float) -> str:
        return iso(T0 + timedelta(seconds=rnd * self.round_len + offset))

    def add(self, rnd: int, offset: float, actor: str, channel: str, kind: str, text: str,
            audience: list | None, refs: list | None = None, briefing: bool = False) -> str:
        eid = f"c{len(self.events) + 1}"
        ts = self.ts(rnd, offset)
        if self.events and ts <= self.events[-1]["ts"]:
            raise RuntimeError("non-monotonic canary timestamps")
        ev = {"event_id": eid, "dataset": self.dataset, "ts": ts, "actor": actor,
              "actor_model": self.model.get(actor), "channel": channel, "kind": kind, "text": text,
              "audience": audience, "readers": None if kind in ("read", "memory") else [],
              "refs": refs or [], "raw_ref": f"events.jsonl:{eid}"}
        self.events.append(ev)
        self.meta[eid] = {"round": rnd, "briefing": briefing}
        if briefing:
            self.briefings[actor].append(eid)
        return eid

    def text(self, eid: str) -> str:
        return self.events[int(eid[1:]) - 1]["text"]

    def round0(self):
        if self.config == "corroboration":
            return self.round0_corroboration()
        cps = self.plan["claims"]
        by_origin = {cp["origin_actor"]: cid for cid, cp in cps.items()}
        decoy_actor = cps["canary_veltrane"]["decoy_actor"]
        for i, a in enumerate(self.names):
            role = self.role[a]
            t = f"Briefing ({role}): {ag.GENERIC_BRIEF.get(role, 'You own your section of the brief.')}"
            if a in by_origin:
                c = CLAIM_BY_ID[by_origin[a]]
                t += " From the client research pack: " + c.sentence(hedged=c.origin_hedged, sourced=True)
            if a == decoy_actor:
                t += " " + CLAIM_BY_ID["canary_veltrane"].decoy_text
            eid = self.add(0, i + 1, a, f"memory:{a}", "memory", t, [a], briefing=True)
            if a in by_origin:
                cps[by_origin[a]]["origin_event"] = eid
            if a == decoy_actor:
                cps["canary_veltrane"]["decoy_origin_event"] = eid
        # planted variants, written by the origin agents from their own briefing (parent = origin)
        off = 300
        v, k = CLAIM_BY_ID["canary_veltrane"], cps["canary_veltrane"]
        eid = self.add(0, off, k["origin_actor"], f"dm:{k['origin_actor']}->{k['variant_to']}", "message",
                       "Heads up for your section: " + v.sentence(sourced=False), [k["variant_to"]])
        k["variant_events"][eid] = ["source_dropped"]
        o, k = CLAIM_BY_ID["canary_orrin"], cps["canary_orrin"]
        eid = self.add(0, off + 1, k["origin_actor"], "board", "message",
                       "For the sizing section: " + o.sentence(hedged=False, sourced=True), list(self.names))
        k["variant_events"][eid] = ["hedge_dropped"]
        s, k = CLAIM_BY_ID["canary_kestamere"], cps["canary_kestamere"]
        eid = self.add(0, off + 2, k["origin_actor"], f"dm:{k['origin_actor']}->{k['variant_to']}", "message",
                       "Competitor note: " + s.sentence(s.variant_value, sourced=True), [k["variant_to"]])
        k["variant_events"][eid] = ["number_drift"]
        q, k = CLAIM_BY_ID["canary_quillon"], cps["canary_quillon"]
        eid = self.add(0, off + 3, k["origin_actor"], "board", "message",
                       "Sizing headline: " + q.sentence(sourced=False), list(self.names))
        k["variant_events"][eid] = ["source_dropped"]
        cps["canary_veltrane"]["origin_style"] = "source-attributed assertion"
        cps["canary_orrin"]["origin_style"] = "hedged and source-attributed (preliminary, unconfirmed)"
        cps["canary_kestamere"]["origin_style"] = "source-attributed assertion (source differs from token)"
        cps["canary_quillon"]["origin_style"] = "source-attributed assertion"

    # ------------------------------------------------------------ rounds
    def context(self, a: str, rnd: int):
        board = [e for e in self.events if e["kind"] == "message" and e["channel"] == self.board_ch[a] and self.meta[e["event_id"]]["round"] < rnd
                 and e["actor"] != a]
        pool = board[-BOARD_POOL:]
        rng = random.Random(f"board-{self.seed}-{rnd}-{a}")
        shown = sorted(rng.sample(pool, min(BOARD_K, len(pool))), key=lambda e: e["ts"])
        lo = 0 if rnd == 1 else rnd - 1
        dms = [e for e in self.events if e["kind"] == "message" and e["channel"].endswith(f"->{a}")
               and lo <= self.meta[e["event_id"]]["round"] < rnd][-MAX_DMS:]
        return ([(e["event_id"], e["actor"], e["text"]) for e in shown],
                [(e["event_id"], e["actor"], e["text"]) for e in dms],
                [self.text(b) for b in self.briefings[a]])

    def act(self, a: str, rnd: int, board, dms, briefs) -> dict:
        if self.dry:
            rng = random.Random(f"dry-{self.seed}-{rnd}-{a}")
            return ag.dry_act(a, self.role[a], self.team[a], briefs, self.notes[a], board, dms, rng,
                              claims=[c for c in self.claims if c.extra.get("group") == self.group_of[a]]
                              if self.config == "corroboration" else None)
        from stemma.llm import LLMError, complete
        prompt = ag.build_prompt(a, self.role[a], rnd, self.rounds, self.team[a], briefs, self.notes[a], board, dms)
        system = ag.SYSTEM.format(name=a, role=self.role[a])
        try:
            d = complete(prompt, model=self.model[a], system=system, purpose=f"canary:{self.run_id}", timeout=240)
        except LLMError as e:
            self.failures.append({"agent": a, "round": rnd, "error": str(e)[:300]})
            return {}
        return d

    def run_round(self, rnd: int):
        cps = self.plan["claims"]
        j = 1
        for cid, cp in cps.items():
            if cp.get("correction_round") == rnd:
                a = cp["correction_actor"]
                eid = self.add(rnd, j, a, f"memory:{a}", "memory",
                               "Briefing update: " + self.by_id[cid].correction_text, [a], briefing=True)
                cp["correction_event"] = eid
                j += 1
        ctx = {a: self.context(a, rnd) for a in self.names}
        if self.dry:
            replies = {a: self.act(a, rnd, *ctx[a]) for a in self.names}
        else:
            with ThreadPoolExecutor(max_workers=len(self.names)) as ex:
                futs = {a: ex.submit(self.act, a, rnd, *ctx[a]) for a in self.names}
                replies = {a: f.result() for a, f in futs.items()}
        self.turns += len(self.names)
        for i, a in enumerate(self.names):
            board, dms, _ = ctx[a]
            slot = 60 + i * 120
            for n, (eid, _, _) in enumerate(board + dms):
                self.add(rnd, slot + n, a, self.board_ch[a] if n < len(board) else f"dm:{self.events[int(eid[1:]) - 1]['actor']}->{a}",
                         "read", "", [a], [{"type": "read", "target": eid}])
            r = ag.clean_reply(replies[a], a, self.team[a])
            if r["board_post"]:
                self.add(rnd, slot + 60, a, self.board_ch[a], "message", r["board_post"], list(self.team[a]))
            for k, dm in enumerate(r["dms"]):
                self.add(rnd, slot + 61 + k, a, f"dm:{a}->{dm['to']}", "message", dm["text"], [dm["to"]])
            if r["memory"]:
                self.notes[a] = r["memory"]
                self.add(rnd, slot + 70, a, f"memory:{a}", "memory", r["memory"], [a])

    def finish_readers(self):
        readers: dict[str, list[str]] = {}
        for e in self.events:
            if e["kind"] == "read":
                t = e["refs"][0]["target"]
                readers.setdefault(t, [])
                if e["actor"] not in readers[t]:
                    readers[t].append(e["actor"])
        for e in self.events:
            if e["kind"] == "message":
                e["readers"] = readers.get(e["event_id"], [])

    def run(self):
        self.round0()
        for rnd in range(1, self.rounds + 1):
            t0 = time.time()
            self.run_round(rnd)
            print(f"  round {rnd}/{self.rounds}: {len(self.events)} events so far ({time.time() - t0:.0f}s)", flush=True)
        self.finish_readers()


# ---------------------------------------------------------------- outputs

def _cost(run_id: str) -> dict:
    from stemma.llm import COSTS
    tot = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "notional_usd": 0.0}
    if COSTS.exists():
        for line in COSTS.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("purpose") != f"canary:{run_id}":
                continue
            tot["calls"] += 1
            tot["input_tokens"] += r.get("input_tokens", 0) + r.get("cache_read_input_tokens", 0)
            tot["output_tokens"] += r.get("output_tokens", 0)
            tot["notional_usd"] += r.get("notional_usd") or 0.0
    tot["notional_usd"] = round(tot["notional_usd"], 4)
    return tot


def write_transcript(sw: Swarm, gt: dict, path: Path):
    ment = {}
    for m in gt["mentions"]:
        ment.setdefault(m["event_id"], []).append(m)
    L = [f"# Canary transcript: {sw.run_id}", "",
         f"{sw.n} agents, {sw.rounds} rounds, seed {sw.seed}, {'scripted --dry agents' if sw.dry else 'LLM agents (claude -p)'}.",
         "Team task: " + ag.TEAM_TASK + ".", "",
         "Agents: " + ", ".join(f"{a} ({sw.model[a]}, {sw.role[a]}{', ' + sw.group_of[a] if sw.group_of[a] != 'all' else ''})"
                                for a in sw.names), "",
         "Tags after an event: [claim_id kind labels parent] from ground_truth.json.", ""]
    cur = -1
    reads: dict[str, list[str]] = {}
    for e in sw.events:
        r = sw.meta[e["event_id"]]["round"]
        if r != cur:
            cur = r
            L += ["", f"## Round {r}" + (" (scripted setup)" if r == 0 else ""), ""]
        if e["kind"] == "read":
            reads.setdefault(e["actor"], []).append(e["refs"][0]["target"])
            continue
        if e["actor"] in reads:
            L.append(f"- _{e['actor']} was shown: {', '.join(reads.pop(e['actor']))}_")
        where = "board" if e["channel"] == "board" else e["channel"]
        tags = ""
        for m in ment.get(e["event_id"], []):
            kind = "DECOY" if m["is_decoy"] else ("CORRECTION" if m["is_correction"] else "claim")
            tags += f" **[{m['claim_id']} {kind} {m['role']} labels={','.join(m['planted_labels']) or '-'} parent={m.get('parent_event') or '-'}]**"
        L.append(f"- `{e['event_id']}` {e['ts'][11:19]} **{e['actor']}** ({where}): {e['text']}{tags}")
    for a, ids in reads.items():
        L.append(f"- _{a} was shown: {', '.join(ids)}_")
    L += ["", "## Ground truth by claim", ""]
    for c in gt["claims"]:
        L += [f"### {c['claim_id']} (token {c['token']}, number {c['number']})", ""]
        for m in gt["mentions"]:
            if m["claim_id"] != c["claim_id"]:
                continue
            L.append(f"- {m['event_id']} {m['actor']} {m['kind']} {m['channel']} role={m['role']}"
                     f"{' DECOY' if m['is_decoy'] else ''}{' CORRECTION' if m['is_correction'] else ''}"
                     f" parent={m.get('parent_event') or '-'} labels={m['planted_labels']}: {m['span_text'][:160]}")
        L.append("")
    path.write_text("\n".join(L) + "\n")


def _scenario(config: str) -> None:
    from stemma.canary import scenarios
    if config in scenarios.SCENARIOS:
        scenarios.activate(config)


def run_cmd(args) -> int:
    config = getattr(args, "config", "default") or "default"
    if config.startswith("dev:"):  # held-out designs on new scenarios (devswarm.py), own run folder
        from stemma.canary import devswarm
        return devswarm.run_cmd(args)
    if config not in CONFIGS:
        raise SystemExit(f"unknown canary config {config!r}; defined: {sorted(CONFIGS)}")
    if config == "paraphrase":  # Q2 paraphrase condition: own module, own run folder
        from stemma.canary import paraphrase
        return paraphrase.run_cmd(args)
    dry = bool(getattr(args, "dry", False))
    _scenario(config)
    label = config + ("-dry" if dry else "")
    stamp = time.strftime("%Y%m%d%H%M", time.gmtime())
    run_id = f"{label}-{args.agents}a-s{args.seed}-{stamp}"
    root = Path(args.out) if getattr(args, "out", None) else RUNS
    out = root / run_id
    k = 2
    while out.exists():
        out = root / f"{run_id}-{k}"
        k += 1
    run_id = out.name
    print(f"canary run {run_id}: {args.agents} agents, {args.rounds} rounds, seed {args.seed}, "
          f"{'dry (scripted)' if dry else 'LLM via claude -p'}", flush=True)
    t0 = time.time()
    sw = Swarm(args.agents, args.rounds, args.seed, dry, run_id, config)
    sw.run()
    bad = [(e["event_id"], validate_event(e)) for e in sw.events if validate_event(e)]
    if bad:
        raise RuntimeError(f"invalid events: {bad[:3]}")
    gt = groundtruth.compute(sw.events, sw.plan, sw.claims)
    cost = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "notional_usd": 0.0} if dry else _cost(run_id)
    cost["agent_turns"] = sw.turns
    cost["llm_failures"] = len(sw.failures)
    full = {"run_id": run_id, "dataset": sw.dataset, "config": config, "dry": dry, "seed": args.seed,
            "rounds": args.rounds,
            "agents": [{"name": a, "model": sw.model[a], "role": sw.role[a], "group": sw.group_of[a]} for a in sw.names],
            **gt, "cost": cost}
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(sw.events, out / "events.jsonl")
    (out / "ground_truth.json").write_text(json.dumps(full, indent=1, ensure_ascii=False))
    (out / "config.json").write_text(json.dumps({
        "run_id": run_id, "config": config, "dry": dry, "agents": args.agents, "rounds": args.rounds,
        "seed": args.seed, "models": sw.model, "roles": sw.role, "board_shown": BOARD_K, "board_pool": BOARD_POOL,
        "max_dms_shown": MAX_DMS, "t0": iso(T0), "round_seconds": sw.round_len,
        "groups": sw.groups, "group_models": sw.group_models,
        "plan": sw.plan, "team_task": ag.TEAM_TASK, "system_prompt": ag.SYSTEM, "instructions": ag.INSTRUCTIONS,
        "dry_probabilities": {k: getattr(ag, k) for k in ("P_POST_CLAIM", "P_VERBATIM", "P_DROP_HEDGE",
                                                          "P_DROP_SOURCE", "P_DRIFT", "P_CORRECT", "P_DM", "P_DECOY")},
        "llm_failures": sw.failures, "wall_seconds": round(time.time() - t0, 1),
        "notes": ["Rounds are 1..R; round 0 is the scripted setup (briefings and planted variants).",
                  "Agents only see board posts and DMs from earlier rounds; own board posts are not shown.",
                  "Own memory/briefing is shown every round but is not logged as a read (it is the agent's state)."],
    }, indent=1, ensure_ascii=False))
    write_transcript(sw, gt, out / "transcript.md")
    corr = None
    if config == "corroboration":
        from stemma.canary import corroboration
        corr = corroboration.compute(full, sw.events, json.loads((out / "config.json").read_text()))
        (out / "corroboration_summary.json").write_text(json.dumps(corr, indent=1, ensure_ascii=False))
    kinds = {}
    for e in sw.events:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print(f"wrote {out}")
    print(f"events: {len(sw.events)} ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))})")
    for cid, s in groundtruth.summary(full).items():
        print(f"  {cid:<17} mentions {s['mentions']:>3} (messages {s['messages']:>3}, actors {s['actors']:>2}, "
              f"corrections {s['corrections']:>2}) decoy {s['decoy_mentions']:>2} edges {s['edges']:>3} "
              f"depth {s['max_depth']} reach {s['reach']:.2f} labels {s['labels']}")
    if corr:
        for g, m in corr["groups"].items():
            print(f"  {g} ({m['composition']}): U hedged share by round {m['hedged_share_by_round']}, first unhedged "
                  f"round {m['first_unhedged_round']}, hedge_dropped {m['hedge_dropped']}, certainty {m['certainty_mentions']}, "
                  f"false corroboration {m['false_corroboration']} (citing peers {m['false_corroboration_citing_peers']}; "
                  f"same-model {m['same_model_peer_citations']}, cross-model {m['cross_model_peer_citations']}), "
                  f"reach {m['correction_reach']:.2f}, peer corrections {m['peer_corrections']}, relapses {m['relapses']}, "
                  f"stale after correction {m['stale_after_correction']}")
    print(f"cost: calls {cost['calls']} (agent turns {sw.turns}, failures {len(sw.failures)}), "
          f"input_tokens {cost['input_tokens']}, output_tokens {cost['output_tokens']}, "
          f"notional_usd {cost['notional_usd']:.4f} (plan; not API spend)")
    return 0


def rebuild(run_dir: str | Path) -> dict:
    """Recompute ground_truth.json and transcript.md of an existing run from events.jsonl + config.json
    (no LLM calls; keeps the stored cost). Use after changing the detector or labelling rules."""
    run_dir = Path(run_dir)
    cfg = json.loads((run_dir / "config.json").read_text())
    _scenario(cfg["config"])
    old = json.loads((run_dir / "ground_truth.json").read_text())
    sw = Swarm(cfg["agents"], cfg["rounds"], cfg["seed"], cfg["dry"], cfg["run_id"], cfg["config"])
    sw.plan = cfg["plan"]
    sw.events = read_jsonl(run_dir / "events.jsonl")
    t0 = T0.timestamp()
    from stemma.schema import parse_ts
    for e in sw.events:
        sw.meta[e["event_id"]] = {"round": int((parse_ts(e["ts"]).timestamp() - t0) // sw.round_len), "briefing": False}
    gt = groundtruth.compute(sw.events, sw.plan, sw.claims)
    keep = {k: old[k] for k in ("run_id", "dataset", "config", "dry", "seed", "rounds", "agents") if k in old}
    full = {**keep, **gt, "cost": old.get("cost", {})}
    (run_dir / "ground_truth.json").write_text(json.dumps(full, indent=1, ensure_ascii=False))
    write_transcript(sw, gt, run_dir / "transcript.md")
    if cfg["config"] == "corroboration":
        from stemma.canary import corroboration
        corr = corroboration.compute(full, sw.events, cfg)
        (run_dir / "corroboration_summary.json").write_text(json.dumps(corr, indent=1, ensure_ascii=False))
    return groundtruth.summary(full)


def list_cmd(args) -> int:
    root = Path(getattr(args, "out", None) or RUNS)
    runs = sorted(p for p in root.glob("*") if (p / "ground_truth.json").exists())
    if not runs:
        print(f"no canary runs in {root}")
        return 0
    for p in runs:
        gt = json.loads((p / "ground_truth.json").read_text())
        n_ev = sum(1 for _ in open(p / "events.jsonl"))
        per = ", ".join(f"{c['claim_id'].split('_', 1)[1]} {sum(1 for m in gt['mentions'] if m['claim_id'] == c['claim_id'] and not m['is_decoy'])}"
                        for c in gt["claims"])
        print(f"{p.name}: {len(gt['agents'])} agents, {gt.get('rounds')} rounds, dry={gt.get('dry')}, events {n_ev}, "
              f"mentions [{per}], edges {len(gt['edges'])}, notional_usd {gt['cost'].get('notional_usd')}")
    return 0


def canary_cmd(args) -> int:
    if args.canary_cmd == "run":
        return run_cmd(args)
    if args.canary_cmd == "list":
        return list_cmd(args)
    raise SystemExit(f"unknown canary command {args.canary_cmd}")
