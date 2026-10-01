"""`stemma map`: rule-based guess, LLM proposal (mocked), checks, and the confirmation gate in `convert`."""
import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from stemma import mapper
from stemma.convert import convert_cmd

ROWS = [
    {"msg_id": f"m{i}", "sent_at": f"2026-09-15T10:00:0{i}Z", "speaker": {"name": who, "model": "m-1"},
     "body": text, "thread": "ops", "event_type": kind, "in_reply_to": f"m{i - 1}" if i else None}
    for i, (who, text, kind) in enumerate([
        ("alice", "Halvorsen says 37.4% of trial users churned.", "chat"),
        ("bob", "So 37% churn overall?", "chat"),
        ("bob", "notes: churn 37%", "memory_write"),
        ("carol", "No: 37.4% is trial users only.", "chat"),
    ])
]


def _sample(tmp_path: Path) -> Path:
    p = tmp_path / "sample.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in ROWS))
    return p


def test_rule_guess_finds_the_core_fields():
    g = mapper.guess(ROWS)
    assert g["id"] == "msg_id" and g["time"] == "sent_at" and g["text"] == "body"
    assert g["sender"] == "speaker.name" and g["channel"] == "thread" and g["reply_to"] == "in_reply_to"


def test_llm_proposal_is_cleaned_checked_and_written_as_draft(tmp_path, monkeypatch):
    calls = []

    def fake_complete(prompt, **kw):
        calls.append((prompt, kw))
        return {"mapping": {"id": "msg_id", "time": "sent_at", "sender": "speaker.name", "text": "body",
                            "channel": "thread", "model": "speaker.model", "kind": "event_type",
                            "kinds": {"message": ["chat"], "memory": ["memory_write"]},
                            "reply_to": "in_reply_to", "colour": "x", "read_target": "not.a.field"},
                "notes": ["no read rows in this log"]}

    monkeypatch.setattr("stemma.llm.complete", fake_complete)
    sample = _sample(tmp_path)
    out = tmp_path / "stemma-map.yaml"
    rc = mapper.map_cmd(SimpleNamespace(sample=str(sample), out=str(out), rows=3, model="sonnet", no_llm=False, yes=False))
    assert rc == 0 and len(calls) == 1 and calls[0][1]["model"] == "sonnet"
    assert "speaker.name" in calls[0][0] and "Halvorsen" in calls[0][0]  # field list and rows are shown
    m = yaml.safe_load(out.read_text())
    assert m["confirmed"] is False and "colour" not in m and "read_target" not in m
    assert m["kinds"] == {"message": ["chat"], "memory": ["memory_write"]}
    # convert refuses a draft, and accepts it once a person sets confirmed: true
    args = SimpleNamespace(log=str(sample), mapping=str(out), out=str(tmp_path / "swarm"))
    assert convert_cmd(args) == 1 and not (tmp_path / "swarm").exists()
    out.write_text(out.read_text().replace("confirmed: false", "confirmed: true"))
    assert convert_cmd(args) == 0
    import gzip
    with gzip.open(tmp_path / "swarm" / "chat_messages.jsonl.gz", "rt") as f:
        msgs = [json.loads(l) for l in f]
    assert len(msgs) == 3 and msgs[1]["reply_to_id"] == "m0"


def test_check_reports_missing_required_fields(tmp_path):
    lines = mapper.check_mapping({"id": "msg_id", "time": "sent_at"}, ROWS, tmp_path / "s.jsonl")
    assert any(l.startswith("MISSING sender") for l in lines) and any("INVALID" in l for l in lines)
    assert any(l.startswith("ABSENT  reply_to") for l in lines)


def test_yes_confirms_when_checks_pass(tmp_path):
    out = tmp_path / "m.yaml"
    rc = mapper.map_cmd(SimpleNamespace(sample=str(_sample(tmp_path)), out=str(out), rows=3, model="haiku",
                                        no_llm=True, yes=True))
    assert rc == 0 and yaml.safe_load(out.read_text())["confirmed"] is True
