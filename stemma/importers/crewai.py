"""CrewAI `output_log_file` logs -> swarm folder.

Input: the file CrewAI writes when a crew is created with `output_log_file`: a JSON array (path ending `.json`,
crewai 0.102 and later) of `{"timestamp", "task_name", "task", "agent", "status": "started"|"completed",
"output"}`, or the text form (`YYYY-MM-DD HH:MM:SS: task_name="..", task="..", agent="..", status=".."`, one entry
per line). Timestamps are local time with no zone, to the second; they are read as UTC.

Mapping (one room per log):
- A "started" entry -> a message by the human "crew" carrying the task description, read by the assigned agent at
  that time (the description is the agent's prompt). Earlier task outputs quoted in the description (CrewAI
  interpolates inputs, and flows often pass one crew's output into the next crew's task) are reads too.
- A "completed" entry -> a message by the agent with the task output, replying to the task message.
- Not in the log: tool calls, delegation between agents, the context CrewAI passes from earlier tasks, and memory
  (CrewAI reports memory only as events). Those need CrewAI's event listeners or OpenTelemetry instead.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from stemma.importers.common import stem
from stemma.importers.swarm import Swarm
from stemma.schema import iso, parse_ts

_TXT = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}): (.*)$')
_KV = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"', re.S)


def load_entries(path: Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        v = json.loads(text)
        return v if isinstance(v, list) else [v]
    except json.JSONDecodeError:
        pass
    entries, cur = [], None
    for ln in text.splitlines():
        m = _TXT.match(ln)
        if m:
            cur = {"timestamp": m.group(1), "_raw": m.group(2)}
            entries.append(cur)
        elif cur is not None:
            cur["_raw"] += "\n" + ln
    for e in entries:
        e.update({k: bytes(v, "utf-8").decode("unicode_escape") if "\\" in v else v for k, v in _KV.findall(e.pop("_raw"))})
    return entries


def to_swarm(path: Path, swarm_id: str | None = None) -> Swarm:
    sw = Swarm(swarm_id or stem(path))
    chan = "crew"
    entries = load_entries(path)
    for e in entries:
        if e.get("agent"):
            sw.agent(str(e["agent"]).strip())
    task_msg: dict[tuple[str, str], str] = {}
    for i, e in enumerate(entries):
        agent = str(e.get("agent") or "agent").strip()
        ts = e.get("timestamp")
        name = e.get("task_name") or f"task{i}"
        if e.get("status") == "started":
            mid = f"{i}:task:{name}"
            sw.message(mid, ts, "crew", str(e.get("task") or ""), chan, human=True)
            task_msg[(agent, name)] = mid
            sw.context_ids(agent, ts, [mid])
            sw.context(agent, ts, [str(e.get("task") or "")])
        elif e.get("status") == "completed":
            started = next((m.ts for m in sw.messages if m.id == task_msg.get((agent, name))), None)
            if started and iso(ts) <= started:  # same second: keep the output after its task
                ts = parse_ts(started).timestamp() * 1000 + 1
            sw.message(f"{i}:output:{name}", ts, agent, str(e.get("output") or ""), chan,
                       reply_to=task_msg.get((agent, name)))
    return sw
