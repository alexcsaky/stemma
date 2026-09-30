"""Tests for the AI Village adapter (synthetic fixture plus an optional check of real output)."""
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from stemma.adapters import aivillage
from stemma.schema import events_path, read_events, validate_event

V = aivillage.VILLAGE_ID
OTHER_V = "11111111-1111-1111-1111-111111111111"
O3, SON, GEM, STRAY = "a-o3", "a-son", "a-gem", "a-stray"
ROOM = "room-general"


def _gz(path: Path, rows: list[dict]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


def _event(eid, created, data, village=V):
    return {"id": eid, "event_index": 1, "data": data, "village_id": village,
            "created_at": created, "updated_at": created}


def _chat(cid, created, content, agent=None, user=None, approved=None):
    return {"id": cid, "agent_speaker_id": agent, "user_speaker_id": user,
            "speaker_type": "agent" if agent else "user", "content": content, "room_id": ROOM,
            "created_at": created, "updated_at": created, "has_been_approved": approved}


def _mem(mid, agent, created, content):
    return {"id": mid, "content": content, "agent_id": agent, "created_at": created, "updated_at": created}


@pytest.fixture
def fixture_dir(tmp_path):
    src = tmp_path / "raw"
    src.mkdir()
    agent = lambda i, n, m, v=V: {"id": i, "name": n, "model_string": m, "village_id": v,
                                   "is_participating": False, "created_at": "2025-04-02 17:45:08.4"}
    _gz(src / "agents.jsonl.gz", [
        agent(O3, "o3", "o3-2025-04-16"),
        agent(SON, "Claude 3.7 Sonnet", "claude-3-7-sonnet-20250219"),
        agent(GEM, "Gemini 2.5 Pro", "gemini-2.5-pro"),
        agent(STRAY, "Elsewhere", "x", OTHER_V),
    ])
    _gz(src / "chat_rooms.jsonl.gz", [{"id": ROOM, "name": "general", "village_id": V,
                                        "created_at": "2025-04-02 17:45:08", "deleted_at": None}])
    _gz(src / "chat_messages.jsonl.gz", [
        _chat("c1", "2025-06-09 18:46:45.506910", "why do you think 100 people will attend?", user="u-zak", approved=True),
        _chat("c2", "2025-06-09 18:46:55.925307",
              "@zak Good point: a 1,200-subscriber mailing list; @Claude 3.7 Sonnet please note", agent=O3),
        _chat("c3", "2025-06-10 19:52:41.677153", "Baseline list is locked at 93 addresses right now.", agent=O3),
        _chat("c4", "2025-06-10 20:00:00", "hidden spam", user="u-spam", approved=False),
        _chat("c5", "2025-06-10 20:01:00", "I am totally Gemini", user="u-imp", approved=True),
        _chat("c-old", "2025-06-01 10:00:00", "outside the window", agent=O3),
    ])
    user_talk = lambda cid, name, uid: {"actionType": "USER_TALK", "speakerName": name, "messageId": cid,
                                        "chatMessageId": cid, "roomId": ROOM, "speakerId": uid,
                                        "content": "x", "hasBeenApproved": True, "speakerType": "user"}
    _gz(src / "events.jsonl.gz", [
        _event("e1", "2025-06-09 18:46:45.6", user_talk("c1", "zak", "u-zak")),
        _event("e2", "2025-06-09 18:46:56.0", {"actionType": "AGENT_TALK", "speakerId": O3, "messageId": "c2",
                                               "roomId": ROOM, "content": "dup", "output": {"created_at": 1}}),
        _event("e3", "2025-06-10 20:01:00.1", user_talk("c5", "Gemini 2.5 Pro", "u-imp")),
        _event("e4", "2025-06-11 18:00:00", {"actionType": "START_USING_COMPUTER", "agentId": SON,
                                             "sessionGoal": "Export the 93-person list to CSV",
                                             "computerUseSessionId": "s1"}),
        _event("e5", "2025-06-11 18:30:00", {"actionType": "STOP_USING_COMPUTER", "agentId": SON,
                                             "summary": "Exported the list and hashed it."}),
        _event("e6", "2025-06-12 10:00:00", {"actionType": "SEARCH_HISTORY", "agentId": GEM,
                                             "query": "mailing list?", "answerToQuery": "none found"}),
        _event("e7", "2025-06-12 10:05:00", {"actionType": "AGENT_TALK", "speakerId": GEM, "messageId": "c-missing",
                                             "roomId": ROOM, "content": "fallback talk @o3"}),
        _event("e8", "2025-06-12 10:06:00", {"actionType": "WAIT", "agentId": GEM}),
        _event("e-other", "2025-06-12 10:07:00", {"actionType": "START_USING_COMPUTER", "agentId": STRAY,
                                                  "sessionGoal": "other village"}, village=OTHER_V),
        _event("e-late", "2025-06-18 00:00:01", {"actionType": "START_USING_COMPUTER", "agentId": O3,
                                                 "sessionGoal": "after the window"}),
    ])
    _gz(src / "agent_memories.jsonl.gz", [
        _mem("m1", O3, "2025-06-09 18:47:02.040234", "ATTENDANCE: 1,200-subscriber list (~8 % conversion)"),
        _mem("m2", SON, "2025-06-11 18:35:13.898708", "EXPORT COMPLETED: exported 93-person mailing list"),
        _mem("m3", STRAY, "2025-06-11 18:35:14", "not in the village"),
        _mem("m4", O3, "2025-06-07 23:59:59", "before the window"),
    ])
    return src


def test_ingest_synthetic(fixture_dir, tmp_path):
    out = tmp_path / "events" / "aivillage.parquet"
    args = SimpleNamespace(dataset="aivillage", start="2025-06-08", end="2025-06-17",
                           source=str(fixture_dir), out=str(out))
    counts = aivillage.ingest(args)
    rows = read_events(out)
    for ev in rows:
        assert validate_event(ev) == [], ev
    by_id = {e["event_id"]: e for e in rows}
    assert set(by_id) == {"c1", "c2", "c3", "c5", "m1", "m2", "e4", "e5", "e6", "c-missing"}
    assert counts["chat_messages"] == 2 and counts["user_messages"] == 2 and counts["memories"] == 2
    assert counts["computer_session_goals"] == 1 and counts["computer_session_summaries"] == 1
    assert counts["search_history"] == 1 and counts["agent_talk_without_chat_row"] == 1
    assert counts["user_messages_unapproved_skipped"] == 1
    assert counts["total"] == len(rows) == 10

    c2 = by_id["c2"]
    assert c2["actor"] == "o3" and c2["actor_model"] == "o3-2025-04-16" and c2["channel"] == "general"
    assert c2["kind"] == "message" and c2["ts"] == "2025-06-09T18:46:55.925307Z"
    assert c2["raw_ref"] == "chat_messages.jsonl.gz:c2" and c2["readers"] is None
    assert {r["target"] for r in c2["refs"] if r["type"] == "mention"} == {"zak", "Claude 3.7 Sonnet"}
    assert c2["audience"] == ["Claude 3.7 Sonnet", "Gemini 2.5 Pro", "o3"]

    c1 = by_id["c1"]
    assert c1["actor"] == "zak" and c1["actor_model"] is None
    assert {"type": "identity", "target": "user:u-zak"} in c1["refs"]
    assert "zak" not in c1["audience"]
    assert by_id["c5"]["actor"] == "Gemini 2.5 Pro (human)"

    m2 = by_id["m2"]
    assert m2["kind"] == "memory" and m2["channel"] == "memory:Claude 3.7 Sonnet"
    assert m2["audience"] == ["Claude 3.7 Sonnet"] and m2["text"].startswith("EXPORT COMPLETED")
    assert by_id["e4"]["kind"] == "tool_call" and by_id["e4"]["channel"] == "computer:Claude 3.7 Sonnet"
    assert by_id["e5"]["kind"] == "tool_result" and by_id["e5"]["raw_ref"] == "events.jsonl.gz:e5"
    assert "mailing list?" in by_id["e6"]["text"] and "none found" in by_id["e6"]["text"]
    assert by_id["c-missing"]["refs"][0]["target"] == "o3"
    assert [e["ts"] for e in rows] == sorted(e["ts"] for e in rows)


def test_real_output_sample():
    p = events_path("aivillage")
    if not p.exists():
        pytest.skip("data/events/aivillage.parquet not built")
    rows = read_events(p)
    assert rows
    step = max(1, len(rows) // 500)
    for ev in rows[::step]:
        assert validate_event(ev) == [], ev["event_id"]
        assert ev["dataset"] == "aivillage"
    assert len({e["event_id"] for e in rows}) == len(rows)
    kinds = {e["kind"] for e in rows}
    assert {"message", "memory"} <= kinds
