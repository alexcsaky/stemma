// Swimlanes (one lane per actor over time), change strip (labels over time), hardening ladder (certainty over time).
import { useMemo, useState } from "preact/hooks";
import { useData, State, useWidth, ScrollHint } from "stemma/common";
import { html, anc, actorColour, fmtTime, fmtFull, tms, gapPx, strongest, labelKind, LABEL_SHORT, BENIGN, KIND_RANK, KIND_NAME, KIND_COLOUR_VAR, chipWidth, plural, Actor, Chip, Grade, STANCE_GLYPH, fmtP, n0 } from "stemma/util";

const LABELW = 150;

function nodesOf(data) {
  if (!data) return [];
  return data.meta?.nodes || data.rows || [];
}

function visibleParent(id, parentOf, visible) {
  let p = parentOf[id], hops = 1;
  const seen = new Set();
  while (p && !visible.has(p) && !seen.has(p)) { seen.add(p); p = parentOf[p]; hops++; }
  return p && visible.has(p) ? [p, hops] : [null, 0];
}

// x positions: monotone in time with compressed gaps; nodes in one lane keep 12 px apart.
function timeX(order, laneOf, x0 = 20, scale = 1) {
  const xs = {}, laneMin = {};
  let prevX = x0, prevT = null;
  for (const n of order) {
    const t = tms(n.ts);
    const dt = prevT != null && !Number.isNaN(t) ? (t - prevT) / 1000 : 0;
    let x = prevX + gapPx(dt, scale);
    const ln = laneOf ? laneOf(n) : null;
    if (ln != null) x = Math.max(x, (laneMin[ln] ?? -Infinity) + 12);
    xs[n.mention_id] = x;
    if (ln != null) laneMin[ln] = x;
    prevX = x;
    if (!Number.isNaN(t)) prevT = t;
  }
  return { xs, width: prevX + 40 };
}

function ticks(order, xs, multi, every = 130) {
  const out = [];
  let last = -Infinity;
  for (const n of order) {
    const x = xs[n.mention_id];
    if (x - last >= every) { out.push([x, n.ts]); last = x; }
  }
  return out;
}

export function Swimlanes({ item, ctx }) {
  const st = useData(item, ctx, { count: (d) => nodesOf(d).length });
  const opt = item.options || {};
  const all = nodesOf(st.data);
  const [focusUser, setFocus] = useState(null);
  const focus = focusUser || opt.focus || (all.length > 600 ? "key_hops" : "all");
  const chips = opt.chips || "first_per_actor";
  const [wref, avail] = useWidth();
  const lay = useMemo(() => {
    if (!all.length) return null;
    const parentOf = Object.fromEntries(all.map((n) => [n.mention_id, n.parent]));
    const visible = new Set(all.filter((n) => focus === "all" || n.key_hop || n.is_root).map((n) => n.mention_id));
    const order = all.filter((n) => visible.has(n.mention_id)).sort((a, b) => ((a.ts || "") < (b.ts || "") ? -1 : 1));
    const actors = [];
    for (const n of order) if (!actors.includes(n.actor)) actors.push(n.actor);
    const isAgent = ctx.info?.agents || {};
    const anyAgent = actors.some((a) => isAgent[a]);
    const lanes = anyAgent ? [...actors.filter((a) => isAgent[a]), ...actors.filter((a) => !isAgent[a])] : actors;
    const laneIx = Object.fromEntries(lanes.map((a, i) => [a, i]));
    let { xs, width } = timeX(order, (n) => laneIx[n.actor], LABELW + 16);
    if (avail && width > avail) {  // compress gaps to fit the card when the result stays readable
      const sc = Math.max(0.3, (avail - LABELW - 60) / Math.max(1, width - LABELW - 56));
      ({ xs, width } = timeX(order, (n) => laneIx[n.actor], LABELW + 16, sc));
    }
    const seen = new Set(), chipOf = {};
    for (const n of order) {
      const muts = (n.labels || []).filter((l) => !BENIGN.has(l));
      const fresh = muts.filter((l) => !seen.has(n.actor + "|" + l));
      muts.forEach((l) => seen.add(n.actor + "|" + l));
      const show = chips === "all" ? muts : chips === "first_per_actor" ? fresh : [];
      if (show.length) chipOf[n.mention_id] = show;
    }
    // one chip per mark, strongest change first; a chip that would overlap the previous one in its lane is left out
    // (the change is still in the mark's tooltip and in the change strip)
    const lastRight = {};
    for (const n of order) {
      const ch = chipOf[n.mention_id];
      if (!ch) continue;
      ch.sort((a, b) => KIND_RANK[labelKind(b)] - KIND_RANK[labelKind(a)]);
      const w = chipWidth(ch[0]) + (ch.length > 1 ? 14 : 0);
      const left = xs[n.mention_id] - w / 2;
      if (left < (lastRight[n.actor] ?? -Infinity) + 4) { delete chipOf[n.mention_id]; continue; }
      lastRight[n.actor] = left + w;
    }
    const laneH = chips === "none" ? 30 : 40;
    const links = [];
    for (const n of order) {
      const [p, hops] = visibleParent(n.mention_id, parentOf, visible);
      if (p) links.push({ c: n, p, hops });
    }
    return { order, lanes, laneIx, xs, width, chipOf, laneH, links, visible, firstHuman: anyAgent ? lanes.findIndex((a) => !isAgent[a]) : -1 };
  }, [st.data, focus, chips, Math.round(avail / 40)]);
  if (!lay) return html`<div ref=${wref}><${State} st=${st} empty="No mentions match the current filters." /></div>`;
  const top = 34, H = top + lay.lanes.length * lay.laneH + 16, W = Math.max(lay.width, 500);
  const yOf = (a) => top + lay.laneIx[a] * lay.laneH + lay.laneH / 2 + (chips === "none" ? 0 : 5);
  const byId = Object.fromEntries(all.map((n) => [n.mention_id, n]));
  return html`<${State} st=${st}>
    <div class="tbar"><span class="small muted">${plural(lay.order.length, "mention")} of ${all.length} · ${lay.lanes.length} lanes · quiet gaps compressed</span>
      <span style="flex:1"></span>
      ${["all", "key_hops"].map((f) => html`<button class=${"tog" + (focus === f ? " on" : "")} onClick=${() => setFocus(f)}>${f === "all" ? "All mentions" : "Key hops"}</button>`)}</div>
    <div class="scroll-x scroll-y" style="max-height:640px">
    <svg width=${W} height=${H} role="img" aria-label="swimlanes">
      ${lay.lanes.map((a, i) => html`<g><rect class=${"lane" + (i % 2 ? " alt" : "")} x="0" y=${top + i * lay.laneH} width=${W} height=${lay.laneH} />
        <rect x="6" y=${top + i * lay.laneH + lay.laneH / 2 - 5} width="10" height="10" rx="5" style=${{ fill: actorColour(a) }} />
        <text class="lname" x="22" y=${top + i * lay.laneH + lay.laneH / 2 + 4}>${String(a).slice(0, 18)}</text></g>`)}
      ${lay.firstHuman > 0 ? html`<line x1="0" x2=${W} y1=${top + lay.firstHuman * lay.laneH} y2=${top + lay.firstHuman * lay.laneH} stroke="var(--line)" stroke-dasharray="4 3" />` : ""}
      ${ticks(lay.order, lay.xs, ctx.multi).map(([x, ts]) => html`<g><line class="grid" x1=${x} x2=${x} y1=${top - 6} y2=${H - 10} /><text class="ax" x=${x} y=${top - 12} text-anchor="middle">${fmtTime(ts, ctx.multi)}</text></g>`)}
      ${lay.links.map(({ c, p, hops }) => {
        const pn = byId[p];
        const x1 = lay.xs[p], y1 = yOf(pn.actor), x2 = lay.xs[c.mention_id], y2 = yOf(c.actor);
        const same = pn.actor === c.actor;
        const k = strongest(c.labels);
        const d = same ? `M${x1},${y1} L${x2},${y2}` : `M${x1},${y1} C${x1 + (x2 - x1) * 0.5},${y1} ${x1 + (x2 - x1) * 0.5},${y2} ${x2},${y2}`;
        return html`<g class=${`anc edge c-${k} g${c.grade || "D"}${hops > 1 ? " skip" : ""}`} ...${anc("e:" + c.mention_id)} style=${same ? { opacity: 0.45 } : {}}>
          <title>${pn.actor} → ${c.actor}${c.grade ? `, grade ${c.grade}` : ""}${c.p != null ? `, p ${fmtP(c.p)}` : ""}${(c.labels || []).length ? "; " + c.labels.join(", ") : ""}${hops > 1 ? `; ${hops - 1} hidden step(s)` : ""}</title>
          <path class="hit" d=${d} /><path class="ep" d=${d} style=${{ strokeWidth: same ? 1.2 : 1.6 }} /></g>`;
      })}
      ${lay.order.map((n) => {
        const x = lay.xs[n.mention_id], y = yOf(n.actor);
        const ch = lay.chipOf[n.mention_id];
        const fill = n.is_relapse ? "var(--bad)" : n.is_correction ? "var(--fix)" : actorColour(n.actor);
        return html`<g class="anc dot" ...${anc("m:" + n.mention_id, { "aria-label": `${n.actor}, ${fmtTime(n.ts, true)}` })}>
          <title>${n.actor}, ${fmtFull(n.ts)} (${n.stance})\n${n.span}</title>
          <circle cx=${x} cy=${y} r=${n.is_root ? 7 : 5} style=${{ fill, stroke: n.is_root ? "var(--ink)" : undefined, strokeWidth: n.is_root ? 2 : undefined }} />
          ${ch ? html`<g>${(() => { const lb = ch[0]; const w = chipWidth(lb) + (ch.length > 1 ? 14 : 0); const k = labelKind(lb);
            return html`<rect class=${"chipbg k-" + k} x=${x - w / 2} y=${y - 25} width=${w} height="15" rx="7.5" /><text class=${"chiptx k-" + k} x=${x} y=${y - 14} text-anchor="middle">${LABEL_SHORT[lb]}${ch.length > 1 ? " +" + (ch.length - 1) : ""}</text>`; })()}</g>` : ""}
        </g>`;
      })}
    </svg></div>
    <div class="legend">${["flat", "hard", "false", "fix", "bad"].map((k) => html`<span class="li"><svg width="22" height="8"><line x1="0" y1="4" x2="22" y2="4" stroke=${KIND_COLOUR_VAR[k]} stroke-width="2.5" /></svg>${KIND_NAME[k]}</span>`)}
      <span class="li"><svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="var(--fix)" /></svg>correction mention</span>
      <span class="li"><svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="var(--bad)" /></svg>relapse mention</span>
      <span class="li"><svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="var(--flat)" stroke="var(--ink)" stroke-width="2" /></svg>origin</span>
      <span class="li">chips: ${chips === "first_per_actor" ? "each actor's first change of each kind" : chips === "all" ? "every change" : "off"}</span></div>
  <//>`;
}

export function ChangeStrip({ item, ctx }) {
  const incl = (item.options || {}).include_benign;
  const st = useData(item, ctx, { count: (d) => d.rows.filter((e) => (incl ? e.labels : e.mutations).length).length });
  const [wref, avail] = useWidth();
  const lay = useMemo(() => {
    const rows = (st.data?.rows || []).filter((e) => (incl ? e.labels : e.mutations).length);
    if (!rows.length) return null;
    const order = [...rows].sort((a, b) => ((a.ts || "") < (b.ts || "") ? -1 : 1)).map((e) => ({ ...e, mention_id: e.edge_id }));
    let { xs, width } = timeX(order, null, LABELW + 10, 0.5);
    if (avail && width > avail) ({ xs, width } = timeX(order, null, LABELW + 10, Math.max(0.15, 0.5 * (avail - LABELW - 40) / Math.max(1, width - LABELW - 50))));
    const counts = {};
    for (const e of rows) for (const l of incl ? e.labels : e.mutations) counts[l] = (counts[l] || 0) + 1;
    const labels = Object.keys(counts).sort((a, b) => (KIND_RANK[labelKind(b)] - KIND_RANK[labelKind(a)]) || (counts[b] - counts[a]));
    return { order, xs, width, counts, labels };
  }, [st.data, incl, Math.round(avail / 40)]);
  const rowsN = lay ? lay.labels.length : 0;
  return html`<div ref=${wref}><${State} st=${st} empty="No edges match the current filters.">${!lay ? html`<div class="empty">No changes: every hop copied or reworded the claim.</div>` : html`
    <${ScrollHint} content=${lay.width} avail=${avail} /><div class="scroll-x"><svg width=${Math.max(lay.width, 400)} height=${30 + rowsN * 26} role="img" aria-label="change strip">
      ${ticks(lay.order, lay.xs, ctx.multi, 120).map(([x, ts]) => html`<g><line class="grid" x1=${x} x2=${x} y1="20" y2=${24 + rowsN * 26} /><text class="ax" x=${x} y="14" text-anchor="middle">${fmtTime(ts, ctx.multi)}</text></g>`)}
      ${lay.labels.map((l, i) => html`<g><text class="lname" x="4" y=${24 + i * 26 + 16} style="font-weight:500">${LABEL_SHORT[l] || l}</text>
        <text class="ax" x=${LABELW - 6} y=${24 + i * 26 + 16} text-anchor="end">${lay.counts[l]}</text>
        ${lay.order.filter((e) => (incl ? e.labels : e.mutations).includes(l)).map((e) => html`<rect class="anc" ...${anc("e:" + e.edge_id)} x=${lay.xs[e.edge_id] - 3} y=${24 + i * 26 + 4} width="6" height="16" rx="2" style=${{ fill: KIND_COLOUR_VAR[labelKind(l)] }}><title>${e.parent_actor} → ${e.child_actor}, ${fmtFull(e.ts)}</title></rect>`)}</g>`)}
    </svg></div>`}<//></div>`;
}

export function HardeningLadder({ item, ctx }) {
  const mode = (item.options || {}).chain || "main";
  const st = useData(item, ctx, { count: (d) => {
    if (mode !== "main") return d.rows.length;
    const ids = new Set(d.rows.map((r) => r.mention_id));
    return (d.meta.main_chain || []).filter((id) => ids.has(id)).length;
  } });
  const [open, setOpen] = useState(false);
  const rows = st.data?.rows || [];
  const chain = useMemo(() => {
    const main = st.data?.meta?.main_chain || [];
    const byId = Object.fromEntries(rows.map((r) => [r.mention_id, r]));
    return main.map((id) => byId[id]).filter(Boolean);
  }, [st.data]);
  const pts = mode === "main" ? chain : [...rows].sort((a, b) => ((a.ts || "") < (b.ts || "") ? -1 : 1));
  if (!st.data) return html`<${State} st=${st} />`;
  if (!pts.length) return html`<div class="empty">No chain to show: the main chain is outside the current filters.</div>`;
  const W = Math.max(560, Math.min(1400, 60 + pts.length * (mode === "main" ? 46 : 4))), H = 220, L = 46, R = 16, T = 22, B = 28;
  const x = (i) => L + (pts.length === 1 ? 0 : (i * (W - L - R)) / (pts.length - 1));
  const y = (c) => T + (1 - Math.max(0, Math.min(1, c ?? 0.5))) * (H - T - B);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.certainty)}`).join(" ");
  let roll = "";
  if (mode !== "main") {
    const win = Math.max(5, Math.round(pts.length / 25));
    roll = pts.map((p, i) => {
      const s = pts.slice(Math.max(0, i - win), i + 1);
      return `${i ? "L" : "M"}${x(i)},${y(s.reduce((a, q) => a + (q.certainty ?? 0.5), 0) / s.length)}`;
    }).join(" ");
  }
  const hard = (p) => (p.labels || []).filter((l) => l === "hedge_dropped" || l === "certainty_raised");
  const head = 8, tail = 4;
  const list = open || chain.length <= head + tail ? chain.map((p, i) => [p, i]) : [...chain.slice(0, head).map((p, i) => [p, i]), null, ...chain.slice(-tail).map((p, i) => [p, chain.length - tail + i])];
  const nHard = pts.filter((p) => hard(p).length).length;
  return html`<div>
    <p class="note">${mode === "main" ? `The main chain: the root-to-leaf path with the most distinct changes, ${chain.length} mentions.` : `Every mention's certainty, with a rolling mean.`} ${nHard ? `${nHard} step(s) dropped a hedge or raised certainty (marked).` : "No step dropped a hedge or raised certainty."}</p>
    <div class="scroll-x"><svg width=${W} height=${H} role="img" aria-label="certainty over time">
      ${[0, 0.25, 0.5, 0.75, 1].map((c) => html`<g><line class="grid" x1=${L} x2=${W - R} y1=${y(c)} y2=${y(c)} /><text class="ax" x=${L - 6} y=${y(c) + 4} text-anchor="end">${c.toFixed(2)}</text></g>`)}
      <text class="ax" x="4" y="12">certainty</text>
      ${mode === "main" ? html`<path d=${path} fill="none" stroke="var(--accent)" stroke-width="2" />` : html`<path d=${roll} fill="none" stroke="var(--accent)" stroke-width="2" />`}
      ${pts.map((p, i) => html`<g class="anc dot" ...${anc((p.parent ? "e:" : "m:") + p.mention_id)}>
        <title>${p.actor}, ${fmtFull(p.ts)}: certainty ${p.certainty ?? "n/a"} (${p.stance})${hard(p).length ? "\n" + hard(p).join(", ") : ""}</title>
        <circle cx=${x(i)} cy=${y(p.certainty)} r=${hard(p).length ? 6 : mode === "main" ? 4.5 : 2.6} style=${{ fill: hard(p).length ? "var(--hard)" : actorColour(p.actor), stroke: hard(p).length ? "var(--hard-fg)" : undefined }} /></g>`)}
      ${mode === "main" ? [0, pts.length - 1].filter((v, i, a) => a.indexOf(v) === i).map((i) => html`<text class="ax" x=${x(i)} y=${H - 8} text-anchor=${i ? "end" : "start"}>${fmtTime(pts[i].ts, ctx.multi)}</text>`) : ""}
    </svg></div>
    ${mode === "main" ? html`<ol class="steps">${list.map((it) => it === null ? html`<li class="gap">… ${chain.length - head - tail} steps not shown … <button class="btn small" onClick=${() => setOpen(true)}>Show all</button></li>` : (() => {
      const [p, i] = it;
      return html`<li class="anc" ...${anc("m:" + p.mention_id)}><div class="n">${i + 1}</div><div>
        <div class="h"><${Actor} name=${p.actor} bold /><span class="muted">${fmtTime(p.ts, ctx.multi)}</span><span>${STANCE_GLYPH[p.stance] || ""} ${p.stance}</span>
          <span class="muted">cert. ${p.certainty != null ? p.certainty.toFixed(2) : "n/a"}</span><span class="cert"><i style=${{ width: (p.certainty || 0) * 100 + "%" }}></i></span>
          <${Grade} g=${p.grade} />${(p.labels || []).map((l) => html`<${Chip} label=${l} />`)}</div>
        <div class="x">${p.span}</div></div></li>`;
    })())}</ol>` : ""}
  </div>`;
}
