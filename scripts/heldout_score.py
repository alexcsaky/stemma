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
- independent sources: per child both have, the answer's count against the key's, split by claims with one origin,
  two, and three or more. The answer's count is the edge's own `independent_sources` when it gives one (Stemma does
  from 2 Oct 2026, docs/design/INDEPENDENT_SOURCES.md); otherwise, or with `--sources edges`, the distinct roots
  reached from its parent and ranked alternatives through the answer's own chosen parents (the earlier method);
- reach error: |predicted correction reach - key reach| on claims with a correction;
- recall split by key basis: self-reported parents, the generator's fallback, the annotator's mentions, planted items.

Trace-all mode (`--traceall`, held-out v2 keys onwards, which list every planted claim and decoy in `groups`): scores a
seedless answer (`answer.traceall.json` by default, format in the pack's TASK_TRACEALL.md: claims, each with its items)
for how it groups items into claims. For each planted group (a claim, or a decoy as its own group):
- best claim: the answer claim holding most of the group's key items (ties: better rank, then id); its rank;
- completeness: share of the group's key items in the best claim;
- purity: share of the best claim's items that are key items of the group; the rest split into the group's own decoy
  (or, for a decoy group, its true claim), other planted groups, and items the key gives to no planted group (these
  can be real unplanted claims, so purity is a lower bound);
- fragments: other answer claims holding 2 or more of the group's key items, not counting items such a claim holds as
  the best claim of another group (an item about two planted claims rightly sits in both);
- merges: pairs of planted claims (decoys aside) with the same best claim; decoys split: decoy groups whose best claim
  is not their true claim's best claim;
- spurious: answer claims that are no group's best claim (split by whether they hold any key item);
- parent edges: when answer claims carry `edges` and `origin_event`, the best claim of each planted claim is scored as
  a seeded answer for that claim (strict and lenient, as above).
Completeness and purity are pooled over groups (sums of items), true claims and decoys separately.
`--convert-traceall OUT_DIR ANSWER` writes an answer file from a `stemma trace-all` output folder (claims.jsonl and
ledgers), keeping event ids, so Stemma's trace-all can be scored like any other system.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ORIGIN_BUCKETS = ("1", "2", "3+")
SOURCES = "answer"   # "answer": use an edge's own independent_sources when given; "edges": always count roots


def _origin_bucket(n: int) -> str:
    return "3+" if n >= 3 else str(max(1, n))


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
    b = _origin_bucket(len(claim["origin_events"]))
    kcount = {m["event_id"]: m["independent_sources"] for m in ms if not m["is_decoy"]}
    for e in pe:
        c = e["child"]
        if c not in kcount or c in claim["origin_events"]:
            continue
        if SOURCES == "answer" and isinstance(e.get("independent_sources"), int):
            s = e["independent_sources"]   # the system's own count, when its answer gives one
        else:
            cands = [e["parent"]] + list(e.get("alternatives") or [])
            s = len({root(x) for x in cands})
        k = kcount[c]
        acc["src_n"][b] += 1
        acc["src_agree"][b] += (s == k)
        acc["src_over"][b] += (s > k)
        acc["src_under"][b] += (s < k)
        acc["src_pairs"][b][(min(k, 3), min(s, 3))] += 1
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
            "lab_planted_missed": Counter(), "basis_gold": Counter(), "basis_tp": Counter(), "basis_len": Counter(), "src_n": Counter(), "src_agree": Counter(),
            "src_over": Counter(), "src_under": Counter(), "src_pairs": defaultdict(Counter), "reach_err": []}


def _add_acc(tot: dict, acc: dict) -> None:
    for k, v in acc.items():
        if k == "src_pairs":
            for b, c in v.items():
                tot[k][b].update(c)
        else:
            tot[k] = tot[k] + v


def summarise(acc: dict) -> dict:
    p = acc["tp"] / max(1, acc["n_pred"]); r = acc["tp"] / max(1, acc["n_gold"])
    lp = acc["len_tp"] / max(1, acc["n_pred"]); lr = acc["len_covered"] / max(1, acc["len_children"])
    mp = acc["m_tp"] / max(1, acc["m_pred"]); mr = acc["m_tp"] / max(1, acc["m_gold"])
    cg, ct = acc["m_gold"] - acc["m_gold_ref"], acc["m_tp"] - acc["m_tp_ref"]
    return {"mention_r_content": ct / max(1, cg), "mention_r_refers": acc["m_tp_ref"] / max(1, acc["m_gold_ref"]),
            "strict_p": p, "strict_r": r, "strict_f1": _f1(p, r), "lenient_p": lp, "lenient_r": lr,
            "lenient_f1": _f1(lp, lr), "origin": f"{acc['origin']}/{acc['claims']}",
            "decoys_merged": f"{acc['decoys_merged']}/{acc['decoys_total']}", "mention_p": mp, "mention_r": mr,
            "src1": f"{acc['src_agree']['1']}/{acc['src_n']['1']}", "src2": f"{acc['src_agree']['2']}/{acc['src_n']['2']}",
            "src3": f"{acc['src_agree']['3+']}/{acc['src_n']['3+']}",
            "src_over": sum(acc["src_over"].values()), "src_under": sum(acc["src_under"].values()),
            "src_by_origins": {b: {"n": acc["src_n"][b], "agree": acc["src_agree"][b], "over": acc["src_over"][b],
                                   "under": acc["src_under"][b],
                                   "pairs": {f"{k}->{v}": n for (k, v), n in sorted(acc["src_pairs"][b].items())}}
                               for b in ORIGIN_BUCKETS if acc["src_n"][b]},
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


def _best(items: set, claims: list[dict]) -> tuple[int, dict | None]:
    best, n_best = None, 0
    for c in claims:
        n = len(items & c["_items"])
        if n > n_best or (n == n_best and n and best is not None
                          and (c.get("rank") or 1e9, str(c["claim_id"])) < (best.get("rank") or 1e9, str(best["claim_id"]))):
            best, n_best = c, n
    return n_best, best


def score_traceall(ans: dict, key: dict) -> dict:
    """Grouping scores of a seedless answer against a key with `groups` (see the module docstring)."""
    claims = [dict(c, _items={str(x) for x in c.get("items") or []}) for c in ans.get("claims") or []
              if isinstance(c, dict) and c.get("claim_id") is not None]
    groups = key["groups"]
    G = {g["group"]: set(g["items"]) for g in groups}
    any_key = set().union(*G.values()) if G else set()
    best_of = {g["group"]: _best(G[g["group"]], claims) for g in groups}
    owned: dict = defaultdict(set)   # answer claim -> key items of the groups it is the best claim of
    for gname, (_, b) in best_of.items():
        if b is not None:
            owned[b["claim_id"]] |= G[gname]
    rows = []
    for g in groups:
        T = G[g["group"]]
        twin = next((h["group"] for h in groups if h["claim_key"] == g["claim_key"] and h["group"] != g["group"]), None)
        n_best, best = best_of[g["group"]]
        D = best["_items"] if best else set()
        twin_items = (G[twin] - T) if twin else set()
        other = set().union(*(v for k, v in G.items() if k not in (g["group"], twin))) - T - twin_items if G else set()
        # another claim holding 2+ of the group's items, not counting items it holds as the best claim of another
        # group (an item about two planted claims rightly sits in both)
        frag = [c for c in claims if c is not best and len((T - owned[c["claim_id"]]) & c["_items"]) >= 2]
        rows.append({"group": g["group"], "claim_key": g["claim_key"], "is_decoy": g["is_decoy"], "key_items": len(T),
                     "best": best["claim_id"] if best else None, "best_rank": best.get("rank") if best else None,
                     "in_best": n_best, "best_items": len(D), "best_true": len(D & T),
                     "completeness": n_best / len(T) if T else None, "purity": len(D & T) / len(D) if D else None,
                     "impure_twin": len(D & twin_items), "impure_other": len(D & other),
                     "impure_untagged": len(D - any_key), "fragments": len(frag)})
    true_rows = [r for r in rows if not r["is_decoy"]]
    by_best = Counter(r["best"] for r in true_rows if r["best"] is not None)
    merges = sum(n * (n - 1) // 2 for n in by_best.values())
    dec = [r for r in rows if r["is_decoy"]]
    best_id = {k: (b["claim_id"] if b else None) for k, (_, b) in best_of.items()}
    split = sum(1 for r in dec if r["best"] is not None and r["best"] != best_id.get(r["claim_key"]))
    bests = {v for v in best_id.values() if v is not None}
    spurious = [c for c in claims if c["claim_id"] not in bests]
    out = {"groups": rows, "claims_in_answer": len(claims), "merges": merges, "decoys_split": f"{split}/{len(dec)}",
           "spurious": len(spurious), "spurious_with_key_items": sum(1 for c in spurious if c["_items"] & any_key)}
    if any(c.get("edges") for c in claims):
        by_id = {c["claim_id"]: c for c in claims}
        seeded = {r["claim_key"]: by_id[r["best"]] for r in true_rows if r["best"] is not None}
        acc = new_acc()
        for c in key["claims"]:
            score_claim(seeded, key, c, acc)
        out["edges"] = summarise(acc)
        out["_acc"] = acc
    return out


def _pool(results: list[dict], decoy: bool) -> dict:
    rs = [r for res in results for r in res["groups"] if r["is_decoy"] == decoy]
    k, ib = sum(r["key_items"] for r in rs), sum(r["in_best"] for r in rs)
    bi, bt = sum(r["best_items"] for r in rs), sum(r["best_true"] for r in rs)
    return {"groups": len(rs), "completeness": ib / k if k else None, "purity": bt / bi if bi else None,
            "fragments": sum(r["fragments"] for r in rs) / len(rs) if rs else None, "items": f"{ib}/{k}",
            "best_items": f"{bt}/{bi}"}


def traceall_from_stemma(out_dir: Path) -> dict:
    """An answer.traceall.json from a `stemma trace-all` output folder: every traced claim with its ledger's mention
    events, origin and parent edges (event ids as in the input)."""
    from stemma.evaluate import stemma_prediction
    rows = [json.loads(l) for l in (out_dir / "claims.jsonl").read_text().splitlines() if l.strip()]
    claims = []
    for r in rows:
        if r.get("type") != "claim":
            continue
        led = out_dir / r["ledger"]
        pred, ms = stemma_prediction(led)
        claims.append({"claim_id": r["claim_id"], "title": r.get("title"), "rank": r.get("rank"),
                       "items": sorted({m["event_id"] for m in ms}), "origin_event": pred["origin_event"],
                       "edges": [{"child": e["child_event"], "parent": e["parent_event"], "labels": e["labels"]}
                                 for e in pred["edges"]]})
    return {"source": str(out_dir), "claims": claims}


def traceall_main(a, root: Path) -> int:
    swarms = sorted(p.parent for p in root.glob("*/key.json"))
    rows, by_cond, out = [], defaultdict(list), {}
    for sd in swarms:
        key = json.loads((sd / "key.json").read_text())
        if "groups" not in key:
            rows.append((sd.name, "-", None, "key has no groups (held-out v1 keys predate trace-all scoring)"))
            continue
        for pack in sorted((sd / "packs").iterdir()):
            ans_path = pack / a.answer
            if not ans_path.exists():
                rows.append((sd.name, pack.name, None, "no answer file"))
                continue
            res = score_traceall(json.loads(ans_path.read_text()), key)
            by_cond[pack.name].append(res)
            rows.append((sd.name, pack.name, res, ""))
            out[f"{sd.name}/{pack.name}"] = {k: v for k, v in res.items() if k != "_acc"}
    L = ["| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | "
         "decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | "
         "parents strict F1 / lenient F1 (best claims) |", "|---|---|---|---|---|---|---|---|---|"]

    def fmt(x):
        return "n/a" if x is None else f"{x:.3f}"

    def line(name, cond, results, merges, split, spur, edges):
        t, d = _pool(results, False), _pool(results, True)
        e = (f"{fmt(edges['strict_f1'])} / {fmt(edges['lenient_f1'])}" if edges else "no edges")
        return (f"| {name} | {cond} | {fmt(t['completeness'])} / {fmt(t['purity'])} ({t['items']}; {t['best_items']}) | "
                f"{fmt(t['fragments'])} | {merges} | {fmt(d['completeness'])} / {fmt(d['purity'])} | {split} | {spur} | {e} |")
    for name, cond, res, why in rows:
        if res is None:
            L.append(f"| {name} | {cond} | not scored ({why}) | | | | | | |")
            continue
        L.append(line(name, cond, [res], res["merges"], res["decoys_split"],
                      f"{res['spurious']} ({res['spurious_with_key_items']})", res.get("edges")))
    for cond, results in sorted(by_cond.items()):
        accs = [r["_acc"] for r in results if "_acc" in r]
        edges = None
        if accs:
            tot = new_acc()
            for acc in accs:
                _add_acc(tot, acc)
            edges = summarise(tot)
        n_split = sum(int(r["decoys_split"].split("/")[0]) for r in results)
        n_dec = sum(int(r["decoys_split"].split("/")[1]) for r in results)
        L.append(line("**all**", cond, results, sum(r["merges"] for r in results), f"{n_split}/{n_dec}",
                      f"{sum(r['spurious'] for r in results)} ({sum(r['spurious_with_key_items'] for r in results)})", edges))
        out[f"all/{cond}"] = {"claims": _pool(results, False), "decoys": _pool(results, True), "edges": edges}
    text = "\n".join(L)
    print(text)
    if a.md:
        Path(a.md).write_text(text + "\n")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?")
    ap.add_argument("--run", action="store_true", help="run Stemma (rules only) on every pack first")
    ap.add_argument("--answer", default=None, help="answer file name in each pack (default answer.stemma.json, "
                                                   "answer.stemma_matchllm.json with --match llm, or answer.traceall.json "
                                                   "with --traceall)")
    ap.add_argument("--match", choices=["exact", "llm"], default="exact",
                    help="with --run: Stemma's claim matching (llm writes and scores answer.stemma_matchllm.json)")
    ap.add_argument("--traceall", action="store_true", help="score seedless grouping answers against the key's groups")
    ap.add_argument("--convert-traceall", nargs=2, metavar=("OUT_DIR", "ANSWER"),
                    help="write an answer.traceall.json from a stemma trace-all output folder and exit")
    ap.add_argument("--sources", choices=["answer", "edges"], default="answer",
                    help="independent sources: an edge's own independent_sources when the answer gives one (default), "
                         "or always the distinct roots of its parent and alternatives (the count before 2 Oct 2026)")
    ap.add_argument("--md")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    global SOURCES
    SOURCES = a.sources
    if a.convert_traceall:
        src, dst = map(Path, a.convert_traceall)
        dst.write_text(json.dumps(traceall_from_stemma(src), indent=1))
        return 0
    if not a.root:
        ap.error("root is required")
    root = Path(a.root)
    if a.traceall:
        if a.run:
            ap.error("--run is not available with --traceall: run stemma trace-all and --convert-traceall separately")
        a.answer = a.answer or "answer.traceall.json"
        return traceall_main(a, root)
    a.answer = a.answer or "answer.stemma.json"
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
         "indep. sources agree (1 origin; 2 origins; 3 or more) | reach error |", "|---|---|---|---|---|---|---|---|---|"]

    def line(name, cond, s):
        if s is None:
            return f"| {name} | {cond} | not scored (no answer file) | | | | | | |"
        re_ = "n/a" if s["reach_err"] is None else f"{s['reach_err']:.2f}"
        return (f"| {name} | {cond} | {s['strict_p']:.3f} / {s['strict_r']:.3f} / **{s['strict_f1']:.3f}** | "
                f"{s['lenient_p']:.3f} / {s['lenient_r']:.3f} / **{s['lenient_f1']:.3f}** | {s['origin']} | "
                f"{s['decoys_merged']} | {s['mention_p']:.2f} / {s['mention_r']:.2f} ({s['mention_r_content']:.2f}; {s['mention_r_refers']:.2f}) | {s['src1']}; {s['src2']}; {s['src3']} | {re_} |")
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
