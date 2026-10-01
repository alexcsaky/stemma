"""End-to-end check for an importer: log -> swarm folder -> `ingest hf` -> trace one claim -> short summary.

    python -m stemma.importers.trace_check otel tests/fixtures/importers/otel_relay.json \\
        --regex Halvorsen --regex '\\b37(?:\\.4)?%'

Rules-only labels by default (no LLM calls); `--llm` uses the normal trace with LLM label refinement.
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from types import SimpleNamespace

from stemma.adapters import hf
from stemma.engine import trace as trace_mod
from stemma.engine.mentions import Seed
from stemma.importers import import_log
from stemma.importers.swarm import window
from stemma.schema import read_events, read_jsonl


def trace_log(fmt: str, log: Path, regexes: list[str], workdir: Path | None = None, use_llm: bool = False,
              correction_regexes: list[str] | None = None) -> dict:
    """Import, ingest and trace; returns counts, events, mentions, edges and the ledger path."""
    work = Path(workdir or tempfile.mkdtemp(prefix="stemma_import_"))
    folder = work / "swarm"
    counts = import_log(fmt, Path(log), folder)
    start, end = window(folder)
    parquet = work / "events.parquet"
    ingest_counts = hf.ingest(SimpleNamespace(source=str(folder), village=counts["swarm"], start=start, end=end,
                                              out=str(parquet), no_cache=True, name=f"import_{counts['format']}"))
    events = read_events(parquet)
    seed = Seed(seed_id="claim", dataset=f"import_{counts['format']}", regexes=list(regexes),
                correction_regexes=list(correction_regexes or []), description="imported-log check")
    original = trace_mod.load_dataset
    trace_mod.load_dataset = lambda *a, **k: (seed.dataset, events, {"claim": seed})
    try:
        ledger = trace_mod.trace(seed.dataset, "claim", use_llm=use_llm, quiet=True, out=work / "ledger.jsonl")
    finally:
        trace_mod.load_dataset = original
    rows = read_jsonl(ledger)
    return {"import": counts, "ingest": ingest_counts, "events": events, "ledger": ledger,
            "mentions": [r for r in rows if r["type"] == "mention"], "edges": [r for r in rows if r["type"] == "edge"],
            "checks": [r for r in rows if r["type"] == "check"]}


def summary(res: dict) -> list[str]:
    ms = {m["mention_id"]: m for m in res["mentions"]}
    by_event = {e["event_id"]: e for e in res["events"]}
    lines = [f"import: {res['import']}",
             f"events: {len(res['events'])} ({', '.join(f'{k} {v}' for k, v in _kinds(res['events']).items())})",
             f"mentions: {len(res['mentions'])}; edges: {len(res['edges'])}"]
    for m in res["mentions"]:
        e = by_event.get(m["event_id"], {})
        lines.append(f"  {m['ts'][:19]}  {m['actor']:<18} {e.get('kind', '?'):<11} {m['span_text'][:80]!r}")
    for e in res["edges"]:
        c, p = ms[e["child_mention"]], ms[e["parent_mention"]]
        lines.append(f"  edge {p['actor']} -> {c['actor']}  grade {e['grade']}  labels {e['labels']}  "
                     f"({e['evidence']['text'].split(';')[0]})")
    return lines


def _kinds(events: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in events:
        out[e["kind"]] = out.get(e["kind"], 0) + 1
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("format")
    ap.add_argument("log")
    ap.add_argument("--regex", action="append", required=True)
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args(argv)
    print("\n".join(summary(trace_log(a.format, Path(a.log), a.regex, use_llm=a.llm))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
