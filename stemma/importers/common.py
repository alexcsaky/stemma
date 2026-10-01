"""Helpers shared by the importers: reading JSON or JSON Lines, and pulling plain text out of the many message
shapes that agent frameworks log (OpenTelemetry parts, OpenAI-style content lists, LangChain serialised
messages, Inspect content blocks)."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

SKIP_PARTS = {"reasoning", "thinking", "redacted_thinking", "image", "image_url", "audio", "video", "blob", "file",
              "uri", "tool_call", "tool_use", "function_call", "server_tool_use"}


def load_json_or_lines(path: Path) -> list:
    """A JSON file (one value, or a list) or JSON Lines; gzipped or plain. Returns a list of top-level values."""
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        raw = f.read()
    s = raw.strip()
    if not s:
        return []
    try:
        v = json.loads(s)
        return v if isinstance(v, list) else [v]
    except json.JSONDecodeError:
        return [json.loads(ln) for ln in s.splitlines() if ln.strip()]


def maybe_json(v):
    """Parse a JSON string value (OpenTelemetry stores structured attributes as JSON strings); else return as is."""
    if isinstance(v, str) and v[:1] in "[{":
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return v
    return v


def content_text(x) -> str:
    """Plain text of a message, a message content or a list of content parts (non-text parts are left out)."""
    if isinstance(x, str):
        v = maybe_json(x)  # a JSON-encoded message list stays parseable; other JSON text (a tool result) is kept as is
        return (content_text(v) or x) if v is not x else x
    if x is None:
        return ""
    if isinstance(x, (int, float, bool)):
        return str(x)
    if isinstance(x, list):
        return "\n".join(t for t in (content_text(p) for p in x) if t)
    if isinstance(x, dict):
        typ = x.get("type")
        if typ in SKIP_PARTS:
            return ""
        if "kwargs" in x and isinstance(x["kwargs"], dict):  # LangChain constructor form
            return content_text(x["kwargs"].get("content"))
        if "data" in x and isinstance(x["data"], dict) and "content" in x["data"]:  # LangChain message_to_dict form
            return content_text(x["data"]["content"])
        for k in ("parts", "content", "text", "message", "response", "result", "output"):
            if k in x and x[k] is not None:
                return content_text(x[k])
    return ""


def role_of(x) -> str:
    """Normalised role of a message dict: system, user, assistant, tool (or "")."""
    if not isinstance(x, dict):
        return ""
    r = x.get("role") or x.get("type") or ""
    if "kwargs" in x and isinstance(x.get("id"), list):  # LangChain constructor: id[-1] is the class name
        r = x["id"][-1]
    r = str(r).lower()
    for want, keys in (("system", ("system", "developer")), ("user", ("user", "human")),
                       ("assistant", ("assistant", "ai", "model", "bot")), ("tool", ("tool", "function"))):
        if any(k in r for k in keys):
            return want
    return r


def name_of(x) -> str | None:
    if not isinstance(x, dict):
        return None
    if isinstance(x.get("kwargs"), dict):
        return x["kwargs"].get("name")
    if isinstance(x.get("data"), dict) and x["data"].get("name"):
        return x["data"]["name"]
    return x.get("name")


def short_id(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12]


def stem(path: Path) -> str:
    """File name without .gz and the format suffix (keeps dots inside the name, e.g. run_v0.4.json -> run_v0.4)."""
    name = Path(path).name
    for suf in (".gz", ".jsonl", ".json", ".eval", ".txt"):
        name = name.removesuffix(suf)
    return name
