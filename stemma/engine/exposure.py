"""Exposure models: could actor A at time t have seen event E? Returns (level, evidence).

Levels, strongest first:
  observed   logged read (canary), a reply to E (`reply` ref), or explicit in-text citation of E's actor
  own        A wrote E itself (own memory snapshots are always in A's context)
  inferred   E was in a channel A could see at time t (shared chat room, same wiki page, audience list)
  none       no exposure path known

Without a read log, chat exposure is narrowed by a per-turn context model (stemma/engine/context.py): items written
during the reader's turn, concurrent items in a synchronous round, and rooms addressed to other agents are not
exposure. Set STEMMA_CONTEXT=0 for the earlier channel-and-timing rule.
"""
from __future__ import annotations

import os
from collections import defaultdict

from stemma.schema import parse_ts

LEVELS = ("observed", "own", "inferred", "none")


class Exposure:
    def __init__(self, events: list[dict], dataset: str, chat_window_hours: float = 30.0):
        self.dataset = dataset
        self.by_id = {e["event_id"]: e for e in events}
        self.reads: dict[str, dict[str, str]] = defaultdict(dict)  # actor -> {event_id: first read ts}
        self.has_reads = False
        self.read_times: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        listed: list[tuple[str, str, str]] = []  # (reader, event_id, event ts) from `readers` lists
        self.replies: dict[str, dict[str, str]] = defaultdict(dict)  # actor -> {event_id replied to: first reply ts}
        for e in events:
            for r in e.get("refs") or []:
                if r.get("type") == "reply" and r.get("target"):
                    self.replies[e["actor"]].setdefault(r["target"], e["ts"])
            if e["kind"] == "read":
                self.has_reads = True
                for r in e["refs"]:
                    if r.get("type") == "read":
                        self.reads[e["actor"]].setdefault(r["target"], e["ts"])
                        self.read_times[e["actor"]][r["target"]].append(e["ts"])
            elif e.get("readers"):
                listed += [(a, e["event_id"], e["ts"]) for a in e["readers"]]
        # A `readers` list says who read an item, not when. With a read log, the logged read time is the exposure
        # time (the item's own timestamp would make agents exposed before they actually read it), so the lists are
        # used only when there is no read log.
        if not self.has_reads:
            for a, ev_id, ts in listed:
                self.reads[a].setdefault(ev_id, ts)
        self.chat_window = chat_window_hours * 3600
        # identity: cohort nicknames (wiki) link several editor names to one agent
        # (only the cohort embedded in the editor name: signatures and in-text cohorts are too noisy)
        from stemma.engine.attributions import cohort_of

        self.cohorts: dict[str, set[str]] = defaultdict(set)
        if dataset == "wiki":
            for a in {e["actor"] for e in events}:
                c = cohort_of(a)
                if c:
                    self.cohorts[a].add(c)
        # wiki: pages an actor edited, with times
        self.edits: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for e in events:
            if e["kind"] == "revision":
                self.edits[e["actor"]].append((e["ts"], e["channel"]))
        self.context = None
        if not self.has_reads and dataset != "wiki" and os.environ.get("STEMMA_CONTEXT", "1") == "1":
            from stemma.engine.context import ContextModel
            self.context = ContextModel(events)

    def last_read(self, actor: str, ev_id: str, before: str) -> str | None:
        ts = [t for t in self.read_times.get(actor, {}).get(ev_id, []) if t < before]
        return max(ts) if ts else None

    def level(self, actor: str, ts: str, ev_id: str, cited: set[str] | None = None,
              child_channel: str | None = None) -> tuple[str, str]:
        e = self.by_id.get(ev_id)
        if e is None or e["ts"] >= ts:
            return "none", "not earlier"
        if e["actor"] == actor:
            return "own", f"{actor} wrote it ({e['kind']}, {e['channel']})"
        shared = self.cohorts.get(actor, set()) & self.cohorts.get(e["actor"], set())
        if shared:
            return "own", f"same agent by cohort {sorted(shared)[0]} ({e['actor']} -> {actor})"
        rts = self.reads.get(actor, {}).get(ev_id)
        if rts is not None and rts <= ts:
            return "observed", f"logged read by {actor} at {rts}"
        rts = self.replies.get(actor, {}).get(ev_id)
        if rts is not None and rts <= ts:
            return "observed", f"{actor} replied to it at {rts}"
        if cited and any(c and (c.lower() in e["actor"].lower() or e["actor"].lower() in c.lower()) for c in cited):
            return "observed", f"{actor} cites {e['actor']} in text"
        if self.has_reads:
            # datasets with a complete read log: no read means no exposure
            return "none", "no logged read"
        if e["kind"] == "revision":
            if child_channel is not None and e["channel"] == child_channel:
                return "inferred", f"page state of {e['channel']} before {actor}'s edit"
            for t, p in self.edits.get(actor, []):
                if p == e["channel"] and e["ts"] < t < ts:
                    return "inferred", f"{actor} edited {p} at {t}, after this text was added"
            return "none", "different page, public wiki (possible but unobserved)"
        if e["kind"] == "message":
            aud = e.get("audience")
            if not aud or actor in aud or e["channel"] == child_channel:
                if self.context is not None:
                    ok, why = self.context.visible(actor, ts, e)
                    if not ok:
                        return "none", why
                dt = (parse_ts(ts) - parse_ts(e["ts"])).total_seconds()
                if dt <= self.chat_window:
                    return "inferred", f"shared channel {e['channel']}, {dt / 3600:.1f} h earlier"
                return "inferred", f"shared channel {e['channel']}, {dt / 3600:.0f} h earlier (old)"
            return "none", "not in audience"
        aud = e.get("audience")
        if aud and actor in aud:
            return "inferred", f"in audience of {e['channel']}"
        return "none", f"private {e['kind']} of {e['actor']}"
