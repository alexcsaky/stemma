#!/bin/sh
# Full reproduction after data ingest: canary ingest, real traces, evaluation, reports, export.
set -e
python -m stemma ingest canary
scripts/run_real_traces.sh
python -m stemma eval > eval/eval_output.md
python -m stemma report
python -m stemma export
