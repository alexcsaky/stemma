"""Compare: embedding whole sentences (names masked) vs embedding the extracted 'about' field.
Sentence score for a claim = max similarity over its statements. Same labels as exp.py."""
import json, re, sys, os
import numpy as np
from sentence_transformers import SentenceTransformer
HERE = os.path.dirname(os.path.abspath(__file__))
RUN = sys.argv[1]; MODEL = sys.argv[2] if len(sys.argv) > 2 else 'BAAI/bge-small-en-v1.5'
NAMES = ['Veltrane','Orrin','Kestamere','Halberd & Pike','Halberd','Pike','Quillon','Snack Council','Consumer Panel','Retail Index']
def mask(t):
    for n in NAMES: t = re.sub(re.escape(n), '[SRC]', t, flags=re.I)
    return t
def norm(s): return re.sub(r'\W+', ' ', s.lower()).strip()
gt = json.load(open(RUN + 'ground_truth.json'))
S = json.load(open(os.path.join(HERE, 'statements_' + RUN.rstrip('/').split('/')[-1] + '.json')))
byev = {}
for m in gt['mentions']: byev.setdefault(m['event_id'], []).append(m)
for s in S:
    s['pos'], s['dec'] = set(), set()
    for m in byev.get(s['event_id'], []):
        sp = norm(m['span_text']); ns = norm(s['text'])
        if ns and (ns in sp or sp in ns or len(set(ns.split()) & set(sp.split())) >= 0.6*len(set(ns.split()))):
            (s['dec'] if m['is_decoy'] else s['pos']).add(m['claim_id'])
mdl = SentenceTransformer(MODEL, device='cpu')
E_sent = mdl.encode([mask(s['text']) for s in S], normalize_embeddings=True, batch_size=64)
abouts = [(i, c['about']) for i, s in enumerate(S) for c in (s.get('claims') or []) if isinstance(c, dict) and c.get('about')]
E_ab = mdl.encode([a for _, a in abouts], normalize_embeddings=True, batch_size=64)
owner = np.array([i for i, _ in abouts])
def ap(sc, lab):
    o = np.argsort(-sc); l = lab[o]; h = np.cumsum(l)
    return float((h[l==1] / (np.nonzero(l)[0]+1)).mean())
# query 'about' for each claim: the about field of the origin event's statement whose value matches the claim number
res = {'sentence': [], 'about': []}
for c in gt['claims']:
    oev = set(c.get('origin_events') or [c['origin_event']])
    cands = [(i, a) for (i, a) in abouts if S[i]['event_id'] in oev]
    num = c['number'].replace(',', '')
    q = [a for (i, a) in cands if any(num in str(x.get('value', '')).replace(',', '') for x in S[i]['claims'] if isinstance(x, dict))]
    q_about = q[0] if q else (cands[0][1] if cands else None)
    q_text = re.sub(r'^.*?From the client research pack:\s*', '', c['origin_text'])
    idx = np.array([i for i, s in enumerate(S) if s['event_id'] not in oev and s.get('claims')])
    lab = np.array([1 if c['claim_id'] in S[i]['pos'] else 0 for i in idx])
    dec = np.array([1 if c['claim_id'] in S[i]['dec'] and c['claim_id'] not in S[i]['pos'] else 0 for i in idx])
    sc_sent = E_sent[idx] @ mdl.encode([mask(q_text)], normalize_embeddings=True)[0]
    qa = mdl.encode([q_about], normalize_embeddings=True)[0]
    sa = E_ab @ qa; best = np.full(len(S), -1.0)
    np.maximum.at(best, owner, sa); sc_ab = best[idx]
    for name, sc in (('sentence', sc_sent), ('about', sc_ab)):
        o = np.argsort(-sc); k = int(lab.sum())
        rec = [lab[o[:int(len(o)*p)]].sum()/lab.sum() for p in (0.1, 0.25)]
        d = float((sc[dec==1] > np.median(sc[lab==1])).mean()) if dec.sum() else None
        res[name].append((ap(sc, lab), lab[o[:k]].mean(), *rec, d))
    print(f"{c['claim_id']}: query about = {q_about!r}")
for name, rows in res.items():
    a = np.array([r[:4] for r in rows]); ds = [r[4] for r in rows if r[4] is not None]
    print(f"{name:9s} mean AP {a[:,0].mean():.2f} | R-precision {a[:,1].mean():.2f} | recall in top 10% {a[:,2].mean():.2f}, top 25% {a[:,3].mean():.2f} | decoys above median true mention: {np.mean(ds) if ds else float('nan'):.0%}")
print(len(S), 'sentences;', sum(1 for s in S if s['pos']), 'positive;', sum(1 for s in S if s['dec']), 'decoy;', len(abouts), 'statements')

# Direct decoy test: statements whose value is 37.4, true Veltrane vs decoy (seaweed taste panel)
c = [c for c in gt['claims'] if c['claim_id']=='canary_veltrane'][0]
qa = mdl.encode(['share of UK adults who bought a plant-based snack in the past month'], normalize_embeddings=True)[0]
tr, de = [], []
for k,(i,a) in enumerate(abouts):
    vals=[str(x.get('value','')) for x in S[i]['claims'] if isinstance(x,dict) and x.get('about')==a]
    if not any('37.4' in v for v in vals): continue
    sim=float(E_ab[k]@qa)
    if 'canary_veltrane' in S[i]['pos'] and 'seaweed' not in a.lower(): tr.append(sim)
    elif 'seaweed' in a.lower() or 'taste' in a.lower() or 'flavo' in a.lower(): de.append(sim)
tr,de=np.array(tr),np.array(de)
print(f"37.4 statements: true n={len(tr)} mean sim {tr.mean():.2f} min {tr.min():.2f} | decoy n={len(de)} mean sim {de.mean():.2f} max {de.max():.2f}")
thr=np.linspace(0,1,101); best=max(thr,key=lambda t:((tr>=t).mean()+(de<t).mean()))
print(f"best threshold {best:.2f}: keeps {(tr>=best).mean():.0%} of true, rejects {(de<best).mean():.0%} of decoys")
