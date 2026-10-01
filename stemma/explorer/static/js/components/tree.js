// Lineage tree: the claim's family tree, left to right in time. Layout follows stemma/report/html.py (rows by
// depth-first order with the main chain first, columns monotone in time), computed here so filters re-lay it out.
import { useMemo, useState } from "preact/hooks";
import { useData, State, useWidth, ScrollHint } from "stemma/common";
import { html, anc, actorColour, fmtTime, fmtFull, strongest, labelKind, LABEL_SHORT, BENIGN, chipWidth, KIND_NAME, KIND_COLOUR_VAR, STANCE_GLYPH, plural } from "stemma/util";

const NW = 138, NH = 42, GAP = 92, COLW = NW + GAP, ROWMIN = 64, PADL = 24, PADT = 40;
const MAX_ALL = 450;

// Visible parent: climb the full parent map until a visible node (or none).
function visibleParent(id, parentOf, visible) {
  let p = parentOf[id], hops = 1;
  const seen = new Set();
  while (p && !visible.has(p) && !seen.has(p)) { seen.add(p); p = parentOf[p]; hops++; }
  return p && visible.has(p) ? [p, hops] : [null, 0];
}

export function layoutTree(nodes, edgesByChild, visible, mainSet) {
  const byId = Object.fromEntries(nodes.map((n) => [n.mention_id, n]));
  const parentOf = Object.fromEntries(nodes.map((n) => [n.mention_id, n.parent]));
  const tkey = (id) => (byId[id].ts || "") + "\u0000" + id;
  const vis = nodes.filter((n) => visible.has(n.mention_id));
  const claimIds = vis.filter((n) => n.lineage === "claim").map((n) => n.mention_id);
  const otherIds = vis.filter((n) => n.lineage !== "claim").map((n) => n.mention_id);
  const claimSet = new Set(claimIds);
  const par = {}, skip = {}, kids = {};
  for (const id of claimIds) {
    const [p, hops] = visibleParent(id, parentOf, visible);
    if (p && claimSet.has(p)) { par[id] = p; skip[id] = hops; (kids[p] = kids[p] || []).push(id); }
  }
  const roots = claimIds.filter((id) => !par[id]).sort((a, b) => (tkey(a) < tkey(b) ? -1 : 1));
  const hmemo = {};
  const height = (n) => {
    const stack = [n];
    while (stack.length) {
      const x = stack[stack.length - 1];
      if (x in hmemo) { stack.pop(); continue; }
      const pend = (kids[x] || []).filter((c) => !(c in hmemo));
      if (pend.length) stack.push(...pend);
      else { hmemo[x] = 1 + Math.max(0, ...(kids[x] || []).map((c) => hmemo[c])); stack.pop(); }
    }
    return hmemo[n];
  };
  const row = {};
  let next = 0;
  for (const r of roots) {
    const stack = [[r, next++]];
    while (stack.length) {
      const [n, rw] = stack.pop();
      row[n] = rw;
      const ks = [...(kids[n] || [])].sort((a, b) => (mainSet.has(b) - mainSet.has(a)) || (height(b) - height(a)) || (tkey(a) < tkey(b) ? -1 : 1));
      if (ks.length) {
        const [first, ...rest] = ks;
        const restRows = rest.map((c) => [c, next++]);
        for (let i = restRows.length - 1; i >= 0; i--) stack.push(restRows[i]);
        stack.push([first, rw]);
      }
    }
  }
  const col = {}, rowLast = {};
  let cur = 0;
  const ordered = [...claimIds].sort((a, b) => (tkey(a) < tkey(b) ? -1 : 1));
  for (const n of ordered) {
    let c = Math.max(cur, (rowLast[row[n]] ?? -1) + 1);
    if (par[n] && par[n] in col) c = Math.max(c, col[par[n]] + 1);
    col[n] = c; rowLast[row[n]] = c; cur = c;
  }
  // row heights grow with chip stacks
  const rh = Array(next).fill(ROWMIN);
  for (const n of claimIds) {
    const k = (edgesByChild[n]?.mutations || []).length;
    if (k) rh[row[n]] = Math.max(rh[row[n]], k * 19 + 30);
  }
  const ys = [];
  let y = PADT;
  for (const h of rh) { ys.push(y); y += h; }
  const pos = {};
  for (const n of claimIds) pos[n] = [PADL + col[n] * COLW, ys[row[n]] + (rh[row[n]] - NH) / 2];
  let ncols = ordered.length ? Math.max(...ordered.map((n) => col[n])) + 1 : 1;
  // other lineages: a band below, packed into lanes by time
  const laneTop = y + (otherIds.length ? 36 : 0);
  const laneLast = [];
  const times = ordered.map((n) => byId[n].ts || "");
  const sortedOther = [...otherIds].sort((a, b) => ((byId[a].lineage + tkey(a)) < (byId[b].lineage + tkey(b)) ? -1 : 1));
  for (const n of sortedOther) {
    const ts = byId[n].ts || "";
    let i = times.findLastIndex ? times.findLastIndex((t) => t <= ts) : -1;
    const c = i >= 0 ? col[ordered[i]] : 0;
    let lr = laneLast.findIndex((last) => last < c);
    if (lr < 0) { lr = laneLast.length; laneLast.push(c); } else laneLast[lr] = c;
    col[n] = c;
    pos[n] = [PADL + c * COLW, laneTop + 26 + lr * 56];
    ncols = Math.max(ncols, c + 1);
  }
  const otherPar = {};
  for (const id of otherIds) {
    const [p, hops] = visibleParent(id, parentOf, visible);
    if (p) { otherPar[id] = p; skip[id] = hops; }
  }
  const heightPx = otherIds.length ? laneTop + 26 + laneLast.length * 56 + 20 : y + 20;
  const colTime = {};
  for (const n of ordered) if (!(col[n] in colTime)) colTime[col[n]] = byId[n].ts;
  return { pos, par: { ...par, ...otherPar }, skip, width: PADL + (ncols - 1) * COLW + NW + 30, height: heightPx, colTime, ncols, laneTop, hasOther: otherIds.length > 0, roots };
}

function edgePath(x1, y1, x2, y2) {
  const mx = (x1 + x2) / 2;
  return `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`;
}

export function LineageTree({ item, ctx }) {
  const st = useData(item, ctx);
  const opt = item.options || {};
  const nodes = st.data?.meta?.nodes || [];
  const [focusUser, setFocus] = useState(null);
  const [zoomUser, setZoom] = useState(null);
  const [wref, avail] = useWidth();
  const auto = nodes.length > MAX_ALL ? "key_hops" : "all";
  const focus = focusUser || opt.focus || auto;
  const colourBy = opt.colour_by || "change";
  const lay = useMemo(() => {
    if (!st.data) return null;
    const ebc = Object.fromEntries(st.data.rows.map((e) => [e.edge_id, e]));
    const mainSet = new Set(st.data.meta.main_chain || []);
    let visible;
    if (focus === "key_hops") visible = new Set(nodes.filter((n) => n.key_hop || n.is_root || n.main_chain).map((n) => n.mention_id));
    else if (focus === "main_chain") visible = new Set(nodes.filter((n) => n.main_chain).map((n) => n.mention_id));
    else visible = new Set(nodes.map((n) => n.mention_id));
    return { ...layoutTree(nodes, ebc, visible, mainSet), ebc, visible };
  }, [st.data, focus]);
  const multi = ctx.multi;
  const byId = useMemo(() => Object.fromEntries(nodes.map((n) => [n.mention_id, n])), [nodes]);
  if (!lay) return html`<div ref=${wref}><${State} st=${st} /></div>`;
  const W = lay.width, H = lay.height;
  // fit the tree to the card when it shrinks no further than 60%; otherwise scroll at full size
  const fit = avail ? Math.min(1, (avail - 4) / W) : 1;
  const zoom = zoomUser ?? (fit >= 0.6 ? fit : 1);
  const edges = Object.entries(lay.par).map(([c, p]) => ({ c, p, e: lay.ebc[c], skip: lay.skip[c] || 1 }));
  const gradeOf = (e) => (e ? e.grade : "D");
  const colourCls = (e) => colourBy === "grade" ? "c-flat" : "c-" + (e ? strongest(e.labels) : "flat");
  return html`<${State} st=${st} empty="No edges match the current filters.">
    <div class="tbar" ref=${wref}>
      <span class="small muted">${plural(lay.visible.size, "mention")} shown of ${nodes.length}${focus !== "all" ? ` (${focus === "key_hops" ? "key hops: origins, first corrections and each actor's first change" : "main chain"})` : ""}</span>
      <${ScrollHint} content=${W * zoom} avail=${avail} /><span style="flex:1"></span>
      <div class="zoombar">
        ${["all", "key_hops", "main_chain"].map((f) => html`<button class=${"tog" + (focus === f ? " on" : "")} onClick=${() => setFocus(f)}>${f === "all" ? "All" : f === "key_hops" ? "Key hops" : "Main chain"}</button>`)}
        <button class="btn small" onClick=${() => setZoom(Math.max(0.3, zoom / 1.25))} aria-label="Zoom out">−</button>
        <button class="btn small" onClick=${() => setZoom(zoomUser == null ? 1 : null)} title="Toggle fit to width">${Math.round(zoom * 100)}%</button>
        <button class="btn small" onClick=${() => setZoom(Math.min(2.5, zoom * 1.25))} aria-label="Zoom in">+</button></div></div>
    <div class="scroll-x scroll-y" style=${{ maxHeight: "640px" }}>
    <svg width=${W * zoom} height=${H * zoom} viewBox=${`0 0 ${W} ${H}`} role="img" aria-label="lineage tree">
      ${Object.entries(lay.colTime).filter(([c], i, arr) => i === 0 || +c % Math.max(1, Math.ceil(lay.ncols / 14)) === 0).map(([c, ts]) =>
        html`<g><line class="grid" x1=${PADL + c * COLW} x2=${PADL + c * COLW} y1=${22} y2=${H - 8} /><text class="ax" x=${PADL + c * COLW} y=${16}>${fmtTime(ts, multi)}</text></g>`)}
      ${lay.hasOther ? html`<text class="band" x=${PADL} y=${lay.laneTop + 12}>Other lineages (same figure, separate origin)</text>` : ""}
      ${edges.map(({ c, p, e, skip }) => {
        const [x1, y1] = lay.pos[p] || [0, 0], [x2, y2] = lay.pos[c] || [0, 0];
        const d = edgePath(x1 + NW, y1 + NH / 2, x2, y2 + NH / 2);
        return html`<g class=${`anc edge g${gradeOf(e)} ${colourCls(e)}${skip > 1 ? " skip" : ""}`} ...${anc("e:" + c, { "aria-label": `edge into ${byId[c]?.actor}` })}>
          <title>${skip > 1 ? `${skip - 1} hidden step(s) between these` : (e ? `${e.parent_actor} → ${e.child_actor}: grade ${e.grade}${e.p != null ? `, p ${Math.round(e.p * 100)}%` : ""}; ${(e.labels || []).join(", ")}` : "")}</title>
          <path class="hit" d=${d} /><path class="ep" d=${d} style=${colourBy === "grade" ? { stroke: `var(--g${gradeOf(e)})` } : {}} /></g>`;
      })}
      ${edges.map(({ c, e }) => {
        const muts = (e?.mutations || []);
        if (!muts.length || !lay.pos[c]) return "";
        const [x2, y2] = lay.pos[c];
        let yy = y2 + NH / 2 - (muts.length * 19) / 2;
        return html`<g aria-hidden="true">${muts.map((lb) => {
          const w = chipWidth(lb), k = labelKind(lb), y0 = yy; yy += 19;
          return html`<g><rect class=${"chipbg k-" + k} x=${x2 - w - 8} y=${y0} width=${w} height=${17} rx="8.5" /><text class=${"chiptx k-" + k} x=${x2 - w / 2 - 8} y=${y0 + 12} text-anchor="middle">${LABEL_SHORT[lb] || lb}</text></g>`;
        })}</g>`;
      })}
      ${[...lay.visible].map((id) => {
        const n = byId[id];
        const p = lay.pos[id];
        if (!n || !p) return "";
        const cls = ["anc node", n.is_root ? "root" : "", n.is_correction ? "fix" : "", n.is_relapse ? "bad" : "", n.lineage !== "claim" ? "other" : ""].join(" ");
        return html`<g class=${cls} transform=${`translate(${p[0]},${p[1]})`} ...${anc("m:" + id, { "aria-label": `${n.actor} at ${fmtTime(n.ts, true)}` })}>
          <title>${n.actor}, ${fmtFull(n.ts)}\n${n.span}</title>
          <rect class="nb" width=${NW} height=${NH} rx="7" />
          <rect x="0" y="0" width="5" height=${NH} rx="2" style=${{ fill: actorColour(n.actor) }} />
          <text class="nt b" x="11" y="17">${String(n.actor).slice(0, 18)}</text>
          <text class="nt m" x="11" y="33">${fmtTime(n.ts, multi)} · ${STANCE_GLYPH[n.stance] || ""} ${n.stance || ""}${n.figures?.length ? " · " + n.figures[0] : ""}</text></g>`;
      })}
    </svg></div>
    <div class="legend">
      ${colourBy === "change" ? ["flat", "hard", "false", "fix", "bad"].map((k) => html`<span class="li"><svg width="22" height="8"><line x1="0" y1="4" x2="22" y2="4" stroke=${KIND_COLOUR_VAR[k]} stroke-width="2.5" /></svg>${KIND_NAME[k]}</span>`) : ""}
      ${["A", "C", "D"].map((g) => html`<span class="li"><svg width="22" height="8"><line x1="0" y1="4" x2="22" y2="4" stroke="var(--flat)" stroke-width="2" stroke-dasharray=${g === "A" ? "" : g === "C" ? "6 4" : "2 4"} /></svg>grade ${g}${g === "A" ? "/B" : ""}</span>`)}
      <span class="li"><svg width="14" height="10"><rect width="14" height="10" rx="2" fill="var(--fix-bg)" stroke="var(--node-stroke)" /></svg>correction</span>
      <span class="li"><svg width="14" height="10"><rect width="14" height="10" rx="2" fill="color-mix(in srgb, var(--bad) 18%, var(--node))" stroke="var(--node-stroke)" /></svg>relapse</span>
      <span class="li">thick border: origin · dotted edge: hidden steps</span></div>
  <//>`;
}
