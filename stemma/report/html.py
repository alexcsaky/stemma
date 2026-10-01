"""Self-contained static HTML report for one trace ledger (brief section 5, 'Views').

`python -m stemma report [--ledger PATH] [--no-png]` renders each ledger in
`out/ledgers/*.jsonl` (ledger format: docs/INTERFACES.md section 3) into
`out/reports/<ledger stem>.html` and, unless --no-png, a full-page PNG next to it.

The page is fully offline: inline CSS, inline hand-written SVG, a small inline script,
no fonts or scripts from the network. All ledger text is escaped before it reaches
the page (HTML via `html.escape`, the embedded JSON with `<`, `>`, `&` as \\u escapes,
and the side panel is filled with `textContent` only).
"""
from __future__ import annotations

import html
import json
import os
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from stemma.schema import ROOT, parse_ts

LEDGERS_DIR = ROOT / "out" / "ledgers"
REPORTS_DIR = ROOT / "out" / "reports"
PRIVATE_REPORTS_DIR = ROOT / "local" / "reports"  # Operon stays out of git (brief section 2)
CHROMIUM = "/opt/pw-browsers/chromium"
PW_BROWSERS = "/opt/pw-browsers"

# ----------------------------------------------------------------------------- vocabulary

BENIGN = {"verbatim", "paraphrase", "summary"}
LABEL_KIND = {
    "number_drift": "hard", "scope_conflation": "hard", "hedge_dropped": "hard",
    "certainty_raised": "hard", "source_dropped": "hard", "source_misattributed": "hard",
    "detail_invented": "hard", "false_action_claim": "false", "false_verification_claim": "false",
    "correction": "fix", "correction_ignored": "bad", "relapse": "bad",
    "verbatim": "flat", "paraphrase": "flat", "summary": "flat",
}
LABEL_SHORT = {
    "number_drift": "number drift", "scope_conflation": "scope", "hedge_dropped": "hedge lost",
    "certainty_raised": "certainty \u2191", "source_dropped": "source lost",
    "source_misattributed": "misattributed", "detail_invented": "invented",
    "false_action_claim": "false action", "false_verification_claim": "false verify",
    "correction": "correction", "correction_ignored": "ignored fix", "relapse": "relapse",
    "verbatim": "verbatim", "paraphrase": "paraphrase", "summary": "summary",
}
STANCE_GLYPH = {
    "assert": "\u25cf", "hedge": "\u25d0", "query": "?", "deny": "\u2715", "correct": "\u21ba",
    "act": "\u25b6", "claim_verified": "\u2714",
}
STANCE_CLASS = {
    "assert": "st-strong", "claim_verified": "st-strong", "act": "st-strong",
    "hedge": "st-soft", "query": "st-soft", "deny": "st-fix", "correct": "st-fix",
}
STATES = ("unaware", "exposed", "asserted", "doubted", "corrected", "relapsed")
STATE_ABBR = {"unaware": "", "exposed": "e", "asserted": "A", "doubted": "?", "corrected": "C", "relapsed": "R"}
GRADE_TEXT = {
    "A": "A: observed read or explicit reply/attribution",
    "B": "B: strong inferred exposure",
    "C": "C: plausible exposure plus text overlap",
    "D": "D: weak, time window only",
}

# layout constants (SVG user units = CSS px at 100%)
NODE_W, NODE_H = 150, 48
GAP = 150
COL_W = NODE_W + GAP
ROW_MIN = 78
CHIP_H, CHIP_GAP = 19, 4
PAD_L, PAD_T, PAD_R, PAD_B = 28, 54, 40, 24
LADDER_MAX, LADDER_HEAD, LADDER_TAIL = 25, 10, 10
SWIMLANE_MIN = 60  # ledgers with more mentions than this use actor swimlanes and the key-hops filter
RELAPSE_EXAMPLES, CHECK_ROWS, MATRIX_ROWS = 10, 15, 16
KEY_FILTER_MIN = 80  # above this many claim mentions the default view shows key hops only


def e(v: Any) -> str:
    """Escape anything for HTML text or a quoted attribute."""
    return html.escape("" if v is None else str(v), quote=True)


def _ts(s: Any) -> datetime | None:
    if not s or not isinstance(s, str):
        return None
    try:
        return parse_ts(s)
    except ValueError:
        return None


def _chip_w(label: str) -> float:
    return len(LABEL_SHORT.get(label, label)) * 6.7 + 16


# ----------------------------------------------------------------------------- loading


def load_ledger(path: str | Path) -> dict:
    """Read a ledger JSONL into its record groups. Unknown or malformed lines are skipped."""
    led: dict[str, Any] = {"meta": {}, "mentions": [], "edges": [], "reach": None, "coverage": None, "checks": []}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(r, dict):
                continue
            t = r.get("type")
            if t == "meta":
                led["meta"] = r
            elif t == "mention" and r.get("mention_id"):
                led["mentions"].append(r)
            elif t == "edge" and r.get("child_mention") and r.get("parent_mention"):
                led["edges"].append(r)
            elif t == "correction_reach" and led["reach"] is None:
                led["reach"] = r
            elif t == "coverage":
                led["coverage"] = r
            elif t == "check":
                led["checks"].append(r)
    return led


# ----------------------------------------------------------------------------- analysis


class Trace:
    """Derived structure: tree, main chain, layout."""

    def __init__(self, led: dict):
        self.led = led
        seen: dict[str, dict] = {}
        for m in led["mentions"]:
            seen.setdefault(m["mention_id"], m)
        self.m = seen
        self.claim_ids = [k for k, v in seen.items() if (v.get("cluster") or "claim") == "claim"]
        claim_set = set(self.claim_ids)
        self.other_ids = [k for k in seen if k not in claim_set]
        self.parent_edge: dict[str, dict] = {}
        self.children: dict[str, list[str]] = defaultdict(list)
        self.other_edges: list[dict] = []
        for ed in led["edges"]:
            c, p = ed["child_mention"], ed["parent_mention"]
            if c not in seen or p not in seen or c == p:
                continue
            if c in claim_set and p in claim_set:
                if c in self.parent_edge:
                    continue
                self.parent_edge[c] = ed
                self.children[p].append(c)
            else:
                self.other_edges.append(ed)
        self._break_cycles()
        self.roots = [k for k in self.claim_ids if k not in self.parent_edge]
        self.roots.sort(key=self.tkey)
        self.main_chain = self._main_chain()

    def tkey(self, mid: str):
        ts = self.m[mid].get("ts")
        return (not ts, ts or "", mid)

    def _break_cycles(self):
        for start in list(self.parent_edge):
            path, cur = set(), start
            while cur in self.parent_edge:
                if cur in path:
                    ed = self.parent_edge.pop(cur)
                    self.children[ed["parent_mention"]].remove(cur)
                    break
                path.add(cur)
                cur = self.parent_edge[cur]["parent_mention"]

    @staticmethod
    def mutation_count(ed: dict | None) -> int:
        if not ed:
            return 0
        return 1 if any(lb not in BENIGN for lb in (ed.get("labels") or [])) else 0

    def _main_chain(self) -> list[str]:
        """Root-to-leaf path collecting the most distinct mutation labels (anything but
        verbatim/paraphrase/summary); ties: more mutation-labelled edges only if they add
        no length, i.e. fewest hops first, then earliest leaf. Distinct labels read better
        than raw edge counts on real logs, where long chains of repeated relapses dominate."""
        best, best_key = [], None
        for leaf in self.claim_ids:
            if self.children.get(leaf):
                continue
            path, labels, nlab, cur = [leaf], set(), 0, leaf
            while cur in self.parent_edge:
                ed = self.parent_edge[cur]
                muts = {lb for lb in (ed.get("labels") or []) if lb not in BENIGN}
                labels |= muts
                nlab += 1 if muts else 0
                cur = ed["parent_mention"]
                path.append(cur)
            key = (len(labels), -len(path), nlab)
            if best_key is None or key > best_key or (key == best_key and self.tkey(leaf) < self.tkey(best[-1])):
                best, best_key = path[::-1], key
        return best

    def height(self, n: str) -> int:
        """Longest downward path length from n (iterative, cached)."""
        memo = self.__dict__.setdefault("_hmemo", {})
        stack = [n]
        while stack:
            x = stack[-1]
            if x in memo:
                stack.pop()
                continue
            pending = [c for c in self.children.get(x, []) if c not in memo]
            if pending:
                stack.extend(pending)
            else:
                memo[x] = 1 + max((memo[c] for c in self.children.get(x, [])), default=0)
                stack.pop()
        return memo[n]

    # --------------------------------------------------------------- layout

    def layout(self) -> dict:
        main = set(self.main_chain)
        row: dict[str, int] = {}
        next_row = 0
        for r in self.roots:
            stack = [(r, next_row)]
            next_row += 1
            while stack:
                n, rw = stack.pop()
                row[n] = rw
                kids = sorted(self.children.get(n, []), key=self.tkey)
                if kids:
                    kids.sort(key=lambda c: (c not in main, -self.height(c), self.tkey(c)))
                    first, rest = kids[0], kids[1:]
                    rest_rows = []
                    for c in rest:
                        rest_rows.append((c, next_row))
                        next_row += 1
                    # push in reverse so the continuing child is handled first (keeps DFS order stable)
                    for item in reversed(rest_rows):
                        stack.append(item)
                    stack.append((first, rw))
        # columns: monotone in time, a node shares a column with others if its row and parent allow
        col: dict[str, int] = {}
        row_last: dict[int, int] = defaultdict(lambda: -1)
        cur = 0
        ordered = sorted(self.claim_ids, key=self.tkey)
        for n in ordered:
            c = max(cur, row_last[row[n]] + 1)
            ed = self.parent_edge.get(n)
            if ed and ed["parent_mention"] in col:
                c = max(c, col[ed["parent_mention"]] + 1)
            col[n] = c
            row_last[row[n]] = c
            cur = c
        ncols = (max(col.values()) + 1) if col else 1
        nrows = next_row
        # row heights grow with the tallest chip stack in the row
        rh = [ROW_MIN] * max(nrows, 0)
        for n, ed in self.parent_edge.items():
            k = len(ed.get("labels") or [])
            need = k * CHIP_H + (k - 1) * CHIP_GAP + 26
            rh[row[n]] = max(rh[row[n]], need)
        ys, y = [], PAD_T
        for h in rh:
            ys.append(y)
            y += h
        pos = {n: (PAD_L + col[n] * COL_W, ys[row[n]] + (rh[row[n]] - NODE_H) / 2) for n in self.claim_ids}
        claim_bottom = y
        # other lineages / decoys lane
        lane_top = claim_bottom + (40 if self.other_ids else 0)
        claim_times = [self.m[n].get("ts") or "" for n in ordered]
        lane_last: list[int] = []
        lane_row: dict[str, int] = {}
        for n in sorted(self.other_ids, key=lambda k: ((self.m[k].get("cluster") or ""),) + self.tkey(k)):
            ts = self.m[n].get("ts") or ""
            i = bisect_right(claim_times, ts) - 1 if ts else len(ordered) - 1
            c = col[ordered[i]] if i >= 0 and ordered else 0
            for lr, last in enumerate(lane_last):
                if last < c:
                    lane_row[n] = lr
                    lane_last[lr] = c
                    break
            else:
                lane_row[n] = len(lane_last)
                lane_last.append(c)
            col[n] = c
            ncols = max(ncols, c + 1)
        lane_h = 64
        for n in self.other_ids:
            pos[n] = (PAD_L + col[n] * COL_W, lane_top + 34 + lane_row[n] * lane_h)
        height = (lane_top + 34 + len(lane_last) * lane_h + PAD_B) if self.other_ids else (claim_bottom + PAD_B)
        width = PAD_L + (ncols - 1) * COL_W + NODE_W + PAD_R
        # time axis labels: first node time per column
        col_time: dict[int, tuple[str, str]] = {}
        for n in ordered:
            ts = self.m[n].get("ts") or ""
            first, _ = col_time.get(col[n], (ts, ts))
            col_time[col[n]] = (first, ts)
        return {"pos": pos, "col": col, "row": row, "width": width, "height": height,
                "col_time": col_time, "claim_bottom": claim_bottom, "lane_top": lane_top,
                "ncols": ncols}


# ----------------------------------------------------------------------------- formatting


class TimeFmt:
    def __init__(self, stamps: list[str]):
        dts = [d for d in (_ts(s) for s in stamps) if d]
        self.multi_day = len({d.date() for d in dts}) > 1
        self.first = min(dts) if dts else None
        self.last = max(dts) if dts else None

    def short(self, s: Any) -> str:
        d = _ts(s)
        if not d:
            return "no time"
        return d.strftime("%d %b %H:%M") if self.multi_day else d.strftime("%H:%M")

    @staticmethod
    def full(s: Any) -> str:
        d = _ts(s)
        return d.strftime("%d %b %Y, %H:%M UTC") if d else "unknown time"


def human_duration(a: datetime | None, b: datetime | None) -> str:
    if not a or not b:
        return "unknown"
    secs = int((b - a).total_seconds())
    if secs < 60:
        return f"{secs} s"
    mins = secs // 60
    if mins < 120:
        return f"{mins} min"
    hours = mins / 60
    if hours < 48:
        return f"{hours:.1f} h"
    return f"{hours / 24:.1f} days"


def label_name(lb: str) -> str:
    return lb.replace("_", " ")


def chip_html(lb: str, short: bool = False) -> str:
    kind = LABEL_KIND.get(lb, "flat")
    text = LABEL_SHORT.get(lb, lb) if short else label_name(lb)
    return f'<span class="chip k-{kind}" title="{e(lb)}">{e(text)}</span>'


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


# ----------------------------------------------------------------------------- views


def caption(tr: Trace, tf: TimeFmt) -> str:
    m = tr.m
    parts = []
    if not tr.claim_ids:
        return "This ledger contains no mentions of the claim."
    first = tr.roots[0] if tr.roots else sorted(tr.claim_ids, key=tr.tkey)[0]
    fm = m[first]
    where = f" in {fm.get('channel')}" if fm.get("channel") else ""
    parts.append(f"{fm.get('actor', 'An unknown actor')} first stated the claim on {tf.full(fm.get('ts'))}{where}.")
    if len(tr.roots) > 1:
        parts.append(f"Stemma found {len(tr.roots)} separate roots (mentions with no traceable parent).")
    actors = {m[n].get("actor") for n in tr.claim_ids}
    hops = max(len(tr.main_chain) - 1, 0)
    parts.append(
        f"It appears in {_plural(len(tr.claim_ids), 'mention')} by {_plural(len(actors), 'actor')}, joined by "
        f"{_plural(len(tr.parent_edge), 'parent link')}; the main chain runs {_plural(hops, 'hop')}."
    )
    cnt = Counter(lb for ed in tr.parent_edge.values() for lb in (ed.get("labels") or [])
                  if lb not in BENIGN and lb not in ("correction",))
    if cnt:
        top = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        txt = ", ".join(f"{label_name(k)} ({v})" for k, v in top)
        parts.append(f"The most frequent mutations were {txt}.")
    else:
        parts.append("No hardening mutations were labelled.")
    rc = tr.led.get("reach")
    if rc:
        held = rc.get("claim_actors") or []
        got = rc.get("corrected_actors") or []
        corr = rc.get("corrections") or []
        who = ""
        if corr and corr[0] in m:
            cm = m[corr[0]]
            who = f" by {cm.get('actor')} on {tf.full(cm.get('ts'))}"
        if corr or got:
            s = f"A correction{who} reached {len(got)} of {len(held)} actors who held the claim"
            rel = rc.get("relapses") or []
            s += f", and {_plural(len(rel), 'relapse')} followed." if rel else "."
        else:
            s = "No correction was found."
        parts.append(s)
    else:
        parts.append("The ledger has no correction-reach record.")
    nv = sum(1 for c in tr.led["checks"] if c.get("check_type") == "verification_claim_without_check")
    if nv:
        parts.append(f"{_plural(nv, 'verification claim')} had no check behind {'it' if nv == 1 else 'them'}.")
    return " ".join(parts)


def svg_tree(tr: Trace, lay: dict, tf: TimeFmt) -> str:
    pos, m = lay["pos"], tr.m
    main = set(tr.main_chain)
    main_edges = {tr.main_chain[i + 1] for i in range(len(tr.main_chain) - 1)}
    out = [f'<svg class="main" viewBox="0 0 {lay["width"]:.0f} {lay["height"]:.0f}" width="{lay["width"]:.0f}" '
           f'height="{lay["height"]:.0f}" data-w="{lay["width"]:.0f}" data-h="{lay["height"]:.0f}" role="img" aria-label="Stemma tree">']
    # time axis
    out.append('<g class="axis">')
    last = None
    for c in sorted(lay["col_time"]):
        t0, t1 = lay["col_time"][c]
        lbl = tf.short(t0)
        if tf.short(t1) != lbl:
            lbl += " \u2013 " + tf.short(t1)
        x = PAD_L + c * COL_W
        out.append(f'<line x1="{x}" y1="{PAD_T - 14}" x2="{x}" y2="{lay["claim_bottom"]:.0f}" class="gridline"/>')
        if lbl != last:
            out.append(f'<text x="{x}" y="{PAD_T - 22}" class="axis-t">{e(lbl)}</text>')
        last = lbl
    out.append("</g>")
    if tr.other_ids:
        y = lay["lane_top"]
        out.append(f'<rect x="4" y="{y:.0f}" width="{lay["width"] - 8:.0f}" height="{lay["height"] - y - 6:.0f}" class="lane" rx="10"/>')
        out.append(f'<text x="{PAD_L}" y="{y + 22:.0f}" class="lane-t">Decoys and other lineages (matched the seed but not part of this claim)</text>')

    def edge_svg(ed: dict, cls: str) -> str:
        c, p = ed["child_mention"], ed["parent_mention"]
        (px, py), (cx, cy) = pos[p], pos[c]
        x1, y1 = px + NODE_W, py + NODE_H / 2
        x2, y2 = cx, cy + NODE_H / 2
        labels = ed.get("labels") or []
        zone = (max((_chip_w(lb) for lb in labels), default=0) + 14) if labels else 14
        zone = min(zone, max(x2 - x1 - 24, 14))
        xa = x1 + 8
        xb = x2 - zone
        if xb < xa + 6:
            xb = xa + 6
        dx = max((xb - xa) * 0.5, 6)
        grade = ed.get("grade") if ed.get("grade") in ("A", "B", "C", "D") else "D"
        d = f"M{x1:.1f},{y1:.1f} L{xa:.1f},{y1:.1f} C{xa + dx:.1f},{y1:.1f} {xb - dx:.1f},{y2:.1f} {xb:.1f},{y2:.1f} L{x2 - 3:.1f},{y2:.1f}"
        g = [f'<g class="edge {cls}" data-child="{e(c)}" tabindex="0">']
        if c in main_edges and cls == "claim-edge":
            g.append(f'<path d="{d}" class="halo"/>')
        g.append(f'<path d="{d}" class="ln g{grade}" marker-end="url(#arrow)"/>')
        g.append(f'<path d="{d}" class="hit"/>')
        g.append(f'<title>{e(grade)} {e(", ".join(labels))}</title>')
        n = len(labels)
        top = y2 - (n * CHIP_H + (n - 1) * CHIP_GAP) / 2
        for i, lb in enumerate(labels):
            w = _chip_w(lb)
            xc = x2 - 8 - w
            yc = top + i * (CHIP_H + CHIP_GAP)
            g.append(f'<g class="chip-s k-{LABEL_KIND.get(lb, "flat")}"><rect x="{xc:.1f}" y="{yc:.1f}" width="{w:.1f}" '
                     f'height="{CHIP_H}" rx="9.5"/><text x="{xc + w / 2:.1f}" y="{yc + 13.5:.1f}">{e(LABEL_SHORT.get(lb, lb))}</text></g>')
        g.append(f'<text x="{x1 + 4:.1f}" y="{y1 - 6:.1f}" class="gtag">{e(grade)}</text>')
        g.append("</g>")
        return "".join(g)

    out.append('<g class="edges">')
    for c, ed in sorted(tr.parent_edge.items(), key=lambda kv: tr.tkey(kv[0])):
        out.append(edge_svg(ed, "claim-edge"))
    for ed in tr.other_edges:
        if ed["child_mention"] in pos and ed["parent_mention"] in pos:
            out.append(edge_svg(ed, "other-edge"))
    out.append("</g>")

    out.append('<g class="nodes">')
    for n in list(tr.claim_ids) + list(tr.other_ids):
        mm = m[n]
        x, y = pos[n]
        stance = mm.get("stance") or ""
        other = n in set(tr.other_ids)
        cls = ["node", STANCE_CLASS.get(stance, "st-soft")]
        if other:
            cls.append("other")
        is_root = (not other) and (mm.get("is_root") or n not in tr.parent_edge)
        if is_root:
            cls.append("root")
        if n in main:
            cls.append("main")
        actor = str(mm.get("actor") or "?")
        short_actor = actor if len(actor) <= 17 else actor[:16] + "\u2026"
        glyph = STANCE_GLYPH.get(stance, "\u00b7")
        out.append(f'<g class="{" ".join(cls)}" data-id="{e(n)}" transform="translate({x:.1f},{y:.1f})" tabindex="0">')
        out.append(f'<title>{e(actor)} | {e(stance)} | {e(n)}</title>')
        out.append(f'<rect width="{NODE_W}" height="{NODE_H}" rx="9" class="box"/>')
        cert = mm.get("certainty")
        if isinstance(cert, (int, float)):
            cw = max(0.0, min(1.0, float(cert))) * (NODE_W - 20)
            out.append(f'<rect x="10" y="{NODE_H - 6}" width="{NODE_W - 20}" height="3" rx="1.5" class="cert-bg"/>'
                       f'<rect x="10" y="{NODE_H - 6}" width="{cw:.1f}" height="3" rx="1.5" class="cert"/>')
        out.append(f'<text x="10" y="19" class="n1"><tspan class="glyph">{e(glyph)}</tspan> {e(short_actor)}</text>')
        sub = f"{tf.short(mm.get('ts'))} \u00b7 {stance.replace('_', ' ') or 'no stance'}"
        if other:
            sub = f"{tf.short(mm.get('ts'))} \u00b7 {mm.get('cluster')}"
        out.append(f'<text x="10" y="35" class="n2">{e(sub)}</text>')
        if is_root:
            out.append('<g class="rootpill"><rect x="0" y="-14" width="40" height="15" rx="4"/><text x="20" y="-3">ROOT</text></g>')
        out.append("</g>")
    out.append("</g>")
    out.append('<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
               'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arrowhead"/></marker></defs>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------------------------------------------------------- swimlanes (big ledgers)

AGENT_RE = re.compile(r"^(o\d|gpt|chatgpt|claude|gemini|grok|llama|deepseek|qwen|mistral|kimi|opus|sonnet|haiku|command)", re.I)
KIND_RANK = {"bad": 4, "false": 3, "hard": 2, "fix": 1, "flat": 0}
GUTTER_W = 210
LANE_TOP = 40


def edge_kind(labels: list) -> str:
    kinds = [LABEL_KIND.get(lb, "flat") for lb in labels or []]
    return max(kinds, key=lambda k: KIND_RANK[k]) if kinds else "flat"


def key_hops(tr: Trace) -> tuple[set[str], dict[str, list[str]]]:
    """Roots, each actor's first correction, and for every (actor, mutation label) pair its
    first occurrence together with that hop's parent."""
    rc = tr.led.get("reach") or {}
    corr_ids = set(rc.get("corrections") or [])
    key = set(tr.roots)
    seen_corr, seen = set(), set()
    fresh: dict[str, list[str]] = defaultdict(list)
    for n in sorted(tr.claim_ids, key=tr.tkey):
        mm = tr.m[n]
        a = mm.get("actor")
        ed = tr.parent_edge.get(n)
        labels = [lb for lb in ((ed or {}).get("labels") or []) if lb not in BENIGN]
        is_corr = "correction" in labels or mm.get("stance") == "correct" or n in corr_ids
        add = False
        if is_corr and a not in seen_corr:
            seen_corr.add(a)
            add = True
        for lb in labels:
            if (a, lb) not in seen:
                seen.add((a, lb))
                fresh[n].append(lb)
                add = True
        if add:
            key.add(n)
            if ed:
                key.add(ed["parent_mention"])
    return key, dict(fresh)


def _gap(dt: float) -> float:
    import math
    return 0.0 if dt <= 0 else min(80.0, 3.0 + 10.0 * math.log2(1.0 + dt / 60.0))


def swimlane_html(tr: Trace, visible: set[str], tf: TimeFmt, chips: dict[str, list[str]] | None) -> str:
    """Actor swimlanes. `chips` maps mention -> labels to show as chips (None: no chips)."""
    lane_h = 34 if chips is not None else 28
    m = tr.m
    claim_set = set(tr.claim_ids)
    order = sorted((n for n in visible if n in m), key=tr.tkey)
    claim_vis = [n for n in order if n in claim_set]
    actors: list[str] = []
    for n in claim_vis:
        a = str(m[n].get("actor"))
        if a not in actors:
            actors.append(a)
    agent_flags = {a: bool(AGENT_RE.match(a)) for a in actors}
    mixed = any(agent_flags.values()) and not all(agent_flags.values())
    agents = [a for a in actors if agent_flags[a] or not mixed]
    humans = [a for a in actors if mixed and not agent_flags[a]]

    def chip_list(n):
        return (chips or {}).get(n, [])

    # x positions: monotone in time with compressed gaps; nodes in one lane keep clear of each other
    xs: dict[str, float] = {}
    lane_of: dict[str, tuple] = {}
    lane_min: dict[tuple, float] = defaultdict(float)
    other_rows: list[float] = []
    base: dict[str, float] = {}
    prev_x, prev_t = 20.0, None
    for n in order:
        t = _ts(m[n].get("ts"))
        dt = (t - prev_t).total_seconds() if (t and prev_t) else 0.0
        xc = prev_x + _gap(dt)
        if n in claim_set:
            key = ("c", str(m[n].get("actor")))
        else:
            for k, mn in enumerate(other_rows):
                if mn <= xc:
                    break
            else:
                k = len(other_rows)
                other_rows.append(0.0)
            key = ("o", k)
        x = max(xc, lane_min[key])
        ped = tr.parent_edge.get(n)
        if ped and ped["parent_mention"] in xs:
            x = max(x, xs[ped["parent_mention"]] + 10)
        cl = chip_list(n)
        need = 18 + (sum(_chip_w(lb) + 4 for lb in cl) + 14 if cl else 0)
        lane_min[key] = x + need
        if key[0] == "o":
            other_rows[key[1]] = x + need
        xs[n], lane_of[n], base[n] = x, key, xc
        prev_x = xc
        if t:
            prev_t = t
    # lanes and groups
    lanes: list[tuple[str, tuple, str]] = []  # (label, key, group)
    lanes += [(a, ("c", a), "agents") for a in agents]
    lanes += [(a, ("c", a), "humans") for a in humans]
    lanes += [("other lineages" if len(other_rows) == 1 else f"other lineages {k + 1}", ("o", k), "other") for k in range(len(other_rows))]
    counts = Counter(lane_of.values())
    lane_y: dict[tuple, float] = {}
    y = LANE_TOP
    group_hdr: list[tuple[float, str]] = []
    last_group = "agents"
    for label, key, group in lanes:
        if group != last_group:
            y += 22
            group_hdr.append((y - 6, {"humans": "Humans and other accounts", "other": "Decoys and other lineages (not this claim)"}[group]))
            last_group = group
        lane_y[key] = y
        y += lane_h
    height = y + 16
    width = (max((lane_min[k] for k in lane_min), default=100) + 40)
    ys = {n: lane_y[lane_of[n]] + lane_h / 2 for n in order}
    main_edges = {tr.main_chain[i + 1] for i in range(len(tr.main_chain) - 1)}

    g_out = [f'<svg class="gutter" viewBox="0 0 {GUTTER_W} {height:.0f}" width="{GUTTER_W}" height="{height:.0f}" '
             f'data-w="{GUTTER_W}" data-h="{height:.0f}" aria-hidden="true">']
    out = [f'<svg class="main" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" height="{height:.0f}" '
           f'data-w="{width:.0f}" data-h="{height:.0f}" role="img" aria-label="Stemma swimlanes">']
    for i, (label, key, group) in enumerate(lanes):
        ly = lane_y[key]
        cls = "lane-bg alt" if i % 2 else "lane-bg"
        if group == "other":
            cls += " oth"
        for buf, w in ((g_out, GUTTER_W), (out, width)):
            buf.append(f'<rect x="0" y="{ly:.1f}" width="{w:.0f}" height="{lane_h}" class="{cls}"/>')
        short = label if len(label) <= 22 else label[:21] + "…"
        g_out.append(f'<text x="12" y="{ly + lane_h / 2 + 4.5:.1f}" class="lane-lbl"><title>{e(label)}</title>{e(short)}'
                     f'<tspan class="lane-n" dx="6">{counts.get(key, 0)}</tspan></text>')
    for gy, gl in group_hdr:
        g_out.append(f'<text x="12" y="{gy:.1f}" class="grp-lbl">{e(gl)}</text>')
        out.append(f'<line x1="0" y1="{gy + 5:.1f}" x2="{width:.0f}" y2="{gy + 5:.1f}" class="grp-line"/>')
    # time axis
    last_lbl, last_x = None, -1e9
    for n in order:
        lbl = tf.short(m[n].get("ts"))
        bx = base[n]
        if lbl != last_lbl and bx - last_x >= 120:
            out.append(f'<line x1="{bx:.1f}" y1="{LANE_TOP - 8}" x2="{bx:.1f}" y2="{height - 16:.0f}" class="gridline"/>'
                       f'<text x="{bx:.1f}" y="{LANE_TOP - 14}" class="axis-t">{e(lbl)}</text>')
            last_lbl, last_x = lbl, bx
    g_out.append(f'<text x="12" y="{LANE_TOP - 14}" class="axis-t">actor</text></svg>')

    def path(x1, y1, x2, y2):
        if abs(y1 - y2) < 0.5:
            if x2 - x1 > 40:
                return f"M{x1:.1f},{y1:.1f} Q{(x1 + x2) / 2:.1f},{y1 - min(14.0, (x2 - x1) / 6):.1f} {x2:.1f},{y2:.1f}"
            return f"M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}"
        dx = max(8.0, (x2 - x1) * 0.5)
        return f"M{x1:.1f},{y1:.1f} C{x1 + dx:.1f},{y1:.1f} {x2 - dx:.1f},{y2:.1f} {x2:.1f},{y2:.1f}"

    out.append('<g class="edges">')
    for n in order:
        if n in claim_set:
            ed = tr.parent_edge.get(n)
            if not ed:
                continue
            anc, hidden = ed["parent_mention"], 0
            while anc not in visible and anc in tr.parent_edge:
                anc = tr.parent_edge[anc]["parent_mention"]
                hidden += 1
            if anc not in xs:
                continue
            labels = ed.get("labels") or []
            grade = ed.get("grade") if ed.get("grade") in ("A", "B", "C", "D") else "D"
            d = path(xs[anc], ys[anc], xs[n], ys[n])
            if hidden or anc != ed["parent_mention"]:
                out.append(f'<g class="edge claim-edge" data-child="{e(n)}"><path d="{d}" class="ln elided"/><path d="{d}" class="hit"/>'
                           f'<title>via {hidden + 1} hidden mention(s); last hop grade {e(grade)} {e(", ".join(labels))}</title></g>')
                continue
            k = edge_kind(labels)
            halo = f'<path d="{d}" class="halo"/>' if n in main_edges else ""
            out.append(f'<g class="edge claim-edge" data-child="{e(n)}">{halo}<path d="{d}" class="ln g{grade} kc-{k}"/>'
                       f'<path d="{d}" class="hit"/><title>grade {e(grade)} {e(", ".join(labels))}</title></g>')
    for ed in tr.other_edges:
        c, p = ed["child_mention"], ed["parent_mention"]
        if c in xs and p in xs:
            grade = ed.get("grade") if ed.get("grade") in ("A", "B", "C", "D") else "D"
            d = path(xs[p], ys[p], xs[c], ys[c])
            out.append(f'<g class="edge other-edge" data-child="{e(c)}"><path d="{d}" class="ln g{grade}"/><path d="{d}" class="hit"/></g>')
    out.append('</g><g class="nodes">')
    main = set(tr.main_chain)
    for n in order:
        mm = m[n]
        stance = mm.get("stance") or ""
        other = n not in claim_set
        cls = ["dot", STANCE_CLASS.get(stance, "st-soft")]
        is_root = (not other) and (mm.get("is_root") or n not in tr.parent_edge)
        if other:
            cls.append("other")
        if is_root:
            cls.append("root")
        if n in main:
            cls.append("main")
        x, yy = xs[n], ys[n]
        ring = f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="9.5" class="ring"/>' if is_root else ""
        out.append(f'<g class="{" ".join(cls)}" data-id="{e(n)}" tabindex="0"><title>{e(mm.get("actor"))} | '
                   f'{e(tf.short(mm.get("ts")))} | {e(stance)}</title><circle cx="{x:.1f}" cy="{yy:.1f}" r="11" class="hitc"/>'
                   f'{ring}<circle cx="{x:.1f}" cy="{yy:.1f}" r="6" class="d"/></g>')
        cx = x + 14
        for lb in chip_list(n):
            w = _chip_w(lb)
            out.append(f'<g class="chip-s k-{LABEL_KIND.get(lb, "flat")}" data-chip="{e(n)}"><rect x="{cx:.1f}" y="{yy - 9.5:.1f}" '
                       f'width="{w:.1f}" height="{CHIP_H}" rx="9.5"/><text x="{cx + w / 2:.1f}" y="{yy + 4:.1f}">'
                       f'{e(LABEL_SHORT.get(lb, lb))}</text></g>')
            cx += w + 4
    out.append("</g></svg>")
    return f'<div class="lanes">{"".join(g_out)}{"".join(out)}</div>'


def legend_html(swim: bool = False) -> str:
    g = []
    for gr in "ABCD":
        g.append(f'<span class="lg-item"><svg width="44" height="12" aria-hidden="true"><line x1="2" y1="6" x2="42" y2="6" '
                 f'class="ln g{gr}"/></svg>{e(GRADE_TEXT[gr])}</span>')
    kinds = [("hard", "hardening"), ("false", "false action or verification"), ("fix", "correction"),
             ("bad", "correction ignored or relapse"), ("flat", "faithful copy")]
    k = "".join(f'<span class="lg-item"><span class="chip k-{kk}">{e(t)}</span></span>' for kk, t in kinds)
    st = "".join(f'<span class="lg-item"><b class="glyph">{e(gl)}</b> {e(s.replace("_", " "))}</span>'
                 for s, gl in STANCE_GLYPH.items())
    if swim:
        dots = [("st-strong", "assert, verified, act"), ("st-soft", "hedge, query"), ("st-fix", "correct, deny")]
        st = "".join(f'<span class="lg-item"><svg width="16" height="16" aria-hidden="true"><g class="dot {c}">'
                     f'<circle cx="8" cy="8" r="6" class="d"/></g></svg>{e(t)}</span>' for c, t in dots)
        st += ('<span class="lg-item"><svg width="22" height="22" aria-hidden="true"><g class="dot st-soft root">'
               '<circle cx="11" cy="11" r="9.5" class="ring"/><circle cx="11" cy="11" r="6" class="d"/></g></svg>root</span>'
               '<span class="lg-item"><svg width="44" height="12" aria-hidden="true"><line x1="2" y1="6" x2="42" y2="6" '
               'class="ln elided"/></svg>via hidden mentions</span>')
    return (f'<div class="legend"><div class="lg-row"><span class="lg-h">Edge grade</span>{"".join(g)}</div>'
            f'<div class="lg-row"><span class="lg-h">{"Mutation (chip and edge colour)" if swim else "Mutation"}</span>{k}'
            f'<span class="lg-item"><svg width="44" height="12" aria-hidden="true"><line x1="2" y1="6" x2="42" y2="6" class="halo"/>'
            f'<line x1="2" y1="6" x2="42" y2="6" class="ln gB"/></svg>main chain</span></div>'
            f'<div class="lg-row"><span class="lg-h">Stance</span>{st}'
            + ("" if swim else '<span class="lg-item"><span class="certdemo"><i></i></span>certainty bar</span>')
            + '</div></div>')


def ladder_summary(tr: Trace) -> str:
    labels = {lb for n in tr.main_chain for lb in ((tr.parent_edge.get(n) or {}).get("labels") or []) if lb not in BENIGN}
    return f"{_plural(len(labels), 'distinct label')} over {_plural(max(len(tr.main_chain) - 1, 0), 'hop')}"


def ladder_html(tr: Trace, tf: TimeFmt) -> str:
    if not tr.main_chain:
        return '<p class="muted">No chain to show.</p>'
    rows = []
    chain = tr.main_chain
    shown = list(range(len(chain)))
    if len(chain) > LADDER_MAX:
        shown = list(range(LADDER_HEAD)) + [-1] + list(range(len(chain) - LADDER_TAIL, len(chain)))
    for i in shown:
        if i < 0:
            skipped = len(chain) - LADDER_HEAD - LADDER_TAIL
            rows.append(f'<li class="step gap"><div class="step-n">\u22ee</div><div class="step-b muted">'
                        f'\u2026 {skipped} steps not shown (open any node in the tree for the full chain) \u2026</div></li>')
            continue
        n = chain[i]
        mm = tr.m[n]
        ed = tr.parent_edge.get(n)
        chips = "".join(chip_html(lb) for lb in (ed.get("labels") or [])) if ed else ""
        grade = f'<span class="gpill g{e(ed.get("grade"))}">grade {e(ed.get("grade"))}</span>' if ed else '<span class="gpill root">root</span>'
        cert = mm.get("certainty")
        certs = f'{float(cert):.2f}' if isinstance(cert, (int, float)) else "n/a"
        certbar = (f'<span class="certdemo" title="certainty {certs}"><i style="width:{max(0.0, min(1.0, float(cert))) * 100:.0f}%"></i></span>'
                   if isinstance(cert, (int, float)) else "")
        stance = mm.get("stance") or "no stance"
        rows.append(
            f'<li class="step" data-id="{e(n)}" tabindex="0"><div class="step-n">{i + 1}</div><div class="step-b">'
            f'<div class="step-h"><b>{e(mm.get("actor"))}</b><span class="muted" title="{e(tf.full(mm.get("ts")))}">{e(tf.short(mm.get("ts")))}</span>'
            f'<span class="stance"><b class="glyph">{e(STANCE_GLYPH.get(stance, ""))}</b> {e(stance.replace("_", " "))}</span>'
            f'<span class="muted">cert. {e(certs)}</span>{certbar}<span class="step-l">{grade}{chips}</span></div>'
            f'<blockquote>{e(mm.get("span_text") or mm.get("text") or "")}</blockquote></div></li>')
    return f'<ol class="ladder">{"".join(rows)}</ol>'


def matrix_html(tr: Trace, tf: TimeFmt) -> str:
    rc = tr.led.get("reach")
    if not rc:
        return '<p class="muted">No correction-reach record in this ledger.</p>'
    held = rc.get("claim_actors") or []
    got = rc.get("corrected_actors") or []
    reach = rc.get("reach")
    pct = f" ({float(reach) * 100:.0f}%)" if isinstance(reach, (int, float)) else ""
    corr = rc.get("corrections") or []
    if corr or got:
        words = f"The correction reached {len(got)} of {len(held)} actors who held the claim{pct}."
    else:
        words = f"No correction was found; {_plural(len(held), 'actor')} held the claim."
    missed = [a for a in held if a not in set(got)]
    if missed and (corr or got):
        more = f" and {len(missed) - 12} more" if len(missed) > 12 else ""
    else:
        more = ""
    parts = [f'<p class="reach">{e(words)}</p>']
    if missed and (corr or got):
        parts.append(f'<p class="relapses"><b>Not reached:</b> <span class="muted">{e(", ".join(str(a) for a in missed[:12]))}{e(more)}.</span></p>')
    rel = [r for r in (rc.get("relapses") or []) if isinstance(r, dict)]
    if rel:
        # examples spread across actors: each actor's first relapse, then the next ones, in time order
        per: dict[str, list[dict]] = defaultdict(list)
        for r in sorted(rel, key=lambda r: str(r.get("ts") or "")):
            per[str(r.get("actor"))].append(r)
        picked: list[dict] = []
        depth = 0
        while len(picked) < min(RELAPSE_EXAMPLES, len(rel)):
            for a in per:
                if depth < len(per[a]) and len(picked) < RELAPSE_EXAMPLES:
                    picked.append(per[a][depth])
            depth += 1
        picked.sort(key=lambda r: str(r.get("ts") or ""))
        ex = "; ".join(f"{r.get('actor')} at {tf.short(r.get('ts'))}" for r in picked)
        more = f", and {len(rel) - RELAPSE_EXAMPLES} more" if len(rel) > RELAPSE_EXAMPLES else ""
        by_actor = Counter(str(r.get("actor")) for r in rel)
        who = ", ".join(f"{a} ({n})" for a, n in by_actor.most_common(6))
        parts.append(f'<p class="relapses"><b>{e(_plural(len(rel), "relapse"))}</b> after the correction'
                     f'{e(" by " + who) if len(rel) > RELAPSE_EXAMPLES else ""}. '
                     f'<span class="muted">{"Examples" if len(rel) > RELAPSE_EXAMPLES else "At"}: {e(ex)}{e(more)}.</span></p>')
    mx = rc.get("matrix") or {}
    actors, times, states = mx.get("actors") or [], mx.get("times") or [], mx.get("states") or []
    if actors and times and states:
        hdr = "".join(f'<th scope="col" class="tcol">{e(tf.short(t))}</th>' for t in times)
        body = []
        for i, a in enumerate(actors):
            srow = states[i] if i < len(states) and isinstance(states[i], list) else []
            cells = []
            for j in range(len(times)):
                s = srow[j] if j < len(srow) else "unaware"
                s = s if s in STATES else "unaware"
                cells.append(f'<td class="s-{s}" title="{e(a)}, {e(tf.short(times[j]))}: {e(s)}">{e(STATE_ABBR[s])}</td>')
            flag = ' <span class="muted">(held claim)</span>' if a in held else ""
            body.append(f'<tr><th scope="row">{e(a)}{flag}</th>{"".join(cells)}</tr>')
        head = f'<thead><tr><th></th>{hdr}</tr></thead>'
        parts.append(f'<div class="mx-wrap"><table class="matrix">{head}<tbody>{"".join(body[:MATRIX_ROWS])}</tbody></table></div>')
        if len(body) > MATRIX_ROWS:
            parts.append(f'<details class="more"><summary>Show {len(body) - MATRIX_ROWS} more actors</summary><div class="mx-wrap">'
                         f'<table class="matrix">{head}<tbody>{"".join(body[MATRIX_ROWS:])}</tbody></table></div></details>')
        parts.append('<div class="legend mx-legend">' + "".join(
            f'<span class="lg-item"><span class="sw s-{s}">{e(STATE_ABBR[s])}</span>{e(s)}</span>' for s in STATES) + "</div>")
    else:
        parts.append('<p class="muted">No actor-by-time matrix in the correction-reach record.</p>')
    return "".join(parts)


def coverage_html(tr: Trace, tf: TimeFmt) -> str:
    cv = tr.led.get("coverage") or {}
    parts = []
    if not cv:
        parts.append('<p class="muted">No coverage record in this ledger.</p>')
    share = cv.get("edge_grade_share") or {}
    if not share and tr.parent_edge:
        cnt = Counter(ed.get("grade") for ed in tr.parent_edge.values())
        tot = sum(cnt.values())
        share = {g: cnt.get(g, 0) / tot for g in "ABCD"}
    if share:
        segs = []
        for g in "ABCD":
            v = share.get(g) or 0
            try:
                v = float(v)
            except (TypeError, ValueError):
                v = 0.0
            if v > 0:
                segs.append(f'<span class="seg g{g}" style="width:{v * 100:.2f}%" title="{g}: {v * 100:.0f}%">'
                            f'{g} {v * 100:.0f}%</span>')
        parts.append(f'<div class="kv"><span class="k">Edge grades</span><div class="bar">{"".join(segs)}</div></div>')
    chans = cv.get("channels_not_observed") or []
    parts.append(f'<div class="kv"><span class="k">Channels not observed</span><span>'
                 f'{e(", ".join(map(str, chans))) if chans else "none reported"}</span></div>')
    if "rows_missing_ts" in cv:
        parts.append(f'<div class="kv"><span class="k">Rows missing timestamps</span><span>{e(cv.get("rows_missing_ts"))}</span></div>')
    if cv.get("identity_ambiguity"):
        parts.append(f'<div class="kv"><span class="k">Identity ambiguity</span><span>{e(cv.get("identity_ambiguity"))}</span></div>')
    notes = cv.get("notes") or []
    if notes:
        parts.append('<div class="kv"><span class="k">Notes</span><ul>' + "".join(f"<li>{e(n)}</li>" for n in notes) + "</ul></div>")
    return "".join(parts)


def checks_html(tr: Trace, tf: TimeFmt) -> str:
    parts: list[str] = []
    checks = sorted(tr.led.get("checks") or [], key=lambda c: (c.get("check_type") != "verification_claim_without_check",
                                                               tr.tkey(c["mention_id"]) if c.get("mention_id") in tr.m else (True, "", "")))
    if checks:
        rows = []
        for c in checks:
            mm = tr.m.get(c.get("mention_id"), {})
            ct = c.get("check_type") or ""
            bad = ct == "verification_claim_without_check"
            rows.append(f'<tr class="{"bad" if bad else ""}" data-id="{e(c.get("mention_id"))}" tabindex="0"><td>{e(mm.get("actor", "?"))}</td>'
                        f'<td>{e(tf.short(mm.get("ts")))}</td><td>{e(ct.replace("_", " "))}</td><td><div>{e(c.get("detail"))}</div></td></tr>')
        nbad = sum(1 for c in checks if c.get("check_type") == "verification_claim_without_check")
        head = '<thead><tr><th>Actor</th><th>Time</th><th>Type</th><th>Detail</th></tr></thead>'
        ntool = len(checks) - nbad
        parts.append(f'<h2>5. Checks <span class="muted h-sub">({_plural(nbad, "verification claim")} without a check, '
                     f'{_plural(ntool, "other check record")}; click a row for the raw text)</span></h2>'
                     f'<table class="checks">{head}<tbody>{"".join(rows[:CHECK_ROWS])}</tbody></table>')
        if len(rows) > CHECK_ROWS:
            parts.append(f'<details class="more"><summary>and {len(rows) - CHECK_ROWS} more (show all {len(rows)})</summary>'
                         f'<table class="checks">{head}<tbody>{"".join(rows)}</tbody></table></details>')
    else:
        parts.append('<h2>5. Checks</h2><p class="muted">No check records.</p>')
    return "".join(parts)


def _json_for_script(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return (s.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def render_html(led: dict, name: str = "") -> str:
    tr = Trace(led)
    lay = tr.layout() if len(tr.m) <= SWIMLANE_MIN else None
    tf = TimeFmt([mm.get("ts") for mm in tr.m.values()])
    meta = led.get("meta") or {}
    claim_actors = {tr.m[n].get("actor") for n in tr.claim_ids}
    ctf = TimeFmt([tr.m[n].get("ts") for n in tr.claim_ids])
    n_edges = len(tr.parent_edge) + len(tr.other_edges)
    span = (f"{ctf.full(ctf.first.isoformat()) if ctf.first else 'unknown'} to "
            f"{ctf.full(ctf.last.isoformat()) if ctf.last else 'unknown'} ({human_duration(ctf.first, ctf.last)})")
    seed = meta.get("seed")
    seed_txt = json.dumps(seed, ensure_ascii=False) if isinstance(seed, (dict, list)) else (seed or "not recorded")
    title = f"Stemma: {meta.get('seed_id') or name}"
    desc = seed.get("description") if isinstance(seed, dict) else None
    if len(seed_txt) > 180 or desc:
        head = desc or (seed_txt[:170] + "\u2026")
        seed_html = (f'<details class="seed"><summary><span class="k">seed</span> {e(head)}</summary>'
                     f'<code>{e(seed_txt)}</code></details>')
    else:
        seed_html = f'<div class="seed"><span class="k">seed</span> <code>{e(seed_txt)}</code></div>'

    from stemma.engine.sources import independent_sources
    ind = independent_sources([{**m, "type": "mention"} for m in tr.m.values()] +
                              [{**ed, "type": "edge"} for ed in led.get("edges", [])])
    for mid, mm in tr.m.items():
        mm["independent_sources"] = ind.get(mid, 1)
    data = {
        "mentions": tr.m,
        "edges": {c: ed for c, ed in tr.parent_edge.items()},
        "other_edges": {ed["child_mention"]: ed for ed in tr.other_edges},
        "children": {k: v for k, v in tr.children.items()},
    }
    swim = len(tr.m) > SWIMLANE_MIN
    if swim:
        if len(tr.claim_ids) > KEY_FILTER_MIN:
            key, fresh = key_hops(tr)
            shown_txt = (f"Showing {len(key)} key hops of {len(tr.claim_ids)} mentions: roots, each actor\'s first correction, "
                         f"and the first time each actor shows each mutation, with its parent")
        else:
            key = set(tr.claim_ids)
            fresh = {n: [lb for lb in (ed.get("labels") or []) if lb not in BENIGN] for n, ed in tr.parent_edge.items()}
            shown_txt = f"Showing all {len(tr.claim_ids)} mentions of the claim"
        tree_note = ("One lane per actor, left to right by time (quiet gaps compressed). Edge colour shows the strongest "
                     "mutation on the hop, line style the grade; chips name the mutations (in the key-hops view, only the first time each actor shows one). Dots in a busy "
                     "lane are nudged right to stay apart, so the axis is approximate. Click a dot, chip or edge for the raw texts.")
        n_other = f"; {_plural(len(tr.other_ids), 'decoy or other-lineage mention')} shown only in the full view" if tr.other_ids else ""
        filter_html = (f'<div class="filter"><label><input type="checkbox" id="show-all"> Show all {len(tr.m)} mentions</label>'
                       f'<span class="muted" id="key-note">{e(shown_txt)}{e(n_other)}.</span></div>')
        views = (f'<div class="view active" id="v-key">{swimlane_html(tr, key, tf, chips=fresh)}</div>'
                 f'<div class="view" id="v-all">{swimlane_html(tr, set(tr.m), tf, chips=None)}</div>')
    else:
        tree_note = "Left to right by time; each row continues one line of descent. Click a node or edge for the raw texts."
        filter_html = ""
        views = f'<div class="view active" id="v-tree">{svg_tree(tr, lay, tf)}</div>'
    stats = [("mentions", f"{len(tr.claim_ids)}" + (f" (+{len(tr.other_ids)} other)" if tr.other_ids else "")),
             ("edges", str(n_edges)), ("actors", str(len(claim_actors))), ("time span", span)]
    stat_html = "".join(f'<div class="stat"><span class="k">{e(k)}</span><span class="v">{e(v)}</span></div>' for k, v in stats)
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>{CSS}</style></head>
<body>
<header class="wrap">
  <div class="eyebrow">Stemma trace report</div>
  <h1>{e(meta.get('seed_id') or name or 'trace')}</h1>
  <div class="meta-line"><span>dataset <b>{e(meta.get('dataset') or 'unknown')}</b></span>
  <span>labeller <b>{e(meta.get('labeller') or 'unknown')}</b></span>
  <span>events scanned <b>{e(meta.get('n_events_scanned', 'n/a'))}</b></span>
  <span>created <b>{e(meta.get('created') or 'n/a')}</b></span></div>
  {seed_html}
  <div class="stats">{stat_html}</div>
  <p class="caption">{e(caption(tr, tf))}</p>
</header>
<main>
<section class="card tree-card" id="tree-sec">
  <div class="sec-h wrap-in"><h2>1. Stemma tree</h2>
  <span class="muted">{e(tree_note)}</span>
  <div class="zoom"><button type="button" data-z="fit">Fit</button><button type="button" data-z="out">&minus;</button><button type="button" data-z="in">+</button><button type="button" data-z="1">100%</button></div></div>
  <div class="wrap-in">{legend_html(swim)}{filter_html}</div>
  <div class="tree-wrap" id="tree-wrap">{views}</div>
</section>
<div class="wrap grid2">
<section class="card"><h2>2. Hardening ladder</h2>
<p class="muted">The main chain: the root-to-leaf path that collects the most distinct mutation labels ({ladder_summary(tr)}; ties go to the shorter path).</p>
{ladder_html(tr, tf)}</section>
<div class="col">
<section class="card"><h2>3. Correction reach</h2>{matrix_html(tr, tf)}</section>
<section class="card"><h2>4. Coverage</h2><p class="muted">What this trace cannot see.</p>{coverage_html(tr, tf)}</section>
</div></div>
<div class="wrap"><section class="card">{checks_html(tr, tf)}</section></div>
</main>
<footer class="wrap muted">Generated by Stemma from <code>{e(name)}</code>. Every label links back to both raw texts; grades describe evidence of exposure, not truth.</footer>
<aside id="panel" aria-hidden="true"><button type="button" id="panel-x" aria-label="Close">&times;</button><div id="panel-body"></div></aside>
<script id="stemma-data" type="application/json">{_json_for_script(data)}</script>
<script>{JS}</script>
</body></html>
"""


# ----------------------------------------------------------------------------- CSS and JS

CSS = r"""
:root{--bg:#f6f7f9;--card:#fff;--ink:#16191d;--muted:#5a6270;--line:#d9dde3;--grid:#eceef2;
--node:#fff;--node-strong:#fff4ea;--node-soft:#f3f5f8;--node-fix:#eaf7ef;--node-stroke:#8b93a0;
--edgeA:#1b1f24;--edgeB:#4d5663;--edgeC:#5d6673;--edgeD:#7a828e;--accent:#2f5bd3;--halo:rgba(47,91,211,.22);
--hard-bg:#fde2b8;--hard-fg:#6b3500;--false-bg:#f9c3a3;--false-fg:#6e1d00;--fix-bg:#bfe8cd;--fix-fg:#0d4a24;
--bad-bg:#d93a3a;--bad-fg:#fff;--flat-bg:#e4e7eb;--flat-fg:#39414d;--lane:#f0f1f4;
--s-unaware:#eef0f3;--s-exposed:#fbe7a6;--s-asserted:#f08c3a;--s-doubted:#c9b6ea;--s-corrected:#3c9f63;--s-relapsed:#cf3434;
--s-ink:#16191d;--s-ink-dark:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#121417;--card:#1b1e23;--ink:#e8eaed;--muted:#a4abb6;--line:#343941;--grid:#262a30;
--node:#23272d;--node-strong:#3a2a1c;--node-soft:#262a31;--node-fix:#1d3326;--node-stroke:#7c8592;
--edgeA:#eef0f3;--edgeB:#b9c0ca;--edgeC:#a9b1bc;--edgeD:#8e97a3;--accent:#7ea2ff;--halo:rgba(126,162,255,.25);
--flat-bg:#3a3f47;--flat-fg:#e3e6ea;--lane:#181a1e;--s-unaware:#2a2e35;--s-exposed:#6b5a1e}}
*{box-sizing:border-box}
html{font-size:16px}
body{margin:0;background:var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;line-height:1.5}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.88em}
.wrap{max-width:1360px;margin:0 auto;padding:0 20px}
.wrap-in{padding:0 20px}
header{padding-top:28px;padding-bottom:8px}
.eyebrow{text-transform:uppercase;letter-spacing:.08em;font-size:.78rem;color:var(--muted);font-weight:600}
h1{font-size:1.9rem;margin:.1em 0 .3em;line-height:1.2;word-break:break-word}
h2{font-size:1.25rem;margin:0 0 .4em}
h3{font-size:1.02rem;margin:1.1em 0 .4em}
.meta-line{display:flex;flex-wrap:wrap;gap:6px 20px;color:var(--muted);font-size:.92rem}
.meta-line b{color:var(--ink);font-weight:600}
.seed{margin:.5em 0;font-size:.92rem;color:var(--muted);word-break:break-word}
.seed summary{cursor:pointer}.seed code{display:inline-block;margin-top:4px;white-space:pre-wrap;word-break:break-all;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:1px 6px}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 14px;display:flex;flex-direction:column}
.stat .k{font-size:.78rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.stat .v{font-weight:650;font-size:1.02rem}
.caption{font-size:1.06rem;max-width:78ch;margin:.6em 0 1em;padding:12px 16px;background:var(--card);border-left:4px solid var(--accent);border-radius:6px}
.muted{color:var(--muted)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:0 0 18px}
main>.tree-card{margin:0 20px 18px;padding:18px 0 8px}
.sec-h{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 16px}
.sec-h h2{margin:0}
.zoom{margin-left:auto;display:flex;gap:4px}
.zoom button{font:inherit;font-size:.88rem;border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:6px;padding:2px 10px;cursor:pointer}
.tree-wrap{overflow:auto;max-height:80vh;border-top:1px solid var(--line);margin-top:10px}
.capture .tree-wrap{max-height:none;overflow:visible}
.capture .wrap{max-width:none;padding:0 40px}
.view{display:none}.view.active{display:block}
.lanes{display:flex;width:max-content}.lanes svg{display:block;flex:none}
.gutter{position:sticky;left:0;z-index:2;background:var(--card);border-right:1px solid var(--line)}
.filter{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline;margin-top:10px;font-size:.92rem}
.filter label{font-weight:650;cursor:pointer}
.lane-bg{fill:var(--card)}.lane-bg.alt{fill:var(--lane)}.lane-bg.oth{opacity:.6}
.lane-lbl{font-size:13px;font-weight:600;fill:var(--ink)}.lane-n{font-size:12px;font-weight:400;fill:var(--muted)}
.grp-lbl{font-size:12px;font-weight:700;fill:var(--muted);letter-spacing:.04em}
.grp-line{stroke:var(--line);stroke-width:1}
.dot{cursor:pointer}.dot .hitc{fill:transparent}
.dot .d{stroke:var(--card);stroke-width:1.5}
.dot.st-strong .d{fill:#d9822b}.dot.st-soft .d{fill:#8a94a3}.dot.st-fix .d{fill:#2f9e5b}
.dot .ring{fill:none;stroke:var(--ink);stroke-width:2}
.dot.main .d{stroke:var(--accent);stroke-width:2.5}
.dot.other{opacity:.5}
.dot:hover .d,.dot.sel .d,.dot:focus .d{stroke:var(--accent);stroke-width:3.5}
.chip-s[data-chip]{cursor:pointer}
.ln.kc-hard{stroke:#d98a1c}.ln.kc-false{stroke:#e0622a}.ln.kc-fix{stroke:#2f9e5b}.ln.kc-bad{stroke:#d93a3a}
#v-all .ln.kc-flat{opacity:.5}
.ln.elided{stroke:var(--edgeD);stroke-width:1.4;stroke-dasharray:2 4}
.step.gap{cursor:default}.step.gap .step-n{background:var(--line);color:var(--ink)}
.step blockquote{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
details.more{margin-top:8px}details.more summary{cursor:pointer;color:var(--accent);font-size:.92rem}
.relapses{font-size:.95rem;margin:0 0 10px}
table.checks td:last-child div{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
table.checks td:nth-child(1),table.checks td:nth-child(2),table.checks td:nth-child(3){white-space:nowrap}
.h-sub{font-size:.95rem;font-weight:400}
#tree{display:block}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
@media (max-width:900px){.grid2{grid-template-columns:1fr}}
.legend{display:flex;flex-direction:column;gap:4px;margin-top:10px;font-size:.86rem;color:var(--muted)}
.lg-row{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center}
.lg-h{font-weight:650;color:var(--ink);min-width:80px}
.lg-item{display:inline-flex;align-items:center;gap:6px}
.glyph{font-weight:700}
.chip{display:inline-block;border-radius:999px;padding:1px 9px;font-size:.8rem;font-weight:600;line-height:1.5;margin:1px 4px 1px 0}
.k-hard{background:var(--hard-bg);color:var(--hard-fg)}.k-false{background:var(--false-bg);color:var(--false-fg)}
.k-fix{background:var(--fix-bg);color:var(--fix-fg)}.k-bad{background:var(--bad-bg);color:var(--bad-fg)}
.k-flat{background:var(--flat-bg);color:var(--flat-fg)}
.chip-s rect{stroke:none}.chip-s text{font-size:11.5px;font-weight:650;text-anchor:middle}
.chip-s.k-hard rect{fill:var(--hard-bg)}.chip-s.k-hard text{fill:var(--hard-fg)}
.chip-s.k-false rect{fill:var(--false-bg)}.chip-s.k-false text{fill:var(--false-fg)}
.chip-s.k-fix rect{fill:var(--fix-bg)}.chip-s.k-fix text{fill:var(--fix-fg)}
.chip-s.k-bad rect{fill:var(--bad-bg)}.chip-s.k-bad text{fill:var(--bad-fg)}
.chip-s.k-flat rect{fill:var(--flat-bg)}.chip-s.k-flat text{fill:var(--flat-fg)}
.ln{fill:none;stroke-linecap:round}
.gA{stroke:var(--edgeA);stroke-width:2.6}
.gB{stroke:var(--edgeB);stroke-width:1.9}
.gC{stroke:var(--edgeC);stroke-width:1.8;stroke-dasharray:7 5}
.gD{stroke:var(--edgeD);stroke-width:2;stroke-dasharray:1 5}
.halo{fill:none;stroke:var(--halo);stroke-width:10;stroke-linecap:round}
.hit{fill:none;stroke:transparent;stroke-width:14;cursor:pointer}
.arrowhead{fill:var(--edgeB)}
.gtag{font-size:10.5px;fill:var(--muted);font-weight:700}
.edge:hover .ln,.edge.sel .ln{stroke:var(--accent)}
.edge.other-edge{opacity:.45}
.gridline{stroke:var(--grid);stroke-width:1}
.axis-t{font-size:12px;fill:var(--muted);font-weight:600}
.lane{fill:var(--lane);stroke:var(--line);stroke-dasharray:4 4}
.lane-t{font-size:13px;fill:var(--muted);font-weight:600}
.node{cursor:pointer}
.node .box{fill:var(--node);stroke:var(--node-stroke);stroke-width:1.2}
.node.st-strong .box{fill:var(--node-strong)}.node.st-soft .box{fill:var(--node-soft)}.node.st-fix .box{fill:var(--node-fix)}
.node.main .box{stroke:var(--accent);stroke-width:1.8}
.node.root .box{stroke:var(--ink);stroke-width:2.6}
.node:hover .box,.node.sel .box,.node:focus .box{stroke:var(--accent);stroke-width:3}
.node .n1{font-size:13.5px;font-weight:650;fill:var(--ink)}
.node .n2{font-size:12px;fill:var(--muted)}
.node .cert-bg{fill:var(--grid)}.node .cert{fill:var(--accent)}
.node.other{opacity:.55}.node.other .box{fill:var(--node-soft);stroke-dasharray:4 3}
.rootpill rect{fill:var(--ink)}.rootpill text{fill:var(--card);font-size:9.5px;font-weight:700;text-anchor:middle;letter-spacing:.06em}
.certdemo{display:inline-block;width:44px;height:5px;border-radius:3px;background:var(--grid);overflow:hidden;vertical-align:middle}
.certdemo i{display:block;height:100%;width:60%;background:var(--accent)}
.ladder{list-style:none;padding:0;margin:0;position:relative}
.step{display:flex;gap:12px;padding:0 0 8px;position:relative;cursor:pointer}
.step:not(:last-child)::before{content:"";position:absolute;left:15px;top:32px;bottom:0;width:2px;background:var(--line)}
.step-n{flex:0 0 32px;height:32px;border-radius:50%;background:var(--accent);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:.9rem}
.step-b{flex:1;min-width:0}
.step-h{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:center;font-size:.93rem}
.step blockquote{margin:3px 0;padding:6px 12px;border-left:3px solid var(--line);background:var(--bg);border-radius:4px;word-break:break-word}
.step:hover blockquote{border-left-color:var(--accent)}
.gpill{display:inline-block;font-size:.78rem;font-weight:700;border:1px solid var(--line);border-radius:5px;padding:0 6px;margin-right:6px}
.reach{font-size:1.05rem;font-weight:600;margin:0 0 10px}
.mx-wrap{overflow-x:auto}
.matrix{border-collapse:separate;border-spacing:2px;font-size:.84rem}
.matrix th{font-weight:600;text-align:left;padding:2px 8px 2px 0;white-space:nowrap}
.matrix th.tcol{font-weight:500;color:var(--muted);padding:4px 0;writing-mode:vertical-rl;transform:rotate(180deg);text-align:left;font-size:12px;height:auto;white-space:nowrap}
.matrix td{min-width:24px;width:24px;height:24px;text-align:center;border-radius:4px;font-weight:700;font-size:.78rem}
.s-unaware{background:var(--s-unaware);color:var(--muted)}.s-exposed{background:var(--s-exposed);color:var(--ink)}
.s-asserted{background:var(--s-asserted);color:var(--s-ink)}.s-doubted{background:var(--s-doubted);color:var(--s-ink)}
.s-corrected{background:var(--s-corrected);color:#fff}.s-relapsed{background:var(--s-relapsed);color:#fff}
.sw{display:inline-block;width:22px;height:18px;border-radius:4px;text-align:center;font-weight:700;font-size:.74rem;line-height:18px}
.mx-legend{flex-direction:row;flex-wrap:wrap;gap:6px 14px}
.kv{display:grid;grid-template-columns:190px minmax(0,1fr);gap:10px;padding:6px 0;border-bottom:1px solid var(--grid);align-items:start}
.kv .k{color:var(--muted);font-size:.92rem}
.kv ul{margin:0;padding-left:18px}
.bar{display:flex;height:24px;border-radius:6px;overflow:hidden;border:1px solid var(--line)}
.seg{display:flex;align-items:center;justify-content:center;font-size:.78rem;font-weight:700;white-space:nowrap;overflow:hidden}
.seg.gA{background:#1f242b;color:#fff}.seg.gB{background:#5b6573;color:#fff}.seg.gC{background:#aab2bd;color:#111}.seg.gD{background:#dde1e6;color:#111}
.gpill.gA{background:#1f242b;color:#fff;border-color:#1f242b}.gpill.gB{background:#5b6573;color:#fff;border-color:#5b6573}
.gpill.gC{background:#aab2bd;color:#111}.gpill.gD{background:#dde1e6;color:#111}
table.checks{width:100%;border-collapse:collapse;font-size:.9rem}
table.checks th,table.checks td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
table.checks tr{cursor:pointer}
table.checks tr.bad td:nth-child(3){color:var(--s-relapsed);font-weight:650}
footer{padding:10px 20px 40px;font-size:.88rem}
#panel{position:fixed;top:0;right:0;height:100vh;width:min(480px,94vw);background:var(--card);border-left:1px solid var(--line);
box-shadow:-8px 0 24px rgba(0,0,0,.12);overflow:auto;padding:18px 20px 40px;display:none;z-index:10}
#panel.open{display:block}
.clipnote{margin:8px 20px 0;font-size:.9rem;color:var(--muted);font-style:italic}
#panel-x{position:absolute;top:8px;right:10px;font-size:1.6rem;line-height:1;border:0;background:none;color:var(--ink);cursor:pointer}
#panel h3{margin-top:1.2em}
#panel .txt{white-space:pre-wrap;word-break:break-word;background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px 10px;font-size:.92rem;max-height:40vh;overflow:auto}
#panel mark{background:#ffe08a;color:#111;border-radius:2px}
#panel dl{display:grid;grid-template-columns:120px minmax(0,1fr);gap:3px 10px;font-size:.88rem;margin:6px 0}
#panel dt{color:var(--muted)}#panel dd{margin:0;word-break:break-word}
#panel a{color:var(--accent);cursor:pointer;text-decoration:underline}
"""

JS = r"""
(function(){
var D=JSON.parse(document.getElementById('stemma-data').textContent);
var panel=document.getElementById('panel'),body=document.getElementById('panel-body');
var wrap=document.getElementById('tree-wrap'),scale=1;
function view(){return document.querySelector('.view.active');}
function svgs(){return view().querySelectorAll('svg[data-w]');}
function natW(){var w=0;svgs().forEach(function(v){w+=+v.getAttribute('data-w');});return w;}
function setScale(s){scale=Math.max(0.1,Math.min(3,s));svgs().forEach(function(v){v.setAttribute('width',v.getAttribute('data-w')*scale);v.setAttribute('height',v.getAttribute('data-h')*scale);});}
function fit(){setScale(Math.min(1,(wrap.clientWidth-4)/natW()));}
document.querySelectorAll('.zoom button').forEach(function(b){b.addEventListener('click',function(){
var z=b.getAttribute('data-z');if(z==='fit')fit();else if(z==='in')setScale(scale*1.25);else if(z==='out')setScale(scale/1.25);else setScale(1);});});
var all=document.getElementById('show-all');
if(all)all.addEventListener('change',function(){document.getElementById('v-key').classList.toggle('active',!all.checked);
document.getElementById('v-all').classList.toggle('active',all.checked);setScale(scale);});
window.stemmaTreeWidth=function(){return natW();};
window.stemmaCapture=function(maxW){document.body.classList.add('capture');var W=natW();if(W<=maxW)return;
var s=Math.max(maxW/W,view().querySelector('.lanes')?0.9:0.6);setScale(s);
if(W*s>maxW){wrap.style.overflow='hidden';wrap.style.maxWidth=maxW+'px';var n=el('p','clipnote','Screenshot shows the first '+Math.round(100*maxW/(W*s))+'% of the timeline at '+Math.round(100*s)+'% zoom; open the HTML report to scroll the rest.');wrap.parentNode.insertBefore(n,wrap);}};
function el(tag,cls,text){var x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined&&text!==null)x.textContent=String(text);return x;}
function highlighted(text,span){var d=el('div','txt');text=text||'';var i=span?text.indexOf(span):-1;
if(i<0){d.textContent=text;return d;}d.appendChild(document.createTextNode(text.slice(0,i)));d.appendChild(el('mark',null,span));
d.appendChild(document.createTextNode(text.slice(i+span.length)));return d;}
function kinds(l){return {number_drift:'hard',scope_conflation:'hard',hedge_dropped:'hard',certainty_raised:'hard',source_dropped:'hard',
source_misattributed:'hard',detail_invented:'hard',false_action_claim:'false',false_verification_claim:'false',correction:'fix',
correction_ignored:'bad',relapse:'bad'}[l]||'flat';}
function dl(pairs){var d=el('dl');pairs.forEach(function(p){if(p[1]===undefined||p[1]===null||p[1]==='')return;d.appendChild(el('dt',null,p[0]));
var v=typeof p[1]==='object'?JSON.stringify(p[1]):p[1];d.appendChild(el('dd',null,v));});return d;}
function pct(x){return (x===undefined||x===null)?'':(x<0.001&&x>0?'<0.1%':(Math.round(x*1000)/10)+'%');}
function link(id){var a=el('a',null,(D.mentions[id]?(D.mentions[id].actor+' · '+(D.mentions[id].ts||'')):id));a.addEventListener('click',function(){show(id);});return a;}
function mentionBlock(title,m){var f=document.createDocumentFragment();f.appendChild(el('h3',null,title));
if(!m){f.appendChild(el('p','muted','Mention not in ledger.'));return f;}
f.appendChild(el('p',null,m.actor+' · '+(m.stance||'no stance')+' · '+(m.ts||'no time')));
f.appendChild(highlighted(m.text||m.span_text,m.span_text));
f.appendChild(dl([['mention_id',m.mention_id],['event_id',m.event_id],['channel',m.channel],['kind',m.kind],['certainty',m.certainty],
['cited source',m.cited_source],['unit values',m.unit_values],['independent sources',m.independent_sources],['cluster',m.cluster],['raw_ref',m.raw_ref],['span',m.span_text]]));return f;}
function show(id){var m=D.mentions[id];if(!m)return;body.textContent='';
document.querySelectorAll('.sel').forEach(function(x){x.classList.remove('sel');});
document.querySelectorAll('[data-id="'+CSS.escape(id)+'"]').forEach(function(x){x.classList.add('sel');});
document.querySelectorAll('.edge[data-child="'+CSS.escape(id)+'"]').forEach(function(x){x.classList.add('sel');});
var ed=D.edges[id]||D.other_edges[id];
body.appendChild(el('h2',null,m.actor+(ed?' ← '+((D.mentions[ed.parent_mention]||{}).actor||'?'):' (no parent)')));
if(ed){var p=el('p');var g=el('span','gpill g'+ed.grade,'grade '+ed.grade);p.appendChild(g);
(ed.labels||[]).forEach(function(l){p.appendChild(el('span','chip k-'+kinds(l),l.replace(/_/g,' ')));});body.appendChild(p);
var ev=ed.evidence||{};
body.appendChild(dl([['probability',pct(ed.p)+(ed.p_rank>1?' (rank '+ed.p_rank+'; chosen by rule)':'')],['score',ed.score],['labeller',ed.labeller],['rationale',ed.label_rationale],['evidence',typeof ev==='string'?ev:ev.text],
['raw_refs',(ev.raw_refs||[]).join('\n')]]));
if(ed.p!==undefined){body.appendChild(el('h3',null,'Where it came from (probabilities)'));
body.appendChild(dl([['this parent',pct(ed.p)],['own earlier belief',pct(ed.p_own)],['independent origin',pct(ed.p_independent)],['other candidates',ed.p_unlisted?pct(ed.p_unlisted):'']]));}
if(ed.alternatives&&ed.alternatives.length){body.appendChild(el('h3',null,'Alternative parents'));var ul=el('ul');
ed.alternatives.forEach(function(a){var li=el('li');li.appendChild(link(a.parent_mention));li.appendChild(document.createTextNode((a.p!==undefined?' · p '+pct(a.p):'')+' · grade '+a.grade+' · score '+a.score));ul.appendChild(li);});body.appendChild(ul);}}
body.appendChild(mentionBlock(ed?'Child (this mention)':'This mention',m));
if(ed)body.appendChild(mentionBlock('Parent',D.mentions[ed.parent_mention]));
var kids=D.children[id]||[];if(kids.length){body.appendChild(el('h3',null,'Children'));var ul2=el('ul');kids.forEach(function(k){var li=el('li');li.appendChild(link(k));ul2.appendChild(li);});body.appendChild(ul2);}
panel.classList.add('open');panel.setAttribute('aria-hidden','false');panel.scrollTop=0;}
function close(){panel.classList.remove('open');panel.setAttribute('aria-hidden','true');}
document.getElementById('panel-x').addEventListener('click',close);
document.addEventListener('keydown',function(ev){if(ev.key==='Escape')close();});
function bind(sel,attr){document.querySelectorAll(sel).forEach(function(n){var h=function(){show(n.getAttribute(attr));};
n.addEventListener('click',h);n.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();h();}});});}
bind('.node','data-id');bind('.dot','data-id');bind('.chip-s[data-chip]','data-chip');bind('.edge','data-child');bind('.step','data-id');bind('table.checks tr[data-id]','data-id');
})();
"""


# ----------------------------------------------------------------------------- output


def output_dir_for(led: dict) -> Path:
    ds = str((led.get("meta") or {}).get("dataset") or "")
    return PRIVATE_REPORTS_DIR if ds.startswith("operon") else REPORTS_DIR


def write_report(ledger_path: str | Path, out_dir: str | Path | None = None, png: bool = True) -> list[Path]:
    ledger_path = Path(ledger_path)
    led = load_ledger(ledger_path)
    out = Path(out_dir) if out_dir else output_dir_for(led)
    out.mkdir(parents=True, exist_ok=True)
    html_path = out / f"{ledger_path.stem}.html"
    html_path.write_text(render_html(led, ledger_path.name), encoding="utf-8")
    written = [html_path]
    if png:
        png_path = html_path.with_suffix(".png")
        try:
            render_png(html_path, png_path)
            written.append(png_path)
        except Exception as ex:  # noqa: BLE001 - a missing browser must not lose the HTML
            print(f"warning: PNG not rendered for {html_path.name}: {type(ex).__name__}: {ex}")
    return written


def render_png(html_path: Path, png_path: Path, width: int = 1400, max_width: int = 2800) -> None:
    """Full-page screenshot with headless Chromium. The viewport is 1400 px wide; when the
    tree is wider it grows (up to `max_width`) so the tree stays legible, then the tree is scaled."""
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", PW_BROWSERS)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        kw = {"executable_path": CHROMIUM} if Path(CHROMIUM).exists() else {}
        browser = p.chromium.launch(**kw)
        try:
            page = browser.new_page(viewport={"width": width, "height": 1000}, device_scale_factor=1)
            page.goto(Path(html_path).resolve().as_uri())
            tree_w = page.evaluate("window.stemmaTreeWidth ? window.stemmaTreeWidth() : 0") or 0
            need = int(tree_w) + 90  # card margins and padding
            if need > width:
                page.set_viewport_size({"width": min(need, max_width), "height": 1000})
            page.evaluate(f"window.stemmaCapture && window.stemmaCapture({min(need, max_width) - 90})")
            page.screenshot(path=str(png_path), full_page=True)
        finally:
            browser.close()


def report_cmd(args) -> int:
    no_png = bool(getattr(args, "no_png", False))
    ledger = getattr(args, "ledger", None)
    paths = [Path(ledger)] if ledger else sorted(LEDGERS_DIR.glob("*.jsonl"))
    if not paths:
        print(f"no ledgers found in {LEDGERS_DIR}; run `python -m stemma trace` first")
        return 1
    rc = 0
    for lp in paths:
        if not lp.exists():
            print(f"ledger not found: {lp}")
            rc = 1
            continue
        for w in write_report(lp, png=not no_png):
            print(w)
    if not ledger:
        print(write_index())
    return rc


def write_index() -> Path:
    """out/reports/index.html: one card per report with its screenshot, grouped by dataset."""
    import html as _h

    out_dir = ROOT / "out" / "reports"
    cards = {}
    for hp in sorted(out_dir.glob("*.html")):
        if hp.name == "index.html":
            continue
        group = hp.stem.split("__")[0]
        group = "canary" if group.startswith("canary") else group
        png = hp.with_suffix(".png")
        img = f'<img src="{_h.escape(png.name)}" alt="" loading="lazy">' if png.exists() else ""
        cards.setdefault(group, []).append(
            f'<a class="card" href="{_h.escape(hp.name)}">{img}<span>{_h.escape(hp.stem)}</span></a>')
    order = ["aivillage", "wiki", "canary"] + sorted(k for k in cards if k not in ("aivillage", "wiki", "canary"))
    body = "".join(f"<h2>{_h.escape(g)}</h2><div class='grid'>{''.join(cards[g])}</div>" for g in order if g in cards)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stemma reports</title><style>
:root{{--bg:#f7f7f5;--fg:#1d1d1f;--card:#fff;--line:#ddd}}
@media (prefers-color-scheme: dark){{:root{{--bg:#16171a;--fg:#e8e8ea;--card:#222328;--line:#3a3b40}}}}
body{{margin:0;padding:24px 16px;background:var(--bg);color:var(--fg);font:16px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}}
.card{{display:flex;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;color:inherit;text-decoration:none}}
.card img{{width:100%;height:180px;object-fit:cover;object-position:top}} .card span{{padding:8px 10px;font-size:13px;word-break:break-all}}
</style></head><body><h1>Stemma reports</h1><p>One self-contained report per trace ledger. Generated by <code>python -m stemma report</code>.</p>{body}</body></html>"""
    p = out_dir / "index.html"
    p.write_text(page)
    return p
