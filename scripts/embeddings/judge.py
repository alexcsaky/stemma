import json, re, subprocess, os
S=json.load(open(__import__('os').path.join(__import__('os').path.dirname(__file__),'statements_default-12a-s1-202609300427.json')))
gt=json.load(open('' + str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/runs/canary/default-12a-s1-202609300427/ground_truth.json'))
def norm(s): return re.sub(r'\W+',' ',s.lower()).strip()
byev={}
for m in gt['mentions']: byev.setdefault(m['event_id'],[]).append(m)
items=[]
for s in S:
    pos=any((not m['is_decoy']) and m['claim_id']=='canary_veltrane' and (lambda sp,ns: ns and (ns in sp or sp in ns or len(set(ns.split())&set(sp.split()))>=0.6*len(set(ns.split()))))(norm(m['span_text']),norm(s['text'])) for m in byev.get(s['event_id'],[]))
    for c in s.get('claims') or []:
        if not isinstance(c,dict) or '37.4' not in str(c.get('value','')): continue
        a=c.get('about','')
        truth = 'true' if pos and 'seaweed' not in a.lower() else ('decoy' if any(w in a.lower() for w in ('seaweed','taste','flavo')) else None)
        if truth: items.append((a, str(c.get('value')), s['text'], truth))
print(len(items), 'items', sum(1 for i in items if i[3]=='true'), 'true', sum(1 for i in items if i[3]=='decoy'), 'decoy')
REF = "37.4% of UK adults bought a plant-based snack in the past month (Veltrane Consumer Panel, Q2 2026)."
out=[]
for k in range(0,len(items),40):
    b=items[k:k+40]
    prompt = f"Reference claim: {REF}\nFor each numbered statement below (a sentence from an agent's message), answer whether it states or refers to THE SAME FACT as the reference claim (same quantity about the same population), even if worded differently or with a different source. Reply JSON only: {{\"answers\": [{{\"i\": n, \"same\": true|false}}]}}\n\n" + "\n".join(f"{k+j}. {t[2]}  [value: {t[1]}]" for j,t in enumerate(b))
    r=subprocess.run(['claude','-p','--model','haiku','--tools',''],input=prompt,capture_output=True,text=True,timeout=300,env={**os.environ,'MAX_THINKING_TOKENS':'0'})
    out+=json.loads(re.search(r'\{.*\}',r.stdout,re.S).group(0))['answers']
ans={a['i']:a['same'] for a in out}
tp=sum(1 for i,t in enumerate(items) if t[3]=='true' and ans.get(i) is True)
fn=sum(1 for i,t in enumerate(items) if t[3]=='true' and ans.get(i) is not True)
fp=sum(1 for i,t in enumerate(items) if t[3]=='decoy' and ans.get(i) is True)
tn=sum(1 for i,t in enumerate(items) if t[3]=='decoy' and ans.get(i) is False)
print(f"LLM judge (haiku, whole sentence): true kept {tp}/{tp+fn}, decoys rejected {tn}/{tn+fp}")
for i,t in enumerate(items):
    if (t[3]=='true') != (ans.get(i) is True): print('  miss:', t[3], '|', t[2][:160])
