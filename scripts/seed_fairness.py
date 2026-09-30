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
MODES = ("answer_key", "description", "description_own", "description_claim", "masked_own", "masked_claim")
# *_own: Stemma's own answer (every link it outputs); *_claim: only the lineage Stemma itself labels "claim";
# otherwise the scorer keeps only lineages containing the coined name (an answer-key hint).
for mode in MODES:
    os.environ.pop("STEMMA_CANARY_SEEDS", None); os.environ.pop("STEMMA_CANARY_MASK", None)
    if mode != "answer_key": os.environ["STEMMA_CANARY_SEEDS"] = "description"
    if mode.startswith("masked"): os.environ["STEMMA_CANARY_MASK"] = "1"
    a = agg.setdefault(mode, {"tp": 0, "np": 0, "ng": 0, "origin": 0, "n": 0, "dec": 0, "decn": 0})
    for rd in runs:
        gt = json.loads((rd / "ground_truth.json").read_text())
        for c in gt["claims"]:
            led = trace("canary", c["claim_id"], run=str(rd), use_llm=False, quiet=True, out=tmp / f"{mode}_{rd.name}_{c['claim_id']}.jsonl")
            if mode.endswith("_claim"):
                rows = [json.loads(l) for l in open(led)]
                mby = {m["mention_id"]: m for m in rows if m["type"] == "mention"}
                sel = {k for k, m in mby.items() if m["cluster"] == "claim"}
                roots = sorted((m for k, m in mby.items() if k in sel and m["is_root"]), key=lambda m: m["ts"])
                cr = next((r for r in rows if r["type"] == "correction_reach"), {})
                pred = {"origin_event": roots[0]["event_id"] if roots else None, "reach": cr.get("reach"),
                        "edges": [{"child_event": mby[r["child_mention"]]["event_id"], "parent_event": mby[r["parent_mention"]]["event_id"],
                                   "labels": r["labels"], "grade": r["grade"]} for r in rows if r["type"] == "edge" and r["child_mention"] in sel]}
            else:
                pred, _ = stemma_prediction(led, None if mode.endswith("_own") else (c.get("tokens") or [c.get("token")]))
            r = score_system("stemma", pred, gt, c)
            a["tp"] += r["edges"]["tp"]; a["np"] += r["edges"]["n_pred"]; a["ng"] += r["edges"]["n_gold"]
            a["origin"] += bool(r.get("origin_correct")); a["n"] += 1
            if r.get("n_decoy_mentions"): a["dec"] += r.get("false_merges") or 0; a["decn"] += r["n_decoy_mentions"]
for mode, a in agg.items():
    p = a["tp"] / max(1, a["np"]); rc = a["tp"] / max(1, a["ng"]); f = 2*p*rc/max(1e-9, p+rc)
    print(f"{mode:16s} edge P {p:.3f} R {rc:.3f} F1 {f:.3f} | origin {a['origin']}/{a['n']} | decoys merged {a['dec']}/{a['decn']}")
