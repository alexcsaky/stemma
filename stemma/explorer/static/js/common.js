// Shared component plumbing: filter merging, data hook with render reporting, card frame.
import { useEffect, useRef, useState } from "preact/hooks";
import { useQuery } from "stemma/api";
import { html } from "stemma/util";

export function mergeFilters(...fs) {
  const out = {};
  for (const f of fs) {
    for (const [k, v] of Object.entries(f || {})) {
      if (v == null || (Array.isArray(v) && !v.length) || v === "") continue;
      if (!(k in out)) { out[k] = v; continue; }
      if (k === "time") {
        const [a, b] = out[k], [c, d] = v;
        out[k] = [[a, c].filter(Boolean).sort().pop() || null, [b, d].filter(Boolean).sort()[0] || null];
      } else if (k === "p_min") out[k] = Math.max(out[k], v);
      else out[k] = out[k].filter((x) => v.includes(x));
    }
  }
  return out;
}

// Fetch the item's query (merged with the view-wide filter) and report the outcome to the render check.
export function useData(item, ctx, opts = {}) {
  const name = opts.name || item.query;
  const filter = opts.noFilter ? {} : mergeFilters(ctx.filter, item.filter);
  const p = { swarm: ctx.swarm, claim: name === "claims" || name === "agents" ? null : ctx.claim, filter, ...(opts.params || {}) };
  const st = useQuery(name, p);
  const reported = useRef(null);
  useEffect(() => {
    if (st.loading) return;
    let status = "ok", rows = 0, message = "";
    if (st.error) { status = "error"; message = String(st.error.message || st.error); }
    else {
      rows = opts.count ? opts.count(st.data) : (st.data?.rows?.length ?? 0);
      if (!rows) status = "empty";
    }
    const sig = status + rows + message;
    if (reported.current === sig) return;
    reported.current = sig;
    ctx.report(item._idx, { component: item.component, status, rows, message });
  });
  return st;
}

// For components without a query (takeaway) or that decide emptiness themselves.
export function useReport(item, ctx, status, rows = 1, message = "") {
  const reported = useRef(null);
  useEffect(() => {
    if (status == null) return;
    const sig = status + rows + message;
    if (reported.current === sig) return;
    reported.current = sig;
    ctx.report(item._idx, { component: item.component, status, rows, message });
  });
}

export function Loading() { return html`<div class="skel" aria-label="loading"></div>`; }
export function Failed({ error }) { return html`<div class="empty" style="color:var(--bad)">Could not load: ${String(error?.message || error)}</div>`; }

export function State({ st, empty = "Nothing matches the current filters.", children }) {
  if (st.loading && !st.data) return html`<${Loading} />`;
  if (st.error) return html`<${Failed} error=${st.error} />`;
  if (!st.data || (st.data.rows && !st.data.rows.length && !children)) return html`<div class="empty">${empty}</div>`;
  return children;
}

// Width of a container element, kept up to date (wide components fit their time axis to it when they can).
export function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const el = ref.current;
    setW(el.clientWidth);
    const ro = new ResizeObserver(() => setW(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref.current]);
  return [ref, w];
}

// "Scroll for more" hint for wide panels.
export function ScrollHint({ content, avail }) {
  return content > avail + 4 && avail > 0 ? html`<span class="small muted">Scroll right for later times →</span>` : "";
}
