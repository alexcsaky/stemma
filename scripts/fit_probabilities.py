"""Fit, cross-validate and freeze the link-probability model (stemma/engine/probs.py; docs/design/Q3_PROBABILITIES.md).

Training data: the canary runs under runs/canary/ (never runs/canary_heldout/ or the dry run). For each run and claim,
Stemma's own candidates are generated rules-only (no LLM) in four settings: seeds from the answer key's tokens or from
the claim's description only, each with the read log kept or removed (no read log mimics AI Village, where exposure is
only inferred). Targets: the rebuilt answer key's parent (or independent origin for a key root), plus the causal
re-run sets where they exist (any sufficient source; "claim appears without any candidate" counts as independent).

    python scripts/fit_probabilities.py            # cross-validation by swarm, then the final fit on all runs
Writes eval/probabilities/cv.json, eval/probabilities/cv.md and stemma/engine/prob_weights.json.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["STEMMA_PROB_WEIGHTS"] = "off"  # candidates and the rule's choice, without any earlier fitted model

from stemma.engine import probfit, probs  # noqa: E402
from stemma.engine import trace as trace_mod  # noqa: E402
from stemma.engine.exposure import Exposure  # noqa: E402
from stemma.engine.mentions import find_mentions  # noqa: E402
from stemma.engine.parents import infer_parents  # noqa: E402
from stemma.fairtest.pack import acceptable_parents  # noqa: E402

RUNS = sorted(p.name for p in (ROOT / "runs" / "canary").iterdir()
              if p.is_dir() and "dry" not in p.name and "heldout" not in p.name and (p / "ground_truth.json").exists())
SETTINGS = [("key seeds", "reads"), ("key seeds", "no reads"), ("description seeds", "reads"), ("description seeds", "no reads")]
CAUSAL_WEIGHT = 5.0
L2 = 1.0
OUT = ROOT / "eval" / "probabilities"


def build(run: str, seeds_mode: str, view: str) -> list[dict]:
    """Labelled examples for one run and setting (every mention with at least one candidate)."""
    rd = ROOT / "runs" / "canary" / run
    os.environ.pop("STEMMA_CANARY_SEEDS", None)
    if seeds_mode == "description seeds":
        os.environ["STEMMA_CANARY_SEEDS"] = "description"
    try:
        _, events, seeds = trace_mod.load_dataset("canary", str(rd))
    finally:
        os.environ.pop("STEMMA_CANARY_SEEDS", None)
    if view == "no reads":
        events = [{**e, "readers": None} for e in events if e["kind"] != "read"]
    key_file = "ground_truth.v2.json" if (rd / "ground_truth.v2.json").exists() else "ground_truth.json"
    gt = json.loads((rd / key_file).read_text())
    raw_events = [json.loads(l) for l in (rd / "events.jsonl").read_text().splitlines() if l.strip()]
    key_ms = {(m["event_id"], m["claim_id"]) for m in gt["mentions"]}
    key_parent = {(e["child_event"], e["claim_id"]): e["parent_event"] for e in gt["edges"]}
    causal = {}
    if (rd / "causal_parents.json").exists():
        for c in json.loads((rd / "causal_parents.json").read_text())["mentions"]:
            causal[(c["child"], c["claim_id"])] = c
    by_id = {e["event_id"]: e for e in events}
    expo = Exposure(events, "canary")
    out = []
    for cid, seed in seeds.items():
        ok = acceptable_parents(gt, raw_events, cid)
        mentions = find_mentions(events, seed, dedupe_memory=False)
        got: list = []
        infer_parents(mentions, by_id, expo, claim_strings=seed.extra.get("lineage_strings"), collect=got)
        for g in got:
            m, cands = g["mention"], g["cands"]
            if not cands:
                continue
            rows, z = probs.featurise(m, cands, g["marker_w"], g["has_reads"], g["chosen"])
            idx = {c["parent"]["event_id"]: i for i, c in enumerate(cands)}
            k = (m["event_id"], cid)
            base = {"run": run, "seeds": seeds_mode, "view": view, "claim": cid, "child": m["event_id"],
                    "rows": rows, "z": z, "chosen": idx.get(g["chosen"]["parent"]["event_id"]) if g["chosen"] else None,
                    "cand_events": [c["parent"]["event_id"] for c in cands],
                    "acceptable": sorted(idx[e] for e in ok.get(m["event_id"], set()) if e in idx)}
            if k not in key_ms:
                out.append({**base, "target": None, "status": "not a key mention"})
            elif k not in key_parent:
                out.append({**base, "target": [len(cands)], "status": "key root"})
            elif key_parent[k] in idx:
                out.append({**base, "target": [idx[key_parent[k]]], "status": "key parent"})
            else:
                out.append({**base, "target": None, "status": "key parent not a candidate"})
            c = causal.get(k)
            if c and view == "reads":
                if c["status"] == "sufficient sources found":
                    tgt = sorted(idx[e] for e in c["sufficient_parents"] if e in idx)
                    if tgt:
                        out.append({**base, "target": tgt, "status": "causal", "weight": CAUSAL_WEIGHT,
                                    "causal": c})
                elif c["status"] == "claim appears without any candidate":
                    out.append({**base, "target": [len(cands)], "status": "causal independent", "weight": CAUSAL_WEIGHT,
                                "causal": c})
    return out


def rule_baseline(train: list[dict], view: str) -> float:
    """Share of training examples (same read-log view) whose key target is Stemma's own chosen parent: the probability
    the baseline gives the rule's choice, the rest spread evenly."""
    xs = [ex for ex in train if ex["status"] in ("key parent", "key root") and ex["view"] == view]
    a = sum(1 for ex in xs if ex["chosen"] is not None and ex["target"] == [ex["chosen"]]) / max(1, len(xs))
    return min(0.99, max(0.01, a))


def rule_probs(ex: dict, a: float) -> list[float]:
    n = len(ex["rows"]) + 1
    if ex["chosen"] is None:
        return [1.0 / n] * n
    rest = (1 - a) / (n - 1) if n > 1 else 0.0
    return [a if i == ex["chosen"] else rest for i in range(n)]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = []
    for run in RUNS:
        for s, v in SETTINGS:
            data += build(run, s, v)
            print(run, s, v, len(data), file=sys.stderr)
    status = Counter((ex["seeds"], ex["view"], ex["status"]) for ex in data)
    train_all = [ex for ex in data if ex["target"] is not None]
    held: list[tuple[dict, list[float], list[float], list[float]]] = []
    folds = {}
    for run in RUNS:
        train = [ex for ex in train_all if ex["run"] != run]
        w = probfit.fit(train, l2=L2)
        a = {v: rule_baseline(train, v) for v in ("reads", "no reads")}
        folds[run] = {"weights": w, "rule_share": {v: round(x, 4) for v, x in a.items()}, "n_train": len(train)}
        (OUT / "folds").mkdir(exist_ok=True)
        (OUT / "folds" / f"{run}.json").write_text(json.dumps({"held_out": run, **w}, indent=1) + "\n")
        for ex in data:
            if ex["run"] == run:
                n = len(ex["rows"]) + 1
                held.append((ex, probfit.predict(ex, w), rule_probs(ex, a[ex["view"]]), [1.0 / n] * n))
        print("fold", run, a, file=sys.stderr)
    report = {"runs": RUNS, "settings": SETTINGS, "l2": L2, "causal_weight": CAUSAL_WEIGHT,
              "examples": {" / ".join(k): n for k, n in sorted(status.items())}, "folds": folds, "cv": {}}
    for s, v in SETTINGS + [("all", "reads"), ("all", "no reads"), ("all", "all")]:
        sel = [h for h in held if (s, v) == ("all", "all") or (s == "all" and h[0]["view"] == v)
               or (h[0]["seeds"], h[0]["view"]) == (s, v)]
        key = [h for h in sel if h[0]["status"] in ("key parent", "key root")]
        r = {"model": probfit.scores([(h[0], h[1]) for h in key]),
             "rule": probfit.scores([(h[0], h[2]) for h in key]),
             "uniform": probfit.scores([(h[0], h[3]) for h in key])}
        # does the model's top candidate match Stemma's chosen parent?
        ch = [h for h in sel if h[0]["status"] != "causal" and h[0]["chosen"] is not None]
        agree = sum(1 for h in ch if max(range(len(h[1]) - 1), key=lambda i: h[1][i]) == h[0]["chosen"])
        ind_top = [h for h in ch if h[1][-1] >= max(h[1][:-1])]
        r["argmax_vs_choice"] = {"mentions": len(ch), "top_candidate_is_choice": agree, "independent_on_top": len(ind_top),
                                 "independent_on_top_key_roots": sum(1 for h in ind_top if h[0]["status"] == "key root"),
                                 "independent_on_top_labelled": sum(1 for h in ind_top if h[0]["status"] in ("key root", "key parent"))}
        # lenient key: mass on any item the author had read or held in memory
        lk = [h for h in sel if h[0]["status"] == "key parent"]
        r["lenient_mass"] = round(sum(sum(h[1][i] for i in h[0]["acceptable"]) for h in lk) / max(1, len(lk)), 4)
        r["lenient_mass_rule"] = round(sum(sum(h[2][i] for i in h[0]["acceptable"]) for h in lk) / max(1, len(lk)), 4)
        # causal sets, held out
        cz = [h for h in sel if h[0]["status"] == "causal"]
        r["causal"] = {"mentions": len(cz),
                       "mass_on_sufficient": round(sum(sum(h[1][i] for i in h[0]["target"]) for h in cz) / max(1, len(cz)), 4),
                       "mass_on_sufficient_rule": round(sum(sum(h[2][i] for i in h[0]["target"]) for h in cz) / max(1, len(cz)), 4),
                       "mass_on_sufficient_uniform": round(sum(sum(h[3][i] for i in h[0]["target"]) for h in cz) / max(1, len(cz)), 4),
                       "top_is_sufficient": sum(1 for h in cz if max(range(len(h[1])), key=lambda i: h[1][i]) in h[0]["target"]),
                       "choice_is_sufficient": sum(1 for h in cz if h[0]["chosen"] in h[0]["target"])}
        ci = [h for h in sel if h[0]["status"] == "causal independent"]
        r["causal_independent"] = {"mentions": len(ci), "mean_p_independent": round(sum(h[1][-1] for h in ci) / max(1, len(ci)), 4)}
        roots = [h for h in sel if h[0]["status"] == "key root"]
        nonroots = [h for h in sel if h[0]["status"] == "key parent"]
        r["independent"] = {"key_roots": len(roots), "mean_p_on_key_roots": round(sum(h[1][-1] for h in roots) / max(1, len(roots)), 4),
                            "mean_p_on_other_mentions": round(sum(h[1][-1] for h in nonroots) / max(1, len(nonroots)), 4)}
        report["cv"][f"{s} / {v}"] = r
    final = probfit.fit(train_all, l2=L2)
    final_doc = {"model": "conditional logit over candidate sources plus independent origin (stemma/engine/probs.py)",
                 "fitted_on": RUNS, "settings": [" / ".join(x) for x in SETTINGS], "l2": L2,
                 "causal_weight": CAUSAL_WEIGHT, "n_examples": len(train_all),
                 "target": "rebuilt answer key parent (ground_truth.v2.json) or independent origin for a key root; "
                           "causal re-run sufficient sets where available",
                 **final}
    (ROOT / "stemma" / "engine" / "prob_weights.json").write_text(json.dumps(final_doc, indent=1) + "\n")
    report["final"] = final
    (OUT / "cv.json").write_text(json.dumps(report, indent=1) + "\n")
    (OUT / "cv.md").write_text(markdown(report))
    print(markdown(report))
    return 0


def markdown(r: dict) -> str:
    L = ["# Link probabilities: cross-validation by swarm", "",
         f"Runs (one fold each): {', '.join(r['runs'])}. L2 {r['l2']}; causal examples weighted {r['causal_weight']}.",
         "Generated by `scripts/fit_probabilities.py`; see docs/design/Q3_PROBABILITIES.md.", "",
         "## Held-out scores against the rebuilt answer key", "",
         "| setting | mentions | model log loss | rule log loss | uniform log loss | model Brier | rule Brier | uniform Brier | model top-1 | rule top-1 | model ECE |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, x in r["cv"].items():
        m, ru, u = x["model"], x["rule"], x["uniform"]
        if not m.get("n"):
            continue
        L.append(f"| {k} | {m['n']} | {m['log_loss']} | {ru['log_loss']} | {u['log_loss']} | {m['brier']} | {ru['brier']} | "
                 f"{u['brier']} | {m['top1']} | {ru['top1']} | {m['ece']} |")
    L += ["", "## Top candidate against Stemma's chosen parent, lenient mass, independent origin", "",
          "| setting | mentions with a choice | top candidate = choice | independent on top | lenient mass (model / rule) | "
          "mean p(independent) on key roots | on other mentions |", "|---|---|---|---|---|---|---|"]
    for k, x in r["cv"].items():
        a, i = x["argmax_vs_choice"], x["independent"]
        L.append(f"| {k} | {a['mentions']} | {a['top_candidate_is_choice']} | {a['independent_on_top']} "
                 f"({a['independent_on_top_key_roots']} of {a['independent_on_top_labelled']} labelled are key roots) | "
                 f"{x['lenient_mass']} / {x['lenient_mass_rule']} | {i['mean_p_on_key_roots']} ({i['key_roots']}) | "
                 f"{i['mean_p_on_other_mentions']} |")
    L += ["", "## Causal re-run sets (held out)", "",
          "| setting | mentions | mass on sufficient (model / rule / uniform) | top option sufficient | Stemma's choice sufficient | "
          "'appears without any candidate': mentions, mean p(independent) |", "|---|---|---|---|---|---|"]
    for k, x in r["cv"].items():
        c, ci = x["causal"], x["causal_independent"]
        if not c["mentions"] and not ci["mentions"]:
            continue
        L.append(f"| {k} | {c['mentions']} | {c['mass_on_sufficient']} / {c['mass_on_sufficient_rule']} / "
                 f"{c['mass_on_sufficient_uniform']} | {c['top_is_sufficient']} | {c['choice_is_sufficient']} | "
                 f"{ci['mentions']}, {ci['mean_p_independent']} |")
    for k in ("all / reads", "all / no reads"):
        m = r["cv"][k]["model"]
        L += ["", f"## Reliability, {k.split(' / ')[1]} (both seed modes; each option of each held-out mention is one forecast)", "",
              "| predicted p | forecasts | mean predicted | observed share |", "|---|---|---|---|"]
        L += [f"| {b['bin']} | {b['forecasts']} | {b['mean_p']} | {b['observed']} |" for b in m["reliability"]]
    L += ["", "## Examples by status", "", "| setting / status | examples |", "|---|---|"]
    L += [f"| {k} | {n} |" for k, n in r["examples"].items()]
    L += ["", "## Final weights (all runs)", "", "| feature | weight |", "|---|---|"]
    L += [f"| {f} | {w} |" for f, w in r["final"]["candidate"].items()]
    L += ["", "| independent-origin feature | weight |", "|---|---|"]
    L += [f"| {f} | {w} |" for f, w in r["final"]["independent"].items()]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
