"""Statements and claims for tracing every claim without a seed (docs/design/TRACE_ALL.md).

1. New text only. Messages as they are; memory snapshots diffed against the actor's previous snapshot (outside the
   canary, whose memories are one deliberate write per round). Long texts are cut into pieces of at most
   `match.MAX_TEXT` characters at line breaks, so nothing past the first 900 characters is lost.
2. Statements. The extraction prompt of `stemma/engine/match.py` (Claude Haiku, batches of 5 texts, cached) gives
   each statement the fields about / value / unit / hedged / negated / source / stance. Without an LLM
   (`use_llm=False`) a rule splitter keeps sentences that carry a figure or a distinctive detail.
3. Claims. Statements are grouped in three steps, so the number of LLM calls grows with the number of statements,
   not with its square:
   a. micro-claims: statements whose `about` reduces to the same content words (and, for short abouts, the same
      value) are one micro-claim, without an LLM;
   b. shortlist: for each micro-claim, up to `K` other micro-claims scored by `about` similarity (TF-IDF cosine),
      sentence similarity, a shared value, a shared rare marker or name, and optionally embeddings
      (STEMMA_TRACEALL_EMBED=1 with sentence-transformers), through an inverted index that skips very common terms;
   c. judge: Claude Sonnet answers "same claim?" for the shortlisted pairs, 20 per call; accepted pairs are joined
      in order of shortlist score, unless a pair judged different already lies across the two groups (`merge`).
      Without an LLM, pairs scoring at least `RULE_MERGE` count as judged the same, the rest as different.
   A claim is a group of statements about the same thing, whatever their values (a correction or a drifted figure
   stays in its claim).
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from stemma.engine import markers as mk
from stemma.engine import match as mt
from stemma.engine import textutil as tu

JUDGE_MODEL = os.environ.get("STEMMA_TRACEALL_JUDGE_MODEL", "sonnet")
PAIR_BATCH = 20
K = int(os.environ.get("STEMMA_TRACEALL_K", "4"))      # shortlisted neighbours per micro-claim
TAU = float(os.environ.get("STEMMA_TRACEALL_TAU", "0.3"))  # minimum shortlist score
RULE_MERGE = 0.9                                         # rules-only grouping: join pairs scoring at least this
KINDS = ("message", "memory", "revision", "file")
STATS = {"extract_prompts": 0, "judge_prompts": 0, "judge_failed": 0, "pairs": 0, "pairs_same": 0}

STOP = set(("the a an of to in on for and or is are was were be by with at as from that this it its our we you i "
            "per vs via about than more less has have had not no their there they them which who what when how "
            "into over under between within each any all some other such these those being been also only").split())

PAIR_PROMPT = """Each numbered item is a PAIR (A and B) of statements, or small groups of statements, taken from the
messages and notes of AI agents working in one team. For each pair give "relation":
- "same": A and B are THE SAME CLAIM: they state, question, correct, revise or refer back to the same specific fact,
  figure or event, so that one could be a copy, restatement, doubt, correction or revision of the other. Different
  values can still be the same claim (a revised, corrected, rounded or drifted figure for the same measured thing).
- "a_covers_b": A is about SEVERAL facts at once (a list of figures, or a comparison or link between two quantities,
  such as "X equals Y" or "X looks like a copy of Y"), and one of them is B's claim.
- "b_covers_a": the same with A and B swapped.
- "different": anything else. A shared number, topic, product or source is NOT enough: a different measured quantity,
  population, item, time period or event is a different claim, even with the same number. A plan, request or
  general topic is the same claim only if it is about the same specific fact.
Answer every pair, in order, {n} answers in all.
Reply JSON only: {{"answers": [{{"i": 0, "relation": "same"}}]}}

{items}"""


# ---------------------------------------------------------------------------------------------------------- texts

def _line_key(line: str) -> frozenset:
    return frozenset(tu.tokens(line))


def memory_diffs(events: list[dict]) -> dict[str, str]:
    """New lines of each memory snapshot: lines not in any of the actor's earlier snapshots, exactly or nearly
    (token Jaccard at least 0.8 with a line of the previous snapshot; a changed figure alone keeps a line new only
    if the line is short, so "93 contacts" -> "87 contacts" stays new)."""
    seen: dict[str, set[frozenset]] = defaultdict(set)
    prev: dict[str, list[frozenset]] = {}
    out = {}
    for e in events:
        if e["kind"] != "memory":
            continue
        a = e["actor"]
        keys, keep = [], []
        for line in (e.get("text") or "").splitlines():
            if not line.strip():
                continue
            k = _line_key(line)
            keys.append(k)
            if not k or k in seen[a]:
                continue
            if len(k) >= 8 and any(len(k & q) / len(k | q) >= 0.8 for q in prev.get(a, ())):
                continue
            keep.append(line)
        seen[a].update(keys)
        prev[a] = keys
        out[e["event_id"]] = "\n".join(keep)
    return out


def new_texts(events: list[dict], diff_memory: bool) -> list[dict]:
    """Pseudo-events holding only new text, cut into pieces of at most MAX_TEXT characters.
    Each piece keeps the event's id in `source_event`; its own `event_id` is `<event_id>` or `<event_id>@<k>`."""
    texts = {e["event_id"]: e.get("text") or "" for e in events if e["kind"] in KINDS}
    if diff_memory:
        texts.update(memory_diffs(events))
    out = []
    for e in events:
        t = (texts.get(e["event_id"]) or "").strip()
        if e["kind"] not in KINDS or not t:
            continue
        for k, piece in enumerate(_pieces(t, mt.MAX_TEXT)):
            out.append({**e, "text": piece, "event_id": e["event_id"] if k == 0 else f"{e['event_id']}@{k}",
                        "source_event": e["event_id"]})
    return out


def _pieces(text: str, limit: int) -> list[str]:
    if len(" ".join(text.split())) <= limit:
        return [text]
    out, cur = [], ""
    for line in re.split(r"(?<=\n)|(?<=\. )", text):
        if len(cur) + len(line) > limit and cur.strip():
            out.append(cur)
            cur = ""
        while len(line) > limit:
            out.append(line[:limit])
            line = line[limit:]
        cur += line
    if cur.strip():
        out.append(cur)
    return out


# ----------------------------------------------------------------------------------------------------- statements

def _rule_statements(piece: dict) -> list[dict]:
    """Offline splitter: sentences carrying a figure or a distinctive detail."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", piece["text"]):
        sent = sent.strip(" -*•\t")
        if len(sent) < 12:
            continue
        nums = tu.numbers(sent)
        if not nums and not mk.markers(sent):
            continue
        about = " ".join(w for w in tu.tokens(re.sub(r"[£$€]?\d[\d,.]*%?", " ", sent)) if w not in STOP)
        st = tu.stance(sent)
        out.append({"sentence": sent[:300], "about": about[:200], "value": nums[0] if nums else None,
                    "unit": "percent" if "%" in sent else None, "hedged": bool(tu.hedge_markers(sent)),
                    "negated": False, "source": tu.cited_source(sent),
                    "stance": {"correct": "corrects", "query": "questions"}.get(st, "asserts")})
    return out


def extract(pieces: list[dict], use_llm: bool = True, workers: int = 4) -> list[dict]:
    """Flat list of statements, each with its event's actor, time, channel and kind, and a statement id."""
    if use_llm:
        before = mt.STATS["extract_prompts"]
        found = mt.extract_statements(pieces, workers=workers)
        STATS["extract_prompts"] += mt.STATS["extract_prompts"] - before
    else:
        found = {p["event_id"]: _rule_statements(p) for p in pieces}
    out = []
    for p in pieces:
        for k, s in enumerate(found.get(p["event_id"]) or []):
            if not (s.get("sentence") or "").strip():
                continue
            out.append({"statement_id": f"{p['event_id']}#{k}", "event_id": p["source_event"], "actor": p["actor"],
                        "ts": p["ts"], "channel": p["channel"], "kind": p["kind"],
                        **{f: s.get(f) for f in ("sentence", "about", "value", "unit", "hedged", "negated", "source",
                                                  "stance")}})
    return out


# --------------------------------------------------------------------------------------------------------- features

def _stem(w: str) -> str:
    w = w.lower().strip("'.-")
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def content(text: str) -> list[str]:
    return [_stem(w) for w in tu.tokens(text or "") if w not in STOP and not w[:1].isdigit() and len(w) > 1]


def values(s: dict) -> set[str]:
    return set(tu.numbers(str(s.get("value") or "")))


_NAME = re.compile(r"(?<![.!?]\s)(?<!^)\b([A-Z][a-z]{3,}|[A-Z]{2,}[a-z]*)\b")


def names(text: str) -> set[str]:
    """Capitalised words not at the start of a sentence (brands, sources, coined names)."""
    return {"name:" + m.group(1).lower() for m in _NAME.finditer(text or "")}


def details(s: dict) -> set[str]:
    t = s.get("sentence") or ""
    return mk.markers(t) | names(t)


# -------------------------------------------------------------------------------------------------------- grouping

def need(size_a: int, size_b: int) -> int:
    """Net evidence (verdicts "same" minus "different") two groups need to join: one verdict for small groups, more
    for large ones, so a single bridging pair cannot join two large claims."""
    return max(1, math.ceil(SUPPORT * min(size_a, size_b)))


SUPPORT = float(os.environ.get("STEMMA_TRACEALL_SUPPORT", "0.2"))
# off by default: tried on all development runs, mixed result (docs/design/TRACE_ALL.md, "Unit guard")
UNIT_GUARD = os.environ.get("STEMMA_TRACEALL_UNIT_GUARD") == "1"


UNITS = {"percent": "percent", "percentage": "percent", "pct": "percent", "%": "percent", "money": "money",
         "currency": "money", "gbp": "money", "usd": "money", "eur": "money", "£": "money", "$": "money",
         "count": "count", "number": "count"}


def unit(s: dict) -> str | None:
    """The statement's unit family, when it gives a value."""
    if not s.get("value"):
        return None
    u = str(s.get("unit") or "").strip().lower()
    return UNITS.get(u, u or None)


class Groups:
    """Agglomeration over micro-claims driven by judged evidence. `evidence[a][b]` is the net verdict count between
    groups a and b; groups join, best margin first, while the net reaches `need` for their sizes. With the unit
    guard (STEMMA_TRACEALL_UNIT_GUARD=1, off by default) they never join when both have an established unit and the
    units differ (a money figure and a percentage). `units[j]`: unit counts of micro-claim j."""

    def __init__(self, n: int, units: list[Counter] | None = None):
        self.units: dict[int, Counter] = {j: Counter(units[j]) if units else Counter() for j in range(n)}
        self.members: dict[int, list[int]] = {j: [j] for j in range(n)}
        self.evidence: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
        self.of = list(range(n))
        self.refused = 0
        self.log: list[tuple] = []   # (round, kept group, joined group, their sizes, net evidence) for diagnosis
        self.round = 0

    def add(self, a: int, b: int, w: float) -> None:
        ga, gb = self.of[a], self.of[b]
        if ga != gb:
            self.evidence[ga][gb] += w
            self.evidence[gb][ga] += w

    def size(self, g: int) -> int:
        return len(self.members[g])

    def established(self, g: int) -> str | None:
        """A group's unit when at least 3 of its valued statements, and 60% of them, share it."""
        c = self.units[g]
        if not c:
            return None
        u, n = c.most_common(1)[0]
        return u if n >= 3 and n >= 0.6 * sum(c.values()) else None

    def compatible(self, a: int, b: int) -> bool:
        if not UNIT_GUARD:
            return True
        ua, ub = self.established(a), self.established(b)
        return ua is None or ub is None or ua == ub

    def agglomerate(self) -> int:
        import heapq

        def margin(a, b):
            return self.evidence[a][b] - need(self.size(a), self.size(b))

        heap = [(-margin(a, b), a, b) for a in self.evidence for b in self.evidence[a] if a < b and margin(a, b) >= 0]
        heapq.heapify(heap)
        joins = 0
        while heap:
            m, a, b = heapq.heappop(heap)
            if a not in self.members or b not in self.members or -m != margin(a, b):
                continue
            if not self.compatible(a, b):
                self.refused += 1
                continue
            if self.size(a) < self.size(b):
                a, b = b, a
            self.log.append((self.round, a, b, self.size(a), self.size(b), self.evidence[a][b]))
            for j in self.members.pop(b):
                self.of[j] = a
                self.members[a].append(j)
            self.units[a] += self.units.pop(b)
            for k, w in self.evidence.pop(b).items():
                del self.evidence[k][b]
                if k != a:
                    self.evidence[a][k] += w
                    self.evidence[k][a] += w
            self.evidence[a].pop(a, None)
            joins += 1
            for k in list(self.evidence[a]):
                if margin(a, k) >= 0:
                    heapq.heappush(heap, (-margin(a, k), min(a, k), max(a, k)))
        return joins


def micro_claims(statements: list[dict]) -> list[list[int]]:
    """Step a: statements whose `about` has the same content words; abouts of two words or fewer also need the
    same value."""
    groups: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(statements):
        words = sorted(set(content(s.get("about") or "")))
        if not words:
            groups[f"#{i}"].append(i)
            continue
        key = " ".join(words)
        if len(words) <= 2:
            key += "|" + ",".join(sorted(values(s)))
        groups[key].append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def _tfidf(docs: list[Counter]) -> list[dict[str, float]]:
    df = Counter(t for d in docs for t in d)
    n = max(1, len(docs))
    out = []
    for d in docs:
        v = {t: (1 + math.log(c)) * math.log((n + 1) / (df[t] + 0.5)) for t, c in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        out.append({t: x / norm for t, x in v.items()})
    return out


def _cos(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


def _embed(texts: list[str]):
    if os.environ.get("STEMMA_TRACEALL_EMBED") != "1":
        return None
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    mdl = SentenceTransformer(os.environ.get("STEMMA_MATCH_EMBED_MODEL", "BAAI/bge-small-en-v1.5"))
    return mdl.encode(texts, normalize_embeddings=True)


def shortlist(statements: list[dict], micro: list[list[int]], k: int = K, tau: float = TAU,
              skip: set[tuple[int, int]] = frozenset()) -> list[tuple[int, int, float]]:
    """Step b: candidate pairs of units (indices into `micro`, each a list of statement indices), each unit's best
    `k` neighbours that are not in `skip`."""
    n = len(micro)
    about = _tfidf([Counter(t for i in g for t in content(statements[i].get("about") or "")) for g in micro])
    sent = _tfidf([Counter(t for i in g for t in content(statements[i].get("sentence") or "")) for g in micro])
    vals = [set().union(*(values(statements[i]) for i in g)) for g in micro]
    det = [set().union(*(details(statements[i]) for i in g)) for g in micro]
    det_df = Counter(d for ds in det for d in ds)
    rare = [{d for d in ds if det_df[d] <= max(3, n // 50)} for ds in det]
    emb = _embed([" | ".join([statements[g[0]].get("about") or "", statements[g[0]].get("sentence") or ""]) for g in micro])
    # inverted index over informative terms; a term in more than `cap` units is too common to block on
    cap = max(30, min(n // 20, 200))
    post: dict[str, list[int]] = defaultdict(list)
    for j in range(n):
        for t in set(about[j]) | {"v:" + v for v in vals[j]} | {"d:" + d for d in rare[j]}:
            post[t].append(j)
    pairs: dict[tuple[int, int], float] = {}
    for j in range(n):
        cands: set[int] = set()
        for t in set(about[j]) | {"v:" + v for v in vals[j]} | {"d:" + d for d in rare[j]}:
            if len(post[t]) <= cap:
                cands.update(post[t])
        cands.discard(j)
        scored = []
        for o in cands:
            if (min(j, o), max(j, o)) in skip:
                continue
            s = _cos(about[j], about[o]) + 0.5 * _cos(sent[j], sent[o]) + 0.3 * bool(vals[j] & vals[o]) \
                + 0.4 * bool(rare[j] & rare[o])
            if emb is not None:
                s += 0.5 * float(emb[j] @ emb[o])
            if s >= tau:
                scored.append((s, o))
        for s, o in sorted(scored, reverse=True)[:k]:
            key = (min(j, o), max(j, o))
            pairs[key] = max(pairs.get(key, 0.0), round(s, 3))
    return sorted((a, b, s) for (a, b), s in pairs.items())


def _show(statements: list[dict], g: list[int], n_ex: int = 2) -> str:
    """A unit for the judge: its commonest `about`, its values, and up to `n_ex` distinct example sentences
    (the first, then those giving the commonest values)."""
    abouts = Counter(" ".join((statements[i].get("about") or "").split()) for i in g if statements[i].get("about"))
    vc = Counter(v for i in g for v in sorted(values(statements[i])))  # sorted: prompts must not depend on hash order
    order = [g[0]] + sorted(g[1:], key=lambda i: -max((vc[v] for v in values(statements[i])), default=0))
    sents = []
    for i in order:
        t = " ".join((statements[i].get("sentence") or "").split())[:220]
        if t and t not in sents:
            sents.append(t)
        if len(sents) == n_ex:
            break
    vals = [v for v, _ in vc.most_common(4)]
    return (f"about: {abouts.most_common(1)[0][0] if abouts else '?'}" + (f"; values: {', '.join(vals)}" if vals else "")
            + "; said: " + " / ".join(f'"{x}"' for x in sents))


RELATIONS = ("same", "a_covers_b", "b_covers_a", "different")
LAST: dict = {}  # the last grouping's micro-claims and join log (for diagnosis)


def judge_pairs(statements: list[dict], units: list[list[int]], pairs: list[tuple[int, int, float]],
                workers: int = 4, n_ex: int = 2) -> dict[tuple[int, int], str]:
    """Step c: the LLM's relation (RELATIONS) for each shortlisted pair it answered."""
    from stemma.llm import LLMError, complete

    chunks = [pairs[k:k + PAIR_BATCH] for k in range(0, len(pairs), PAIR_BATCH)]

    def one(chunk):
        items = "\n".join(f"{j}. A: {_show(statements, units[a], n_ex)}\n   B: {_show(statements, units[b], n_ex)}"
                          for j, (a, b, _) in enumerate(chunk))
        STATS["judge_prompts"] += 1
        try:
            res = complete(PAIR_PROMPT.format(n=len(chunk), items=items), model=JUDGE_MODEL, purpose="traceall:pairs")
        except LLMError:
            STATS["judge_failed"] += 1
            return {}
        out = {}
        for a in (res.get("answers") if isinstance(res, dict) else None) or []:
            try:
                j = int(a.get("i"))
            except (TypeError, ValueError):
                continue
            if 0 <= j < len(chunk) and a.get("relation") in RELATIONS:
                out[chunk[j][:2]] = a["relation"]
        return out

    from stemma import progress
    acc: dict[tuple[int, int], str] = {}
    with ThreadPoolExecutor(workers) as ex:
        for part in ex.map(progress.tracked("judging claim pairs (LLM)", one, len(chunks)), chunks):
            acc.update(part)
    STATS["pairs"] += len(pairs)
    STATS["pairs_same"] += sum(r == "same" for r in acc.values())
    return acc


def _rule_verdict(pairs: list[tuple[int, int, float]]) -> dict[tuple[int, int], str]:
    return {(a, b): "same" if s >= RULE_MERGE else "different" for a, b, s in pairs}


CHECK = os.environ.get("STEMMA_TRACEALL_CHECK", "1") == "1"
CHECK_MIN_MICRO, CHECK_MIN_STATEMENTS, CORE_SHARE, CORE_MAX = 4, 8, 0.3, 3
CHECK_VIEWS = int(os.environ.get("STEMMA_TRACEALL_CHECK_VIEWS", "2"))


def membership_check(statements: list[dict], micro: list[list[int]], G: "Groups", r1: dict[tuple[int, int], str],
                     workers: int = 4) -> dict:
    """Purity check after grouping (docs/design/FIX_BATCH_1.md, item 4). Most impure joins are a small micro-claim
    pulled into a large claim by "same" verdicts against one or two members, judged on two example sentences each.
    For every claim with at least CHECK_MIN_MICRO micro-claims and CHECK_MIN_STATEMENTS statements, every member
    outside its core that asserts a figure (the shape of a same-number decoy; questions, corrections and references
    without a figure were the members this check wrongly removed on development data) is shown to the judge next to
    two views of the core: the claim's largest micro-claims (up to
    CORE_MAX, until they hold CORE_SHARE of its statements), and the next largest ones, three examples each. A member
    judged "different" in both views leaves the claim; members that left the same claim are regrouped among
    themselves by their round-1 "same" verdicts (so a second claim merged into a big one comes out whole). A member
    the judge did not answer for in either view stays."""
    units, pairs, owner = [], [], []
    for g, mem in sorted(G.members.items()):
        n_st = sum(len(micro[j]) for j in mem)
        if len(mem) < CHECK_MIN_MICRO or n_st < CHECK_MIN_STATEMENTS:
            continue
        order = sorted(mem, key=lambda j: (-len(micro[j]), j))
        views: list[list[int]] = []
        for _ in range(CHECK_VIEWS):
            core, cov = [], 0
            for j in order:
                if any(j in v for v in views):
                    continue
                core.append(j)
                cov += len(micro[j])
                if cov >= CORE_SHARE * n_st or len(core) == CORE_MAX:
                    break
            if core:
                views.append(core)
        in_view = {j for v in views for j in v}
        for core in views:
            cu = len(units)
            units.append([i for j in core for i in micro[j]])
            for j in sorted(set(mem) - in_view):
                if not any(values(statements[i]) and statements[i].get("stance") in ("asserts", None)
                           for i in micro[j]):
                    continue  # questions, corrections and references without a figure are left alone
                pairs.append((cu, len(units), 0.0))
                units.append(micro[j])
                owner.append((g, (j,)))
    if not pairs:
        return {"claims_checked": 0, "members_checked": 0, "left": 0}
    verdict = judge_pairs(statements, units, pairs, workers, n_ex=3)
    votes: dict[tuple[int, int], list[str | None]] = defaultdict(list)
    for (a, b, _), gj in zip(pairs, owner):
        votes[gj].append(verdict.get((a, b)))
    leave: dict[int, list[int]] = defaultdict(list)
    for (g, comp), vs in votes.items():
        if vs and all(v == "different" for v in vs):
            leave[g].extend(comp)
    nxt = max(G.members) + 1
    for g, js in leave.items():
        G.members[g] = [j for j in G.members[g] if j not in set(js)]
        parent = {j: j for j in js}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for (a, b), v in r1.items():
            if v == "same" and a in parent and b in parent:
                parent[find(a)] = find(b)
        comps: dict[int, list[int]] = defaultdict(list)
        for j in js:
            comps[find(j)].append(j)
        for comp in comps.values():
            G.members[nxt] = sorted(comp)
            for j in comp:
                G.of[j] = nxt
            nxt += 1
    return {"claims_checked": len({g for g, _ in owner}), "members_checked": len(votes), "pairs_judged": len(pairs),
            "left": sum(len(v) for v in leave.values()), "claims_split": len(leave)}


CHECK_MODE = os.environ.get("STEMMA_TRACEALL_CHECK_MODE", "core")  # "split": tried, lost completeness on dev
SPLIT_CANDIDATES = 6


def split_check(statements: list[dict], micro: list[list[int]], G: "Groups", r1: dict[tuple[int, int], str],
                workers: int = 4) -> dict:
    """Two-way split of large claims (docs/design/FIX_BATCH_1.md, item 4). A claim can hold two claims joined by a
    few bridging verdicts (a figure and its same-number decoy; on AI Village, a mailing list and the RSVP count it was
    meant to produce). For every claim with at least CHECK_MIN_MICRO micro-claims and CHECK_MIN_STATEMENTS
    statements: core A is its largest micro-claims (up to CORE_MAX, until they hold CORE_SHARE of its statements);
    the next SPLIT_CANDIDATES largest micro-claims are judged against A, and those judged "different" (up to
    CORE_MAX) form core B. If there is no B the claim stays whole. Otherwise every other member is judged against
    both cores and moves to B only when judged the same as B and different from A; anything else (both, neither,
    no answer) stays. B and the members that moved become a claim of their own."""
    def core_of(order):
        core, cov, n_st = [], 0, sum(len(micro[j]) for j in order)
        for j in order:
            core.append(j)
            cov += len(micro[j])
            if cov >= CORE_SHARE * n_st or len(core) == CORE_MAX:
                break
        return core
    plans = []
    units, pairs = [], []
    for g, mem in sorted(G.members.items()):
        n_st = sum(len(micro[j]) for j in mem)
        if len(mem) < CHECK_MIN_MICRO or n_st < CHECK_MIN_STATEMENTS:
            continue
        order = sorted(mem, key=lambda j: (-len(micro[j]), j))
        A = core_of(order)
        cands = [j for j in order if j not in A][:SPLIT_CANDIDATES]
        if not cands:
            continue
        ua = len(units)
        units.append([i for j in A for i in micro[j]])
        for j in cands:
            pairs.append((ua, len(units), 0.0))
            units.append(micro[j])
        plans.append({"g": g, "A": A, "ua": ua, "cands": cands, "first": len(pairs) - len(cands)})
    if not plans:
        return {"claims_checked": 0, "split": 0, "moved": 0}
    v1 = judge_pairs(statements, units, pairs, workers, n_ex=3)
    units2, pairs2, owner = [], [], []
    for p in plans:
        diff = [j for k, j in enumerate(p["cands"]) if v1.get(pairs[p["first"] + k][:2]) == "different"][:CORE_MAX]
        if not diff:
            continue
        p["B"] = diff
        ua, ub = len(units2), len(units2) + 1
        units2 += [[i for j in p["A"] for i in micro[j]], [i for j in diff for i in micro[j]]]
        for j in sorted(set(G.members[p["g"]]) - set(p["A"]) - set(diff)):
            for u in (ua, ub):
                pairs2.append((u, len(units2), 0.0))
                owner.append((p["g"], j, u == ub))
            units2.append(micro[j])
    v2 = judge_pairs(statements, units2, pairs2, workers, n_ex=3) if pairs2 else {}
    verdict: dict[tuple[int, int], dict[bool, str | None]] = defaultdict(dict)
    for (a, b, _), (g, j, is_b) in zip(pairs2, owner):
        verdict[(g, j)][is_b] = v2.get((a, b))
    nxt, moved, split = max(G.members) + 1, 0, 0
    for p in plans:
        if "B" not in p:
            continue
        go = [j for j in G.members[p["g"]] if verdict.get((p["g"], j), {}).get(True) == "same"
              and verdict[(p["g"], j)].get(False) == "different"]
        new = sorted(set(p["B"]) | set(go))
        G.members[p["g"]] = [j for j in G.members[p["g"]] if j not in set(new)]
        G.members[nxt] = new
        for j in new:
            G.of[j] = nxt
        nxt += 1
        moved += len(go)
        split += 1
    return {"claims_checked": len(plans), "split": split, "moved": moved,
            "pairs_judged": len(pairs) + len(pairs2)}


def group(statements: list[dict], use_llm: bool = True, workers: int = 4,
          rounds: int = 5) -> tuple[list[list[int]], dict[int, list[int]], dict]:
    """Claims as lists of statement indices, earliest first; attachments {claim index: [statement index, ...]}
    (statements about several facts that cover this claim but stay in their own claim); grouping statistics.

    Round 1 judges shortlisted pairs of micro-claims; each verdict adds +1 ("same") or -1 ("different") of evidence
    between the two, and groups join while their net evidence reaches `need` (Groups). Later rounds judge pairs of
    the groups formed so far (shortlisted the same way, three example sentences each), with a verdict worth `need`
    for the pair, until a round joins nothing or `rounds` is reached. "Covers" verdicts add no evidence; in round 1
    the covering micro-claim is attached to the claim of the micro-claim it covers."""
    micro = micro_claims(statements)
    st = {"statements": len(statements), "micro_claims": len(micro), "pairs_shortlisted": 0, "pairs_same": 0,
          "pairs_covers": 0, "rounds": 0}
    G = Groups(len(micro), [Counter(u for i in g if (u := unit(statements[i]))) for g in micro])
    judged: set[frozenset] = set()                   # group pairs (by content) already judged
    r1: dict[tuple[int, int], str] = {}
    covers: list[tuple[list[int], list[int]]] = []   # (broad statements, narrow statements)
    for r in range(rounds):
        ids = sorted(G.members)
        units = [[i for j in G.members[g] for i in micro[j]] for g in ids]
        keys = [frozenset(G.members[g]) for g in ids]
        pos = {k: j for j, k in enumerate(keys)}
        skip = set()
        for pk in judged:  # pairs whose two groups are unchanged since they were judged
            ka, kb = tuple(pk)
            if ka in pos and kb in pos:
                skip.add((min(pos[ka], pos[kb]), max(pos[ka], pos[kb])))
        pairs = shortlist(statements, units, skip=skip, k=K if r == 0 else 3, tau=TAU if r == 0 else TAU / 2)
        if not pairs:
            break
        verdict = (judge_pairs(statements, units, pairs, workers, n_ex=2 if r == 0 else 3) if use_llm
                   else _rule_verdict(pairs))
        judged |= {frozenset((keys[a], keys[b])) for a, b in verdict}
        if r == 0:
            r1 = dict(verdict)  # round 1 units are the micro-claims themselves
        st["pairs_shortlisted"] += len(pairs)
        st["pairs_same"] += sum(v == "same" for v in verdict.values())
        st["pairs_covers"] += sum(v in ("a_covers_b", "b_covers_a") for v in verdict.values())
        for (a, b), v in verdict.items():
            if v in ("a_covers_b", "b_covers_a"):
                if r == 0:  # a micro-claim about several facts: attach it to the claim it covers
                    covers.append((units[a], units[b]) if v == "a_covers_b" else (units[b], units[a]))
            elif v in ("same", "different"):
                ga, gb = ids[a], ids[b]
                w = 1.0 if r == 0 else float(need(G.size(ga), G.size(gb)))
                G.add(G.members[ga][0], G.members[gb][0], w if v == "same" else -w)
        G.round = r + 1
        joined = G.agglomerate()
        st["rounds"] = r + 1
        st[f"round{r + 1}"] = {"units": len(units), "pairs": len(pairs), "joined": joined}
        if not joined and r > 0:
            break
    st["joins_refused_unit"] = G.refused
    LAST["micro"], LAST["log"] = micro, G.log
    if CHECK and use_llm and st["rounds"]:
        st["check"] = (split_check if CHECK_MODE == "split" else membership_check)(statements, micro, G, r1, workers)
        st["check"]["mode"] = CHECK_MODE
    claims = [sorted((i for j in m for i in micro[j]), key=lambda i: (statements[i]["ts"], statements[i]["statement_id"]))
              for m in G.members.values()]
    claims.sort(key=lambda g: (statements[g[0]]["ts"], statements[g[0]]["statement_id"]))
    where = {i: k for k, g in enumerate(claims) for i in g}
    attach: dict[int, list[int]] = defaultdict(list)
    for broad, narrow in covers:
        k = where[narrow[0]]
        attach[k].extend(i for i in broad if where[i] != k and i not in attach[k])
    st["claims"] = len(claims)
    st["attached"] = sum(len(v) for v in attach.values())
    return claims, dict(attach), st
