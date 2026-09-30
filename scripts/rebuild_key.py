"""Rebuild a canary answer key with mentions the original key missed (docs/design/KEY_AUDIT_SAMPLE.md).

Rule (from the marked audit sample): keep every original key mention; add a sentence the LLM judge
(scripts/embeddings/judge_all.py, cached answers only) says mentions a claim when the key has no mention of that
claim in that event, but only if the sentence carries the claim's own value, correction value, coined name or
distinctive source name. Lineage (claim or decoy), parents and labels are then recomputed by the unchanged
key rules in stemma/canary/groundtruth.py. Writes ground_truth.v2.json next to the original; nothing is overwritten.

    python scripts/rebuild_key.py <run name>
"""
import hashlib, json, re, sys
from pathlib import Path

from stemma.canary import groundtruth
from stemma.canary.claims import Hit
from stemma.canary.swarm import Swarm, T0
from stemma.engine.describe import lowercase_vocabulary
from stemma.schema import parse_ts, read_jsonl

HERE = Path(__file__).parent / "embeddings"
P = re.search(r'P = """(.*?)"""', (HERE / "judge_all.py").read_text(), re.S).group(1)
CORR = re.compile(r"(?i)retract|\bcorrect(?:ed|ion)|revis|misreport|withdr|not accurate|was wrong|superseded")


def sents(t): return [s.strip() for s in re.split(r'(?<=[.!?;])\s+|\n+', t) if len(s.strip()) > 15]


def judged_extras(run: Path) -> dict[str, dict[str, list[str]]]:
    gt = json.loads((run / "ground_truth.json").read_text())
    ev = [json.loads(l) for l in (run / "events.jsonl").read_text().splitlines()]
    low = lowercase_vocabulary([e.get("text") or "" for e in ev])
    keyed = {(m["event_id"], m["claim_id"]) for m in gt["mentions"]}
    decoy_ev = {x for c in gt["claims"] for x in (c.get("decoy_events") or [])}
    S = [(e["event_id"], s) for e in ev if e["kind"] != "read" and e.get("text") for s in sents(e["text"])]
    out: dict[str, dict[str, list[str]]] = {}
    for c in gt["claims"]:
        ref = re.sub(r"^.*?From the client research pack:\s*", "", c["origin_text"])
        oev = set(c.get("origin_events") or [c["origin_event"]])
        idx = [i for i, (eid, _) in enumerate(S) if eid not in oev]
        vals = [c["number"]] + ([c["correction_value"]] if c.get("correction_value") else [])
        names = [t for t in (c.get("tokens") or [c.get("token")]) if t]
        names += [w for w in re.findall(r"[A-Z][a-z]{3,}", c.get("source") or "") if w.lower() not in low]
        pats = [re.compile(r"(?<![\d.])" + re.escape(v).replace(",", ",?") + r"(?![\d])") for v in vals]
        pats += [re.compile(r"\b" + re.escape(n), re.I) for n in names]
        for k in range(0, len(idx), 40):
            batch = idx[k:k + 40]
            body = P.format(ref=ref, lines="\n".join(f"{i}. {S[i][1]}" for i in batch))
            cp = HERE / "cache" / (hashlib.sha1(body.encode()).hexdigest() + ".json")
            if not cp.exists():
                raise SystemExit(f"no cached judge answers for {run.name}; run scripts/embeddings/judge_all.py {run.name}")
            ans = {a.get("i"): a for a in json.loads(cp.read_text()).get("answers", []) if isinstance(a, dict)}
            for i in batch:
                eid, s = S[i]
                if not ans.get(i, {}).get("same") or (eid, c["claim_id"]) in keyed or eid in decoy_ev:
                    continue
                if any(p.search(s) for p in pats):
                    out.setdefault(eid, {}).setdefault(c["claim_id"], []).append(s)
    return out


def rebuild_v2(run: Path) -> dict:
    extras = judged_extras(run)
    cfg = json.loads((run / "config.json").read_text())
    old = json.loads((run / "ground_truth.json").read_text())
    sw = Swarm(cfg["agents"], cfg["rounds"], cfg["seed"], cfg["dry"], cfg["run_id"], cfg["config"])
    sw.plan = cfg["plan"]
    sw.events = read_jsonl(run / "events.jsonl")
    by_claim = {c.claim_id: c for c in sw.claims}
    # groundtruth.compute calls analyse() once per non-read event with text, in event order; match by that order
    # (matching by text would confuse events with identical text)
    call_order = [e["event_id"] for e in sw.events if e["kind"] != "read" and e.get("text")]
    calls = iter(call_order)
    original = groundtruth.analyse

    def analyse_plus(text, claims=None):
        hits = original(text, claims)
        eid = next(calls, None)
        for cid, ss in (extras.get(eid) or {}).items():
            if cid in hits or cid not in by_claim:
                continue
            c = by_claim[cid]
            joined = " ".join(ss)
            corr = bool(c.correction_value and c.correction_value.replace(",", "") in joined.replace(",", "")) or bool(CORR.search(joined))
            hits[cid] = Hit(claim_id=cid, lineage="bare", claim_sents=ss, decoy_sents=[], is_correction=corr,
                            value=None, old_values=[], hedged=False, sourced=False,
                            has_token=bool(re.search(c.token_re, joined, re.I)), sents=ss)
        return hits

    groundtruth.analyse = analyse_plus
    try:
        gt = groundtruth.compute(sw.events, sw.plan, sw.claims)
    finally:
        groundtruth.analyse = original
    assert next(calls, None) is None, "analyse() call order no longer matches the events; update rebuild_key.py"
    keep = {k: old[k] for k in ("run_id", "dataset", "config", "dry", "seed", "rounds", "agents") if k in old}
    full = {**keep, **gt, "cost": old.get("cost", {}), "key_version": 2,
            "key_note": "v1 mentions plus LLM-judged mentions carrying the claim's value, correction value, name or source (scripts/rebuild_key.py)"}
    (run / "ground_truth.v2.json").write_text(json.dumps(full, indent=1, ensure_ascii=False))
    n_extra = sum(len(v) for v in extras.values())
    return {"run": run.name, "extra_event_claim_pairs": n_extra, "mentions_v1": len(old["mentions"]), "mentions_v2": len(gt["mentions"]),
            "edges_v1": len(old["edges"]), "edges_v2": len(gt["edges"])}


if __name__ == "__main__":
    print(rebuild_v2(Path("runs/canary") / sys.argv[1]))
