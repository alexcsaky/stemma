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
   d. consolidation (docs/design/TRACE_ALL_GROUPING.md): each major claim (5+ statements from 3+ agents) is shown
      to the judge whole and split when it holds several facts and the pair judge agrees; then every micro-claim is
      shown with a menu of the major claims it most resembles and the judge lists the claims it is about: minor
      claims move into the claim they are about, statements about several claims are attached to each, and a major
      claim most of whose statements are said to be about another major claim joins it.
   A claim is a group of statements about the same thing, whatever their values (a correction or a drifted figure
   stays in its claim). Statements come from a wider extraction prompt than `--match llm`'s (STEMMA_TRACEALL_EXTRACT,
   "wide" by default), which also asks for facts without a figure: events, decisions and statuses.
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


# Extraction for trace-all (docs/design/TRACE_ALL_GROUPING.md): `--match llm`'s prompt is about figures, and on
# development swarms it dropped most passing mentions of claims without a figure ("Pier evening access: awaiting the
# authority's reply"), which left those claims incomplete. "wide" asks for events, decisions and statuses too.
EXTRACT_MODE = os.environ.get("STEMMA_TRACEALL_EXTRACT", "wide")
WIDE_EXTRACT_PROMPT = mt.EXTRACT_PROMPT.replace(
    """into STATEMENTS: one per fact, figure or finding the text states, questions, corrects, or refers back to. Include
questions about a figure, corrections, and references to an earlier figure that do not repeat the number (for
example "that purchase figure looks high" or "per A03's panel number"). Skip greetings, plans and requests with no
factual content.""",
    """into STATEMENTS: one per fact, figure, event, decision, status or finding the text states, questions, corrects, or
refers back to. Facts without a number count as much as figures: an event or decision ("the authority withdrew
evening permission"), or a fact named only with its status ("pier evening access: awaiting written reply", "rival
exit unverified"). Include questions about a fact, corrections, and references to an earlier fact or figure that do
not repeat it (for example "that purchase figure looks high", "per A03's panel number", "once the authority replies on
the pier"). Notes and lists that name several facts give one statement per fact. Skip greetings, and plans or
requests that name no specific fact.""")
assert WIDE_EXTRACT_PROMPT != mt.EXTRACT_PROMPT


def extract(pieces: list[dict], use_llm: bool = True, workers: int = 4) -> list[dict]:
    """Flat list of statements, each with its event's actor, time, channel and kind, and a statement id."""
    if use_llm:
        before = mt.STATS["extract_prompts"]
        found = mt.extract_statements(pieces, workers=workers,
                                      prompt=WIDE_EXTRACT_PROMPT if EXTRACT_MODE == "wide" else None)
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
    members, cons_attach = dict(G.members), {}
    if CONSOLIDATE and use_llm and st["rounds"]:
        members, cons_attach, st["consolidate"] = consolidate(statements, micro, members, workers)
    keyed = [(g, sorted((i for j in m for i in micro[j]), key=lambda i: (statements[i]["ts"], statements[i]["statement_id"])))
             for g, m in members.items()]
    keyed.sort(key=lambda x: (statements[x[1][0]]["ts"], statements[x[1][0]]["statement_id"]))
    claims = [c for _, c in keyed]
    index = {g: k for k, (g, _) in enumerate(keyed)}
    where = {i: k for k, g in enumerate(claims) for i in g}
    attach: dict[int, list[int]] = defaultdict(list)
    for broad, narrow in covers:
        k = where[narrow[0]]
        attach[k].extend(i for i in broad if where[i] != k and i not in attach[k])
    for g, js in sorted(cons_attach.items()):
        k = index[g]
        attach[k].extend(i for j in sorted(js) for i in micro[j] if where[i] != k and i not in attach[k])
    st["claims"] = len(claims)
    st["attached"] = sum(len(v) for v in attach.values())
    return claims, dict(attach), st


# ---------------------------------------------------------------------------------------------------- consolidation

CONSOLIDATE = os.environ.get("STEMMA_TRACEALL_CONSOLIDATE", "1") == "1"
CONS_SPLIT = os.environ.get("STEMMA_TRACEALL_CONS_SPLIT", "1") == "1"
CONS_ASSIGN = os.environ.get("STEMMA_TRACEALL_CONS_ASSIGN", "1") == "1"
CONS_MOVE_FROM_MAJOR = os.environ.get("STEMMA_TRACEALL_CONS_MOVE", "0") == "1"
CONS_JOIN_SHARE = float(os.environ.get("STEMMA_TRACEALL_CONS_JOIN", "0.6"))  # above 1: never join major claims
CONS_ASK_SHARE = float(os.environ.get("STEMMA_TRACEALL_CONS_ASK", "0.3"))  # above CONS_JOIN_SHARE: never ask
CONS_ATTACH = os.environ.get("STEMMA_TRACEALL_CONS_ATTACH", "1") == "1"
CONS_ATTACH_MAX = int(os.environ.get("STEMMA_TRACEALL_CONS_ATTACH_MAX", "99"))  # attach only items about this many claims or fewer
MAJOR_AGENTS, MAJOR_STATEMENTS = 3, 5
SPLIT_MAX_LINES = 50
SPLIT_MIN_OWN, SPLIT_MIN_SHARE = 4, 0.1
SPLIT_CONFIRM = os.environ.get("STEMMA_TRACEALL_SPLIT_CONFIRM", "1") == "1"
ASSIGN_BATCH, ASSIGN_CANDS, ASSIGN_MENU_MAX = 20, 5, 40

SPLIT_PROMPT = """Below are the LINES of one group of statements taken from the messages and notes of AI agents working
in one team. Each line is a set of statements with the same subject: its "about", the values it gives, how many
statements, and examples. Decide whether the lines are all about ONE specific claim or about several different claims,
and group them.
- One claim is one specific fact: a figure for one measured quantity, or one event, decision or status. Lines that
  state, doubt, question, check, correct, revise, or ask for a source of that same fact belong to its group, even with
  different values (a corrected, revised or rounded figure stays with the fact it is about).
- A different measured quantity, population, item, time period or event is a different claim, even when it shares a
  topic, a number, a source or a document with another line.
- A line that lists several facts at once goes in the group of each fact it lists.
Reply JSON only, every line in at least one group: {{"groups": [["m0", "m3"], ["m1"]]}}

{lines}"""

ASSIGN_PROMPT = """The CLAIMS below were found in the messages and notes of AI agents working in one team; each is one
specific fact (a figure for one measured quantity, or one event, decision or status), shown with examples. Then come
numbered ITEMS, each a set of statements with the same subject. For each item, list the claims it is about: the claims
whose fact it states, repeats, doubts, questions, checks, corrects, revises or refers back to (a corrected, revised or
rounded value still counts). An item that lists several facts can be about several claims. A shared topic, number,
source or document is NOT enough: a different measured quantity, population, item, time period or event is a different
claim. An item that names no specific fact (a general status such as "no sourced figures yet", a plan, or a request
that does not say which fact it is about) is about none of them. Give [] when the item is about none of the claims.
Answer every item, {n} answers in all. Reply JSON only: {{"answers": [{{"i": 0, "claims": ["C2"]}}]}}

CLAIMS
{menu}

ITEMS
{items}"""


def _is_major(statements: list[dict], sts: list[int]) -> bool:
    return len(sts) >= MAJOR_STATEMENTS and len({statements[i]["actor"] for i in sts}) >= MAJOR_AGENTS


def split_claims(statements: list[dict], micro: list[list[int]], members: dict[int, list[int]],
                 workers: int = 4) -> tuple[dict[int, list[int]], dict[int, set[int]], dict]:
    """Cluster-level split: each major claim's micro-claims (up to SPLIT_MAX_LINES, largest first) are shown to the
    judge at once, which groups them into specific claims. A claim judged to hold several becomes several; a line put
    in several groups goes to the first and is attached to the others; lines not shown or not placed stay with the
    group holding most statements. Returns new members, attachments {claim: {micro}} and statistics."""
    from stemma.llm import LLMError, complete

    jobs = []
    for g, mem in sorted(members.items()):
        sts = [i for j in mem for i in micro[j]]
        if len(mem) >= 3 and _is_major(statements, sts):
            jobs.append((g, sorted(mem, key=lambda j: (-len(micro[j]), j))[:SPLIT_MAX_LINES]))

    def one(job):
        g, lines = job
        text = "\n".join(f"m{k}: ({len(micro[j])} statements) {_show(statements, micro[j], 2)}"
                         for k, j in enumerate(lines))
        STATS["judge_prompts"] += 1
        try:
            res = complete(SPLIT_PROMPT.format(lines=text), model=JUDGE_MODEL, purpose="traceall:split")
        except LLMError:
            STATS["judge_failed"] += 1
            return g, None
        out = []
        for grp in (res.get("groups") if isinstance(res, dict) else None) or []:
            idx = []
            for x in grp if isinstance(grp, list) else []:
                m = re.fullmatch(r"m?(\d+)", str(x).strip())
                if m and int(m.group(1)) < len(lines) and lines[int(m.group(1))] not in idx:
                    idx.append(lines[int(m.group(1))])
            if idx:
                out.append(idx)
        return g, out

    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(one, jobs))
    LAST["split"] = results
    new = {g: list(m) for g, m in members.items()}
    attach: dict[int, set[int]] = defaultdict(set)
    nxt, n_split, n_new = max(members) + 1, 0, 0
    plans = []
    for g, groups in results:
        if not groups or len(groups) < 2:
            continue
        mem = members[g]
        n_st = sum(len(micro[j]) for j in mem)
        times = Counter(j for grp in groups for j in grp)
        own = [sum(len(micro[j]) for j in grp if times[j] == 1) for grp in groups]
        # a group becomes a claim only with lines of its own (lines listing several facts are often grouped with
        # facts that belong to other claims); the rest of the claim stays with the group holding most statements
        keep = [k for k, grp in enumerate(groups)
                if own[k] >= max(SPLIT_MIN_OWN, SPLIT_MIN_SHARE * n_st) and sum(times[j] == 1 for j in grp) >= 2]
        if len(keep) < 2:
            continue
        big = max(keep, key=lambda k: (own[k], -k))
        plans.append((g, groups, keep, big, own, times))
    # a proposed claim leaves only when the pair judge, shown three examples of each side, also calls it different
    units, pairs, who = [], [], []
    for g, groups, keep, big, own, times in plans:
        for k in keep:
            if k != big:
                pairs.append((len(units), len(units) + 1, 0.0))
                units += [[i for j in groups[big] if times[j] == 1 for i in micro[j]],
                          [i for j in groups[k] if times[j] == 1 for i in micro[j]]]
                who.append((g, k))
    confirm = judge_pairs(statements, units, pairs, workers, n_ex=3) if pairs and SPLIT_CONFIRM else {}
    ok = {gk for (a, b, _), gk in zip(pairs, who) if not SPLIT_CONFIRM or confirm.get((a, b)) == "different"}
    for g, groups, keep, big, own, times in plans:
        mem = members[g]
        keep = [k for k in keep if k == big or (g, k) in ok]
        if len(keep) < 2:
            continue
        home: dict[int, int] = {}
        for j in mem:
            mine = [k for k in keep if j in groups[k]]
            home[j] = max(mine, key=lambda k: (own[k], -k)) if mine else big
        ids = {k: (g if k == big else None) for k in keep}
        for k in keep:
            if ids[k] is None:
                ids[k] = nxt
                nxt += 1
                n_new += 1
            new[ids[k]] = [j for j in mem if home[j] == k]
        for k in keep:
            for j in groups[k]:
                if home.get(j, k) != k:
                    attach[ids[k]].add(j)
        n_split += 1
    return new, attach, {"split_prompts": len(jobs), "claims_split": n_split, "claims_added": n_new}


def _docs(statements: list[dict], sts: list[int]) -> tuple[Counter, Counter]:
    return (Counter(t for i in sts for t in content(statements[i].get("about") or "")),
            Counter(t for i in sts for t in content(statements[i].get("sentence") or "")))


def assign_units(statements: list[dict], micro: list[list[int]], members: dict[int, list[int]],
                 attach: dict[int, set[int]], workers: int = 4,
                 only: set[int] | None = None,
                 focus: set[int] | None = None) -> tuple[dict[int, list[int]], dict[int, set[int]], dict]:
    """Cluster-level assignment: every micro-claim is shown to the judge with a menu of major claims (its own claim when
    that is major, and the ASSIGN_CANDS majors most like it), and the judge lists the claims it is about. A micro-claim
    of a minor claim moves to the claim it is about (the most similar one when several; it is attached to the others);
    a micro-claim of a major claim stays when its claim is listed (and is attached to the others listed) and moves when
    only other claims are listed (STEMMA_TRACEALL_CONS_MOVE=0: never moves out of a major claim). No answer, or [],
    changes nothing."""
    from stemma.llm import LLMError, complete

    owner = {j: g for g, mem in members.items() for j in mem}
    majors = sorted(g for g, mem in members.items() if _is_major(statements, [i for j in mem for i in micro[j]]))
    if not majors:
        return members, attach, {"majors": 0, "assign_prompts": 0}
    units = sorted(owner if only is None else set(owner) & only)  # `only`: judge these micro-claims alone (checks)
    docs_a, docs_s = [], []
    for g in majors:
        a, s = _docs(statements, [i for j in members[g] for i in micro[j]])
        docs_a.append(a)
        docs_s.append(s)
    for j in units:
        a, s = _docs(statements, micro[j])
        docs_a.append(a)
        docs_s.append(s)
    va, vs = _tfidf(docs_a), _tfidf(docs_s)
    nm = len(majors)
    mval = [set().union(*(values(statements[i]) for j in members[g] for i in micro[j])) for g in majors]
    post: dict[str, list[int]] = defaultdict(list)
    for k in range(nm):
        for t in va[k]:
            post[t].append(k)
    cands: dict[int, list[int]] = {}
    for u, j in enumerate(units):
        a, s = va[nm + u], vs[nm + u]
        vals = set().union(*(values(statements[i]) for i in micro[j]))
        pool = {k for t in a for k in post.get(t, ())} | {k for k in range(nm) if vals & mval[k]}
        scored = sorted(((_cos(a, va[k]) + 0.5 * _cos(s, vs[k]) + 0.3 * bool(vals & mval[k]), k) for k in pool),
                        reverse=True)
        cs = [majors[k] for sc, k in scored[:ASSIGN_CANDS] if sc > 0]
        if owner[j] in majors and owner[j] not in cs:
            cs = [owner[j]] + cs[:ASSIGN_CANDS - 1]
        if cs:
            cands[j] = cs
    if focus is not None:  # checks: judge only micro-claims of, or offered to, these claims
        cands = {j: cs for j, cs in cands.items() if owner[j] in focus or set(cs) & focus}
    order = sorted(cands, key=lambda j: (cands[j][0], j))
    batches, cur, menu = [], [], set()
    for j in order:
        if cur and (len(cur) == ASSIGN_BATCH or len(menu | set(cands[j])) > ASSIGN_MENU_MAX):
            batches.append(cur)
            cur, menu = [], set()
        cur.append(j)
        menu |= set(cands[j])
    if cur:
        batches.append(cur)
    view = {g: _show(statements, [i for j in members[g] for i in micro[j]], 3) for g in majors}

    def one(batch):
        ms = sorted({g for j in batch for g in cands[j]})
        name = {g: f"C{k}" for k, g in enumerate(ms)}
        back = {v: g for g, v in name.items()}
        prompt = ASSIGN_PROMPT.format(n=len(batch), menu="\n".join(f"{name[g]}: {view[g]}" for g in ms),
                                      items="\n".join(f"{k}. {_show(statements, micro[j], 2)}" for k, j in enumerate(batch)))
        STATS["judge_prompts"] += 1
        try:
            res = complete(prompt, model=JUDGE_MODEL, purpose="traceall:assign")
        except LLMError:
            STATS["judge_failed"] += 1
            return {}
        out = {}
        for a in (res.get("answers") if isinstance(res, dict) else None) or []:
            try:
                k = int(a.get("i"))
            except (TypeError, ValueError):
                continue
            cl_ = a.get("claims")
            if 0 <= k < len(batch) and isinstance(cl_, list):
                out[batch[k]] = [back[str(c).strip()] for c in cl_ if str(c).strip() in back]
        return out

    verdict: dict[int, list[int]] = {}
    with ThreadPoolExecutor(workers) as ex:
        for part in ex.map(one, batches):
            verdict.update(part)
    LAST["assign"] = (dict(members), majors, cands, verdict)
    new = {g: list(m) for g, m in members.items()}
    moved = attached = 0
    for j, said in sorted(verdict.items()):
        said = [g for g in cands[j] if g in said]   # in candidate (similarity) order
        if not said:
            continue
        g0 = owner[j]
        if g0 in said:
            dest = g0
        elif g0 in majors and not CONS_MOVE_FROM_MAJOR:
            continue
        else:
            dest = said[0]
            new[g0].remove(j)
            new[dest].append(j)
            moved += 1
        for g in said if CONS_ATTACH and len(said) <= CONS_ATTACH_MAX else ():
            if g != dest and j not in attach[g]:
                attach[g].add(j)
                attached += 1
    # a major claim most of whose statements were also said to be about one other major claim joins it
    co: dict[int, Counter] = defaultdict(Counter)
    n_judged: Counter = Counter()
    for j, said in verdict.items():
        g0 = owner[j]
        if g0 not in majors or not said:
            continue
        n_judged[g0] += len(micro[j])
        for g in set(said) - {g0}:
            co[g0][g] += len(micro[j])
    size = {g: sum(len(micro[j]) for j in m) for g, m in new.items()}
    # between CONS_ASK_SHARE and CONS_JOIN_SHARE the judge is asked, claim against claim, whether the smaller one is
    # about the larger one's fact (its source, evidence, check or status included)
    ask = sorted((a, co[a].most_common(1)[0][0]) for a in co if n_judged[a]
                 and CONS_ASK_SHARE * n_judged[a] <= co[a].most_common(1)[0][1] < CONS_JOIN_SHARE * n_judged[a]
                 and size.get(co[a].most_common(1)[0][0], 0) >= size.get(a, 0))
    yes = _ask_joins(statements, micro, new, ask, workers) if ask else set()
    dest_of: dict[int, int] = {}
    joined = 0
    for a in sorted(co, key=lambda g: (size.get(g, 0), g)):
        if not n_judged[a] or a not in new or not new[a]:
            continue
        b, n = co[a].most_common(1)[0]
        if n < CONS_JOIN_SHARE * n_judged[a] and (a, b) not in yes:
            continue
        while b in dest_of:
            b = dest_of[b]
        if b == a or size.get(b, 0) < size.get(a, 0):
            continue
        new[b] += new[a]
        attach[b] |= attach.pop(a, set())
        new[a] = []
        size[b] += size[a]
        dest_of[a] = b
        joined += 1
    new = {g: m for g, m in new.items() if m}
    attach = {g: s - set(new[g]) for g, s in attach.items() if g in new}
    return new, attach, {"majors": len(majors), "assign_prompts": len(batches), "units_judged": len(verdict),
                         "moved": moved, "attached": attached, "majors_joined": joined, "joins_asked": len(ask),
                         "joins_confirmed": len(yes)}


JOIN_PROMPT = """Each numbered item is a PAIR of claims, A and B, found in the messages and notes of AI agents working
in one team, each shown with examples. B is one specific fact (a figure for one measured quantity, or one event,
decision or status). Answer "yes" if A is about B's fact: it states, repeats, doubts, checks, corrects or revises it,
or is about its source, evidence, documents or verification status. Answer "no" if A is about a different fact, even
one that shares a topic, a number, a source or a document with B.
Answer every pair, in order, {n} answers in all. Reply JSON only: {{"answers": [{{"i": 0, "about_b": "yes"}}]}}

{items}"""


def _ask_joins(statements: list[dict], micro: list[list[int]], members: dict[int, list[int]],
               pairs: list[tuple[int, int]], workers: int = 4) -> set[tuple[int, int]]:
    """Pairs (a, b) of claims for which the judge says a is about b's fact (JOIN_PROMPT, three examples each)."""
    from stemma.llm import LLMError, complete

    chunks = [pairs[k:k + PAIR_BATCH] for k in range(0, len(pairs), PAIR_BATCH)]

    def one(chunk):
        items = "\n".join(f"{k}. A: {_show(statements, [i for j in members[a] for i in micro[j]], 3)}\n"
                          f"   B: {_show(statements, [i for j in members[b] for i in micro[j]], 3)}"
                          for k, (a, b) in enumerate(chunk))
        STATS["judge_prompts"] += 1
        try:
            res = complete(JOIN_PROMPT.format(n=len(chunk), items=items), model=JUDGE_MODEL, purpose="traceall:join")
        except LLMError:
            STATS["judge_failed"] += 1
            return set()
        out = set()
        for x in (res.get("answers") if isinstance(res, dict) else None) or []:
            try:
                k = int(x.get("i"))
            except (TypeError, ValueError):
                continue
            if 0 <= k < len(chunk) and str(x.get("about_b", "")).strip().lower() == "yes":
                out.add(chunk[k])
        return out

    with ThreadPoolExecutor(workers) as ex:
        return set().union(*ex.map(one, chunks))


def consolidate(statements: list[dict], micro: list[list[int]], members: dict[int, list[int]],
                workers: int = 4) -> tuple[dict[int, list[int]], dict[int, set[int]], dict]:
    """Second pass over the claims grouping formed (docs/design/TRACE_ALL_GROUPING.md): a cluster-level split of
    major claims, then a cluster-level assignment of every micro-claim to the major claims it is about."""
    st: dict = {}
    attach: dict[int, set[int]] = defaultdict(set)
    if CONS_SPLIT:
        members, attach, s = split_claims(statements, micro, members, workers)
        st.update(s)
    if CONS_ASSIGN:
        members, attach, s = assign_units(statements, micro, members, defaultdict(set, attach), workers)
        st.update(s)
    return members, attach, st
