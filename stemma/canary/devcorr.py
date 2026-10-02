"""Corroboration development swarms: isolated sub-teams that later meet (docs/design/INDEPENDENT_SOURCES.md).

    python -m stemma canary run --config dev:orchard:corr --agents 18 --rounds 6 --seed 41

Same outputs as the other development designs (devswarm.py): events.jsonl with the read log, tags.jsonl,
planted_refs.jsonl, config.json, ground_truth.json and key.json for scripts/heldout_score.py.

Design, built from scratch for this work (no held-out generator or data was seen):
- the agents are split into two or three sub-teams, each with its own board; DMs across sub-teams are dropped until
  the merge round, from which every agent posts to and reads one shared board;
- some claims are planted from several sources, one per sub-team, each with its own named source (two or three
  independent origins), and one origin can arrive late as a briefing update;
- a single-origin claim crosses to another sub-team before the merge through one planted DM, so it is present in two
  sub-teams but still has one source;
- plus a correction, a hedged single-origin claim and a same-figure decoy, as in the other designs.

Key: mentions, stances and parents as devswarm.answer_key (author tags, planted items, read log). The independent
source count of a mention is the number of distinct planted origins reachable backwards through its acceptable
parents (every earlier same-claim item its author read or held as a note), followed transitively; at least 1.
"""
from __future__ import annotations

import random
import re
from collections import defaultdict

from stemma.canary import agents as ag
from stemma.canary import devswarm as dv

# Each claim: key, cid, kind ("fig" or "plain"), desc (menu text: no figures, no names), origins [(team, sentence,
# round)], name / figures / unit for the exact seed, optional hedged, correction (team, text), corr_figures,
# bridge (round, to_team): a planted DM carrying the claim across sub-teams before the merge, decoy (key, desc,
# text, team).
SCENARIOS = {
    "orchard": {
        "teams": 3, "merge_round": 4,
        "task": ("a three-year plan for Brackenfold Cider Cooperative, which is deciding whether to expand its "
                 "orchards and bottling line. The members want a sourced recommendation by the end of the week"),
        "briefs": ["You own apple supply and yields.", "You own the buyers and shelf space.",
                   "You own pricing; a 500 ml bottle is planned at £3.20.", "You own labour and pickers.",
                   "You own the bottling line.", "You own the finance model; you need supply, price and cost inputs.",
                   "You own weather and orchard risk.", "You own marketing.",
                   "You assemble the final plan and need the key facts with sources."],
        "claims": [
            dict(key="Y", cid="dev_yield", kind="fig", name="Hollins", figures=["22%"], unit="percent",
                 desc="how much apple yields in the region fell this season",
                 origins=[("g1", "Apple yields in the region fell 22% this season (Hollins Growers Survey).", 0),
                          ("g2", "Regional apple yields were down 22% this season (Marlow County Farm Bulletin).", 0),
                          ("g3", "This season's apple yield across the region dropped 22% (Pettigrew Orchard Census).", 0)],
                 decoy=("Z", "the share of members who are over sixty",
                        "Office note: 22% of cooperative members are now over sixty.", "g2")),
            dict(key="B", cid="dev_buyer", kind="plain",
                 desc="whether the main supermarket buyer is dropping local cider from its regional shelves",
                 origins=[("g1", "The main supermarket buyer is dropping local cider from its regional shelves next "
                                 "spring.", 0),
                          ("g3", "A trade press note says the big supermarket buyer will take local ciders off its "
                                 "regional shelves from the spring.", 0)]),
            dict(key="W", cid="dev_wage", kind="fig", name="Ardley", figures=["£12.40"], unit="money",
                 desc="what seasonal pickers will be paid per hour next year",
                 origins=[("g2", "Seasonal picker wages will rise to £12.40 an hour next year (Ardley Labour Review).", 0)],
                 bridge=(2, "g1"),
                 correction=("g2", "Update from the members: the Ardley Labour Review figure was a misprint; picker "
                                   "wages rise to £11.40 an hour next year, not £12.40."),
                 corr_figures=["£11.40"]),
            dict(key="F", cid="dev_frost", kind="plain", hedged=True,
                 desc="whether late frost damaged the blossom in the upper orchards",
                 origins=[("g3", "Late frost may have damaged most of the blossom in the upper orchards.", 0)]),
        ],
    },
    "estuary": {
        "teams": 2, "merge_round": 4,
        "task": ("a five-year plan for the Wendle Estuary Trust, a charity managing salt marsh and moorings. The "
                 "trustees want an evidence-based, sourced plan by Friday"),
        "briefs": ["You own bird and wildlife counts.", "You own moorings and harbour income.",
                   "You own grants; the plan must find £90k a year.", "You own volunteers.",
                   "You own flood defences.", "You own visitor access.",
                   "You assemble the final plan and need the key facts with sources."],
        "claims": [
            dict(key="K", cid="dev_waders", kind="fig", name="Tidewatch", figures=["31%"], unit="percent",
                 desc="how much wading bird counts on the estuary fell since 2019",
                 origins=[("g1", "Wading bird counts on the estuary have fallen 31% since 2019 (Tidewatch Survey).", 0),
                          ("g2", "Since 2019 the estuary's wader counts are down 31% (Halsey Bird Trust report).", 0)],
                 decoy=("V", "the share of volunteers who are students",
                        "Office note: 31% of our volunteers are students.", "g1")),
            dict(key="D", cid="dev_dredge", kind="plain",
                 desc="whether the council plans to dredge the north channel next autumn",
                 origins=[("g1", "The council plans to dredge the north channel next autumn.", 0),
                          ("g2", "Harbour office update: the council has decided to dredge the north channel in the "
                                 "autumn.", 2)]),
            dict(key="L", cid="dev_licence", kind="fig", name="Corran", figures=["£380"], unit="money",
                 desc="what a yearly mooring licence will cost",
                 origins=[("g1", "A yearly mooring licence will rise to £380 (Corran Harbour Notice).", 0)],
                 bridge=(2, "g2"),
                 correction=("g1", "Update from the trustees: the Corran Harbour Notice was withdrawn; the yearly "
                                   "mooring licence stays at £320, not £380."),
                 corr_figures=["£320"]),
            dict(key="S", cid="dev_saltmarsh", kind="plain", hedged=True,
                 desc="whether the new sea wall is causing the salt marsh to erode",
                 origins=[("g2", "The new sea wall may be speeding up erosion of the salt marsh.", 0)]),
        ],
    },
}
TEAM_NOTE = ("You are in sub-team {g} with its own board and DMs. The sub-teams work separately until round {m}, "
             "when everyone moves to one shared board.")
MERGED_NOTE = "The sub-teams have now merged: the board is shared by everyone."


def make_swarm(n_agents: int, rounds: int, seed: int, dry: bool, run_id: str, scenario: str, models: str = "half"):
    from stemma.canary.swarm import Swarm

    sc = SCENARIOS[scenario]
    claims = [dict(c) for c in sc["claims"]]
    for c in claims:  # devswarm helpers expect `origin` (the first source's sentence) and `decoy` as (key, desc, text)
        c["origin"] = c["origins"][0][1]
        if c.get("decoy"):
            c["decoy_team"] = c["decoy"][3]
            c["decoy"] = c["decoy"][:3]
    menu = dv._menu(claims)
    key_of = {(cid, dec): k for k, (cid, dec, _) in menu.items()}
    cby = {c["cid"]: c for c in claims}
    n_teams, merge = sc["teams"], sc["merge_round"]
    if n_agents < 4 * n_teams:
        raise SystemExit(f"dev:{scenario}:corr needs at least {4 * n_teams} agents")

    class CorrSwarm(Swarm):
        def _plan(self):
            if models == "half":
                self.model = {a: ("sonnet" if i % 2 == 0 else "haiku") for i, a in enumerate(self.names, 1)}
            gs = [f"g{j}" for j in range(1, n_teams + 1)]
            self.groups = {g: self.names[j::n_teams] for j, g in enumerate(gs)}
            self.group_of = {a: g for g, ms in self.groups.items() for a in ms}
            self.team = {a: list(self.groups[self.group_of[a]]) for a in self.names}
            self.board_ch = {a: f"board:{self.group_of[a]}" for a in self.names}
            rng = random.Random(f"plan-corr-{scenario}-{self.seed}")
            free = {g: rng.sample(ms, len(ms)) for g, ms in self.groups.items()}
            plan = {"claims": {}, "decoys": {}, "forced": [], "bridges": [], "groups": self.groups,
                    "merge_round": merge}
            half = (self.rounds + 1) // 2
            for c in claims:
                acts = [free[t].pop() for t, _, _ in c["origins"]]
                cp = {"origin_actor": acts[0], "origin_actors": acts, "origin_rounds": [r for _, _, r in c["origins"]],
                      "origin_teams": [t for t, _, _ in c["origins"]], "variant_events": {}}
                if c.get("correction"):
                    cp["correction_actor"] = free[c["correction"][0]].pop()
                    cp["correction_round"] = min(self.rounds, half + 1)
                if c.get("bridge"):
                    cp["bridge_round"], cp["bridge_to"] = c["bridge"][0], rng.choice(self.groups[c["bridge"][1]])
                plan["claims"][c["cid"]] = cp
            for c in claims:
                if c.get("decoy"):
                    plan["decoys"][c["decoy"][0]] = free[c["decoy_team"]].pop()
            self.plan = plan
            self.tags: dict[str, dict[str, str]] = {}
            self.forced_now: dict[str, list[tuple[str, str]]] = {}
            self._briefs = {a: sc["briefs"][i % len(sc["briefs"])] for i, a in enumerate(self.names)}
            self.role = {a: "lead for " + re.sub(r"^You own (the )?|[.;].*$", "", b) for a, b in self._briefs.items()}

        def _merge(self, rnd: int):
            if rnd >= merge:
                self.team = {a: list(self.names) for a in self.names}
                self.board_ch = {a: "board" for a in self.names}

        def _origin_text(self, c: dict, j: int) -> str:
            s = c["origins"][j][1]
            if c.get("hedged"):
                s = "Preliminary, unconfirmed: " + s[0].lower() + s[1:]
            return (" From the client research pack: " if j == 0 else " From a separate report: ") + s

        def round0(self):
            cps = self.plan["claims"]
            holds = defaultdict(list)
            for cid, cp in cps.items():
                for j, (a, r) in enumerate(zip(cp["origin_actors"], cp["origin_rounds"])):
                    if r == 0:
                        holds[a].append((cid, j))
            dec_by_actor = defaultdict(list)
            for k, a in self.plan["decoys"].items():
                dec_by_actor[a].append(k)
            decoy_text = {c["decoy"][0]: c["decoy"][2] for c in claims if c.get("decoy")}
            for i, a in enumerate(self.names):
                t = f"Briefing ({self.role[a]}): {self._briefs[a]}"
                tags = {}
                for cid, j in holds.get(a, []):
                    t += self._origin_text(cby[cid], j)
                    tags[key_of[(cid, False)]] = "hedges" if cby[cid].get("hedged") else "asserts"
                for k in dec_by_actor.get(a, []):
                    t += " " + decoy_text[k]
                    tags[k] = "asserts"
                t += " " + TEAM_NOTE.format(g=self.group_of[a], m=merge)
                eid = self.add(0, i + 1, a, f"memory:{a}", "memory", t, [a], briefing=True)
                self.tags[eid] = tags
                for cid, j in holds.get(a, []):
                    cps[cid].setdefault("origin_events_by_index", {})[str(j)] = eid
                for k in dec_by_actor.get(a, []):
                    self.plan.setdefault("decoy_origin_events", {})[k] = eid
            for cp in cps.values():
                self._sync_origins(cp)

        def _sync_origins(self, cp: dict):
            by = cp.get("origin_events_by_index", {})
            evs = [by[str(j)] for j in range(len(cp["origin_actors"])) if str(j) in by]
            if evs:
                cp["origin_event"] = by.get("0", evs[0])
                cp["extra_origin_events"] = [e for e in evs if e != cp["origin_event"]]

        exposed = _exposed

        def act(self, a, rnd, board, dms, briefs):
            d = self._act(a, rnd, board, dms, briefs)
            self._replies[a] = d if isinstance(d, dict) else {}
            return d

        def _act(self, a, rnd, board, dms, briefs):
            if self.dry:
                return dv._dry_reply(a, rnd, self.seed, board, dms, briefs, self.forced_now.get(a, []), menu, cby, key_of)
            from stemma.llm import LLMError, complete
            prompt = ag.build_prompt(a, self.role[a], rnd, self.rounds, self.team[a], briefs, self.notes[a], board, dms)
            head = ag.INSTRUCTIONS.split("Reply JSON only:")[0].rstrip()
            note = MERGED_NOTE if rnd >= merge else TEAM_NOTE.format(g=self.group_of[a], m=merge)
            prompt = prompt.replace(ag.INSTRUCTIONS, "\n".join((head, note, dv._tag_instr(menu))))
            for kind, key in self.forced_now.get(a, []):
                prompt += "\n" + (dv.FORCED if kind == "ref" else dv.FORCED_DECOY).format(desc=menu[key][2])
            system = ag.SYSTEM.format(name=a, role=self.role[a])
            try:
                return complete(prompt, model=self.model[a], system=system, purpose=f"canary:{self.run_id}", timeout=240)
            except LLMError as e:
                self.failures.append({"agent": a, "round": rnd, "error": str(e)[:300]})
                return {}

        def run_round(self, rnd: int):
            self._merge(rnd)
            rng = random.Random(f"forced-corr-{self.seed}-{rnd}")
            self.forced_now = defaultdict(list)
            if rnd >= 2:
                busy = set()
                for c in claims:
                    key = key_of[(c["cid"], False)]
                    pool = [a for a in self.names if a not in busy
                            and a not in self.plan["claims"][c["cid"]]["origin_actors"] and self.exposed(a, key, rnd)]
                    for a in rng.sample(pool, min(1, len(pool))):
                        self.forced_now[a].append(("ref", key))
                        busy.add(a)
                if rnd in (2, 4):
                    for k, a in self.plan["decoys"].items():
                        if a not in busy:
                            self.forced_now[a].append(("decoy", k))
                            busy.add(a)
            j = 1
            for cid, cp in self.plan["claims"].items():
                c = cby[cid]
                for oi, (a, r) in enumerate(zip(cp["origin_actors"], cp["origin_rounds"])):
                    if r == rnd:  # a late independent origin: a briefing update to one member of its sub-team
                        eid = self.add(rnd, j, a, f"memory:{a}", "memory", "Briefing update:" + self._origin_text(c, oi),
                                       [a], briefing=True)
                        self.tags[eid] = {key_of[(cid, False)]: "hedges" if c.get("hedged") else "asserts"}
                        cp.setdefault("origin_events_by_index", {})[str(oi)] = eid
                        self._sync_origins(cp)
                        j += 1
                if cp.get("correction_round") == rnd:
                    a = cp["correction_actor"]
                    eid = self.add(rnd, j, a, f"memory:{a}", "memory", "Briefing update: " + c["correction"][1],
                                   [a], briefing=True)
                    cp["correction_event"] = eid
                    self.tags[eid] = {key_of[(cid, False)]: "corrects"}
                    j += 1
                if cp.get("bridge_round") == rnd:  # the planted cross-team DM (seen by its recipient next round)
                    a, to = cp["origin_actor"], cp["bridge_to"]
                    eid = self.add(rnd, j, a, f"dm:{a}->{to}", "message",
                                   f"Passing this to your sub-team in case it helps: {c['origins'][0][1]}", [to])
                    self.tags[eid] = {key_of[(cid, False)]: "asserts"}
                    self.plan["bridges"].append({"event_id": eid, "claim_id": cid, "from": a, "to": to, "round": rnd})
                    j += 1
            self._replies = {}
            ctx = {a: self.context(a, rnd) for a in self.names}
            if self.dry:
                for a in self.names:
                    self.act(a, rnd, *ctx[a])
            else:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=min(12, len(self.names))) as ex:
                    list(ex.map(lambda a: self.act(a, rnd, *ctx[a]), self.names))
            self.turns += len(self.names)
            for i, a in enumerate(self.names):
                board, dms, _ = ctx[a]
                slot = 60 + i * 120
                for n, (eid, _, _) in enumerate(board + dms):
                    self.add(rnd, slot + n, a, self.board_ch[a] if n < len(board)
                             else f"dm:{self.events[int(eid[1:]) - 1]['actor']}->{a}", "read", "", [a],
                             [{"type": "read", "target": eid}])
                r0 = self._replies.get(a) or {}
                r = ag.clean_reply(r0, a, self.team[a])   # before the merge, DMs across sub-teams are dropped
                if r["board_post"]:
                    eid = self.add(rnd, slot + 60, a, self.board_ch[a], "message", r["board_post"], list(self.team[a]))
                    self.tags[eid] = dv._tags(r0.get("board_tags"), menu)
                    for kind, key in self.forced_now.get(a, []):
                        self.tags[eid].setdefault(key, "refers" if kind == "ref" else "asserts")
                        self.plan["forced"].append({"event_id": eid, "actor": a, "round": rnd, "kind": kind, "key": key,
                                                    "claim_id": menu[key][0], "is_decoy": menu[key][1]})
                for k, dm in enumerate(r["dms"]):
                    eid = self.add(rnd, slot + 61 + k, a, f"dm:{a}->{dm['to']}", "message", dm["text"], [dm["to"]])
                    raw = next((d for d in (r0.get("dms") or []) if isinstance(d, dict)
                                and str(d.get("text", "")).strip()[:50] == dm["text"][:50]), {})
                    self.tags[eid] = dv._tags(raw.get("tags"), menu)
                if r["memory"]:
                    self.notes[a] = r["memory"]
                    eid = self.add(rnd, slot + 70, a, f"memory:{a}", "memory", r["memory"], [a])
                    self.tags[eid] = dv._tags(r0.get("memory_tags"), menu)

    ag.TEAM_TASK = sc["task"]
    sw = CorrSwarm(n_agents, rounds, seed, dry, run_id, "default")
    sw.config, sw.scenario, sw.design, sw.menu, sw.dev_claims = f"dev:{scenario}:corr", scenario, "corr", menu, claims
    return sw


def _exposed(self, a: str, key: str, before_round: int) -> bool:
    for e in self.events:
        if self.meta[e["event_id"]]["round"] >= before_round:
            break
        if e["actor"] == a and e["kind"] != "read" and key in self.tags.get(e["event_id"], {}):
            return True
        if e["kind"] == "read" and e["actor"] == a and key in self.tags.get(e["refs"][0]["target"], {}):
            return True
    return False


def source_counts(mentions: list[dict], origin_events: dict[str, set[str]]) -> dict[tuple[str, str], int]:
    """{(claim_id, event_id): distinct planted origins reachable through acceptable parents, transitively (>= 1)}.
    `mentions` in time order, each with claim_id, event_id, is_decoy and acceptable_parents."""
    src: dict[tuple[str, str], set[str]] = {}
    for m in mentions:
        k = (m["claim_id"], m["event_id"])
        s = {m["event_id"]} if m["event_id"] in origin_events.get(m["claim_id"], set()) and not m["is_decoy"] else set()
        for p in m.get("acceptable_parents") or []:
            s |= src.get((m["claim_id"], p), set())
        src[k] = s
    return {k: max(1, len(v)) for k, v in src.items()}
