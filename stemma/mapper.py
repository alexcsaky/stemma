"""`stemma map <sample.jsonl>`: draft a `stemma-map.yaml` for `stemma convert` from a few sample rows.

1. Reads the first rows of the log and lists every field (dotted paths, as `convert` uses them), how often it is
   filled and an example value.
2. Proposes a mapping: an LLM (one `claude -p` call, cached; default model sonnet) sees the field list, a few rows
   and a rule-based guess, and returns the mapping as JSON. With `--no-llm` (or if the call fails) the rule-based
   guess is used.
3. Checks the draft: every mapped path must exist in the sample, `kinds` values must occur, and the sample is
   converted into a temporary folder and run through `stemma validate`.
4. Prints what is missing and what each gap costs, then asks a person to confirm. The file is written with
   `confirmed: true` only after a "y" (or `--yes`); otherwise it is written as a draft (`confirmed: false`), and
   `stemma convert` refuses drafts.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

import yaml

from stemma.convert import _get, convert

FIELDS = {  # mapping key -> (required, what it is, cost when absent)
    "id": (True, "unique row id", None),
    "time": (True, "timestamp (ISO 8601 or epoch milliseconds)", None),
    "sender": (True, "who wrote the row (agent name or id)", None),
    "text": (True, "the message or memory text", None),
    "channel": (False, "room, channel, thread or conversation id",
                "every message goes to one room 'general', so exposure is inferred across the whole swarm"),
    "model": (False, "model name of the sender", "agents have no model; per-model comparisons are not possible"),
    "kind": (False, "field telling message, memory and read rows apart", "every row is treated as a chat message"),
    "read_target": (False, "for read rows: id of the item read", "no reads: parent links are grade C at best"),
    "reply_to": (False, "id of the message this row replies to", "no replies: reply links are not used as evidence"),
}
SPEC = "\n".join(f"- {k}: {d}{' (required)' if req else ''}" for k, (req, d, _) in FIELDS.items())
PROMPT = """You map a JSON Lines log from a multi-agent LLM system onto Stemma's field mapping (a YAML file).
Mapping keys:
{spec}
- kinds: only if `kind` is set: {{"message": [values], "memory": [values], "read": [values]}}; rows with other
  values are skipped. Memory rows are an agent's notes or state; read rows record that an agent read an item.
- swarm: a short id for this swarm.
Values are dotted paths into a row, as in the field list (use [n] for list items, e.g. refs[0].target).
If the log has no id or no time field, use the special value _row (the row number) for that key.
Only use paths that appear in the field list. Leave a key out if no field fits; do not guess.

Field list (path, share of rows filled, example):
{fields}

First rows:
{rows}

A rule-based guess, which may be wrong:
{guess}

Reply with JSON only: {{"mapping": {{...}}, "notes": ["short notes on anything uncertain or lost"]}}"""

NAME_HINTS = {
    "id": [r"^(event_)?id$", r"message_?id$", r"^uuid$", r"_id$"],
    "time": [r"^(ts|time|timestamp|created_at|created|datetime|date|start_time)$", r"time|_at$|date"],
    "sender": [r"^(sender|speaker|author|actor|agent|agent_name|from|source|name|role|user)$", r"sender|speaker|author|actor|agent"],
    "text": [r"^(text|content|message|body|msg|output|utterance)$", r"text|content|message|body"],
    "channel": [r"^(channel|room|room_id|thread|thread_id|conversation_id|chat_id|topic)$", r"channel|room|thread|conversation"],
    "model": [r"^(model|model_name|actor_model|model_string|llm)$", r"model"],
    "kind": [r"^(kind|type|event_type|event|action|msg_type)$"],
    "reply_to": [r"^(reply_to|reply_to_id|in_reply_to|parent_id|parent_message_id|parent)$", r"reply"],
}


def read_sample(path: Path, n: int = 200) -> list[dict]:
    rows = []
    text = Path(path).read_text(encoding="utf-8")
    try:
        v = json.loads(text)
        rows = v if isinstance(v, list) else [v]
    except json.JSONDecodeError:
        for ln in text.splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
            if len(rows) >= n:
                break
    return [r for r in rows[:n] if isinstance(r, dict)]


def field_paths(rows: list[dict], max_depth: int = 4) -> dict[str, dict]:
    """Dotted paths with fill share, example value and type, over the sample."""
    stats: dict[str, dict] = {}

    def walk(v, path, depth, seen):
        if isinstance(v, dict) and depth < max_depth:
            for k, x in v.items():
                walk(x, f"{path}.{k}" if path else str(k), depth + 1, seen)
        elif isinstance(v, list) and v and isinstance(v[0], dict) and depth < max_depth:
            walk(v[0], f"{path}[0]", depth + 1, seen)
        elif path and path not in seen:
            seen.add(path)
            s = stats.setdefault(path, {"n": 0, "example": None, "types": Counter(), "values": Counter()})
            if v not in (None, "", []):
                s["n"] += 1
                if s["example"] is None:
                    s["example"] = v
                s["types"][type(v).__name__] += 1
                if isinstance(v, (str, int)) and len(str(v)) <= 40:
                    s["values"][str(v)] += 1

    for r in rows:
        walk(r, "", 0, set())
    for s in stats.values():
        s["share"] = round(s["n"] / max(1, len(rows)), 2)
    return stats


def varied(rows: list[dict], n: int) -> list[dict]:
    """Up to n rows, chosen so that different row shapes and type-like values are all shown (logs often start
    with one kind of row only)."""
    def sig(r):
        typ = next((str(r[k]) for k in ("kind", "type", "event_type", "event", "action", "run_type", "role", "status")
                    if k in r and isinstance(r[k], (str, int))), "")
        return (tuple(sorted(r)), typ)
    picked, seen = [], set()
    for r in rows:
        if sig(r) not in seen:
            seen.add(sig(r))
            picked.append(r)
    for r in rows:
        if len(picked) >= n:
            break
        if not any(r is p for p in picked):
            picked.append(r)
    return picked[:n]


def _looks_time(v) -> bool:
    if isinstance(v, (int, float)) and 1e11 < v < 1e14:
        return True
    return isinstance(v, str) and bool(re.match(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", v))


def guess(rows: list[dict], stats: dict[str, dict] | None = None) -> dict:
    """Rule-based mapping from field names and values."""
    stats = stats or field_paths(rows)
    out: dict = {}
    used: set[str] = set()
    for key in ("time", "id", "text", "sender", "channel", "model", "reply_to", "kind"):
        best = None
        for pat in NAME_HINTS[key]:
            for p, s in stats.items():
                leaf = re.sub(r"\[\d+\]", "", p.split(".")[-1]).lower()
                if p in used or s["share"] < 0.3 or not re.search(pat, leaf):
                    continue
                if key == "time" and not _looks_time(s["example"]):
                    continue
                if key == "id" and len(s["values"]) < 0.9 * s["n"]:
                    continue  # ids are unique
                if key == "text" and not isinstance(s["example"], str):
                    continue
                if key == "kind" and not (1 < len(s["values"]) <= 12):
                    continue
                score = (s["share"], -p.count("."), len(str(s["example"])) if key == "text" else 0)
                if best is None or score > best[0]:
                    best = (score, p)
            if best:
                break
        if best:
            out[key] = best[1]
            used.add(best[1])
    if "kind" in out:
        vals = list(stats[out["kind"]]["values"])
        kinds = {"message": [v for v in vals if re.search(r"message|chat|post|say|talk|reply|utter", v, re.I)],
                 "memory": [v for v in vals if re.search(r"memor|note|state|scratch", v, re.I)],
                 "read": [v for v in vals if re.search(r"read|view|receive|see", v, re.I)]}
        kinds = {k: v for k, v in kinds.items() if v}
        if kinds.get("message"):
            out["kinds"] = kinds
        else:
            out.pop("kind")
    return out


def _clean(m: dict, stats: dict[str, dict]) -> tuple[dict, list[str]]:
    """Keep known keys whose paths occur in the sample; report what was dropped."""
    out, problems = {}, []
    for k, v in (m or {}).items():
        if k in ("swarm", "confirmed") or (k in ("id", "time") and v == "_row"):
            out[k] = v
        elif k == "kinds":
            if isinstance(v, dict):
                out[k] = {kk: [str(x) for x in (vv if isinstance(vv, list) else [vv])] for kk, vv in v.items()
                          if kk in ("message", "memory", "read") and vv not in (None, [], "")}
        elif k in FIELDS:
            if not isinstance(v, str) or not v:
                continue
            base = re.sub(r"\[\d+\]", "[0]", v)
            if v in stats or base in stats or any(p.startswith(base + ".") or p.startswith(base + "[") for p in stats):
                out[k] = v
            else:
                problems.append(f"dropped {k}: {v!r} is not a field in the sample")
        else:
            problems.append(f"dropped unknown key {k!r}")
    return out, problems


def map_prompt(rows: list[dict], n_show: int = 6, stats: dict | None = None, g: dict | None = None) -> str:
    """The prompt `propose` sends (also used to estimate the cost before running)."""
    stats = stats or field_paths(rows)
    g = g if g is not None else guess(rows, stats)

    def short(v):
        s = json.dumps(v, ensure_ascii=False)
        return s if len(s) <= 300 else s[:300] + "..."

    fields = "\n".join(f"{p}  {s['share']}  {short(s['example'])}" for p, s in sorted(stats.items()))
    shown = "\n".join(json.dumps(r, ensure_ascii=False)[:1200] + ("..." if len(json.dumps(r)) > 1200 else "")
                      for r in varied(rows, n_show))
    return PROMPT.format(spec=SPEC, fields=fields[:12000], rows=shown, guess=json.dumps(g))


def propose(rows: list[dict], use_llm: bool = True, model: str = "sonnet", n_show: int = 6) -> tuple[dict, list[str], str]:
    """Return (mapping, notes, source) where source is "llm:<model>" or "rules"."""
    stats = field_paths(rows)
    g = guess(rows, stats)
    if not use_llm:
        return g, [], "rules"
    from stemma.llm import LLMError, complete

    prompt = map_prompt(rows, n_show, stats, g)
    try:
        res = complete(prompt, model=model, purpose="map", timeout=240)
    except LLMError as e:
        return g, [f"LLM call failed ({e}); using the rule-based guess"], "rules"
    m = res.get("mapping") if isinstance(res, dict) else None
    notes = [str(x) for x in (res.get("notes") or [])] if isinstance(res, dict) else []
    if not isinstance(m, dict):
        return g, notes + ["LLM reply had no mapping; using the rule-based guess"], "rules"
    return m, notes, f"llm:{model}"


def check_mapping(mapping: dict, rows: list[dict], sample_path: Path) -> list[str]:
    """Lines saying what is missing or wrong with a mapping on these rows."""
    from stemma.validate import check

    stats = field_paths(rows)
    lines = []
    for k, (req, desc, cost) in FIELDS.items():
        p = mapping.get(k)
        if not p:
            hint = f"; if the log has none, `{k}: _row` uses the row number" + (" (order only, not real times)" if k == "time" else "")
            lines.append(f"{'MISSING' if req else 'ABSENT '} {k}: {desc}" + (hint if k in ("id", "time") else "" if req else f"; {cost}"))
            continue
        if p == "_row":
            lines.append(f"OK      {k} <- row number")
            continue
        filled = sum(1 for r in rows if _get(r, p) not in (None, ""))
        share = filled / max(1, len(rows))
        tag = "OK     " if share >= 0.95 or (not req) else "SPARSE "
        lines.append(f"{tag} {k} <- {p} (filled in {filled}/{len(rows)} sample rows)")
    if mapping.get("kind"):
        vals = Counter(str(_get(r, mapping["kind"])) for r in rows)
        listed = {v for vs in (mapping.get("kinds") or {}).values() for v in vs}
        unknown = [v for v in mapping.get("kinds", {}).get("message", []) + mapping.get("kinds", {}).get("memory", [])
                   + mapping.get("kinds", {}).get("read", []) if v not in vals]
        if unknown:
            lines.append(f"WARN    kinds values not in the sample: {', '.join(unknown)}")
        skipped = {v: n for v, n in vals.items() if v not in listed}
        if skipped:
            lines.append("INFO    rows skipped by kind: " + ", ".join(f"{v} ({n})" for v, n in skipped.items()))
        if (mapping.get("kinds") or {}).get("read") and not mapping.get("read_target"):
            lines.append("MISSING read_target: read rows are listed but no field names the item read")
    if any(not mapping.get(k) for k, (req, _, _) in FIELDS.items() if req):
        lines.append("INVALID: required fields are missing; convert cannot run")
        return lines
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "sample.jsonl"
        log.write_text("".join(json.dumps(r) + "\n" for r in rows))
        try:
            counts = convert(log, mapping, Path(tmp) / "swarm")
        except Exception as e:  # noqa: BLE001 (report any conversion error to the person)
            lines.append(f"FAIL    converting the sample: {type(e).__name__}: {e}")
            return lines
        lines.append(f"INFO    sample converts to {counts}")
        res = check(Path(tmp) / "swarm")
        lines += ["validate: " + ln for ln in res["lines"]]
        lines.append("validate: " + ("VALID" if res["ok"] else "INVALID"))
    return lines


def map_cmd(args) -> int:
    sample = Path(args.sample)
    rows = read_sample(sample)
    if not rows:
        print(f"{sample}: no JSON object rows")
        return 1
    try:
        from stemma.importers import sniff
        fmt = sniff(sample)
        print(f"note: this looks like {fmt} output; `stemma import {fmt}` reads it with its structure "
              "(model inputs as reads, tool calls, memory), which a flat mapping cannot.\n")
    except SystemExit:
        pass
    from stemma import progress
    if getattr(args, "mapping", None):  # check (and confirm) a mapping someone has written or edited
        mapping = yaml.safe_load(Path(args.mapping).read_text()) or {}
        if not isinstance(mapping, dict):
            print(f"{args.mapping}: not a YAML mapping")
            return 1
        mapping.pop("confirmed", None)
        notes, source = [], f"file {Path(args.mapping).name}"
    else:
        progress.stage("proposing a mapping" + ("" if args.no_llm else f" (LLM, {args.model})"), f"{len(rows)} sample rows")
        mapping, notes, source = propose(rows, use_llm=not args.no_llm, model=args.model, n_show=args.rows)
    progress.stage("checking the mapping on the sample")
    mapping, problems = _clean(mapping, field_paths(rows))
    mapping.setdefault("swarm", sample.stem)
    lines = check_mapping(mapping, rows, sample)
    print(f"proposed by {source} from {len(rows)} rows of {sample}:\n")
    print(yaml.safe_dump(mapping, sort_keys=False).rstrip())
    print()
    for ln in problems + [f"NOTE    {n}" for n in notes] + lines:
        print(ln)
    ok = not any(ln.startswith(("MISSING", "INVALID", "FAIL")) or ln.endswith("INVALID") for ln in lines)
    confirmed = False
    if ok and args.yes:
        confirmed = True
    elif ok and sys.stdin.isatty():
        confirmed = input(f"\nWrite this mapping to {args.out} as confirmed? [y/N] ").strip().lower() == "y"
    mapping["confirmed"] = confirmed
    out = Path(args.out)
    header = (f"# stemma-map.yaml proposed by {source} from {sample.name}; see stemma/convert.py for the keys.\n"
              + ("" if confirmed else "# DRAFT: check every field against your log, then set confirmed: true.\n"))
    out.write_text(header + yaml.safe_dump(mapping, sort_keys=False))
    print(f"\nwrote {out} ({'confirmed' if confirmed else 'draft, not confirmed'})")
    progress.result(out=str(out), source=source, ok=ok, confirmed=confirmed, lines=problems + [f"NOTE    {n}" for n in notes] + lines)
    if confirmed:
        print(f"next: python -m stemma convert {sample} {out} <swarm folder>")
    return 0 if ok else 1
