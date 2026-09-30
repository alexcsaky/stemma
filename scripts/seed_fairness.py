"""Q4: how much of Stemma's canary score depends on seeds taken from the answer key?
Rules-only traces of every claim in every real canary run, with (a) answer-key seeds and (b) seeds built from the
claim sentence only (STEMMA_CANARY_SEEDS=description). Ledgers go to a scratch folder, not out/ledgers."""
import json, os, sys, tempfile
from pathlib import Path
from stemma.engine.trace import trace
from stemma.evaluate import score_system, stemma_prediction

tmp = Path(tempfile.mkdtemp(prefix="seedfair_"))
runs = [d for d in sorted(Path("runs/canary").glob("*/")) if "-dry-" not in d.name]
agg = {}
for mode in ("answer_key", "description"):
    if mode == "description": os.environ["STEMMA_CANARY_SEEDS"] = "description"
    else: os.environ.pop("STEMMA_CANARY_SEEDS", None)
    a = agg.setdefault(mode, {"tp": 0, "np": 0, "ng": 0, "origin": 0, "n": 0, "dec": 0, "decn": 0})
    for rd in runs:
        gt = json.loads((rd / "ground_truth.json").read_text())
        for c in gt["claims"]:
            led = trace("canary", c["claim_id"], run=str(rd), use_llm=False, quiet=True, out=tmp / f"{mode}_{rd.name}_{c['claim_id']}.jsonl")
            pred, _ = stemma_prediction(led, c.get("tokens") or [c.get("token")])
            r = score_system("stemma", pred, gt, c)
            a["tp"] += r["edges"]["tp"]; a["np"] += r["edges"]["n_pred"]; a["ng"] += r["edges"]["n_gold"]
            a["origin"] += bool(r.get("origin_correct")); a["n"] += 1
            if r.get("n_decoy_mentions"): a["dec"] += r.get("false_merges") or 0; a["decn"] += r["n_decoy_mentions"]
for mode, a in agg.items():
    p = a["tp"] / max(1, a["np"]); rc = a["tp"] / max(1, a["ng"]); f = 2*p*rc/max(1e-9, p+rc)
    print(f"{mode:11s} edge P {p:.3f} R {rc:.3f} F1 {f:.3f} | origin {a['origin']}/{a['n']} | decoys merged {a['dec']}/{a['decn']}")
