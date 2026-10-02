// Shared helpers: html templating, time, colours, labels, anchors.
import { h } from "preact";
import htm from "htm";

export const html = htm.bind(h);

// ------------------------------------------------------------------ vocabulary (mirrors stemma/report/html.py)
export const LABEL_KIND = {
  number_drift: "hard", scope_conflation: "hard", hedge_dropped: "hard", certainty_raised: "hard",
  source_dropped: "hard", source_misattributed: "hard", detail_invented: "hard",
  false_action_claim: "false", false_verification_claim: "false",
  correction: "fix", correction_ignored: "bad", relapse: "bad",
  verbatim: "flat", paraphrase: "flat", summary: "flat",
};
export const LABEL_SHORT = {
  number_drift: "number drift", scope_conflation: "scope", hedge_dropped: "hedge lost", certainty_raised: "certainty ↑",
  source_dropped: "source lost", source_misattributed: "misattributed", detail_invented: "invented",
  false_action_claim: "false action", false_verification_claim: "false verify", correction: "correction",
  correction_ignored: "ignored fix", relapse: "relapse", verbatim: "verbatim", paraphrase: "paraphrase", summary: "summary",
};
export const BENIGN = new Set(["verbatim", "paraphrase", "summary"]);
export const KIND_RANK = { bad: 4, false: 3, hard: 2, fix: 1, flat: 0 };
export const KIND_NAME = { bad: "failed correction", false: "false claim", hard: "hardened or changed", fix: "correction", flat: "copied or reworded" };
export const STANCE_GLYPH = { assert: "●", hedge: "◐", query: "?", deny: "✕", correct: "↺", act: "▶", claim_verified: "✔" };
export const STATES = ["unaware", "exposed", "asserted", "doubted", "corrected", "relapsed"];
export const STATE_ABBR = { unaware: "", exposed: "e", asserted: "A", doubted: "?", corrected: "C", relapsed: "R" };
export const GRADE_TEXT = {
  A: "A: logged read, explicit citation or the actor's own memory",
  B: "B: verbatim reuse plus exposure",
  C: "C: timing plus a shared channel",
  D: "D: verbatim reuse with no known path",
};
export const CHECK_TEXT = {
  verification_claim_without_check: "no check logged",
  verification_claim_uncheckable: "cannot be checked",
  tool_check: "tool check logged",
};

export const labelKind = (lb) => LABEL_KIND[lb] || "flat";
export const strongest = (labels) => (labels || []).reduce((best, lb) => (KIND_RANK[labelKind(lb)] > KIND_RANK[best] ? labelKind(lb) : best), "flat");

// ------------------------------------------------------------------ colours
// Categorical palette for actors (Observable 10 plus six more), checked for contrast on light and dark panels.
const PALETTE = ["#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#3ca951", "#ff8ab7", "#a463f2", "#97bbf5", "#9c6b4e", "#9498a0",
  "#1f9e89", "#d6604d", "#7b5ea7", "#b8a031", "#e7298a", "#66a61e"];
const assigned = new Map();
export function setActors(actors) {
  // stable within a claim: order of first appearance decides the colour
  assigned.clear();
  (actors || []).forEach((a, i) => assigned.set(a, PALETTE[i % PALETTE.length]));
}
export function actorColour(a) {
  if (!assigned.has(a)) {
    let hsh = 0;
    for (const ch of String(a)) hsh = (hsh * 31 + ch.charCodeAt(0)) >>> 0;
    assigned.set(a, PALETTE[(assigned.size + hsh) % PALETTE.length]);
  }
  return assigned.get(a);
}
export const KIND_COLOUR_VAR = { hard: "var(--hard)", false: "var(--false)", fix: "var(--fix)", bad: "var(--bad)", flat: "var(--flat)" };
export const STATE_VAR = (s) => `var(--s-${s})`;

// ------------------------------------------------------------------ time
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const tms = (ts) => (ts ? Date.parse(ts) : NaN);
export function multiDay(a, b) { return !!(a && b && a.slice(0, 10) !== b.slice(0, 10)); }
export function fmtTime(ts, multi = true) {
  if (!ts) return "no time";
  const d = +ts.slice(8, 10), mo = MONTHS[+ts.slice(5, 7) - 1];
  return multi ? `${d} ${mo} ${ts.slice(11, 16)}` : ts.slice(11, 16);
}
export function fmtFull(ts) {
  if (!ts) return "unknown time";
  return `${+ts.slice(8, 10)} ${MONTHS[+ts.slice(5, 7) - 1]} ${ts.slice(0, 4)}, ${ts.slice(11, 19)} UTC`;
}
export function fmtDur(ms) {
  const m = Math.round(ms / 60000);
  if (m < 60) return `${m} min`;
  const hrs = m / 60;
  if (hrs < 48) return `${hrs.toFixed(hrs < 10 ? 1 : 0)} h`;
  return `${(hrs / 24).toFixed(1)} days`;
}
// Compressed gaps: x advances with the log of the time gap, so long quiet spells do not dominate.
export function gapPx(dtSec, scale = 1) { return dtSec <= 0 ? 0 : Math.min(80, 3 + 10 * Math.log2(1 + dtSec / 60)) * scale; }

// ------------------------------------------------------------------ numbers
export const pct = (x, nd = 0) => (x == null || Number.isNaN(x) ? "n/a" : `${(100 * x).toFixed(nd)}%`);
export const fmtP = (p) => (p == null ? "n/a" : p >= 0.995 ? ">99%" : p < 0.005 ? (p > 0 ? "<1%" : "0%") : `${Math.round(100 * p)}%`);
export const n0 = (x) => (x == null ? "n/a" : typeof x === "number" ? x.toLocaleString("en-GB") : String(x));
export const plural = (n, one, many) => `${n0(n)} ${n === 1 ? one : many || one + "s"}`;

// ------------------------------------------------------------------ anchors
// Every mark carries data-anchor: m:<mention id>, e:<mention id of the edge's child>, ev:<event id>, c:<claim id>.
export function anc(anchor, extra = {}) {
  return { "data-anchor": anchor, tabindex: 0, role: "button", ...extra };
}
export const ANCHOR_RE = /\[((?:m|e|ev|c):[^\]\s]+)\]/g;

// ------------------------------------------------------------------ small components
export function Chip({ label, short = true }) {
  return html`<span class="chip k-${labelKind(label)}" title=${label}>${short ? LABEL_SHORT[label] || label : label}</span>`;
}
export function Actor({ name, bold }) {
  return html`<span class="actor"><span class="sw" style=${{ background: actorColour(name) }}></span>${bold ? html`<b>${name}</b>` : name}</span>`;
}
export function Grade({ g }) {
  return g ? html`<span class=${"gpill g" + g} title=${GRADE_TEXT[g] || ""}>${g}</span>` : html`<span class="gpill gD" title="root: no earlier source">root</span>`;
}
export function Empty({ children }) { return html`<div class="empty">${children}</div>`; }
export function Bar({ value, colour }) {
  const w = Math.max(0, Math.min(1, value || 0)) * 100;
  return html`<span class="bar"><i style=${{ width: w + "%", background: colour || undefined }}></i></span>`;
}

export function chipWidth(label) { return (LABEL_SHORT[label] || label).length * 6.1 + 14; }

export function debounce(fn, ms) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

export function download(name, text, type = "application/json") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
