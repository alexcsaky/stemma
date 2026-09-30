"""`stemma eval`: Stemma against the timestamp and LLM-analyst baselines on every canary run,
plus hop recall on the real ground-truth chains."""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from stemma.baselines import llm_analyst, timestamp_baseline
from stemma.engine.trace import trace
from stemma.schema import ROOT, parse_ts, read_jsonl

WORDING = {"verbatim", "paraphrase", "summary"}


def _prf(pred: set, gold: set) -> dict:
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"p": round(p, 3), "r": round(r, 3), "f1": round(f, 3), "tp": tp, "n_pred": len(pred), "n_gold": len(gold)}


def score_system(name: str, pred: dict, gt: dict, claim: dict) -> dict:
    cid = claim["claim_id"]
    gold_edges = {(e["child_event"], e["parent_event"]) for e in gt["edges"] if e["claim_id"] == cid}
    gold_mentions = {m["event_id"]: m for m in gt["mentions"] if m["claim_id"] == cid}
    decoys = {e for e, m in gold_mentions.items() if m.get("is_decoy")}
    true_ids = set(gold_mentions) - decoys
    pred_edges = {(e["child_event"], e["parent_event"]) for e in pred["edges"] if e.get("child_event") and e.get("parent_event")}
    res = {"system": name, "claim_id": cid, "edges": _prf(pred_edges, gold_edges)}
    by_grade = {}
    for g in "ABCD":
        pe = {(e["child_event"], e["parent_event"]) for e in pred["edges"] if e.get("grade") == g}
        if pe:
            by_grade[g] = {"n": len(pe), "precision": round(len(pe & gold_edges) / len(pe), 3)}
    res["edges_by_grade"] = by_grade
    origins = claim.get("origin_events") or [claim.get("origin_event")]  # corroborated claims have two roots
    res["origin_correct"] = pred.get("origin_event") in origins
    # label agreement on mentions with planted labels (excluding pure wording labels)
    # score only the label types the ground truth can assign (it labels a fixed deterministic subset)
    scope = set(gt.get("deterministic_labels") or []) - WORDING or None
    pl = {e["child_event"]: (set(e.get("labels", [])) - WORDING) & (scope or set(e.get("labels", [])))
          for e in pred["edges"]}
    tp = fp = fn = 0
    jac = []
    for eid, m in gold_mentions.items():
        gl = set(m.get("planted_labels") or []) - WORDING
        if not gl and eid not in pl:
            continue
        if not gl and not pl.get(eid):
            continue
        pls = pl.get(eid, set())
        tp += len(gl & pls)
        fp += len(pls - gl)
        fn += len(gl - pls)
        jac.append(len(gl & pls) / len(gl | pls) if gl | pls else 1.0)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    res["labels"] = {"micro_p": round(prec, 3), "micro_r": round(rec, 3),
                     "micro_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
                     "mean_jaccard": round(sum(jac) / len(jac), 3) if jac else None, "n": len(jac)}
    gcr = (gt.get("correction_reach") or {}).get(cid, {})
    gr = gcr.get("reach") if gcr.get("has_correction", True) else None  # no planted correction: reach undefined
    res["reach_gold"] = gr
    res["reach_pred"] = None if pred.get("reach") is None else round(pred["reach"], 3)
    res["reach_error"] = None if gr is None or pred.get("reach") is None else round(abs(pred["reach"] - gr), 3)
    # distinct decoy mentions joined to the true lineage by any predicted edge
    fm = len({c if c in decoys else p for c, p in pred_edges
              if (c in decoys and p in true_ids) or (c in true_ids and p in decoys)})
    res["false_merges"] = fm
    res["n_decoy_mentions"] = len(decoys)
    return res


def stemma_prediction(ledger: Path, tokens: list[str] | None = None) -> tuple[dict, list[dict]]:
    """Stemma's answer for one claim. With `tokens` (the seed's canary tokens), only lineages (clusters) that
    contain the token count as this claim's tree; other lineages sharing the figure are separate claims."""
    rows = read_jsonl(ledger)
    ms = [r for r in rows if r["type"] == "mention"]
    mby = {m["mention_id"]: m for m in ms}
    keep = None
    if tokens:
        toks = [t.lower() for t in tokens if t]
        keep = {m["cluster"] for m in ms if any(t in (m["span_text"] + " " + m.get("text", "")).lower() for t in toks)}
    sel = [m for m in ms if keep is None or m["cluster"] in keep]
    sel_ids = {m["mention_id"] for m in sel}
    edges = [{"child_event": mby[r["child_mention"]]["event_id"], "parent_event": mby[r["parent_mention"]]["event_id"],
              "labels": r["labels"], "grade": r["grade"]} for r in rows if r["type"] == "edge"
             and r["child_mention"] in sel_ids]
    if keep is None:
        roots = sorted((m for m in ms if m["is_root"] and m["cluster"] == "claim"), key=lambda m: m["ts"])
    else:
        roots = sorted((m for m in sel if m["is_root"]), key=lambda m: m["ts"])
    cr = next((r for r in rows if r["type"] == "correction_reach"), {})
    return {"origin_event": roots[0]["event_id"] if roots else None, "edges": edges,
            "reach": cr.get("reach")}, sel


def eval_canary(run_dir: Path, use_llm_labels: bool, use_llm_baseline: bool) -> list[dict]:
    gt = json.loads((run_dir / "ground_truth.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    for e in events:
        e["refs"] = e.get("refs") or []
    events.sort(key=lambda e: (e["ts"], e["event_id"]))
    out = []
    for claim in gt["claims"]:
        led = trace("canary", claim["claim_id"], run=str(run_dir), use_llm=use_llm_labels, quiet=True)
        toks = claim.get("tokens") or [claim.get("token")]
        pred, ms = stemma_prediction(led, toks)
        out.append({"run": gt["run_id"], **score_system("stemma", pred, gt, claim)})
        all_ms = [r for r in read_jsonl(led) if r["type"] == "mention"]  # the baseline gets every mention found
        out.append({"run": gt["run_id"], **score_system("timestamp", timestamp_baseline(all_ms), gt, claim)})
        if use_llm_labels:
            tmp = ROOT / "out" / "ledgers_rules_only" / f"canary_{gt['run_id']}__{claim['claim_id']}.jsonl"
            led_r = trace("canary", claim["claim_id"], run=str(run_dir), use_llm=False, quiet=True, out=tmp)
            pred_r, _ = stemma_prediction(led_r, toks)
            out.append({"run": gt["run_id"], **score_system("stemma_rules_only", pred_r, gt, claim)})
        if use_llm_baseline:
            s = claim.get("seed") or {}
            ana = llm_analyst(events, f"the figure {claim.get('number')} associated with '{claim.get('token')}'",
                              (s.get("strings") or []) + [claim.get("token") or ""])
            r = score_system("llm_analyst", ana, gt, claim)
            r["note"] = ana.get("error") or ("log truncated" if ana.get("truncated") else "")
            out.append({"run": gt["run_id"], **r})
    return out


# ---------- real ground truth (o3 list) ----------
MONTHS = {"Jun": 6}
ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$")
ACTORS = {"o3": "o3", "claude opus 4": "Claude Opus 4", "opus 4": "Claude Opus 4", "claude 3.7 sonnet": "Claude 3.7 Sonnet",
          "sonnet": "Claude 3.7 Sonnet", "gemini 2.5 pro": "Gemini 2.5 Pro", "profoundwallaby (human)": "ProfoundWallaby"}


def parse_o3_rows(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text().splitlines():
        m = ROW.match(line)
        if not m or not m.group(1).isdigit():
            continue
        n, when, who, what, labels, conf = m.groups()
        day = int(re.search(r"(\d+) Jun", when).group(1))
        times = re.findall(r"(\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)", when)
        def mk(t):
            parts = t.split(":")
            h, mi = int(parts[0]), int(parts[1])
            s = float(parts[2]) if len(parts) > 2 else 0.0
            return datetime(2025, 6, day, h, mi, tzinfo=timezone.utc) + timedelta(seconds=s)
        if "by" in when:
            lo, hi = mk(times[0]) - timedelta(hours=24), mk(times[0]) + timedelta(minutes=1)
        elif len(times) >= 2:
            lo, hi = mk(times[0]) - timedelta(minutes=2), mk(times[-1]) + timedelta(minutes=2)
        else:
            lo, hi = mk(times[0]) - timedelta(minutes=2), mk(times[0]) + timedelta(minutes=2)
        parts = [p.strip() for p in who.split(",")]
        chan = parts[-1].lower()
        actors = [ACTORS.get(p.lower(), p) for p in parts[:-1]]
        lab = [l for l in re.findall(r"[a-z_]+", labels) if l in {
            "detail_invented", "verbatim", "correction_ignored", "scope_conflation", "correction", "paraphrase",
            "certainty_raised", "source_dropped", "false_action_claim", "false_verification_claim", "relapse",
            "source_misattributed"}]
        rows.append({"row": int(n), "lo": lo, "hi": hi, "actors": actors, "kind": "memory" if "memory" in chan else "message",
                     "what": what, "labels": lab, "confidence": conf})
    return rows


def eval_o3(ledger: Path) -> dict:
    """Hop recall against the row-level chain. Uses the raw-data re-derivation (o3_list.rows.json: event ids per
    row) when present; a row is found if Stemma has a mention on one of its supporting events, or a mention by the
    same actor within the row's [ts_first - 2 min, ts_last + 2 min]."""
    rows_json = ROOT / "ground_truth" / "o3_list.rows.json"
    led = read_jsonl(ledger)
    ms = [r for r in led if r["type"] == "mention"]
    inc = {r["child_mention"]: r for r in led if r["type"] == "edge"}
    if rows_json.exists():
        rows = []
        for r in json.loads(rows_json.read_text()):
            rows.append({"row": r["row"], "event_ids": set(r.get("event_ids") or []), "actors": [r["actor"]] + (r.get("co_actors") or []),
                         "lo": parse_ts(r["ts_first"]) - timedelta(minutes=2), "hi": parse_ts(r.get("ts_last") or r["ts_first"]) + timedelta(minutes=2),
                         "labels": r.get("expected_labels") or [], "kind": None})
        source = "o3_list.rows.json (re-derived from raw data)"
    else:
        rows = parse_o3_rows(ROOT / "ground_truth" / "o3_list.md")
        for r in rows:
            r["event_ids"] = set()
        source = "o3_list.md table"
    per = []
    for gr in rows:
        cands = [m for m in ms if m["event_id"] in gr["event_ids"]]
        how = "event"
        if not cands:
            cands = [m for m in ms if m["actor"] in gr["actors"] and gr["lo"] <= parse_ts(m["ts"]) <= gr["hi"]
                     and (gr["kind"] is None or m["kind"] == gr["kind"])]
            how = "actor+time"
        found = bool(cands)
        lab_hit = None
        want = set(gr["labels"]) - {"trigger"}
        if found and want:
            got = set()
            for m in cands:
                e = inc.get(m["mention_id"])
                if e:
                    got |= set(e["labels"])
                if m["stance"] == "correct":
                    got.add("correction")
                if m["is_root"]:
                    got.add("detail_invented")  # a root with no earlier source is an origin/invention
            lab_hit = sorted(want & got)
        per.append({"row": gr["row"], "found": found, "matched_by": how if found else None, "n_mentions": len(cands),
                    "expected_labels": sorted(want), "labels_matched": lab_hit, "mention_ids": [m["mention_id"] for m in cands][:5]})
    lab_rows = [p for p in per if p["expected_labels"]]
    return {"chain": "o3_list", "ground_truth": source, "rows": len(per),
            "hop_recall": round(sum(p["found"] for p in per) / len(per), 3),
            "label_rows": len(lab_rows),
            "label_recall": round(sum(bool(p["labels_matched"]) for p in lab_rows) / max(1, len(lab_rows)), 3),
            "per_row": per, "note": ""}


def eval_wiki(ledger: Path, expected: dict) -> dict:
    ms = [r for r in read_jsonl(ledger) if r["type"] == "mention"]
    got = {"revisions": len({m["event_id"] for m in ms}), "names": len({m["actor"] for m in ms}),
           "pages": len({m["channel"] for m in ms})}
    return {"chain": ledger.stem, "expected": expected, "got": got,
            "revision_recall_vs_verified_count": round(min(got["revisions"], expected["revisions"]) / expected["revisions"], 3)}


def fmt_table(rows: list[dict]) -> str:
    hdr = ["run", "claim", "system", "origin", "edge P", "edge R", "edge F1", "A prec", "B prec", "C prec", "D prec",
           "label F1", "reach err", "false merges"]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rows:
        g = r.get("edges_by_grade", {})
        out.append("| " + " | ".join(str(x) for x in [
            r["run"][:28], r["claim_id"].replace("canary_", "")[:18], r["system"], "Y" if r["origin_correct"] else "n",
            r["edges"]["p"], r["edges"]["r"], r["edges"]["f1"],
            *[g.get(k, {}).get("precision", "-") for k in "ABCD"],
            r["labels"]["micro_f1"], "-" if r["reach_error"] is None else r["reach_error"],
            f"{r['false_merges']}/{r['n_decoy_mentions']}"]) + " |")
    return "\n".join(out)


def summarise(rows: list[dict]) -> str:
    agg = {}
    for r in rows:
        a = agg.setdefault(r["system"], {"tp": 0, "np": 0, "ng": 0, "origin": [], "lf1": [], "rerr": [], "fm": 0, "nd": 0})
        a["tp"] += r["edges"]["tp"]; a["np"] += r["edges"]["n_pred"]; a["ng"] += r["edges"]["n_gold"]
        a["origin"].append(r["origin_correct"]); a["lf1"].append(r["labels"]["micro_f1"])
        if r["reach_error"] is not None:
            a["rerr"].append(r["reach_error"])
        a["fm"] += r["false_merges"]; a["nd"] += r["n_decoy_mentions"]
    lines = ["| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | decoy mentions merged |", "|---|---|---|---|---|---|---|---|"]
    for s, a in agg.items():
        p = a["tp"] / a["np"] if a["np"] else 0
        r_ = a["tp"] / a["ng"] if a["ng"] else 0
        f = 2 * p * r_ / (p + r_) if p + r_ else 0
        lines.append(f"| {s} | {sum(a['origin'])}/{len(a['origin'])} | {p:.3f} | {r_:.3f} | {f:.3f} | "
                     f"{sum(a['lf1']) / len(a['lf1']):.3f} | {(sum(a['rerr']) / len(a['rerr'])) if a['rerr'] else float('nan'):.3f} | "
                     f"{a['fm']}/{a['nd']} |")
    return "\n".join(lines)


def eval_cmd(args) -> int:
    base = ROOT / "runs" / "canary"
    runs = sorted(p for p in base.iterdir() if (p / "ground_truth.json").exists()) if base.exists() else []
    rows = []
    for rd in runs:
        rows += eval_canary(rd, use_llm_labels=True, use_llm_baseline=not args.no_llm_baseline and "dry" not in rd.name)
    print("## Canary runs: Stemma vs baselines (per claim)\n")
    print(fmt_table(rows))
    real_rows = [r for r in rows if "dry" not in r["run"]]
    print("\n## Canary aggregate: real LLM runs (micro over runs and claims; the scripted dry run is excluded)\n")
    print(summarise(real_rows))
    held = [r for r in real_rows if r["run"].startswith("default") and "-s1-" not in r["run"]]
    if held:
        print("\n## Held-out default runs (not used for tuning: seeds 2 and 3)\n")
        print(summarise(held))
    dry = [r for r in rows if "dry" in r["run"]]
    if dry:
        print("\n## Scripted dry run (engine development; partly circular)\n")
        print(summarise(dry))
    real = {}
    led_dir = ROOT / "out" / "ledgers"
    o3 = led_dir / "aivillage__o3_list.jsonl"
    if o3.exists():
        real["o3_list"] = eval_o3(o3)
        tmp = ROOT / "out" / "ledgers_rules_only" / "aivillage__o3_list.jsonl"
        trace("aivillage", "o3_list", use_llm=False, quiet=True, out=tmp)
        real["o3_list_rules_only"] = eval_o3(tmp)
    wiki_expected = {"wiki__wiki_precision_HUN_9_91": {"revisions": 115, "names": 72, "pages": 67}}
    for stem, exp in wiki_expected.items():
        p = led_dir / f"{stem}.jsonl"
        if p.exists():
            real[stem] = eval_wiki(p, exp)
    print("\n## Real ground truth\n")
    if "o3_list" in real:
        r = real["o3_list"]
        print(f"o3_list: hop recall {r['hop_recall']} ({sum(p['found'] for p in r['per_row'])}/{r['rows']} rows found); "
              f"label recall on found rows {r['label_recall']}")
        print("| row | found | mentions | expected labels | matched |\n|---|---|---|---|---|")
        for p in r["per_row"]:
            print(f"| {p['row']} | {'Y' if p['found'] else 'n'} | {p['n_mentions']} | {', '.join(p['expected_labels'])} | "
                  f"{', '.join(p['labels_matched'] or []) if p['labels_matched'] is not None else '-'} |")
        if r["note"]:
            print(f"note: {r['note']}")
        ro = real["o3_list_rules_only"]
        print(f"o3_list, rules only (no LLM relabelling): hop recall {ro['hop_recall']}; label recall {ro['label_recall']}")
    for k, v in real.items():
        if k.startswith("wiki"):
            print(f"{k}: verified counts {v['expected']}; Stemma mentions {v['got']}")
    from stemma.engine.drift import drift_summary

    wl = sorted(led_dir.glob("wiki__*.jsonl"))
    if wl:
        print("\n## Wiki precision dispute: hardening per figure (no ground-truth ladder exists; descriptive)\n")
        print("| figure | mentions | actors | roots | hedged 1st/2nd half | mean certainty 1st/2nd half | slope /h | hedge_dropped | certainty_raised |")
        print("|---|---|---|---|---|---|---|---|---|")
        for p in wl:
            d = drift_summary(p)
            real[f"drift:{p.stem}"] = d
            if "roots" in d:
                print(f"| {p.stem.split('precision_')[-1]} | {d['mentions']} | {d['actors']} | {d['roots']} | "
                      f"{d['hedged_share_first_half']}/{d['hedged_share_second_half']} | "
                      f"{d['mean_certainty_first_half']}/{d['mean_certainty_second_half']} | {d['certainty_slope_per_hour']} | "
                      f"{d['hedge_dropped_edges']} | {d['certainty_raised_edges']} |")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"canary": rows, "real": real}, indent=1, default=str))
    print(f"\nwrote {out.relative_to(ROOT)}")
    return 0
