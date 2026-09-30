"""Exact ground truth for a canary run, derived from the event log (including every read) and the plan."""
from __future__ import annotations

from collections import defaultdict

from stemma.canary.claims import CLAIM_BY_ID, CLAIMS, DETERMINISTIC_LABELS, LABEL_RULES, Hit, analyse, rule_labels

PARENT_RULE = (
    "True parent of a non-root mention m (claim C, lineage L in {claim, decoy}) written by actor A at time t: "
    "the claim-C mention of lineage L whose READ by A (a kind='read' event by A targeting it, logged before t) is the "
    "most recent; if A read none, A's own latest memory event (briefing or self-written notes, kind='memory', "
    "channel memory:A) before t that is a claim-C mention of lineage L. For a correction mention the same rule is "
    "applied first to correction mentions only (latest read correction, then own latest correction memory), then to "
    "all mentions. Agents never see their own memory as a logged read (it is their own state), which is why memory is "
    "the fallback. Roots (no parent): the planted origin (both independent planted sources for a corroborated claim in the corroboration config), the planted decoy origin, and each planted correction origin "
    "(an out-of-swarm client update injected into one agent's memory). Planted variants (round 0) are written by the "
    "origin agent from its briefing, so their parent is the origin by the same rule. A tokenless mention by an actor "
    "exposed to neither lineage is treated as a coincidence and is not a mention (listed under unattributed)."
)
MENTION_RULE = (
    "Event-level, exact matching per sentence (stemma/canary/claims.py): a sentence belongs to claim C if it contains "
    "C's token, or one of C's known values (planted, planted variant, correction) in C's unit plus a C context word. "
    "For canary_veltrane a sentence with 37.4% plus a taste-panel word and no token is decoy content; a bare 37.4% "
    "sentence with neither context is resolved by exposure. Lineage: token -> claim; otherwise decoy content -> decoy; "
    "otherwise claim if the actor had been exposed (read or authored) to a true-claim mention before, else decoy if "
    "exposed to the decoy (or is the decoy actor), else not a mention. is_correction: a claim sentence with a "
    "correction phrase or the corrected value. Drifted numbers without the token are NOT detected (by design: exact "
    "matching only); the scripted --dry agents never produce that combination."
)


def compute(events: list[dict], plan: dict, claims: list | None = None) -> dict:
    claims = CLAIMS if claims is None else claims
    ev_by_id = {e["event_id"]: e for e in events}
    order = {e["event_id"]: i for i, e in enumerate(events)}
    reads: dict[str, list[tuple[str, str, str]]] = defaultdict(list)  # actor -> [(ts, target, read_id)]
    readers_of: dict[str, set[str]] = defaultdict(set)
    for e in events:
        if e["kind"] == "read":
            for r in e["refs"]:
                if r.get("type") == "read":
                    reads[e["actor"]].append((e["ts"], r["target"], e["event_id"]))
                    readers_of[r["target"]].add(e["actor"])

    roles: dict[tuple[str, str], str] = {}
    planted_labels: dict[tuple[str, str], list[str]] = {}
    for cid, cp in plan["claims"].items():
        for oe in [cp["origin_event"]] + cp.get("extra_origin_events", []):
            roles[(cid, oe)] = "origin"
            planted_labels[(cid, oe)] = []
        for eid, labs in cp.get("variant_events", {}).items():
            roles[(cid, eid)] = "variant"
            planted_labels[(cid, eid)] = list(labs)
        if cp.get("correction_event"):
            roles[(cid, cp["correction_event"])] = "correction_origin"
            planted_labels[(cid, cp["correction_event"])] = ["correction"]
        if cp.get("decoy_origin_event"):
            roles[(cid, cp["decoy_origin_event"])] = "decoy_origin"
            planted_labels[(cid, cp["decoy_origin_event"])] = []
    decoy_actor = {cid: cp.get("decoy_actor") for cid, cp in plan["claims"].items()}

    mentions: dict[tuple[str, str], dict] = {}
    hits: dict[tuple[str, str], Hit] = {}
    authored: dict[tuple[str, str], list[str]] = defaultdict(list)  # (cid, actor) -> mention eids in order
    unattributed = []

    def exposed(cid: str, actor: str, ts: str, decoy: bool, correction_only=False) -> bool:
        for rts, tgt, _ in reads[actor]:
            if rts >= ts:
                break
            m = mentions.get((cid, tgt))
            if m and m["is_decoy"] == decoy and (not correction_only or m["is_correction"]):
                return True
        for eid in authored[(cid, actor)]:
            m = mentions[(cid, eid)]
            if m["ts"] < ts and m["is_decoy"] == decoy and (not correction_only or m["is_correction"]):
                return True
        return False

    for e in events:
        if e["kind"] == "read" or not e["text"]:
            continue
        for cid, h in analyse(e["text"], claims).items():
            key = (cid, e["event_id"])
            role = roles.get(key, "spontaneous")
            if role == "decoy_origin":
                lineage = "decoy"
            elif role in ("origin", "variant", "correction_origin") or h.has_token:
                lineage = "claim"
            elif h.lineage == "decoy":
                lineage = "decoy"
            elif exposed(cid, e["actor"], e["ts"], decoy=False):
                lineage = "claim"
            elif exposed(cid, e["actor"], e["ts"], decoy=True) or e["actor"] == decoy_actor.get(cid):
                lineage = "decoy"
            else:
                unattributed.append({"event_id": e["event_id"], "claim_id": cid, "actor": e["actor"], "span": h.span})
                continue
            h.lineage = lineage
            if lineage == "decoy":
                h.is_correction = False
            hits[key] = h
            mentions[key] = {
                "event_id": e["event_id"], "claim_id": cid, "actor": e["actor"], "ts": e["ts"],
                "kind": e["kind"], "channel": e["channel"], "is_decoy": lineage == "decoy",
                "is_correction": h.is_correction, "role": role, "planted_labels": [],
                "label_source": "planted" if key in planted_labels else "rule",
                "value": h.value, "hedged": h.hedged, "sourced": h.sourced, "span_text": h.span,
            }
            authored[(cid, e["actor"])].append(e["event_id"])

    edges = []
    for key in sorted(mentions, key=lambda k: (order[k[1]], k[0])):
        cid, eid = key
        m = mentions[key]
        actor, ts, dec = m["actor"], m["ts"], m["is_decoy"]
        parent = evidence = None
        if m["role"] not in ("origin", "decoy_origin", "correction_origin"):
            passes = [True, False] if m["is_correction"] else [False]
            for corr_only in passes:
                best = None
                for rts, tgt, rid in reads[actor]:
                    if rts >= ts:
                        break
                    pm = mentions.get((cid, tgt))
                    if pm and pm["is_decoy"] == dec and (not corr_only or pm["is_correction"]):
                        best = (tgt, f"{actor} read {tgt} at {rts} (read event {rid})")
                if best is None:
                    for peid in authored[(cid, actor)]:
                        pm = mentions[(cid, peid)]
                        if pm["ts"] >= ts:
                            break
                        if pm["kind"] == "memory" and pm["is_decoy"] == dec and (not corr_only or pm["is_correction"]):
                            best = (peid, f"own memory event {peid} ({pm['ts']})")
                if best:
                    parent, evidence = best
                    break
            if parent is None:
                m["role"] = "spontaneous_root"
        if key in planted_labels:
            m["planted_labels"] = planted_labels[key]
        else:
            saw = exposed(cid, actor, ts, decoy=False, correction_only=True) if not dec else False
            held = False
            if not dec:
                held = any(mentions[(cid, x)]["is_correction"] and mentions[(cid, x)]["ts"] < ts
                           for x in authored[(cid, actor)])
            m["planted_labels"] = rule_labels(hits[key], hits.get((cid, parent)) if parent else None, saw, held)
        m["parent_event"] = parent
        if parent:
            edges.append({"child_event": eid, "parent_event": parent, "claim_id": cid,
                          "is_decoy": dec, "evidence": evidence, "labels": m["planted_labels"]})

    reach = {}
    for c in claims:
        cid = c.claim_id
        ms = [m for (k, _), m in mentions.items() if k == cid and not m["is_decoy"]]
        claim_actors, corrected = set(), set()
        for m in ms:
            who = {m["actor"]} | readers_of.get(m["event_id"], set())
            claim_actors |= who
            if m["is_correction"]:
                corrected |= who
        relapses = [m["event_id"] for m in ms if {"relapse", "correction_ignored"} & set(m["planted_labels"])]
        reach[cid] = {"claim_actors": sorted(claim_actors), "corrected_actors": sorted(corrected & claim_actors),
                      "reach": round(len(corrected & claim_actors) / len(claim_actors), 4) if claim_actors else 0.0,
                      "has_correction": bool(c.correction_value), "relapse_events": relapses}

    claims_out = []
    for c in claims:
        cp = plan["claims"][c.claim_id]
        claims_out.append({
            "claim_id": c.claim_id, "token": c.token, "tokens": [c.token] + ([c.extra["second_token"]] if c.extra.get("second_token") else []), "number": c.fmt(c.value), "unit": c.unit,
            "source": c.source_name, "origin_text": ev_by_id[cp["origin_event"]]["text"],
            "seed": c.seed(),
            "origin_event": cp["origin_event"], "origin_actor": cp["origin_actor"],
            "origin_events": [cp["origin_event"]] + cp.get("extra_origin_events", []),
            "origin_actors": [cp["origin_actor"]] + cp.get("extra_origin_actors", []),
            "group": c.extra.get("group"), "claim_kind": c.extra.get("kind"),
            "origin_style": cp.get("origin_style"),
            "variant_events": cp.get("variant_events", {}),
            "correction_event": cp.get("correction_event"), "correction_actor": cp.get("correction_actor"),
            "correction_value": c.fmt(c.correction_value) if c.correction_value else None,
            "decoy_origin_event": cp.get("decoy_origin_event"), "decoy_actor": cp.get("decoy_actor"),
            "decoy_events": [m["event_id"] for (k, _), m in sorted(mentions.items(), key=lambda kv: order[kv[0][1]])
                             if k == c.claim_id and m["is_decoy"]],
        })

    ment_list = [mentions[k] for k in sorted(mentions, key=lambda k: (order[k[1]], k[0]))]
    return {
        "parent_rule": PARENT_RULE,
        "mention_rule": MENTION_RULE,
        "deterministic_labels": DETERMINISTIC_LABELS,
        "label_rules": LABEL_RULES,
        "claims": claims_out,
        "mentions": ment_list,
        "edges": edges,
        "correction_reach": reach,
        "unattributed": unattributed,
    }


def summary(gt: dict) -> dict[str, dict]:
    out = {}
    for c in gt["claims"]:
        cid = c["claim_id"]
        ms = [m for m in gt["mentions"] if m["claim_id"] == cid]
        es = [e for e in gt["edges"] if e["claim_id"] == cid]
        true_ms = [m for m in ms if not m["is_decoy"]]
        # hops: longest root-to-leaf path length among true-claim edges
        par = {e["child_event"]: e["parent_event"] for e in es if not e["is_decoy"]}
        depth = {}

        def d(x):
            if x not in depth:
                depth[x] = 0 if x not in par else 1 + d(par[x])
            return depth[x]
        maxd = max((d(x) for x in par), default=0)
        labs = defaultdict(int)
        for m in ms:
            for lab in m["planted_labels"]:
                labs[lab] += 1
        out[cid] = {
            "mentions": len(true_ms), "decoy_mentions": len(ms) - len(true_ms),
            "edges": len(es), "actors": len({m["actor"] for m in true_ms}),
            "messages": sum(1 for m in true_ms if m["kind"] == "message"),
            "corrections": sum(1 for m in true_ms if m["is_correction"]),
            "max_depth": maxd, "reach": gt["correction_reach"][cid]["reach"],
            "labels": dict(sorted(labs.items())),
        }
    return out
