// Stat tiles, takeaway block, generic Vega-Lite chart.
import { useEffect, useRef, useState } from "preact/hooks";
import { useQuery } from "stemma/api";
import { useReport, State, Loading, mergeFilters } from "stemma/common";
import { html, anc, n0, pct, fmtTime, actorColour, ANCHOR_RE, LABEL_KIND } from "stemma/util";

const TILE = {
  mentions: ["Mentions", (v) => n0(v)],
  n_agents: ["Actors", (v) => n0(v)],
  n_reached: ["Actors reached", (v) => n0(v)],
  hops: ["Cross-actor hops", (v) => n0(v)],
  roots: ["Origins", (v) => n0(v)],
  corrections: ["Corrections", (v) => n0(v)],
  correction_reach: ["Correction reach", (v) => (v == null ? "n/a" : pct(v))],
  relapses: ["Relapses", (v) => n0(v)],
  unbacked_verifications: ["Unbacked “verified”", (v) => n0(v)],
  independent_sources: ["Independent sources", (v) => n0(v)],
  score: ["Interest score", (v) => (v == null ? "n/a" : v.toFixed(1))],
  statements: ["Statements", (v) => n0(v)],
  not_reached_by_correction: ["Not reached by correction", (v) => n0(Array.isArray(v) ? v.length : v)],
  claims: ["Claims", (v) => n0(v)], with_ledger: ["Traced claims on disk", (v) => n0(v)], agents: ["Actors", (v) => n0(v)],
  seeded: ["Seeded traces", (v) => n0(v)],
};
const DEFAULT_TILES = ["mentions", "n_agents", "hops", "roots", "corrections", "correction_reach", "relapses", "unbacked_verifications"];

export function StatTiles({ item, ctx }) {
  const swarmScope = !ctx.claim;
  const src = swarmScope ? ctx.swarmInfo : ctx.info?.row;
  const tiles = (item.options || {}).tiles || (swarmScope ? ["claims", "with_ledger", "agents", "seeded"] : DEFAULT_TILES);
  const anchors = (!swarmScope && ctx.info?.anchors) || {};
  const shown = tiles.filter((t) => src && src[t] !== undefined && src[t] !== null);
  useReport(item, ctx, src ? (shown.length ? "ok" : "empty") : null, shown.length);
  if (!src) return html`<${Loading} />`;
  return html`<div class="tiles">${shown.map((t) => {
    const [k, f] = TILE[t] || [t, n0];
    const a = anchors[t];
    let d = "";
    if (t === "correction_reach" && src.not_reached_by_correction != null) {
      const nr = Array.isArray(src.not_reached_by_correction) ? src.not_reached_by_correction.length : src.not_reached_by_correction;
      const held = src.n_reached ?? null;
      d = !src.corrections ? "no correction" : held != null ? `${held - nr} of ${held} who held it${nr ? `; ${nr} never` : ""}` : `${nr} never reached`;
    }
    if (t === "relapses" && src.n_reached) d = `${(src.relapses / Math.max(1, src.n_reached)).toFixed(1)} per actor reached`;
    if (t === "mentions" && src.first_ts) d = fmtTime(src.first_ts, ctx.multi) + " to " + fmtTime(src.last_ts, ctx.multi);
    return html`<div class=${"tile" + (a ? " anc" : "")} ...${a ? anc(a, { title: "Open the first one" }) : {}}>
      <div class="k">${k}</div><div class="v">${f(src[t])}</div>${d ? html`<div class="d">${d}</div>` : ""}</div>`;
  })}</div>`;
}

// Takeaway: text with [m:...] anchors rendered as chips naming the actor and time.
export function Takeaway({ item, ctx }) {
  const text = item.text || "";
  const ms = useQuery(ctx.claim ? "mentions" : "claims", { swarm: ctx.swarm, claim: ctx.claim, filter: null });
  useReport(item, ctx, ms.loading ? null : text.trim() ? "ok" : "empty");
  const idx = {};
  for (const r of ms.data?.rows || []) {
    if (r.mention_id) idx[r.mention_id] = r;
    if (r.claim_id) idx[r.claim_id] = r;
  }
  const evIdx = {};
  for (const r of ms.data?.rows || []) if (r.event_id && !evIdx[r.event_id]) evIdx[r.event_id] = r;
  const parts = [];
  let last = 0;
  for (const m of text.matchAll(ANCHOR_RE)) {
    parts.push(text.slice(last, m.index));
    const a = m[1], [kind, ...rest] = a.split(":"), id = rest.join(":");
    const r = kind === "ev" ? evIdx[id] : idx[id];
    let label = "source";
    if (r && kind === "c") label = r.title?.slice(0, 40) || id;
    else if (r) label = `${r.actor} · ${fmtTime(r.ts, ctx.multi)}`;
    parts.push(html`<span class="achip anc" ...${anc(a, { title: "Open the evidence for this" })}>${r && r.actor ? html`<span class="dot" style=${{ background: actorColour(r.actor) }}></span>` : ""}${label}${kind === "e" ? " ←" : ""}</span>`);
    last = m.index + m[0].length;
  }
  parts.push(text.slice(last));
  return html`<div class="takeaway"><p>${parts}</p></div>`;
}

// ------------------------------------------------------------------ generic chart
let vegaLoading = null;
function loadVega() {
  if (window.vegaEmbed) return Promise.resolve();
  if (!vegaLoading) {
    vegaLoading = ["vega.min.js", "vega-lite.min.js", "vega-embed.min.js"].reduce((p, f) => p.then(() => new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = "/static/vendor/" + f;
      s.onload = res;
      s.onerror = () => rej(new Error("could not load " + f));
      document.head.appendChild(s);
    })), Promise.resolve());
  }
  return vegaLoading;
}

function anchorOf(r) {
  if (r.edge_id) return "e:" + r.edge_id;
  if (r.mention_id) return "m:" + r.mention_id;
  if (r.claim_id) return "c:" + r.claim_id;
  return null;
}

function themeConfig() {
  const cs = getComputedStyle(document.documentElement);
  const v = (n) => cs.getPropertyValue(n).trim();
  return {
    background: null, font: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
    view: { stroke: null },
    axis: { labelColor: v("--muted"), titleColor: v("--muted"), gridColor: v("--line-2"), domainColor: v("--line"), tickColor: v("--line"), labelFontSize: 11, titleFontSize: 11.5, titleFontWeight: 600 },
    legend: { labelColor: v("--muted"), titleColor: v("--muted"), labelFontSize: 11, titleFontSize: 11.5 },
    title: { color: v("--ink"), fontSize: 13, fontWeight: 600, anchor: "start" },
    range: { category: ["#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#3ca951", "#ff8ab7", "#a463f2", "#97bbf5", "#9c6b4e", "#9498a0"] },
    mark: { color: v("--accent") }, bar: { cornerRadiusEnd: 2 },
  };
}

export function Chart({ item, ctx }) {
  // reports to the render check only once Vega has drawn, so its marks and links are counted
  const filter = mergeFilters(ctx.filter, item.filter);
  const st = useQuery(item.query, { swarm: ctx.swarm, claim: item.query === "claims" || item.query === "agents" ? null : ctx.claim, filter });
  const ref = useRef(null);
  const [err, setErr] = useState(null);
  const [drawn, setDrawn] = useState(null);
  useReport(item, ctx, st.error ? "error" : st.data && !st.data.rows.length ? "empty" : err ? "error" : drawn ? "ok" : null,
    st.data?.rows?.length || 0, String(st.error?.message || err || ""));
  useEffect(() => {
    if (!st.data || !ref.current) return;
    let view = null, live = true;
    const vl = JSON.parse(JSON.stringify((item.options || {}).vl || {}));
    const rows = st.data.rows.map((r) => {
      const o = {};
      for (const [k, v] of Object.entries(r)) o[k] = Array.isArray(v) ? (typeof v[0] === "object" ? v.length : v.join(", ")) : v;
      const a = anchorOf(r);
      if (a) o.anchor = "#anchor:" + a;
      return o;
    });
    // Anchors on marks: a mark drawn from one row links to that row; a bar or point that aggregates rows grouped by
    // plain fields links to the first row (in time) of its group. Binned or transformed charts get no links.
    const enc = vl.encoding || {};
    const chans = Object.entries(enc).filter(([c]) => c !== "href" && c !== "tooltip");
    const s = JSON.stringify(vl);
    const complex = !!vl.layer || !!(vl.transform && vl.transform.length) || /"(bin|timeUnit)"/.test(s);
    const aggregated = chans.some(([, d]) => d && d.aggregate);
    if (!complex && !enc.href) {
      if (aggregated) {
        const groupBy = chans.filter(([, d]) => d && d.field && !d.aggregate).map(([, d]) => d.field);
        const first = new Map();
        const sorted = rows.map((r, i) => [r, st.data.rows[i]]).sort((a, b) => ((a[1].ts || "") < (b[1].ts || "") ? -1 : 1));
        for (const [r] of sorted) {
          const k = JSON.stringify(groupBy.map((f) => r[f]));
          if (r.anchor && !first.has(k)) first.set(k, r.anchor);
        }
        for (const r of rows) r.group_anchor = first.get(JSON.stringify(groupBy.map((f) => r[f])));
        if (first.size) vl.encoding.detail = { field: "group_anchor" };  // extra group key; constant within a group
      } else {
        vl.encoding = vl.encoding || {};
        if (!vl.encoding.tooltip) vl.encoding.tooltip = chans.filter(([, d]) => d && d.field).map(([, d]) => ({ field: d.field, type: d.type }));
      }
    }
    if (typeof vl.mark === "string") vl.mark = { type: vl.mark, tooltip: true };
    vl.data = { values: rows };
    vl.width = vl.width || "container";
    vl.height = vl.height || 260;
    vl.config = { ...themeConfig(), ...(vl.config || {}) };
    loadVega().then(() => live && window.vegaEmbed(ref.current, vl, { renderer: "svg", actions: false }))
      .then((res) => {
        view = res?.view;
        const tag = () => {  // put data-anchor on the SVG element of every mark whose datum carries one
          const walk = (node) => {
            for (const it of node?.items || []) {
              const a = it.datum && (it.datum.group_anchor || it.datum.anchor);
              if (a && it._svg) { it._svg.setAttribute("data-anchor", a.replace("#anchor:", "")); it._svg.classList.add("anc"); }
              if (it.items) walk(it);
            }
          };
          walk(view.scenegraph().root);
        };
        tag();
        view.addEventListener("click", () => {});  // marks keep pointer events
        view.runAfter(tag);
        live && setDrawn(Date.now());
      })
      .catch((e) => live && setErr(String(e.message || e)));
    return () => { live = false; view && view.finalize(); };
  }, [st.data, JSON.stringify(item.options)]);
  return html`<${State} st=${st}>
    ${err ? html`<div class="empty" style="color:var(--bad)">Chart error: ${err}</div>` : ""}
    <div ref=${ref} class="chart" style="width:100%"></div>
  <//>`;
}
