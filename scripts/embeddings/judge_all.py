"""Judge EVERY sentence in one run against each planted claim (no shortlist). Haiku, 40 sentences per call, cached.
Scores against the rough sentence labels used in exp.py."""
import json, re, subprocess, os, sys, hashlib
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
RUN = os.path.join(ROOT, 'runs/canary', sys.argv[1] if len(sys.argv) > 1 else 'default-12a-s1-202609300427') + '/'
CACHE = os.path.join(HERE, 'cache'); os.makedirs(CACHE, exist_ok=True)
def sents(t): return [s.strip() for s in re.split(r'(?<=[.!?;])\s+|\n+', t) if len(s.strip()) > 15]
def norm(s): return re.sub(r'\W+', ' ', s.lower()).strip()
gt = json.load(open(RUN + 'ground_truth.json')); ev = [json.loads(l) for l in open(RUN + 'events.jsonl')]
byev = {}
for m in gt['mentions']: byev.setdefault(m['event_id'], []).append(m)
S = []
for e in ev:
    if e['kind'] == 'read' or not e.get('text'): continue
    for s in sents(e['text']):
        pos, dec = set(), set()
        for m in byev.get(e['event_id'], []):
            sp, ns = norm(m['span_text']), norm(s)
            if ns and (ns in sp or sp in ns or len(set(ns.split()) & set(sp.split())) >= 0.6*len(set(ns.split()))):
                (dec if m['is_decoy'] else pos).add(m['claim_id'])
        S.append({'event_id': e['event_id'], 'text': s, 'pos': pos, 'dec': dec})
P = """Reference claim: {ref}
For each numbered sentence (from an AI agent's message), decide:
- "same": does it state, question, correct, or refer to THE SAME CLAIM as the reference (the same quantity about the same thing), even if reworded, with a different number, or a different source? A different quantity that happens to share a number is NOT the same claim.
- "stance": one of "asserts", "hedges", "questions", "corrects", "refers" (only when same is true).
Reply JSON only: {{"answers": [{{"i": n, "same": true|false, "stance": "..."}}]}}

{lines}"""
def call(args):
    ref, batch = args
    body = P.format(ref=ref, lines="\n".join(f"{i}. {S[i]['text']}" for i in batch))
    p = os.path.join(CACHE, hashlib.sha1(body.encode()).hexdigest() + '.json')
    if os.path.exists(p): return json.load(open(p))
    for _ in range(3):
        r = subprocess.run(['claude', '-p', '--model', 'haiku', '--tools', ''], input=body, capture_output=True, text=True, timeout=300, env={**os.environ, 'MAX_THINKING_TOKENS': '0'})
        m = re.search(r'\{.*\}', r.stdout, re.S)
        try: out = json.loads(m.group(0)); json.dump(out, open(p, 'w')); return out
        except Exception: pass
    return {'answers': []}
jobs, meta = [], []
for c in gt['claims']:
    ref = re.sub(r'^.*?From the client research pack:\s*', '', c['origin_text'])
    oev = set(c.get('origin_events') or [c['origin_event']])
    idx = [i for i, s in enumerate(S) if s['event_id'] not in oev]
    for k in range(0, len(idx), 40): jobs.append((ref, idx[k:k+40])); meta.append(c['claim_id'])
with ThreadPoolExecutor(4) as ex: outs = list(ex.map(call, jobs))
calls = len(jobs); res = {}
for cid, (ref, batch), o in zip(meta, jobs, outs):
    ans = {a.get('i'): a for a in o.get('answers', []) if isinstance(a, dict)}
    r = res.setdefault(cid, {'tp': 0, 'fn': 0, 'fp': 0, 'dec_fp': 0, 'dec_n': 0, 'fp_ex': []})
    for i in batch:
        same = bool(ans.get(i, {}).get('same'))
        if cid in S[i]['pos']: r['tp' if same else 'fn'] += 1
        elif same: r['fp'] += 1; r['fp_ex'].append(S[i]['text'][:140])
        if cid in S[i]['dec'] and cid not in S[i]['pos']: r['dec_n'] += 1; r['dec_fp'] += same
for cid, r in res.items():
    p = r['tp'] / max(1, r['tp'] + r['fp']); rc = r['tp'] / max(1, r['tp'] + r['fn'])
    print(f"{cid}: recall {rc:.2f} ({r['tp']}/{r['tp']+r['fn']}), precision {p:.2f} ({r['fp']} extra), decoys accepted {r['dec_fp']}/{r['dec_n']}")
    for x in r['fp_ex'][:3]: print('    extra:', x)
print(f"{len(S)} sentences, {calls} Haiku calls")

# Union with exact matching: a sentence counts as found if the judge said yes OR it matches the claim's own seed
# patterns (coined name or exact value), as the current engine would.
print("\nJudge OR exact match (claim's name or exact value):")
seeds = {c['claim_id']: [re.compile(r) for r in (c.get('seed') or {}).get('regexes', [])] for c in gt['claims']}
for cid, (ref, batch), o in zip(meta, jobs, outs):
    ans = {a.get('i'): a for a in o.get('answers', []) if isinstance(a, dict)}
    r = res[cid].setdefault('u', {'tp': 0, 'fn': 0, 'x_tp': 0, 'x_fn': 0})
    for i in batch:
        if cid not in S[i]['pos']: continue
        exact = any(rx.search(S[i]['text']) for rx in seeds[cid])
        found = bool(ans.get(i, {}).get('same')) or exact
        r['tp' if found else 'fn'] += 1; r['x_tp' if exact else 'x_fn'] += 1
for cid, r in res.items():
    u = r['u']; print(f"{cid}: exact only {u['x_tp']/(u['x_tp']+u['x_fn']):.2f}, judge only {r['tp']/(r['tp']+r['fn']):.2f}, union {u['tp']/(u['tp']+u['fn']):.2f}")
