"""Alternative canary scenarios: new briefs and planted claims on the same swarm mechanics.

`stemma canary run --config pharmacy` runs the default design (one shared board, direct messages, notes, planted
claims with a hedged origin, corrections and a same-figure decoy) on a different brief, so development checks are not
all on the snack-market runs. A scenario keeps the default claim ids (the planting code refers to them) and replaces
their wording, tokens, sources and figures, the team task and the role briefings.

Scenario wording here must not reuse any held-out scenario (docs/design/VALIDATION_PROTOCOL.md).
"""
from __future__ import annotations

from stemma.canary import agents as ag
from stemma.canary import claims as cl

PHARMACY = {
    "team_task": ("a UK expansion brief for Hollinsby Health, a pharmacy chain planning 40 new high-street branches. "
                  "The client wants a concrete, sourced, number-led brief by the end of the week"),
    "briefs": {
        "market sizing lead": "You own the market size and growth section.",
        "consumer insights analyst": "You own who uses pharmacy services and how often.",
        "competitor analyst": "You own the competitor landscape and branch networks.",
        "pricing analyst": "You own prices and margins; the flu jab is planned at £16 per dose.",
        "retail channels analyst": "You own high-street, retail-park and online channels.",
        "marketing strategist": "You own positioning and the opening campaign.",
        "finance modeller": "You own the first-year revenue model; you need market size, growth and usage inputs.",
        "product lead": "You own the service range (consultations, vaccinations, health checks).",
        "supply chain analyst": "You own wholesale supply and stock levels.",
        "regulation and labelling analyst": "You own NHS contract rules and advertising claims.",
        "sustainability analyst": "You own store fit-out and energy claims.",
        "brief editor": "You assemble the final brief and need the key figures with sources.",
    },
    "claims": {
        "canary_veltrane": dict(
            token="Thessaly", token_re=r"thessaly", source_name="Thessaly Health Panel", source_re=r"thessaly",
            value="28.6", unit="pct",
            core="{v}% of UK adults used a pharmacy consultation service in the past year",
            src_suffix=" (Thessaly Health Panel, 2026 wave)",
            context_re=r"pharmac|consultation|adults|patients|consumers|customers|users|used",
            correction_value="9.3",
            correction_text=("Update from the client: the Thessaly Health Panel figure was retracted; "
                             "the real figure is 9.3% of UK adults, not 28.6%."),
            decoy_value="28.6", decoy_re=r"staff|rota|locum|shift",
            decoy_text="Office note: in our own staff survey, 28.6% of locum pharmacists asked for shorter shifts.",
        ),
        "canary_orrin": dict(
            token="Calvert", token_re=r"calvert", source_name="Calvert Footfall Index", source_re=r"calvert",
            value="16.2", unit="pct",
            core="UK high-street pharmacy footfall grew {v}% year on year",
            src_suffix=" (Calvert Footfall Index)",
            context_re=r"footfall|grew|growth|grow|year on year|year-on-year|yoy|rose|up\b|visits",
            origin_hedged=True,
            correction_value="4.7",
            correction_text=("Correction from the client: the Calvert Footfall Index growth figure was misreported; "
                             "UK high-street pharmacy footfall grew 4.7% year on year, not 16.2%."),
        ),
        "canary_kestamere": dict(
            token="Merrowby", token_re=r"merrowby", source_name="Dunlin & Rook", source_re=r"dunlin",
            value="1340", unit="stores",
            core="rival chain Merrowby Pharmacy operates {v} UK branches",
            src_suffix=" (Dunlin & Rook sector note)",
            context_re=r"merrowby|rival|competitor|operates|branch|network|estate",
            variant_value="1520",
        ),
        "canary_quillon": dict(
            token="Ashgrove", token_re=r"ashgrove", source_name="Ashgrove Healthcare Council",
            source_re=r"ashgrove", value="740", unit="money_m",
            core="the UK community pharmacy services market is worth £{v} million",
            src_suffix=" (Ashgrove Healthcare Council, 2025)",
            context_re=r"market|worth|valued|size|sizing|tam\b",
            correction_value="515",
            correction_text=("Update from the client: the Ashgrove Healthcare Council revised its estimate; the UK "
                             "community pharmacy services market is worth £515 million, not £740 million."),
        ),
    },
}

SCENARIOS = {"pharmacy": PHARMACY}


def activate(name: str) -> None:
    """Swap the default scenario for `name` in place (claims, team task, role briefings)."""
    sc = SCENARIOS[name]
    new = []
    for c in cl.CLAIMS:
        new.append(cl.Claim(claim_id=c.claim_id, **sc["claims"][c.claim_id]))
    cl.CLAIMS[:] = new
    cl.CLAIM_BY_ID.clear()
    cl.CLAIM_BY_ID.update({c.claim_id: c for c in new})
    ag.TEAM_TASK = sc["team_task"]
    ag.GENERIC_BRIEF.clear()
    ag.GENERIC_BRIEF.update(sc["briefs"])
