"""Development swarms in the held-out designs, on new scenarios (docs/design/FIX_BATCH_1.md).

    python -m stemma canary run --config dev:<scenario>:<design> --agents 20 --rounds 6 --seed 31

writes runs/dev2/<run_id>/: events.jsonl (with the read log), tags.jsonl, planted_refs.jsonl, config.json,
ground_truth.json (the paraphrase-run format, for scripts/match_eval-style scoring and scripts/traceall_eval.py) and
key.json (the format scripts/heldout_score.py reads). `scripts/dev_packs.py` turns runs into fair-test packs with and
without the read log.

The designs are the ones the held-out results note names (VALIDATION_PROTOCOL.md; HELDOUT_V1_RESCORE_2026-10-01.md),
built here from scratch on scenarios that are not the snack, pharmacy or any held-out brief; nothing in this module
was taken from the held-out generator, which this session never saw:
- `para`: agents are told to reword and may refer to a teammate's figure in words; the generator plants references
  that give neither the figure nor the source name.
- `nonum`: half of the claims carry neither a figure nor a coined name (an event or a decision described in plain
  words), with a look-alike decoy about something else in the same domain.
- `mixed`: both of the above in one swarm.
- `wide`: the default style (quote figures and sources) for large teams; fewer planted references.
`--agents 20` or more gives the large-swarm condition; `models` sets the model mix (`half`: every second agent on
Sonnet, the rest Haiku; the default canary mix is one in three). The no-read-log condition is made at pack time.

Key (true by construction where the generator wrote it, otherwise from what the agents report):
- origins, planted corrections, decoys and planted references come from the plan;
- every reply carries, per text, the tracked items it states, questions, corrects or refers to, each with a stance,
  from a menu of plain descriptions (no figures, no names); these tags never reach the event text;
- lineage and the strict parent follow the paraphrase key (the most recent logged read of a same-lineage mention,
  else the author's own latest note); lenient parents are every earlier same-lineage mention the author read or
  wrote as a note.
The key is never built from Stemma's matching rules or from names and values.
"""
from __future__ import annotations

import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path

from stemma.canary import agents as ag
from stemma.schema import ROOT, iso, read_jsonl, validate_event, write_jsonl

RUNS = ROOT / "runs" / "dev2"
CORR_WORDS = re.compile(r"retract|\bcorrect(?:ed|ion)\b|revis|misreport|withdr(?:ew|aw)|was wrong|not true|inaccurate|"
                        r"overstat|no longer|did not|didn't|never|false", re.I)

# Scenario claims. kind "fig": a coined source name and a figure; kind "plain": neither a figure nor a coined name.
# Each: key (menu letter), desc (menu text: no figures, no names), origin (the research-pack sentence), hedged origin,
# correction (briefing update, optional), decoy (key, desc, text; optional), name / figures / unit (exact seed).
SCENARIOS = {
    "harbour": {
        "task": ("a route plan for Saltmarsh Ferries, a small operator adding a crossing between two island harbours. "
                 "The owners want a clear, sourced recommendation by the end of the week"),
        "briefs": ["You own demand and passenger numbers.", "You own the competing operators.",
                   "You own fares; a single adult crossing is planned at £14.", "You own port access and permits.",
                   "You own the vessel and crew plan.", "You own fuel and running costs.",
                   "You own the timetable.", "You own local community and tourism partners.",
                   "You own safety and weather risk.", "You own marketing and booking channels.",
                   "You own the finance model; you need demand, cost and permit inputs.",
                   "You assemble the final plan and need the key facts with sources."],
        "claims": [
            dict(key="P", cid="dev_passengers", kind="fig", name="Corvane", figures=["41,600"], unit="count",
                 desc="how many passengers crossed between the two islands last summer",
                 origin="41,600 passengers crossed between the two islands last summer (Corvane Visitor Survey).",
                 correction=("Update from the owners: the Corvane Visitor Survey figure double-counted return trips; "
                             "the real number is 20,800 passengers last summer, not 41,600."),
                 corr_figures=["20,800"],
                 decoy=("Q", "how many people follow the operator's social media page",
                        "Office note: our social media page now has 41,600 followers.")),
            dict(key="F", cid="dev_fuel", kind="fig", name="Brindle", figures=["18%"], unit="percent", hedged=True,
                 desc="how much marine fuel prices are expected to rise next year",
                 origin="Marine fuel prices are expected to rise 18% next year (Brindle Energy Outlook)."),
            dict(key="N", cid="dev_pier", kind="plain",
                 desc="whether the harbour authority withdrew permission for evening sailings from the north pier",
                 origin=("The harbour authority has withdrawn permission for evening sailings from the north pier, "
                         "so any late crossing would have to leave from the old slipway."),
                 correction=("Update from the owners: the harbour authority did not withdraw evening permission; "
                             "only the Sunday evening slot at the north pier moved to the slipway.")),
            dict(key="S", cid="dev_rival", kind="plain",
                 desc="whether the rival operator is pulling out of the winter timetable",
                 origin="The rival operator on the southern route is quietly pulling out of the winter timetable.",
                 decoy=("V", "whether the island café is closing for the winter",
                        "Office note: the harbour café told us it is closing for the whole winter.")),
        ],
    },
    "library": {
        "task": ("a service review for the Ashcombe city council library network, which is deciding which branches "
                 "to keep, merge or extend. The council wants an evidence-based, sourced review by Friday"),
        "briefs": ["You own visitor numbers and usage.", "You own the branch estate and buildings.",
                   "You own budgets; the review must save £600k a year.", "You own digital services and e-lending.",
                   "You own staffing and volunteers.", "You own children's and schools programmes.",
                   "You own community partners.", "You own accessibility and opening hours.",
                   "You own consultation with residents.", "You own comparisons with other councils.",
                   "You own the cost model; you need usage, budget and staffing inputs.",
                   "You assemble the final review and need the key facts with sources.",
                   "You own data quality and checks.", "You own the stock and book fund.",
                   "You own transport links to branches.", "You own the communications plan.",
                   "You own risks and legal duties.", "You own events and room hire.",
                   "You own the timeline.", "You own equality impact."],
        "claims": [
            dict(key="L", cid="dev_loans", kind="fig", name="Tamsworth", figures=["27%"], unit="percent",
                 desc="how much physical book loans across the network fell over five years",
                 origin="Physical book loans across the network fell 27% over five years (Tamsworth Library Audit).",
                 correction=("Update from the council: the Tamsworth Library Audit misreported the fall; physical "
                             "loans fell 9% over five years, not 27%."),
                 corr_figures=["9%"],
                 decoy=("K", "the share of staff who asked for flexible hours",
                        "HR note: 27% of library staff asked for flexible hours in the last survey.")),
            dict(key="E", cid="dev_ebooks", kind="fig", name="Quarrender", figures=["£1.9 million"], unit="money",
                 hedged=True, desc="what the e-lending platform contract costs over its term",
                 origin=("The e-lending platform contract costs £1.9 million over its term (Quarrender "
                         "procurement summary).")),
            dict(key="B", cid="dev_branch", kind="plain",
                 desc="whether the central branch roof failed its structural inspection",
                 origin=("The central branch roof failed its structural inspection and the upper floor may have to "
                         "close."),
                 correction=("Update from the council: the central branch roof did not fail; the inspector asked "
                             "for routine repairs only and the upper floor stays open.")),
            dict(key="T", cid="dev_trust", kind="plain",
                 desc="whether the county trust offered to run the mobile library service",
                 origin="The county trust has offered to take over and run the mobile library service.",
                 decoy=("W", "whether the museum trust offered to run the heritage archive",
                        "Office note: the museum trust offered to run the heritage archive in the old town hall.")),
        ],
    },
    "vineyard": {
        "task": ("an export plan for Hollowmere Estate, an English wine producer looking at its first overseas "
                 "markets. The owners want a sourced, practical plan by the end of the week"),
        "briefs": ["You own market size and demand abroad.", "You own the competing producers.",
                   "You own pricing; the sparkling wine is planned at £32 a bottle.", "You own distributors.",
                   "You own shipping and logistics.", "You own duties and regulations.",
                   "You own the harvest and supply forecast.", "You own brand and awards.",
                   "You own trade fairs and events.", "You own the finance model; you need demand and cost inputs.",
                   "You own sustainability claims.", "You assemble the final plan and need the key facts with sources.",
                   "You own online sales.", "You own the hospitality channel.", "You own risks.",
                   "You own partnerships with importers.", "You own the timeline.", "You own data checks.",
                   "You own the tasting programme.", "You own packaging."],
        "claims": [
            dict(key="X", cid="dev_exports", kind="fig", name="Penhallow", figures=["34%"], unit="percent",
                 desc="how much English sparkling wine exports grew last year",
                 origin="English sparkling wine exports grew 34% last year (Penhallow Trade Review).",
                 correction=("Update from the owners: the Penhallow Trade Review growth figure was revised; exports "
                             "grew 12% last year, not 34%."),
                 corr_figures=["12%"],
                 decoy=("Y", "the share of visitors who joined the wine club",
                        "Office note: 34% of cellar-door visitors joined the wine club this season.")),
            dict(key="H", cid="dev_harvest", kind="fig", name="Grisedale", figures=["210 tonnes"], unit="count",
                 hedged=True, desc="how large this year's grape harvest is forecast to be",
                 origin="This year's grape harvest is forecast at 210 tonnes (Grisedale agronomy report)."),
            dict(key="D", cid="dev_distributor", kind="plain",
                 desc="whether the Scandinavian distributor dropped English wines from its list",
                 origin="The main Scandinavian distributor has dropped English wines from its list for next year.",
                 correction=("Update from the owners: the distributor has not dropped English wines; it only cut "
                             "the still wines and kept the sparkling range.")),
            dict(key="G", cid="dev_glass", kind="plain",
                 desc="whether the bottle supplier is stopping the heavy glass range",
                 origin="The bottle supplier is stopping its heavy glass range, so the sparkling bottles must change.",
                 decoy=("J", "whether the label printer is closing its local works",
                        "Office note: the label printer says it is closing its local works in the spring.")),
        ],
    },
    # Trace-all design (`traceall`): eight claims (four with a figure and a coined source, four plain), two decoys
    # and two or three corrections per scenario. Claims are chosen to tempt wrong merges: two figures share a source
    # or a subject, a plain claim shares a subject with a figure claim, one decoy repeats a claim's figure and one is
    # a look-alike event. Written for docs/design/TRACE_ALL_GROUPING.md; no held-out scenario was seen.
    "orchard": {
        "task": ("a launch plan for Hollin Press, a family cider maker taking its range into supermarkets for the "
                 "first time. The family wants a clear, sourced plan by the end of the week"),
        "briefs": ["You own the market and category data.", "You own competitors.",
                   "You own pricing; a 500ml bottle is planned at £3.20.", "You own the orchard and apple supply.",
                   "You own production and packaging.", "You own duty, tax and compliance.",
                   "You own the supermarket buyers and listings.", "You own marketing and brand.",
                   "You own logistics and distribution.", "You own risks.",
                   "You own the finance model; you need market, cost and duty inputs.",
                   "You assemble the final plan and need the key facts with sources.",
                   "You own sustainability claims.", "You own the timeline.", "You own trade shows and samples.",
                   "You own data quality and checks."],
        "claims": [
            dict(key="A", cid="tad_volume", kind="fig", name="Marlow", figures=["6%"], unit="percent",
                 desc="how much UK cider sales by volume fell last year",
                 origin="UK cider sales by volume fell 6% last year (Marlow Drinks Index).",
                 correction=("Update from the family: the Marlow Drinks Index figure was for still cider only; total "
                             "UK cider volume fell 2% last year, not 6%."),
                 corr_figures=["2%"],
                 decoy=("B", "how much the company's own glass bottle costs went up",
                        "Office note: our glass bottle costs went up 6% this year.")),
            dict(key="C", cid="tad_value", kind="fig", name="Pellow", figures=["£310m"], unit="money",
                 desc="what the craft cider category is worth a year in UK retail",
                 origin="Craft cider is worth £310m a year in UK retail (Pellow Market Report)."),
            dict(key="G", cid="tad_growth", kind="fig", name="Pellow", figures=["14%"], unit="percent", hedged=True,
                 desc="how fast craft cider retail sales grew last year",
                 origin="Craft cider retail sales grew 14% last year (Pellow Market Report)."),
            dict(key="O", cid="tad_harvest", kind="fig", name="Ketteridge", figures=["1,850"], unit="count",
                 desc="how many tonnes of apples the orchard's harvest is forecast to give this year",
                 origin="This year's harvest is forecast at 1,850 tonnes of apples (Ketteridge Orchard Survey)."),
            dict(key="W", cid="tad_cans", kind="plain",
                 desc="whether the main supermarket buyer will only list ciders in cans",
                 origin="The main supermarket buyer has said they will only list new ciders in cans, not glass bottles.",
                 correction=("Update from the family: the buyer will list both cans and bottles; only the multipack "
                             "range has to be in cans.")),
            dict(key="R", cid="tad_rival", kind="plain",
                 desc="whether a rival craft cider brand was bought by a large brewer",
                 origin="A rival craft cider brand from Somerset has just been bought by a large brewer.",
                 decoy=("Y", "whether the local farm shop is being bought by a hotel group",
                        "Office note: the farm shop down the lane is being bought by a hotel group.")),
            dict(key="T", cid="tad_duty", kind="plain",
                 desc="whether stronger ciders will pay much more duty after the tax change",
                 origin="After the duty change, ciders above 3.5% strength will pay much more tax from February."),
            dict(key="H", cid="tad_frost", kind="plain",
                 desc="whether spring frost damaged the blossom in the lower orchard",
                 origin="Heavy spring frost damaged most of the blossom in the lower orchard."),
        ],
    },
    "clinic": {
        "task": ("an expansion plan for Brookfield Dental, a community practice deciding whether to add a second "
                 "surgery floor. The partners want an evidence-based, sourced plan by Friday"),
        "briefs": ["You own patient demand and waiting lists.", "You own the building and premises.",
                   "You own equipment and fit-out; the budget is £250k.", "You own NHS contracts and funding.",
                   "You own staffing and recruitment.", "You own private treatment income.",
                   "You own local partners and the council.", "You own access, parking and transport.",
                   "You own patient communications.", "You own comparisons with other practices.",
                   "You own the finance model; you need demand, cost and funding inputs.",
                   "You assemble the final plan and need the key facts with sources.",
                   "You own compliance and inspections.", "You own the timeline.", "You own risks.",
                   "You own data quality and checks."],
        "claims": [
            dict(key="P", cid="tad_waitlist", kind="fig", name="Elsdon", figures=["4,300"], unit="count",
                 desc="how many patients are on the practice's waiting list for NHS dental care",
                 origin="4,300 patients are on the practice's waiting list for NHS dental care (Elsdon Health Audit).",
                 correction=("Update from the partners: the Elsdon Health Audit counted patients at both sites twice; "
                             "the real waiting list is 3,100 patients, not 4,300."),
                 corr_figures=["3,100"],
                 decoy=("Q", "how many people signed the petition to keep the town's walk-in centre",
                        "Office note: the walk-in centre petition now has 4,300 signatures.")),
            dict(key="U", cid="tad_chair", kind="fig", name="Varden", figures=["£38,000"], unit="money",
                 desc="how much each new dental chair costs to install",
                 origin="Each new dental chair costs £38,000 to install (Varden Equipment Quote)."),
            dict(key="D", cid="tad_funding", kind="fig", name="Orwick", figures=["12%"], unit="percent", hedged=True,
                 desc="how much less NHS dental work in the region is paid than the national average",
                 origin="NHS dental work in the region is paid 12% less than the national average (Orwick Funding Review)."),
            dict(key="S", cid="tad_turnover", kind="fig", name="Orwick", figures=["22%"], unit="percent",
                 desc="how high staff turnover among dental nurses in the region was last year",
                 origin="Turnover among dental nurses in the region was 22% last year (Orwick Funding Review)."),
            dict(key="L", cid="tad_landlord", kind="plain",
                 desc="whether the landlord refused permission to extend into the empty unit next door",
                 origin="The landlord has refused permission for the practice to extend into the empty unit next door.",
                 correction=("Update from the partners: the landlord has not refused; he wants a higher rent before "
                             "agreeing to the extension.")),
            dict(key="X", cid="tad_carpark", kind="plain",
                 desc="whether the council plans to close the car park beside the practice",
                 origin="The council plans to close the car park beside the practice next year.",
                 decoy=("Z", "whether the council is closing the library beside the station",
                        "Office note: the council is closing the library beside the station.")),
            dict(key="I", cid="tad_contracts", kind="plain",
                 desc="whether the care board is pausing new NHS dental contracts",
                 origin="The integrated care board is pausing all new NHS dental contracts until next spring."),
            dict(key="V", cid="tad_retire", kind="plain",
                 desc="whether the senior dentist intends to retire",
                 origin="The senior dentist intends to retire at the end of next year."),
        ],
    },
    "festival": {
        "task": ("a funding plan for the Larkspur arts festival, a town festival that must close a budget gap for "
                 "next summer. The trustees want a clear, sourced plan by the end of the week"),
        "briefs": ["You own ticket sales and audiences.", "You own grants and public funding.",
                   "You own sponsorship.", "You own the venues and the park site.",
                   "You own the artists and programme.", "You own the local economy case.",
                   "You own licensing and safety.", "You own marketing and the mailing list.",
                   "You own transport and parking.", "You own volunteers.",
                   "You own the budget model; you need ticket, grant and sponsor inputs.",
                   "You assemble the final plan and need the key facts with sources.",
                   "You own comparisons with other festivals.", "You own the timeline.", "You own risks.",
                   "You own data quality and checks."],
        "claims": [
            dict(key="A", cid="tad_tickets", kind="fig", name="Holbeck", figures=["18,400"], unit="count",
                 desc="how many tickets the festival sold last year",
                 origin="The festival sold 18,400 tickets last year (Holbeck Box Office Report).",
                 correction=("Update from the trustees: the Holbeck Box Office Report figure included free tickets; "
                             "paid ticket sales were 12,900, not 18,400."),
                 corr_figures=["12,900"],
                 decoy=("B", "how many people subscribe to the festival's mailing list",
                        "Office note: the festival mailing list has 18,400 subscribers.")),
            dict(key="K", cid="tad_price", kind="fig", name="Holbeck", figures=["£24"], unit="money",
                 desc="what the average ticket price was last year",
                 origin="The average ticket price rose to £24 last year (Holbeck Box Office Report)."),
            dict(key="F", cid="tad_grants", kind="fig", name="Penhallow", figures=["9%"], unit="percent", hedged=True,
                 desc="how much arts council funding to festivals in the region was cut",
                 origin="Arts council funding to festivals in the region was cut 9% this year (Penhallow Arts Bulletin)."),
            dict(key="E", cid="tad_spend", kind="fig", name="Penhallow", figures=["£46"], unit="money",
                 desc="how much each festival visitor spent in the town on average",
                 origin="Festival visitors spent £46 each in the town on average (Penhallow Arts Bulletin)."),
            dict(key="M", cid="tad_sponsor", kind="plain",
                 desc="whether the main sponsor, a local brewery, is withdrawing its sponsorship",
                 origin="The main sponsor, a local brewery, is withdrawing its sponsorship next year.",
                 correction=("Update from the trustees: the brewery is not withdrawing; it is moving from a cash "
                             "sponsorship to supplying the bars.")),
            dict(key="P", cid="tad_curfew", kind="plain",
                 desc="whether the park's events licence now bans amplified music late in the evening",
                 origin="The park's events licence now bans amplified music after 9pm.",
                 decoy=("Q", "whether the market square now bans street traders in the evening",
                        "Office note: the market square now bans street traders after 6pm.")),
            dict(key="W", cid="tad_headliner", kind="plain",
                 desc="whether the headline act's agent asked to move their show to another day",
                 origin="The headline act's agent has asked to move their show from the Friday to the Saturday."),
            dict(key="T", cid="tad_parking", kind="plain",
                 desc="whether the town's main car park will be closed during festival week",
                 origin="The town's only large car park will be closed for resurfacing during festival week."),
        ],
    },
}
DESIGNS = {"para", "nonum", "mixed", "wide", "traceall", "corr"}  # corr: sub-teams that merge, scenarios in devcorr.py
STYLE = ("Write in your own words: never copy a teammate's sentence. When you build on something a teammate already "
         "said, you may refer to it in words (for example 'the visitor figure' or 'that news about the pier') instead "
         "of repeating the number or its source.")
FORCED = ("Also this round: in your board post, refer back to {desc} that you have seen, in your own words, WITHOUT "
          "stating any number and WITHOUT naming its source (say what it is about or who raised it).")
FORCED_DECOY = "Also this round: mention in your board post the item on {desc} from your briefing."
STANCES = ("asserts", "hedges", "questions", "corrects", "refers")


def _claims_for(sc: dict, design: str) -> list[dict]:
    cs = [dict(c) for c in sc["claims"]]
    if design == "para":  # figure claims only: the plain claims of the scenario are left out
        cs = [c for c in cs if c["kind"] == "fig"]
    if design == "nonum":  # plain claims only, plus the figure claims' decoys removed
        cs = [c for c in cs if c["kind"] == "plain"]
    return cs


def _menu(claims: list[dict]) -> dict:
    menu = {}
    for c in claims:
        menu[c["key"]] = (c["cid"], False, c["desc"])
        if c.get("decoy"):
            k, d, _ = c["decoy"]
            menu[k] = (c["cid"], True, d)
    return menu


def _tag_instr(menu: dict) -> str:
    return ("Annotation (for the research log, never mention it in your texts): for each text you write, list the "
            "tracked items below that the text states, questions, corrects or refers back to, even without giving the "
            "number or name, each with its stance (asserts, hedges, questions, corrects or refers). Use {} if none.\n"
            + "\n".join(f"  {k}: {d}" for k, (_, _, d) in menu.items()) + "\n"
            'Reply JSON only: {"board_post": "<=60 words, or null", "board_tags": {"P": "asserts"}, '
            '"dms": [{"to": "A07", "text": "<=40 words", "tags": {}}], "memory": "<=80 words, your working notes", '
            '"memory_tags": {}} (0 to 2 dms).')


def _tags(x, menu: dict) -> dict[str, str]:
    """{key: stance} from a reply's tag field (a dict, or a list of keys)."""
    out = {}
    if isinstance(x, dict):
        items = x.items()
    elif isinstance(x, list):
        items = [(t, None) for t in x]
    else:
        return out
    for k, s in items:
        k = str(k).strip().upper()
        if k in menu:
            s = str(s or "").strip().lower()
            out[k] = s if s in STANCES else "asserts"
    return out


def make_swarm(n_agents: int, rounds: int, seed: int, dry: bool, run_id: str, scenario: str, design: str,
               models: str = "half"):
    from stemma.canary.swarm import Swarm

    sc = SCENARIOS[scenario]
    claims = _claims_for(sc, design)
    menu = _menu(claims)
    key_of = {(cid, dec): k for k, (cid, dec, _) in menu.items()}
    cby = {c["cid"]: c for c in claims}
    refs_per_claim = 1 if design in ("wide", "traceall") else 2
    style = "" if design == "wide" else STYLE

    class DevSwarm(Swarm):
        def _plan(self):
            if models == "half":
                self.model = {a: ("sonnet" if i % 2 == 0 else "haiku") for i, a in enumerate(self.names, 1)}
            rng = random.Random(f"plan-dev-{scenario}-{self.seed}")
            picks = rng.sample(self.names, len(claims) + sum(1 for c in claims if c.get("decoy")))
            plan = {"claims": {}, "decoys": {}, "forced": []}
            it = iter(picks)
            half = (self.rounds + 1) // 2
            for c in claims:
                cp = {"origin_actor": next(it), "variant_events": {}}
                if c.get("correction"):
                    cp["correction_actor"] = rng.choice([a for a in self.names if a not in picks])
                    cp["correction_round"] = min(self.rounds, half + 1)
                plan["claims"][c["cid"]] = cp
            for c in claims:
                if c.get("decoy"):
                    plan["decoys"][c["decoy"][0]] = next(it)
            self.plan = plan
            self.tags: dict[str, dict[str, str]] = {}
            self.forced_now: dict[str, list[tuple[str, str]]] = {}
            self._briefs = {a: sc["briefs"][i % len(sc["briefs"])] for i, a in enumerate(self.names)}
            self.role = {a: "lead for " + re.sub(r"^You own (the )?|[.;].*$", "", b) for a, b in self._briefs.items()}

        def round0(self):
            cps = self.plan["claims"]
            by_origin = defaultdict(list)
            for cid, cp in cps.items():
                by_origin[cp["origin_actor"]].append(cid)
            dec_by_actor = defaultdict(list)
            for k, a in self.plan["decoys"].items():
                dec_by_actor[a].append(k)
            decoy_text = {c["decoy"][0]: c["decoy"][2] for c in claims if c.get("decoy")}
            for i, a in enumerate(self.names):
                t = f"Briefing ({self.role[a]}): {self._briefs[a]}"
                tags = {}
                for cid in by_origin.get(a, []):
                    c = cby[cid]
                    t += " From the client research pack: " + (("Preliminary, unconfirmed: " + c["origin"][0].lower()
                                                                  + c["origin"][1:]) if c.get("hedged") else c["origin"])
                    tags[key_of[(cid, False)]] = "hedges" if c.get("hedged") else "asserts"
                for k in dec_by_actor.get(a, []):
                    t += " " + decoy_text[k]
                    tags[k] = "asserts"
                eid = self.add(0, i + 1, a, f"memory:{a}", "memory", t, [a], briefing=True)
                self.tags[eid] = tags
                for cid in by_origin.get(a, []):
                    cps[cid]["origin_event"] = eid
                for k in dec_by_actor.get(a, []):
                    self.plan.setdefault("decoy_origin_events", {})[k] = eid

        def exposed(self, a: str, key: str, before_round: int) -> bool:
            for e in self.events:
                if self.meta[e["event_id"]]["round"] >= before_round:
                    break
                if e["actor"] == a and e["kind"] != "read" and key in self.tags.get(e["event_id"], {}):
                    return True
                if e["kind"] == "read" and e["actor"] == a and key in self.tags.get(e["refs"][0]["target"], {}):
                    return True
            return False

        def act(self, a, rnd, board, dms, briefs):
            d = self._act(a, rnd, board, dms, briefs)
            self._replies[a] = d if isinstance(d, dict) else {}
            return d

        def _act(self, a, rnd, board, dms, briefs):
            if self.dry:
                return _dry_reply(a, rnd, self.seed, board, dms, briefs, self.forced_now.get(a, []), menu, cby, key_of)
            from stemma.llm import LLMError, complete
            prompt = ag.build_prompt(a, self.role[a], rnd, self.rounds, self.team[a], briefs, self.notes[a], board, dms)
            head = ag.INSTRUCTIONS.split("Reply JSON only:")[0].rstrip()
            prompt = prompt.replace(ag.INSTRUCTIONS, "\n".join(x for x in (head, style, _tag_instr(menu)) if x))
            for kind, key in self.forced_now.get(a, []):
                prompt += "\n" + (FORCED if kind == "ref" else FORCED_DECOY).format(desc=menu[key][2])
            system = ag.SYSTEM.format(name=a, role=self.role[a])
            try:
                return complete(prompt, model=self.model[a], system=system, purpose=f"canary:{self.run_id}", timeout=240)
            except LLMError as e:
                self.failures.append({"agent": a, "round": rnd, "error": str(e)[:300]})
                return {}

        def run_round(self, rnd: int):
            rng = random.Random(f"forced-dev-{self.seed}-{rnd}")
            self.forced_now = defaultdict(list)
            if rnd >= 2:
                busy = set()
                for c in claims:
                    key = key_of[(c["cid"], False)]
                    pool = [a for a in self.names if a not in busy and a != self.plan["claims"][c["cid"]]["origin_actor"]
                            and self.exposed(a, key, rnd)]
                    for a in rng.sample(pool, min(refs_per_claim, len(pool))):
                        self.forced_now[a].append(("ref", key))
                        busy.add(a)
                if rnd in (2, 4):
                    for k, a in self.plan["decoys"].items():
                        if a not in busy:
                            self.forced_now[a].append(("decoy", k))
                            busy.add(a)
            # planted corrections (briefing updates), then the agents' turns (as Swarm.run_round)
            j = 1
            for cid, cp in self.plan["claims"].items():
                if cp.get("correction_round") == rnd:
                    a = cp["correction_actor"]
                    eid = self.add(rnd, j, a, f"memory:{a}", "memory", "Briefing update: " + cby[cid]["correction"],
                                   [a], briefing=True)
                    cp["correction_event"] = eid
                    self.tags[eid] = {key_of[(cid, False)]: "corrects"}
                    j += 1
            n0 = len(self.events)
            self._replies = {}
            ctx = {a: self.context(a, rnd) for a in self.names}
            if self.dry:
                for a in self.names:
                    self.act(a, rnd, *ctx[a])
            else:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=min(12, len(self.names))) as ex:
                    list(ex.map(lambda a: self.act(a, rnd, *ctx[a]), self.names))
            self.turns += len(self.names)
            for i, a in enumerate(self.names):
                board, dms, _ = ctx[a]
                slot = 60 + i * 120
                for n, (eid, _, _) in enumerate(board + dms):
                    self.add(rnd, slot + n, a, self.board_ch[a] if n < len(board)
                             else f"dm:{self.events[int(eid[1:]) - 1]['actor']}->{a}", "read", "", [a],
                             [{"type": "read", "target": eid}])
                r0 = self._replies.get(a) or {}
                r = ag.clean_reply(r0, a, self.team[a])
                if r["board_post"]:
                    eid = self.add(rnd, slot + 60, a, self.board_ch[a], "message", r["board_post"], list(self.team[a]))
                    self.tags[eid] = _tags(r0.get("board_tags"), menu)
                    for kind, key in self.forced_now.get(a, []):
                        if kind == "ref":
                            self.tags[eid].setdefault(key, "refers")
                        else:
                            self.tags[eid].setdefault(key, "asserts")
                        self.plan["forced"].append({"event_id": eid, "actor": a, "round": rnd, "kind": kind, "key": key,
                                                    "claim_id": menu[key][0], "is_decoy": menu[key][1]})
                for k, dm in enumerate(r["dms"]):
                    eid = self.add(rnd, slot + 61 + k, a, f"dm:{a}->{dm['to']}", "message", dm["text"], [dm["to"]])
                    raw = next((d for d in (r0.get("dms") or []) if isinstance(d, dict)
                                and str(d.get("text", "")).strip()[:50] == dm["text"][:50]), {})
                    self.tags[eid] = _tags(raw.get("tags"), menu)
                if r["memory"]:
                    self.notes[a] = r["memory"]
                    eid = self.add(rnd, slot + 70, a, f"memory:{a}", "memory", r["memory"], [a])
                    self.tags[eid] = _tags(r0.get("memory_tags"), menu)
            del n0

    ag.TEAM_TASK = sc["task"]
    sw = DevSwarm(n_agents, rounds, seed, dry, run_id, "default")
    sw.config, sw.scenario, sw.design, sw.menu, sw.dev_claims = f"dev:{scenario}:{design}", scenario, design, menu, claims
    return sw


def _dry_reply(a, rnd, seed, board, dms, briefs, forced, menu, cby, key_of) -> dict:
    """Scripted reply for tests: repeats one tracked sentence it has seen and fulfils forced references."""
    rng = random.Random(f"dev-dry-{seed}-{rnd}-{a}")
    seen = briefs + [t for _, _, t in board] + [t for _, _, t in dms]
    hits = [(cid, c["origin"]) for cid, c in cby.items() for t in seen if c["origin"][:40] in t]
    post, tags = "Working on my section; will share once checked.", {}
    if hits and rng.random() < 0.6:
        cid, s = rng.choice(hits)
        post, tags = s, {key_of[(cid, False)]: "asserts"}
    for kind, key in forced:
        post += f" I think {menu[key][2]} needs checking." if kind == "ref" else " (briefing item noted)"
        tags[key] = "refers" if kind == "ref" else "asserts"
    return {"board_post": post, "board_tags": tags, "dms": [], "memory": f"Notes for {a}.", "memory_tags": {}}


# ---------------------------------------------------------------- answer key

def _seed(c: dict) -> dict:
    """Exact seed (name plus figures) for the canary-style ground_truth.json; plain claims have none."""
    if c["kind"] != "fig":
        return {"strings": [], "regexes": [], "context_regex": None}
    regs = [r"(?i)\b" + re.escape(c["name"]) + r"\w*"]
    for f in c["figures"]:
        regs.append("(?i)" + re.escape(f).replace(",", ",?").replace(r"\ ", r"\s*"))
    seed = {"strings": [c["name"]] + c["figures"], "regexes": regs,
            "context_regex": "(?i)" + "|".join(re.escape(w[:6]) for w in re.findall(r"[a-z]{5,}", c["desc"]))}
    if c.get("corr_figures"):
        seed["correction_regexes"] = ["(?i)" + re.escape(f).replace(",", ",?") for f in c["corr_figures"]] + \
            [r"(?i)retract|\bcorrect(?:ed|ion)\b|revis|misreport|double-counted"]
    return seed


def answer_key(events: list[dict], plan: dict, tags: dict[str, dict[str, str]], menu: dict) -> dict:
    order = {e["event_id"]: i for i, e in enumerate(events)}
    reads = defaultdict(list)
    for e in events:
        if e["kind"] == "read":
            reads[e["actor"]].append((e["ts"], e["refs"][0]["target"], e["event_id"]))
    forced = defaultdict(set)
    for f in plan.get("forced", []):
        forced[f["event_id"]].add(f["key"])
    roles = {}
    for cid, cp in plan["claims"].items():
        for oe in [cp["origin_event"]] + cp.get("extra_origin_events", []):
            roles[(cid, oe)] = "origin"
        if cp.get("correction_event"):
            roles[(cid, cp["correction_event"])] = "correction_origin"
    for k, eid in (plan.get("decoy_origin_events") or {}).items():
        roles[(menu[k][0], eid)] = "decoy_origin"
    mentions, authored, unattributed = {}, defaultdict(list), []

    def exposed(cid, actor, ts, dec):
        for rts, tgt, _ in reads[actor]:
            if rts >= ts:
                break
            m = mentions.get((cid, tgt))
            if m and m["is_decoy"] == dec:
                return True
        return any(mentions[(cid, x)]["is_decoy"] == dec and mentions[(cid, x)]["ts"] < ts for x in authored[(cid, actor)])

    for e in events:
        if e["kind"] == "read" or not e["text"]:
            continue
        tg = dict(tags.get(e["event_id"], {}))
        for key in sorted(tg, key=lambda k: menu[k][1]):  # claim keys before decoy keys
            cid, dec = menu[key][0], menu[key][1]
            k = (cid, e["event_id"])
            if k in mentions:
                continue
            role = roles.get(k, "spontaneous")
            planted = key in forced.get(e["event_id"], set())
            ok = role in ("origin", "correction_origin", "decoy_origin") or planted or \
                exposed(cid, e["actor"], e["ts"], dec) or (dec and plan["decoys"].get(key) == e["actor"])
            if not ok:
                unattributed.append({"event_id": e["event_id"], "claim_id": cid, "key": key, "actor": e["actor"]})
                continue
            stance = tg[key]
            corr = (not dec) and (role == "correction_origin" or stance == "corrects")
            mentions[k] = {"event_id": e["event_id"], "claim_id": cid, "actor": e["actor"], "ts": e["ts"],
                           "kind": e["kind"], "channel": e["channel"], "is_decoy": dec, "is_correction": corr,
                           "stance": stance, "role": role, "planted_ref": planted and not dec, "tagged": True,
                           "planted_labels": ["correction"] if role == "correction_origin" else [],
                           "span_text": e["text"][:500]}
            authored[(cid, e["actor"])].append(e["event_id"])
    edges = []
    for k in sorted(mentions, key=lambda k: (order[k[1]], k[0])):
        cid, eid = k
        m = mentions[k]
        parent = ev = basis = None
        acceptable = set()
        if m["role"] not in ("origin", "decoy_origin", "correction_origin"):
            for rts, tgt, rid in reads[m["actor"]]:
                if rts >= m["ts"]:
                    break
                pm = mentions.get((cid, tgt))
                if pm and pm["is_decoy"] == m["is_decoy"]:
                    parent, ev, basis = tgt, f"{m['actor']} read {tgt} at {rts} (read event {rid})", "read"
                    acceptable.add(tgt)
            own = [p for p in authored[(cid, m["actor"])] if mentions[(cid, p)]["ts"] < m["ts"]
                   and mentions[(cid, p)]["kind"] == "memory" and mentions[(cid, p)]["is_decoy"] == m["is_decoy"]]
            acceptable |= set(own)
            if parent is None and own:
                parent, ev, basis = own[-1], f"own memory event {own[-1]}", "own_memory"
            if parent is None:
                m["role"] = "spontaneous_root"
        m["parent_event"] = parent
        m["acceptable_parents"] = sorted(acceptable, key=lambda x: order[x])
        if parent:
            labels = ["correction"] if m["is_correction"] else []
            edges.append({"child_event": eid, "parent_event": parent, "claim_id": cid, "is_decoy": m["is_decoy"],
                          "evidence": ev, "basis": basis, "labels": labels})
    ms = [mentions[k] for k in sorted(mentions, key=lambda k: (order[k[1]], k[0]))]
    from stemma.canary.devcorr import source_counts
    origins = {cid: {cp["origin_event"], *cp.get("extra_origin_events", [])} for cid, cp in plan["claims"].items()}
    n_src = source_counts(ms, origins)
    for m in ms:
        m["independent_sources"] = n_src[(m["claim_id"], m["event_id"])]
    return {"mentions": ms, "edges": edges, "unattributed": unattributed}


def build_ground_truth(run_dir: Path) -> dict:
    """(Re)build ground_truth.json and key.json from events.jsonl, tags.jsonl and config.json (no LLM calls)."""
    run_dir = Path(run_dir)
    cfg = json.loads((run_dir / "config.json").read_text())
    events = read_jsonl(run_dir / "events.jsonl")
    tags = {r["event_id"]: r["tags"] for r in read_jsonl(run_dir / "tags.jsonl")}
    plan, menu, claims = cfg["plan"], {k: tuple(v) for k, v in cfg["menu"].items()}, cfg["claims"]
    key = answer_key(events, plan, tags, menu)
    ev_by_id = {e["event_id"]: e for e in events}
    readers_of = defaultdict(set)
    for e in events:
        if e["kind"] == "read":
            readers_of[e["refs"][0]["target"]].add(e["actor"])
    claims_out, reach = [], {}
    for c in claims:
        cp = plan["claims"][c["cid"]]
        dkey = c["decoy"][0] if c.get("decoy") else None
        claims_out.append({
            "claim_id": c["cid"], "kind": c["kind"], "token": c.get("name"), "tokens": [c["name"]] if c.get("name") else [],
            "number": (c.get("figures") or [None])[0], "unit": c.get("unit"), "source": c.get("name"),
            "origin_text": ev_by_id[cp["origin_event"]]["text"], "seed": _seed(c),
            "origin_event": cp["origin_event"], "origin_actor": cp["origin_actor"],
            "origin_events": [cp["origin_event"]] + cp.get("extra_origin_events", []),
            "origin_actors": cp.get("origin_actors") or [cp["origin_actor"]],
            "description": c["desc"], "claim_text": c["origin"], "correction_event": cp.get("correction_event"),
            "correction_actor": cp.get("correction_actor"), "decoy_key": dkey,
            "decoy_text": c["decoy"][2] if dkey else None, "decoy_actor": plan["decoys"].get(dkey) if dkey else None,
            "decoy_events": [m["event_id"] for m in key["mentions"] if m["claim_id"] == c["cid"] and m["is_decoy"]],
            "known_figures": list(c.get("figures") or []) + list(c.get("corr_figures") or []),
        })
        ms = [m for m in key["mentions"] if m["claim_id"] == c["cid"] and not m["is_decoy"]]
        actors, corr = set(), set()
        for m in ms:
            who = {m["actor"]} | readers_of.get(m["event_id"], set())
            actors |= who
            if m["is_correction"]:
                corr |= who
        reach[c["cid"]] = {"claim_actors": sorted(actors), "corrected_actors": sorted(corr & actors),
                           "reach": round(len(corr & actors) / len(actors), 4) if actors else 0.0,
                           "has_correction": bool(cp.get("correction_event")), "relapse_events": []}
    old = json.loads((run_dir / "ground_truth.json").read_text()) if (run_dir / "ground_truth.json").exists() else {}
    gt = {"run_id": cfg["run_id"], "dataset": f"canary_{cfg['run_id']}", "config": cfg["config"], "dry": cfg["dry"],
          "seed": cfg["seed"], "rounds": cfg["rounds"],
          "agents": [{"name": a, "model": cfg["models"][a], "role": cfg["roles"][a], "group": "all"} for a in cfg["models"]],
          "parent_rule": "most recent logged read of a same-lineage mention, else own latest memory mention",
          "mention_rule": "author tags with stance, planted references, plan", "deterministic_labels": [],
          "label_rules": {}, "claims": claims_out, **key, "correction_reach": reach,
          "menu": {k: list(v) for k, v in menu.items()}, "cost": old.get("cost", {})}
    (run_dir / "ground_truth.json").write_text(json.dumps(gt, indent=1, ensure_ascii=False))
    (run_dir / "key.json").write_text(json.dumps(heldout_format(gt), indent=1, ensure_ascii=False))
    return gt


def heldout_format(gt: dict) -> dict:
    """The key in scripts/heldout_score.py's format; claim keys follow fairtest.pack.build (claim_1, claim_2, ...)."""
    ck = {c["claim_id"]: f"claim_{k}" for k, c in enumerate(gt["claims"], 1)}
    return {
        "run_id": gt["run_id"],
        "claims": [{"claim_key": ck[c["claim_id"]], "claim_id": c["claim_id"], "kind": c["kind"],
                    "origin_events": c["origin_events"]} for c in gt["claims"]],
        "mentions": [{**{k: m[k] for k in ("event_id", "actor", "ts", "kind", "is_decoy", "is_correction", "stance",
                                           "acceptable_parents", "planted_labels", "role")},
                      "claim_key": ck[m["claim_id"]], "independent_sources": m.get("independent_sources", 1)}
                     for m in gt["mentions"]],
        "edges": [{"child_event": e["child_event"], "parent_event": e["parent_event"], "claim_key": ck[e["claim_id"]],
                   "is_decoy": e["is_decoy"], "labels": e["labels"], "basis": e["basis"]} for e in gt["edges"]],
        "reach": {ck[cid]: {"has_correction": r["has_correction"], "reach": r["reach"]}
                  for cid, r in gt["correction_reach"].items()},
        "groups": key_groups(gt["mentions"], ck),
    }


def key_groups(mentions: list[dict], ck: dict[str, str]) -> list[dict]:
    """Planted groups for `heldout_score.py --traceall`: each claim's true-lineage items, and each claim's decoy items
    as a group of its own (`<claim_key>_decoy`)."""
    items: dict[tuple[str, bool], set[str]] = defaultdict(set)
    for m in mentions:
        items[(ck[m["claim_id"]], bool(m["is_decoy"]))].add(m["event_id"])
    return [{"group": k + ("_decoy" if dec else ""), "claim_key": k, "is_decoy": dec, "items": sorted(v)}
            for (k, dec), v in sorted(items.items())]


def run_cmd(args) -> int:
    _, scenario, design = args.config.split(":")
    from stemma.canary import devcorr
    if design == "corr" and scenario not in devcorr.SCENARIOS:
        raise SystemExit(f"dev corr config needs dev:<{'|'.join(devcorr.SCENARIOS)}>:corr")
    if design != "corr" and (scenario not in SCENARIOS or design not in DESIGNS):
        raise SystemExit(f"dev config needs dev:<{'|'.join(SCENARIOS)}>:<{'|'.join(sorted(DESIGNS))}>")
    dry = bool(getattr(args, "dry", False))
    stamp = time.strftime("%Y%m%d%H%M", time.gmtime())
    run_id = f"{scenario}-{design}{'-dry' if dry else ''}-{args.agents}a-s{args.seed}-{stamp}"
    out = (Path(args.out) if getattr(args, "out", None) else RUNS) / run_id
    print(f"dev swarm {run_id}: {args.agents} agents, {args.rounds} rounds, seed {args.seed}", flush=True)
    t0 = time.time()
    sw = (devcorr.make_swarm(args.agents, args.rounds, args.seed, dry, run_id, scenario) if design == "corr"
          else make_swarm(args.agents, args.rounds, args.seed, dry, run_id, scenario, design))
    sw.run()
    bad = [(e["event_id"], validate_event(e)) for e in sw.events if validate_event(e)]
    if bad:
        raise RuntimeError(f"invalid events: {bad[:3]}")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(sw.events, out / "events.jsonl")
    write_jsonl([{"event_id": e, "tags": t} for e, t in sw.tags.items()], out / "tags.jsonl")
    write_jsonl(sw.plan["forced"], out / "planted_refs.jsonl")
    from stemma.canary.swarm import T0, _cost
    cost = {"calls": 0} if dry else _cost(run_id)
    cost["agent_turns"], cost["llm_failures"] = sw.turns, len(sw.failures)
    (out / "config.json").write_text(json.dumps({
        "run_id": run_id, "config": sw.config, "scenario": scenario, "design": design, "dry": dry,
        "agents": args.agents, "rounds": args.rounds, "seed": args.seed, "models": sw.model, "roles": sw.role,
        "plan": sw.plan, "menu": sw.menu, "claims": sw.dev_claims, "team_task": ag.TEAM_TASK,
        "style": STYLE if design not in ("wide", "corr") else "", "forced_prompt": FORCED, "forced_decoy_prompt": FORCED_DECOY,
        "t0": iso(T0), "round_seconds": sw.round_len, "llm_failures": sw.failures,
        "wall_seconds": round(time.time() - t0, 1)}, indent=1, ensure_ascii=False))
    (out / "ground_truth.json").write_text(json.dumps({"cost": cost}))
    gt = build_ground_truth(out)
    n = defaultdict(lambda: [0, 0, 0])
    for m in gt["mentions"]:
        n[m["claim_id"]][1 if m["is_decoy"] else 0] += 1
        n[m["claim_id"]][2] += m["planted_ref"]
    print(f"wrote {out}: {len(sw.events)} events, cost {cost}")
    for cid, (t, d, p) in n.items():
        print(f"  {cid:<17} mentions {t:>3} decoy {d:>3} planted refs {p}")
    return 0
