"""LLM-chosen views and the checks before a view is saved (Q7_EXPLORER.md, sections 5 and 6).

The model never sees raw logs: it gets the deterministic trace profile (or, for a question, the profile plus a
compact digest of per-actor facts), the component catalogue and the filter vocabulary, and returns a view
specification. Before it is saved the specification passes, in order:

1. schema: components, queries, filters and options exist and are valid (one repair round with the errors);
2. data: every component's query runs and returns a sensible amount; named agents, channels and mentions exist;
3. provenance: every anchor in a takeaway resolves, every number is in the data, every quote is literal
   (one rewrite round, then the takeaway is dropped, never shown unchecked);
4. render: the view is drawn headless; every component must render, and every anchor drawn must resolve;
5. critique: a larger model reads the screenshot against fixed criteria; one revision round, re-checked 1 to 4.

A view that fails falls back to the fixed layout (the failed attempt is kept under views/<swarm>/<claim>/failed/).
All calls go through `claude -p` (`stemma.llm`: no tools, no thinking, cached by prompt hash).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import time
import uuid
from collections import Counter
from pathlib import Path

from stemma import llm, progress
from stemma.explorer import queries as Q
from stemma.explorer import store
from stemma.explorer.profile import profile
from stemma.explorer.provenance import check_takeaway, split_anchor_lists
from stemma.explorer.specs import CATALOGUE, check_schema, describe_catalogue, view_id
from stemma.explorer.workspace import Workspace, write_atomic

MODEL_DEFAULT = os.environ.get("STEMMA_VIEW_MODEL", "haiku")      # routine view choice
MODEL_QUESTION = os.environ.get("STEMMA_ASK_MODEL", "sonnet")     # open questions
MODEL_CRITIC = os.environ.get("STEMMA_CRITIC_MODEL", "sonnet")    # critique of the screenshot
SYSTEM = ("You design views for the Stemma explorer, a tool for researchers tracing how claims spread between AI agents. "
          "You choose and configure components from a fixed library; you never write code. "
          "Reply with one JSON object only, no prose, no code fences.")
CRITIC_SYSTEM = ("You review rendered research views for the Stemma explorer against fixed criteria. "
                 "Reply with one JSON object only, no prose, no code fences.")
MAX_ROWS = {"lineage_tree": 2500, "swimlanes": 3000, "message_table": 5000, "chart": 3000}


class Fallback(Exception):
    pass


# ----------------------------------------------------------------------------------------------- LLM calls


def _call(ws: Workspace, prompt: str, model: str, purpose: str, system: str = SYSTEM) -> dict:
    k = llm._key(model, system, prompt)
    cached = (llm.CACHE_DIR / k[:2] / f"{k}.json").exists()
    tag = f"explorer:{purpose}:{uuid.uuid4().hex[:8]}"
    t0 = time.time()
    try:
        out = llm.complete(prompt, model=model, system=system, purpose=tag, want_json=True)
    finally:
        recs = [r for r in llm.CALLS if r.get("purpose") == tag]
        ws.log_llm({"purpose": purpose, "model": model, "cached": cached and not recs, "calls": len(recs),
                    "notional_usd": round(sum(r.get("notional_usd") or 0 for r in recs), 6),
                    "seconds": round(time.time() - t0, 2), "prompt_hash": k[:16]})
    if not isinstance(out, dict):
        raise ValueError("the model did not return a JSON object")
    return out


def _call_image(ws: Workspace, prompt: str, png: Path, model: str, purpose: str) -> dict:
    """`claude -p` with an image: stream-json input, tools off, no thinking; cached by prompt and image hash."""
    img = png.read_bytes()
    k = hashlib.sha256(json.dumps([model, CRITIC_SYSTEM, prompt, hashlib.sha256(img).hexdigest()]).encode()).hexdigest()
    cp = llm.CACHE_DIR / k[:2] / f"{k}.json"
    if cp.exists():
        ws.log_llm({"purpose": purpose, "model": model, "cached": True, "calls": 0, "notional_usd": 0, "prompt_hash": k[:16]})
        progress.emit("llm", model=model, purpose=f"explorer:{purpose}", cached=True, notional_usd=0.0)
        return llm.extract_json(json.loads(cp.read_text())["result"])
    if os.environ.get("STEMMA_LLM_OFFLINE"):
        raise llm.LLMError("offline mode and no cached result")
    msg = {"type": "user", "message": {"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(img).decode()}},
        {"type": "text", "text": prompt}]}}
    cmd = ["claude", "-p", "--model", llm.MODELS.get(model, model), "--tools", "", "--input-format", "stream-json",
           "--output-format", "stream-json", "--verbose", "--system-prompt", CRITIC_SYSTEM]
    env = {**os.environ, "MAX_THINKING_TOKENS": os.environ.get("STEMMA_THINKING_TOKENS", "0")}
    last = None
    for attempt in range(3):
        t0 = time.time()
        with llm._SEM:
            proc = subprocess.run(cmd, input=json.dumps(msg) + "\n", capture_output=True, text=True, timeout=300, env=env)
        res, init_model = None, None
        for line in proc.stdout.splitlines():
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("type") == "system" and d.get("model"):
                init_model = d["model"]  # the model answering; modelUsage also lists a small internal Haiku call
            if d.get("type") == "result":
                res = d
        if not res:
            last = (proc.stderr or proc.stdout)[-300:]
            time.sleep(5 * (attempt + 1))
            continue
        u = res.get("usage") or {}
        models = [init_model] if init_model else []
        llm.log_cost({"purpose": f"explorer:{purpose}", "model": model, "resolved_model": models[0] if models else None,
                      "input_tokens": u.get("input_tokens", 0), "cache_read_input_tokens": u.get("cache_read_input_tokens", 0),
                      "cache_creation_input_tokens": u.get("cache_creation_input_tokens", 0),
                      "output_tokens": u.get("output_tokens", 0), "notional_usd": res.get("total_cost_usd"), "cost": "plan",
                      "seconds": round(time.time() - t0, 2), "is_error": res.get("is_error", False)})
        ws.log_llm({"purpose": purpose, "model": model, "resolved_model": models[0] if models else None, "cached": False,
                    "calls": 1, "notional_usd": res.get("total_cost_usd") or 0, "seconds": round(time.time() - t0, 2),
                    "prompt_hash": k[:16]})
        if res.get("is_error"):
            last = str(res.get("result"))[:300]
            time.sleep(10 * (attempt + 1))
            continue
        try:
            parsed = llm.extract_json(res.get("result", ""))
        except llm.LLMError as e:
            last = str(e)
            continue
        cp.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(cp, json.dumps({"model": model, "prompt": prompt[:2000], "result": res.get("result", "")}))
        return parsed
    raise llm.LLMError(f"image critique failed: {last}")


# ----------------------------------------------------------------------------------------------- prompts


def _digest(lo) -> dict:
    """Per-actor facts for questions: compact, with anchors, so answers can cite and be checked."""
    reach = lo.reach or {}
    corrected = set(reach.get("corrected_actors") or [])
    first: dict[str, dict] = {}
    count = Counter()
    for m in lo.mentions:
        count[m["actor"]] += 1
        first.setdefault(m["actor"], m)
    corr = {}
    for c in sorted((c for c in lo.corrections if c in lo.m), key=lambda c: lo.m[c].get("ts") or ""):
        corr.setdefault(lo.m[c]["actor"], c)
    rel = Counter(r["actor"] for r in reach.get("relapses") or [] if isinstance(r, dict))
    first_rel = {}
    for r in sorted((r for r in reach.get("relapses") or [] if isinstance(r, dict) and r.get("mention_id") in lo.m),
                    key=lambda r: r.get("ts") or ""):
        first_rel.setdefault(r["actor"], r["mention_id"])
    actors = []
    for a in lo.actors[:40]:
        m = first[a]
        row = {"actor": a, "mentions": count[a], "first": "m:" + m["mention_id"], "first_ts": m.get("ts"),
               "reached_by_correction": a in corrected if lo.corrections else None, "relapses": rel.get(a, 0)}
        if a in corr:
            row["first_correction"] = "m:" + corr[a]
            row["first_correction_ts"] = lo.m[corr[a]].get("ts")
        if a in first_rel:
            row["first_relapse"] = "m:" + first_rel[a]
            row["first_relapse_ts"] = lo.m[first_rel[a]].get("ts")
        actors.append(row)
    checks = [{"anchor": "m:" + c["mention_id"], "type": c.get("check_type"), "actor": lo.m[c["mention_id"]]["actor"],
               "ts": lo.m[c["mention_id"]].get("ts")} for c in lo.checks[:12] if c.get("mention_id") in lo.m]
    mk = [{"value": r["value"], "carriers": [{"actor": c["actor"], "ts": c["ts"], "anchor": "m:" + c["mention_id"]}
                                             for c in r["carriers"][:8]]} for r in Q.q_markers(lo)["rows"][:5]]
    channels = Counter(m.get("channel") for m in lo.mentions)
    return {"actors": actors, "checks": checks, "markers": mk, "channels": dict(channels.most_common(12))}


RULES = """Rules for the view:
- 3 to 8 components; start with stat_tiles or a takeaway; put the component that answers the question (or shows the trace's story) first after them.
- Open on what the profile's "shape" says matters: relapse_after_full_reach -> reach_matrix; multiple_independent_roots -> corroboration; hedge_loss -> hardening_ladder; large -> aggregates first, and swimlanes with options.focus "key_hops" rather than a full lineage_tree; inferred_exposure -> say so in the takeaway and lead with views that do not depend on exact sources (reach_matrix, change_strip, marker_trail) before sources_panel.
- lineage_tree only when the trace has at most 400 mentions (or use options.focus "key_hops").
- Use filters only from the vocabulary; agents and channels must be names that appear in the data.
- Give each component a short "title" that says what it shows for this claim (a question or a finding, under 70 characters).
Rules for the takeaway (component "takeaway", field "text"):
- 2 to 4 plain sentences, British English, no em dashes, no hype.
- Every sentence cites at least one anchor in square brackets, copied exactly from the data given, e.g. [m:abc:123] or [e:abc:123].
- Every number must appear in the data given (counts, shares as percentages, figures from the excerpts); write numbers as digits.
- A time is written HH:MM (with the day, e.g. 10 Jun 18:12, when the trace spans several days) and must be the time of a mention you cite in that sentence.
- Quote only words that appear in an excerpt given, inside double quotes.
Output: {"title": str, "why": "one sentence: why this layout for this trace", "layout": [{"component": str, "query": str?, "filter": {}?, "options": {}?, "title": str?, "text": str? (takeaway only)}]}"""


def _default_prompt(prof: dict) -> str:
    return ("Choose the default view for one traced claim. You see its deterministic trace profile, not the data.\n\n"
            f"Components:\n{describe_catalogue()}\n\n{RULES}\n\nTrace profile:\n{json.dumps(prof, indent=1)}")


def _question_prompt(prof: dict, digest: dict, question: str, focus: dict | None) -> str:
    f = f"\n\nThe question is about this element:\n{json.dumps(focus, indent=1)}" if focus else ""
    return ("A researcher asked a question about one traced claim. Build a view that answers it: pick the components and "
            "filters that show the answer, and a takeaway that answers in words. If the data cannot answer it, say so "
            "plainly in the takeaway and show the closest evidence.\n\n"
            f"Question: {question}{f}\n\nComponents:\n{describe_catalogue()}\n\n{RULES}\n\n"
            f"Trace profile:\n{json.dumps(prof, indent=1)}\n\nPer-actor facts and other details:\n{json.dumps(digest, indent=1)}")


def _swarm_digest(ws: Workspace, swarm: str) -> dict:
    rows = Q.q_claims(ws, swarm)["rows"]
    keep = ("claim_id", "title", "kind", "score", "n_reached", "mentions", "hops", "corrections", "correction_reach",
            "relapses", "unbacked_verifications", "independent_sources", "signals", "first_ts", "has_ledger")
    return {"swarm": swarm, "claims_total": len(rows), "agents": Q.q_agents(ws, swarm)["rows"][:30],
            "top_claims": [{**{k: r.get(k) for k in keep}, "anchor": "c:" + r["claim_id"],
                            "labels": dict(list((r.get("labels") or {}).items())[:6])} for r in rows[:40]]}


def _swarm_question_prompt(digest: dict, question: str) -> str:
    return ("A researcher asked a question about a whole swarm. Build a swarm-level view that answers it (components "
            "that work in swarm views: stat_tiles, takeaway, claim_table, agent_profile, chart over claims or agents). "
            "Cite claims with anchors like [c:claim_0046].\n\n"
            f"Question: {question}\n\nComponents:\n{describe_catalogue()}\n\n{RULES}\n\nSwarm digest:\n{json.dumps(digest, indent=1)}")


# ----------------------------------------------------------------------------------------------- checks


def check_data(ws: Workspace, spec: dict) -> list[str]:
    """Check 2: each query runs and returns a sensible amount; names in filters and options exist."""
    errs = []
    fo = spec["for"]
    swarm, claim = fo["swarm"], fo.get("claim")
    lo = ws.load(swarm, claim) if claim else None
    known_agents = set(lo.actors) if lo else {a for r in ws.swarm(swarm)["claims"].values() for a in r.get("agents") or []}
    known_channels = {m.get("channel") for m in lo.mentions} if lo else set()
    for i, it in enumerate(spec["layout"]):
        comp, qn = it["component"], it.get("query")
        where = f"layout[{i}] ({comp})"
        f = Q.merge_filters(spec.get("filter"), it.get("filter"))
        bad = [a for a in f.get("agents") or [] if a not in known_agents]
        if bad:
            errs.append(f"{where}: unknown agents {bad}")
        if lo and f.get("channels"):
            badc = [c for c in f["channels"] if c not in known_channels]
            if badc:
                errs.append(f"{where}: unknown channels {badc}")
        if comp == "sources_panel" and (it.get("options") or {}).get("mention"):
            mid = it["options"]["mention"]
            if mid.startswith(("m:", "e:")):
                it["options"]["mention"] = mid = mid.split(":", 1)[1]
            if lo and mid not in lo.m:
                errs.append(f"{where}: unknown mention {mid!r}")
                continue
        if not qn or comp == "stat_tiles":
            continue
        try:
            params = {}
            if comp == "sources_panel" and (it.get("options") or {}).get("mention"):
                params["mention"] = it["options"]["mention"]
            res = Q.run(ws, qn, swarm, claim if qn not in Q.SWARM_QUERIES else None, f, **params)
        except Exception as exc:
            errs.append(f"{where}: query {qn} failed: {exc}")
            continue
        n = len(res["rows"])
        if comp in ("coverage",):
            continue
        if comp == "corroboration":
            n = len(res["meta"].get("roots") or [])
        if comp == "change_strip":
            n = sum(1 for r in res["rows"] if r["mutations"] or (it.get("options") or {}).get("include_benign"))
        if comp == "hardening_ladder" and (it.get("options") or {}).get("chain", "main") == "main":
            ids = {r["mention_id"] for r in res["rows"]}
            n = sum(1 for x in res["meta"].get("main_chain") or [] if x in ids)
        if n == 0:
            errs.append(f"{where}: query {qn} returns nothing with these filters; drop the component or change the filter")
        elif n > MAX_ROWS.get(comp, 10**6):
            errs.append(f"{where}: {n} rows is too many for {comp}; filter it or use focus key_hops")
    return errs


def check_provenance(ws: Workspace, spec: dict, prof: dict | None) -> tuple[list[str], list[int]]:
    fo = spec["for"]
    lo = ws.load(fo["swarm"], fo["claim"]) if fo.get("claim") else None
    problems, failing = [], []
    spec["_provenance"] = []
    for i, it in enumerate(spec["layout"]):
        if it.get("component") == "takeaway":
            it["text"] = split_anchor_lists(it.get("text") or "")
            r = check_takeaway(it.get("text") or "", ws, fo["swarm"], lo, prof)
            spec["_provenance"].append({"layout": i, "ok": r["ok"], "anchors": r["anchors"], "numbers": r["numbers"],
                                        "quotes": r["quotes"]})
            if not r["ok"]:
                failing.append(i)
                problems += [f"takeaway layout[{i}]: {p}" for p in r["problems"]]
    return problems, failing


def render_check(ws: Workspace, app, spec: dict, shot: Path) -> dict:
    from stemma.explorer.render import shared
    did = "draft-" + uuid.uuid4().hex[:10]
    app.drafts[did] = {**spec, "id": did}
    fo = spec["for"]
    url = f"{app.base_url}/#/s/{fo['swarm']}" + (f"/c/{fo['claim']}" if fo.get("claim") else "") + f"/v/{did}?render=1"
    try:
        info = shared().render(url, shot)
    finally:
        app.drafts.pop(did, None)
    problems = []
    if not info.get("ready"):
        problems.append(f"did not render: {info.get('error')}")
    for c in info.get("components") or []:
        if c.get("status") == "error":
            problems.append(f"{c['component']} failed to render: {c.get('message')}")
        elif c.get("status") == "empty":
            problems.append(f"{c['component']} rendered empty")
    if info.get("unresolved"):
        problems.append(f"{len(info['unresolved'])} anchors drawn do not resolve: {info['unresolved'][:5]}")
    info["problems"] = problems
    return info


CRITERIA = """Note: wide panels (lineage tree, swimlanes, change strip, reach matrix) scroll horizontally inside their card when the trace is long; content beyond the right edge is reachable by scrolling and is not clipped. Judge what is visible.
Criteria:
1. Answers the question (or, for a default view, tells this claim's story: where it started, how it spread and changed, whether corrections reached people).
2. Readable: labels legible, nothing overlapping badly, a sensible order (the answer near the top).
3. Nothing empty, broken or clipped.
4. No misleading emphasis: the takeaway matches what the components show; no claim stronger than the data.
Reply: {"verdict": "pass" | "revise", "findings": [{"component": <index in layout or null>, "severity": "high" | "low", "problem": str, "fix": str}]}
Use "revise" only for high-severity findings that a different choice of components, filters, options or titles would fix."""


def critique(ws: Workspace, spec: dict, shot: Path, purpose: str, question: str | None) -> dict:
    lay = [{"i": i, "component": it["component"], "title": it.get("title"), "filter": it.get("filter"), "options": it.get("options"),
            "text": it.get("text")} for i, it in enumerate(spec["layout"])]
    prompt = (f"This is a screenshot of a Stemma explorer view.\nView title: {spec.get('title')}\n"
              + (f"Question it should answer: {question}\n" if question else "Purpose: the default view of a traced claim.\n")
              + f"Layout:\n{json.dumps(lay, indent=1)}\n\n{CRITERIA}")
    return _call_image(ws, prompt, shot, MODEL_CRITIC, f"critique:{purpose}")


# ----------------------------------------------------------------------------------------------- pipeline


def _normalise(spec: dict, swarm: str, claim: str | None, ledger_hash: str | None) -> dict:
    spec = {k: v for k, v in spec.items() if k in ("title", "why", "layout", "filter")}
    spec["for"] = {"swarm": swarm, "claim": claim, "ledger_hash": ledger_hash}
    if isinstance(spec.get("layout"), list):
        spec["layout"] = [dict(it) for it in spec["layout"] if isinstance(it, dict)]
    if not spec.get("filter"):
        spec.pop("filter", None)
    return spec


def check_spec(ws: Workspace, app, spec: dict, prof: dict | None, stage, log: list[str], model: str, prompt: str,
               purpose: str, shot: Path) -> dict:
    """Checks 1 to 4 with one repair round for schema/data and one rewrite round for takeaways. Returns the
    checked spec or raises Fallback."""
    fo = spec["for"]
    stage("Checking the specification")
    errs = check_schema(spec)
    if not errs:
        stage("Checking data")
        errs = check_data(ws, spec)
    if errs:
        log.append("schema/data: " + "; ".join(errs))
        stage("Revising", f"{len(errs)} problem(s)")
        fixed = _call(ws, prompt + "\n\nYour previous answer:\n" + json.dumps({k: spec.get(k) for k in ("title", "why", "layout", "filter")})
                      + "\n\nIt failed these checks; return a corrected JSON object:\n- " + "\n- ".join(errs), model, f"{purpose}:repair")
        spec = _normalise(fixed, fo["swarm"], fo.get("claim"), fo.get("ledger_hash"))
        errs = check_schema(spec) or check_data(ws, spec)
        if errs:
            log.append("after repair: " + "; ".join(errs))
            raise Fallback("; ".join(errs[:3]))
    log.append("schema: ok")
    log.append("data: ok")
    stage("Checking provenance")
    problems, failing = check_provenance(ws, spec, prof)
    dropped = False
    if problems:
        log.append("provenance: " + "; ".join(problems))
        stage("Revising", "rewriting the takeaway")
        texts = {i: spec["layout"][i].get("text") for i in failing}
        valid = [n.get(k) for n in (prof or {}).get("notable", []) for k in ("anchor", "edge") if n.get(k)][:16]
        hint = ("\nAn anchor is written in square brackets with its prefix, exactly as given, for example ["
                + "], [".join(valid[:3]) + "]; a bare claim id such as [claim_0046] is not an anchor. Anchors you may use: "
                + ", ".join(valid)) if valid else ""
        fixed = _call(ws, prompt + "\n\nYour takeaway text(s) failed the provenance check. Rewrite each so that every anchor "
                      "is copied from the data, every sentence with a number cites one, every number is in the data and every "
                      "quote is literal; drop anything you cannot support." + hint + "\nTexts: " + json.dumps(texts)
                      + "\nProblems:\n- " + "\n- ".join(problems)
                      + '\nReturn {"texts": {"<index>": "<new text>"}}', model, f"{purpose}:rewrite")
        new = fixed.get("texts") if isinstance(fixed.get("texts"), dict) else {}
        for i in failing:
            t = new.get(str(i)) or new.get(i)
            if isinstance(t, str) and t.strip():
                spec["layout"][i]["text"] = t
        problems, failing = check_provenance(ws, spec, prof)
        if problems:
            log.append("after rewrite: " + "; ".join(problems) + " -> takeaway dropped")
            spec["layout"] = [it for i, it in enumerate(spec["layout"]) if i not in set(failing)]
            dropped = True
            if not spec["layout"]:
                raise Fallback("nothing left after dropping the takeaway")
    log.append("provenance: ok" + (" (takeaway dropped)" if dropped else ""))
    stage("Rendering headless")
    info = render_check(ws, app, spec, shot)
    if info["problems"]:
        log.append("render: " + "; ".join(info["problems"]))
        raise Fallback("render: " + "; ".join(info["problems"][:3]))
    log.append(f"render: ok ({len(info.get('anchors') or [])} anchors, all resolve; ready in {info.get('seconds_to_ready')} s)")
    spec["_render"] = {"anchors": len(info.get("anchors") or []), "seconds_to_ready": info.get("seconds_to_ready"),
                       "screenshot": str(shot.relative_to(ws.root)) if shot.is_relative_to(ws.root) else str(shot)}
    spec["_dropped"] = dropped
    return spec


def run_pipeline(ws: Workspace, app, swarm: str, claim: str | None, prompt: str, model: str, kind: str, stage,
                 question: str | None = None, prof: dict | None = None) -> dict:
    lo = ws.load(swarm, claim) if claim else None
    log: list[str] = []
    purpose = kind
    stage("Choosing components", model)
    raw = _call(ws, prompt, model, f"{purpose}:spec")
    spec = _normalise(raw, swarm, claim, lo.hash if lo else None)
    shots = ws.root / "shots" / swarm / (claim or "_swarm")
    base = uuid.uuid4().hex[:8]
    t0 = time.time()
    try:
        spec = check_spec(ws, app, spec, prof, stage, log, model, prompt, purpose, shots / f"{base}-1.png")
        stage("Critique", MODEL_CRITIC)
        crit = critique(ws, spec, ws.root / spec["_render"]["screenshot"] if not Path(spec["_render"]["screenshot"]).is_absolute()
                        else Path(spec["_render"]["screenshot"]), purpose, question)
        findings = [f for f in crit.get("findings") or [] if isinstance(f, dict)]
        log.append(f"critique: {crit.get('verdict')} ({len(findings)} finding(s))")
        revised = False
        if crit.get("verdict") == "revise" and any(f.get("severity") == "high" for f in findings):
            stage("Revising", "after critique")
            rev = _call(ws, prompt + "\n\nYour view:\n" + json.dumps({k: spec.get(k) for k in ("title", "why", "layout", "filter")})
                        + "\n\nA reviewer looked at the rendered view and found:\n" + json.dumps(findings, indent=1)
                        + "\nReturn the revised JSON object.", model, f"{purpose}:revise")
            rspec = _normalise(rev, swarm, claim, lo.hash if lo else None)
            try:
                spec = check_spec(ws, app, rspec, prof, stage, log, model, prompt, purpose, shots / f"{base}-2.png")
                revised = True
                log.append("revision: checks 1 to 4 passed")
            except Fallback as exc:
                log.append(f"revision failed its checks ({exc}); keeping the first version")
    except (Fallback, llm.LLMError, ValueError) as exc:
        fail = {"for": {"swarm": swarm, "claim": claim}, "attempt": spec, "log": log, "error": str(exc), "kind": kind,
                "question": question, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        d = ws.view_dir(swarm, claim) / "failed"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{base}.json").write_text(json.dumps(fail, indent=2) + "\n")
        stage("Fell back to the fixed layout", str(exc)[:120])
        return {"fallback": True, "view_id": None if kind == "default" else None, "message": f"Checks failed ({exc}); the fixed layout stays.",
                "log": log}
    rinfo = spec.pop("_render")
    dropped = spec.pop("_dropped")
    prov = spec.pop("_provenance", [])
    spec.update({"kind": kind, "question": question, "pinned": kind == "question",
                 "made_by": {"model": model, "critic": MODEL_CRITIC, "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest()[:16],
                             "revised_after_critique": revised},
                 "checks": {"passed": True, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "log": log,
                            "critique": {"verdict": crit.get("verdict"), "findings": findings}, "takeaway_dropped": dropped, "provenance": prov,
                            "render": rinfo, "seconds": round(time.time() - t0, 1)}})
    saved = store.save(ws, spec)
    stage("Saved", saved["id"])
    return {"view_id": saved["id"], "fallback": False, "log": log}


def default_view(ws: Workspace, app, swarm: str, claim: str, stage=lambda *a: None, force: bool = False,
                 model: str | None = None) -> dict:
    stage("Reading the trace profile")
    if not force:
        cur = store.default_view(ws, swarm, claim)
        if cur.get("kind") == "default":
            stage("Saved", "a checked default already exists")
            return {"view_id": cur["id"], "fallback": False, "existing": True}
    lo = ws.load(swarm, claim)
    prof = profile(lo)
    return run_pipeline(ws, app, swarm, claim, _default_prompt(prof), model or MODEL_DEFAULT, "default", stage, prof=prof)


def ask(ws: Workspace, app, swarm: str, claim: str | None, question: str, anchor: str | None = None,
        stage=lambda *a: None, model: str | None = None) -> dict:
    stage("Reading the trace profile")
    if claim:
        lo = ws.load(swarm, claim)
        prof = profile(lo)
        anchors = set(re.findall(r"\[((?:m|e|ev):[^\]\s]+)\]", question)) | ({anchor} if anchor else set())
        focus = None
        for a in anchors:
            if Q.resolve(lo, a):
                ev = Q.q_evidence(lo, a)
                mm = ev.get("mention") or ev.get("child")
                focus = {"anchor": a, "actor": mm["actor"], "ts": mm["ts"], "excerpt": Q.excerpt(mm.get("span_text") or mm["text"], 300)}
                if ev.get("type") == "edge":
                    focus["parent"] = {"anchor": "m:" + ev["parent"]["mention_id"], "actor": ev["parent"]["actor"], "ts": ev["parent"]["ts"]}
                    focus["labels"] = ev.get("labels")
                break
        dig = _digest(lo)
        prompt = _question_prompt(prof, dig, question, focus)
        prof = {**prof, "digest": dig}  # numbers in an answer may come from the digest too
    else:
        prof = None
        prompt = _swarm_question_prompt(_swarm_digest(ws, swarm), question)
    out = run_pipeline(ws, app, swarm, claim, prompt, model or MODEL_QUESTION, "question", stage, question=question, prof=prof)
    if out.get("fallback"):
        raise RuntimeError(out["message"])
    return out
