// The only way the browser reaches data: typed queries, evidence, views. In an exported file every answer is
// embedded (window.__STEMMA_BOOT.embedded) and nothing is fetched.
import { useEffect, useState } from "preact/hooks";

const boot = window.__STEMMA_BOOT || {};
export const EMBEDDED = boot.embedded || null;
const cache = new Map();
export const fetched = new Map(); // key -> result, for export

function key(name, p) {
  const f = p.filter && Object.keys(p.filter).length ? p.filter : null;
  return JSON.stringify([name, p.swarm, p.claim || null, f, p.sort || null, p.mention || null, p.include_weak || null]);
}

async function getJSON(url) {
  const r = await fetch(url);
  const body = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok) throw new Error(body.error || `HTTP ${r.status}`);
  return body;
}
export async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const out = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok) throw new Error(out.error || `HTTP ${r.status}`);
  return out;
}
export const api = (path, params = {}) => {
  if (EMBEDDED) {
    const k = path + "?" + JSON.stringify(params);
    if (EMBEDDED.api && k in EMBEDDED.api) return Promise.resolve(EMBEDDED.api[k]);
    return Promise.reject(new Error("not available in an exported view"));
  }
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== ""));
  return getJSON(`${path}?${qs}`).then((r) => { fetched.set(path + "?" + JSON.stringify(params), r); return r; });
};

export function query(name, p) {
  const k = key(name, p);
  if (EMBEDDED) {
    if (EMBEDDED.queries && k in EMBEDDED.queries) return Promise.resolve(EMBEDDED.queries[k]);
    return Promise.reject(new Error("this query was not embedded when the view was exported"));
  }
  if (!cache.has(k)) {
    const qs = new URLSearchParams({ name, swarm: p.swarm });
    if (p.claim) qs.set("claim", p.claim);
    if (p.filter && Object.keys(p.filter).length) qs.set("filter", JSON.stringify(p.filter));
    if (p.sort) qs.set("sort", p.sort);
    if (p.mention) qs.set("mention", p.mention);
    if (p.include_weak) qs.set("include_weak", "1");
    const pr = getJSON(`/api/query?${qs}`).then((r) => { fetched.set(k, r); return r; });
    pr.catch(() => cache.delete(k));
    cache.set(k, pr);
  }
  return cache.get(k);
}

export function evidence(swarm, claim, anchor) {
  if (EMBEDDED) {
    const e = (EMBEDDED.evidence || {})[anchor];
    if (e) return Promise.resolve(e);
    if (anchor.startsWith("c:")) return Promise.resolve({ type: "claim", anchor });
    return Promise.reject(new Error("evidence for this mark was not embedded"));
  }
  if (anchor.startsWith("c:")) return Promise.resolve({ type: "claim", anchor });
  const k = "ev:" + swarm + ":" + claim + ":" + anchor;
  if (!cache.has(k)) {
    const pr = getJSON(`/api/evidence?${new URLSearchParams({ swarm, claim, anchor })}`);
    pr.catch(() => cache.delete(k));
    cache.set(k, pr);
  }
  return cache.get(k);
}

export function clearCache() { cache.clear(); fetched.clear(); }

// Hook: run a query, re-run when its inputs change. Returns {data, error, loading}.
export function useQuery(name, p, deps) {
  const [st, setSt] = useState({ data: null, error: null, loading: true });
  useEffect(() => {
    let live = true;
    if (!name) { setSt({ data: null, error: null, loading: false }); return; }
    setSt((s) => ({ data: s.data, error: null, loading: true }));
    query(name, p).then((data) => live && setSt({ data, error: null, loading: false }),
      (error) => live && setSt({ data: null, error, loading: false }));
    return () => { live = false; };
  }, deps || [key(name || "", p)]);
  return st;
}
export { key as queryKey };
