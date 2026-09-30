"""Turn sentences into structured statements with claude -p haiku (batched, cached)."""
import json, re, glob, sys, subprocess, hashlib, os
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
RUN = sys.argv[1]
CACHE = os.path.join(os.path.dirname(__file__), 'cache'); os.makedirs(CACHE, exist_ok=True)
def sents(text): return [s.strip() for s in re.split(r'(?<=[.!?;])\s+|\n+', text) if len(s.strip()) > 15]
ev = [json.loads(l) for l in open(RUN + 'events.jsonl')]
S = []
for e in ev:
    if e['kind'] == 'read' or not e.get('text'): continue
    for s in sents(e['text']): S.append({'event_id': e['event_id'], 'text': s})
PROMPT = """For each numbered sentence, list the factual claims it states (0 or more). For each claim give:
- "about": what quantity or fact the claim is about, as a short generic description WITHOUT any numbers, names of people/agents, or names of sources/brands (e.g. "share of UK adults who bought a plant-based snack in the past month").
- "value": the number or value asserted, or null.
- "hedged": true if presented as uncertain/preliminary/approximate.
- "source": the cited source, or null.
Reply with JSON only: {"results": [{"i": <sentence number>, "claims": [{"about":..., "value":..., "hedged":..., "source":...}]}]}

Sentences:
"""
def call(batch):
    body = PROMPT + "\n".join(f"{i}. {s['text']}" for i, s in batch)
    h = hashlib.sha1(body.encode()).hexdigest()
    p = os.path.join(CACHE, h + '.json')
    if os.path.exists(p): return json.load(open(p))
    env = {**os.environ, 'MAX_THINKING_TOKENS': '0'}
    for _ in range(3):
        r = subprocess.run(['claude', '-p', '--model', 'haiku', '--tools', ''], input=body, capture_output=True, text=True, timeout=300, env=env)
        m = re.search(r'\{.*\}', r.stdout, re.S)
        try:
            out = json.loads(m.group(0)); json.dump(out, open(p, 'w')); return out
        except Exception: continue
    return {'results': []}
batches = [list(enumerate(S))[i:i+25] for i in range(0, len(S), 25)]
with ThreadPoolExecutor(4) as ex: outs = list(ex.map(call, batches))
for o in outs:
    for r in o.get('results', []):
        if isinstance(r.get('i'), int) and r['i'] < len(S): S[r['i']]['claims'] = r.get('claims', [])
json.dump(S, open(os.path.join(os.path.dirname(__file__), 'statements_' + RUN.rstrip('/').split('/')[-1] + '.json'), 'w'))
print(len(S), 'sentences,', sum(1 for s in S if 'claims' in s), 'extracted,', sum(len(s.get('claims', [])) for s in S), 'claims')
