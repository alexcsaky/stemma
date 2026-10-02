"""Command-line entry: python -m stemma <command>."""
from __future__ import annotations

import argparse
import importlib
import sys


def _call(module: str, func: str, args) -> int:
    mod = importlib.import_module(module)
    rv = getattr(mod, func)(args)
    return int(rv or 0)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="stemma", description="Trace how one claim spreads and mutates inside an agent swarm.")
    sub = p.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest", help="load a dataset into the common event table")
    ing.add_argument("dataset", choices=["hf", "aivillage", "wiki", "operon", "canary"],
                     help="hf: a swarm folder in the Hugging Face layout (aivillage: alias with AI Village defaults)")
    ing.add_argument("--start", default="2025-06-08", help="hf: first UTC date (inclusive)")
    ing.add_argument("--end", default="2025-06-17", help="hf: last UTC date (inclusive)")
    ing.add_argument("--source", default=None, help="override the raw data location")
    ing.add_argument("--village", default=None,
                     help="hf: village id to load (default: the only village in the folder; "
                          "aivillage: the 2025 village 00ebc425-...)")
    ing.add_argument("--name", default=None, help="hf: dataset name of the event table (default: hf, or aivillage)")
    ing.add_argument("--run", default=None, help="canary: run folder (default: all runs)")
    ing.add_argument("--out", default=None, help="hf: event table to write (default data/events/<name>.parquet)")

    can = sub.add_parser("canary", help="synthetic swarm with planted claims and exact ground truth")
    csub = can.add_subparsers(dest="canary_cmd", required=True)
    cr = csub.add_parser("run", help="run one canary swarm")
    cr.add_argument("--agents", type=int, default=12)
    cr.add_argument("--rounds", type=int, default=6)
    cr.add_argument("--seed", type=int, default=0)
    cr.add_argument("--config", default="default", help="default | corroboration | pharmacy | paraphrase | dev:<scenario>:<design> (devswarm.py)")
    cr.add_argument("--out", default=None)
    cr.add_argument("--dry", action="store_true", help="scripted agents, no LLM calls (for tests)")
    csub.add_parser("list", help="list canary runs")

    tr = sub.add_parser("trace", help="trace one seed claim; writes a ledger")
    tr.add_argument("--dataset", required=True)
    tr.add_argument("--seed-id", default=None, help="a seed in seeds.yaml (or `all` for a canary run); with --describe, "
                                                     "the name of the new claim (default: from the description)")
    tr.add_argument("--describe", default=None, metavar="TEXT",
                    help="trace a claim from a plain description instead of a seed in seeds.yaml (names and figures "
                         "in the text become the seed)")
    tr.add_argument("--events", default=None, help="event table to read (default data/events/<dataset>.parquet)")
    tr.add_argument("--run", default=None, help="canary run folder")
    tr.add_argument("--no-llm", action="store_true", help="rule-based labels only")
    tr.add_argument("--match", choices=["exact", "llm"], default="exact",
                    help="exact: names and figures only (default); llm: also reworded mentions via an LLM judge")
    tr.add_argument("--out", default=None)

    ta = sub.add_parser("trace-all", help="find and trace every claim in a swarm without seeds; writes one ledger per "
                                          "claim and a ranked index (claims.jsonl)")
    ta.add_argument("swarm", help="a run folder with events.jsonl, an events file, or an ingested dataset name")
    ta.add_argument("--no-llm", action="store_true", help="rule-based statements and grouping (no LLM calls)")
    ta.add_argument("--min-agents", type=int, default=2, help="trace claims stated by at least this many agents")
    ta.add_argument("--start", default=None, help="first timestamp or date to read (inclusive)")
    ta.add_argument("--end", default=None, help="last timestamp or date to read (inclusive)")
    ta.add_argument("--workers", type=int, default=4, help="parallel LLM prompts")
    ta.add_argument("--out", default=None, help="output folder (default out/traceall/<swarm>)")

    ev = sub.add_parser("eval", help="evaluate Stemma against baselines")
    ev.add_argument("--no-llm-baseline", action="store_true")
    ev.add_argument("--out", default="eval/results.json")

    rp = sub.add_parser("report", help="write self-contained HTML (+PNG) reports")
    rp.add_argument("--ledger", default=None, help="one ledger file; default: all standard traces")
    rp.add_argument("--no-png", action="store_true")

    ex = sub.add_parser("export", help="PROV-JSON and Docent-style metadata from ledgers (stretch S2)")
    ex.add_argument("--ledger", default=None)

    sub.add_parser("status", help="print environment, data and cost status")

    dc = sub.add_parser("discover", help="rank claims recurring across 3+ agents with rising certainty")
    dc.add_argument("--start", default="2025-06-08", help="first UTC date (inclusive)")
    dc.add_argument("--end", default="2025-06-17", help="last UTC date (inclusive)")
    dc.add_argument("--top", type=int, default=20)
    dc.add_argument("--llm", action="store_true", help="judge the top 30 with claude -p (haiku), cached")
    dc.add_argument("--events", nargs="*", default=None, help="event parquet files (default: aivillage_scan_*)")
    dc.add_argument("--min-agents", type=int, default=3)
    dc.add_argument("--out", default=None, help="result file (default out/discovery/<events>_<start>_<end>.json)")
    from stemma.fairtest.cli import add_parser as _fairtest_parser
    _fairtest_parser(sub)
    cv = sub.add_parser("convert", help="turn one flat JSON Lines log into a swarm folder, using a YAML field mapping")
    cv.add_argument("log")
    cv.add_argument("mapping")
    cv.add_argument("out")
    im = sub.add_parser("import", help="convert another framework's logs (OpenTelemetry GenAI, Inspect AI, LangSmith, "
                                       "AutoGen, CrewAI) into a swarm folder")
    im.add_argument("format", choices=["auto", "otel", "inspect", "langsmith", "autogen", "crewai"])
    im.add_argument("log")
    im.add_argument("out")
    im.add_argument("--swarm", default=None, help="village id to write (default: the log's file name)")
    mp = sub.add_parser("map", help="draft a stemma-map.yaml for `convert` from sample rows (LLM-assisted; a person confirms)")
    mp.add_argument("sample", help="JSON Lines (or JSON list) sample of the log")
    mp.add_argument("--out", default="stemma-map.yaml")
    mp.add_argument("--rows", type=int, default=6, help="rows shown to the LLM")
    mp.add_argument("--model", default="sonnet", help="claude -p model alias (default sonnet)")
    mp.add_argument("--no-llm", action="store_true", help="rule-based guess only")
    mp.add_argument("--yes", action="store_true", help="confirm without asking (still refused if checks fail)")
    mp.add_argument("--mapping", default=None, help="check (and with --yes confirm) this mapping file instead of "
                                                     "proposing one, e.g. a draft after editing it")
    sv = sub.add_parser("serve", help="the explorer: a local web app over stored traces (docs/design/Q7_EXPLORER.md)")
    sv.add_argument("workspace", nargs="?", default="workspace", help="workspace folder (created if missing; default ./workspace)")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--ledgers", action="append", default=None, help="extra folder of seeded ledgers (repeatable)")
    sv.add_argument("--traceall", action="append", default=None, help="extra folder of trace-all output (repeatable)")
    sv.add_argument("--no-browser", action="store_true", help="do not open a browser")
    vw = sub.add_parser("views", help="explorer views from the command line: generate defaults, ask, export, gallery")
    vsub = vw.add_subparsers(dest="views_cmd", required=True)
    for name, hlp in (("defaults", "generate and check the default view of each trace (LLM; falls back to the fixed layout)"),
                      ("ask", "answer a question with a new checked view"), ("export", "export a view as self-contained HTML"),
                      ("gallery", "render the default view of every trace to <workspace>/gallery"), ("list", "list saved views")):
        x = vsub.add_parser(name, help=hlp)
        x.add_argument("workspace", nargs="?", default="workspace")
        x.add_argument("--swarm", default=None)
        x.add_argument("--claim", default=None)
        if name == "defaults":
            x.add_argument("--force", action="store_true", help="regenerate even when a checked default exists")
            x.add_argument("--no-llm", action="store_true", help="only check and render the fixed layouts")
            x.add_argument("--workers", type=int, default=3)
        if name == "ask":
            x.add_argument("--question", "-q", required=True)
        if name == "export":
            x.add_argument("--view", default="default")
            x.add_argument("--out", default=None)
        if name == "gallery":
            x.add_argument("--fixed", action="store_true", help="render the fixed layouts, not the generated defaults")
    va = sub.add_parser("validate", help="check a swarm folder against the default (Hugging Face AI Village) layout")
    va.add_argument("folder")
    return p


COMMANDS = {
    "ingest": ("stemma.adapters", "ingest_cmd"),
    "canary": ("stemma.canary.swarm", "canary_cmd"),
    "trace": ("stemma.engine.trace", "trace_cmd"),
    "trace-all": ("stemma.engine.traceall", "trace_all_cmd"),
    "eval": ("stemma.evaluate", "eval_cmd"),
    "report": ("stemma.report.html", "report_cmd"),
    "status": ("stemma.status", "status_cmd"),
    "discover": ("stemma.discover", "discover_cmd"),
    "export": ("stemma.export", "export_cmd"),
    "validate": ("stemma.validate", "validate_cmd"),
    "convert": ("stemma.convert", "convert_cmd"),
    "import": ("stemma.importers", "import_cmd"),
    "map": ("stemma.mapper", "map_cmd"),
    "fairtest": ("stemma.fairtest.cli", "fairtest_cmd"),
    "serve": ("stemma.explorer.server", "serve_cmd"),
    "views": ("stemma.explorer.cli", "views_cmd"),
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    module, func = COMMANDS[args.cmd]
    return _call(module, func, args)


if __name__ == "__main__":
    sys.exit(main())
