"""collusion.wiki adapter (brief 3.2, Appendix B).

Reads the public mirror (`data/collusionwiki/full-wiki-logs/revisions.jsonl`, one JSON object per
saved revision, full page body after each save plus line hunks against `diff_base`) and writes
`data/events/wiki.parquet`: one `revision` event per saved revision.

- text: only the lines this revision ADDED relative to the previous revision of the same page
  (new-side lines of the published `insert`/`replace` hunks; difflib over lines if hunks are
  missing). The first published revision of a page adds its whole body.
- actor: editor name; empty names become "(anonymous <ip16>)".
- channel: "<Wiki>:<page name>" (the export spans four wikis).
- refs: parent_rev (previous revision of the page), identity (cohort nicknames from the editor
  name or a line-end signature in the added text), attribution (in-text citations in the added
  text, via stemma.engine.attributions.parse_attributions).
- args.source overrides the raw directory; args.out (optional) overrides the output path (tests).
- The full body is not stored in the event table; `page_state_before(page, ts)` rebuilds it from
  the raw file on demand.

The sandbox-bypass episode is out of scope (brief section 2): revisions are ingested generically
and nothing here singles it out.
"""
from __future__ import annotations

import difflib
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from stemma.engine.attributions import identity_refs, parse_attributions
from stemma.schema import DATA, events_path, iso, parse_ts, write_events

DEFAULT_SOURCE = DATA / "collusionwiki" / "full-wiki-logs"
WIKI_NAMES = {"dse": "DSEWiki", "probier": "ProbierWiki", "fractal": "FractalWiki", "dorfwiki": "DorfWiki"}


def _source(args=None) -> Path:
    src = getattr(args, "source", None) if args is not None else None
    p = Path(src) if src else DEFAULT_SOURCE
    if p.is_file():
        p = p.parent
    if not (p / "revisions.jsonl").exists() and (p / "full-wiki-logs" / "revisions.jsonl").exists():
        p = p / "full-wiki-logs"
    return p


def actor_name(label: str | None, ip16: str | None) -> str:
    label = (label or "").strip()
    return label if label else f"(anonymous {ip16 or 'unknown'})"


def channel_name(wiki: str, name: str, multi: bool = True) -> str:
    return f"{WIKI_NAMES.get(wiki, wiki)}:{name}" if multi else name


MOJIBAKE = ("\u00c3", "\u00c2")


def fix_mojibake(text: str) -> str:
    """Repair UTF-8 text that was decoded as Latin-1 upstream (present in ~180 source revisions). Each run of
    mojibake characters is repaired on its own; a run whose round trip fails is left unchanged."""
    if not text or not any(m in text for m in MOJIBAKE):
        return text

    def rep(m):
        try:
            return m.group(0).encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return m.group(0)

    for _ in range(3):  # some revisions are double-encoded
        fixed = _MOJI_RUN.sub(rep, text)
        if fixed == text:
            break
        text = fixed
    return text


_MOJI_RUN = __import__("re").compile("(?:[\u00c2-\u00f4][\u0080-\u00bf]{1,3})+")


def _lines(body: str) -> list[str]:
    # The export's hunks index lines of body.split("\n") (checked: identical to difflib opcodes).
    return (body or "").split("\n")


def added_text(body: str, prev_body: str | None, hunks: list | None) -> str:
    """Text added by a revision: new-side lines of insert/replace hunks, joined by newlines."""
    new = _lines(body)
    if prev_body is None:
        return body or ""
    if hunks is None:
        sm = difflib.SequenceMatcher(None, _lines(prev_body), new, autojunk=False)
        hunks = [{"op": t, "b0": j1, "b1": j2} for t, _i1, _i2, j1, j2 in sm.get_opcodes() if t != "equal"]
    out: list[str] = []
    for h in hunks:
        if h.get("op") in ("insert", "replace"):
            out.extend(new[h["b0"]:h["b1"]])
    return "\n".join(out)


def iter_revisions(src: Path):
    with open(src / "revisions.jsonl", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            if line.strip():
                yield lineno, json.loads(line)


def build_events(src: Path) -> tuple[list[dict], dict, list]:
    rows = list(iter_revisions(src))
    wikis = {r.get("wiki") for _, r in rows}
    multi = len(wikis) > 1
    bodies: dict[str, str] = {}
    last_rev: dict[str, str] = {}
    events: list[dict] = []
    stats = defaultdict(int)
    for lineno, r in rows:
        rev_id = r["rev_id"]
        page = r.get("page_key") or r.get("page_id")
        base = r.get("diff_base")
        prev_id = base if base else None
        if prev_id is None and r.get("diff_base_reason") not in ("page_created", "earlier_revisions_not_published"):
            prev_id = last_rev.get(page)  # defensive: fall back to file order within the page
        prev_body = bodies.get(prev_id) if prev_id else None
        if prev_id and prev_body is None:
            stats["diff_base_missing"] += 1
        hunks = r.get("hunks") if prev_id and prev_body is not None else None
        if prev_id and prev_body is not None and hunks is None:
            stats["difflib_used"] += 1
        text = added_text(r.get("body") or "", prev_body, hunks)
        actor = actor_name(r.get("label"), r.get("ip16"))
        refs: list[dict] = []
        if prev_id:
            refs.append({"type": "parent_rev", "target": f"rev:{prev_id}"})
        ids = identity_refs(r.get("label") or "", text)
        refs.extend(ids)
        own = {x["target"] for x in ids}
        for a in parse_attributions(text):
            if a["target"] in own:  # "Oct23 got R3" written by Oct23 itself is not a citation
                stats["self_attributions_dropped"] += 1
                continue
            refs.append(a)
        events.append({
            "event_id": f"rev:{rev_id}",
            "dataset": "wiki",
            "ts": iso(r["time"]),
            "actor": actor,
            "actor_model": None,
            "channel": channel_name(r.get("wiki") or "", r.get("name") or page, multi),
            "kind": "revision",
            "text": fix_mojibake(text),
            "audience": None,
            "readers": None,
            "refs": refs,
            "raw_ref": f"revisions.jsonl:{lineno}|{rev_id}",
        })
        bodies[rev_id] = r.get("body") or ""
        last_rev[page] = rev_id
    stats["revisions"] = len(rows)
    return events, dict(stats), rows


def release_counts(rows) -> dict[str, int]:
    """Counts Appendix B asks to reproduce."""
    ip16s: dict[str, set] = defaultdict(set)
    per_wiki: dict[str, int] = defaultdict(int)
    for _, r in rows:
        per_wiki[r.get("wiki")] += 1
        ip16s[(r.get("label") or "").strip()].add(r.get("ip16"))
    names = [n for n in ip16s if n]
    return {
        "revisions": len(rows),
        "revisions_dse": per_wiki.get("dse", 0),
        "nonempty_editor_names": len(names),
        "names_multi_ip16": sum(1 for n in names if len(ip16s[n]) > 1),
        "anonymous_revisions": sum(1 for _, r in rows if not (r.get("label") or "").strip()),
        "pages": len({r.get("page_key") for _, r in rows}),
    }


def ingest(args) -> dict[str, int]:
    src = _source(args)
    events, stats, rows = build_events(src)
    out = Path(getattr(args, "out", None) or events_path("wiki"))
    n = write_events(events, out)
    counts = release_counts(rows)
    counts["events_written"] = n
    counts["events_with_attribution"] = sum(1 for e in events if any(x["type"] == "attribution" for x in e["refs"]))
    counts["attribution_refs"] = sum(1 for e in events for x in e["refs"] if x["type"] == "attribution")
    counts["events_with_identity"] = sum(1 for e in events if any(x["type"] == "identity" for x in e["refs"]))
    for k, v in stats.items():
        if k != "revisions":
            counts[k] = v
    expected = {"revisions": 14591, "revisions_dse": 13403, "nonempty_editor_names": 3102, "names_multi_ip16": 1741}
    if src == DEFAULT_SOURCE:
        for k, v in expected.items():
            flag = "ok" if counts[k] == v else f"MISMATCH (brief says {v})"
            print(f"wiki check {k}: {counts[k]} {flag}")
    print(f"wrote {out}")
    return counts


# ---------------------------------------------------------------- page state (exposure)

@lru_cache(maxsize=2)
def _page_index(src: str) -> dict[str, list[tuple[str, int, str]]]:
    """channel and page key -> [(ts, seq, body)] sorted by (ts, seq)."""
    idx: dict[str, list] = defaultdict(list)
    rows = list(iter_revisions(Path(src)))
    multi = len({r.get("wiki") for _, r in rows}) > 1
    for _, r in rows:
        item = (iso(r["time"]), int(r.get("seq") or 0), r.get("body") or "")
        keys = {r.get("page_key"), r.get("page_id"), channel_name(r.get("wiki") or "", r.get("name") or "", multi)}
        for k in keys:
            if k:
                idx[k].append(item)
    for v in idx.values():
        v.sort(key=lambda x: (x[0], x[1]))
    return dict(idx)


def page_state_before(page: str, ts: str, source: str | Path | None = None, before_seq: int | None = None) -> str | None:
    """Full body of `page` (channel "DSEWiki:Name", page_key "dse~Name" or page_id "dse/Name") as it
    stood strictly before `ts`. Timestamps have 1-second resolution, so for an edit at `ts` pass its
    own `seq` as `before_seq` to include earlier same-second saves. None if the page did not exist."""
    idx = _page_index(str(_source(type("A", (), {"source": source})()) if source else DEFAULT_SOURCE))
    revs = idx.get(page)
    if not revs:
        return None
    t = parse_ts(iso(ts))
    state = None
    for rts, seq, body in revs:
        rt = parse_ts(rts)
        if rt < t or (before_seq is not None and rt == t and seq < before_seq):
            state = body
        else:
            break
    return state
