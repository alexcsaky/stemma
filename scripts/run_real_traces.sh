#!/bin/sh
# Re-run every real-data trace with the LLM passes (cached calls are free on re-run), then render reports.
set -e
for s in o3_list_core o3_list o3_env_matrix; do python -m stemma trace --dataset aivillage --seed-id $s; done
for f in HUN_9_91 POL_16_38 SVK_14_59 CZE_9_69; do python -m stemma trace --dataset wiki --seed-id wiki_precision_$f; done
