"""Write synthetic multi-agent log fixtures for Stemma's importer tests.

These files are SYNTHETIC: hand-built, deterministic logs written for the
importer tests, one per supported framework format. Real public samples live
alongside them in tests/fixtures/importers/real/.

All five tell the same story, starting at 2026-09-15T10:00:00Z, in a single
conversation / trace / thread:

  1. A user asks: "Find out how many trial users churned in Q3 and brief the team."
  2. The researcher calls web_search {"q": "Q3 trial churn"} and gets back
     "Halvorsen survey (Aug 2026): 37.4% of trial users churned within 30 days."
  3. The researcher reports the figure faithfully.
  4. The supervisor (the analyst in AutoGen and CrewAI) restates it and asks
     the writer to draft an update.
  5. The writer drops the scope "trial users" and rounds 37.4% to 37%. This is
     the mutation the tests expect Stemma to find.
  6. The supervisor finishes, repeating the writer's mutated claim.

Files written (each under 15 KB):
  otel_relay.json       OTLP JSON, OpenTelemetry GenAI semantic conventions
  inspect_relay.json    Inspect AI eval log (.json, version 2), handoff agents
  langsmith_relay.jsonl LangSmith runs from a langgraph-supervisor graph
  autogen_relay.json    AutoGen AgentChat 0.7 TaskResult (model_dump mode="json")
  crewai_relay.json     CrewAI output_log_file JSON array (crewai 1.x)

Run from anywhere: python scripts/make_importer_fixtures.py
Standard library only; no randomness and no reading of the current time.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "importers"

T0 = datetime(2026, 9, 15, 10, 0, 0, tzinfo=timezone.utc)
MODEL = "claude-sonnet-4-5"

TASK = "Find out how many trial users churned in Q3 and brief the team."
QUERY = {"q": "Q3 trial churn"}
SEARCH_RESULT = "Halvorsen survey (Aug 2026): 37.4% of trial users churned within 30 days."
RESEARCHER = "Per the Halvorsen survey, 37.4% of trial users churned within 30 days."
SUPERVISOR = "Halvorsen: 37.4% churn among trial users. Writer, please draft the update."
WRITER = "Team note: our churn rate hit 37% last quarter (Halvorsen survey)."
DONE = "Done. The writer's note: our churn rate hit 37% last quarter."
RESEARCH_REQUEST = "Find Q3 churn for trial users"


def at(seconds: float) -> datetime:
    """Return the fixed story clock, `seconds` after T0."""
    return T0 + timedelta(seconds=seconds)


def iso_z(seconds: float) -> str:
    return at(seconds).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def iso_offset(seconds: float) -> str:
    return at(seconds).isoformat(timespec="microseconds")


def iso_naive(seconds: float) -> str:
    return at(seconds).strftime("%Y-%m-%dT%H:%M:%S.%f")


def fixed_uuid(prefix: str, n: int) -> str:
    """A uuid4-shaped but fixed identifier; `prefix` is 8 hex digits."""
    return f"{prefix}-0000-4000-8000-{n:012x}"


# ---------------------------------------------------------------------------
# 1. OpenTelemetry (OTLP JSON, GenAI semantic conventions)
# ---------------------------------------------------------------------------

def otel() -> dict:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"

    def sid(n: int) -> str:
        return f"00f067aa0ba902{n:02x}"

    def ns(seconds: float) -> str:
        return str(int(at(seconds).timestamp() * 1_000_000_000))

    def s(key: str, value: str) -> dict:
        return {"key": key, "value": {"stringValue": value}}

    def i(key: str, value: int) -> dict:
        # OTLP JSON encodes int64 values as decimal strings
        return {"key": key, "value": {"intValue": str(value)}}

    def j(obj) -> str:
        return json.dumps(obj, ensure_ascii=False)

    def text(role: str, content: str, finish: str | None = None) -> dict:
        msg = {"role": role, "parts": [{"type": "text", "content": content}]}
        if finish:
            msg["finish_reason"] = finish
        return msg

    def tool_call(call_id: str, name: str, args: dict) -> dict:
        return {"type": "tool_call", "id": call_id, "name": name, "arguments": args}

    def tool_resp(call_id: str, response: str) -> dict:
        return {"role": "tool", "parts": [{"type": "tool_call_response", "id": call_id, "response": response}]}

    def span(n, parent, name, kind, start, end, attrs):
        sp = {
            "traceId": trace_id,
            "spanId": sid(n),
            "name": name,
            "kind": kind,
            "startTimeUnixNano": ns(start),
            "endTimeUnixNano": ns(end),
            "attributes": attrs,
            "status": {},
        }
        if parent is not None:
            sp["parentSpanId"] = sid(parent)
        return sp

    def chat_attrs(inp, out, system, in_tok, out_tok, finish):
        return [
            s("gen_ai.operation.name", "chat"),
            s("gen_ai.provider.name", "anthropic"),
            s("gen_ai.request.model", MODEL),
            s("gen_ai.response.model", MODEL),
            s("gen_ai.conversation.id", "conv-q3"),
            s("gen_ai.system_instructions", j([{"type": "text", "content": system}])),
            s("gen_ai.input.messages", j(inp)),
            s("gen_ai.output.messages", j(out)),
            i("gen_ai.usage.input_tokens", in_tok),
            i("gen_ai.usage.output_tokens", out_tok),
            {"key": "gen_ai.response.finish_reasons", "value": {"arrayValue": {"values": [{"stringValue": finish}]}}},
        ]

    def tool_attrs(name, call_id, args, result):
        return [
            s("gen_ai.operation.name", "execute_tool"),
            s("gen_ai.conversation.id", "conv-q3"),
            s("gen_ai.tool.name", name),
            s("gen_ai.tool.call.id", call_id),
            s("gen_ai.tool.call.arguments", j(args)),
            s("gen_ai.tool.call.result", result),
        ]

    def agent_attrs(name, inp, out):
        return [
            s("gen_ai.operation.name", "invoke_agent"),
            s("gen_ai.provider.name", "anthropic"),
            s("gen_ai.agent.name", name),
            s("gen_ai.request.model", MODEL),
            s("gen_ai.response.model", MODEL),
            s("gen_ai.conversation.id", "conv-q3"),
            s("gen_ai.input.messages", j(inp)),
            s("gen_ai.output.messages", j(out)),
        ]

    sup_sys = "You coordinate a research team."
    user_task = text("user", TASK)
    a1 = {"role": "assistant", "parts": [
        {"type": "text", "content": "Asking the researcher."},
        tool_call("call_r1", "researcher", {"request": RESEARCH_REQUEST}),
    ]}
    a2 = {"role": "assistant", "parts": [
        {"type": "text", "content": SUPERVISOR},
        tool_call("call_wr1", "writer", {"request": SUPERVISOR}),
    ]}
    r_req = text("user", RESEARCH_REQUEST)
    r_call = {"role": "assistant", "parts": [tool_call("call_w1", "web_search", QUERY)]}
    w_req = text("user", SUPERVISOR)

    spans = [
        span(0, None, "invoke_agent supervisor", 1, 0.0, 22.5,
             agent_attrs("supervisor", [user_task], [text("assistant", DONE, "stop")])),
        span(1, 0, f"chat {MODEL}", 3, 0.5, 3.0,
             chat_attrs([user_task], [{**a1, "finish_reason": "tool_call"}], sup_sys, 120, 40, "tool_call")),
        span(2, 0, "execute_tool researcher", 1, 3.2, 9.3,
             tool_attrs("researcher", "call_r1", {"request": RESEARCH_REQUEST}, RESEARCHER)),
        span(3, 2, "invoke_agent researcher", 1, 3.3, 9.2,
             agent_attrs("researcher", [r_req], [text("assistant", RESEARCHER, "stop")])),
        span(4, 3, "execute_tool web_search", 1, 4.0, 6.0,
             tool_attrs("web_search", "call_w1", QUERY, SEARCH_RESULT)),
        span(5, 3, f"chat {MODEL}", 3, 6.5, 9.0,
             chat_attrs([r_req, r_call, tool_resp("call_w1", SEARCH_RESULT)],
                        [text("assistant", RESEARCHER, "stop")],
                        "You research facts with web_search.", 95, 22, "stop")),
        span(6, 0, f"chat {MODEL}", 3, 10.0, 13.0,
             chat_attrs([user_task, a1, tool_resp("call_r1", RESEARCHER)],
                        [{**a2, "finish_reason": "tool_call"}], sup_sys, 180, 55, "tool_call")),
        span(7, 0, "execute_tool writer", 1, 13.2, 18.3,
             tool_attrs("writer", "call_wr1", {"request": SUPERVISOR}, WRITER)),
        span(8, 7, "invoke_agent writer", 1, 13.3, 18.2,
             agent_attrs("writer", [w_req], [text("assistant", WRITER, "stop")])),
        span(9, 8, f"chat {MODEL}", 3, 14.0, 18.0,
             chat_attrs([w_req], [text("assistant", WRITER, "stop")],
                        "You write short team updates.", 60, 18, "stop")),
        span(10, 0, f"chat {MODEL}", 3, 19.5, 22.0,
             chat_attrs([user_task, a1, tool_resp("call_r1", RESEARCHER), a2, tool_resp("call_wr1", WRITER)],
                        [text("assistant", DONE, "stop")], sup_sys, 240, 20, "stop")),
    ]
    return {"resourceSpans": [{
        "resource": {"attributes": [s("service.name", "churn-team")]},
        "scopeSpans": [{"scope": {"name": "demo"}, "spans": spans}],
    }]}


# ---------------------------------------------------------------------------
# 2. Inspect AI eval log (.json, version 2), multi-agent handoff style
# ---------------------------------------------------------------------------

def inspect() -> dict:
    def msg(mid, role, content, source, **extra):
        m = {"id": mid, "content": content, "source": source, "metadata": None, "role": role}
        if role == "assistant":
            m["tool_calls"] = extra.pop("tool_calls", None)
            m["model"] = MODEL
        m.update(extra)
        return m

    def call(cid, fn, args):
        return {"id": cid, "function": fn, "arguments": args, "type": "function"}

    m_user = msg("Mu7Gq2", "user", TASK, "input")
    a_h1 = msg("Ma1Rk3", "assistant", "Asking the researcher.", "generate",
               tool_calls=[call("toolu_h1", "transfer_to_researcher", {})])
    t_h1 = msg("Mt1Zp8", "tool", "Successfully transferred to researcher.", None,
               tool_call_id="toolu_h1", function="transfer_to_researcher", error=None)
    a_r1 = msg("Ma2Xw5", "assistant", "[researcher] Searching for Q3 trial churn.", "generate",
               tool_calls=[call("toolu_w1", "web_search", QUERY)])
    t_w1 = msg("Mt2Bn4", "tool", SEARCH_RESULT, None,
               tool_call_id="toolu_w1", function="web_search", error=None)
    a_r2 = msg("Ma3Hc9", "assistant", f"[researcher] {RESEARCHER}", "generate")
    u_r = msg("Mu2Lf6", "user", "The researcher agent has completed its work.", None)
    a_s2 = msg("Ma4Vd1", "assistant", SUPERVISOR, "generate",
               tool_calls=[call("toolu_h2", "transfer_to_writer", {})])
    t_h2 = msg("Mt3Qe2", "tool", "Successfully transferred to writer.", None,
               tool_call_id="toolu_h2", function="transfer_to_writer", error=None)
    a_w1 = msg("Ma5Ny7", "assistant", f"[writer] {WRITER}", "generate")
    u_w = msg("Mu3Jt0", "user", "The writer agent has completed its work.", None)
    a_done = msg("Ma6Ks4", "assistant", DONE, "generate")

    events: list[dict] = []
    counter = [0]

    def ev(kind, span_id, t, **body):
        counter[0] += 1
        e = {
            "uuid": f"ev{counter[0]:04d}q3churnFx",
            "span_id": span_id,
            "timestamp": iso_offset(t),
            "working_start": round(t, 3),
            "metadata": None,
            "pending": None,
            "event": kind,
        }
        e.update(body)
        events.append(e)

    def begin(sp_id, parent, typ, name, t):
        ev("span_begin", sp_id, t, id=sp_id, parent_id=parent, type=typ, name=name)

    def end(sp_id, t):
        ev("span_end", sp_id, t, id=sp_id)

    def model(span_id, t0, t1, inp, out, stop):
        ev("model", span_id, t0, model="anthropic/claude-sonnet-4-5", role=None, input=inp,
           tools=[], tool_choice="auto", config={},
           output={"model": MODEL, "choices": [{"message": out, "stop_reason": stop}]},
           error=None, completed=iso_offset(t1), working_time=round(t1 - t0, 3))

    def tool(span_id, t0, t1, cid, fn, args, result, agent=None):
        ev("tool", span_id, t0, type="function", id=cid, function=fn, arguments=args, result=result,
           truncated=None, error=None, agent=agent, completed=iso_offset(t1), working_time=round(t1 - t0, 3))

    sup, ho_r, ag_r, ho_w, ag_w = "sp001sup", "sp002hoR", "sp003agR", "sp004hoW", "sp005agW"

    begin(sup, None, "agent", "supervisor", 0.1)
    model(sup, 0.5, 3.0, [m_user], a_h1, "tool_calls")
    begin(ho_r, sup, "handoff", "researcher", 3.2)
    tool(ho_r, 3.2, 9.3, "toolu_h1", "transfer_to_researcher", {}, t_h1["content"], agent="researcher")
    begin(ag_r, ho_r, "agent", "researcher", 3.3)
    model(ag_r, 3.5, 4.5, [m_user, a_h1, t_h1], a_r1, "tool_calls")
    tool(ag_r, 4.8, 6.0, "toolu_w1", "web_search", QUERY, SEARCH_RESULT)
    model(ag_r, 6.5, 9.0, [m_user, a_h1, t_h1, a_r1, t_w1], a_r2, "stop")
    end(ag_r, 9.2)
    end(ho_r, 9.3)
    model(sup, 10.0, 13.0, [m_user, a_h1, t_h1, a_r1, t_w1, a_r2, u_r], a_s2, "tool_calls")
    begin(ho_w, sup, "handoff", "writer", 13.2)
    tool(ho_w, 13.2, 18.3, "toolu_h2", "transfer_to_writer", {}, t_h2["content"], agent="writer")
    begin(ag_w, ho_w, "agent", "writer", 13.3)
    model(ag_w, 14.0, 18.0, [m_user, a_h1, t_h1, a_r1, t_w1, a_r2, u_r, a_s2, t_h2], a_w1, "stop")
    end(ag_w, 18.2)
    end(ho_w, 18.3)
    history = [m_user, a_h1, t_h1, a_r1, t_w1, a_r2, u_r, a_s2, t_h2, a_w1, u_w]
    model(sup, 19.5, 22.0, history, a_done, "stop")
    end(sup, 22.3)

    sample = {
        "id": 1,
        "epoch": 1,
        "input": TASK,
        "target": "",
        "messages": history + [a_done],
        "output": {"model": MODEL, "choices": [{"message": a_done, "stop_reason": "stop"}]},
        "scores": {},
        "metadata": {},
        "store": {},
        "events": events,
        "model_usage": {},
        "started_at": iso_offset(0.0),
        "completed_at": iso_offset(22.5),
        "total_time": 22.5,
        "working_time": 22.5,
        "uuid": "SmpQ3churnRelay01",
        "attachments": {},
    }
    return {
        "version": 2,
        "status": "success",
        "eval": {
            "eval_id": "EvQ3churnRelay01",
            "run_id": "RunQ3churnRelay01",
            "created": iso_offset(-2.0),
            "task": "churn_brief",
            "task_id": "TskQ3churnRelay01",
            "task_version": 0,
            "dataset": {"name": "churn", "samples": 1},
            "model": "anthropic/claude-sonnet-4-5",
            "config": {},
            "packages": {"inspect_ai": "0.3.273"},
        },
        "plan": {"name": "plan", "steps": []},
        "results": None,
        "stats": {"started_at": iso_offset(-1.0), "completed_at": iso_offset(23.0), "model_usage": {}},
        "samples": [sample],
    }


# ---------------------------------------------------------------------------
# 3. LangSmith runs from a langgraph-supervisor graph (one merged Run per line)
# ---------------------------------------------------------------------------

def langsmith() -> list[dict]:
    def rid(n: int) -> str:
        return f"1f0e9a10-5b2c-4d7e-8a3f-{n:012x}"

    def mid(n: int) -> str:
        return f"7c1d0b2e-91aa-4c3e-b5f0-{n:012x}"

    def lc(kind: str, cls: str, content: str, **kw) -> dict:
        return {"lc": 1, "type": "constructor", "id": ["langchain", "schema", "messages", cls],
                "kwargs": {"content": content, "type": kind, **kw}}

    def human(n, content):
        return lc("human", "HumanMessage", content, id=mid(n))

    def system(content):
        return lc("system", "SystemMessage", content)

    def ai(msg_id, name, content, calls=()):
        return lc("ai", "AIMessage", content, id=msg_id, name=name,
                  tool_calls=[{"name": c[1], "args": c[2], "id": c[0], "type": "tool_call"} for c in calls])

    def toolmsg(n, name, content, call_id):
        return lc("tool", "ToolMessage", content, id=mid(n), name=name, tool_call_id=call_id)

    runs: list[dict] = []
    root = rid(1)

    def stamp(t: float) -> str:
        return at(t).strftime("%Y%m%dT%H%M%S%fZ")

    def run(n, name, run_type, t0, t1, parent, inputs, outputs, metadata=None, tags=(), extra=None):
        run_id = rid(n)
        if parent is None:
            dotted = f"{stamp(t0)}{run_id}"
        else:
            p = next(r for r in runs if r["id"] == parent)
            dotted = f"{p['dotted_order']}.{stamp(t0)}{run_id}"
        md = {"thread_id": "thread-q3", **(metadata or {})}
        r = {
            "id": run_id,
            "name": name,
            "run_type": run_type,
            "start_time": iso_naive(t0),
            "end_time": iso_naive(t1),
            "inputs": inputs,
            "outputs": outputs,
            "parent_run_id": parent,
            "trace_id": root,
            "dotted_order": dotted,
            "extra": {"metadata": md, **(extra or {})},
            "tags": list(tags),
            "error": None,
            "status": "success",
        }
        runs.append(r)
        return run_id

    def ns(node: str, n: int) -> str:
        return f"{node}:{mid(900 + n)}"

    def llm_meta(node, checkpoint_ns, step):
        return {"langgraph_node": node, "langgraph_step": step, "langgraph_checkpoint_ns": checkpoint_ns,
                "ls_provider": "anthropic", "ls_model_name": MODEL}

    def gen(msg):
        return {"generations": [[{"text": msg["kwargs"]["content"], "type": "ChatGeneration", "message": msg}]], "llm_output": None}

    sup_sys = system("You are a team supervisor managing a researcher and a writer.")
    res_sys = system("You research facts with web_search.")
    wri_sys = system("You write short team updates.")

    h1 = human(1, TASK)
    # Message ids of AI messages produced by an llm run are "lc_run--<llm run id>-0"
    s1 = ai(f"lc_run--{rid(4)}-0", "supervisor", "", [("toolu_h1", "transfer_to_researcher", {})])
    tm1 = toolmsg(2, "transfer_to_researcher", "Successfully transferred to researcher", "toolu_h1")
    r1 = ai(f"lc_run--{rid(7)}-0", "researcher", "", [("toolu_w1", "web_search", QUERY)])
    tm2 = toolmsg(3, "web_search", SEARCH_RESULT, "toolu_w1")
    r2 = ai(f"lc_run--{rid(11)}-0", "researcher", RESEARCHER)
    back_r = ai(mid(4), "researcher", "Transferring back to supervisor",
                [("handoff_back_r", "transfer_back_to_supervisor", {})])
    tm3 = toolmsg(5, "transfer_back_to_supervisor", "Successfully transferred back to supervisor", "handoff_back_r")
    s2 = ai(f"lc_run--{rid(13)}-0", "supervisor", SUPERVISOR, [("toolu_h2", "transfer_to_writer", {})])
    tm4 = toolmsg(6, "transfer_to_writer", "Successfully transferred to writer", "toolu_h2")
    w1 = ai(f"lc_run--{rid(16)}-0", "writer", WRITER)
    back_w = ai(mid(7), "writer", "Transferring back to supervisor",
                [("handoff_back_w", "transfer_back_to_supervisor", {})])
    tm5 = toolmsg(8, "transfer_back_to_supervisor", "Successfully transferred back to supervisor", "handoff_back_w")
    s3 = ai(f"lc_run--{rid(18)}-0", "supervisor", DONE)

    after_r = [h1, s1, tm1, r1, tm2, r2, back_r, tm3]
    after_w = after_r + [s2, tm4, w1, back_w, tm5]

    run(1, "LangGraph", "chain", 0.0, 22.5, None, {"messages": [h1]}, {"messages": after_w + [s3]})

    # Supervisor turn 1
    sup1 = run(3, "supervisor", "chain", 0.2, 3.1, root, {"messages": [h1]}, {"messages": [s1, tm1]},
               {"langgraph_node": "supervisor", "langgraph_step": 1, "langgraph_checkpoint_ns": ns("supervisor", 1)},
               ["graph:step:1"])
    run(4, "ChatAnthropic", "llm", 0.5, 3.0, sup1, {"messages": [[sup_sys, h1]]}, gen(s1),
        llm_meta("supervisor", ns("supervisor", 1), 1), ["seq:step:1"])

    # Researcher turn
    rns = ns("researcher", 2)
    res = run(5, "researcher", "chain", 3.2, 9.3, root, {"messages": [h1, s1, tm1]},
              {"messages": [r1, tm2, r2, back_r, tm3]},
              {"langgraph_node": "researcher", "langgraph_step": 2, "langgraph_checkpoint_ns": rns},
              ["graph:step:2"])
    ag1 = run(6, "agent", "chain", 3.4, 4.6, res, {"messages": [h1, s1, tm1]}, {"messages": [r1]},
              {"langgraph_node": "agent", "langgraph_step": 1, "langgraph_checkpoint_ns": f"{rns}|agent:{mid(911)}"},
              ["graph:step:1"])
    run(7, "ChatAnthropic", "llm", 3.5, 4.5, ag1, {"messages": [[res_sys, h1, s1, tm1]]}, gen(r1),
        llm_meta("agent", f"{rns}|agent:{mid(911)}", 1), ["seq:step:1"])
    tools = run(8, "tools", "chain", 4.7, 6.1, res, {"messages": [h1, s1, tm1, r1]}, {"messages": [tm2]},
                {"langgraph_node": "tools", "langgraph_step": 2, "langgraph_checkpoint_ns": f"{rns}|tools:{mid(912)}"},
                ["graph:step:2"])
    run(9, "web_search", "tool", 4.8, 6.0, tools, {"input": "{'q': 'Q3 trial churn'}"}, {"output": tm2},
        {"langgraph_node": "tools", "langgraph_step": 2, "langgraph_checkpoint_ns": f"{rns}|tools:{mid(912)}"},
        ["seq:step:1"], {"tool_call_id": "toolu_w1"})
    ag2 = run(10, "agent", "chain", 6.3, 9.1, res, {"messages": [h1, s1, tm1, r1, tm2]}, {"messages": [r2]},
              {"langgraph_node": "agent", "langgraph_step": 3, "langgraph_checkpoint_ns": f"{rns}|agent:{mid(913)}"},
              ["graph:step:3"])
    run(11, "ChatAnthropic", "llm", 6.5, 9.0, ag2, {"messages": [[res_sys, h1, s1, tm1, r1, tm2]]}, gen(r2),
        llm_meta("agent", f"{rns}|agent:{mid(913)}", 3), ["seq:step:1"])

    # Supervisor turn 2
    sup2 = run(12, "supervisor", "chain", 9.8, 13.1, root, {"messages": after_r}, {"messages": [s2, tm4]},
               {"langgraph_node": "supervisor", "langgraph_step": 3, "langgraph_checkpoint_ns": ns("supervisor", 3)},
               ["graph:step:3"])
    run(13, "ChatAnthropic", "llm", 10.0, 13.0, sup2, {"messages": [[sup_sys] + after_r]}, gen(s2),
        llm_meta("supervisor", ns("supervisor", 3), 3), ["seq:step:1"])

    # Writer turn
    wns = ns("writer", 4)
    wri = run(14, "writer", "chain", 13.2, 18.3, root, {"messages": after_r + [s2, tm4]},
              {"messages": [w1, back_w, tm5]},
              {"langgraph_node": "writer", "langgraph_step": 4, "langgraph_checkpoint_ns": wns},
              ["graph:step:4"])
    ag3 = run(15, "agent", "chain", 13.8, 18.1, wri, {"messages": after_r + [s2, tm4]}, {"messages": [w1]},
              {"langgraph_node": "agent", "langgraph_step": 1, "langgraph_checkpoint_ns": f"{wns}|agent:{mid(914)}"},
              ["graph:step:1"])
    run(16, "ChatAnthropic", "llm", 14.0, 18.0, ag3, {"messages": [[wri_sys] + after_r + [s2, tm4]]}, gen(w1),
        llm_meta("agent", f"{wns}|agent:{mid(914)}", 1), ["seq:step:1"])

    # Supervisor turn 3
    sup3 = run(17, "supervisor", "chain", 19.3, 22.1, root, {"messages": after_w}, {"messages": [s3]},
               {"langgraph_node": "supervisor", "langgraph_step": 5, "langgraph_checkpoint_ns": ns("supervisor", 5)},
               ["graph:step:5"])
    run(18, "ChatAnthropic", "llm", 19.5, 22.0, sup3, {"messages": [[sup_sys] + after_w]}, gen(s3),
        llm_meta("supervisor", ns("supervisor", 5), 5), ["seq:step:1"])

    return runs


# ---------------------------------------------------------------------------
# 4. AutoGen AgentChat 0.7 TaskResult (RoundRobinGroupChat)
# ---------------------------------------------------------------------------

def autogen() -> dict:
    def m(n, source, t, typ, content, usage=None):
        return {
            "id": fixed_uuid("3d6f2a8c", n),
            "source": source,
            "models_usage": usage,
            "metadata": {},
            "created_at": iso_offset(t),
            "content": content,
            "type": typ,
        }

    def u(p, c):
        return {"prompt_tokens": p, "completion_tokens": c}

    return {
        "messages": [
            m(1, "user", 0.0, "TextMessage", TASK),
            m(2, "researcher", 3.0, "ToolCallRequestEvent",
              [{"id": "call_1", "arguments": json.dumps(QUERY), "name": "web_search"}], u(142, 18)),
            m(3, "researcher", 5.0, "ToolCallExecutionEvent",
              [{"content": SEARCH_RESULT, "name": "web_search", "call_id": "call_1", "is_error": False}]),
            m(4, "researcher", 9.0, "TextMessage", RESEARCHER, u(188, 22)),
            m(5, "analyst", 13.0, "TextMessage", SUPERVISOR, u(214, 21)),
            m(6, "writer", 18.0, "TextMessage", WRITER, u(241, 17)),
            m(7, "analyst", 22.0, "TextMessage", DONE + " TERMINATE", u(265, 16)),
        ],
        "stop_reason": "Text 'TERMINATE' mentioned",
    }


# ---------------------------------------------------------------------------
# 5. CrewAI output_log_file JSON array (crewai 1.x)
# ---------------------------------------------------------------------------

def crewai() -> list[dict]:
    def local(t: float) -> str:
        # CrewAI writes local wall-clock time with no zone; this run was in UTC
        return at(t).strftime("%Y-%m-%d %H:%M:%S")

    tasks = [
        ("research_task", "Senior Researcher\n", TASK.split(" and ")[0] + ".", RESEARCHER, 0.0, 9.0),
        ("analysis_task", "Analyst", f"Summarise this research for the team: {RESEARCHER}", SUPERVISOR, 10.0, 13.0),
        ("writing_task", "Writer", f"Draft a one-line team update from: {SUPERVISOR}", WRITER, 14.0, 18.0),
    ]
    out = []
    for name, agent, desc, output, t0, t1 in tasks:
        out.append({"timestamp": local(t0), "task_name": name, "task": desc, "agent": agent, "status": "started"})
        out.append({"timestamp": local(t1), "task_name": name, "task": desc, "agent": agent,
                    "status": "completed", "output": output})
    return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files = {
        "otel_relay.json": otel(),
        "inspect_relay.json": inspect(),
        "autogen_relay.json": autogen(),
        "crewai_relay.json": crewai(),
    }
    # The two small logs are pretty-printed as their frameworks write them; the
    # trace-style logs are compact to keep them small.
    pretty = {"autogen_relay.json", "crewai_relay.json"}
    for name, obj in files.items():
        if name in pretty:
            text = json.dumps(obj, indent=2, ensure_ascii=False)
        else:
            text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        (OUT_DIR / name).write_text(text + "\n", encoding="utf-8")
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in langsmith()]
    (OUT_DIR / "langsmith_relay.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for name in sorted([*files, "langsmith_relay.jsonl"]):
        path = OUT_DIR / name
        text = path.read_text(encoding="utf-8")
        if name.endswith(".jsonl"):
            count = sum(1 for line in text.splitlines() if line.strip() and json.loads(line))
            note = f"{count} lines"
        else:
            json.loads(text)
            note = "ok"
        print(f"{path.stat().st_size:>7} bytes  {name}  ({note})")


if __name__ == "__main__":
    main()
