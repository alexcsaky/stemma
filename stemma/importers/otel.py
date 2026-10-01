"""OpenTelemetry GenAI traces (OTLP JSON) -> swarm folder.

Input: OTLP JSON as written by the Collector's file exporter or sent over OTLP/HTTP JSON (one
`{"resourceSpans": [...]}` object per file or per line), or the flat span objects printed by the Python SDK's
`ConsoleSpanExporter` (`context.span_id`, `parent_id`, `attributes` as a dict), one per line or in a list.

Semantic conventions used (https://opentelemetry.io/docs/specs/semconv/gen-ai/, development status):
- `gen_ai.operation.name`: `chat` / `text_completion` / `generate_content` spans are model calls; `invoke_agent`
  spans name an agent; `execute_tool` spans are tool calls.
- Agent: `gen_ai.agent.name` (else `gen_ai.agent.id`) on the span or its nearest ancestor; else the resource's
  `service.name`. Model: `gen_ai.response.model`, else `gen_ai.request.model`.
- Channel: `gen_ai.conversation.id`, else the trace id.
- Message content (opt-in in the conventions, so often absent): `gen_ai.input.messages` /
  `gen_ai.output.messages` (role + parts) and `gen_ai.system_instructions`; the older `gen_ai.*.message` and
  `gen_ai.choice` span events; and the OpenLLMetry-style `gen_ai.prompt.N.*` / `gen_ai.completion.N.*` attributes.
- Tools: `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result` (opt-in) on `execute_tool` spans, else the
  tool name.

Mapping:
- Output messages of a model call -> chat messages by the agent, at the span's end time.
- Input messages of a model call -> reads: each earlier message whose text is in the input was read by the agent
  at the span's start time. Input texts that match no earlier message are added as messages: by the agent that
  invoked this one when the span sits under another agent's span (agent called as a tool), otherwise by a human
  speaker named by the message's `name`, or "user". Earlier assistant turns in the input that match nothing are
  attributed to the calling agent itself.
- An `invoke_agent` span called from inside another agent's span: its output replies to the request (`reply_to_id`).
- System instructions -> memory snapshots of the agent (one per change).
- Tool calls and results -> tool events.
"""
from __future__ import annotations

import json
from pathlib import Path

from stemma.importers.common import content_text, load_json_or_lines, maybe_json, name_of, role_of, short_id, stem
from stemma.importers.swarm import Swarm

MODEL_OPS = {"chat", "text_completion", "generate_content"}
MEMORY_WRITES = {"create_memory", "update_memory", "upsert_memory"}


def _any(v):
    """OTLP AnyValue -> Python value."""
    if not isinstance(v, dict):
        return v
    for k in ("stringValue", "boolValue", "doubleValue"):
        if k in v:
            return v[k]
    if "intValue" in v:
        return int(v["intValue"])
    if "arrayValue" in v:
        return [_any(x) for x in (v["arrayValue"].get("values") or [])]
    if "kvlistValue" in v:
        return {kv["key"]: _any(kv.get("value")) for kv in (v["kvlistValue"].get("values") or [])}
    if "bytesValue" in v:
        return v["bytesValue"]
    return None


def _attrs(a) -> dict:
    if isinstance(a, dict):
        return dict(a)
    return {kv["key"]: _any(kv.get("value")) for kv in (a or [])}


def _ns(v) -> int:
    """Nanoseconds since the epoch, from an OTLP string/int or an ISO time."""
    if v is None:
        return 0
    if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
        return int(v)
    from stemma.schema import iso, parse_ts
    return int(parse_ts(iso(v)).timestamp() * 1e9)


def _ms(ns: int) -> float:
    return ns / 1e6


def spans_of(path: Path) -> list[dict]:
    """Normalised spans: trace_id, span_id, parent_id, name, start, end (ns), attrs, events, resource."""
    out = []
    for top in load_json_or_lines(path):
        if isinstance(top, dict) and "resourceSpans" in top:
            for rs in top["resourceSpans"] or []:
                res = _attrs((rs.get("resource") or {}).get("attributes"))
                for ss in rs.get("scopeSpans") or rs.get("instrumentationLibrarySpans") or []:
                    for s in ss.get("spans") or []:
                        out.append({
                            "trace_id": s.get("traceId"), "span_id": s.get("spanId"),
                            "parent_id": s.get("parentSpanId") or None, "name": s.get("name"),
                            "start": _ns(s.get("startTimeUnixNano")), "end": _ns(s.get("endTimeUnixNano")),
                            "attrs": _attrs(s.get("attributes")), "resource": res,
                            "events": [{"name": e.get("name"), "time": _ns(e.get("timeUnixNano")),
                                        "attrs": _attrs(e.get("attributes")), "body": _any(e.get("body"))}
                                       for e in s.get("events") or []]})
        elif isinstance(top, dict) and ("context" in top or "span_id" in top):  # ConsoleSpanExporter form
            ctx = top.get("context") or {}
            out.append({
                "trace_id": ctx.get("trace_id") or top.get("trace_id"), "span_id": ctx.get("span_id") or top.get("span_id"),
                "parent_id": top.get("parent_id") or None, "name": top.get("name"),
                "start": _ns(top.get("start_time")), "end": _ns(top.get("end_time")),
                "attrs": _attrs(top.get("attributes")), "resource": _attrs((top.get("resource") or {}).get("attributes")),
                "events": [{"name": e.get("name"), "time": _ns(e.get("timestamp")), "attrs": _attrs(e.get("attributes")),
                            "body": e.get("body")} for e in top.get("events") or []]})
    return out


def _indexed(attrs: dict, prefix: str) -> list[dict]:
    """OpenLLMetry-style flattened messages: prefix.N.role / prefix.N.content."""
    rows: dict[int, dict] = {}
    for k, v in attrs.items():
        if k.startswith(prefix + "."):
            rest = k[len(prefix) + 1:].split(".", 1)
            if rest[0].isdigit() and len(rest) == 2:
                rows.setdefault(int(rest[0]), {})[rest[1]] = v
    return [rows[i] for i in sorted(rows)]


def _messages(span: dict, which: str) -> list[dict]:
    """Input ("input") or output ("output") messages of a span, as dicts with role, text, name, raw."""
    a = span["attrs"]
    key = f"gen_ai.{which}.messages"
    msgs = maybe_json(a.get(key))
    if not msgs:  # the same attribute on an event (e.g. gen_ai.client.inference.operation.details)
        for e in span["events"]:
            v = maybe_json(e["attrs"].get(key))
            if isinstance(v, list) and v:
                msgs = v
                break
    if isinstance(msgs, list) and msgs:
        return [{"role": _role(m), "text": content_text(m), "name": name_of(m), "raw": m} for m in msgs]
    out = []
    if which == "input":  # deprecated per-message events
        for e in span["events"]:
            n = e["name"] or ""
            if n.startswith("gen_ai.") and n.endswith(".message"):
                body = maybe_json(e["body"]) if e["body"] is not None else maybe_json(e["attrs"].get("content"))
                role = n[len("gen_ai."):-len(".message")]
                out.append({"role": role_of({"role": role}), "text": content_text(body), "name": name_of(body), "raw": body})
        if not out:
            out = [{"role": role_of(m), "text": content_text(m.get("content")), "name": m.get("name"), "raw": m}
                   for m in _indexed(a, "gen_ai.prompt")]
    else:
        for e in span["events"]:
            if e["name"] == "gen_ai.choice":
                body = maybe_json(e["body"]) if e["body"] is not None else maybe_json(e["attrs"].get("message") or e["attrs"])
                out.append({"role": "assistant", "text": content_text(body), "name": None, "raw": body})
        if not out:
            out = [{"role": role_of(m) or "assistant", "text": content_text(m.get("content")), "name": m.get("name"), "raw": m}
                   for m in _indexed(a, "gen_ai.completion")]
    return out


def _role(m) -> str:
    """Message role; a message made only of tool responses counts as a tool message whatever its role says
    (Strands sends tool results back as role "user")."""
    parts = m.get("parts") if isinstance(m, dict) else None
    if parts and all(isinstance(p, dict) and p.get("type") in ("tool_call_response", "server_tool_call_response")
                     for p in parts):
        return "tool"
    return role_of(m)


def _tool_calls(msg: dict) -> list[tuple[str | None, str]]:
    """(call id, "name(arguments)") for each tool call in a message (parts form or OpenAI tool_calls form)."""
    raw = msg.get("raw")
    if not isinstance(raw, dict):
        return []
    out = []
    for p in raw.get("parts") or []:
        if isinstance(p, dict) and p.get("type") == "tool_call":
            out.append((p.get("id"), f"{p.get('name')}({_args(p.get('arguments'))})"))
    body = raw.get("message") if isinstance(raw.get("message"), dict) else raw
    for tc in body.get("tool_calls") or []:
        f = tc.get("function") or tc
        out.append((tc.get("id"), f"{f.get('name')}({_args(f.get('arguments'))})"))
    return out


def _args(v) -> str:
    v = maybe_json(v)
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v if v is not None else "")


def to_swarm(path: Path, swarm_id: str | None = None) -> Swarm:
    spans = spans_of(path)
    by_id = {s["span_id"]: s for s in spans}
    sw = Swarm(swarm_id or stem(path))

    def own_agent(s: dict) -> str | None:
        a = s["attrs"]
        return a.get("gen_ai.agent.name") or a.get("gen_ai.agent.id")

    def agent_of(s: dict) -> str:
        cur, seen = s, set()
        while cur is not None and cur["span_id"] not in seen:
            seen.add(cur["span_id"])
            n = own_agent(cur)
            if n:
                return str(n)
            cur = by_id.get(cur["parent_id"])
        return str(s["resource"].get("service.name") or "agent")

    def caller_agent(s: dict) -> str | None:
        """The agent whose span contains this agent's span, if it is a different agent."""
        me = agent_of(s)
        cur = by_id.get(s["parent_id"])
        while cur is not None:
            n = own_agent(cur)
            if n and str(n) != me:
                return str(n)
            cur = by_id.get(cur["parent_id"])
        return None

    def channel_of(s: dict) -> str:
        cur = s
        while cur is not None:
            c = cur["attrs"].get("gen_ai.conversation.id")
            if c:
                return str(c)
            cur = by_id.get(cur["parent_id"])
        return f"trace:{s['trace_id']}"

    def model_of(s: dict) -> str | None:
        a = s["attrs"]
        return a.get("gen_ai.response.model") or a.get("gen_ai.request.model")

    def op(s: dict) -> str:
        a = s["attrs"]
        o = a.get("gen_ai.operation.name")
        if o:
            return str(o)
        if a.get("gen_ai.tool.name"):  # e.g. Pydantic AI's "running tool" spans
            return "execute_tool"
        if any(k.startswith(("gen_ai.prompt.", "gen_ai.completion.")) for k in a) or "gen_ai.input.messages" in a:
            return "chat"
        return ""

    tool_ids = {s["attrs"].get("gen_ai.tool.call.id") for s in spans if op(s) == "execute_tool"} - {None}

    # agents known up front, so input texts by agents are not mistaken for humans
    for s in spans:
        if own_agent(s):
            sw.agent(str(own_agent(s)), model_of(s))
    request_of: dict[str, str] = {}  # invoke_agent span id -> id of the request message it answers
    steps = []
    for s in spans:
        o = op(s)
        if o in MODEL_OPS or o in MEMORY_WRITES or o in ("invoke_agent", "execute_tool", "search_memory"):
            steps.append((s["start"], 0, s))
            steps.append((s["end"], 1, s))
    steps.sort(key=lambda t: (t[0], t[1]))
    for t, phase, s in steps:
        o, agent, chan = op(s), agent_of(s), channel_of(s)
        ts = _ms(t)
        if o == "execute_tool":
            a = s["attrs"]
            name = a.get("gen_ai.tool.name") or s["name"]
            if phase == 0:
                args = a.get("gen_ai.tool.call.arguments", a.get("tool_arguments"))
                if args is None:
                    calls = [c for m in _messages(s, "input") for c in _tool_calls(m)]
                    args = calls[0][1] if calls else ""
                    sw.tool(f"{s['span_id']}:call", ts, agent, "call", args or f"{name}()")
                else:
                    sw.tool(f"{s['span_id']}:call", ts, agent, "call", f"{name}({_args(args)})")
            else:
                res = a.get("gen_ai.tool.call.result", a.get("tool_response"))
                text = content_text(res) if res is not None else "\n".join(m["text"] for m in _messages(s, "output"))
                if text.strip():
                    sw.tool(f"{s['span_id']}:result", ts, agent, "result", f"{name} -> {text}")
            continue
        if o in MEMORY_WRITES or o == "search_memory":
            recs = maybe_json(s["attrs"].get("gen_ai.memory.records"))
            texts = [content_text(r) for r in recs] if isinstance(recs, list) else []
            if phase == 1 and texts:
                if o == "search_memory":
                    sw.context(agent, ts, texts)
                else:
                    store = s["attrs"].get("gen_ai.memory.store.id") or "memory"
                    sw.memory(f"{s['span_id']}:memory", ts, agent, f"[{store}]\n" + "\n".join(texts), model_of(s))
            continue
        if phase == 0:
            sys_text = content_text(s["attrs"].get("gen_ai.system_instructions") or s["attrs"].get("system_prompt"))
            inputs = _messages(s, "input")
            sys_text = sys_text or "\n".join(m["text"] for m in inputs if m["role"] == "system")
            if sys_text:
                sw.memory(f"{s['span_id']}:system", ts, agent, sys_text, model_of(s))
            texts = []
            caller = caller_agent(s) if o == "invoke_agent" else None
            for i, m in enumerate(inputs):
                if m["role"] == "system" or not m["text"].strip():
                    continue
                texts.append(m["text"])  # tool responses count: an agent called as a tool answers in one
                if m["role"] == "tool":
                    continue
                found = sw.find(m["text"], before=_iso(ts))
                if found:
                    if caller and any(x.actor == caller for x in found):  # the request is the caller's own message
                        request_of[s["span_id"]] = [x for x in found if x.actor == caller][-1].id
                    continue
                mid = f"{s['span_id']}:in{i}:{short_id(m['text'])}"
                if m["role"] == "assistant":
                    who, human = (m["name"] or agent), False
                elif caller:
                    who, human = caller, False
                else:
                    who = m["name"] or "user"
                    human = who not in sw.agents
                sw.message(mid, ts - 0.001, who, m["text"], chan, human=human)
                if caller:
                    request_of[s["span_id"]] = mid
            sw.context(agent, ts, texts)
            continue
        outs = _messages(s, "output")
        if o == "invoke_agent" and not outs:
            continue
        for i, m in enumerate(outs):
            for k, (cid, call) in enumerate(_tool_calls(m)):
                if cid not in tool_ids:  # otherwise the execute_tool span logs it
                    sw.tool(f"{s['span_id']}:tc{i}.{k}", ts, agent, "call", call, model_of(s))
            if not m["text"].strip():
                continue
            if o == "invoke_agent" and sw.find(m["text"], exclude_actor=None) and any(
                    x.actor == agent for x in sw.find(m["text"])):
                continue  # the agent's final answer was already logged by its own model-call span
            sw.message(f"{s['span_id']}:out{i}", ts, agent, m["text"], chan,
                       reply_to=_request_for(s, request_of, by_id), model=model_of(s))
    return sw


def _request_for(s: dict, request_of: dict[str, str], by_id: dict) -> str | None:
    cur = s
    while cur is not None:
        if cur["span_id"] in request_of:
            return request_of[cur["span_id"]]
        cur = by_id.get(cur["parent_id"])
    return None


def _iso(ms: float) -> str:
    from stemma.schema import iso
    return iso(ms)
