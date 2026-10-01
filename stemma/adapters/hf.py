"""Hugging Face layout adapter (`ingest hf`; `ingest aivillage` is an alias): a swarm folder in the layout of the
`aidigestorg/ai-village` release -> `data/events/<name>.parquet`.

Reads the gzipped (or plain) JSON Lines tables in `data/aivillage/` (or `--source`) and writes one common event
table (docs/INTERFACES.md section 1). Only rows for one village whose `created_at` UTC date lies in
`[--start, --end]` (inclusive) are kept. `--village` picks the village; without it, `ingest aivillage` uses the 2025
village 00ebc425-074c-466f-ab2d-5aa2efa445aa and `ingest hf` uses the only village in `agents`, or stops and lists
the ids. `--name` sets the dataset name (default `aivillage` for the alias, `hf` otherwise).

Optional extras (docs/design/Q1_INPUT_FORMAT.md, docs/design/Q1_IMPORTERS.md):
- `reads.jsonl`: observed reads (below).
- `reply_to_id` on a chat message: a `{"type": "reply", "target": <message id>}` ref; the exposure model treats a
  reply as an observed read of the message replied to.
- `events` rows with `data.actionType` `TOOL_CALL` or `TOOL_RESULT` (`data.agentId`, `data.content`): written by
  `stemma import` for formats that log tool calls; they become `tool_call` / `tool_result` events on channel
  `tool:<actor>`, so "verified" claims can be checked against tool activity.

Streaming. The big tables (`agent_memories` is about 7 GB uncompressed, `events` about 1 GB)
are streamed line by line through `zcat` when it is on PATH (decompression then runs in a
separate process, in parallel with the Python filter), otherwise through `gzip`. Each raw line
is filtered on the date of its top-level `created_at` BEFORE `json.loads`: the top-level
`created_at` / `updated_at` keys come last in every row, so the last `"created_at":"` in the line
is the row's own timestamp (nested keys inside `data` come earlier; keys inside string content are
escaped and cannot match). Parsed rows are then re-checked properly.

Cache. When reading the default source, the window-filtered raw lines of each big table are
cached under `data/cache/aivillage/` (gitignored), keyed by file size, mtime and window, so a
second run with the same window skips the 1 minute memories scan. No cache is used with
`--source`.

Mapping choices.
- Chat (`kind="message"`): `chat_messages` is the source of truth; `event_id` is the chat
  message id, `raw_ref` is `chat_messages.jsonl.gz:<id>`. `channel` is the room name from
  `chat_rooms` (`general` throughout 2025). Agent speakers take the display name from
  `agents.name` and `actor_model` from `agents.model_string`. Human speakers take the
  `speakerName` from the matching `USER_TALK` event (`events.data.messageId` = chat id), with
  `actor_model = None` and an `identity` ref to `user:<user_speaker_id>` so a renamed handle can
  be joined up. A human whose handle equals an agent's display name (someone called himself
  "Gemini 2.5 Pro" in June 2025) becomes `"<name> (human)"`, so the tracer never mistakes a human
  impersonation for the agent. Human messages with `has_been_approved = false` were never shown
  to agents and are skipped (counted). An `AGENT_TALK` event without a chat row falls back to the
  event's own `content` (counted; zero in the 2025 window).
- Chat audience (inferred, never observed): every agent that acts in the window (chat, memory,
  computer, search, wait or pause) plus the speaker. Humans watching the site are not listed;
  they are an open, unknown audience. Agents inside a computer-use session may not have read
  the chat in practice, which is why this is `audience` and `readers` stays null.
- Chat refs: `@mention`s of agent names and of human handles seen in the window
  (`{"type": "mention", "target": <name>}`), longest name first, case-insensitive.
- Memories (`kind="memory"`): `agent_memories` rows whose `agent_id` belongs to the village
  (the table has no village id). Each row is a full snapshot written at consolidation; the full
  text is kept. `channel = "memory:<actor>"`, `audience = [actor]`.
- Computer use: `START_USING_COMPUTER.sessionGoal` becomes a `tool_call`, the
  `STOP_USING_COMPUTER.summary` a `tool_result`; `channel = "computer:<actor>"`,
  `audience = [actor]`, `raw_ref = events.jsonl.gz:<event id>`. `computer_use_turns` is skipped
  entirely (brief section 3.1), so what happened inside a session is a coverage gap.
- `SEARCH_HISTORY` becomes one `tool_call` whose text is the query plus the answer
  (channel `search:<actor>`, audience `[actor]`). There are none in June 2025.
- Everything else (`WAIT`, `PAUSE`, `USER_NAME_CHANGE`, ...) is not emitted; the model thinking
  in `data.output` is not used.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import date
from functools import partial
from pathlib import Path
from typing import Iterator

from stemma.schema import DATA, ROOT, events_path, iso, write_events

DATASET = "aivillage"  # default dataset name for the `aivillage` alias
VILLAGE_ID = "00ebc425-074c-466f-ab2d-5aa2efa445aa"
DEFAULT_SOURCE = ROOT / "data" / "aivillage"
CACHE_DIR = DATA / "cache" / "aivillage"
_CREATED = b'"created_at":"'
_CREATED_LOOSE = re.compile(rb'"created_at"\s*:\s*"(\d{4}-\d{2}-\d{2})')


# ---------------------------------------------------------------- streaming helpers

def _raw_lines(path: Path) -> Iterator[bytes]:
    """Yield raw byte lines of a .jsonl.gz file (zcat in a subprocess when available)."""
    if path.suffix != ".gz":
        with open(path, "rb") as f:
            yield from f
        return
    zcat = shutil.which("zcat")
    if zcat:
        proc = subprocess.Popen([zcat, str(path)], stdout=subprocess.PIPE, bufsize=1 << 20)
        try:
            assert proc.stdout is not None
            yield from proc.stdout
        finally:
            if proc.stdout:
                proc.stdout.close()
            proc.wait()
            if proc.returncode not in (0, None, -13):  # -13: SIGPIPE when stopped early
                raise RuntimeError(f"zcat failed on {path} (exit {proc.returncode})")
    else:
        with gzip.open(path, "rb") as f:
            yield from f


def _line_date(line: bytes) -> bytes:
    """Date (b'YYYY-MM-DD') of the row's top-level created_at, or b'' if absent."""
    i = line.rfind(_CREATED)
    if i >= 0:
        return line[i + len(_CREATED): i + len(_CREATED) + 10]
    found = _CREATED_LOOSE.findall(line)  # non-compact JSON; last match is the top-level field, as above
    return found[-1] if found else b""


def _window_lines(path: Path, start: str, end: str, cache: bool) -> list[bytes]:
    """Raw lines whose created_at date is within [start, end], optionally disk-cached.
    A missing file yields no lines: events and agent_memories are optional (docs/design/Q1_INPUT_FORMAT.md)."""
    if not path.exists():
        return []
    lo, hi = start.encode(), end.encode()
    cpath = None
    if cache:
        st = path.stat()
        key = hashlib.sha1(f"{path.name}|{st.st_size}|{int(st.st_mtime)}|{start}|{end}".encode()).hexdigest()[:16]
        cpath = CACHE_DIR / f"{path.name.split('.')[0]}_{start}_{end}_{key}.jsonl.gz"
        if cpath.exists():
            with gzip.open(cpath, "rb") as f:
                return f.readlines()
    out = [ln for ln in _raw_lines(path) if lo <= _line_date(ln) <= hi]
    if cpath is not None:
        cpath.parent.mkdir(parents=True, exist_ok=True)
        tmp = cpath.with_suffix(".tmp")
        with gzip.open(tmp, "wb", compresslevel=3) as f:
            f.writelines(out)
        os.replace(tmp, cpath)
    return out


def _table(src: Path, name: str) -> Path:
    """A table file in the swarm folder: gzipped or plain JSON Lines (gzipped preferred)."""
    gz = src / f"{name}.jsonl.gz"
    plain = src / f"{name}.jsonl"
    return plain if not gz.exists() and plain.exists() else gz


def _load_all(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def _in_window(created_at: str, start: str, end: str) -> bool:
    return start <= (created_at or "")[:10] <= end


def _mention_regex(names: set[str]) -> re.Pattern | None:
    names = {n for n in names if n}
    if not names:
        return None
    alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"@({alts})(?![\w.-]*\w)", re.IGNORECASE)


# ---------------------------------------------------------------- main entry

def villages(src: Path) -> list[str]:
    """Village ids present in a swarm folder's `agents` table."""
    p = _table(src, "agents")
    return sorted({a.get("village_id") for a in _load_all(p) if a.get("village_id")}) if p.exists() else []


def ingest(args, dataset: str | None = None, default_village: str | None = None) -> dict[str, int]:
    t0 = time.time()
    start = str(getattr(args, "start", None) or "2025-06-08")
    end = str(getattr(args, "end", None) or "2025-06-17")
    date.fromisoformat(start), date.fromisoformat(end)  # validate
    src_arg = getattr(args, "source", None)
    src = Path(src_arg) if src_arg else DEFAULT_SOURCE
    use_cache = src_arg is None and not getattr(args, "no_cache", False)
    dataset = getattr(args, "name", None) or dataset or "hf"
    out = Path(getattr(args, "out", None) or events_path(dataset))
    village = getattr(args, "village", None) or default_village
    if village is None:
        found = villages(src)
        if len(found) != 1:
            raise SystemExit(f"{src}: pass --village; villages found: {', '.join(found) or 'none'}")
        village = found[0]
    _ev = partial(_event, dataset)

    # Small tables.
    agents = {a["id"]: a for a in _load_all(_table(src, "agents")) if a.get("village_id") == village}
    rooms = {r["id"]: r for r in _load_all(_table(src, "chat_rooms")) if r.get("village_id") == village}
    agent_names = {a["name"] for a in agents.values()}

    def agent_name(aid: str | None) -> str:
        a = agents.get(aid or "")
        return a["name"] if a else f"agent:{aid}"

    def agent_model(aid: str | None) -> str | None:
        a = agents.get(aid or "")
        return a.get("model_string") if a else None

    counts: dict[str, int] = {}

    def bump(k: str, n: int = 1) -> None:
        counts[k] = counts.get(k, 0) + n

    # Events: human speaker names, agent talk fallback, computer use, search.
    active: set[str] = set()  # agent names that act in the window
    user_talk: dict[str, dict] = {}  # chat message id -> USER_TALK data
    agent_talk: dict[str, dict] = {}  # chat message id -> (event row)
    rows_out: list[dict] = []
    for ln in _window_lines(_table(src, "events"), start, end, use_cache):
        r = json.loads(ln)
        if r.get("village_id") != village or not _in_window(r.get("created_at"), start, end):
            continue
        d = r.get("data") or {}
        at = d.get("actionType")
        aid = d.get("agentId") or (d.get("speakerId") if at == "AGENT_TALK" else None)
        if aid in agents:
            active.add(agents[aid]["name"])
        if at == "USER_TALK":
            mid = d.get("messageId") or d.get("chatMessageId")
            if mid:
                user_talk[mid] = d
        elif at == "AGENT_TALK":
            if d.get("messageId"):
                agent_talk[d["messageId"]] = r
        elif at in ("START_USING_COMPUTER", "STOP_USING_COMPUTER"):
            actor = agent_name(aid)
            start_ev = at == "START_USING_COMPUTER"
            text = d.get("sessionGoal") if start_ev else d.get("summary")
            if not text:
                bump("computer_events_empty_skipped")
                continue
            rows_out.append(_ev(
                r["id"], r["created_at"], actor, agent_model(aid), f"computer:{actor}",
                "tool_call" if start_ev else "tool_result", text, [actor], [],
                f"events.jsonl.gz:{r['id']}",
            ))
            bump("computer_session_goals" if start_ev else "computer_session_summaries")
        elif at == "SEARCH_HISTORY":
            actor = agent_name(aid)
            text = f"SEARCH_HISTORY query: {d.get('query') or ''}"
            if d.get("startDay") is not None or d.get("endDay") is not None:
                text += f"\n(days {d.get('startDay')} to {d.get('endDay')})"
            text += f"\nanswer: {d.get('answerToQuery') or ''}"
            rows_out.append(_ev(
                r["id"], r["created_at"], actor, agent_model(aid), f"search:{actor}", "tool_call",
                text, [actor], [], f"events.jsonl.gz:{r['id']}",
            ))
            bump("search_history")
        elif at in ("TOOL_CALL", "TOOL_RESULT"):  # Stemma extension, written by `stemma import`
            actor = agent_name(aid)
            text = d.get("content") or ""
            if not text:
                bump("tool_events_empty_skipped")
                continue
            kind = "tool_call" if at == "TOOL_CALL" else "tool_result"
            rows_out.append(_ev(r["id"], r["created_at"], actor, agent_model(aid), f"tool:{actor}", kind, text,
                                [actor], [], f"events.jsonl.gz:{r['id']}"))
            bump(kind + "s")

    # Memories: filter by date, then by village agent id.
    mem_rows: list[dict] = []
    for ln in _window_lines(_table(src, "agent_memories"), start, end, use_cache):
        r = json.loads(ln)
        if r.get("agent_id") not in agents or not _in_window(r.get("created_at"), start, end):
            continue
        actor = agents[r["agent_id"]]["name"]
        active.add(actor)
        mem_rows.append(_ev(
            r["id"], r["created_at"], actor, agent_model(r["agent_id"]), f"memory:{actor}", "memory",
            r.get("content") or "", [actor], [], f"agent_memories.jsonl.gz:{r['id']}",
        ))
    bump("memories", len(mem_rows))
    rows_out.extend(mem_rows)

    # Chat.
    chat = []
    for ln in _window_lines(_table(src, "chat_messages"), start, end, use_cache):
        r = json.loads(ln)
        if r.get("room_id") in rooms and _in_window(r.get("created_at"), start, end):
            chat.append(r)
            if r.get("speaker_type") == "agent" and r.get("agent_speaker_id") in agents:
                active.add(agents[r["agent_speaker_id"]]["name"])
    human_names = {(d.get("speakerName") or "").strip() for d in user_talk.values()} - {""}
    mention_re = _mention_regex(agent_names | human_names)
    audience_all = sorted(active)
    seen_chat: set[str] = set()
    for r in chat:
        mid = r["id"]
        seen_chat.add(mid)
        room = rooms[r["room_id"]].get("name") or r["room_id"]
        refs: list[dict] = []
        if r.get("speaker_type") == "agent":
            aid = r.get("agent_speaker_id")
            actor, model = agent_name(aid), agent_model(aid)
            bump("chat_messages")
        else:
            if r.get("has_been_approved") is False:
                bump("user_messages_unapproved_skipped")
                continue
            ut = user_talk.get(mid) or {}
            actor = (ut.get("speakerName") or "").strip()
            if not actor:
                actor = f"user:{r.get('user_speaker_id')}"
                bump("user_messages_without_name")
            elif actor in agent_names:
                actor = f"{actor} (human)"
                bump("user_messages_agent_name_collision")
            model = None
            if r.get("user_speaker_id"):
                refs.append({"type": "identity", "target": f"user:{r['user_speaker_id']}"})
            bump("user_messages")
        text = r.get("content") or ""
        if r.get("reply_to_id"):
            refs.append({"type": "reply", "target": str(r["reply_to_id"])})
            bump("replies")
        refs.extend(_mentions(text, mention_re, agent_names | human_names))
        audience = sorted(set(audience_all) | ({actor} if model else set()))
        rows_out.append(_ev(mid, r["created_at"], actor, model, room, "message", text, audience, refs,
                            f"chat_messages.jsonl.gz:{mid}"))

    # AGENT_TALK events whose chat row is missing (fallback to the event's own content).
    for mid, r in agent_talk.items():
        if mid in seen_chat:
            continue
        d = r["data"]
        aid = d.get("speakerId")
        actor = agent_name(aid)
        room = (rooms.get(d.get("roomId") or "") or {}).get("name") or "general"
        text = d.get("content") or ""
        rows_out.append(_ev(mid, r["created_at"], actor, agent_model(aid), room, "message", text,
                            sorted(set(audience_all) | {actor}),
                            _mentions(text, mention_re, agent_names | human_names),
                            f"events.jsonl.gz:{r['id']}"))
        bump("agent_talk_without_chat_row")

    # Optional observed reads (docs/design/Q1_INPUT_FORMAT.md): one kind="read" event per row, targeting the item read.
    reads_path = _table(src, "reads")
    if reads_path.exists():
        known = {e["event_id"]: e for e in rows_out}
        opener = gzip.open if reads_path.suffix == ".gz" else open
        with opener(reads_path, "rt", encoding="utf-8") as fh:
            read_lines = fh.read().splitlines()
        for k, ln in enumerate(read_lines):
            if not ln.strip():
                continue
            r = json.loads(ln)
            if not _in_window(r.get("read_at"), start, end) or r.get("reader_id") not in agents:
                continue
            reader = agent_name(r["reader_id"])
            item = known.get(r.get("item_id"))
            rows_out.append(_ev(f"read:{k}", r["read_at"], reader, agent_model(r["reader_id"]),
                                item["channel"] if item else "unknown", "read", "", [reader],
                                [{"type": "read", "target": r.get("item_id")}], f"reads.jsonl:{k + 1}"))
            if item is not None:
                item["readers"] = sorted(set(item.get("readers") or []) | {reader})
            bump("reads")

    rows_out.sort(key=lambda e: (e["ts"], e["event_id"]))
    counts["active_agents"] = len(active)
    counts["total"] = write_events(rows_out, out)
    counts["seconds"] = int(round(time.time() - t0))
    order = ["chat_messages", "user_messages", "memories", "reads", "replies", "computer_session_goals",
             "computer_session_summaries", "search_history", "tool_calls", "tool_results", "total"]
    return {k: counts.get(k, 0) for k in order} | {k: v for k, v in counts.items() if k not in order}


def _mentions(text: str, rx: re.Pattern | None, names: set[str]) -> list[dict]:
    if rx is None or "@" not in text:
        return []
    canon = {n.lower(): n for n in names}
    out, seen = [], set()
    for m in rx.finditer(text):
        name = canon.get(m.group(1).lower(), m.group(1))
        if name not in seen:
            seen.add(name)
            out.append({"type": "mention", "target": name, "text": m.group(0)})
    return out


def _event(dataset, event_id, created_at, actor, model, channel, kind, text, audience, refs, raw_ref) -> dict:
    return {
        "event_id": event_id,
        "dataset": dataset,
        "ts": iso(created_at),
        "actor": actor,
        "actor_model": model,
        "channel": channel,
        "kind": kind,
        "text": text,
        "audience": audience,
        "readers": None,
        "refs": refs,
        "raw_ref": raw_ref,
    }
