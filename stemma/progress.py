"""Progress reports from long-running commands, for the explorer's job runner (docs/design/EXPLORER_PHASE2.md).

When the environment variable STEMMA_PROGRESS names a file, each report is appended to it as one JSON line; otherwise
every call is a no-op, so the command line behaves exactly as before. The explorer runs each job as the same
`python -m stemma ...` command a researcher would type, with STEMMA_PROGRESS set, and streams the lines to the browser.

Report kinds:
- {"kind": "stage", "name": ..., "detail": ...}: a named step started;
- {"kind": "step", "name": ..., "done": n, "total": N}: progress within a step (throttled);
- {"kind": "llm", "model": ..., "purpose": ..., "cached": bool, "notional_usd": x}: one LLM prompt answered;
- {"kind": "result", ...}: a summary the command wants shown (counts, output paths).
"""
from __future__ import annotations

import json
import os
import threading
import time

_LOCK = threading.Lock()
_LAST: dict[str, float] = {}


def enabled() -> bool:
    return bool(os.environ.get("STEMMA_PROGRESS"))


def emit(kind: str, **fields) -> None:
    path = os.environ.get("STEMMA_PROGRESS")
    if not path:
        return
    rec = {"t": round(time.time(), 3), "kind": kind, **fields}
    line = json.dumps(rec, default=str) + "\n"
    with _LOCK:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass  # progress is best effort; the command itself must not fail because of it


def stage(name: str, detail: str = "") -> None:
    emit("stage", name=name, detail=detail)


def step(name: str, done: int, total: int | None, every: float = 0.25) -> None:
    """Progress within a step; reports at most every `every` seconds, plus the first and the last."""
    if not enabled():
        return
    now = time.time()
    with _LOCK:
        last = _LAST.get(name, 0.0)
        if done not in (0, 1) and done != total and now - last < every:
            return
        _LAST[name] = now
    emit("step", name=name, done=done, total=total)


def result(**fields) -> None:
    emit("result", **fields)


class Counter:
    """Thread-safe counter for work done in a pool: `c.tick()` after each item."""

    def __init__(self, name: str, total: int):
        self.name, self.total, self.done = name, total, 0
        self._lock = threading.Lock()
        step(name, 0, total)

    def tick(self, n: int = 1) -> None:
        with self._lock:
            self.done += n
            d = self.done
        step(self.name, d, self.total)


def tracked(name: str, fn, total: int):
    """Wrap `fn` so that each call ticks a Counter (for `executor.map(tracked(...), items)`)."""
    c = Counter(name, total)

    def run(*a, **k):
        try:
            return fn(*a, **k)
        finally:
            c.tick()
    return run
