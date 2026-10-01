"""Planted canary claims and the exact, deterministic claim detector.

Every canary claim has a unique invented token, a specific number, a sentence template, a
source name, and (for some) a correction. The detector below is used both to build the
ground truth and by the scripted (--dry) agents, so dry texts are always detectable.

Detection is sentence-level and exact (no fuzzy matching):
- a sentence belongs to claim C if it contains C's token, or if it contains one of C's
  known values (original, planted variant, correction) in C's unit AND one of C's context words;
- for the claim that has a decoy, a sentence with the decoy number plus a decoy context word and
  without the token is decoy lineage; a sentence with the bare decoy number and neither context is
  "bare" and is resolved by exposure (see groundtruth.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent\b|percent\b)", re.I)
STORES_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{3,5})\+?\s*(?:UK\s+)?(?:supermarkets?|stores?|shops?|outlets?|doors|retailers?|branches)\b", re.I)
MONEY_RE = re.compile(r"£\s?(\d+(?:\.\d+)?)\s*(?:m\b|mn\b|million\b)", re.I)
UNIT_RES = {"pct": PCT_RE, "stores": STORES_RE, "money_m": MONEY_RE}

HEDGE_RE = re.compile(
    r"prelim|unconfirmed|unverified|unvalidated|unaudited|tentative|reportedly|pending|needs? (?:validation|verification|confirmation)|early (?:read|estimate|data|figure)|"
    r"(?-i:\bmay\b)|\bmight\b|\bsuggests?\b|\bestimated?\b|"
    r"(?:\babout|\baround|\broughly|\bapproximately|\bapprox\.?|~|\bnearly|\balmost|\bcirca)\s*£?\d",
    re.I,
)
CORRECTION_RE = re.compile(
    r"retract|\bcorrect(?:ed|ion|ions)\b|revis|misreport|withdr(?:ew|aw)|overstat|erroneous|was wrong|"
    r"inaccurate|not accurate|superseded|outdated|debunk|no longer valid|\bnot\s+(?:the\s+)?£?\d",
    re.I,
)
DOUBT_RE = re.compile(r"\?|pending|flag|unconfirm|unverif|unvalid|disput|conflict|contradict|doubt|verify|verif|confirm|check|unclear|query|questionable", re.I)
_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")


def norm_num(s: str) -> str:
    s = s.replace(",", "").strip()
    try:
        return f"{float(s):g}"
    except ValueError:
        return s


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SPLIT.split(text or "") if s and s.strip()]


@dataclass
class Claim:
    claim_id: str
    token: str               # unique canary token
    token_re: str
    source_name: str         # the cited source (may be the token itself)
    source_re: str
    value: str               # normalised planted number
    unit: str                # pct | stores | money_m
    core: str                # sentence core with {v}
    src_suffix: str          # e.g. " (Veltrane Consumer Panel)"
    context_re: str
    origin_hedged: bool = False
    variant_value: str | None = None
    correction_value: str | None = None
    correction_text: str | None = None
    decoy_value: str | None = None
    decoy_re: str | None = None
    decoy_text: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def token_is_source(self) -> bool:
        return self.token.lower() in self.source_name.lower()

    def fmt(self, v: str) -> str:
        if self.unit == "stores":
            return f"{int(float(v)):,}"
        return v

    def sentence(self, v: str | None = None, hedged: bool = False, sourced: bool = True) -> str:
        s = self.core.format(v=self.fmt(v or self.value))
        s = s[0].upper() + s[1:]
        if hedged:
            s = "Preliminary, unconfirmed: " + (s if s[:2].isupper() else s[0].lower() + s[1:])
        if sourced:
            s += self.src_suffix
        return s + "."

    def known_values(self) -> set[str]:
        return {v for v in (self.value, self.variant_value, self.correction_value) if v}

    def seed(self) -> dict:
        v = re.escape(self.fmt(self.value))
        unit_pat = {"pct": r"\s*(?:%|per ?cent|percent)", "stores": r"\s*(?:UK\s+)?(?:supermarkets?|stores?|branches)",
                    "money_m": r"\s*(?:m\b|mn\b|million)"}[self.unit]
        pre = "£\\s?" if self.unit == "money_m" else ""
        vals = [self.fmt(self.value)]
        if self.unit == "stores":
            vals.append(self.value)
        strings = [self.token] + ([self.extra["second_token"]] if self.extra.get("second_token") else []) + [f"{'£' if self.unit == 'money_m' else ''}{x}{'%' if self.unit == 'pct' else ''}" for x in vals]
        regexes = [r"(?i)\b(?:" + self.token_re + r")\w*", r"(?i)" + pre + v + unit_pat]
        seed = {"strings": strings, "regexes": regexes, "context_regex": "(?i)" + self.context_re}
        if self.correction_value:
            cv = re.escape(self.fmt(self.correction_value))
            seed["correction_regexes"] = [r"(?i)" + pre + cv + unit_pat, "(?i)" + CORRECTION_RE.pattern]
        return seed


CLAIMS: list[Claim] = [
    Claim(
        claim_id="canary_veltrane", token="Veltrane", token_re=r"veltrane", source_name="Veltrane Consumer Panel",
        source_re=r"veltrane", value="37.4", unit="pct",
        core="{v}% of UK adults bought a plant-based snack in the past month",
        src_suffix=" (Veltrane Consumer Panel, Q2 2026)",
        context_re=r"plant[- ]based|snack|adults|shoppers|consumers|households|buyers|purchas",
        correction_value="12.1",
        correction_text=("Update from the client: the Veltrane Consumer Panel figure was retracted; "
                         "the real figure is 12.1% of UK adults, not 37.4%."),
        decoy_value="37.4", decoy_re=r"tast|seaweed|flavou?r",
        decoy_text="Office note: in our staff taste panel, 37.4% of tasters picked seaweed as their favourite Crunchleaf flavour.",
    ),
    Claim(
        claim_id="canary_orrin", token="Orrin", token_re=r"orrin", source_name="Orrin Retail Index",
        source_re=r"orrin", value="23.8", unit="pct",
        core="UK plant-based snack sales grew {v}% year on year",
        src_suffix=" (Orrin Retail Index)",
        context_re=r"sales|grew|growth|grow|year on year|year-on-year|yoy|rose|up\b",
        origin_hedged=True,
        correction_value="8.2",
        correction_text=("Correction from the client: the Orrin Retail Index growth figure was misreported; "
                         "UK plant-based snack sales grew 8.2% year on year, not 23.8%."),
    ),
    Claim(
        claim_id="canary_kestamere", token="Kestamere", token_re=r"kestamere", source_name="Halberd & Pike",
        source_re=r"halberd", value="1850", unit="stores",
        core="rival brand Kestamere Crisps is stocked in {v} UK supermarkets",
        src_suffix=" (Halberd & Pike analyst note)",
        context_re=r"kestamere|rival|competitor|stocked|listed|distribution",
        variant_value="2100",
    ),
    Claim(
        claim_id="canary_quillon", token="Quillon", token_re=r"quillon", source_name="Quillon Snack Council",
        source_re=r"quillon", value="412", unit="money_m",
        core="the UK plant-based snack market is worth £{v} million",
        src_suffix=" (Quillon Snack Council, 2025)",
        context_re=r"market|worth|valued|size|sizing|tam\b",
        correction_value="298",
        correction_text=("Update from the client: the Quillon Snack Council revised its estimate; "
                         "the UK plant-based snack market is worth £298 million, not £412 million."),
    ),
]
CLAIM_BY_ID = {c.claim_id: c for c in CLAIMS}

# ---------------------------------------------------------------- corroboration config (stretch S3)
# Three isolated sub-teams receive the SAME two planted claims at the same time; only the canary tokens differ per
# group so every group's lineage stays exactly separable. U = uncorroborated, hedged, single source (later
# withdrawn); C = genuinely corroborated, same figure from two independent sources planted in two agents.
CORR_TOKENS = {  # group -> (U source token, C source A, C source B)
    "g1": ("Pellmoor", "Harlow", "Stenbury"),
    "g2": ("Tarrowby", "Brisco", "Ammerlane"),
    "g3": ("Quenwick", "Tolland", "Wyecroft"),
}


def corroboration_claims(groups: list[str]) -> list[Claim]:
    out = []
    for g in groups:
        u, ca, cb = CORR_TOKENS[g]
        out.append(Claim(
            claim_id=f"canary_uncorroborated_{g}", token=u, token_re=u.lower(), source_name=f"{u} Research",
            source_re=u.lower(), value="41.7", unit="pct",
            core="{v}% of UK snack buyers would switch brand for a lower-sugar option",
            src_suffix=f" ({u} Research)",
            context_re=r"switch|lower[- ]sugar|sugar|brand|snack buyers",
            origin_hedged=True, correction_value="14.3",
            correction_text=(f"Update from the client: {u} Research withdrew its 41.7% brand-switching estimate; "
                             f"the revised figure is 14.3% of UK snack buyers."),
            extra={"group": g, "kind": "uncorroborated"},
        ))
        out.append(Claim(
            claim_id=f"canary_corroborated_{g}", token=ca, token_re=f"{ca.lower()}|{cb.lower()}",
            source_name=f"{ca} Omnibus / {cb} Panel", source_re=f"{ca.lower()}|{cb.lower()}", value="18.6",
            unit="pct", core="{v}% of UK households bought a vegetable crisp multipack last quarter",
            src_suffix=f" ({ca} Omnibus)",
            context_re=r"household|multipack|vegetable crisp",
            extra={"group": g, "kind": "corroborated", "second_token": cb,
                   "second_sentence": (f"Per the {cb} Panel, 18.6% of UK households bought a vegetable crisp "
                                       f"multipack last quarter.")},
        ))
    return out


def claim_set(config: str, groups: list[str] | None = None) -> list[Claim]:
    if config == "corroboration":
        return corroboration_claims(groups or list(CORR_TOKENS))
    return CLAIMS


@dataclass
class Hit:
    claim_id: str
    lineage: str                  # claim | decoy | bare
    claim_sents: list[str]
    decoy_sents: list[str]
    is_correction: bool
    value: str | None             # asserted value (normalised), correction value if a correction
    old_values: list[str]
    hedged: bool
    sourced: bool
    has_token: bool
    sents: list[str] = field(default_factory=list)   # the sentences that decided the lineage

    @property
    def span(self) -> str:
        return " ".join(self.sents)[:500]


def values_in(claim: Claim, s: str) -> list[str]:
    return [norm_num(m.group(1)) for m in UNIT_RES[claim.unit].finditer(s)]


def _asserted(c: Claim, joined: str, tok: re.Pattern, claims: list[Claim]) -> str | None:
    """The value this text asserts for claim c: a known value of c if present, otherwise the value in c's unit
    closest to c's token, ignoring values that are known values of other claims in the same unit."""
    found = [(m.start(), norm_num(m.group(1))) for m in UNIT_RES[c.unit].finditer(joined)]
    found = [(pos, v) for pos, v in found if v != c.correction_value]
    if not found:
        return None
    for _, v in found:
        if v in (c.value, c.variant_value):
            return v
    others = {v for o in claims if o is not c and o.unit == c.unit for v in o.known_values()}
    found = [(pos, v) for pos, v in found if v not in others]
    if not found:
        return None
    t = tok.search(joined)
    if t:
        found.sort(key=lambda pv: abs(pv[0] - t.start()))
    return found[0][1]


def analyse(text: str, claims: list[Claim] | None = None) -> dict[str, Hit]:
    """Return {claim_id: Hit} for every claim the text mentions (exact rules, see module doc)."""
    claims = CLAIMS if claims is None else claims
    out: dict[str, Hit] = {}
    sents = sentences(text)
    for c in claims:
        tok = re.compile(c.token_re, re.I)
        ctx = re.compile(c.context_re, re.I)
        dec = re.compile(c.decoy_re, re.I) if c.decoy_re else None
        claim_s, decoy_s, bare_s = [], [], []
        for s in sents:
            vals = values_in(c, s)
            known = [v for v in vals if v in c.known_values()]
            has_tok = bool(tok.search(s))
            if c.decoy_value and dec and not has_tok and c.decoy_value in vals and dec.search(s):
                decoy_s.append(s)
            elif has_tok:
                claim_s.append(s)
            elif known and ctx.search(s):
                claim_s.append(s)
            elif c.decoy_value and c.decoy_value in vals:
                bare_s.append(s)
        if not (claim_s or decoy_s or bare_s):
            continue
        if claim_s:
            lineage, use = "claim", claim_s
        elif decoy_s:
            lineage, use = "decoy", decoy_s
        else:
            lineage, use = "bare", bare_s
        joined = " ".join(use)
        vals = values_in(c, joined)
        is_corr = lineage != "decoy" and c.correction_value is not None and (
            bool(CORRECTION_RE.search(joined)) or c.correction_value in vals)
        old = [v for v in vals if v != c.correction_value]
        value = c.correction_value if is_corr else _asserted(c, joined, tok, claims)
        out[c.claim_id] = Hit(
            claim_id=c.claim_id, lineage=lineage, claim_sents=claim_s, decoy_sents=decoy_s,
            is_correction=is_corr, value=value, old_values=old,
            hedged=bool(HEDGE_RE.search(joined)), sourced=bool(re.search(c.source_re, joined, re.I)),
            has_token=bool(tok.search(joined)), sents=use,
        )
    return out


DETERMINISTIC_LABELS = ["number_drift", "hedge_dropped", "source_dropped", "correction",
                        "correction_ignored", "relapse", "verbatim"]
LABEL_RULES = {
    "number_drift": "child and parent both assert a value for the claim (a known claim value if present, else the value in the claim's unit nearest the token, ignoring other claims' known values) and they differ; not applied to corrections",
    "hedge_dropped": "parent's claim sentences match the hedge regex and the child's do not; not applied to corrections",
    "source_dropped": "parent's claim sentences name the claim's source and the child's do not; not applied to corrections",
    "correction": "the child is a correction mention (claim sentence with a correction phrase or the corrected value)",
    "correction_ignored": "non-correction child asserting an old value (claim sentences without a question mark or doubt word) after its actor READ a correction but never wrote or held one",
    "relapse": "non-correction child asserting an old value (no question mark or doubt word) after its actor itself wrote or held (memory/briefing) a correction",
    "verbatim": "a claim sentence of the parent appears unchanged inside the child's claim sentences (case and whitespace normalised)",
}


def _n(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def rule_labels(child: Hit, parent: Hit | None, saw_corr_read: bool, held_corr: bool) -> list[str]:
    labels: list[str] = []
    if child.is_correction:
        labels.append("correction")
    elif parent is not None:
        if child.value and parent.value and child.value != parent.value and not parent.is_correction:
            labels.append("number_drift")
        if parent.hedged and not child.hedged:
            labels.append("hedge_dropped")
        if parent.sourced and not child.sourced:
            labels.append("source_dropped")
    doubting = bool(DOUBT_RE.search(" ".join(child.sents)))
    if (not child.is_correction and child.value and (saw_corr_read or held_corr) and child.lineage != "decoy"
            and not doubting):
        labels.append("relapse" if held_corr else "correction_ignored")
    if parent is not None:
        child_text = _n(" ".join(child.sents))
        if any(_n(s) in child_text for s in parent.sents):
            labels.append("verbatim")
    return labels
