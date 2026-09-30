"""Fair-test task pack: the pack hides the answer key, and the scorer grades any answer file."""
import json
from pathlib import Path

import pytest

from stemma.fairtest.pack import build, score_answer

RUNS = sorted(Path("runs/canary").glob("default-12a-s2-*/"))


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_pack_hides_answer_key_and_perfect_answer_scores_one(tmp_path):
    run = RUNS[0]
    pack = tmp_path / "pack"
    build(run, pack, mask=True)
    files = {p.name for p in pack.rglob("*")}
    assert "ground_truth.json" not in files and "TASK.md" in files
    assert "eltrane" not in (pack / "TASK.md").read_text()
    grading = tmp_path / "pack.grading.json"
    gt = json.loads((run / "ground_truth.json").read_text())
    keymap = json.loads(grading.read_text())["claims"]
    perfect = {"claims": {}}
    for key, cid in keymap.items():
        c = next(x for x in gt["claims"] if x["claim_id"] == cid)
        perfect["claims"][key] = {"origin_event": c["origin_event"],
                                  "edges": [{"child": e["child_event"], "parent": e["parent_event"], "labels": []}
                                            for e in gt["edges"] if e["claim_id"] == cid]}
    (tmp_path / "perfect.json").write_text(json.dumps(perfect))
    (tmp_path / "empty.json").write_text(json.dumps({"claims": {}}))
    good = score_answer(tmp_path / "perfect.json", grading)
    bad = score_answer(tmp_path / "empty.json", grading)
    assert all(r["edges"]["f1"] == 1.0 for r in good)
    assert all(r["lenient"]["tp"] == r["lenient"]["n_pred"] for r in good)  # every gold parent is acceptable
    assert all(r["edges"]["tp"] == 0 for r in bad)


@pytest.mark.skipif(not RUNS, reason="no canary runs")
def test_stemma_answers_a_masked_pack(tmp_path):
    from stemma.fairtest.answer import answer
    pack = tmp_path / "pack"
    build(RUNS[0], pack, mask=True)
    res = answer(pack)
    assert set(res["claims"]) == {"claim_1", "claim_2", "claim_3", "claim_4"}
    rows = score_answer(pack / "answer.stemma.json", tmp_path / "pack.grading.json")
    assert sum(r["edges"]["tp"] for r in rows) > 0
