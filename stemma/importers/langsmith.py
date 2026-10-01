"""LangSmith / LangGraph run exports -> swarm folder.

Input: runs as a JSON list, JSON Lines, or `{"runs": [...]}`: either merged `Run` objects (what
`Client.list_runs()` returns, serialised) or the ingest records the SDK sends, where each run appears as an
`"operation": "post"` (create) and a `"operation": "patch"` (end time, outputs) record; records with the same
`id` are merged. Times without a zone are UTC.

Run fields used: id, name, run_type (llm, chain, tool, ...), start_time, end_time, inputs, outputs,
parent_run_id, trace_id, extra.metadata (langgraph_node, langgraph_checkpoint_ns, thread_id, ls_model_name).

Message forms handled: LangChain constructor objects (`{"lc": 1, "type": "constructor", "id": [..., "AIMessage"],
"kwargs": {...}}`), plain message dicts (`{"type": "ai", "content", "id", "name"}`), OpenAI-style
(`{"role", "content"}`) and `["user", "text"]` pairs.

Mapping:
- Speaker of an LLM run: the output message's `name` (LangGraph prebuilt agents set it to the agent's name), else
  the outermost `langgraph_node` above the run (a supervisor graph's agent node), else, when that node is a
  generic agent-loop node (model, agent, call_model, llm), the root run's name.
- LLM runs: input messages are reads by the speaker at the run's start (by message id when the messages carry
  ids, else by text); input messages not seen before are added (human ones as the human "user", AI ones as their
  `name` or the speaker); the system prompt is a memory snapshot. The generated message is a chat message at the
  run's end; its id is the message id (LangChain uses `lc_run--<run id>-0`).
- Tool runs: input and output as tool events of the speaker of the enclosing agent.
- Channel: `extra.metadata.thread_id`, else the trace id.
"""
from __future__ import annotations

import json
from pathlib import Path

from stemma.importers.common import content_text, load_json_or_lines, role_of, stem
from stemma.importers.swarm import Swarm

GENERIC_NODES = {"model", "agent", "call_model", "llm", "chatbot", "generate"}


def load_runs(path: Path) -> list[dict]:
    rows = load_json_or_lines(path)
    if len(rows) == 1 and isinstance(rows[0], dict) and isinstance(rows[0].get("runs"), list):
        rows = rows[0]["runs"]
    runs: dict[str, dict] = {}
    for r in rows:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        cur = runs.setdefault(str(r["id"]), {})
        for k, v in r.items():
            if v is not None or k not in cur:
                cur[k] = v
    return list(runs.values())


def _msg(m) -> dict:
    """(role, text, id, name, tool calls) of one message in any LangChain-ish form."""
    if isinstance(m, (list, tuple)) and len(m) == 2 and isinstance(m[0], str):
        return {"role": role_of({"role": m[0]}), "text": content_text(m[1]), "id": None, "name": None, "tool_calls": []}
    if not isinstance(m, dict):
        return {"role": "", "text": content_text(m), "id": None, "name": None, "tool_calls": []}
    body = m.get("kwargs") if isinstance(m.get("kwargs"), dict) else (m.get("data") if isinstance(m.get("data"), dict) else m)
    return {"role": role_of(m), "text": content_text(body.get("content")), "id": body.get("id"),
            "name": body.get("name"), "tool_calls": body.get("tool_calls") or []}


def _inputs(run: dict) -> list[dict]:
    inp = run.get("inputs") or {}
    msgs = inp.get("messages")
    if isinstance(msgs, list) and msgs and isinstance(msgs[0], list):
        msgs = msgs[0]  # one prompt per batch item; LangSmith logs a batch of one
    if isinstance(msgs, list):
        return [_msg(m) for m in msgs]
    return [{"role": "user", "text": content_text(p), "id": None, "name": None, "tool_calls": []}
            for p in inp.get("prompts") or []]


def _outputs(run: dict) -> list[dict]:
    out = run.get("outputs") or {}
    gens = out.get("generations")
    res = []
    if isinstance(gens, list):
        for g in (gens[0] if gens and isinstance(gens[0], list) else gens):
            if isinstance(g, dict):
                res.append(_msg(g["message"]) if g.get("message") else
                           {"role": "assistant", "text": content_text(g.get("text")), "id": None, "name": None, "tool_calls": []})
    elif isinstance(out.get("messages"), list):
        res = [_msg(m) for m in out["messages"][-1:]]
    elif out.get("output") is not None:
        res = [_msg(out["output"]) if isinstance(out["output"], dict) else
               {"role": "assistant", "text": content_text(out["output"]), "id": None, "name": None, "tool_calls": []}]
    return res


def to_swarm(path: Path, swarm_id: str | None = None) -> Swarm:
    runs = load_runs(path)
    by_id = {str(r["id"]): r for r in runs}
    sw = Swarm(swarm_id or stem(path))

    def meta(r: dict) -> dict:
        return ((r.get("extra") or {}).get("metadata") or {}) if isinstance(r.get("extra"), dict) else {}

    def chain(r: dict) -> list[dict]:
        out, seen = [], set()
        while r is not None and str(r["id"]) not in seen:
            seen.add(str(r["id"]))
            out.append(r)
            r = by_id.get(str(r.get("parent_run_id")))
        return out

    def node_agent(r: dict) -> str:
        anc = chain(r)
        nodes = [meta(a).get("langgraph_node") for a in anc if meta(a).get("langgraph_node")]
        top = nodes[-1] if nodes else None
        if top and top not in GENERIC_NODES and not top.startswith("__"):
            return str(top)
        return str(anc[-1].get("name") or "agent")

    def channel(r: dict) -> str:
        for a in chain(r):
            t = meta(a).get("thread_id") or meta(a).get("session_id") or meta(a).get("conversation_id")
            if t:
                return f"thread:{t}"
        return f"trace:{r.get('trace_id') or chain(r)[-1]['id']}"

    def model(r: dict) -> str | None:
        m = meta(r)
        if m.get("ls_model_name"):
            return m["ls_model_name"]
        params = (r.get("extra") or {}).get("invocation_params") or {}
        return params.get("model") or params.get("model_name")

    llm_agent: dict[str, str] = {}
    for r in runs:
        if r.get("run_type") == "llm":
            outs = _outputs(r)
            name = next((o["name"] for o in outs if o["name"]), None)
            llm_agent[str(r["id"])] = str(name) if name else node_agent(r)
            sw.agent(llm_agent[str(r["id"])], model(r))
    steps = []
    for r in runs:
        if r.get("run_type") in ("llm", "tool"):
            steps.append((r.get("start_time") or "", 0, r))
            steps.append((r.get("end_time") or r.get("start_time") or "", 1, r))
    steps.sort(key=lambda t: (_t(t[0]), t[1]))
    for t, phase, r in steps:
        if not t:
            continue
        chan = channel(r)
        if r.get("run_type") == "tool":
            # the agent whose turn called the tool: the speaker of the latest LLM run in the same trace and node chain
            who = _tool_agent(r, runs, llm_agent, node_agent)
            if phase == 0:
                inp = (r.get("inputs") or {})
                arg = inp.get("input", inp)
                sw.tool(f"{r['id']}:call", _t(t), who, "call",
                        f"{r.get('name')}({arg if isinstance(arg, str) else json.dumps(arg, ensure_ascii=False)})")
            else:
                res = "\n".join(o["text"] for o in _outputs(r) if o["text"])
                if res or r.get("error"):
                    sw.tool(f"{r['id']}:result", _t(t), who, "result", f"{r.get('name')} -> {res or 'error: ' + str(r['error'])}")
            continue
        who = llm_agent[str(r["id"])]
        if phase == 0:
            ids, texts = [], []
            for i, m in enumerate(_inputs(r)):
                if not m["text"].strip():
                    continue
                if m["role"] == "system":
                    sw.memory(f"{r['id']}:system", _t(t), who, m["text"], model(r))
                    continue
                if m["role"] == "tool":
                    texts.append(m["text"])
                    continue
                mid = str(m["id"]) if m["id"] else None
                if mid:
                    ids.append(mid)
                else:
                    texts.append(m["text"])
                if (mid and mid in sw._ids) or (not mid and sw.find(m["text"], before=_iso(t))):
                    continue
                new_id = mid or f"{r['id']}:in{i}"
                if m["role"] == "assistant":
                    sw.message(new_id, _t(t) - 0.001, str(m["name"] or who), m["text"], chan)
                else:
                    sw.message(new_id, _t(t) - 0.001, str(m["name"] or "user"), m["text"], chan, human=True)
            sw.context_ids(who, _t(t), ids)
            sw.context(who, _t(t), texts)
            continue
        for k, o in enumerate(_outputs(r)):
            for c in o["tool_calls"]:
                if not any(x.get("run_type") == "tool" and (x.get("extra") or {}).get("tool_call_id") == c.get("id") for x in runs):
                    sw.tool(f"{r['id']}:tc:{c.get('id')}", _t(t), who, "call",
                            f"{c.get('name')}({json.dumps(c.get('args'), ensure_ascii=False)})")
            if o["text"].strip():
                sw.message(str(o["id"] or f"lc_run--{r['id']}-{k}"), _t(t), who, o["text"], chan, model=model(r))
    return sw


def _tool_agent(r: dict, runs: list[dict], llm_agent: dict[str, str], node_agent) -> str:
    own = node_agent(r)
    if own in set(llm_agent.values()):  # the tool ran inside a named agent's node
        return own
    st = r.get("start_time") or ""
    before = [x for x in runs if x.get("run_type") == "llm" and x.get("trace_id") == r.get("trace_id")
              and (x.get("end_time") or "") <= st]
    if before:
        last = max(before, key=lambda x: x.get("end_time") or "")
        return llm_agent[str(last["id"])]
    return node_agent(r)


def _t(s) -> float:
    """Epoch milliseconds of a LangSmith time (ISO, zone optional; naive times are UTC)."""
    from stemma.schema import iso, parse_ts
    return parse_ts(iso(s)).timestamp() * 1000 if s else 0.0


def _iso(s) -> str:
    from stemma.schema import iso
    return iso(_t(s))
