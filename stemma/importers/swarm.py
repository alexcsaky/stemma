"""Shared writer for `stemma import`: collect messages, memories, tool activity and model contexts from any log
format, then write one swarm folder in the default (Hugging Face AI Village) layout (docs/design/Q1_INPUT_FORMAT.md).

Importers call `message`, `memory`, `tool` and `context`; `write` does the rest:

- Agents and rooms are collected from what was added; `chat_rooms` gets one row per channel.
- Human (non-agent) speakers are written as `speaker_type: "user"` with a `USER_TALK` event carrying their name, so
  the adapter shows the name and keeps them out of agent audiences.
- Contexts become reads (`context_ids` when the input lists message ids, as in Inspect logs). A context is the list of message texts a model call had in its input. Every earlier
  message (by another speaker) whose text is found in that input is logged as read by the caller at the call time.
  Matching is on normalised text: equal, or contained when the message is at least `MIN_CONTAINED` characters
  (frameworks often prefix a speaker name or wrap the text). Context texts that match no known message are
  returned by `unmatched_contexts` so an importer can add them as messages (for example a task prompt).
- `reply_to` on a message becomes `reply_to_id` in `chat_messages`.
- A tool result is also a context of the agent that called the tool, so a message quoted in it is a read.
- Tool calls and results go to `events.jsonl.gz` as `TOOL_CALL` / `TOOL_RESULT` rows (a Stemma extension the
  adapter reads).
"""
from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from stemma.schema import iso, parse_ts

MIN_CONTAINED = 24
_WS = re.compile(r"\s+")


def norm(text: str) -> str:
    return _WS.sub(" ", (text or "").strip()).lower()


@dataclass
class Message:
    id: str
    ts: str
    actor: str
    text: str
    channel: str
    reply_to: str | None = None
    human: bool = False

    def __post_init__(self):
        self.norm = norm(self.text)


@dataclass
class Swarm:
    swarm_id: str
    agents: dict[str, str | None] = field(default_factory=dict)  # name -> model
    humans: set[str] = field(default_factory=set)
    messages: list[Message] = field(default_factory=list)
    memories: list[dict] = field(default_factory=list)
    tools: list[dict] = field(default_factory=list)
    contexts: list[tuple[str, str, list[str]]] = field(default_factory=list)  # (reader, ts, texts)
    read_ids: list[tuple[str, str, str]] = field(default_factory=list)  # (reader, ts, message id): reads by id
    _ids: set[str] = field(default_factory=set)
    _mem_last: dict[str, str] = field(default_factory=dict)
    _cache: dict = field(default_factory=dict)  # normalised text -> (matching messages, messages checked)

    # ------------------------------------------------------------- adding
    def agent(self, name: str, model: str | None = None) -> None:
        if name not in self.agents or (model and not self.agents[name]):
            self.agents[name] = model
        self.humans.discard(name)

    def message(self, id: str, ts, actor: str, text: str, channel: str = "general", reply_to: str | None = None,
                model: str | None = None, human: bool = False) -> Message | None:
        """Add a chat message; repeated ids are ignored. Returns the message (or None if it was a repeat)."""
        id = str(id)
        if id in self._ids or not (text or "").strip():
            return None
        self._ids.add(id)
        if human and actor not in self.agents:
            self.humans.add(actor)
        else:
            self.agent(actor, model)
        m = Message(id, iso(ts), actor, text, channel, str(reply_to) if reply_to else None, human and actor not in self.agents)
        self.messages.append(m)
        return m

    def memory(self, id: str, ts, actor: str, text: str, model: str | None = None) -> None:
        """Add a memory snapshot; a snapshot identical to the actor's previous one is skipped."""
        if not (text or "").strip() or self._mem_last.get(actor) == text:
            return
        self._mem_last[actor] = text
        self.agent(actor, model)
        self.memories.append({"id": str(id), "agent_id": actor, "created_at": iso(ts), "content": text})

    def tool(self, id: str, ts, actor: str, kind: str, text: str, model: str | None = None) -> None:
        """kind: "call" or "result"."""
        if not (text or "").strip():
            return
        self.agent(actor, model)
        self.tools.append({"id": str(id), "ts": iso(ts), "actor": actor, "kind": kind, "text": text})
        if kind == "result":  # a result that quotes a message (an agent called as a tool answers this way) is a read
            self.context(actor, parse_ts(iso(ts)).timestamp() * 1000 - 0.001, [text])  # just before the result

    def context(self, reader: str, ts, texts: list[str]) -> None:
        """What `reader` had in its input at `ts` (message texts, in order)."""
        texts = [t for t in texts if (t or "").strip()]
        if texts:
            self.contexts.append((reader, iso(ts), texts))

    def context_ids(self, reader: str, ts, ids: list[str]) -> None:
        """Like `context`, for formats whose model inputs carry message ids."""
        t = iso(ts)
        self.read_ids += [(reader, t, str(i)) for i in ids if i]

    def find(self, text: str, before: str | None = None, exclude_actor: str | None = None) -> list[Message]:
        """Messages whose text is found in `text` (see module docstring), optionally only earlier ones."""
        return [m for m in self._matches(norm(text))
                if (before is None or m.ts <= before) and not (exclude_actor and m.actor == exclude_actor)]

    def _matches(self, t: str) -> list[Message]:
        """All messages found in normalised text `t`. Cached per text and extended only with messages added since
        the last lookup, because model histories repeat the same texts call after call."""
        hits, upto = self._cache.get(t, ([], 0))
        if upto < len(self.messages):
            new = [m for m in self.messages[upto:] if m.norm == t or (len(m.norm) >= MIN_CONTAINED and m.norm in t)]
            if new:
                hits = sorted(hits + new, key=lambda m: (m.ts, m.id))
            self._cache[t] = (hits, len(self.messages))
        return hits

    # ------------------------------------------------------------- writing
    def reads(self) -> list[dict]:
        rows, seen = [], set()
        by_id = {m.id: m for m in self.messages}
        for reader, ts, mid in self.read_ids:
            m = by_id.get(mid)
            if m is not None and m.actor != reader and m.ts <= ts and (reader, mid, ts) not in seen:
                seen.add((reader, mid, ts))
                rows.append({"reader_id": reader, "item_id": mid, "item_type": "message", "read_at": ts})
        for reader, ts, texts in self.contexts:
            for text in texts:
                for m in self.find(text, before=ts, exclude_actor=reader):
                    key = (reader, m.id, ts)
                    if key not in seen:
                        seen.add(key)
                        rows.append({"reader_id": reader, "item_id": m.id, "item_type": "message", "read_at": ts})
        return rows

    def write(self, out: Path) -> dict[str, int]:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        sid = self.swarm_id
        agent_rows = [{"id": a, "name": a, "model_string": self.agents[a], "village_id": sid} for a in sorted(self.agents)]
        rooms = sorted({m.channel for m in self.messages} or {"general"})
        msgs, events = [], []
        for m in sorted(self.messages, key=lambda m: (m.ts, m.id)):
            row = {"id": m.id, "room_id": m.channel, "created_at": m.ts, "content": m.text}
            if m.actor in self.agents:
                row |= {"speaker_type": "agent", "agent_speaker_id": m.actor}
            else:
                row |= {"speaker_type": "user", "user_speaker_id": m.actor}
                events.append({"id": f"user-talk:{m.id}", "village_id": sid, "created_at": m.ts,
                               "data": {"actionType": "USER_TALK", "messageId": m.id, "speakerName": m.actor}})
            if m.reply_to:
                row["reply_to_id"] = m.reply_to
            msgs.append(row)
        for t in self.tools:
            events.append({"id": t["id"], "village_id": sid, "created_at": t["ts"],
                           "data": {"actionType": "TOOL_CALL" if t["kind"] == "call" else "TOOL_RESULT",
                                    "agentId": t["actor"], "content": t["text"]}})
        reads = self.reads()
        _gz(out / "agents.jsonl.gz", agent_rows)
        _gz(out / "chat_rooms.jsonl.gz", [{"id": r, "name": r, "village_id": sid} for r in rooms])
        _gz(out / "chat_messages.jsonl.gz", msgs)
        if self.memories:
            _gz(out / "agent_memories.jsonl.gz", sorted(self.memories, key=lambda r: (r["created_at"], r["id"])))
        if events:
            _gz(out / "events.jsonl.gz", sorted(events, key=lambda r: (r["created_at"], r["id"])))
        if reads:
            (out / "reads.jsonl").write_text("".join(json.dumps(r) + "\n" for r in reads))
        return {"agents": len(agent_rows), "humans": len(self.humans), "chat_rooms": len(rooms),
                "chat_messages": len(msgs), "replies": sum(1 for m in msgs if "reply_to_id" in m),
                "agent_memories": len(self.memories), "tool_events": len(self.tools), "reads": len(reads)}


def _gz(path: Path, rows: list[dict]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def window(swarm_folder: Path) -> tuple[str, str]:
    """First and last UTC date in a written swarm folder (for `ingest hf --start/--end`)."""
    with gzip.open(Path(swarm_folder) / "chat_messages.jsonl.gz", "rt", encoding="utf-8") as f:
        ts = sorted(json.loads(ln)["created_at"] for ln in f if ln.strip())
    return (ts[0][:10], ts[-1][:10]) if ts else ("1900-01-01", "2999-12-31")
