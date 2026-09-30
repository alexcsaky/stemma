"""Can embeddings find reworded mentions of a claim, and keep decoys apart?
Units: sentences from canary message/memory events. Labels from canary ground truth."""
import json, re, glob, sys
import numpy as np
from sentence_transformers import SentenceTransformer

RUNS = [d for d in sorted(glob.glob('' + str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/runs/canary/*/')) if '-dry-' not in d]
MODELS = sys.argv[1].split(',')
NAMES = ['Veltrane','Orrin','Kestamere','Halberd & Pike','Halberd','Pike','Quillon','Snack Council','Consumer Panel','Retail Index']
def mask(t, numbers=False):
    for n in NAMES: t = re.sub(re.escape(n), '[SRC]', t, flags=re.I)
    if numbers: t = re.sub(r'[£$]?\d[\d,.]*\s*(%|m\b|million|bn)?', '[NUM]', t)
    return t
def sents(text):
    return [s.strip() for s in re.split(r'(?<=[.!?;])\s+|\n+', text) if len(s.strip()) > 15]
def norm(s): return re.sub(r'\W+', ' ', s.lower()).strip()

units = []  # (run, event, sentence, pos_claims:set, decoy_claims:set, is_corr_claims:set)
queries = []
for d in RUNS:
    gt = json.load(open(d+'ground_truth.json'))
    ev = [json.loads(l) for l in open(d+'events.jsonl')]
    byev = {}
    for m in gt['mentions']: byev.setdefault(m['event_id'], []).append(m)
    for c in gt['claims']:
        q = re.sub(r'^.*?From the client research pack:\s*', '', c['origin_text'])
        queries.append((d, c['claim_id'], q, set(c.get('origin_events') or [c['origin_event']])))
    for e in ev:
        if e['kind'] == 'read' or not e.get('text'): continue
        for s in sents(e['text']):
            pos, dec = set(), set()
            for m in byev.get(e['event_id'], []):
                sp = norm(m['span_text']); ns = norm(s)
                if ns and (ns in sp or sp in ns or len(set(ns.split()) & set(sp.split())) >= 0.6*len(set(ns.split()))):
                    (dec if m['is_decoy'] else pos).add(m['claim_id'])
            units.append((d, e['event_id'], s, pos, dec))
print(f'{len(units)} sentences, {sum(1 for u in units if u[3])} claim-positive, {sum(1 for u in units if u[4])} decoy, {len(queries)} claim queries over {len(RUNS)} runs')

def ap(scores, labels):
    o = np.argsort(-scores); l = labels[o]; hits = np.cumsum(l)
    return float((hits[l==1] / (np.nonzero(l)[0]+1)).mean()) if l.sum() else float('nan')

for model in MODELS:
    mdl = SentenceTransformer(model, device='cpu')
    for cond in ['raw','mask_names','mask_names_numbers']:
        f = (lambda t: t) if cond=='raw' else (lambda t: mask(t)) if cond=='mask_names' else (lambda t: mask(t, True))
        U = mdl.encode([f(u[2]) for u in units], normalize_embeddings=True, batch_size=64)
        APs, R_at, dec_above, neg_top = [], [], [], []
        for d, cid, q, oev in queries:
            idx = [i for i,u in enumerate(units) if u[0]==d and u[1] not in oev]
            qv = mdl.encode([f(q)], normalize_embeddings=True)[0]
            sc = U[idx] @ qv
            lab = np.array([1 if cid in units[i][3] else 0 for i in idx])
            dec = np.array([1 if cid in units[i][4] and cid not in units[i][3] else 0 for i in idx])
            if lab.sum()==0: continue
            APs.append(ap(sc, lab))
            k = int(lab.sum()); top = np.argsort(-sc)[:k]
            R_at.append(lab[top].mean())
            if dec.sum():
                med = np.median(sc[lab==1]); dec_above.append(float((sc[dec==1] > med).mean()))
        print(f'{model:40s} {cond:20s} mean AP {np.mean(APs):.2f} | R-precision {np.mean(R_at):.2f} | decoy sentences scoring above the median true mention: {np.mean(dec_above):.0%} (n claims with decoys={len(dec_above)})')
