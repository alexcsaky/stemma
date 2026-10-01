"""`stemma import`: each importer round-trips through validate and `ingest hf`, and one claim traces end to end.

Synthetic relay fixtures (scripts/make_importer_fixtures.py) tell one story in each format: a web search returns
"37.4% of trial users churned" (Halvorsen survey); the researcher reports it, a coordinator relays it, the writer
drops the scope ("our churn rate hit 37%"), and the coordinator repeats the writer. Real public samples
(tests/fixtures/importers/real/, see SOURCE.md there) check that the importers read each framework's own output.
"""
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from stemma.adapters import aivillage, hf
from stemma.importers import import_log, sniff
from stemma.importers.trace_check import trace_log
from stemma.schema import read_events
from stemma.validate import check

FIX = Path("tests/fixtures/importers")
REAL = FIX / "real"
CLAIM = [r"Halvorsen", r"\b37(?:\.4)?%"]
RELAYS = {
    # format: (file, coordinator, writer's parent(s), grade of the logged-read edges)
    "otel": ("otel_relay.json", "supervisor", {"supervisor"}, "A"),
    "inspect": ("inspect_relay.json", "supervisor", {"supervisor", "researcher"}, "A"),
    "langsmith": ("langsmith_relay.jsonl", "supervisor", {"supervisor", "researcher"}, "A"),
    "crewai": ("crewai_relay.json", "Analyst", {"Analyst"}, "A"),
    "autogen": ("autogen_relay.json", "analyst", {"analyst", "researcher"}, None),
}


def _rows(folder: Path, name: str) -> list[dict]:
    p = folder / f"{name}.jsonl.gz"
    if not p.exists():
        return []
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


@pytest.mark.parametrize("fmt", sorted(RELAYS))
def test_relay_round_trip_and_trace(fmt, tmp_path):
    fname, coordinator, writer_parents, grade = RELAYS[fmt]
    log = FIX / fname
    assert sniff(log) == fmt
    res = trace_log(fmt, log, CLAIM, workdir=tmp_path)
    folder = tmp_path / "swarm"
    assert check(folder)["ok"]
    # round trip: what the importer wrote is what the adapter loads
    msgs = _rows(folder, "chat_messages")
    ev = res["events"]
    assert sum(e["kind"] == "message" for e in ev) == len(msgs)
    assert sum(e["kind"] == "read" for e in ev) == res["import"]["reads"]
    assert sum(e["kind"] in ("tool_call", "tool_result") for e in ev) == res["import"]["tool_events"]
    assert {e["event_id"] for e in ev if e["kind"] == "message"} == {m["id"] for m in msgs}
    # the claim: the writer's scope-dropping version and where it came from
    ms = {m["mention_id"]: m for m in res["mentions"]}
    writer = [m for m in res["mentions"] if m["actor"].lower() == "writer" and "37%" in m["span_text"]]
    assert writer, [m["span_text"] for m in res["mentions"]]
    edge = next(e for e in res["edges"] if e["child_mention"] == writer[0]["mention_id"])
    assert ms[edge["parent_mention"]]["actor"] in writer_parents
    assert "number_drift" in edge["labels"]  # 37.4% -> 37% (rules-only labels; the scope change needs the LLM pass)
    actors = {m["actor"] for m in res["mentions"]}
    assert {coordinator, "writer" if fmt != "crewai" else "Writer"} <= actors
    if grade:  # formats that log each model call's input: every cross-agent edge rests on a logged read
        cross = [e for e in res["edges"] if ms[e["child_mention"]]["actor"] != ms[e["parent_mention"]]["actor"]]
        assert cross and all(e["grade"] == grade and "logged read" in e["evidence"]["text"] for e in cross)
    else:  # AutoGen logs no reads: exposure is inferred from the shared team room
        assert res["import"]["reads"] == 0 and {e["grade"] for e in res["edges"]} <= {"A", "B", "C"}


def test_otel_agent_called_as_tool_sees_only_its_request(tmp_path):
    res = trace_log("otel", FIX / "otel_relay.json", CLAIM, workdir=tmp_path)
    reads = [json.loads(l) for l in (tmp_path / "swarm" / "reads.jsonl").read_text().splitlines()]
    msgs = {m["id"]: m for m in _rows(tmp_path / "swarm", "chat_messages")}
    writer_read = {msgs[r["item_id"]]["agent_speaker_id"] if msgs[r["item_id"]]["speaker_type"] == "agent"
                   else msgs[r["item_id"]]["user_speaker_id"] for r in reads if r["reader_id"] == "writer"}
    assert writer_read == {"supervisor"}
    # the writer's answer replies to the supervisor's request (agent invoked from inside another agent's span)
    replies = [m for m in msgs.values() if m.get("reply_to_id")]
    assert any(m["agent_speaker_id"] == "writer" and msgs[m["reply_to_id"]]["agent_speaker_id"] == "supervisor"
               for m in replies)
    assert any(m["kind"] == "memory" for m in res["events"])  # system instructions as memory snapshots


@pytest.mark.parametrize("fmt,fname,want", [
    ("otel", "otel_strands.json", {"agents": 1, "humans": 1, "chat_messages": 3, "tool_events": 2, "reads": 3, "agent_memories": 1}),
    ("otel", "otel_pydantic_ai.json", {"agents": 1, "humans": 1, "chat_messages": 3, "tool_events": 2, "reads": 2, "agent_memories": 1}),
    ("inspect", "inspect_browser.json", {"agents": 1, "humans": 1, "chat_messages": 2, "tool_events": 8, "reads": 5}),
    ("inspect", "inspect_agent_bench_os.json", {"agents": 1, "humans": 1, "chat_messages": 1, "reads": 1, "agent_memories": 1}),
    ("langsmith", "langsmith_react.jsonl", {"agents": 1, "humans": 1, "chat_messages": 2, "tool_events": 6, "reads": 3, "agent_memories": 1}),
    ("autogen", "autogen_graphflow.json", {"agents": 3, "humans": 1, "chat_messages": 4, "reads": 0}),
    ("autogen", "autogen_swarm_v0.4.json", {"agents": 4, "humans": 1, "chat_messages": 11, "tool_events": 16, "replies": 6}),
])
def test_real_samples_import_and_ingest(fmt, fname, want, tmp_path):
    log = REAL / fname
    assert sniff(log) == fmt
    counts = import_log(fmt, log, tmp_path / "swarm")
    assert {k: counts[k] for k in want} == want
    assert check(tmp_path / "swarm")["ok"]
    out = tmp_path / "ev.parquet"
    hf.ingest(SimpleNamespace(source=str(tmp_path / "swarm"), start="1900-01-01", end="2999-12-31", out=str(out),
                              no_cache=True))
    ev = read_events(out)
    assert sum(e["kind"] == "message" for e in ev) == counts["chat_messages"]
    assert sum(e["kind"] == "read" for e in ev) == counts["reads"]


def test_real_trace_tool_result_to_answer(tmp_path):
    """Strands sample: the formulary section the tool returned reaches the agent's final answer, from its own
    tool result (grade A, own)."""
    res = trace_log("otel", REAL / "otel_strands.json", [r"Section 4\.2\.1"], workdir=tmp_path)
    kinds = [next(e["kind"] for e in res["events"] if e["event_id"] == m["event_id"]) for m in res["mentions"]]
    assert kinds == ["tool_result", "message"]
    assert [e["grade"] for e in res["edges"]] == ["A"]


def _folder(tmp_path: Path, villages: list[str]) -> Path:
    src = tmp_path / "swarm"
    src.mkdir()
    def gz(name, rows):
        with gzip.open(src / f"{name}.jsonl.gz", "wt") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
    gz("agents", [{"id": f"a{i}", "name": f"A{i}", "model_string": "m", "village_id": v} for i, v in enumerate(villages)])
    gz("chat_rooms", [{"id": "r", "name": "general", "village_id": v} for v in villages])
    gz("chat_messages", [
        {"id": "m1", "room_id": "r", "created_at": "2026-09-01T10:00:00Z", "content": "Halvorsen: 37.4% churn",
         "speaker_type": "agent", "agent_speaker_id": "a0"},
        {"id": "m2", "room_id": "r", "created_at": "2026-09-03T10:00:00Z", "content": "Re Halvorsen, 37.4%? noted",
         "speaker_type": "agent", "agent_speaker_id": "a0" if len(villages) == 1 else "a1", "reply_to_id": "m1"},
    ])
    return src


def test_hf_picks_the_only_village_and_aivillage_is_an_alias(tmp_path):
    src = _folder(tmp_path, ["v1"])
    out = tmp_path / "e.parquet"
    hf.ingest(SimpleNamespace(source=str(src), start="2026-09-01", end="2026-09-30", out=str(out), no_cache=True))
    ev = read_events(out)
    assert {e["dataset"] for e in ev} == {"hf"} and len(ev) == 2
    assert {"type": "reply", "target": "m1"} in ev[1]["refs"]
    aivillage.ingest(SimpleNamespace(source=str(src), village="v1", start="2026-09-01", end="2026-09-30", out=str(out),
                                     no_cache=True))
    assert {e["dataset"] for e in read_events(out)} == {"aivillage"}
    assert aivillage.VILLAGE_ID == hf.VILLAGE_ID


def test_hf_lists_villages_when_there_are_several(tmp_path):
    src = _folder(tmp_path, ["v1", "v2"])
    with pytest.raises(SystemExit, match="v1, v2"):
        hf.ingest(SimpleNamespace(source=str(src), start="2026-09-01", end="2026-09-30",
                                  out=str(tmp_path / "e.parquet"), no_cache=True))


def test_reply_is_observed_exposure(tmp_path):
    """Two days apart, no read log: the reply makes the link observed (grade A) instead of an old shared-room guess."""
    from stemma.engine.exposure import Exposure
    src = _folder(tmp_path, ["v1", "v1"])
    out = tmp_path / "e.parquet"
    hf.ingest(SimpleNamespace(source=str(src), village="v1", start="2026-09-01", end="2026-09-30", out=str(out),
                              no_cache=True))
    ev = read_events(out)
    expo = Exposure(ev, "hf")
    level, why = expo.level("A1", ev[1]["ts"], "m1")
    assert level == "observed" and "replied" in why
    assert expo.level("A1", ev[0]["ts"], "m1")[0] == "none"  # not before the message itself
