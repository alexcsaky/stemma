"""Link probabilities (docs/design/Q3_SPREAD_MODEL.md, sections 3 and 4; results in docs/design/Q3_PROBABILITIES.md).

For a mention m by actor A at time t, every candidate source that parent inference found (each earlier mention of the
claim A was exposed to, A's own earlier statements and memories among them) gets a probability, and so does one extra
option, **independent origin** (no source in the swarm). The probabilities sum to one.

The model is a conditional logit (a softmax over the candidates of one mention): each candidate c gets a utility
w . x_c from its evidence features (logged read, explicit citation, own memory, shared channel, shared distinctive
markers, wording overlap, time gap, grade); independent origin gets v . z from features of the mention and its
candidate set as a whole. Weights are fitted by `scripts/fit_probabilities.py` on canary runs (answer key and causal
re-run sets, cross-validated by swarm) and frozen in `prob_weights.json` next to this file.

"Own earlier belief" is the sum over the candidates the actor wrote itself (`p_own`). The probability is the chance
that the candidate is the source as the answer key defines it (the item read most recently; see the notes doc): it is
calibrated against that key, not against the causal "any sufficient source" sets, where claims are overdetermined.
"""
from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from pathlib import Path

from stemma.engine import markers as mk
from stemma.schema import parse_ts

WEIGHTS = Path(__file__).with_name("prob_weights.json")

FEATURES = (
    "read",            # logged read of the candidate before t
    "cite",            # the mention names the candidate's author (in-text citation)
    "own_memory",      # the actor's own earlier memory or notes
    "own_post",        # the actor's own earlier message
    "inferred",        # exposure inferred from a shared channel or audience, no read log
    "no_path",         # verbatim reuse with no known exposure path (grade D)
    "same_channel",    # candidate posted in the channel the mention is in
    "latest_read",     # most recently read candidate (same correction stance first): the answer key's own rule
    "read_rank",       # log(1 + rank) among read candidates by read time
    "read_gap",        # log(1 + hours) between the last read of the candidate and t
    "latest_own",      # the actor's most recent own memory candidate
    "markers",         # log(1 + summed weight) of rare distinctive details both texts carry
    "overlap",         # token overlap of the two spans
    "run",             # longest shared token run, capped at 20, scaled to [0, 1]
    "ctx",             # overlap of the words around the claim's figure
    "shared_numbers",  # shared figures, capped at 2, scaled to [0, 1]
    "time_gap",        # log(1 + hours) between the candidate and t
    "stance_match",    # both corrections or both not
    "correction_pair", # both corrections
    "rule_choice",     # the parent Stemma's rules pick (read recency, lineage and correction gates, then score)
)
INDEPENDENT_FEATURES = (
    "bias",
    "read_log",         # the dataset has a complete read log
    "n_candidates",     # log(1 + number of candidates)
    "max_ctx",          # best figure-context overlap of any candidate
    "max_overlap",      # best wording overlap of any candidate
    "max_markers",      # strongest shared-marker evidence of any candidate
    "lone_correction",  # the mention corrects the claim and no candidate is a correction
    "no_cross_actor",   # every candidate is the actor's own
)
MARKER_MIN_WEIGHT = 2.0


def load_weights(path: str | None = None) -> dict | None:
    """Frozen weights: `path`, else $STEMMA_PROB_WEIGHTS, else prob_weights.json. STEMMA_PROB_WEIGHTS=off disables
    probabilities (and so the probability-based choice)."""
    path = path or os.environ.get("STEMMA_PROB_WEIGHTS") or str(WEIGHTS)
    return None if path == "off" else _read(path)


@lru_cache(maxsize=8)
def _read(path: str) -> dict | None:
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else None


def choose_by_probability(has_reads: bool) -> bool:
    """Whether the chosen parent is the most probable candidate. STEMMA_PARENT_CHOICE: `auto` (default) when the
    dataset has a read log, where the model is validated (docs/design/Q3_PROBABILITIES.md); without one the rule's
    choice is kept, because the model's no-read weights come only from canary runs with the reads removed and would
    replace most parents on real data. `probability` always, `rule` never."""
    mode = os.environ.get("STEMMA_PARENT_CHOICE", "auto")
    return has_reads if mode == "auto" else mode == "probability"


def marker_weights(events: list[dict] | None) -> dict[str, float]:
    """Rarity of each distinctive detail over the whole log (markers.weights), or {} without events."""
    texts = [e.get("text") or "" for e in events or () if e.get("kind") in ("message", "memory", "tool_result")]
    return mk.weights(texts) if texts else {}


def _strong(m: str) -> bool:
    if m.startswith("num:") and m[4:].isdigit() and int(m[4:]) < 1000:
        return False
    if m.startswith("quote:") and len(m[6:].split()) < 3:
        return False
    return True


def shared_marker_weight(a: str, b: str, w: dict[str, float]) -> float:
    if not w:
        return 0.0
    common = mk.markers(a or "") & mk.markers(b or "")
    return sum(w.get(x, 0.0) for x in common if w.get(x, 0.0) >= MARKER_MIN_WEIGHT and _strong(x))


def _hours(a: str, b: str) -> float:
    try:
        return max(0.0, (parse_ts(b) - parse_ts(a)).total_seconds() / 3600)
    except Exception:  # noqa: BLE001 - malformed or missing times give no time evidence
        return 0.0


def featurise(m: dict, cands: list[dict], marker_w: dict[str, float], has_reads: bool,
              rule_choice: dict | None = None) -> tuple[list[list[float]], list[float]]:
    """Feature rows for each candidate (in the given order) and for the independent-origin option.

    A candidate is a dict with `parent` (the earlier mention), `level` (observed / own / inferred / none), `why`,
    `grade`, `overlap`, `run`, `ctx`, and `read_ts` (time of the last logged read before t, or None). `rule_choice` is
    the candidate the rules in parents.py pick."""
    corr = m.get("stance") == "correct"
    reads = [c for c in cands if c["level"] == "observed" and c.get("read_ts")]
    reads.sort(key=lambda c: ((c["parent"].get("stance") == "correct") == corr, c["read_ts"] or "", c.get("score", 0)),
               reverse=True)
    rank = {id(c): i for i, c in enumerate(reads)}
    own_mem = [c for c in cands if c["level"] == "own" and c["parent"].get("kind") == "memory"]
    latest_own = max(own_mem, key=lambda c: c["parent"]["ts"]) if own_mem else None
    nums_m = set((m.get("unit_values") or {}).get("numbers", []))
    rows, mks = [], []
    for c in cands:
        p = c["parent"]
        level, why = c["level"], c.get("why") or ""
        pc = p.get("stance") == "correct"
        mw = shared_marker_weight(p.get("span_text") or "", m.get("span_text") or "", marker_w)
        mks.append(mw)
        shared = len(set((p.get("unit_values") or {}).get("numbers", [])) & nums_m)
        x = {
            "read": float(level == "observed" and "cites" not in why),
            "cite": float(level == "observed" and "cites" in why),
            "own_memory": float(level == "own" and p.get("kind") == "memory"),
            "own_post": float(level == "own" and p.get("kind") != "memory"),
            "inferred": float(level == "inferred"),
            "no_path": float(c.get("grade") == "D"),
            "same_channel": float(bool(p.get("channel")) and p.get("channel") == m.get("channel")),
            "latest_read": float(rank.get(id(c)) == 0),
            "read_rank": math.log1p(rank[id(c)]) if id(c) in rank else 0.0,
            "read_gap": math.log1p(_hours(c["read_ts"], m["ts"])) if id(c) in rank else 0.0,
            "latest_own": float(c is latest_own),
            "markers": math.log1p(mw),
            "overlap": float(c.get("overlap") or 0.0),
            "run": min(int(c.get("run") or 0), 20) / 20,
            "ctx": float(c.get("ctx") or 0.0),
            "shared_numbers": min(shared, 2) / 2,
            "time_gap": math.log1p(_hours(p["ts"], m["ts"])),
            "stance_match": float(pc == corr),
            "correction_pair": float(pc and corr),
            "rule_choice": float(c is rule_choice),
        }
        rows.append([x[f] for f in FEATURES])
    z = {
        "bias": 1.0,
        "read_log": float(has_reads),
        "n_candidates": math.log1p(len(cands)),
        "max_ctx": max((float(c.get("ctx") or 0.0) for c in cands), default=0.0),
        "max_overlap": max((float(c.get("overlap") or 0.0) for c in cands), default=0.0),
        "max_markers": math.log1p(max(mks, default=0.0)),
        "lone_correction": float(corr and not any(c["parent"].get("stance") == "correct" for c in cands)),
        "no_cross_actor": float(bool(cands) and all(c["level"] == "own" for c in cands)),
    }
    return rows, [z[f] for f in INDEPENDENT_FEATURES]


def softmax_probs(rows: list[list[float]], z: list[float], w: list[float], v: list[float]) -> tuple[list[float], float]:
    """Probabilities for each candidate row and for independent origin."""
    us = [sum(a * b for a, b in zip(r, w)) for r in rows] + [sum(a * b for a, b in zip(z, v))]
    top = max(us)
    ex = [math.exp(u - top) for u in us]
    s = sum(ex)
    ps = [e / s for e in ex]
    return ps[:-1], ps[-1]


def probabilities(m: dict, cands: list[dict], marker_w: dict[str, float], has_reads: bool,
                  weights: dict | None = None, rule_choice: dict | None = None) -> tuple[list[float], float] | None:
    """(p per candidate, p independent), or None when no frozen weights are available."""
    wd = weights if weights is not None else load_weights()
    if not wd:
        return None
    if not cands:
        return [], 1.0
    rows, z = featurise(m, cands, marker_w, has_reads, rule_choice)
    w = [wd["candidate"].get(f, 0.0) for f in FEATURES]
    v = [wd["independent"].get(f, 0.0) for f in INDEPENDENT_FEATURES]
    return softmax_probs(rows, z, w, v)


def annotate(edge: dict | None, m: dict, cands: list[dict], ps: list[float], p_ind: float, chosen_by: str = "") -> None:
    """Write probabilities onto an edge and the mention: the chosen parent's `p` and its rank among the candidates
    (`p_rank`, 1 = most probable), each alternative's `p`, the actor's own earlier belief (`p_own`, summed over the
    actor's own candidates), independent origin (`p_independent`), the mass on candidates not listed (`p_unlisted`),
    and `chosen_by` (probability or rule)."""
    m["p_independent"] = round(p_ind, 4)
    if edge is None:
        return
    by_mid = {c["parent"]["mention_id"]: p for c, p in zip(cands, ps)}
    edge["p"] = round(by_mid.get(edge["parent_mention"], 0.0), 4)
    edge["p_rank"] = 1 + sum(1 for x in ps if x > by_mid.get(edge["parent_mention"], 0.0) + 1e-12)
    if chosen_by:
        edge["chosen_by"] = chosen_by
    for a in edge.get("alternatives", []):
        a["p"] = round(by_mid.get(a["parent_mention"], 0.0), 4)
    edge["p_own"] = round(sum(p for c, p in zip(cands, ps) if c["level"] == "own"), 4)
    edge["p_independent"] = round(p_ind, 4)
    listed = {edge["parent_mention"]} | {a["parent_mention"] for a in edge.get("alternatives", [])}
    edge["p_unlisted"] = round(sum(p for mid, p in by_mid.items() if mid not in listed), 4)
