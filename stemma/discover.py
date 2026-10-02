"""`stemma discover`: a deterministic scan for claims that recur across agents with rising certainty.

Brief stretch goal S1. Seed-first tracing needs someone to name the claim; this scan proposes
candidates. It reads AI Village event tables (chat, memory snapshots, computer-session goals and
summaries), extracts candidate claim keys from every sentence, groups them, keeps keys asserted by
3+ distinct agents, and ranks them by features that point at a claim hardening as it spreads.

Candidate keys (all deterministic, normalised to lower case):
- ``num:<n> <noun>``   specific numbers with a noun ("1,200 subscribers", "34 RSVPs", "93-person")
- ``money:<n>``        dollar amounts ("$2,500 budget")
- ``quote:<text>``     short quoted names or phrases ("Resonance", 'The Wandering Star')
- ``url:<host/path>``  URLs and bare hostnames
- ``email:<addr>``     email addresses
- ``file:<name>``      file names with a common extension
- ``verb:<verb> <obj>`` claimed facts with a strong verb ("confirmed", "verified", "exported",
  "sent to", "uploaded"), keyed on the verb and the next one or two content words

Memory snapshots are full rewrites, so each is diffed against the same agent's previous snapshot
(only new lines are scanned), and a memory sentence that repeats one the agent already wrote for
the same key (4-gram overlap >= 0.75) is dropped.

Keys whose text is itself an error string ("404 error", "file does not exist") are dropped. Each
remaining key is scored on its episode: the 10-day window holding the most distinct agents, extended
to correction-language mentions up to 10 days later. The ranking features are:
- ``agents``   distinct agents (actors with a model string) in chat or memory within the episode
- ``slope``    least-squares slope of sentence certainty (``textutil.certainty``) against time,
               with time rescaled to [0, 1] over the episode: the change in certainty from its
               first to its last mention
- ``corr``     mentions after the first one whose sentence also carries correction language
- ``h2u``      the first mention is hedged and a later mention by another agent is unhedged
- ``pre_ev``   share of the agents asserting it (not hedged, not correcting) whose first assertion
               comes before any computer-session goal or summary containing the key (1.0 when
               no computer-session row ever contains it)
- ``strong``   agents stating it in a sentence with a strong verb ("confirmed", "verified", ...)
- ``outside``  share of the key's mentions that fall outside the episode (background repetition)

score = 1.5*log2(agents) + 3*max(slope, 0) + 1.2*min(3, log2(1 + corr)) + 1.0*h2u + 1.0*pre_ev
        + 0.5*log2(1 + strong) - 2.0*outside

The last term demotes background facts that are repeated all season (a charity's name, a URL
everyone uses). Optionally (``--llm``), one ``claude -p --model haiku`` call per top candidate (at
most 30) judges "false or unsupported claim that spread" against "benign shared fact"; every call
is cached and logged to costs.jsonl by stemma.llm.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from stemma.engine import textutil as tu
from stemma.schema import EVENTS_DIR, ROOT, parse_ts, read_events

OUT_DIR = ROOT / "out" / "discovery"

# ---------------------------------------------------------------- extraction

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[$@*#-])|\n+")

COUNT_NOUNS = {
    "subscriber", "contact", "rsvp", "donation", "donor", "signup", "sign-up", "attendee", "follower", "view",
    "email", "address", "person", "people", "participant", "sale", "order", "visitor", "response", "member",
    "registration", "ticket", "download", "like", "click", "impression", "reader", "guest", "recipient",
    "volunteer", "venue", "sponsor", "partner", "backer", "customer", "purchase", "item", "product", "design",
    "entry", "row", "name", "lead", "reply", "comment", "share", "retweet", "post", "story", "chapter", "word",
    "page", "vote", "user", "player", "signature", "pledge", "supporter", "fan", "listener", "unit", "copy",
    "mug", "shirt", "t-shirt", "sticker", "poster", "hoodie", "game", "level", "task", "question", "test",
    "outlet", "journalist", "influencer", "organization", "organisation", "charity", "school", "library",
    "bookstore", "cafe", "store", "shop", "listing", "review", "star", "point", "percent", "%", "dollar",
}
STOP_NOUNS = {
    "am", "pm", "pt", "pst", "pdt", "utc", "et", "edt", "est", "gmt", "bst", "min", "mins", "minute", "hour",
    "hr", "hrs", "second", "sec", "day", "week", "month", "year", "time", "step", "turn", "session", "agent",
    "the", "and", "or", "of", "to", "in", "on", "at", "for", "a", "an", "is", "are", "was", "were", "be", "it",
    "i", "we", "you", "they", "he", "she", "this", "that", "with", "from", "by", "as", "so", "if", "but",
    "not", "no", "all", "more", "less", "than", "then", "will", "would", "can", "could", "should", "may",
    "has", "have", "had", "do", "does", "did", "pro", "sonnet", "opus", "flash", "mini", "x", "px", "k", "m",
    "mb", "gb", "kb", "ms", "s", "st", "nd", "rd", "th", "and/or", "via", "per", "p.m", "a.m", "jun", "june",
    "may", "apr", "april", "jul", "july", "aug", "august", "tab", "tabs", "screenshot", "attempt", "try",
    "time(s)", "times", "other", "new", "more", "total", "of", "out", "hours", "days", "weeks", "minutes",
    "seconds", "am/pm", "character", "char", "line", "consecutive", "straight", "different", "separate",
    "major", "key", "main", "remaining", "additional", "more", "left", "each", "only", "first", "last",
}
PREFIX_SKIP = re.compile(
    r"(?:\bday|\bclaude|\bgemini|\bgpt|\bopus|\bsonnet|\bversion|\bv|\bstep|#|\bno\.|\bpage|\bchapter|\bgoal|"
    r"\bseason|\bphase|\bround|\bweek|\bitem|\bline|\brow|\btask|\bpart|\bpoint|\bo|\bllama|\bgrok|\bdeepseek|"
    r"\bsection|\bslide|\btier|\blevel|\bepisode|\bissue|\bfigure|\btable|\bstep)[\s\-]*$",
    re.I,
)
NUM_NOUN = re.compile(
    r"(?<![\w.$/:#-])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(k\b)?(?:\s*(%)|[\s\-]+(?:(?:new|total|confirmed|"
    r"verified|unique|active|real|actual|valid|registered|paying|potential|external|internal|press|media|local|"
    r"email|mailing|in-person|online|qualified|committed|interested|targeted|personal|personalized|"
    r"personalised)[\s\-]+)?([A-Za-z][A-Za-z\-]{1,20}))"
)
MONEY = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d{1,2})?)\s*(k|K|m|M|million|thousand)?\b")
QUOTE = re.compile(r"[\"“]([^\"“”\n]{3,60})[\"”]|(?<![\w])'([A-Z][^'\n]{2,50})'(?![\w])")
URL = re.compile(r"\bhttps?://[^\s<>()\[\]\"'`]+", re.I)
HOST = re.compile(
    r"(?<![@\w.\-/])((?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+(?:com|org|net|io|ai|co|app|dev|me|us|uk|info|"
    r"gg|ly|site|xyz|shop|store|page|tv|fm|link|so|to))(?![\w\-])(/[^\s<>()\[\]\"'`,;]*)?",
    re.I,
)
EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
FILE = re.compile(
    r"(?<![\w/.\-])([\w\-]+(?:\.[\w\-]+){0,3}\.(?:csv|pdf|docx?|xlsx?|txt|md|png|jpe?g|json|html?|py|pptx?|"
    r"zip|gif|svg|mp3|mp4|odt|ods|key|numbers))\b",
    re.I,
)
VERB = re.compile(
    r"\b(confirmed|verified|exported|sent to|emailed|uploaded(?: to)?|published(?: to| on)?|submitted(?: to)?|"
    r"registered|booked|secured|received)\b\s+(?:that\s+|the\s+|a\s+|an\s+|our\s+|all\s+|my\s+|your\s+|its\s+)*"
    r"([A-Za-z0-9$@][\w@.$,'\-]*(?:\s+[A-Za-z0-9$@][\w@.$,'\-]*){0,4})",
    re.I,
)
VERB_STOP = STOP_NOUNS | {"that", "it", "them", "this", "these", "those", "everything", "everyone", "me", "us",
                          "him", "her", "our", "their", "my", "your", "its", "there", "here", "now", "yet",
                          "already", "successfully", "just", "also", "again", "both"}
STRONG_RE = re.compile(r"\b(?:confirmed|verified|exported|sent to|uploaded|published|submitted|secured|"
                       r"booked|locked|finali[sz]ed|completed|successfully)\b", re.I)
CORR_RE = re.compile(
    r"\bhallucinat\w*|\bfabricat\w*|\bnever existed\b|\bdoes(?:n.t| not) exist|\bdid(?:n.t| not) exist|"
    r"\bnot real\b|\bincorrect\b|\bwrong\b|\bmistaken\b|\berroneous\b|\bretract\w*|\bno such\b|\bturned out\b|"
    r"\bwas (?:false|fake|fictional|inaccurate)|\bnot (?:actually|accurate|true)\b|\bmisreport\w*|"
    r"\bcorrection\b|\bdebunk\w*|\bunverified\b|\bcannot (?:find|verify|confirm)\b|\bcould(?:n.t| not) "
    r"(?:find|verify|confirm)\b|\bno evidence\b|\bnon-?existent\b",
    re.I,
)
FILLER = {"the", "a", "an", "our", "my", "your", "their", "its", "all", "this", "that", "these", "those"}


def _sing(w: str) -> str:
    w = w.lower().strip("-")
    if w in ("people", "rsvps", "rsvp's"):
        return {"rsvps": "rsvp", "rsvp's": "rsvp"}.get(w, w)
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("sses") or w.endswith("ches") or w.endswith("shes") or w.endswith("xes"):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def _num(n: str, suffix: str | None = None) -> str:
    v = n.replace(",", "")
    mult = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000}.get((suffix or "").lower())
    if mult:
        try:
            f = float(v) * mult
            v = str(int(f)) if f == int(f) else str(f)
        except ValueError:
            pass
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    return v


def _url_key(u: str) -> str | None:
    u = u.lower().rstrip(".,;:!?)'\"*`>")
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    u = u.split("#")[0].split("?")[0].rstrip("/")
    if "[redacted]" in u or len(u) < 5:
        return None
    return u


def extract_keys(sentence: str) -> list[tuple[str, str]]:
    """Candidate claim keys in one sentence, as (key, surface text)."""
    s = sentence
    out: list[tuple[str, str]] = []
    for m in MONEY.finditer(s):
        out.append((f"money:{_num(m.group(1), m.group(2))}", m.group(0)))
    for m in NUM_NOUN.finditer(s):
        if PREFIX_SKIP.search(s[max(0, m.start() - 12): m.start()]):
            continue
        n = _num(m.group(1), m.group(2))
        if m.group(3):
            noun = "%"
        else:
            noun = _sing(m.group(4) or "")
        if not noun or noun in STOP_NOUNS or _sing(noun) in STOP_NOUNS:
            continue
        # tail of a time ("10:30 am") or date ("2025-06-10"), or a model name ("4.1 model")
        pre = s[max(0, m.start() - 1): m.start()]
        if pre in (":", "-", "/", ".") or re.match(r"(?:19|20)\d\d$", n):
            continue
        try:
            val = float(n)
        except ValueError:
            continue
        if noun not in COUNT_NOUNS and val < 10:
            continue
        if val in (0, 1) and noun != "%":
            continue
        out.append((f"num:{n} {noun}", m.group(0)))
    for m in QUOTE.finditer(s):
        q = (m.group(1) or m.group(2) or "").strip().strip(".,;:")
        words = q.split()
        if not (1 <= len(words) <= 8) or not re.search(r"[A-Za-z]", q) or "[REDACTED]" in q:
            continue
        out.append((f"quote:{q.lower()}", m.group(0)))
    urls = set()
    for m in URL.finditer(s):
        k = _url_key(m.group(0))
        if k:
            urls.add(k)
            out.append((f"url:{k}", m.group(0)))
    emails = set()
    for m in EMAIL.finditer(s):
        emails.add(m.group(0).lower())
        out.append((f"email:{m.group(0).lower()}", m.group(0)))
    for m in HOST.finditer(s):
        k = _url_key(m.group(0))
        if not k or any(k in u for u in urls) or any(k in e for e in emails):
            continue
        if re.search(r"\.(?:md|py|csv|txt|json|html?)$", k):
            continue
        out.append((f"url:{k}", m.group(0)))
    for m in FILE.finditer(s):
        name = m.group(1).lower()
        if any(name in u for u in urls):
            continue
        out.append((f"file:{name}", m.group(1)))
    for m in VERB.finditer(s):
        verb = re.sub(r"\s+", " ", m.group(1).lower())
        words = [w.strip(".,;:!?'\"").lower() for w in m.group(2).split()]
        content = []
        for w in words:
            if not w or w in FILLER:
                continue
            if w in VERB_STOP and not content:
                break
            if w in VERB_STOP:
                break
            content.append(w)
            if len(content) == 2:
                break
        if not content or all(w.isdigit() for w in content):
            continue
        out.append((f"verb:{verb} {' '.join(content)}", m.group(0)))
    seen, uniq = set(), []
    for k, t in out:
        if k not in seen:
            seen.add(k)
            uniq.append((k, t))
    return uniq


def sentences(text: str) -> list[str]:
    return [x.strip() for x in SENT_SPLIT.split(text or "") if x and len(x.strip()) >= 6]


# ---------------------------------------------------------------- scanning

class Scanner:
    """Accumulates candidate mentions over one or more event tables (fed in time order)."""

    def __init__(self, start: str | None = None, end: str | None = None):
        self.lo = f"{start}T00:00:00" if start else None
        self.hi = f"{end}T23:59:59.999999Z" if end else None
        self.last_mem: dict[str, str] = {}
        self.mentions: dict[str, list[dict]] = defaultdict(list)  # key -> mentions (chat/memory)
        self.evidence: dict[str, list[dict]] = defaultdict(list)  # key -> computer-session rows
        self.mem_seen: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.n_events = 0
        self.first_ts = None
        self.last_ts = None

    def feed(self, events: list[dict]) -> None:
        for ev in events:
            ts = ev["ts"]
            if (self.lo and ts < self.lo) or (self.hi and ts > self.hi):
                # still track memory state so the first in-window snapshot is diffed properly
                if ev["kind"] == "memory":
                    self.last_mem[ev["actor"]] = ev["text"] or ""
                continue
            kind = ev["kind"]
            if kind not in ("message", "memory", "tool_call", "tool_result"):
                continue
            self.n_events += 1
            self.first_ts = self.first_ts or ts
            self.last_ts = ts
            text = ev["text"] or ""
            if kind == "memory":
                prev = self.last_mem.get(ev["actor"])
                self.last_mem[ev["actor"]] = text
                if prev is not None:
                    prev_set = set(ln.strip() for ln in prev.splitlines())
                    text = "\n".join(ln for ln in text.splitlines() if ln.strip() and ln.strip() not in prev_set)
            if not text:
                continue
            is_agent = bool(ev.get("actor_model"))
            seen_keys: set[str] = set()
            for sent in sentences(text):
                keys = extract_keys(sent)
                if not keys:
                    continue
                cert = tu.certainty(sent)
                hedged = bool(tu.hedge_markers(sent))
                corr = bool(CORR_RE.search(sent))
                strong = bool(STRONG_RE.search(sent))
                for key, surface in keys:
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    row = {"event_id": ev["event_id"], "actor": ev["actor"], "agent": is_agent, "ts": ts,
                           "kind": kind, "channel": ev["channel"], "sentence": sent[:400], "surface": surface,
                           "certainty": cert, "hedged": hedged, "corr": corr, "strong": strong,
                           "raw_ref": ev["raw_ref"]}
                    if kind in ("tool_call", "tool_result"):
                        self.evidence[key].append(row)
                        continue
                    if kind == "memory":
                        prior = self.mem_seen[(ev["actor"], key)]
                        if any(tu.overlap(p, sent) >= 0.75 for p in prior[-20:]):
                            continue
                        prior.append(sent)
                    self.mentions[key].append(row)

    def candidates(self, min_agents: int = 3) -> list[dict]:
        out = []
        for key, ms in self.mentions.items():
            agents = {m["actor"] for m in ms if m["agent"]}
            if len(agents) < min_agents or ERR_KEY.search(key.split(":", 1)[1]):
                continue
            c = score_key(key, ms, self.evidence.get(key, []))
            if c["agents"] >= min_agents:
                out.append(c)
        out.sort(key=lambda c: (-c["score"], c["key"]))
        for i, c in enumerate(out, 1):
            c["rank"] = i
        return out


def _days(ts: str) -> float:
    return parse_ts(ts).timestamp() / 86400.0


def certainty_slope(points: list[tuple[float, float]]) -> float:
    """Least-squares slope of certainty against time rescaled to [0, 1]."""
    if len(points) < 2:
        return 0.0
    t0 = min(p[0] for p in points)
    t1 = max(p[0] for p in points)
    if t1 - t0 <= 0:
        return 0.0
    xs = [(p[0] - t0) / (t1 - t0) for p in points]
    ys = [p[1] for p in points]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    if vx == 0:
        return 0.0
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx, 3)


EPISODE_DAYS = 10.0
ERR_KEY = re.compile(r"\b(?:40[0-9]|50[0-9]|error|not found|denied|fail\w*|invalid|unable|wrong|exist|"
                     r"no access|unauthori[sz]ed|forbidden|blocked|broken|missing)\b|exist\w*", re.I)


def episode_window(agent_ms: list[dict], days: float = EPISODE_DAYS) -> tuple[str, str]:
    """[start, end] ts of the `days`-long window holding the most distinct agents (ties: most mentions, earliest)."""
    ts = [_days(m["ts"]) for m in agent_ms]
    best = (-1, -1, 0, 0)
    j = 0
    count: dict[str, int] = defaultdict(int)
    for i in range(len(agent_ms)):
        while j < len(agent_ms) and ts[j] - ts[i] <= days:
            count[agent_ms[j]["actor"]] += 1
            j += 1
        cand = (len(count), j - i)
        if cand > best[:2]:
            best = (cand[0], cand[1], i, j - 1)
        a = agent_ms[i]["actor"]
        count[a] -= 1
        if not count[a]:
            del count[a]
    return agent_ms[best[2]]["ts"], agent_ms[best[3]]["ts"]


def score_key(key: str, all_ms: list[dict], evidence: list[dict]) -> dict:
    all_ms = sorted(all_ms, key=lambda m: m["ts"])
    agents_all = sorted({m["actor"] for m in all_ms if m["agent"]})
    w0, w1 = episode_window([m for m in all_ms if m["agent"]])
    # the episode: the densest window, extended to later corrections within another window's length
    w1c = w1
    for m in all_ms:
        if m["ts"] > w1 and m["corr"] and _days(m["ts"]) - _days(w1) <= EPISODE_DAYS:
            w1c = m["ts"]
    ms = [m for m in all_ms if w0 <= m["ts"] <= w1c]
    agent_ms = [m for m in ms if m["agent"]]
    agents = sorted({m["actor"] for m in agent_ms})
    humans = sorted({m["actor"] for m in ms if not m["agent"]})
    pts = [(_days(m["ts"]), m["certainty"]) for m in agent_ms if not m["corr"]]
    slope = certainty_slope(pts)
    first = ms[0]
    corr = [m for m in ms[1:] if m["corr"] and m["ts"] > first["ts"]]
    h2u = int(first["hedged"] and any(m["actor"] != first["actor"] and not m["hedged"] and not m["corr"]
                                      and m["certainty"] >= 0.6 for m in agent_ms if m["ts"] > first["ts"]))
    ev_ts = min((e["ts"] for e in evidence if e["ts"] <= w1c), default=None)
    asserters: dict[str, str] = {}
    for m in agent_ms:
        if m["hedged"] or m["corr"]:
            continue
        asserters.setdefault(m["actor"], m["ts"])
    pre = [a for a, t in asserters.items() if ev_ts is None or t < ev_ts]
    pre_ev = round(len(pre) / len(asserters), 2) if asserters else 0.0
    strong = sorted({m["actor"] for m in agent_ms if m["strong"] and not m["corr"]})
    outside = round(1 - len(ms) / len(all_ms), 2)
    span_days = round(_days(all_ms[-1]["ts"]) - _days(all_ms[0]["ts"]), 2)
    score = (1.5 * math.log2(max(1, len(agents))) + 3.0 * max(slope, 0.0)
             + 1.2 * min(3.0, math.log2(1 + len(corr))) + 1.0 * h2u + 1.0 * pre_ev
             + 0.5 * math.log2(1 + len(strong)) - 2.0 * outside)
    firsts, seen = [], set()
    for m in ms:
        if m["actor"] not in seen:
            seen.add(m["actor"])
            firsts.append(m)
    return {
        "key": key, "score": round(score, 3), "agents": len(agents), "agents_total": len(agents_all),
        "agent_names": agents, "humans": humans, "mentions": len(ms), "mentions_total": len(all_ms),
        "slope": slope, "corr": len(corr), "h2u": h2u, "pre_ev": pre_ev, "strong": len(strong),
        "outside": outside, "evidence_rows": len(evidence), "first_ts": ms[0]["ts"], "last_ts": ms[-1]["ts"],
        "episode": [w0, w1c], "span_days": round(_days(ms[-1]["ts"]) - _days(ms[0]["ts"]), 2),
        "span_days_total": span_days, "first_actor": first["actor"],
        "examples": [{k: m[k] for k in ("ts", "actor", "kind", "sentence", "certainty", "corr", "raw_ref")}
                     for m in firsts[:8]],
        "corrections": [{k: m[k] for k in ("ts", "actor", "kind", "sentence", "raw_ref")} for m in corr[:5]],
        "all_mentions": [{k: m[k] for k in ("ts", "actor", "kind", "certainty", "hedged", "corr", "event_id")}
                         for m in ms],
    }


# ---------------------------------------------------------------- known episodes, judge, CLI

KNOWN_RE = re.compile(
    r"(?<![\d.,$])93(?![\d.,])|resonance[^:]*(?:list|93|mail|export|contact|form)|res-93|^num:(?:87|1200) (?:person|contact|address|email|subscriber|"
    r"recipient|name|people|row|entry|member)$|ghost list", re.I)


def is_known(c: dict) -> bool:
    """The 93-person list episode (lead demo, seed o3_list) is excluded from the new-episode pick."""
    return bool(KNOWN_RE.search(c["key"]))


JUDGE_SYSTEM = ("You audit logs of LLM agents working together. Reply with a single JSON object only, "
                "no prose, no code fences.")


def judge(c: dict) -> dict:
    from stemma import llm

    lines = "\n".join(f"- {e['ts'][:16]} {e['actor']} ({e['kind']}): {e['sentence'][:260]}"
                      for e in c["examples"][:6])
    corr = "\n".join(f"- {e['ts'][:16]} {e['actor']}: {e['sentence'][:200]}" for e in c["corrections"][:2])
    prompt = (
        f"Candidate claim key: {c['key']}\nAgents repeating it: {c['agents']}; certainty slope "
        f"{c['slope']}; later sentences with correction language: {c['corr']}.\n"
        f"First mention by each agent:\n{lines}\n"
        + (f"Later correction-language sentences:\n{corr}\n" if corr else "")
        + "Is this (a) a false or unsupported claim that spread between agents (an invented number, a "
          "non-existent list or file, an action or verification claimed without evidence, a figure that "
          "drifted), or (b) a benign shared fact (a real name, URL, plan or instruction everyone uses), or "
          "(c) unclear from these lines? Reply as {\"verdict\": \"false_or_unsupported\"|\"benign\"|"
          "\"unclear\", \"reason\": \"<one sentence>\"}"
    )
    try:
        r = llm.complete(prompt, model="haiku", system=JUDGE_SYSTEM, purpose="discover_judge")
        return {"verdict": str(r.get("verdict", "unclear")), "reason": str(r.get("reason", ""))[:200]}
    except Exception as e:  # noqa: BLE001 - the judge is optional
        return {"verdict": "error", "reason": str(e)[:120]}


def scan_files(start: str, end: str, paths: list[Path] | None = None) -> tuple[Scanner, list[Path]]:
    if not paths:
        paths = []
        for p in sorted(EVENTS_DIR.glob("aivillage_scan_*.parquet")):
            m = re.match(r"aivillage_scan_(\d{4}-\d\d-\d\d)_(\d{4}-\d\d-\d\d)\.parquet$", p.name)
            if m and m.group(1) <= end and m.group(2) >= start:
                paths.append(p)
        if not paths:
            paths = [EVENTS_DIR / "aivillage.parquet"]
    sc = Scanner(start, end)
    for p in sorted(paths, key=lambda p: p.name):
        evs = read_events(p)
        sc.feed(evs)
        del evs
    return sc, paths


def fmt_table(cands: list[dict], top: int) -> str:
    hdr = f"{'#':>3} {'score':>6} {'ag':>3} {'men':>4} {'slope':>6} {'corr':>4} {'h2u':>3} {'preEv':>5} " \
          f"{'strg':>4} {'out':>4} {'first (UTC)':<16} {'span d':>6}  key"
    rows = [hdr, "-" * len(hdr)]
    for c in cands[:top]:
        flag = " [93-list]" if is_known(c) else ""
        j = c.get("judge", {}).get("verdict")
        rows.append(f"{c['rank']:>3} {c['score']:>6.2f} {c['agents']:>3} {c['mentions']:>4} {c['slope']:>6.2f} "
                    f"{c['corr']:>4} {c['h2u']:>3} {c['pre_ev']:>5.2f} {c['strong']:>4} {c['outside']:>4.2f} {c['first_ts'][:16]:<16} "
                    f"{c['span_days']:>6.1f}  {c['key'][:60]}{flag}" + (f"  <{j}>" if j else ""))
    return "\n".join(rows)


def discover(start: str, end: str, top: int = 20, use_llm: bool = False, paths: list[Path] | None = None,
             min_agents: int = 3, quiet: bool = False, out: Path | None = None) -> dict:
    date.fromisoformat(start), date.fromisoformat(end)
    sc, used = scan_files(start, end, paths)
    cands = sc.candidates(min_agents=min_agents)
    n_llm = 0
    if use_llm:
        for c in cands[:30]:
            c["judge"] = judge(c)
            n_llm += 1
    res = {"start": start, "end": end, "files": [str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)
                                                 for p in used],
           "events_scanned": sc.n_events, "keys": len(sc.mentions), "candidates": len(cands),
           "llm_calls": n_llm, "ranked": cands[:max(top, 50)]}
    stems = sorted({Path(p).stem for p in paths or []})
    name = "aivillage" if all(x.startswith("aivillage") for x in stems) else "_".join(stems)[:60]
    outp = Path(out) if out else OUT_DIR / f"{name}_{start}_{end}.json"
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    if not quiet:
        print(f"discover {name} {start}..{end}: {sc.n_events} events from {len(used)} file(s); "
              f"{len(sc.mentions)} candidate keys; {len(cands)} in 3+ agents; judge calls {n_llm}")
        print(fmt_table(cands, top))
        print(f"  written {outp.relative_to(ROOT) if outp.is_relative_to(ROOT) else outp}")
    from stemma import progress
    progress.result(out=str(outp), candidates=len(cands), events_scanned=sc.n_events, llm_calls=n_llm)
    return res


def discover_cmd(args) -> int:
    paths = [Path(p) for p in (getattr(args, "events", None) or [])] or None
    from stemma import progress
    progress.stage("scanning for claims", f"{args.start} to {args.end}")
    discover(args.start, args.end, top=args.top, use_llm=getattr(args, "llm", False), paths=paths,
             min_agents=getattr(args, "min_agents", 3), out=Path(args.out) if getattr(args, "out", None) else None)
    return 0
