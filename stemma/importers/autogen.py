"""AutoGen AgentChat conversation logs -> swarm folder.

Input (autogen-agentchat 0.4 to 0.7): a `TaskResult` dumped as JSON (`{"messages": [...], "stop_reason": ...}`), a
plain list of messages, JSON Lines of messages (a `run_stream` log), or a team's `save_state()` (`TeamState`, whose
group chat manager holds `message_thread`).

Message fields used: `source` (the speaker), `type`, `content`, `created_at` (0.6.0 and later), `id` (0.6.2 and
later), `target` (HandoffMessage). Without `created_at`, messages get one-second steps from 2000-01-01 in log
order, so times show order only.

Mapping:
- Chat messages (TextMessage, StopMessage, HandoffMessage, ToolCallSummaryMessage, MultiModalMessage text,
  StructuredMessage) -> chat messages by `source`; `user` is a human. One room per log.
- ToolCallRequestEvent / ToolCallExecutionEvent -> tool calls and results of `source`.
- MemoryQueryEvent -> a memory snapshot of `source` (what its memory returned).
- HandoffMessage: the target agent's next message replies to the handoff (`reply_to_id`).
- Not mapped: ThoughtEvent (model reasoning), streaming chunks, selector events, and agents' own model contexts.
- No reads: AgentChat does not log what each model call saw. In RoundRobin, Selector and Swarm teams every
  participant receives every other participant's chat messages, so the adapter's shared-room exposure (all agents
  in the room) matches the framework; it is still inferred, not observed.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from stemma.importers.common import content_text, load_json_or_lines, stem
from stemma.importers.swarm import Swarm

CHAT = {"TextMessage", "StopMessage", "HandoffMessage", "ToolCallSummaryMessage", "MultiModalMessage",
        "StructuredMessage"}
HUMANS = {"user", "human", "user_proxy"}
BASE = datetime(2000, 1, 1, tzinfo=timezone.utc)


def load_messages(path: Path) -> list[dict]:
    rows = load_json_or_lines(path)
    if len(rows) == 1 and isinstance(rows[0], dict):
        top = rows[0]
        if isinstance(top.get("messages"), list):
            return top["messages"]
        if isinstance(top.get("agent_states"), dict):  # TeamState
            for st in top["agent_states"].values():
                if isinstance(st, dict) and isinstance(st.get("message_thread"), list):
                    return st["message_thread"]
            return []
    return [r for r in rows if isinstance(r, dict) and "source" in r]


def to_swarm(path: Path, swarm_id: str | None = None) -> Swarm:
    msgs = load_messages(path)
    sw = Swarm(swarm_id or stem(path))
    chan = "team"
    for m in msgs:  # agents first, so "user" is the only human
        src = str(m.get("source") or "unknown")
        if src.lower() not in HUMANS:
            sw.agent(src)
    pending_handoff: dict[str, str] = {}  # target agent -> handoff message id
    for i, m in enumerate(msgs):
        src = str(m.get("source") or "unknown")
        typ = m.get("type") or "TextMessage"
        ts = m.get("created_at") or BASE + timedelta(seconds=i)
        if isinstance(ts, datetime):
            ts = ts.isoformat()
        mid = str(m.get("id") or f"{i}:{src}")
        if typ == "ToolCallRequestEvent":
            for k, c in enumerate(m.get("content") or []):
                sw.tool(f"{mid}:call{k}", ts, src, "call", f"{c.get('name')}({c.get('arguments')})")
        elif typ == "ToolCallExecutionEvent":
            for k, c in enumerate(m.get("content") or []):
                sw.tool(f"{mid}:result{k}", ts, src, "result",
                        f"{c.get('name') or c.get('call_id')} -> {content_text(c.get('content'))}")
        elif typ == "MemoryQueryEvent":
            sw.memory(f"{mid}:memory", ts, src, "\n".join(content_text(c) for c in m.get("content") or []))
        elif typ in CHAT:
            text = content_text(m.get("content"))
            if typ == "StructuredMessage" and not isinstance(m.get("content"), str):
                text = json.dumps(m.get("content"), ensure_ascii=False)
            human = src.lower() in HUMANS
            sw.message(mid, ts, src, text, chan, reply_to=pending_handoff.pop(src, None), human=human)
            if typ == "HandoffMessage" and m.get("target"):
                pending_handoff[str(m["target"])] = mid
    return sw
