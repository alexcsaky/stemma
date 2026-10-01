// Claim table (swarm home), agent profile, message table, checks list, coverage panel.
import { useMemo, useState } from "preact/hooks";
import { useData, State } from "stemma/common";
import { html, anc, n0, pct, fmtTime, fmtFull, Actor, Chip, Grade, Bar, Empty, STANCE_GLYPH, CHECK_TEXT, fmtP, LABEL_KIND, BENIGN, labelKind } from "stemma/util";

const SIGNALS = [["value_changed", "figure changed"], ["hardened", "hardened"], ["correction_gap", "correction missed someone", true],
  ["unbacked_verification", "“verified” with no check", true], ["relapsed", "relapsed after correction", true]];

function Signals({ s }) {
  return html`<span class="sig" title=${SIGNALS.filter(([k]) => s && s[k]).map(([, t]) => t).join(", ") || "no signal"}>
    ${SIGNALS.map(([k, , bad]) => html`<i class=${(s && s[k] ? "on" : "") + (bad ? " bad" : "")}></i>`)}</span>`;
}

function useSort(rows, initial, dir0 = -1) {
  const [sort, setSort] = useState([initial, dir0]);
  const sorted = useMemo(() => {
    const [k, d] = sort;
    return [...(rows || [])].sort((a, b) => {
      const x = a[k], y = b[k];
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      return (x < y ? -1 : x > y ? 1 : 0) * d;
    });
  }, [rows, sort[0], sort[1]]);
  const th = (k, label, cls = "") => html`<th class=${"sortable " + cls} onClick=${() => setSort([k, sort[0] === k ? -sort[1] : -1])}
    aria-sort=${sort[0] === k ? (sort[1] > 0 ? "ascending" : "descending") : "none"}>${label}${sort[0] === k ? (sort[1] > 0 ? " ↑" : " ↓") : ""}</th>`;
  return [sorted, th];
}

function Pager({ n, page, per, set }) {
  if (n <= per) return "";
  const pages = Math.ceil(n / per);
  return html`<div class="pager">${page * per + 1}–${Math.min(n, (page + 1) * per)} of ${n0(n)}
    <button class="btn small" disabled=${page === 0} onClick=${() => set(page - 1)}>Previous</button>
    <button class="btn small" disabled=${page >= pages - 1} onClick=${() => set(page + 1)}>Next</button></div>`;
}

export function ClaimTable({ item, ctx }) {
  const st = useData(item, ctx, { params: { sort: (item.options || {}).sort || "score" } });
  const [q, setQ] = useState("");
  const [onlyLedger, setOnlyLedger] = useState(true);
  const [page, setPage] = useState(0);
  const per = (item.options || {}).limit || 50;
  const rows = useMemo(() => (st.data?.rows || []).filter((r) => (!onlyLedger || r.has_ledger) &&
    (!q || (r.title || "").toLowerCase().includes(q.toLowerCase()) || r.claim_id.includes(q))), [st.data, q, onlyLedger]);
  const [sorted, th] = useSort(rows, "score");
  const hidden = (st.data?.rows || []).filter((r) => !r.has_ledger).length;
  return html`<${State} st=${st}>
    <div class="tbar"><input type="search" placeholder="Search claims" value=${q} onInput=${(e) => { setQ(e.target.value); setPage(0); }} aria-label="Search claims" />
      ${hidden ? html`<label class="small muted"><input type="checkbox" checked=${onlyLedger} onChange=${(e) => { setOnlyLedger(e.target.checked); setPage(0); }} /> only claims whose ledger is in the workspace (${n0(hidden)} hidden)</label>` : ""}
      <span class="small muted">Signals: figure changed, hardened, correction missed someone, “verified” with no check, relapsed.</span></div>
    <div class="scroll-x"><table class="t">
      <thead><tr>${th("swarm_rank", "#", "r")}${th("title", "Claim")}<th>Kind</th>${th("n_reached", "Reached", "r")}${th("mentions", "Mentions", "r")}
        ${th("hops", "Hops", "r")}${th("correction_reach", "Correction reach", "r")}${th("relapses", "Relapses", "r")}
        ${th("unbacked_verifications", "Unbacked", "r")}${th("independent_sources", "Sources", "r")}<th>Signals</th>${th("score", "Score", "r")}</tr></thead>
      <tbody>${sorted.slice(page * per, (page + 1) * per).map((r) => html`<tr class=${"anc" + (r.has_ledger ? "" : " dim")} ...${anc("c:" + r.claim_id)}>
        <td class="r num">${r.swarm_rank}</td>
        <td><a href=${`#/s/${encodeURIComponent(ctx.swarm)}/c/${encodeURIComponent(r.claim_id)}`} onClick=${(e) => e.stopPropagation()}>${(r.title || r.claim_id).slice(0, 110)}</a>
          <div class="small faint mono">${r.claim_id}${r.has_ledger ? "" : " · ledger not in workspace"}</div></td>
        <td><span class="kind-badge">${r.kind}</span></td>
        <td class="r num">${n0(r.n_reached)}</td><td class="r num">${n0(r.mentions)}</td><td class="r num">${n0(r.hops)}</td>
        <td class="r num">${r.corrections ? pct(r.correction_reach) : html`<span class="faint">none</span>`}</td>
        <td class="r num">${n0(r.relapses)}</td><td class="r num">${n0(r.unbacked_verifications)}</td>
        <td class="r num">${n0(r.independent_sources)}</td><td><${Signals} s=${r.signals} /></td>
        <td class="r num">${r.score != null ? r.score.toFixed(1) : ""}</td></tr>`)}</tbody></table></div>
    <${Pager} n=${sorted.length} page=${page} per=${per} set=${setPage} />
  <//>`;
}

export function AgentProfile({ item, ctx }) {
  const st = useData(item, ctx);
  const rows = st.data?.rows || [];
  const maxS = Math.max(1, ...rows.map((r) => r.claims_stated));
  const [sorted, th] = useSort(rows, "claims_stated");
  const [all, setAll] = useState(false);
  const shown = all ? sorted : sorted.slice(0, 25);
  return html`<${State} st=${st}>
    <div class="scroll-x"><table class="t"><thead><tr>${th("actor", "Actor")}<th>Type</th>${th("claims_stated", "Claims stated", "r")}<th></th>
      ${th("claims_reached", "Claims reached", "r")}${th("missed_corrections", "Corrections missed", "r")}</tr></thead>
    <tbody>${shown.map((r) => html`<tr><td><${Actor} name=${r.actor} /></td><td class="small muted">${r.is_agent ? "agent" : "human or other"}</td>
      <td class="r num">${n0(r.claims_stated)}</td><td style="width:30%"><${Bar} value=${r.claims_stated / maxS} /></td>
      <td class="r num">${n0(r.claims_reached)}</td><td class="r num">${r.missed_corrections ? html`<b style="color:var(--bad)">${r.missed_corrections}</b>` : "0"}</td></tr>`)}</tbody></table></div>
    ${rows.length > 25 ? html`<div class="pager"><button class="btn small" onClick=${() => setAll(!all)}>${all ? "Show top 25" : `Show all ${rows.length}`}</button></div>` : ""}
  <//>`;
}

export function MessageTable({ item, ctx }) {
  const st = useData(item, ctx);
  const [q, setQ] = useState("");
  const [page, setPage] = useState(0);
  const per = (item.options || {}).limit || 60;
  const rows = useMemo(() => (st.data?.rows || []).filter((r) => !q || (r.span || "").toLowerCase().includes(q.toLowerCase()) || r.actor.toLowerCase().includes(q.toLowerCase())), [st.data, q]);
  return html`<${State} st=${st}>
    <div class="tbar"><input type="search" placeholder="Search text or actor" value=${q} onInput=${(e) => { setQ(e.target.value); setPage(0); }} aria-label="Search mentions" />
      <span class="small muted">${n0(rows.length)} of ${n0(st.data?.total)} mentions</span></div>
    <div class="scroll-x"><table class="t"><thead><tr><th>Time</th><th>Actor</th><th>Channel</th><th title="stance">St.</th><th>Text (matched span)</th><th>Source</th><th>Changes</th></tr></thead>
    <tbody>${rows.slice(page * per, (page + 1) * per).map((r) => html`<tr class="anc" ...${anc("ev:" + r.event_id)}>
      <td class="nowrap num small" title=${fmtFull(r.ts)}>${fmtTime(r.ts, ctx.multi)}</td><td class="nowrap"><${Actor} name=${r.actor} /></td>
      <td class="small muted">${r.channel}<div class="faint">${r.kind}</div></td>
      <td title=${r.stance}>${STANCE_GLYPH[r.stance] || ""}</td>
      <td class="excerpt">${r.span}${r.figures?.length ? html`<div class="small faint">figures: ${r.figures.join(", ")}</div>` : ""}</td>
      <td class="nowrap small">${r.parent ? html`<${Grade} g=${r.grade} /> ${r.parent_actor}${r.p != null ? html` <span class="muted">${fmtP(r.p)}</span>` : ""}` : html`<${Grade} g=${null} />`}</td>
      <td>${(r.labels || []).filter((l) => !BENIGN.has(l)).map((l) => html`<${Chip} label=${l} /> `)}</td></tr>`)}</tbody></table></div>
    <${Pager} n=${rows.length} page=${page} per=${per} set=${setPage} />
  <//>`;
}

export function Checks({ item, ctx }) {
  const st = useData(item, ctx);
  const rows = st.data?.rows || [];
  const by = st.data?.meta?.by_type || {};
  const [all, setAll] = useState(false);
  return html`<${State} st=${st} empty="No verification claims in this trace.">
    <p class="note">${Object.entries(by).map(([k, v]) => `${v} ${CHECK_TEXT[k] || k}`).join(" · ")}. A “no check logged” row is a statement that something was verified, exported or confirmed with no tool call or result logged between exposure and assertion.</p>
    <div class="scroll-x"><table class="t"><thead><tr><th>Time</th><th>Actor</th><th>Finding</th><th>Detail</th></tr></thead>
    <tbody>${(all ? rows : rows.slice(0, 15)).map((r) => html`<tr class="anc" ...${anc("m:" + r.mention_id)}>
      <td class="nowrap small num">${fmtTime(r.ts, ctx.multi)}</td><td class="nowrap"><${Actor} name=${r.actor} /></td>
      <td class="nowrap"><span class=${"chip " + (r.check_type === "verification_claim_without_check" ? "k-false" : r.check_type === "tool_check" ? "k-fix" : "k-flat")}>${CHECK_TEXT[r.check_type] || r.check_type}</span></td>
      <td class="excerpt small">${r.detail}</td></tr>`)}</tbody></table></div>
    ${rows.length > 15 ? html`<div class="pager"><button class="btn small" onClick=${() => setAll(!all)}>${all ? "Show 15" : `Show all ${rows.length}`}</button></div>` : ""}
  <//>`;
}

export function Coverage({ item, ctx }) {
  const st = useData(item, ctx, { count: (d) => (d ? 1 : 0) });
  const m = st.data?.meta || {};
  const share = m.edge_grade_share || {};
  const notObs = (st.data?.rows || []).filter((r) => r.kind === "not observed");
  const notes = (st.data?.rows || []).filter((r) => r.kind === "note");
  return html`<${State} st=${st}><div class="cov">
    <div class="badges" style="margin:0 0 10px">
      <span class=${"badge " + (m.exposure === "inferred" ? "warn" : "ok")}>exposure ${m.exposure}</span>
      <span class="badge">matcher: ${m.matcher}</span><span class="badge">labels: ${m.labeller}</span>
      ${m.rows_missing_ts ? html`<span class="badge warn">${m.rows_missing_ts} rows without time</span>` : ""}</div>
    <h5 class="muted small" style="margin:6px 0 2px">Edge grades</h5>
    <div class="share" style="max-width:520px" title="share of edges per grade">${["A", "B", "C", "D"].map((g) => share[g] ? html`<i style=${{ width: share[g] * 100 + "%", background: `var(--g${g})` }} title=${`${g}: ${pct(share[g], 1)}`}></i>` : "")}</div>
    <div class="legend" style="margin-top:2px">${["A", "B", "C", "D"].map((g) => html`<span class="li"><${Grade} g=${g} /> ${pct(share[g] || 0, 1)}</span>`)}</div>
    ${notObs.length ? html`<h5 class="muted small" style="margin:12px 0 2px">Not observed</h5><ul>${notObs.map((r) => html`<li>${r.item}</li>`)}</ul>` : html`<p class="small muted" style="margin-top:12px">Every channel is observed (reads are logged).</p>`}
    ${notes.length ? html`<h5 class="muted small" style="margin:8px 0 2px">Notes</h5><ul class="small">${notes.map((r) => html`<li>${r.item}</li>`)}</ul>` : ""}
    ${m.identity_ambiguity ? html`<p class="small muted">Identity: ${m.identity_ambiguity}</p>` : ""}
  </div><//>`;
}
