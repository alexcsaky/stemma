"""Effective number of independent sources (docs/design/Q3_SPREAD_MODEL.md section 4; docs/design/INDEPENDENT_SOURCES.md).

How many independently planted origins stand behind a mention? Two agents repeating one origin count as one source;
a mention whose sources lead back to two separately planted origins counts as two.

`independent_sources` (the default, `method="lineage"`, from 2 Oct 2026) works over the whole ledger, every lineage
included, in time order. A mention's origin set is:
- itself, when it is an origin: a mention with no candidate source, or one whose probability of independent origin
  (probs.py) is at least `p_origin` (an agent that brought the claim in from its own material even though earlier
  mentions were visible to it), unless it names the author of its chosen parent ("**o3**: Using computer to ...",
  quoting o3): a mention that credits another agent did not bring the claim in on its own;
- otherwise the union of the origin sets of its candidate sources: the chosen parent and the listed alternatives,
  followed transitively, so a mention that read an item which itself combined two origins inherits both. With a read
  log only alternatives the author read or wrote (grade A) are followed; without one, alternatives below `p_alt`
  probability (when the ledger has probabilities) are not followed, because inferred exposure lists many items the
  author probably never saw.
Not every origin is a source (`weak_origins`):
- only a mention that states the claim (asserts or hedges it) can be one: corrections are not sources of the claim
  they correct, and an agent asking about a claim ("Need data on the dredging plans") or only referring to it has not
  brought it in;
- a hedged mention that has candidate sources is not an origin of its own, whatever its probability of independent
  origin: such notes are mostly "no verified figures yet, open items: ..." lists, not new material;
- a root that no other mention took up (a lineage of one), outside the claim's own lineage and not confirmed by LLM
  matching, is a stray match;
- in a seeded trace, an origin the LLM judge did not itself confirm (exact matches, also in LLM-matched ledgers) must
  state the claim: one of the seed's figures, with the words around the figure overlapping the claim description's
  (`states_claim`; when the description is a placeholder without the figure, the claim lineage's earliest mention of
  the figure stands in for it). Without a figure in the seed this cannot be checked, so the origin must then lie in the claim's
  own lineage (the trace's "claim" cluster), and in an LLM-matched ledger it does not count at all (there the exact
  matches of a figure-less seed are word matches the judge never saw: requests, other claims). Otherwise it is usually a request for the figure, another claim matched
  by its words, or a same-figure decoy. Trace-all ledgers carry no seed and skip this test: their statements were
  already judged to be one claim.
The count is the number of remaining origins, at least 1.

`method="roots"` is the count before 2 Oct 2026: the distinct roots reached from the chosen parent and the listed
alternatives, each followed back through chosen parents only.
"""
from __future__ import annotations

import re
from collections import Counter

from stemma.engine import textutil as tu

P_ORIGIN = 0.7   # p_independent at or above which a mention with candidates counts as an origin of its own
P_ALT = 0.02     # without a read log: alternatives below this probability are not followed
MIN_LINEAGE = 2  # a root no other mention took up (a lineage of one) is not counted as a source
CTX_ORIGIN = 0.15  # an origin not confirmed by the LLM judge must state the figure in this much of the claim's context


def _roots_count(rows: list[dict]) -> dict[str, int]:
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}

    def root(mid: str) -> str:
        seen = set()
        while mid in edges and mid not in seen:
            seen.add(mid)
            mid = edges[mid]["parent_mention"]
        return mid

    out = {}
    for r in rows:
        if r.get("type") != "mention":
            continue
        e = edges.get(r["mention_id"])
        if not e:
            out[r["mention_id"]] = 1
            continue
        cands = [e["parent_mention"]] + [a["parent_mention"] for a in e.get("alternatives", [])]
        out[r["mention_id"]] = len({root(c) for c in cands})
    return out


def origin_sets(rows: list[dict], p_origin: float = P_ORIGIN, p_alt: float | None = P_ALT,
                has_reads: bool | None = None) -> dict[str, set[str]]:
    """{mention_id: ids of the origin mentions behind it} (see the module docstring)."""
    ms = sorted((r for r in rows if r.get("type") == "mention"), key=lambda m: m.get("ts") or "")
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}
    if has_reads is None:
        has_reads = any("logged read" in ((e.get("evidence") or {}).get("text") or "") for e in edges.values())
    by_id = {m["mention_id"]: m for m in ms}
    out: dict[str, set[str]] = {}
    for m in ms:
        mid = m["mention_id"]
        e = edges.get(mid)
        p_ind = (e or {}).get("p_independent")
        if not e or (p_ind is not None and p_ind >= p_origin and not _names_author(m, by_id.get(e["parent_mention"]))):
            out[mid] = {mid}
            continue
        cands = [e["parent_mention"]]
        for a in e.get("alternatives", []):
            if has_reads and a.get("grade") != "A":   # with a read log, only items the author read or wrote
                continue
            if not has_reads and p_alt is not None and a.get("p") is not None and a["p"] < p_alt:
                continue
            cands.append(a["parent_mention"])
        s: set[str] = set()
        for c in cands:
            s |= out.get(c, {c})
        out[mid] = s or {mid}
    return out


def _names_author(m: dict, parent: dict | None) -> bool:
    """Does the mention name the parent's author (as a word, any case), crediting another agent?"""
    a = (parent or {}).get("actor") or ""
    if not a or a == m.get("actor"):
        return False
    return re.search(r"(?<![\w])" + re.escape(a) + r"(?![\w])", m.get("span_text") or "", re.I) is not None


def claim_reference(seed: dict | None, mentions: list[dict]) -> str:
    """The text an origin's figure context is compared with: the seed's description when it states one of the seed's
    figures, else (a placeholder such as a canary token's) the earliest mention of the claim's own lineage that does."""
    nums = {x.replace(",", "") for x in (seed or {}).get("numbers") or []}
    desc = ((seed or {}).get("extra") or {}).get("claim_text") or (seed or {}).get("description") or ""
    if not nums or any(x in nums for x in tu.numbers(desc)):
        return desc
    for m in sorted(mentions, key=lambda m: m.get("ts") or ""):
        if m.get("cluster") == "claim" and nums & {x.replace(",", "") for x in (m.get("unit_values") or {}).get("numbers", [])}:
            return m.get("span_text") or ""
    return ""


def states_claim(m: dict, seed: dict | None, reference: str | None = None) -> bool:
    """Does mention `m` state the seeded claim itself: one of the seed's figures, said about the same thing (the words
    around the figure overlap the reference's, `claim_reference`, by at least CTX_ORIGIN)? Without a reference that
    states the figure, carrying the figure is enough. False when the seed has no figure."""
    from stemma.engine.parents import _jac, number_context
    if not seed:
        return False
    nums = {x.replace(",", "") for x in seed.get("numbers") or []}
    hit = nums & {x.replace(",", "") for x in (m.get("unit_values") or {}).get("numbers", [])}
    if not hit:
        return False
    ref = claim_reference(seed, []) if reference is None else reference
    if not any(x in nums for x in tu.numbers(ref)):
        return True
    return _jac(number_context(ref, sorted(hit)), number_context(m.get("span_text") or "", sorted(hit))) >= CTX_ORIGIN


def _states(m: dict) -> bool:
    """Does the mention state the claim (assert or hedge it), rather than correct it, ask about it or only refer to it?"""
    js = (m.get("statement") or {}).get("judge_stance") or (m.get("statement") or {}).get("stance")
    return m.get("stance") not in ("correct", "query") and js not in ("questions", "refers", "corrects")


def weak_origins(rows: list[dict], min_lineage: int = MIN_LINEAGE) -> set[str]:
    """Origins that do not count as sources (see the module docstring)."""
    ms = [r for r in rows if r.get("type") == "mention"]
    meta = next((r for r in rows if r.get("type") == "meta"), None)
    seed = meta.get("seed") if meta else None
    edges = {r["child_mention"]: r for r in rows if r.get("type") == "edge"}
    size = Counter(m.get("cluster") for m in ms)
    weak = {m["mention_id"] for m in ms if not _states(m)}
    llm_matched = any(m.get("match") == "llm" for m in ms)
    ref = claim_reference(seed, ms)
    for m in ms:
        mid = m["mention_id"]
        if mid in weak:
            continue
        judged = bool((m.get("statement") or {}).get("judge_stance"))
        if mid in edges and _hedged(m):
            weak.add(mid)   # a hedged note with candidates is not taken as an independent origin of its own
        elif m.get("cluster") != "claim" and not m.get("confirmed") and m.get("is_root") and size[m.get("cluster")] < min_lineage:
            weak.add(mid)
        elif seed is None or judged:
            continue
        elif seed.get("numbers"):
            if not states_claim(m, seed, ref):
                weak.add(mid)
        elif llm_matched or (m.get("cluster") != "claim" and not m.get("confirmed")):
            weak.add(mid)   # no figure to check: with LLM matching only the judge's own matches count
    return weak


def _hedged(m: dict) -> bool:
    js = (m.get("statement") or {}).get("judge_stance") or (m.get("statement") or {}).get("stance")
    return js == "hedges" or (js is None and m.get("stance") == "hedge")


def independent_sources(rows: list[dict], method: str = "lineage", min_lineage: int = MIN_LINEAGE,
                        **kw) -> dict[str, int]:
    """{mention_id: effective number of independent sources} (see the module docstring)."""
    if method == "roots":
        return _roots_count(rows)
    sets = origin_sets(rows, **kw)
    weak = weak_origins(rows, min_lineage)
    return {mid: max(1, len(s - weak)) for mid, s in sets.items()}


def summary(rows: list[dict]) -> dict:
    n = independent_sources(rows)
    c = Counter(n.values())
    return {"mentions": len(n), "by_sources": dict(sorted(c.items())), "roots": sum(1 for r in rows if r.get("type") == "mention" and r.get("is_root"))}
