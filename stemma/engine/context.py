"""Per-turn context windows when no read log exists (docs/design/EXPOSURE_NO_READS.md).

Without a read log, "shared channel and earlier timestamp" makes every earlier post on a shared board a possible
source. This module narrows that down from the log's own structure:

- **Turns.** An agent's writes (posts, direct messages, notes) that follow each other within `TURN_GAP` seconds form
  one turn. What the agent could see when writing is fixed when its turn starts, so items written by others during
  its turn are not exposure, and its own posts from the same turn are siblings, not sources.
- **Rounds.** If the turns fall into rounds in which nearly every agent acts once (a synchronous swarm), items written
  by others in the same round are concurrent and cannot have been seen. This is checked against the log: rare
  markers (stemma/engine/markers.py) copied from one agent's post into another's show how soon copying happens; if a
  fair share of those copies land in the same round, same-round items stay visible (agents act in sequence).
- **Room audience.** A room whose name names agents (for example `dm:A01->A04`) is visible to those agents only,
  plus anyone who writes in it. An open room with at least `TEAM_MIN_WRITERS` writers that shares no writer with
  another such room (sub-teams with their own boards) is visible to its own writers only (docs/design/INDEPENDENT_SOURCES.md; STEMMA_ROOM_WRITERS=0 turns this off).
- **Recency.** Each candidate gets a weight that falls with the number of posts in its room between the item and the
  start of the reader's turn (older posts have scrolled out of view), and with the number of the reader's own turns
  since the item appeared.

The weights rank candidate parents; they are not probabilities and are not tuned to any one swarm design.
"""
from __future__ import annotations

import bisect
import math
import os
import re
from collections import defaultdict

from stemma.schema import parse_ts

TURN_GAP = 600.0  # seconds between an agent's writes that start a new turn
WRITE_KINDS = ("message", "memory")
SYNC_SHARE = 0.6  # a round structure counts if the median round holds at least this share of the active agents
SAME_ROUND_SHARE = 0.25  # same-round copies above this share of all cross-agent copies: same-round items are visible
ROOM_SCALE = 24.0  # posts in a shared room after which an item's weight has fallen by 1/e
TURN_SCALE = 3.0
FRESH = 0.9  # weight of an item new since the reader's last turn (STEMMA_CTX_ORDER=fresh_first)  # reader turns since the item after which its weight has fallen by 1/e


TEAM_MIN_WRITERS = 3  # an open room counts as a sub-team's board only with at least this many writers


def team_rooms(writers: dict[str, set[str]], open_rooms: set[str]) -> set[str]:
    """Open rooms (at least TEAM_MIN_WRITERS writers) that share no writer with some other such room: sub-team boards.
    A room everyone writes in (a shared board after the sub-teams merge) shares writers with every room and stays open."""
    big = [r for r in open_rooms if len(writers[r]) >= TEAM_MIN_WRITERS]
    return {r for r in big if any(q != r and not (writers[q] & writers[r]) for q in big)}


def _t(ts: str) -> float:
    return parse_ts(ts).timestamp()


class ContextModel:
    def __init__(self, events: list[dict]):
        writes = sorted((e for e in events if e.get("kind") in WRITE_KINDS and e.get("actor")),
                        key=lambda e: (e["ts"], e["event_id"]))
        self.by_id = {e["event_id"]: e for e in events}
        self.actors = sorted({e["actor"] for e in writes})
        # turns: per actor, list of (start ts, end ts, has a message)
        self.turns: dict[str, list[list]] = defaultdict(list)
        self.turn_of: dict[str, tuple[str, int]] = {}
        for e in writes:
            ts = _t(e["ts"])
            tl = self.turns[e["actor"]]
            if not tl or ts - tl[-1][1] > TURN_GAP:
                tl.append([ts, ts, False])
            tl[-1][1] = ts
            tl[-1][2] |= e["kind"] == "message"
            self.turn_of[e["event_id"]] = (e["actor"], len(tl) - 1)
        self.starts = {a: [t[0] for t in tl] for a, tl in self.turns.items()}
        self._rounds()
        # room audiences named in the room name, plus the room's writers
        names = sorted(self.actors, key=len, reverse=True)
        pat = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(a) for a in names if len(a) >= 2) + r")(?![A-Za-z0-9])") if names else None
        rooms = {e["channel"] for e in writes if e["kind"] == "message"}
        writers: dict[str, set[str]] = defaultdict(set)
        for e in writes:
            if e["kind"] == "message":
                writers[e["channel"]].add(e["actor"])
        self.room_audience: dict[str, set[str] | None] = {}
        for r in rooms:
            named = set(pat.findall(r)) if pat else set()
            self.room_audience[r] = (named | writers[r]) if named else None
        self.team_rooms = team_rooms(writers, {r for r in rooms if self.room_audience[r] is None}) \
            if os.environ.get("STEMMA_ROOM_WRITERS", "1") == "1" else set()
        for r in self.team_rooms:
            self.room_audience[r] = set(writers[r])
        # posts per room in time order, for recency
        self.room_ts: dict[str, list[float]] = defaultdict(list)
        for e in writes:
            if e["kind"] == "message":
                self.room_ts[e["channel"]].append(_t(e["ts"]))
        self.same_round_visible = True
        self.copies = {"same_round": 0, "later": 0}
        if self.synchronous:
            self._calibrate(writes)

    # ------------------------------------------------------------ structure
    def _rounds(self) -> None:
        """Rounds over message-bearing turns. First try idle gaps (a gap between turn starts much longer than the
        typical one ends a round); if that does not give rounds in which agents act about once, fall back to a greedy
        split (a new round starts when an agent that already acted acts again)."""
        seq = sorted((tl[i][0], a, i) for a, tl in self.turns.items() for i in range(len(tl)) if tl[i][2])
        active = len({a for _, a, _ in seq})
        gaps = sorted(seq[k + 1][0] - seq[k][0] for k in range(len(seq) - 1))
        med = gaps[len(gaps) // 2] if gaps else 0.0
        by_gap: list[list] = []
        for k, x in enumerate(seq):
            if not by_gap or x[0] - seq[k - 1][0] > max(5 * med, 60.0):
                by_gap.append([])
            by_gap[-1].append(x)
        greedy: list[list] = []
        for x in seq:
            if not greedy or x[1] in {y[1] for y in greedy[-1]}:
                greedy.append([])
            greedy[-1].append(x)

        def ok(rounds: list[list]) -> bool:
            if active < 3 or len(rounds) < 3:
                return False
            sizes = sorted(len({y[1] for y in r}) for r in rounds)
            repeats = sum(len(r) - len({y[1] for y in r}) for r in rounds)
            return sizes[len(sizes) // 2] >= SYNC_SHARE * active and repeats <= 0.1 * len(seq)
        rounds = by_gap if ok(by_gap) else greedy
        self.synchronous = ok(rounds)
        self.n_rounds = len(rounds)
        self.round_starts = [r[0][0] for r in rounds]
        self.turn_round = {(a, i): k for k, r in enumerate(rounds) for _, a, i in r}

    def round_at(self, ts: float) -> int:
        return max(0, bisect.bisect_right(self.round_starts, ts) - 1)

    def _calibrate(self, writes: list[dict]) -> None:
        """Count rare markers first posted by one agent and next written by another: same round or later round."""
        from stemma.engine.markers import markers, weights

        posts = [e for e in writes if e.get("text")]
        w = weights([e["text"] for e in posts])
        first: dict[str, dict] = {}
        for e in posts:
            for mk in markers(e["text"]):
                if w.get(mk, 0.0) < 2.5 or (mk.startswith("num:") and mk[4:].isdigit() and int(mk[4:]) < 1000):
                    continue
                f = first.setdefault(mk, e)
                if f is e or f["actor"] == e["actor"] or f["kind"] != "message":
                    continue
                aud = self.room_audience.get(f["channel"])
                if aud is not None and e["actor"] not in aud:
                    continue
                same = self.round_at(_t(f["ts"])) == self.round_at(self.turn_start(e["actor"], e["ts"]))
                self.copies["same_round" if same else "later"] += 1
        n = self.copies["same_round"] + self.copies["later"]
        self.same_round_visible = n >= 5 and self.copies["same_round"] / n >= SAME_ROUND_SHARE

    # ------------------------------------------------------------ queries
    def turn_index(self, actor: str, ts: str) -> int | None:
        st = self.starts.get(actor)
        if not st:
            return None
        i = bisect.bisect_right(st, _t(ts)) - 1
        return i if i >= 0 else None

    def turn_start(self, actor: str, ts: str) -> float:
        i = self.turn_index(actor, ts)
        t = _t(ts)
        if i is None:
            return t
        start, end, _ = self.turns[actor][i]
        return start if t <= end + TURN_GAP else t

    def same_turn(self, actor: str, ts_a: str, ts_b: str) -> bool:
        ia, ib = self.turn_index(actor, ts_a), self.turn_index(actor, ts_b)
        return ia is not None and ia == ib and self.turn_start(actor, ts_a) == self.turn_start(actor, ts_b)

    def sibling(self, actor: str, ts: str, ts_own: str) -> bool:
        """Is the actor's own item at `ts_own` a sibling of its write at `ts` (same turn, so not a source)? As in
        `visible`, a long run of writes (continuous chat) is seen as it goes: its earlier lines are not siblings."""
        if _t(ts) - self.turn_start(actor, ts) > TURN_GAP:
            return False
        return self.same_turn(actor, ts, ts_own)

    def visible(self, actor: str, ts: str, e: dict) -> tuple[bool, str]:
        """Could `actor`, writing at `ts`, have had message `e` (by someone else) in its context?"""
        aud = self.room_audience.get(e["channel"])
        if aud is not None and actor not in aud:
            return False, f"{e['channel']} is between {', '.join(sorted(aud))}"
        start = self.turn_start(actor, ts)
        te = _t(e["ts"])
        if _t(ts) - start > TURN_GAP:  # a long run of writes (continuous chat): the reader sees the room as it goes
            start = _t(ts)
        if te >= start:
            return False, f"written during {actor}'s turn"
        if self.synchronous and not self.same_round_visible:
            r = self.round_at(start)
            if self.round_at(te) == r:
                return False, f"same round as {actor}'s turn (concurrent)"
        return True, ""

    def weight(self, actor: str, ts: str, e: dict) -> tuple[float, str]:
        """Recency weight of message `e` in `actor`'s context at `ts` (1.0: posted since the actor's last turn)."""
        start = self.turn_start(actor, ts)
        te = _t(e["ts"])
        room = self.room_ts.get(e["channel"], [])
        between = bisect.bisect_left(room, start) - bisect.bisect_right(room, te)
        st = self.starts.get(actor, [])
        turns_since = max(0, bisect.bisect_left(st, start) - bisect.bisect_right(st, te))
        named = self.room_audience.get(e["channel"]) is not None and e["channel"] not in self.team_rooms
        w = math.exp(-max(0, turns_since - 1) / TURN_SCALE)
        if not named:  # a shared room scrolls; a named (direct) room shows its messages to its members
            w *= math.exp(-max(0, between) / ROOM_SCALE)
        return w, f"{between} later posts in {e['channel']}, {turns_since} turn(s) of {actor} since"


LIFT_RUN = int(os.environ.get("STEMMA_LIFT_RUN", "12"))  # tokens; 8 (parents.VERBATIM_RUN) lowered dev scores
VERBATIM_LIFT = os.environ.get("STEMMA_VERBATIM_LIFT", "1") == "1"


def rank_inferred(m: dict, cands: list[dict], expo) -> list[dict]:
    """Order parent candidates for mention `m` when there is no read log.

    Tiers: the actor's own earlier notes (always in its context); then other agents' items it could see, by score
    times recency weight; then its own earlier posts; then verbatim reuse with no exposure path (grade D). In a swarm
    without rounds (a continuous chat, where an agent sees its own lines in the room) its own earlier posts rank with
    its notes. Corrections prefer a correction source, as with a read log.

    STEMMA_CTX_ORDER=fresh_first puts other agents' items that are new since the actor's last turn before its notes:
    better strict precision (the single source an agent reports is usually what it just read), worse lenient."""
    ctx = expo.context
    if ctx is None:
        return sorted(cands, key=lambda c: (-c["score"], c["parent"]["ts"]))
    own_mem, other, own_msg, rest = [], [], [], []
    for c in cands:
        p = c["parent"]
        if c["level"] == "own" and p["kind"] == "memory":
            own_mem.append(c)
        elif c["level"] == "own":
            own_msg.append(c)
        elif c["level"] in ("observed", "inferred"):
            w = 1.0
            if c["level"] == "inferred" and p.get("kind") == "message":
                w, why = ctx.weight(m["actor"], m["ts"], expo.by_id[p["event_id"]])
                c["why"] = f"{c['why']}; {why}"
            c["weight"] = round(w, 3)
            other.append(c)
        else:
            rest.append(c)
    own_mem.sort(key=lambda c: (c["parent"]["ts"], c["score"]), reverse=True)  # current notes first
    other.sort(key=lambda c: (-(c["score"] * c.get("weight", 1.0)), c["parent"]["ts"]))
    sib = lambda c: ctx.sibling(m["actor"], m["ts"], c["parent"]["ts"])  # same-turn posts are siblings
    own_msg = sorted(own_msg, key=lambda c: (sib(c), -c["score"]))
    rest.sort(key=lambda c: (-c["score"], c["parent"]["ts"]))
    if not ctx.synchronous:
        own_mem = sorted(own_mem + [c for c in own_msg if not sib(c)], key=lambda c: -c["score"])
        own_msg = [c for c in own_msg if sib(c)]
    if os.environ.get("STEMMA_CTX_ORDER", "own_first") == "fresh_first":
        fresh = [c for c in other if c.get("weight", 0.0) >= FRESH]
        own_mem = fresh + own_mem
        other = [c for c in other if c not in fresh]
    if VERBATIM_LIFT:
        # another agent's item the mention copies (a shared run of at least VERBATIM_RUN tokens, longer than any own
        # note's) goes first: the copy shows where the text came from (docs/design/FIX_BATCH_1.md, item 5)
        best_own = max((c.get("run", 0) for c in own_mem), default=0)
        lift = sorted((c for c in other if c.get("run", 0) >= LIFT_RUN and c.get("run", 0) > best_own),
                      key=lambda c: (-c["run"], -c["score"]))[:1]
        if lift:
            own_mem = lift + own_mem
            other = [c for c in other if c not in lift]
    if m["stance"] == "correct":
        corr = [c for c in own_mem + other if c["parent"]["stance"] == "correct"]
        if corr:
            return corr + [c for c in own_mem + other if c not in corr] + own_msg + rest
    return own_mem + other + own_msg + rest
