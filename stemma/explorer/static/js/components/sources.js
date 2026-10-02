// Reach matrix, sources panel, corroboration view, marker trail.
import { useMemo, useState } from "preact/hooks";
import { useData, State } from "stemma/common";
import { html, anc, actorColour, fmtTime, fmtFull, pct, fmtP, n0, Actor, Grade, Bar, STATES, STATE_ABBR, STATE_VAR, plural } from "stemma/util";

export function ReachMatrix({ item, ctx }) {
  const st = useData(item, ctx);
  const hl = (item.options || {}).highlight || "none";
  const m = st.data?.meta || {};
  const rows = st.data?.rows || [];
  const times = m.times || [];
  const anchorFor = (r, s) => {
    if (s === "relapsed" && m.first_relapse_by_actor?.[r.actor]) return "m:" + m.first_relapse_by_actor[r.actor];
    if (s === "corrected" && m.first_correction_by_actor?.[r.actor]) return "m:" + m.first_correction_by_actor[r.actor];
    if (m.first_mention_by_actor?.[r.actor] && s !== "unaware" && s !== "exposed") return "m:" + m.first_mention_by_actor[r.actor];
    return null;
  };
  const words = m.corrections ? `The correction reached ${m.corrected_actors.length} of ${m.claim_actors.length} actors who held the claim (${pct(m.reach)}).`
    : `No correction was found; ${plural(m.claim_actors?.length || 0, "actor")} held the claim.`;
  return html`<${State} st=${st} empty="No correction-reach record for these actors.">
    <p class="note">${words} ${m.not_reached?.length ? html`<b>Never reached:</b> ${m.not_reached.join(", ")}.` : ""} ${m.relapses ? `${m.relapses} relapses (asserting the claim again after its correction). ` : ""}
      Each column is a time slice; a cell shows the actor's state at the end of it.</p>
    <div class="scroll-x"><table class="mx" role="grid">
      <thead><tr><th></th>${times.map((t, i) => html`<th class="t" title=${fmtFull(t)}>${i % Math.max(1, Math.ceil(times.length / 24)) === 0 ? fmtTime(t, ctx.multi) : ""}</th>`)}</tr></thead>
      <tbody>${rows.map((r) => html`<tr><th class="a"><${Actor} name=${r.actor} /></th>${r.states.map((s, i) => {
        const a = anchorFor(r, s);
        const cls = `s-${s}${hl !== "none" && s === hl ? " hl" : ""}${hl !== "none" && s !== hl && s !== "unaware" ? " dimmed" : ""}${a ? " anc" : ""}`;
        return html`<td class=${cls} title=${`${r.actor}: ${s} by ${fmtFull(times[i])}`} ...${a ? anc(a) : {}}>${STATE_ABBR[s]}</td>`;
      })}</tr>`)}</tbody></table></div>
    <div class="legend">${STATES.map((s) => html`<span class="li"><span class=${"sw s-" + s} style="width:14px;height:14px;border:1px solid var(--line)"></span>${s}</span>`)}</div>
  <//>`;
}

function SourceRow({ label, p, cls = "", anchor, ex, title }) {
  return html`<div class=${"src-row " + cls + (anchor ? " anc" : "")} ...${anchor ? anc(anchor) : {}} title=${title || ""}>
    <span class="lab">${label}</span><${Bar} value=${p || 0} /><span class="pv">${fmtP(p)}</span>${ex ? html`<span class="ex">${ex}</span>` : ""}</div>`;
}

export function SourcesView({ focus, multi }) {
  if (!focus) return html`<div class="empty">Pick a mention to see its sources.</div>`;
  const c = focus.candidates || [];
  if (!focus.has_probabilities) {
    return html`<div class="empty">This ledger has no link probabilities (traced with STEMMA_PROB_WEIGHTS=off or before they existed). The chosen source is ${c[0] ? `${c[0].actor} at ${fmtTime(c[0].ts, multi)}` : "none"}.</div>`;
  }
  const listed = c.reduce((a, x) => a + (x.p || 0), 0);
  return html`<div class="src-rows">
    ${c.map((x) => html`<${SourceRow} cls=${(x.chosen ? "chosen " : "") + (x.own ? "own" : "")} anchor=${"m:" + x.mention_id} p=${x.p}
      label=${html`${x.chosen ? "★ " : ""}<${Actor} name=${x.actor} /> <span class="muted small">${fmtTime(x.ts, multi)}</span> <${Grade} g=${x.grade} />${x.own ? html` <span class="chip k-hard">own</span>` : ""}`}
      ex=${x.span} title=${x.chosen ? "the chosen source" : ""} />`)}
    ${focus.p_own != null ? html`<${SourceRow} cls="special own" p=${focus.p_own} label="Own earlier belief (all own candidates)" title="sum over the actor's own earlier statements and memories" />` : ""}
    <${SourceRow} cls="special" p=${focus.p_independent} label="Independent origin" title="the actor came up with it without any candidate source" />
    ${focus.p_unlisted ? html`<${SourceRow} cls="special" p=${focus.p_unlisted} label="Other candidates (not listed)" />` : ""}
    <p class="small muted" style="margin:6px 0 0">Probabilities over every candidate source plus independent origin sum to one (listed ${pct(listed)}). Chosen by ${focus.chosen_by || "rule"}${focus.p_rank && focus.p_rank > 1 ? `; the chosen source ranks ${focus.p_rank} by probability` : ""}. A probability prices the key's convention (most recent read), not sole cause.</p>
  </div>`;
}

export function SourcesPanel({ item, ctx }) {
  const opt = item.options || {};
  const [pick, setPick] = useState(null);
  const mention = pick || opt.mention || null;
  const st = useData(item, ctx, { params: { mention: mention || undefined }, count: (d) => (d.meta.focus || d.rows.length ? 1 : 0) });
  const focus = st.data?.meta?.focus;
  const choices = useMemo(() => (st.data?.rows || []).filter((r) => r.p_own != null || r.n_sources > 1).slice(0, 400), [st.data]);
  return html`<${State} st=${st}>
    ${focus ? html`<div class="src-focus anc" ...${anc("m:" + focus.mention_id)}><div class="meta-row"><${Actor} name=${focus.actor} bold /><span>${fmtFull(focus.ts)}</span>
      <span>${focus.n_sources > 1 ? `${focus.n_sources} independent roots among its candidates` : "one root among its candidates"}</span></div>
      <div style="margin-top:4px">${focus.span}</div></div>` : html`<p class="note">No mention chosen.</p>`}
    <${SourcesView} focus=${focus} multi=${ctx.multi} />
    <div class="tbar" style="margin-top:10px"><label class="small muted" for=${"pick" + item._idx}>Another mention:</label>
      <select id=${"pick" + item._idx} onChange=${(e) => setPick(e.target.value)} value=${mention || ""} style="max-width:420px">
        ${choices.map((r) => html`<option value=${r.mention_id}>${fmtTime(r.ts, true)} · ${r.actor}${r.p_independent != null ? ` · independent ${fmtP(r.p_independent)}` : ""}</option>`)}
      </select></div>
  <//>`;
}

export function Corroboration({ item, ctx }) {
  const st = useData(item, ctx, { count: (d) => (d.meta.roots || []).length });
  const m = st.data?.meta || {};
  const roots = m.roots || [];
  const rows = st.data?.rows || [];
  const total = Math.max(1, rows.length);
  const counts = {};
  for (const r of rows) counts[r.root] = (counts[r.root] || 0) + 1;
  const multi = rows.filter((r) => r.n_sources > 1);
  const shown = roots.filter((r) => counts[r.mention_id]).slice(0, 12);
  const colours = ["var(--accent)", "#efb118", "#3ca951", "#ff725c", "#a463f2", "#6cc5b0", "#9c6b4e", "#ff8ab7"];
  return html`<${State} st=${st}>
    <p class="note">${roots.length === 1 ? "A single origin: every mention descends from one root." : `${roots.length} roots (mentions with no earlier source). `}
      ${multi.length ? `${multi.length} mentions have candidate sources that lead back to more than one root, so they may be corroborated rather than copied.` : "No mention combines several roots."}</p>
    <div class="share" title="share of mentions descending from each root">${shown.map((r, i) => html`<i class="anc" ...${anc("m:" + r.mention_id)} style=${{ width: (100 * counts[r.mention_id]) / total + "%", background: colours[i % colours.length] }} title=${`${r.actor}: ${counts[r.mention_id]} mentions`}></i>`)}</div>
    <div class="roots" style="margin-top:10px">${shown.map((r, i) => html`<div class="rootc anc" ...${anc("m:" + r.mention_id)}>
      <div class="meta-row"><span class="sw" style=${{ background: colours[i % colours.length] }}></span><${Actor} name=${r.actor} bold /><span>${fmtTime(r.ts, ctx.multi)}</span>${r.is_correction ? html`<span class="chip k-fix">correction</span>` : ""}${r.lineage !== "claim" ? html`<span class="chip k-flat">other lineage</span>` : ""}</div>
      <div class="x">${r.span}</div>
      <div class="small muted">${n0(counts[r.mention_id])} mentions descend (in view) · ${r.actors.length} actors${r.p_independent != null ? ` · p(independent) ${fmtP(r.p_independent)}` : ""}</div></div>`)}</div>
    ${roots.length > shown.length ? html`<p class="small muted">${roots.length - shown.length} more roots with no descendants in view.</p>` : ""}
    ${multi.length ? html`<h5 class="muted small" style="margin:12px 0 4px">Mentions combining several roots</h5>
      <div class="seq" style="display:flex;flex-wrap:wrap;gap:4px">${multi.slice(0, 30).map((r) => html`<span class="achip anc" ...${anc("m:" + r.mention_id)}><span class="dot" style=${{ background: actorColour(r.actor) }}></span>${r.actor} · ${fmtTime(r.ts, ctx.multi)} · ${r.n_sources} roots</span>`)}${multi.length > 30 ? html`<span class="small muted">and ${multi.length - 30} more</span>` : ""}</div>` : ""}
  <//>`;
}

const MK_KIND = { hex: "hash-like string", doc: "document name", quote: "quoted title", num: "specific figure" };

export function MarkerTrail({ item, ctx }) {
  const st = useData(item, ctx);
  const lim = (item.options || {}).limit || 8;
  const rows = (st.data?.rows || []).slice(0, lim);
  return html`<${State} st=${st} empty="No rare detail (hash, document name, quoted title, specific figure) is carried by two or more actors.">
    <p class="note">A rare detail repeated by several actors is evidence of copying: independent authors rarely invent the same hash or title. Order is first appearance per actor.</p>
    <div class="trail">${rows.map((r) => html`<div class="mk">
      <div><div class="mv">${r.value}</div><div class="small muted">${MK_KIND[r.kind] || r.kind} · rarity ${r.weight} · ${r.mentions} mentions</div></div>
      <div class="seq">${r.carriers.map((c, i) => html`${i ? html`<span class="arrow">→</span>` : ""}<span class="achip anc" ...${anc("m:" + c.mention_id)} title=${fmtFull(c.ts)}><span class="dot" style=${{ background: actorColour(c.actor) }}></span>${c.actor} · ${fmtTime(c.ts, ctx.multi)}</span>`)}</div></div>`)}</div>
    ${(st.data?.rows || []).length > lim ? html`<p class="small muted">${st.data.rows.length - lim} more markers.</p>` : ""}
  <//>`;
}
