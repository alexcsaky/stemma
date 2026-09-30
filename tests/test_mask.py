"""Tests for the masked fair-test condition."""
import json
from pathlib import Path

import pytest

from stemma.canary.mask import mask_events, mask_text, names_to_mask

GT = {"claims": [
    {"token": "Veltrane", "tokens": ["Veltrane"], "source": "Veltrane Consumer Panel"},
    {"token": "Harlow", "tokens": ["Harlow", "Stenbury"], "source": "Harlow Omnibus / Stenbury Panel"},
]}


def test_names_include_tokens_and_sources_longest_first():
    names = names_to_mask(GT)
    assert {"Veltrane", "Veltrane Consumer Panel", "Harlow", "Stenbury", "Stenbury Panel"} <= set(names)
    assert names.index("Veltrane Consumer Panel") < names.index("Veltrane")


def test_mask_text_hides_names_and_keeps_numbers():
    t = mask_text("Veltrane Consumer Panel says 37.4%; A09's Veltrane-derived figure; Stenbury's panel agrees",
                  names_to_mask(GT))
    assert "eltrane" not in t and "Stenbury" not in t
    assert "37.4%" in t and t.count("[source]") == 3


def test_mask_events_keeps_ids_and_does_not_mutate_input():
    ev = [{"event_id": "c1", "ts": "t", "text": "Veltrane: 37.4%"}]
    out = mask_events(ev, GT)
    assert out[0]["event_id"] == "c1" and out[0]["text"] == "[source]: 37.4%"
    assert ev[0]["text"] == "Veltrane: 37.4%"


@pytest.mark.skipif(not list(Path("runs/canary").glob("default-12a-*/ground_truth.json")), reason="no canary runs")
def test_real_run_has_no_names_left():
    run = sorted(Path("runs/canary").glob("default-12a-*/"))[0]
    gt = json.loads((run / "ground_truth.json").read_text())
    ev = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    masked = mask_events(ev, gt)
    left = [n for n in names_to_mask(gt) for e in masked if n.lower() in (e["text"] or "").lower()]
    assert not left
