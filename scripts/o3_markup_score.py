"""Score a Stemma o3 ledger against a blind markup of the chat sheet (row, source, codes).
Usage: python scripts/o3_markup_score.py docs/design/o3_markup <ledger.jsonl> <answer.txt> [--detail]
The sheet file is read as <dir>/SHEET.md."""
import json, re, sys
from collections import Counter
S = sys.argv[1]; LEDGER = sys.argv[2]; ANS = sys.argv[3]
sheet = open(f"{S}/SHEET.md").read()
day = {"A": "2025-06-10", "B": "2025-06-11", "C": "2025-06-11"}
rows = {}
for m in re.finditer(r"^\*\*([ABC]\d+)\*\* · (\d\d:\d\d:\d\d) · (.+)$", sheet, re.M):
    rows[m.group(1)] = (f"{day[m.group(1)[0]]}T{m.group(2)}", m.group(3).strip())
L = [json.loads(l) for l in open(LEDGER)]
ments = {r["mention_id"]: r for r in L if r["type"] == "mention"}
edges = {r["child_mention"]: r for r in L if r["type"] == "edge"}
def norm(a): return re.sub(r"[^a-z0-9]", "", a.lower())
row_of, ment_of = {}, {}
for rid, (ts, who) in rows.items():
    for mid, m in ments.items():
        if m["kind"] == "message" and m["ts"].startswith(ts) and (norm(m["actor"])[:5] in norm(who) or norm(who)[:5] in norm(m["actor"])):
            row_of[mid] = rid; ment_of[rid] = mid
ans = {}
for line in open(ANS):
    parts = [p.strip() for p in line.split(",")]
    if len(parts) == 3 and re.fullmatch(r"[ABC]\d+", parts[0]):
        ans[parts[0]] = (parts[1], set(parts[2].split()))
human = {r for r, (_, who) in rows.items() if "human" in who}
print(f"sheet rows {len(rows)}; Stemma chat mentions on sheet rows {len(ment_of)}; marked by annotator {len(ans)}")
both = set(ans) & set(ment_of); only_a = set(ans) - set(ment_of); only_s = set(ment_of) - set(ans)
print(f"about the claim: both {len(both)}, annotator only {len(only_a)} ({len(only_a & human)} human rows), Stemma only {len(only_s)}")
print("  annotator only:", sorted(only_a, key=lambda r: (r[0], int(r[1:])))); print("  Stemma only:", sorted(only_s, key=lambda r: (r[0], int(r[1:]))))
def stemma_source(mid, walk):
    """Stemma's parent as a sheet row, 'O' (own memory/tool), or the nearest chat ancestor when walk=True."""
    seen = 0; cur = mid; actor = ments[mid]["actor"]
    while cur in edges and seen < 50:
        p = edges[cur]["parent_mention"]; seen += 1
        if p in row_of: return row_of[p]
        pm = ments[p]
        if pm["actor"] == actor and not walk: return "O"
        if not walk: return "off-sheet:" + pm["kind"]
        cur = p
    return "O" if seen == 0 or not walk else "root"
exact = own = walked = alt = n = 0; conf = Counter()
for r in sorted(both):
    src = ans[r][0]
    if src in ("?", "H"): continue
    n += 1; mid = ment_of[r]
    s1 = stemma_source(mid, False); s2 = stemma_source(mid, True)
    alts = {row_of.get(a["parent_mention"]) for a in edges.get(mid, {}).get("alternatives", [])}
    exact += s1 == src; walked += (s1 == src or s2 == src); alt += (s1 == src or src in alts)
    conf[(src == "O", s1 == "O" or s1.startswith("off"))] += 1
print(f"\nsource agreement on {n} rows both mark (annotator gave a row or O): exact {exact} ({exact/max(1,n):.0%}); "
      f"incl. Stemma's ranked alternatives {alt} ({alt/max(1,n):.0%}); incl. walking back through memories {walked} ({walked/max(1,n):.0%})")
# change codes vs labels
code_lab = {"C": {"correction"}, "R": {"relapse", "correction_ignored"}, "N": {"number_drift"}, "S": {"scope_conflation"},
            "I": {"detail_invented"}, "A": {"false_action_claim", "false_verification_claim"}, "V": {"verbatim"}}
print("\n| code | annotator | Stemma | both |\n|---|---|---|---|")
for c, labs in code_lab.items():
    a = {r for r in both if c in ans[r][1]}
    s = {r for r in both if (set(edges.get(ment_of[r], {}).get("labels", [])) | ({"correction"} if ments[ment_of[r]]["stance"] == "correct" else set())) & labs}
    print(f"| {c} | {len(a)} | {len(s)} | {len(a & s)} |")
if "--detail" in sys.argv:
    print()
    for r in sorted(both, key=lambda r: (r[0], int(r[1:]))):
        mid = ment_of[r]; e = edges.get(mid, {})
        p = e.get("parent_mention"); pm = ments.get(p, {})
        ps = row_of.get(p) or (f"{pm.get('actor')} {pm.get('kind')} {pm.get('ts','')[5:19]}" if pm else "root")
        print(f"{r:4} ann={ans[r][0]:4} stemma={ps:40} grade={e.get('grade')} ann_codes={' '.join(sorted(ans[r][1]))} labels={','.join(e.get('labels', []))}")
    txt = dict(re.findall(r"^\*\*([ABC]\d+)\*\*.*?\n\n> (.*)$", sheet, re.M))
    for r in sorted(only_a, key=lambda r: (r[0], int(r[1:]))): print("ANN ONLY", r, rows[r][1], "|", txt.get(r, "")[:150])
    for r in sorted(only_s, key=lambda r: (r[0], int(r[1:]))): print("STEMMA ONLY", r, rows[r][1], "|", txt.get(r, "")[:150])
