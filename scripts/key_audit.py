"""Answer-key audit sample (docs/design/Q4_FAIR_TEST.md, key rebuild): sentences where the cached LLM judge
(scripts/embeddings/judge_all.py) and the canary answer key disagree about whether a sentence mentions a claim.
Writes a checklist for a person to mark. Uses only cached judge answers (no new LLM calls)."""
import json, random, re, sys, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "embeddings"))
HERE = Path(__file__).parent / "embeddings"
RUN = Path("runs/canary") / (sys.argv[1] if len(sys.argv) > 1 else "default-12a-s1-202609300427")
N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
src = (HERE / "judge_all.py").read_text()
P = re.search(r'P = """(.*?)"""', src, re.S).group(1)
def sents(t): return [s.strip() for s in re.split(r'(?<=[.!?;])\s+|\n+', t) if len(s.strip()) > 15]
def norm(s): return re.sub(r'\W+', ' ', s.lower()).strip()
gt = json.loads((RUN / "ground_truth.json").read_text()); ev = [json.loads(l) for l in (RUN / "events.jsonl").read_text().splitlines()]
byev = {}
for m in gt["mentions"]: byev.setdefault(m["event_id"], []).append(m)
S = []
for e in ev:
    if e["kind"] == "read" or not e.get("text"): continue
    for s in sents(e["text"]):
        pos = set()
        for m in byev.get(e["event_id"], []):
            sp, ns = norm(m["span_text"]), norm(s)
            if ns and (ns in sp or sp in ns or len(set(ns.split()) & set(sp.split())) >= 0.6 * len(set(ns.split()))):
                if not m["is_decoy"]: pos.add(m["claim_id"])
        S.append({"event_id": e["event_id"], "actor": e["actor"], "text": s, "pos": pos})
dis = []
for c in gt["claims"]:
    ref = re.sub(r"^.*?From the client research pack:\s*", "", c["origin_text"])
    oev = set(c.get("origin_events") or [c["origin_event"]])
    idx = [i for i, s in enumerate(S) if s["event_id"] not in oev]
    for k in range(0, len(idx), 40):
        batch = idx[k:k + 40]
        body = P.format(ref=ref, lines="\n".join(f"{i}. {S[i]['text']}" for i in batch))
        cp = HERE / "cache" / (hashlib.sha1(body.encode()).hexdigest() + ".json")
        if not cp.exists(): continue
        ans = {a.get("i"): a for a in json.loads(cp.read_text()).get("answers", []) if isinstance(a, dict)}
        for i in batch:
            j = bool(ans.get(i, {}).get("same")); kk = c["claim_id"] in S[i]["pos"]
            if j != kk: dis.append((c["claim_id"], ref, "judge says yes, key says no" if j else "key says yes, judge says no", S[i]))
random.seed(7); sample = random.sample(dis, min(N, len(dis)))
from collections import Counter
cnt = Counter(d[2] for d in dis)
lines = [f"# Answer-key audit sample: run {RUN.name}", "",
         f"The LLM judge (Claude Haiku, every sentence against every claim) and the canary answer key disagree on {len(dis)} sentence-claim pairs: "
         + ", ".join(f"{v} where {k}" for k, v in cnt.items()) + f". Below is a random sample of {len(sample)} (seed 7).", "",
         "Caveat: \"key says\" is a sentence-level projection of the key's mention spans (a sentence counts if it overlaps a key span), so a few disagreements may come from that projection rather than the key itself.", "",
         "For each row, mark who is right: **J** (judge), **K** (key) or **?** (unclear). The result tells us how much to trust each when rebuilding the key.", "",
         "| # | claim | disagreement | sentence (actor, event) | right? |", "|---|---|---|---|---|"]
for n, (cid, ref, kind, s) in enumerate(sample, 1):
    t = s["text"].replace("|", "/")[:220]
    lines.append(f"| {n} | {cid.replace('canary_', '')} | {kind} | {t} ({s['actor']}, {s['event_id']}) | |")
STRIP = re.compile(r"^.*?From the client research pack:\s*")
lines += ["", "Claims:", ""] + ["- **" + c["claim_id"].replace("canary_", "") + "**: " + STRIP.sub("", c["origin_text"]) for c in gt["claims"]]
out = Path("docs/design/KEY_AUDIT_SAMPLE.md")
if out.exists() and "## Marks" in out.read_text():  # never overwrite a marked sample
    out = out.with_name("KEY_AUDIT_SAMPLE.new.md")
out.write_text("\n".join(lines) + "\n"); print(cnt, "->", out)
