"""`stemma import <format> <log> <folder>`: convert another framework's logs into a swarm folder in the default
(Hugging Face AI Village) layout, then check it with `stemma validate`. See docs/design/Q1_IMPORTERS.md.

Formats:
  otel       OpenTelemetry GenAI semantic-convention traces (OTLP JSON or ConsoleSpanExporter JSON)
  inspect    Inspect AI eval logs (.json, or .eval zip)
  langsmith  LangSmith / LangGraph run exports (JSON list or JSON Lines of runs)
  autogen    AutoGen AgentChat conversation logs (TaskResult / team state / message list as JSON)
  crewai     CrewAI `output_log_file` logs (.json or .txt)
  auto       guess from the file's content
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

FORMATS = {
    "otel": "stemma.importers.otel",
    "inspect": "stemma.importers.inspect_log",
    "langsmith": "stemma.importers.langsmith",
    "autogen": "stemma.importers.autogen",
    "crewai": "stemma.importers.crewai",
}


def sniff(path: Path) -> str:
    """Guess the format of a log file from its first bytes."""
    path = Path(path)
    if path.suffix == ".eval":
        return "inspect"
    head = path.read_bytes()[:200_000].decode("utf-8", "replace")
    checks = [
        ("otel", ("resourceSpans", "gen_ai.", '"span_id"')),
        ("inspect", ('"eval":', '"samples"', '"model_usage"')),
        ("langsmith", ('"run_type"', '"dotted_order"', '"parent_run_id"')),
        ("autogen", ('"models_usage"', '"TextMessage"', '"message_thread"', '"source"')),
        ("crewai", ('"task_name"', '"agent_role"', "Task Name:", '"status": "started"', '"agent"')),
    ]
    scores = {fmt: sum(k in head for k in keys) for fmt, keys in checks}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        raise SystemExit(f"cannot tell the format of {path}; pass it explicitly ({', '.join(FORMATS)})")
    return best


def import_log(fmt: str, log: Path, out: Path, swarm_id: str | None = None) -> dict:
    if fmt == "auto":
        fmt = sniff(log)
    mod = importlib.import_module(FORMATS[fmt])
    sw = mod.to_swarm(Path(log), swarm_id)
    counts = sw.write(Path(out))
    return {"format": fmt, "swarm": sw.swarm_id, **counts}


def import_cmd(args) -> int:
    from stemma import progress
    from stemma.validate import check

    progress.stage("importing", f"{args.format}: {args.log}")
    counts = import_log(args.format, Path(args.log), Path(args.out), args.swarm)
    print(json.dumps(counts))
    progress.stage("validating", str(args.out))
    res = check(Path(args.out))
    progress.result(counts=counts, out=str(args.out), valid=res["ok"], checks=res["lines"], villages=res["villages"])
    print("\n".join(res["lines"]))
    print("VALID" if res["ok"] else "INVALID")
    if res["ok"]:
        print(f"next: python -m stemma ingest hf --source {args.out} --name <dataset> --start <date> --end <date>")
    return 0 if res["ok"] else 1
