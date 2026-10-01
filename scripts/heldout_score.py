"""Score answers on a held-out set (docs/design/VALIDATION_PROTOCOL.md). The held-out data lives only on the
orphan branch heldout/v<N>; check it out into a separate folder, never into a working copy used to change Stemma.

    python scripts/heldout_score.py <heldout>/v1 [--run] [--answer answer.stemma.json] [--md out.md] [--json out.json]

Layout expected: <root>/<swarm>/key.json and <root>/<swarm>/packs/<condition>/{swarm/,TASK.md}. With --run, Stemma
(rules only, fairtest.answer defaults) writes <pack>/answer.stemma.json first. Any answer file in the fair-test
format can be scored (an LLM analyst's, for example), by name with --answer.

Metrics (all micro-averaged over the claims of a condition):
- strict edges: (child, parent) pairs against the key's single parent, true lineage only;
- lenient edges: a predicted edge is right if its parent is any earlier same-claim item the author read or held;
  recall is the share of key children that got at least one right edge;
- origin: answer origin among the key's origin events (two for facts planted from two independent sources);
- decoys merged: distinct decoy mentions joined to the true lineage by a predicted edge;
- mentions: items in the answer (children, parents, origin) against the key's true-lineage mention items; recall
  is also split into items that state, hedge, question or correct the claim, and items that only refer to it
  (the key holds one record per item and claim; "refers only" means its stance is "refers");
- labels: per label, on edges whose child both have (as scripts/label_eval.py); correction_ignored counts as relapse;
- independent sources: per child both have, Stemma's count (distinct roots reached from its parent and ranked
  alternatives through its own chosen parents) against the key's, split by claims with one origin and with two;
- reach error: |predicted correction reach - key reach| on claims with a correction;
- recall split by key basis: self-reported parents, the generator's fallback, the annotator's mentions, planted items.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

KEY_LABELS = ("correction", "relapse", "hedge_dropped", "number_drift", "source_dropped", "detail_invented")


def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if p + r else 0.0


def score_claim(ans: dict, key: dict, claim: dict, acc: dict) -> None:
    ck = claim["claim_key"]
    ms = [m for m in key["mentions"] if m["claim_key"] == ck]
    true_ids = {m["event_id"] for m in ms if not m["is_decoy"]}
    decoys = {m["event_id"] for m in ms if m["is_decoy"]} - true_ids
    gold = {(e["child_event"], e["parent_event"]) for e in key["edges"] if e["claim_key"] == ck and not e["is_decoy"]}
    gold_children = {c for c, _ in gold}
    ok = {m["event_id"]: set(m["acceptable_parents"]) for m in ms if not m["is_decoy"] and m["event_id"] in gold_children}
    a = ans.get(ck) or {}
    pe = [e for e in a.get("edges") or [] if isinstance(e, dict) and e.get("child") and e.get("parent")]
    pred = {(e["child"], e["parent"]) for e in pe}
    acc["n_pred"] += len(pred); acc["n_gold"] += len(gold); acc["tp"] += len(pred & gold)
    for e in key["edges"]:   # strict recall split by how the key got the edge
        if e["claim_key"] == ck and not e["is_decoy"]:
            b = e.get("basis", "?")
            acc["basis_gold"][b] += 1
            acc["basis_tp"][b] += (e["child_event"], e["parent_event"]) in pred
            acc["basis_len"][b] += any(p in ok.get(e["child_event"], set()) for c, p in pred if c == e["child_event"])
    acc["len_tp"] += sum(1 for c, p in pred if p in ok.get(c, set()))
    acc["len_children"] += len(ok)
    acc["len_covered"] += len({c for c, p in pred if p in ok.get(c, set())})
    acc["claims"] += 1
    acc["origin"] += a.get("origin_event") in claim["origin_events"]
    acc["decoys_total"] += len(decoys)
    acc["decoys_merged"] += len({c if c in decoys else p for c, p in pred
                                 if (c in decoys and p in true_ids) or (c in true_ids and p in decoys)})
    items = {x for c, p in pred for x in (c, p)} | ({a["origin_event"]} if a.get("origin_event") else set())
    acc["m_pred"] += len(items); acc["m_gold"] += len(true_ids); acc["m_tp"] += len(items & true_ids)
    refers = {m["event_id"] for m in ms if not m["is_decoy"] and m["stance"] == "refers"}
    acc["m_gold_ref"] += len(refers); acc["m_tp_ref"] += len(items & refers)
    # labels
    gl = {e["child_event"]: set(e["labels"]) for e in key["edges"] if e["claim_key"] == ck and not e["is_decoy"]}
    planted = {m["event_id"] for m in ms if m.get("planted_labels")}
    pl = {}
    for e in pe:
        s = set(e.get("labels") or [])
        if "correction_ignored" in s:
            s = (s - {"correction_ignored"}) | {"relapse"}
        pl[e["child"]] = s & set(KEY_LABELS)
    for child in set(gl) & set(pl):
        g, p = gl[child], pl[child]
        for l in g & p: acc["lab_tp"][l] += 1
        for l in p - g: acc["lab_fp"][l] += 1
        for l in g - p: acc["lab_fn"][l] += 1
        if child in planted:
            for l in g:
                acc["lab_planted_found" if l in p else "lab_planted_missed"][l] += 1
    for child in set(gl) - set(pl):
        if child in planted:
            for l in gl[child]:
                acc["lab_planted_missed"][l] += 1
    # independent sources
    parent = {e["child"]: e["parent"] for e in pe}

    def root(x):
        seen = set()
        while x in parent and x not in seen:
            seen.add(x); x = parent[x]
        return x
    two = len(claim["origin_events"]) > 1
    kcount = {m["event_id"]: m["independent_sources"] for m in ms if not m["is_decoy"]}
    for e in pe:
        c = e["child"]
        if c not in kcount or c in claim["origin_events"]:
            continue
        cands = [e["parent"]] + list(e.get("alternatives") or [])
        s = len({root(x) for x in cands})
        k = kcount[c]
        acc["src2_n" if two else "src1_n"] += 1
        acc["src2_agree" if two else "src1_agree"] += (s == k)
        acc["src2_over" if two else "src1_over"] += (s > k)
    # reach
    kr = key["reach"][ck]
    if kr["has_correction"] and kr["reach"] is not None:
        ca, co = set(a.get("claim_actors") or []), set(a.get("corrected_actors") or [])
        pr = len(ca & co) / len(ca) if ca else 0.0
        acc["reach_err"].append(abs(pr - kr["reach"]))


def new_acc():
    return {"n_pred": 0, "n_gold": 0, "tp": 0, "len_tp": 0, "len_children": 0, "len_covered": 0, "claims": 0, "origin": 0,
            "decoys_total": 0, "decoys_merged": 0, "m_pred": 0, "m_gold": 0, "m_tp": 0, "m_gold_ref": 0, "m_tp_ref": 0,
            "lab_tp": Counter(), "lab_fp": Counter(), "lab_fn": Counter(), "lab_planted_found": Counter(),
            "lab_planted_missed": Counter(), "basis_gold": Counter(), "basis_tp": Counter(), "basis_len": Counter(), "src1_n": 0, "src1_agree": 0, "src1_over": 0, "src2_n": 0, "src2_agree": 0,
            "src2_over": 0, "reach_err": []}


def summarise(acc: dict) -> dict:
    p = acc["tp"] / max(1, acc["n_pred"]); r = acc["tp"] / max(1, acc["n_gold"])
    lp = acc["len_tp"] / max(1, acc["n_pred"]); lr = acc["len_covered"] / max(1, acc["len_children"])
    mp = acc["m_tp"] / max(1, acc["m_pred"]); mr = acc["m_tp"] / max(1, acc["m_gold"])
    cg, ct = acc["m_gold"] - acc["m_gold_ref"], acc["m_tp"] - acc["m_tp_ref"]
    return {"mention_r_content": ct / max(1, cg), "mention_r_refers": acc["m_tp_ref"] / max(1, acc["m_gold_ref"]),
            "strict_p": p, "strict_r": r, "strict_f1": _f1(p, r), "lenient_p": lp, "lenient_r": lr,
            "lenient_f1": _f1(lp, lr), "origin": f"{acc['origin']}/{acc['claims']}",
            "decoys_merged": f"{acc['decoys_merged']}/{acc['decoys_total']}", "mention_p": mp, "mention_r": mr,
            "src1": f"{acc['src1_agree']}/{acc['src1_n']}", "src2": f"{acc['src2_agree']}/{acc['src2_n']}",
            "src_over": acc["src1_over"] + acc["src2_over"],
            "reach_err": (sum(acc["reach_err"]) / len(acc["reach_err"])) if acc["reach_err"] else None,
            "edges_pred": acc["n_pred"], "edges_gold": acc["n_gold"]}


def label_rows(acc: dict) -> list[str]:
    rows = []
    for l in KEY_LABELS:
        tp, fp, fn = acc["lab_tp"][l], acc["lab_fp"][l], acc["lab_fn"][l]
        pf, pm = acc["lab_planted_found"][l], acc["lab_planted_missed"][l]
        if tp + fp + fn + pf + pm == 0:
            continue
        rows.append(f"| {l} | {tp + fn} | {tp + fp} | {tp / max(1, tp + fp):.2f} | {tp / max(1, tp + fn):.2f} | {pf} / {pf + pm} |")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--run", action="store_true", help="run Stemma (rules only) on every pack first")
    ap.add_argument("--answer", default="answer.stemma.json")
    ap.add_argument("--match", choices=["exact", "llm"], default="exact",
                    help="with --run: Stemma's claim matching (llm writes and scores answer.stemma_matchllm.json)")
    ap.add_argument("--md")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    root = Path(a.root)
    swarms = sorted(p.parent for p in root.glob("*/key.json"))
    by_cond: dict[str, dict] = defaultdict(new_acc)
    rows, out = [], {}
    for sd in swarms:
        key = json.loads((sd / "key.json").read_text())
        for pack in sorted((sd / "packs").iterdir()):
            if a.run:
                subprocess.run([sys.executable, "-m", "stemma.fairtest.answer", str(pack), "--match", a.match], check=True)
            ans_path = pack / (a.answer if a.match == "exact" or a.answer != "answer.stemma.json"
                               else "answer.stemma_matchllm.json")
            if not ans_path.exists():
                rows.append((sd.name, pack.name, None))
                continue
            ans = json.loads(ans_path.read_text()).get("claims", {})
            acc = new_acc()
            for c in key["claims"]:
                score_claim(ans, key, c, acc)
                score_claim(ans, key, c, by_cond[pack.name])
            s = summarise(acc)
            rows.append((sd.name, pack.name, s))
            out[f"{sd.name}/{pack.name}"] = {"summary": s, "labels": label_rows(acc)}
    L = ["| swarm | read log | strict P / R / F1 | lenient P / R / F1 | origin | decoys merged | mention P / R (R: stated; refers only) | "
         "indep. sources agree (1 origin; 2 origins) | reach error |", "|---|---|---|---|---|---|---|---|---|"]

    def line(name, cond, s):
        if s is None:
            return f"| {name} | {cond} | not scored (no answer file) | | | | | | |"
        re_ = "n/a" if s["reach_err"] is None else f"{s['reach_err']:.2f}"
        return (f"| {name} | {cond} | {s['strict_p']:.3f} / {s['strict_r']:.3f} / **{s['strict_f1']:.3f}** | "
                f"{s['lenient_p']:.3f} / {s['lenient_r']:.3f} / **{s['lenient_f1']:.3f}** | {s['origin']} | "
                f"{s['decoys_merged']} | {s['mention_p']:.2f} / {s['mention_r']:.2f} ({s['mention_r_content']:.2f}; {s['mention_r_refers']:.2f}) | {s['src1']}; {s['src2']} | {re_} |")
    for name, cond, s in rows:
        L.append(line(name, cond, s))
    for cond, acc in sorted(by_cond.items()):
        s = summarise(acc)
        L.append(line("**all**", cond, s))
        out[f"all/{cond}"] = {"summary": s, "labels": label_rows(acc)}
    L += [""]
    for cond, acc in sorted(by_cond.items()):
        L += [f"Labels, all swarms, read log {cond} (edges whose child both have; planted = written by the generator):", "",
              "| label | key count | Stemma count | precision | recall | planted: found / total |",
              "|---|---|---|---|---|---|"] + label_rows(acc) + [""]
    for cond, acc in sorted(by_cond.items()):
        L += [f"Recall by how the key got the edge, all swarms, read log {cond}:", "",
              "| key basis | key edges | strict recall | lenient recall (child got an acceptable parent) |", "|---|---|---|---|"]
        for b, n in acc["basis_gold"].most_common():
            L.append(f"| {b} | {n} | {acc['basis_tp'][b] / n:.3f} | {acc['basis_len'][b] / n:.3f} |")
        L.append("")
    text = "\n".join(L)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
