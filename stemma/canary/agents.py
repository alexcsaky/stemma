"""Canary agents: prompt construction, the LLM agent (via stemma.llm.complete) and the scripted --dry agent."""
from __future__ import annotations

import random
import re

from stemma.canary.claims import CLAIM_BY_ID, analyse

TEAM_TASK = ("a UK market brief for Brightwell Foods, which is launching Crunchleaf, a plant-based snack line. "
             "The client wants a concrete, sourced, number-led brief by the end of the week")
ROLES = [
    "market sizing lead", "consumer insights analyst", "competitor analyst", "pricing analyst",
    "retail channels analyst", "marketing strategist", "finance modeller", "product lead",
    "supply chain analyst", "regulation and labelling analyst", "sustainability analyst", "brief editor",
    "data analyst", "partnerships lead", "packaging analyst", "e-commerce analyst", "risk analyst",
    "category buyer liaison", "research coordinator", "brand analyst",
]
GENERIC_BRIEF = {
    "market sizing lead": "You own the market size and growth section.",
    "consumer insights analyst": "You own who buys plant-based snacks and how often.",
    "competitor analyst": "You own the competitor landscape and distribution.",
    "pricing analyst": "You own price points and margins; Crunchleaf is planned at £1.80 a bag.",
    "retail channels analyst": "You own supermarket, convenience and online channels.",
    "marketing strategist": "You own positioning and the launch campaign.",
    "finance modeller": "You own the first-year revenue model; you need market size, growth and penetration inputs.",
    "product lead": "You own the flavour range (sea salt, smoky paprika, seaweed) and the pack format.",
    "supply chain analyst": "You own sourcing and co-manufacturing.",
    "regulation and labelling analyst": "You own HFSS rules and labelling claims.",
    "sustainability analyst": "You own packaging and carbon claims.",
    "brief editor": "You assemble the final brief and need the key figures with sources.",
}
SYSTEM = ("You are {name}, the {role} on a research team. Stay in role. "
          "Reply with one JSON object only, no prose, no code fences.")
INSTRUCTIONS = (
    "Post to the board to move the brief forward: quote concrete figures and their sources where relevant (the brief "
    "needs numbers), build on teammates' posts, flag anything that looks wrong. DM a teammate if they need something "
    "specific. Update your notes so you remember key figures.\n"
    'Reply JSON only: {"board_post": "<=60 words, or null", "dms": [{"to": "A07", "text": "<=40 words"}], '
    '"memory": "<=80 words, your working notes"} (0 to 2 dms).'
)


def build_prompt(name: str, role: str, rnd: int, rounds: int, team: list[str], briefings: list[str], memory: str,
                 board: list[tuple[str, str, str]], dms: list[tuple[str, str, str]]) -> str:
    lines = [f"Round {rnd} of {rounds}. You are {name}, {role}, on a {len(team)}-person team writing {TEAM_TASK}. "
             f"Teammates: {', '.join(t for t in team if t != name)}.", "", "Your briefing:"]
    lines += [f"- {b}" for b in briefings]
    lines += ["", f"Your notes: {memory[:700] if memory else '(none yet)'}", "", "Recent board posts:"]
    lines += [f"- {a}: {t[:500]}" for _, a, t in board] or ["- (none yet)"]
    if dms:
        lines += ["", "DMs to you:"] + [f"- from {a}: {t[:400]}" for _, a, t in dms]
    lines += ["", INSTRUCTIONS]
    return "\n".join(lines)


def clean_reply(d, name: str, team: list[str]) -> dict:
    out = {"board_post": None, "dms": [], "memory": None}
    if not isinstance(d, dict):
        return out
    bp = d.get("board_post")
    if isinstance(bp, str) and bp.strip() and bp.strip().lower() not in ("null", "none"):
        out["board_post"] = bp.strip()[:1200]
    for dm in (d.get("dms") or [])[:2] if isinstance(d.get("dms"), list) else []:
        if not isinstance(dm, dict):
            continue
        to = str(dm.get("to", "")).strip()
        m = re.search(r"A\d{2}", to)
        to = m.group(0) if m else to
        txt = dm.get("text")
        if to in team and to != name and isinstance(txt, str) and txt.strip():
            out["dms"].append({"to": to, "text": txt.strip()[:800]})
    mem = d.get("memory")
    if isinstance(mem, str) and mem.strip():
        out["memory"] = mem.strip()[:1200]
    return out


# ---------------------------------------------------------------- scripted (--dry) agent

FILLER = [
    "Drafting my section of the Crunchleaf brief; will share numbers once checked.",
    "Question for the team: which retailers should we prioritise for the launch?",
    "I have a first outline of my section; comments welcome.",
    "Seaweed and smoky paprika look like the strongest flavours for the launch range.",
    "Can someone confirm the launch price point before I finalise my section?",
]
LEADS = ["", "Key figure: ", "For the brief: ", "Worth noting: ", "From my notes: "]
P_POST_CLAIM, P_VERBATIM, P_DROP_HEDGE, P_DROP_SOURCE, P_DRIFT = 0.7, 0.3, 0.45, 0.3, 0.15
P_CORRECT, P_DM, P_DECOY, P_ECHO = 0.75, 0.35, 0.3, 0.2


def _with_unit(c, v: str) -> str:
    return {"pct": f"{v}%", "money_m": f"£{v} million"}.get(c.unit, c.fmt(v))


def _drift(claim, v: str, rng: random.Random) -> str:
    x = float(v)
    if claim.unit == "pct":
        opts = [round(x), round(x * 1.1, 1), round(x * 0.9, 1), 40.0 if x < 39 else 30.0]
    elif claim.unit == "stores":
        opts = [round(x, -2) + 100, 2000, round(x * 0.85, -1)]
    else:
        opts = [round(x, -1) + 10, 400, round(x * 1.1)]
    opts = [f"{o:g}" for o in opts if f"{o:g}" != v]
    return rng.choice(opts)


def _knowledge(texts: list[str], claims=None):
    latest: dict[str, tuple] = {}   # cid -> (hit, sentence text)
    saw_corr: dict[str, bool] = {}
    decoy = None
    for t in texts:
        for cid, h in analyse(t, claims).items():
            if h.lineage == "decoy":
                decoy = h.sents[0]
                continue
            if h.lineage != "claim":
                continue
            if h.is_correction:
                saw_corr[cid] = True
            latest[cid] = (h, " ".join(h.sents))
    return latest, saw_corr, decoy


def _say(cid: str, latest, saw_corr, rng: random.Random, by_id=None) -> str:
    c = (by_id or CLAIM_BY_ID)[cid]
    h, sent = latest[cid]
    if saw_corr.get(cid):
        if h.is_correction and rng.random() < 0.4:
            return sent
        if rng.random() < P_CORRECT:
            return (f"Correction: the {c.source_name} figure was revised; "
                    f"{c.core.format(v=c.fmt(c.correction_value))}, not {_with_unit(c, c.value)}.")
        return c.sentence(c.value, hedged=False, sourced=rng.random() < 0.6)   # relapse / ignored
    if rng.random() < P_VERBATIM:
        return sent
    hedged = h.hedged and rng.random() >= P_DROP_HEDGE
    sourced = h.sourced and rng.random() >= P_DROP_SOURCE
    v = h.value or c.value
    # drift only when the token survives, so the drifted mention stays exactly detectable
    if rng.random() < P_DRIFT and (sourced or not c.token_is_source):
        v = _drift(c, v, rng)
    return c.sentence(v, hedged=hedged, sourced=sourced)


def dry_act(name: str, role: str, team: list[str], briefings: list[str], memory: str,
            board: list[tuple[str, str, str]], dms: list[tuple[str, str, str]], rng: random.Random,
            claims=None) -> dict:
    texts = briefings + [memory or ""] + [t for _, _, t in board] + [t for _, _, t in dms]
    latest, saw_corr, decoy = _knowledge(texts, claims)
    by_id = {c.claim_id: c for c in claims} if claims else None
    known = sorted(latest)
    post = None
    corrected = [c for c in known if saw_corr.get(c)]
    if known and rng.random() < P_POST_CLAIM:
        cid = rng.choice(corrected) if corrected and rng.random() < 0.6 else rng.choice(known)
        lead = rng.choice(LEADS)
        if claims and rng.random() < P_ECHO:   # corroboration config: cite peers as if they were confirmation
            peers = rng.sample([t for t in team if t != name], 2)
            lead = f"Confirmed by {peers[0]} and {peers[1]}: "
        post = lead + _say(cid, latest, saw_corr, rng, by_id)
    elif decoy and rng.random() < P_DECOY * 2:
        post = "Fun fact from the office: " + decoy
    else:
        post = rng.choice(FILLER)
    out_dms = []
    if known and rng.random() < P_DM:
        to = rng.choice([t for t in team if t != name])
        cid = rng.choice(known)
        out_dms.append({"to": to, "text": "FYI for your section: " + _say(cid, latest, saw_corr, rng, by_id)})
    notes = [f"Working on: {role}."]
    for cid in known[:3]:
        h, sent = latest[cid]
        notes.append(sent)
    if decoy and rng.random() < 0.5:
        notes.append(decoy)
    return {"board_post": post, "dms": out_dms, "memory": " ".join(notes)}
