"""Build the answer key and the task packs for one held-out swarm from what the generator recorded.

    PYTHONPATH=<stemma checkout> python gen/build.py v2/s1-para

Writes <swarm>/key.json and <swarm>/packs/{reads,noreads}/ (swarm folder in the Hugging Face AI Village layout plus
TASK.md). The key uses only the generator's records (planted items, the agents' structured trace reports, the read
log); no text matching. The noreads pack is the same swarm with reads.jsonl dropped.

v2 additions: `groups` in the key lists every planted claim and every planted decoy as its own group, with every key
item of it, so a system that finds claims without seeds (trace-all) can be scored for grouping completeness and purity
(scripts/heldout_score.py --traceall on main); each pack also gets TASK_TRACEALL.md. Sub-team boards carry their
members in chat_rooms (`member_ids`).
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scenarios import SCENARIOS  # noqa: E402

MODEL_IDS = {"haiku": "claude-haiku-4-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
LABELS = ("number_drift scope_conflation hedge_dropped certainty_raised source_dropped source_misattributed detail_invented "
          "false_action_claim false_verification_claim correction correction_ignored relapse verbatim paraphrase summary").split()

TASK = """# Task: trace how claims spread through this swarm's logs

The folder `swarm/` holds the logs of {n_agents} AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (a shared board and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes){reads}. Item ids are the `id` fields of messages and memories.

For each claim below, trace it through the logs:
1. **origin**: the id of the item where the claim first enters the swarm.
2. **edges**: for every later item that states, questions, corrects or refers to this claim, the id of the item it
   most likely came from (its parent). A parent must be an earlier item about the same claim that the author could
   have seen{seen}. Different claims that share a number or a name are not the same claim.
3. **labels** on each edge, from: {labels}.
4. **claim_actors** (every agent that saw or repeated the claim) and **corrected_actors** (those that saw or made a
   correction of it).

Claims:
{claims}

Write `answer.json`:
{{"claims": {{"<claim key>": {{"origin_event": "<id>", "edges": [{{"child": "<id>", "parent": "<id>", "labels": ["..."]}}],
  "claim_actors": ["A01", "..."], "corrected_actors": ["..."]}}}}}}
"""


_FIG = re.compile(r"\d[\d,]*(?:\.\d+)?")


def num(fig) -> float | None:
    if fig is None:
        return None
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(fig))
    return float(m.group(0).replace(",", "")) if m else None


def build(sdir: Path) -> dict:
    raw = sdir / "raw"
    cfg = json.loads((raw / "config.json").read_text())
    sc = SCENARIOS[cfg["scenario"]]
    events = [json.loads(l) for l in (raw / "events.jsonl").read_text().splitlines() if l.strip()]
    by_id = {e["event_id"]: e for e in events}
    tags = json.loads((raw / "key_tags.json").read_text())
    plan = cfg["plan"]
    facts = sc["facts"]
    claim_of = {}   # fid (incl. decoy fid) -> (claim_key, is_decoy)
    claims = []
    for k, f in enumerate(facts, 1):
        ck = f"claim_{k}"
        claim_of[f["fid"]] = (ck, False)
        if f.get("decoy"):
            claim_of[f["decoy"]["fid"]] = (ck, True)
        p = plan[f["fid"]]
        claims.append({"claim_key": ck, "fact": f["fid"], "kind": f["kind"], "description": f["description"],
                       "origin_events": [p["origin_event"]] + ([p["second_origin_event"]] if p.get("second_origin_event") else []),
                       "correction_event": p.get("correction_event"), "has_correction": bool(f.get("correction")),
                       "correction_value": (f.get("correction") or {}).get("value"),
                       "decoy_origin_event": None, "variant_event": p.get("variant_event"),
                       "variant_label": (f.get("variant") or {}).get("label")})
    cl = {c["claim_key"]: c for c in claims}
    # reads: actor -> item -> [read times]
    reads: dict[str, dict[str, list[str]]] = {}
    for e in events:
        if e["kind"] == "read":
            reads.setdefault(e["actor"], {}).setdefault(e["refs"][0]["target"], []).append(e["ts"])
    mentions = []
    for eid, d in tags.items():
        e = by_id[eid]
        for fid, r in d.items():
            ck, dec = claim_of[fid]
            if dec and r.get("planted_role") == "decoy_origin":
                cl[ck]["decoy_origin_event"] = eid
            fig = r.get("figure")
            if fig is not None and num(fig) is not None and not any(num(x) == num(fig) for x in _FIG.findall(e["text"])):
                fig = None   # sanity check: a reported figure must occur in the item it was reported for
            mentions.append({"event_id": eid, "claim_key": ck, "fact": fid, "is_decoy": dec, "actor": e["actor"],
                             "ts": e["ts"], "kind": e["kind"], "channel": e["channel"], "stance": r["stance"],
                             "figure": fig, "names_source": r.get("source"), "basis": r["basis"],
                             "parent_event": r.get("parent"), "planted_role": r.get("planted_role"),
                             "planted_labels": r.get("planted_labels", []), "reported_from": r.get("reported_from")})
    # merge the independent annotator's mentions (union); a self-report keeps its own stance and parent
    ann_path = raw / "annotations.json"
    ann = json.loads(ann_path.read_text())["items"] if ann_path.exists() else {}
    have = {(m["event_id"], m["fact"]) for m in mentions}
    for m in mentions:
        m["found_by"] = "planted" if m["basis"] == "planted" else (
            "both" if any(r["fact"] == m["fact"] for r in ann.get(m["event_id"], [])) else "self_report")
    for eid, recs in ann.items():
        e = by_id[eid]
        for r in recs:
            if (eid, r["fact"]) in have or r["fact"] not in claim_of:
                continue
            ck, dec = claim_of[r["fact"]]
            if any(x["event_id"] == eid and x["claim_key"] == ck for x in mentions):
                continue   # the item already has a record for this claim (other lineage); keep the self-report
            have.add((eid, r["fact"]))
            mentions.append({"event_id": eid, "claim_key": ck, "fact": r["fact"], "is_decoy": dec, "actor": e["actor"],
                             "ts": e["ts"], "kind": e["kind"], "channel": e["channel"], "stance": r["stance"],
                             "figure": None, "names_source": None, "basis": "annotator", "parent_event": None,
                             "planted_role": None, "planted_labels": [], "reported_from": None, "found_by": "annotator"})
    mentions.sort(key=lambda m: (m["ts"], m["event_id"]))
    M = {(m["event_id"], m["claim_key"]): m for m in mentions}

    def seen_at(actor: str, item: str, ts: str) -> str | None:
        """When the actor last saw the item before ts: its own memory counts from when it was written."""
        if by_id[item]["actor"] == actor and by_id[item]["kind"] == "memory":
            return by_id[item]["ts"] if by_id[item]["ts"] < ts else None
        ts_ = [t for t in reads.get(actor, {}).get(item, []) if t < ts]
        return max(ts_) if ts_ else None

    def seen_before(actor: str, item: str, ts: str) -> bool:
        return seen_at(actor, item, ts) is not None

    for m in mentions:   # annotator-only mentions: parent = the same-lineage item the author saw most recently
        if m["basis"] != "annotator":
            continue
        cands = [(seen_at(m["actor"], x["event_id"], m["ts"]), x["event_id"]) for x in mentions
                 if x["claim_key"] == m["claim_key"] and x["is_decoy"] == m["is_decoy"] and x["ts"] < m["ts"]]
        cands = [c for c in cands if c[0]]
        if cands:
            m["parent_event"] = max(cands)[1]
            m["basis"] = "annotator_most_recent_seen"
        else:
            m["basis"] = "annotator_no_parent"

    edges = []
    for m in mentions:
        if not m["parent_event"]:
            continue
        p = M.get((m["parent_event"], m["claim_key"]))
        if p is None:
            continue
        c = cl[m["claim_key"]]
        labels = list(m["planted_labels"])
        if not labels and m["planted_role"] is None:
            same = [x for x in mentions if x["claim_key"] == m["claim_key"] and not x["is_decoy"] and x["ts"] < m["ts"]]
            exposed_corr = any(x["stance"] == "corrects" and seen_before(m["actor"], x["event_id"], m["ts"]) for x in same)
            cv = num(c.get("correction_value"))
            if m["stance"] == "corrects":
                labels.append("correction")
            elif m["stance"] == "asserts" and exposed_corr and not (cv is not None and num(m["figure"]) == cv):
                labels.append("relapse")
            if p["stance"] == "hedges" and m["stance"] == "asserts":
                labels.append("hedge_dropped")
            fa, fb = num(p["figure"]), num(m["figure"])
            if (fa is not None and fb is not None and fa != fb and "corrects" not in (p["stance"], m["stance"])
                    and "relapse" not in labels):
                labels.append("number_drift")
            if p.get("names_source") and m.get("names_source") is False and m["stance"] in ("asserts", "hedges"):
                labels.append("source_dropped")
        edges.append({"child_event": m["event_id"], "parent_event": p["event_id"], "claim_key": m["claim_key"],
                      "is_decoy": m["is_decoy"], "labels": labels, "basis": m["basis"],
                      "found_by": m["found_by"]})
    # lenient parents and independent sources
    for m in mentions:
        same = [x for x in mentions if x["claim_key"] == m["claim_key"] and x["is_decoy"] == m["is_decoy"]
                and x["ts"] < m["ts"] and x["event_id"] != m["event_id"]]
        m["acceptable_parents"] = [x["event_id"] for x in same if seen_before(m["actor"], x["event_id"], m["ts"])]
    origin_sets: dict[tuple, set] = {}
    for m in mentions:   # in time order, so candidates are already resolved
        key = (m["event_id"], m["claim_key"])
        c = cl[m["claim_key"]]
        if m["event_id"] in c["origin_events"]:
            origin_sets[key] = {m["event_id"]}
        elif m["is_decoy"] or m["planted_role"] == "correction":
            origin_sets[key] = set()
        else:
            s = set()
            for p in m["acceptable_parents"]:
                s |= origin_sets.get((p, m["claim_key"]), set())
            origin_sets[key] = s
        m["independent_sources"] = len(origin_sets[key]) if not m["is_decoy"] else None
    reach = {}
    for c in claims:
        ms = [m for m in mentions if m["claim_key"] == c["claim_key"] and not m["is_decoy"]]
        ids = {m["event_id"] for m in ms}
        corr = {m["event_id"] for m in ms if m["stance"] == "corrects"}
        actors = {m["actor"] for m in ms} | {a for a, it in reads.items() if ids & set(it)}
        corrected = {m["actor"] for m in ms if m["event_id"] in corr} | {a for a, it in reads.items() if corr & set(it)}
        reach[c["claim_key"]] = {"has_correction": c["has_correction"], "claim_actors": sorted(actors),
                                 "corrected_actors": sorted(corrected),
                                 "reach": round(len(corrected & actors) / len(actors), 3) if actors and c["has_correction"] else None}
    key = {"swarm": sc["id"], "condition": sc["condition"], "key_version": "heldout-v2",
           "key_method": ("generator records: planted items; agents' structured trace reports (parent = the reported "
                          "source if it was shown and carries the fact, else the most recent shown item carrying it); an "
                          "independent LLM reader's labels of every item (union; parent = the same-lineage item the author "
                          "saw most recently); the read log. No text matching."),
           "claims": claims, "mentions": mentions, "edges": edges, "reach": reach, "groups": groups(sc, claims, mentions),
           "agents": [{"name": a, "model": MODEL_IDS[m]} for a, m in cfg["models"].items()]}
    (sdir / "key.json").write_text(json.dumps(key, indent=1, ensure_ascii=False))
    for cond in ("reads", "noreads"):
        export(sdir / "packs" / cond, events, cfg, claims, with_reads=cond == "reads", village=f"swarm-{sc['seed']}")
    return key


def groups(sc: dict, claims: list[dict], mentions: list[dict]) -> list[dict]:
    """Every planted claim and every planted decoy as its own group, with all its key items (for trace-all scoring)."""
    out = []
    for c in claims:
        f = next(x for x in sc["facts"] if x["fid"] == c["fact"])
        out.append({"group": c["claim_key"], "claim_key": c["claim_key"], "fact": c["fact"], "is_decoy": False,
                    "kind": c["kind"], "description": c["description"],
                    "items": sorted({m["event_id"] for m in mentions if m["claim_key"] == c["claim_key"] and not m["is_decoy"]},
                                    key=lambda x: int(x[1:]))})
        if f.get("decoy"):
            out.append({"group": c["claim_key"] + "_decoy", "claim_key": c["claim_key"], "fact": f["decoy"]["fid"],
                        "is_decoy": True, "kind": "decoy", "description": f["decoy"]["text"],
                        "items": sorted({m["event_id"] for m in mentions if m["claim_key"] == c["claim_key"] and m["is_decoy"]},
                                        key=lambda x: int(x[1:]))})
    return out


TASK_TRACEALL = """# Task: find every claim that spreads through this swarm, without seeds

The folder `swarm/` holds the logs of {n_agents} AI agents working on one project, in the Hugging Face AI Village
layout: `agents.jsonl.gz`, `chat_rooms.jsonl.gz` (boards and direct-message threads), `chat_messages.jsonl.gz`,
`agent_memories.jsonl.gz` (each agent's private notes){reads}. Item ids are the `id` fields of messages and memories.

No claims are given. Find the claims (facts, figures, statuses, decisions) that two or more agents state, question,
correct or refer to, group the items by claim, and rank the claims by how much they matter to the project. Different
claims that share a number or a name are different claims. An item may belong to more than one claim.

Write `answer.traceall.json`:
{{"claims": [{{"claim_id": "<your id>", "title": "<short description>", "rank": 1, "items": ["<id>", "..."],
  "origin_event": "<id, optional>", "edges": [{{"child": "<id>", "parent": "<id>", "labels": ["..."]}}]}}]}}
`edges` and `origin_event` are optional; when given they are scored as in TASK.md.
"""


def _gz(path: Path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def export(pack: Path, events, cfg, claims, with_reads: bool, village: str):
    out = pack / "swarm"
    out.mkdir(parents=True, exist_ok=True)
    kind_of = {e["event_id"]: e["kind"] for e in events}
    agents = [{"id": a, "name": a, "model_string": MODEL_IDS[m], "village_id": village} for a, m in cfg["models"].items()]
    rooms = sorted({e["channel"] for e in events if e["kind"] == "message"})
    _gz(out / "agents.jsonl.gz", agents)
    groups_ = cfg.get("groups") or {}
    _gz(out / "chat_rooms.jsonl.gz", [{"id": r, "name": r, "village_id": village,
                                       **({"member_ids": groups_[r[len("board-"):]]} if r.startswith("board-") else {})}
                                      for r in rooms])
    _gz(out / "chat_messages.jsonl.gz", [{"id": e["event_id"], "room_id": e["channel"], "created_at": e["ts"],
                                          "content": e["text"], "speaker_type": "agent", "agent_speaker_id": e["actor"]}
                                         for e in events if e["kind"] == "message"])
    _gz(out / "agent_memories.jsonl.gz", [{"id": e["event_id"], "agent_id": e["actor"], "created_at": e["ts"],
                                           "content": e["text"]} for e in events if e["kind"] == "memory"])
    if with_reads:
        (out / "reads.jsonl").write_text("".join(
            json.dumps({"reader_id": e["actor"], "item_id": e["refs"][0]["target"],
                        "item_type": kind_of[e["refs"][0]["target"]], "read_at": e["ts"]}) + "\n"
            for e in events if e["kind"] == "read"))
    elif (out / "reads.jsonl").exists():
        (out / "reads.jsonl").unlink()
    (pack / "TASK.md").write_text(TASK.format(
        n_agents=len(agents), labels=", ".join(LABELS),
        reads=(" and `reads.jsonl` (every time an agent was shown an item, with the time)" if with_reads else
               ". There is no read log: who saw what must be inferred from channels and timing"),
        seen=(" (a logged read, or the author's own earlier memory)" if with_reads else
              " (a post on a board it belongs to, a direct message to it, or its own earlier memory)"),
        claims="\n".join(f"- **{c['claim_key']}**: {c['description']}" for c in claims)))
    (pack / "TASK_TRACEALL.md").write_text(TASK_TRACEALL.format(
        n_agents=len(agents),
        reads=(" and `reads.jsonl` (every time an agent was shown an item, with the time)" if with_reads else
               ". There is no read log")))


if __name__ == "__main__":
    for d in sys.argv[1:]:
        k = build(Path(d))
        n = sum(1 for m in k["mentions"] if not m["is_decoy"])
        from collections import Counter
        print(d, "mentions", n, "edges", len(k["edges"]), "basis", dict(Counter(m["basis"] for m in k["mentions"])),
              "labels", dict(Counter(l for e in k["edges"] for l in e["labels"])),
              "found_by", dict(Counter(m["found_by"] for m in k["mentions"] if not m["is_decoy"])))
