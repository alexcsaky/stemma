"""LLM access through the owner's Claude plan via `claude -p` (operator notes item 3-4).

- No tools, JSON output, short custom system prompt.
- Every result cached on disk keyed by a hash of (model, system, prompt).
- Concurrency capped by a process-wide semaphore (default 4, env STEMMA_LLM_CONCURRENCY).
- Every real call appended to costs.jsonl with token counts; cost marked "plan".
- Backs off on rate-limit / transient errors.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from stemma import progress
from stemma.schema import ROOT

CACHE_DIR = Path(os.environ.get("STEMMA_LLM_CACHE") or ROOT / "cache" / "llm")
COSTS = Path(os.environ.get("STEMMA_COSTS") or ROOT / "costs.jsonl")
_SEM = threading.BoundedSemaphore(int(os.environ.get("STEMMA_LLM_CONCURRENCY", "4")))
_LOCK = threading.Lock()
DEFAULT_SYSTEM = "You are a precise annotator. Reply with a single JSON value only, no prose, no code fences."
MODELS = {"haiku": "haiku", "sonnet": "sonnet"}


class LLMError(RuntimeError):
    pass


def _key(model: str, system: str, prompt: str) -> str:
    return hashlib.sha256(json.dumps([model, system, prompt]).encode()).hexdigest()


def extract_json(text: str):
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = t.find(open_c), t.rfind(close_c)
        if i != -1 and j > i:
            try:
                return json.loads(t[i : j + 1])
            except json.JSONDecodeError:
                continue
    raise LLMError(f"no JSON in reply: {text[:200]!r}")


CALLS: list[dict] = []  # this process's real calls (costs.jsonl is shared by every process)


def log_cost(rec: dict) -> None:
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **rec}
    with _LOCK, open(COSTS, "a") as f:
        f.write(json.dumps(rec) + "\n")
        CALLS.append(rec)
    progress.emit("llm", model=rec.get("model"), purpose=rec.get("purpose"), cached=False,
                  notional_usd=rec.get("notional_usd") or 0.0, is_error=bool(rec.get("is_error")))


def complete(prompt: str, model: str = "haiku", system: str = DEFAULT_SYSTEM, purpose: str = "",
             want_json: bool = True, timeout: int = 180, retries: int = 4, cache: bool = True):
    """Return parsed JSON (or raw text if want_json=False). Cached on disk."""
    k = _key(model, system, prompt)
    cp = CACHE_DIR / k[:2] / f"{k}.json"
    if cache and cp.exists():
        rec = json.loads(cp.read_text())
        progress.emit("llm", model=model, purpose=purpose, cached=True, notional_usd=0.0)
        return extract_json(rec["result"]) if want_json else rec["result"]
    if os.environ.get("STEMMA_LLM_OFFLINE"):
        raise LLMError("offline mode and no cached result")
    cmd = ["claude", "-p", "--model", MODELS.get(model, model), "--tools", "",
           "--output-format", "json", "--system-prompt", system]
    last = None
    for attempt in range(retries):
        with _SEM:
            t0 = time.time()
            try:
                env = {**os.environ, "MAX_THINKING_TOKENS": os.environ.get("STEMMA_THINKING_TOKENS", "0")}
                proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, env=env)
            except subprocess.TimeoutExpired:
                last = "timeout"
                continue
            except FileNotFoundError:  # not an LLM failure to retry or skip: stop the command with a plain reason
                raise SystemExit("the `claude` command was not found: install Claude Code (https://claude.com/claude-code) "
                                 "and sign in, or run without the LLM (--no-llm)") from None
        out = proc.stdout.strip()
        try:
            d = json.loads(out)
        except json.JSONDecodeError:
            last = (proc.stderr or out)[:300]
            time.sleep(min(60, 5 * 2**attempt))
            continue
        u = d.get("usage") or {}
        log_cost({"purpose": purpose, "model": model, "input_tokens": u.get("input_tokens", 0),
                  "cache_read_input_tokens": u.get("cache_read_input_tokens", 0),
                  "cache_creation_input_tokens": u.get("cache_creation_input_tokens", 0),
                  "output_tokens": u.get("output_tokens", 0),
                  "notional_usd": d.get("total_cost_usd"), "cost": "plan",
                  "seconds": round(time.time() - t0, 2), "is_error": d.get("is_error", False)})
        if d.get("is_error"):
            last = str(d.get("result"))[:300]
            if re.search(r"rate|limit|overload|429|529", last, re.I):
                time.sleep(min(300, 20 * 2**attempt))
            else:
                time.sleep(3)
            continue
        result = d.get("result", "")
        if want_json:
            try:
                parsed = extract_json(result)
            except LLMError as e:
                last = str(e)
                continue
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps({"model": model, "prompt": prompt[:2000], "result": result}))
        return parsed if want_json else result
    raise LLMError(f"claude -p failed after {retries} attempts: {last}")


def cost_summary() -> dict:
    tot = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "notional_usd": 0.0, "api_usd": 0.0}
    if not COSTS.exists():
        return tot
    for line in COSTS.read_text().splitlines():
        r = json.loads(line)
        tot["calls"] += 1
        tot["input_tokens"] += (r.get("input_tokens", 0) + r.get("cache_read_input_tokens", 0)
                                + r.get("cache_creation_input_tokens", 0))
        tot["output_tokens"] += r.get("output_tokens", 0)
        tot["notional_usd"] += r.get("notional_usd") or 0.0
        if r.get("cost") != "plan":
            tot["api_usd"] += r.get("usd", 0.0)
    tot["notional_usd"] = round(tot["notional_usd"], 4)
    return tot
