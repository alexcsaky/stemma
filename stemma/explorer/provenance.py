"""Provenance check for takeaways (Q7_EXPLORER.md, section 6, check 3).

Every anchor must resolve; every number must be recomputable from the data (the trace profile, the claim row,
or the texts of the mentions the takeaway cites); every quote must appear literally in a mention of the claim.
A takeaway that fails is rewritten once or dropped, never shown unchecked.
"""
from __future__ import annotations

import re
from typing import Any

from stemma.explorer import queries as Q

ANCHOR = re.compile(r"\[((?:m|e|ev|c):[^\]\s]+)\]")
TIME = re.compile(r"(?<![\w:.])(\d{1,2}):(\d{2})(?![\w:])")
NUMBER = re.compile(r"(?<![\w.,\-])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])(\s?%| per ?cent)?")
QUOTE = re.compile(r"[\"“]([^\"“”]{3,300})[\"”]")
MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
MONTH_WORD = (r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|"
              r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b")
DAY_MONTH = re.compile(r"(?<!\d)(\d{1,2})\s+" + MONTH_WORD, re.I)
ANCHOR_LIST = re.compile(r"\[((?:m|e|ev|c):[^\]\s,;]+(?:\s*[,;]\s*(?:m|e|ev|c):[^\]\s,;]+)+)\]")


def split_anchor_lists(text: str) -> str:
    """[m:a, m:b] -> [m:a] [m:b]: models often list several anchors in one bracket."""
    return ANCHOR_LIST.sub(lambda m: " ".join(f"[{a.strip()}]" for a in re.split(r"[,;]", m.group(1))), text)
WORD_NUM = re.compile(r"(?<![\w-])(\d+)(?:st|nd|rd|th)\b")


def _norm_num(s: str) -> str:
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _collect(x: Any, out: set[str], pcts: set[str]) -> None:
    if isinstance(x, bool) or x is None:
        return
    if isinstance(x, (int, float)):
        out.add(_norm_num(repr(round(float(x), 3)) if isinstance(x, float) else str(x)))
        if isinstance(x, float):
            for nd in (0, 1, 2):
                out.add(_norm_num(f"{x:.{nd}f}"))
            if 0 <= x <= 1:
                for nd in (0, 1):
                    pcts.add(_norm_num(f"{100 * x:.{nd}f}"))
        return
    if isinstance(x, str):
        for m in NUMBER.finditer(x):
            out.add(_norm_num(m.group(1)))
        return
    if isinstance(x, dict):
        for v in x.values():
            _collect(v, out, pcts)
        return
    if isinstance(x, (list, tuple)):
        out.add(str(len(x)))
        for v in x:
            _collect(v, out, pcts)


def _fold(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    return " ".join(s.lower().split())


def check_takeaway(text: str, ws, swarm: str, lo=None, prof: dict | None = None) -> dict:
    """Returns {"ok", "problems", "anchors", "numbers", "quotes"}; `lo` is the claim's Loaded ledger (None for a
    swarm view)."""
    text = split_anchor_lists(text)
    problems: list[str] = []
    anchors = ANCHOR.findall(text)
    unresolved = [a for a in anchors if not Q.resolve(lo, a, ws, swarm)]
    for a in unresolved:
        problems.append(f"anchor [{a}] does not resolve")
    if not anchors:
        problems.append("no anchors: a takeaway must cite at least one mark")
    for b in re.findall(r"\[([^\]]{1,120})\]", ANCHOR.sub(" ", text)):
        problems.append(f"[{b[:40]}] is not an anchor (write [m:...], [e:...], [ev:...] or [c:...], one per bracket)")

    facts: set[str] = set()
    pcts: set[str] = set()
    times: set[str] = set()
    days: set[tuple[str, str]] = set()
    names: set[str] = set()
    corpus: list[str] = []
    if prof is not None:
        _collect(prof, facts, pcts)
    if lo is not None:
        _collect(lo.row or {}, facts, pcts)
        for m in lo.mentions:
            ts = m.get("ts") or ""
            if len(ts) >= 16:
                days.add((str(int(ts[8:10])), ts[5:7]))
                facts.add(ts[:4])
            names.add(str(m["actor"]))
            corpus.append(_fold(m.get("text") or ""))
            corpus.append(_fold(m.get("span_text") or ""))  # the span can lie beyond the 4,000 characters stored
        cited = []  # times must be the times of cited mentions (or of the profile's first and last mention)
        for a in anchors:
            k, _, ident = a.partition(":")
            if k == "m" and ident in lo.m:
                cited.append(lo.m[ident])
            elif k == "e" and ident in lo.edge:
                cited += [lo.m[ident], lo.m[lo.edge[ident]["parent_mention"]]]
            elif k == "ev" and ident in lo.by_event:
                cited.append(lo.m[lo.by_event[ident][0]])
        stamps = [m.get("ts") or "" for m in cited]
        if prof is not None:
            stamps += [prof["size"].get("first_ts") or "", prof["size"].get("last_ts") or ""]
        times |= {ts[11:16] for ts in stamps if len(ts) >= 16}
        cited_texts = [m.get("text") or "" for m in cited]
        for t in cited_texts:
            for m in NUMBER.finditer(t):
                facts.add(_norm_num(m.group(1)))
                if m.group(2):
                    pcts.add(_norm_num(m.group(1)))
        names.add(lo.title())
    else:
        e = ws.swarm(swarm)
        rows = list(e["claims"].values())
        _collect(Q.q_claims(ws, swarm)["rows"], facts, pcts)
        _collect(Q.q_agents(ws, swarm)["rows"], facts, pcts)
        _collect(ws.swarms(), facts, pcts)
        for r in rows:
            names |= set(r.get("agents") or [])
            names.add(str(r.get("title") or ""))
            corpus.append(_fold(str(r.get("title") or "")))
            for ts in (r.get("first_ts"), r.get("last_ts")):
                if ts and len(ts) >= 16:
                    times.add(ts[11:16])
                    days.add((str(int(ts[8:10])), ts[5:7]))
                    facts.add(ts[:4])

    body = ANCHOR.sub(" ", text)
    for nm in sorted(names, key=len, reverse=True):  # agent names carry digits (Claude Opus 4, GPT-5, A07)
        if nm and re.search(r"\d", nm):
            body = body.replace(nm, " ")
    quotes = QUOTE.findall(body)
    qres = []
    for qt in quotes:
        ok = any(_fold(qt) in c for c in corpus)
        qres.append({"quote": qt, "ok": ok})
        if not ok:
            problems.append(f"quote not found literally in the data: “{qt[:60]}”")
    body = QUOTE.sub(" ", body)
    nres = []
    for m in TIME.finditer(body):
        t = f"{int(m.group(1)):02d}:{m.group(2)}"
        ok = t in times
        nres.append({"number": m.group(0), "kind": "time", "ok": ok})
        if not ok:
            problems.append(f"time {m.group(0)} is not the time of a cited mention")
    body = TIME.sub(" ", body)
    months = {mo.lower(): f"{i + 1:02d}" for i, mo in enumerate(MONTHS.split("|"))}
    for m in DAY_MONTH.finditer(body):
        d, mo = str(int(m.group(1))), months[m.group(2)[:3].lower()]
        ok = (d, mo) in days
        nres.append({"number": m.group(0), "kind": "date", "ok": ok})
        if not ok:
            problems.append(f"date {m.group(0)} is not the date of any mention")
    body = DAY_MONTH.sub(" ", body)
    body = re.sub(r"\b\d{4}-\d{2}-\d{2}(?:T[\d:.]+Z?)?", lambda m: " " if m.group(0)[:4] in facts else m.group(0), body)
    body = WORD_NUM.sub(lambda m: " " if m.group(1) in facts else m.group(0), body)
    for m in NUMBER.finditer(body):
        n = _norm_num(m.group(1))
        is_pct = bool(m.group(2))
        ok = (n in pcts or n in facts) if is_pct else (n in facts)
        nres.append({"number": m.group(0).strip(), "kind": "percent" if is_pct else "number", "ok": ok})
        if not ok:
            problems.append(f"number {m.group(0).strip()} is not in the data")
    return {"ok": not problems, "problems": problems, "anchors": anchors, "unresolved": unresolved,
            "numbers": nres, "quotes": qres}
