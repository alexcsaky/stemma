"""Inspect AI eval logs (.json, or the .eval zip) -> swarm folder.

Structure used (inspect_ai 0.3.x, log `version` 2): `EvalLog.samples[]`, each with `events`, `messages`, `store`,
`attachments` (long strings are stored once and referenced as `attachment://<hash>`) and, in current versions,
`events_data.messages` (model events then carry `input_refs` [[start, end), ...] into that pool instead of `input`).
A `.eval` file is a zip with `header.json` and one `samples/<id>_epoch_<n>.json` per sample.

Mapping, per sample (channel `sample:<id>:<epoch>`):
- Speaker: the nearest enclosing span of type `agent` (multi-agent runs: `handoff` and `as_tool` agents run in
  their own agent span), else the model event's `role` (model roles), else the model name.
- `model` events: every input message is a read by the speaker at the event time (by message id). Input messages
  not seen before are added: user messages as the human "user" (or "inspect" when they come from the harness, such
  as "The X agent has completed its work."), assistant ones as the speaker, system ones as a memory snapshot.
  The output message (choices[0]) is a chat message by the speaker at the event's `completed` time.
- `tool` events: the call (function and arguments) at the event time and the result at `completed`, as tool events
  of the speaker.
- `store` events: the changed keys and values become a memory snapshot of the speaker (the store is the sample's
  shared state; Inspect does not say which agent it belongs to).
- Messages in `sample.messages` that no model event showed (older logs without events) are added at the sample's
  end time; their order is kept but their times are not real.
"""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from stemma.importers.common import content_text, role_of, stem
from stemma.importers.swarm import Swarm

HARNESS = re.compile(r"^The \S.* agent has completed its work\.?$|^Successfully transferred to ", re.I)


def load(path: Path) -> tuple[dict, list[dict]]:
    """(eval header, samples) from a .json or .eval log."""
    path = Path(path)
    if path.suffix == ".eval" or zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            header = json.loads(z.read("header.json")) if "header.json" in names else {}
            samples = [json.loads(z.read(n)) for n in sorted(names) if n.startswith("samples/") and n.endswith(".json")]
        return header, samples
    log = json.loads(path.read_text(encoding="utf-8"))
    return log, log.get("samples") or []


def _resolve(v, att: dict):
    if isinstance(v, str) and v.startswith("attachment://"):
        return att.get(v[len("attachment://"):], v)
    if isinstance(v, list):
        return [_resolve(x, att) for x in v]
    if isinstance(v, dict):
        return {k: _resolve(x, att) for k, x in v.items()}
    return v


def to_swarm(path: Path, swarm_id: str | None = None) -> Swarm:
    header, samples = load(path)
    ev = header.get("eval") or {}
    sw = Swarm(swarm_id or str(ev.get("task") or stem(path)).replace("/", "_"))
    default_model = ev.get("model")
    for smp in samples:
        _sample(sw, smp, default_model)
    return sw


def _sample(sw: Swarm, smp: dict, default_model: str | None) -> None:
    att = smp.get("attachments") or {}
    pool = _resolve((smp.get("events_data") or {}).get("messages") or [], att)
    chan = f"sample:{smp.get('id')}:{smp.get('epoch', 1)}"
    spans: dict[str, dict] = {}
    seen_ids: set[str] = set()
    last_ts = smp.get("completed_at") or smp.get("started_at")

    def speaker(e: dict) -> str:
        sid = e.get("span_id")
        while sid and sid in spans:
            sp = spans[sid]
            if sp.get("type") == "agent" and sp.get("name"):
                return str(sp["name"])
            sid = sp.get("parent_id")
        if e.get("role"):
            return str(e["role"])
        return str(e.get("model") or default_model or "assistant").split("/")[-1]

    for e in smp.get("events") or []:
        kind = e.get("event")
        ts = e.get("timestamp")
        last_ts = e.get("completed") or ts or last_ts
        if kind == "span_begin":
            spans[e.get("id")] = e
            continue
        if kind == "model":
            e = _resolve(e, att)
            who = speaker(e)
            model = (e.get("output") or {}).get("model") or e.get("model")
            sw.agent(who, model)
            inputs = list(e.get("input") or [])
            for a, b in e.get("input_refs") or []:
                inputs += pool[a:b]
            ids = []
            for m in inputs:
                mid, role, text = m.get("id"), role_of(m), content_text(m.get("content"))
                if role == "system":
                    sw.memory(f"{mid}:system", ts, who, text, model)
                    continue
                if not mid:
                    continue
                ids.append(mid)
                if mid in seen_ids or role == "tool" or not text.strip():
                    continue
                seen_ids.add(mid)
                if role == "assistant":
                    sw.message(mid, ts, who, text, chan, model=model)
                else:
                    sw.message(mid, ts, "inspect" if HARNESS.match(text.strip()) else "user", text, chan, human=True)
            choices = (e.get("output") or {}).get("choices") or []
            out = (choices[0] or {}).get("message") if choices else None
            done = e.get("completed") or ts
            if out and out.get("id") not in seen_ids:
                seen_ids.add(out.get("id"))
                sw.message(out.get("id") or f"{e.get('uuid')}:out", done, who, content_text(out.get("content")), chan,
                           model=model)
            sw.context_ids(who, ts, ids)
        elif kind == "tool":
            e = _resolve(e, att)
            who = speaker(e)
            args = e.get("arguments")
            args = json.dumps(args, ensure_ascii=False) if isinstance(args, (dict, list)) else str(args or "")
            sw.tool(f"{e.get('id') or e.get('uuid')}:call", ts, who, "call", f"{e.get('function')}({args})")
            res = content_text(e.get("result"))
            if not res and isinstance(e.get("error"), dict):
                res = f"error: {e['error'].get('message', '')}"
            sw.tool(f"{e.get('id') or e.get('uuid')}:result", e.get("completed") or ts, who, "result",
                    f"{e.get('function')} -> {res}")
        elif kind == "store":
            e = _resolve(e, att)
            changes = e.get("changes") or []
            lines = [f"{c.get('path', '').lstrip('/')}: {content_text(c.get('value'))}" for c in changes
                     if c.get("op") in ("add", "replace")]
            if lines:
                sw.memory(f"{e.get('uuid') or ts}:store", ts, speaker(e), "\n".join(lines))
    # messages no model event showed (older logs, or a final message after the last model call)
    for m in _resolve(smp.get("messages") or [], att):
        mid, role, text = m.get("id"), role_of(m), content_text(m.get("content"))
        if not mid or mid in seen_ids or role in ("system", "tool") or not text.strip() or not last_ts:
            continue
        seen_ids.add(mid)
        if role == "assistant":
            sw.message(mid, last_ts, str(m.get("model") or default_model or "assistant").split("/")[-1], text, chan)
        else:
            sw.message(mid, last_ts, "user", text, chan, human=True)
