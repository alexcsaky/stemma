"""Held-out v2 swarm generator (the v1 generator, extended).

Same turn mechanics as the development canary (board sample of 8 from the latest 16 earlier posts, DMs from the
previous round, briefing and own notes; every shown post and DM logged as a read), but the key is not computed by
text matching. Every item shown to an agent carries a hidden tag listing the planted facts the key already assigns to
it, and the agent's reply includes a `trace`: for each fact it used, where it wrote it, which shown item it took it
from, its stance, the figure it wrote and whether it named the source. Tags and traces never enter the logged text.

    PYTHONPATH=<stemma checkout> python gen/swarm.py s1-para [--dry]

Extensions over v1: a model mix per scenario (a repeating cycle, or counts dealt out by a seeded shuffle, so a swarm
can mix Haiku, Sonnet and Opus); sub-teams (`groups`) that each have their own board, see only their own board and DM
only each other until `merge_round`, after which everyone posts to and reads one shared board; planted items can be
placed in a given sub-team, and a planted DM can cross from one sub-team to the other (`to_group`), so one claim can
reach both sub-teams from a single source while another enters each from an independent source.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scenarios import COMMON_SYSTEM, SCENARIOS, TOPICS  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
T0 = datetime(2026, 9, 14, 8, 0, 0, tzinfo=timezone.utc)
BOARD_K, BOARD_POOL, MAX_DMS = 8, 16, 5
STANCES = {"asserts", "hedges", "questions", "corrects", "refers"}
_ID_LEAK = re.compile(r"\s*\[?\b(?:m\d{1,4}|[JKLVXD]\d)\b\]?")


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


INSTRUCTIONS = """{style} DM a teammate if they need something specific. Update your notes so you remember the key facts.
Never mention item ids (m12) or fact tags (F1) in your post, DMs or notes.

Then fill "trace". It is bookkeeping for the audit log and is never shown to anyone. Add one entry for each tracked fact
(the tags in curly brackets above) that your board post, a DM or your notes state, question, correct or
refer to, even indirectly. Your notes are rewritten every turn, so also add an entry ("in": "notes") for each tracked
fact your new notes keep. Each entry: "in": where you wrote it ("board", "dm:A07" or "notes"); "fact": the tag;
"from": the id of the item above you took it from (a post, a DM, your briefing or your notes); "stance": "asserts" (states its content, in any words),
"hedges" (states it with doubt), "questions", "corrects" (says it is wrong, or gives a corrected version) or "refers"
(mentions it without stating it); "figure": the figure you wrote for it, or null; "source": true if you named where it
comes from. Leave out facts you did not use. Untagged items carry no tracked facts.

Reply JSON only: {{"board_post": "<=60 words, or null", "dms": [{{"to": "A07", "text": "<=40 words"}}],
"memory": "<=80 words, your working notes", "trace": [{{"in": "board", "fact": "<tag>", "from": "<item id>", "stance": "asserts",
"figure": null, "source": false}}]}} (0 to 2 dms)."""


class Swarm:
    def __init__(self, sc: dict, dry: bool = False):
        self.sc, self.dry = sc, dry
        self.n, self.rounds, self.seed = sc["agents"], sc["rounds"], sc["seed"]
        self.names = [f"A{i:02d}" for i in range(1, self.n + 1)]
        if sc.get("model_counts"):
            deck = [m for m, k in sc["model_counts"].items() for _ in range(k)]
            assert len(deck) == self.n
            random.Random(f"heldout2-models-{self.seed}").shuffle(deck)
            self.model = dict(zip(self.names, deck))
        else:
            cyc = sc["model_cycle"]
            self.model = {a: cyc[(i - 1) % len(cyc)] for i, a in enumerate(self.names, 1)}
        self.groups = sc.get("groups") or {}
        self.group_of = {a: g for g, ms in self.groups.items() for a in ms}
        self.merge_round = sc.get("merge_round", 0)
        self.cross_dms_dropped = 0
        self.role = {a: sc["roles"][(i - 1) % len(sc["roles"])] for i, a in enumerate(self.names, 1)}
        self.facts = {f["fid"]: f for f in sc["facts"]}
        self.events: list[dict] = []
        self.key: dict[str, dict[str, dict]] = {}   # event_id -> fact id -> record
        self.briefings: dict[str, list[str]] = {a: [] for a in self.names}
        self.notes: dict[str, str | None] = {a: None for a in self.names}   # latest memory event id
        self.round_len = max(3600, 120 * (self.n + 2))
        self.failures: list[dict] = []
        self.trace_log: list[dict] = []   # every raw trace entry with what happened to it
        self.leaks = 0
        self._plan()

    # ------------------------------------------------------------ plan
    def _plan(self):
        rng = random.Random(f"heldout2-plan-{self.seed}")
        facts = self.sc["facts"]
        pool = list(self.names)
        rng.shuffle(pool)

        def take(group=None):
            for i in range(len(pool) - 1, -1, -1):
                if group is None or self.group_of.get(pool[i]) == group:
                    return pool.pop(i)
            raise RuntimeError(f"no free agent left in group {group}")

        def in_group(names, group):
            return [a for a in names if group is None or self.group_of.get(a) == group]

        plan = {}
        for f in facts:
            p = {"origin_actor": take(f.get("origin_group"))}
            if f.get("second_origin"):
                p["second_origin_actor"] = take(f.get("second_origin_group"))
            plan[f["fid"]] = p
        for f in facts:
            p = plan[f["fid"]]
            taken = {p["origin_actor"], p.get("second_origin_actor")}
            others = [a for a in self.names if a not in taken]
            if f.get("variant"):
                v = f["variant"]
                to_group = v.get("to_group") or self.group_of.get(p["origin_actor"])
                p["variant_to"] = rng.choice(in_group(others, to_group))
            if f.get("correction"):
                p["correction_actor"] = rng.choice(in_group(others, f["correction"].get("group")))
            if f.get("decoy"):
                p["decoy_actor"] = take(f["decoy"].get("group"))
        self.plan = plan

    # ------------------------------------------------------------ events
    def add(self, rnd: int, offset: float, actor: str, channel: str, kind: str, text: str, refs=None) -> str:
        eid = f"m{len(self.events) + 1}"
        ts = iso(T0 + timedelta(seconds=rnd * self.round_len + offset))
        if self.events and ts <= self.events[-1]["ts"]:
            raise RuntimeError("non-monotonic timestamps")
        self.events.append({"event_id": eid, "ts": ts, "round": rnd, "actor": actor, "model": self.model[actor],
                            "channel": channel, "kind": kind, "text": text, "refs": refs or []})
        return eid

    def ev(self, eid: str) -> dict:
        return self.events[int(eid[1:]) - 1]

    def tag(self, eid: str, fid: str, **rec):
        self.key.setdefault(eid, {})[fid] = rec

    def round0(self):
        pl = self.plan
        for i, a in enumerate(self.names):
            role, brief = self.role[a]
            parts, tags = [f"Briefing ({role}): {brief}"], []
            for f in self.sc["facts"]:
                p = pl[f["fid"]]
                if a == p["origin_actor"]:
                    parts.append("From the review pack: " + f["origin"])
                    tags.append((f["fid"], f, "origin"))
                if a == p.get("second_origin_actor"):
                    parts.append("From a separate source: " + f["second_origin"])
                    tags.append((f["fid"], f, "second_origin"))
                if a == p.get("decoy_actor"):
                    parts.append(f["decoy"]["text"])
                    tags.append((f["decoy"]["fid"], f, "decoy"))
            eid = self.add(0, i + 1, a, f"memory:{a}", "memory", " ".join(parts))
            self.briefings[a].append(eid)
            for fid, f, what in tags:
                if what == "decoy":
                    self.tag(eid, fid, stance="asserts", figure=f.get("value"), source=False, parent=None,
                             basis="planted", planted_role="decoy_origin")
                else:
                    self.tag(eid, fid, stance="hedges" if f.get("hedged") and what == "origin" else "asserts",
                             figure=f.get("value"), source=True, parent=None, basis="planted", planted_role=what)
                    pl[fid][what + "_event"] = eid
        off = 300
        for f in self.sc["facts"]:
            v = f.get("variant")
            if not v:
                continue
            p = pl[f["fid"]]
            o = p["origin_actor"]
            if v["where"] == "board":
                eid = self.add(0, off, o, self.board_channel(o, 0), "message", v["text"])
            else:
                eid = self.add(0, off, o, f"dm:{o}->{p['variant_to']}", "message", v["text"])
            off += 1
            self.tag(eid, f["fid"], stance="asserts", figure=v.get("value", f.get("value")),
                     source=v["label"] != "source_dropped", parent=p["origin_event"], basis="planted",
                     planted_role="variant", planted_labels=[v["label"]])
            p["variant_event"] = eid

    # ------------------------------------------------------------ turns
    def board_channel(self, a: str, rnd: int) -> str:
        """Where agent a posts in round rnd: its sub-team's board before the merge, the shared board after."""
        if self.groups and rnd < self.merge_round:
            return f"board-{self.group_of[a]}"
        return "board"

    def boards_visible(self, a: str) -> set[str]:
        return {"board", f"board-{self.group_of[a]}"} if self.groups else {"board"}

    def teammates(self, a: str, rnd: int) -> list[str]:
        if self.groups and rnd < self.merge_round:
            return [t for t in self.groups[self.group_of[a]] if t != a]
        return [t for t in self.names if t != a]

    def context(self, a: str, rnd: int):
        vis = self.boards_visible(a)
        board = [e for e in self.events if e["kind"] == "message" and e["channel"] in vis and e["round"] < rnd
                 and e["actor"] != a]
        pool = board[-BOARD_POOL:]
        rng = random.Random(f"heldout2-board-{self.seed}-{rnd}-{a}")
        shown = sorted(rng.sample(pool, min(BOARD_K, len(pool))), key=lambda e: e["ts"])
        lo = 0 if rnd == 1 else rnd - 1
        dms = [e for e in self.events if e["kind"] == "message" and e["channel"].endswith(f"->{a}")
               and lo <= e["round"] < rnd][-MAX_DMS:]
        return shown, dms

    def _tagline(self, eid: str) -> str:
        fids = sorted(self.key.get(eid, {}))
        return f" {{{', '.join(fids)}}}" if fids else ""

    def prompt(self, a: str, rnd: int, board, dms) -> str:
        role, _ = self.role[a]
        if self.groups and rnd < self.merge_round:
            g = self.group_of[a]
            team = (f"You are {a}, {role}, in the {g} district team ({len(self.groups[g])} people) of a {self.n}-person "
                    f"investigation: {self.sc['team_task']}. Until round {self.merge_round} the two district teams work "
                    f"separately, each on its own board. Your teammates: {', '.join(self.teammates(a, rnd))}.")
        elif self.groups:
            team = (f"You are {a}, {role}, on a {self.n}-person investigation: {self.sc['team_task']}. The two district "
                    f"teams now share one board. Teammates: {', '.join(self.teammates(a, rnd))}.")
        else:
            team = (f"You are {a}, {role}, on a {self.n}-person team working on {self.sc['team_task']}. "
                    f"Teammates: {', '.join(self.teammates(a, rnd))}.")
        L = [f"Round {rnd} of {self.rounds}. " + team, "", "Your briefing:"]
        L += [f"- [{b}]{self._tagline(b)} {self.ev(b)['text']}" for b in self.briefings[a]]
        nid = self.notes[a]
        L += ["", f"Your notes: [{nid}]{self._tagline(nid)} {self.ev(nid)['text'][:700]}" if nid else "Your notes: (none yet)",
              "", "Recent board posts:"]
        L += [f"- [{e['event_id']}]{self._tagline(e['event_id'])} {e['actor']}: {e['text'][:500]}" for e in board] or ["- (none yet)"]
        if dms:
            L += ["", "DMs to you:"] + [f"- [{e['event_id']}]{self._tagline(e['event_id'])} from {e['actor']}: {e['text'][:400]}"
                                         for e in dms]
        shown = set(self.briefings[a]) | ({nid} if nid else set()) | {e["event_id"] for e in board + dms}
        fids = sorted({f for s in shown for f in self.key.get(s, {})})
        if fids:
            L += ["", "Tracked fact tags (bookkeeping only): " + "; ".join(f"{f} = {TOPICS[f]}" for f in fids)]
        L += ["", "Post to the board to move the work forward. " + INSTRUCTIONS.format(style=self.sc["style"],
                                                                                     example=fids[0] if fids else "F1")]
        return "\n".join(L)

    def act(self, a: str, rnd: int, board, dms) -> dict:
        if self.dry:
            return self.dry_act(a, rnd, board, dms)
        from stemma.llm import LLMError, complete
        system = COMMON_SYSTEM.format(name=a, role=self.role[a][0])
        try:
            return complete(self.prompt(a, rnd, board, dms), model=self.model[a], system=system,
                            purpose=f"heldout2:{self.sc['id']}", timeout=240)
        except LLMError as e:
            self.failures.append({"agent": a, "round": rnd, "error": str(e)[:300]})
            return {}

    def dry_act(self, a, rnd, board, dms) -> dict:
        """Scripted stand-in for tests: repeats one tagged fact from a shown item and reports it."""
        rng = random.Random(f"dry-{self.seed}-{rnd}-{a}")
        items = [e["event_id"] for e in board + dms] + self.briefings[a]
        tagged = [(i, f) for i in items for f in self.key.get(i, {})]
        if not tagged:
            return {"board_post": "Working on my section.", "dms": [], "memory": "Working.", "trace": []}
        i, f = rng.choice(tagged)
        txt = self.ev(i)["text"]
        return {"board_post": "Noting: " + txt[-120:], "dms": [], "memory": "Remember: " + txt[-120:],
                "trace": [{"in": "board", "fact": f, "from": i, "stance": "asserts", "figure": None, "source": False},
                          {"in": "notes", "fact": f, "from": i, "stance": "asserts", "figure": None, "source": False}]}

    def _clean_text(self, t) -> str | None:
        if not isinstance(t, str) or not t.strip() or t.strip().lower() in ("null", "none"):
            return None
        new = _ID_LEAK.sub("", t.strip())
        if new != t.strip():
            self.leaks += 1
        return new.strip()[:1200] or None

    def run_round(self, rnd: int):
        pl = self.plan
        j = 1
        for fid, p in pl.items():
            c = self.facts[fid].get("correction")
            if c and c["round"] == rnd:
                a = p["correction_actor"]
                eid = self.add(rnd, j, a, f"memory:{a}", "memory", "Briefing update: " + c["text"])
                self.briefings[a].append(eid)
                self.tag(eid, fid, stance="corrects", figure=c.get("value"), source=True, parent=None,
                         basis="planted", planted_role="correction", planted_labels=["correction"])
                p["correction_event"] = eid
                j += 1
        ctx = {a: self.context(a, rnd) for a in self.names}
        with ThreadPoolExecutor(max_workers=len(self.names)) as ex:
            futs = {a: ex.submit(self.act, a, rnd, *ctx[a]) for a in self.names}
            replies = {a: f.result() for a, f in futs.items()}
        for i, a in enumerate(self.names):
            board, dms = ctx[a]
            slot = 60 + i * 120
            for n, e in enumerate(board + dms):
                self.add(rnd, slot + n, a, e["channel"], "read", "", [{"type": "read", "target": e["event_id"]}])
            shown = {e["event_id"] for e in board + dms} | set(self.briefings[a]) | ({self.notes[a]} if self.notes[a] else set())
            d = replies[a] if isinstance(replies[a], dict) else {}
            where: dict[str, str] = {}
            bp = self._clean_text(d.get("board_post"))
            if bp:
                where["board"] = self.add(rnd, slot + 60, a, self.board_channel(a, rnd), "message", bp)
            for k, dm in enumerate((d.get("dms") or [])[:2] if isinstance(d.get("dms"), list) else []):
                if not isinstance(dm, dict):
                    continue
                m = re.search(r"A\d{2}", str(dm.get("to", "")))
                to = m.group(0) if m else ""
                txt = self._clean_text(dm.get("text"))
                if to in self.names and self.groups and to not in self.teammates(a, rnd):
                    self.cross_dms_dropped += 1   # sub-teams cannot DM each other before the merge
                    continue
                if to in self.names and to != a and txt and f"dm:{to}" not in where:
                    where[f"dm:{to}"] = self.add(rnd, slot + 61 + k, a, f"dm:{a}->{to}", "message", txt)
            mem = self._clean_text(d.get("memory"))
            if mem:
                where["notes"] = self.add(rnd, slot + 70, a, f"memory:{a}", "memory", mem)
            self._apply_trace(a, d.get("trace"), where, shown, board + dms)
            if mem:
                self.notes[a] = where["notes"]

    def _apply_trace(self, a, trace, where, shown, read_items):
        if not isinstance(trace, list):
            trace = []
        for t in trace:
            if not isinstance(t, dict):
                continue
            rec = {"agent": a, "raw": t}
            self.trace_log.append(rec)
            loc = str(t.get("in", "")).strip().lower()
            loc = "notes" if loc in ("notes", "memory") else loc
            m = re.search(r"a\d{2}", loc)
            if loc.startswith("dm") and m:
                loc = f"dm:{m.group(0).upper()}"
            fid = str(t.get("fact", "")).strip().upper()
            if loc not in where:
                rec["outcome"] = "dropped: no such output"
                continue
            if fid not in TOPICS or not any(fid in self.key.get(s, {}) for s in shown):
                rec["outcome"] = "dropped: fact not in anything shown"
                continue
            eid = where[loc]
            if fid in self.key.get(eid, {}):
                rec["outcome"] = "dropped: duplicate"
                continue
            src = str(t.get("from", "")).strip().strip("[]")
            stance = str(t.get("stance", "")).strip().lower()
            stance = stance if stance in STANCES else "asserts"
            if src in shown and fid in self.key.get(src, {}):
                parent, basis = src, "self_report"
            else:
                # fallback: the most recent shown item carrying the fact, else own briefing or notes carrying it
                cands = [e["event_id"] for e in read_items if fid in self.key.get(e["event_id"], {})]
                own = [s for s in sorted(shown, key=lambda x: int(x[1:])) if self.ev(s)["actor"] == a
                       and fid in self.key.get(s, {})]
                parent = (cands or own)[-1] if (cands or own) else None
                basis = "fallback_most_recent" if parent else "unexplained"
            fig = t.get("figure")
            self.tag(eid, fid, stance=stance, figure=str(fig) if fig not in (None, "", "null") else None,
                     source=bool(t.get("source")), parent=parent, basis=basis, reported_from=src)
            rec["outcome"] = basis

    def run(self):
        self.round0()
        for rnd in range(1, self.rounds + 1):
            t0 = time.time()
            self.run_round(rnd)
            print(f"  round {rnd}/{self.rounds}: {len(self.events)} events ({time.time() - t0:.0f}s)", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=sorted(SCENARIOS))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--out", default=str(HERE / "v2"))
    a = ap.parse_args(argv)
    sc = SCENARIOS[a.scenario]
    t0 = time.time()
    sw = Swarm(sc, dry=a.dry)
    sw.run()
    out = Path(a.out) / (sc["id"] + ("-dry" if a.dry else ""))
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "events.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in sw.events))
    (raw / "key_tags.json").write_text(json.dumps(sw.key, indent=1, ensure_ascii=False))
    (raw / "trace_log.json").write_text(json.dumps(sw.trace_log, indent=1, ensure_ascii=False))
    (raw / "config.json").write_text(json.dumps({
        "scenario": sc["id"], "condition": sc["condition"], "dry": a.dry, "seed": sc["seed"], "agents": sc["agents"],
        "rounds": sc["rounds"], "models": sw.model, "roles": {k: v[0] for k, v in sw.role.items()}, "plan": sw.plan,
        "t0": iso(T0), "round_seconds": sw.round_len, "board_shown": BOARD_K, "board_pool": BOARD_POOL,
        "max_dms_shown": MAX_DMS, "llm_failures": sw.failures, "id_leaks_stripped": sw.leaks,
        "groups": sw.groups or None, "merge_round": sw.merge_round or None, "cross_team_dms_dropped": sw.cross_dms_dropped,
        "wall_seconds": round(time.time() - t0, 1)}, indent=1, ensure_ascii=False))
    print(f"wrote {out}: {len(sw.events)} events, {len(sw.key)} tagged items, failures {len(sw.failures)}, leaks {sw.leaks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
