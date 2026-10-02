"""Workspace: where the explorer finds traces and keeps what it generates (Q7_EXPLORER.md, section 3).

A workspace is a plain folder:

    workspace.json         sources: ledger folders (`stemma trace`) and trace-all folders (`stemma trace-all`)
    views/<swarm>/<claim>/<id>.json   view specifications (default and saved)
    exports/               self-contained HTML exports
    shots/                 headless screenshots taken by the render check
    gallery/               the gallery of default views (`stemma views gallery`)
    cache/                 claim rows computed from seeded ledgers, keyed by file size and time
    llm.jsonl              every explorer LLM call (model, purpose, cached or not, notional cost)
    recipe.log             every action as the equivalent stemma command
    notes/                 researcher notes
    jobs/<id>/             explorer jobs (phase 2): job.json, log.txt, progress.jsonl (stemma/explorer/jobs.py)
    swarms/ maps/ events/ discover/ uploads/   what jobs make: swarm folders, field mappings, event tables, ...
    ledgers/ traceall/     traces made by jobs; always read as sources, before the others

Traces are read where they are; nothing is copied. The workspace is not meant for git in this repository
(`workspace/` is ignored), but it is plain files and can be versioned on its own.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import threading
import time
from collections import OrderedDict, defaultdict
from pathlib import Path
from typing import Any

from stemma.engine import sources as src
from stemma.engine.traceall import summarise
from stemma.report.html import AGENT_RE, BENIGN, Trace, key_hops, load_ledger
from stemma.schema import ROOT

DEFAULT_WORKSPACE = Path("workspace")
# Operon stays out (brief section 2): never load a dataset by that name, whatever a source folder holds.
EXCLUDED = re.compile(r"operon", re.I)
SWARM_NAMES = {"aivillage": "AI Village, June 2025", "wiki": "collusion.wiki"}
OWN_SOURCES = ("ledgers", "traceall")  # <workspace>/ledgers (stemma trace) and <workspace>/traceall (stemma trace-all)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def write_atomic(path: Path, text: str) -> None:
    """Write via a temporary file and rename, so a concurrent reader never sees a half-written file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def swarm_of(dataset: str) -> str:
    """Seeded canary ledgers name their dataset `canary_<run>`; trace-all names the swarm `<run>`."""
    return dataset[len("canary_"):] if dataset.startswith("canary_") else dataset


def swarm_family(swarm: str) -> str:
    if swarm in ("aivillage", "wiki"):
        return "real"
    return "synthetic"


def swarm_label(swarm: str) -> str:
    if swarm in SWARM_NAMES:
        return SWARM_NAMES[swarm]
    m = re.match(r"^(.*?)-(\d+)a-s(\d+)-(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})$", swarm)
    if m:
        cfg, agents, seed = m.group(1), m.group(2), m.group(3)
        return f"{cfg} canary, {agents} agents, seed {seed}"
    return swarm


class Loaded:
    """One trace ledger, parsed once, with the derived structure every query needs."""

    def __init__(self, path: Path, swarm: str, claim: str):
        t0 = time.time()
        self.path, self.swarm, self.claim = path, swarm, claim
        self.hash = file_hash(path)
        led = load_ledger(path)
        self.led = led
        self.meta = led["meta"]
        self.mentions = sorted(led["mentions"], key=lambda m: (m.get("ts") or "", m["mention_id"]))
        self.m = {}
        for x in self.mentions:
            self.m.setdefault(x["mention_id"], x)
        # one chosen edge per child (the ledgers hold exactly one; keep the first if not)
        self.edge = {}
        for ed in led["edges"]:
            if ed["child_mention"] in self.m and ed["parent_mention"] in self.m:
                self.edge.setdefault(ed["child_mention"], ed)
        self.children: dict[str, list[str]] = defaultdict(list)
        for c, ed in self.edge.items():
            self.children[ed["parent_mention"]].append(c)
        self.reach = led["reach"] or {}
        self.coverage = led["coverage"] or {}
        self.checks = led["checks"]
        self.by_event: dict[str, list[str]] = defaultdict(list)
        for x in self.mentions:
            self.by_event[str(x["event_id"])].append(x["mention_id"])
        self.actors: list[str] = []
        for x in self.mentions:
            if x["actor"] not in self.actors:
                self.actors.append(x["actor"])
        self.is_agent = {a: bool(AGENT_RE.match(str(a))) for a in self.actors}
        self.trace = Trace({**led, "mentions": self.mentions})
        self.main_chain = list(self.trace.main_chain)
        self.main_set = set(self.main_chain)
        kh, fresh = key_hops(self.trace)
        self.key_hops = kh | set(self.trace.other_ids)
        self.fresh_labels = fresh
        self.corrections = set(self.reach.get("corrections") or [])
        self.relapses = {r["mention_id"] for r in (self.reach.get("relapses") or []) if isinstance(r, dict)}
        rows = list(self.mentions) + list(self.edge.values())
        self.n_sources = src.independent_sources(rows)
        self.root_of = {mid: self._root(mid) for mid in self.m}
        self.row = None  # claim row, set by the workspace
        self.load_seconds = round(time.time() - t0, 3)
        self._markers = None
        self._mlock = threading.Lock()

    def _root(self, mid: str) -> str:
        seen = set()
        while mid in self.edge and mid not in seen:
            seen.add(mid)
            mid = self.edge[mid]["parent_mention"]
        return mid

    def candidate_roots(self, mid: str) -> list[str]:
        ed = self.edge.get(mid)
        if not ed:
            return [mid]
        cands = [ed["parent_mention"]] + [a["parent_mention"] for a in ed.get("alternatives") or []]
        out = []
        for c in cands:
            r = self.root_of.get(c, c)
            if r not in out:
                out.append(r)
        return out

    def markers(self, cache_dir: Path | None = None) -> list[dict]:
        """Rare details carried by two or more actors (`stemma.engine.markers.marker_spread`), cached by ledger hash.
        Computed once per ledger even when several requests ask at the same time."""
        with self._mlock:
            if self._markers is not None:
                return self._markers
            cp = (cache_dir / f"markers_{self.hash}.json") if cache_dir else None
            if cp and cp.exists():
                try:
                    self._markers = json.loads(cp.read_text())
                    return self._markers
                except (OSError, json.JSONDecodeError):
                    pass  # recompute below
            from stemma.engine.markers import marker_spread
            spread = marker_spread(self.mentions)
            for r in spread:
                for c in r["carriers"]:
                    ids = self.by_event.get(str(c["event_id"])) or []
                    c["mention_id"] = ids[0] if ids else None
            self._markers = spread
            if cp:
                try:
                    write_atomic(cp, json.dumps(spread))
                except OSError:
                    pass
            return self._markers

    def title(self) -> str:
        meta = self.meta
        return ((meta.get("claim") or {}).get("title") or (meta.get("seed") or {}).get("description")
                or meta.get("seed_id") or self.claim)


class Workspace:
    def __init__(self, root: str | Path | None = None, ledgers: list[str] | None = None,
                 traceall: list[str] | None = None):
        self.root = Path(root or DEFAULT_WORKSPACE).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        for d in ("views", "exports", "shots", "cache", "notes", "gallery"):
            (self.root / d).mkdir(exist_ok=True)
        cfg_path = self.root / "workspace.json"
        if cfg_path.exists():
            self.config = json.loads(cfg_path.read_text())
        else:
            self.config = {"created": _now(), "sources": {"ledgers": [], "traceall": []}}
            for kind, rel in (("ledgers", "out/ledgers"), ("traceall", "out/traceall")):
                if (ROOT / rel).is_dir():
                    self.config["sources"][kind].append(str(ROOT / rel))
        changed = not cfg_path.exists()
        for kind, extra in (("ledgers", ledgers), ("traceall", traceall)):
            for p in extra or []:
                p = str(Path(p).resolve())
                if p not in self.config["sources"][kind]:
                    self.config["sources"][kind].append(p)
                    changed = True
        # the workspace's own output folders (written by explorer jobs, docs/design/EXPLORER_PHASE2.md) are always
        # sources, listed by relative path, and read before the others, so a re-trace replaces an older trace
        for kind in OWN_SOURCES:
            if kind not in self.config["sources"][kind]:
                self.config["sources"][kind].insert(0, kind)
                changed = True
        if changed:
            cfg_path.write_text(json.dumps(self.config, indent=2) + "\n")
        self._lock = threading.RLock()
        self._loaded: OrderedDict[tuple, Loaded] = OrderedDict()
        self._index: dict[str, dict] | None = None
        self._rowcache_path = self.root / "cache" / "claim_rows.json"
        try:
            self._rowcache = json.loads(self._rowcache_path.read_text())
        except (OSError, json.JSONDecodeError):
            self._rowcache = {}

    # ------------------------------------------------------------------ paths

    def _resolve(self, p: str) -> Path:
        q = Path(p)
        return q if q.is_absolute() else (self.root / q).resolve()

    def view_dir(self, swarm: str, claim: str | None) -> Path:
        return self.root / "views" / swarm / (claim or "_swarm")

    def log_recipe(self, command: list[str] | str, note: str = "") -> None:
        cmd = command if isinstance(command, str) else " ".join(shlex.quote(c) for c in command)
        with open(self.root / "recipe.log", "a") as f:
            f.write(f"{_now()}  {cmd}" + (f"   # {note}" if note else "") + "\n")

    # ------------------------------------------------------------------ index

    def index(self) -> dict[str, dict]:
        """{swarm: {"swarm", "label", "family", "meta", "claims": {claim_id: row}}}, built once."""
        with self._lock:
            if self._index is None:
                self._index = self._build_index()
            return self._index

    def reload(self) -> None:
        with self._lock:
            self._index = None
            self._loaded.clear()

    def _cached_row(self, path: Path, swarm: str, claim: str) -> dict:
        st = path.stat()
        key = str(path)
        c = self._rowcache.get(key)
        if c and c["size"] == st.st_size and c["mtime"] == st.st_mtime:
            return c["row"]
        lo = self.load(swarm, claim, path=path)
        row = lo.row
        self._rowcache[key] = {"size": st.st_size, "mtime": st.st_mtime, "row": row}
        try:
            write_atomic(self._rowcache_path, json.dumps(self._rowcache))
        except OSError:
            pass
        return row

    def _build_index(self) -> dict[str, dict]:
        idx: dict[str, dict] = {}

        def swarm_entry(s: str) -> dict:
            return idx.setdefault(s, {"swarm": s, "label": swarm_label(s), "family": swarm_family(s),
                                      "meta": None, "claims": {}, "paths": {}})

        seen_ta: set[str] = set()  # a swarm's trace-all claims come from one folder only (the first, own first)
        for d in self.config["sources"].get("traceall", []):
            base = self._resolve(d)
            if not base.is_dir():
                continue
            for cj in sorted(base.glob("*/claims.jsonl")):
                try:
                    rows = [json.loads(line) for line in cj.read_text().splitlines() if line.strip()]
                except (OSError, json.JSONDecodeError):
                    continue  # a trace-all still writing its index
                meta = next((r for r in rows if r.get("type") == "meta"), {})
                s = meta.get("swarm") or cj.parent.name
                if EXCLUDED.search(s) or s in seen_ta:
                    continue
                seen_ta.add(s)
                e = swarm_entry(s)
                e["meta"] = {k: meta.get(k) for k in ("source", "family", "created", "settings", "counts", "llm")}
                for r in rows:
                    if r.get("type") != "claim":
                        continue
                    lp = cj.parent / r.get("ledger", f"ledgers/{r['claim_id']}.jsonl")
                    row = {k: v for k, v in r.items() if k not in ("statement_ids", "attached_statement_ids", "type")}
                    row["kind"] = "trace-all"
                    row["has_ledger"] = lp.exists()
                    e["claims"][r["claim_id"]] = row
                    e["paths"][r["claim_id"]] = lp
        for d in self.config["sources"].get("ledgers", []):
            base = self._resolve(d)
            if not base.is_dir():
                continue
            for lp in sorted(base.glob("*.jsonl")):
                try:
                    with open(lp) as f:
                        meta = json.loads(f.readline())
                except (OSError, json.JSONDecodeError):
                    continue
                if meta.get("type") != "meta" or not meta.get("seed_id"):
                    continue
                ds = str(meta.get("dataset") or "")
                if EXCLUDED.search(ds) or EXCLUDED.search(lp.name):
                    continue
                s, cid = swarm_of(ds), meta["seed_id"]
                e = swarm_entry(s)
                if cid in e["claims"]:
                    continue
                e["paths"][cid] = lp
                e["claims"][cid] = None  # filled lazily below
        for s, e in idx.items():
            for cid, row in list(e["claims"].items()):
                if row is None:
                    try:
                        row = dict(self._cached_row(e["paths"][cid], s, cid))
                    except Exception as exc:  # a broken ledger should not take the app down
                        row = {"claim_id": cid, "title": cid, "error": str(exc), "has_ledger": False}
                    row["kind"] = "seeded"
                    row["has_ledger"] = True
                    e["claims"][cid] = row
            # rank: score, then mentions
            ranked = sorted(e["claims"].values(), key=lambda r: (-(r.get("score") or 0), -(r.get("mentions") or 0)))
            for i, r in enumerate(ranked, 1):
                r["swarm_rank"] = i
        return dict(sorted(idx.items(), key=lambda kv: (kv[1]["family"] != "real", kv[0])))

    def swarms(self) -> list[dict]:
        out = []
        for s, e in self.index().items():
            rows = list(e["claims"].values())
            out.append({"swarm": s, "label": e["label"], "family": e["family"],
                        "claims": len(rows), "with_ledger": sum(1 for r in rows if r.get("has_ledger")),
                        "seeded": sum(1 for r in rows if r.get("kind") == "seeded"),
                        "agents": len({a for r in rows for a in r.get("agents") or []}),
                        "first_ts": min((r["first_ts"] for r in rows if r.get("first_ts")), default=None),
                        "last_ts": max((r["last_ts"] for r in rows if r.get("last_ts")), default=None),
                        "meta": e["meta"]})
        return out

    def swarm(self, swarm: str) -> dict:
        e = self.index().get(swarm)
        if not e:
            raise KeyError(f"unknown swarm {swarm!r}")
        return e

    def claim_row(self, swarm: str, claim: str) -> dict:
        e = self.swarm(swarm)
        if claim not in e["claims"]:
            raise KeyError(f"unknown claim {claim!r} in swarm {swarm!r}")
        return e["claims"][claim]

    # ------------------------------------------------------------------ ledgers

    def load(self, swarm: str, claim: str, path: Path | None = None) -> Loaded:
        with self._lock:
            if path is None:
                e = self.swarm(swarm)
                path = e["paths"].get(claim)
                if path is None:
                    raise KeyError(f"unknown claim {claim!r} in swarm {swarm!r}")
                if not Path(path).exists():
                    raise FileNotFoundError(
                        f"the ledger of {claim} is not in this workspace ({path}); regenerate it with "
                        f"`python -m stemma trace-all {swarm}`")
            key = (swarm, claim)
            lo = self._loaded.get(key)
            st = Path(path).stat()
            if lo is not None and lo.stat == (st.st_size, st.st_mtime):
                self._loaded.move_to_end(key)
                return lo
            lo = Loaded(Path(path), swarm, claim)
            lo.cache_dir = self.root / "cache"
            lo.stat = (st.st_size, st.st_mtime)
            if self._index is not None and claim in self._index.get(swarm, {}).get("claims", {}):
                lo.row = self._index[swarm]["claims"][claim]
            if lo.row is None or lo.row.get("kind") == "seeded" or "mentions" not in (lo.row or {}):
                rows = [lo.meta] + lo.mentions + list(lo.edge.values()) + ([lo.reach] if lo.reach else []) + lo.checks
                if not lo.reach:
                    rows.append({"type": "correction_reach", "claim_actors": [], "corrected_actors": [], "relapses": []})
                base = summarise(claim, lo.title(), rows, [])
                base.pop("statement_ids", None)
                base.pop("attached_statement_ids", None)
                base.pop("type", None)
                base["statements"] = None
                if lo.row:
                    base.update({k: v for k, v in lo.row.items() if k in ("kind", "has_ledger", "swarm_rank")})
                lo.row = base
            self._loaded[key] = lo
            while len(self._loaded) > 10:
                self._loaded.popitem(last=False)
            return lo

    def ledger_hash(self, swarm: str, claim: str) -> str | None:
        p = self.swarm(swarm)["paths"].get(claim)
        if not p or not Path(p).exists():
            return None
        return self.load(swarm, claim).hash

    def warm(self, pause: float = 0.02, only: list[tuple[str, str]] | None = None) -> int:
        """Compute the rare-detail markers of every trace that has none cached yet (the one slow first query,
        about a second for the largest trace); run in a background thread when the server starts."""
        done = 0
        for s, c in only or self.all_traces():
            p = self.swarm(s)["paths"][c]
            try:
                h = file_hash(Path(p))
                if (self.root / "cache" / f"markers_{h}.json").exists():
                    continue
                Loaded(Path(p), s, c).markers(self.root / "cache")
                done += 1
            except Exception:
                continue
            time.sleep(pause)
        return done

    def all_traces(self) -> list[tuple[str, str]]:
        """Every (swarm, claim) whose ledger is present."""
        out = []
        for s, e in self.index().items():
            for cid, row in e["claims"].items():
                if row.get("has_ledger"):
                    out.append((s, cid))
        return out

    # ------------------------------------------------------------------ LLM usage

    def log_llm(self, rec: dict) -> None:
        with self._lock, open(self.root / "llm.jsonl", "a") as f:
            f.write(json.dumps({"ts": _now(), **rec}) + "\n")

    def llm_usage(self) -> dict:
        p = self.root / "llm.jsonl"
        tot: dict[str, Any] = {"prompts": 0, "calls": 0, "cached": 0, "notional_usd": 0.0, "by_model": {}, "by_purpose": {}}
        if not p.exists():
            return tot
        for line in p.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            tot["prompts"] += 1
            real = not r.get("cached")
            tot["calls"] += int(real)
            tot["cached"] += int(not real)
            usd = float(r.get("notional_usd") or 0.0) if real else 0.0
            tot["notional_usd"] += usd
            for key, k in (("by_model", r.get("model", "?")), ("by_purpose", r.get("purpose", "?"))):
                d = tot[key].setdefault(k, {"prompts": 0, "calls": 0, "notional_usd": 0.0})
                d["prompts"] += 1
                d["calls"] += int(real)
                d["notional_usd"] = round(d["notional_usd"] + usd, 4)
        tot["notional_usd"] = round(tot["notional_usd"], 4)
        return tot


def default_root() -> Path:
    return Path(os.environ.get("STEMMA_WORKSPACE", str(DEFAULT_WORKSPACE)))


def is_benign(label: str) -> bool:
    return label in BENIGN
