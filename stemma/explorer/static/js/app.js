// App shell: routing, navigation (swarm > claim > view), filter bar, evidence drawer, ask box, jobs, export.
import { render, Component } from "preact";
import { useEffect, useMemo, useRef, useState, useCallback } from "preact/hooks";
import { api, post, query, evidence, EMBEDDED, fetched, clearCache } from "stemma/api";
import { COMPONENTS } from "stemma/registry";
import { html, anc, actorColour, setActors, fmtTime, fmtFull, multiDay, n0, pct, fmtP, Actor, Chip, Grade, GRADE_TEXT,
  LABEL_KIND, LABEL_SHORT, STANCE_GLYPH, CHECK_TEXT, KIND_NAME, strongest, download, plural } from "stemma/util";
import { SourcesView } from "stemma/components/sources";
import { JobsPage, connectJobs, onJobFinish, useJobs } from "stemma/jobs";

const BOOT = window.__STEMMA_BOOT || {};

// ------------------------------------------------------------------ routing
// #/  |  #/s/<swarm>  |  #/s/<swarm>/c/<claim>  |  .../v/<view id>   with ?f=<filter json>&a=<anchor>
function parseRoute() {
  if (EMBEDDED) return { ...BOOT.route, filter: BOOT.route.filter || {}, anchor: null };
  const [path, qs] = (location.hash.slice(1) || "/").split("?");
  const seg = path.split("/").filter(Boolean).map(decodeURIComponent);
  const r = { swarm: null, claim: null, view: null, filter: {}, anchor: null, jobs: false, job: null };
  if (seg[0] === "jobs") { r.jobs = true; r.job = seg[1] || null; return r; }
  for (let i = 0; i < seg.length; i += 2) {
    if (seg[i] === "s") r.swarm = seg[i + 1];
    if (seg[i] === "c") r.claim = seg[i + 1];
    if (seg[i] === "v") r.view = seg[i + 1];
  }
  const p = new URLSearchParams(qs || "");
  try { r.filter = JSON.parse(p.get("f") || "{}") || {}; } catch { r.filter = {}; }
  r.anchor = p.get("a");
  r.render = p.get("render") === "1";
  return r;
}
export function href(r) {
  let s = "#/";
  if (r.swarm) s += `s/${encodeURIComponent(r.swarm)}`;
  if (r.claim) s += `/c/${encodeURIComponent(r.claim)}`;
  if (r.view) s += `/v/${encodeURIComponent(r.view)}`;
  const p = new URLSearchParams();
  if (r.filter && Object.keys(r.filter).length) p.set("f", JSON.stringify(r.filter));
  if (r.anchor) p.set("a", r.anchor);
  if (r.render) p.set("render", "1");
  const q = p.toString();
  return s + (q ? "?" + q : "");
}
function go(r, replace = false) {
  const h = href(r);
  if (replace) history.replaceState(null, "", h);
  else location.hash = h;
  window.dispatchEvent(new Event("hashchange"));
}

// ------------------------------------------------------------------ toast
let toastSet = null;
export function toast(msg) { toastSet && toastSet(msg); }
function Toast() {
  const [m, setM] = useState(null);
  toastSet = (x) => { setM(x); setTimeout(() => setM(null), 3200); };
  return m ? html`<div class="toast" role="status">${m}</div>` : "";
}

// ------------------------------------------------------------------ shell
function Logo() {
  return html`<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2v4M8 6 4 10M8 6l4 4M4 10v4M12 10l-2 4M12 10l2 4" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linecap="round"/></svg>`;
}

function JobsButton({ route }) {
  const { jobs } = useJobs();
  const n = jobs.filter((j) => j.status === "running" || j.status === "queued").length;
  return html`<a class=${"btn ghost small" + (route.jobs ? " on" : "")} href="#/jobs" name="jobs">Jobs${n ? html` <span class="badge">${n} running</span>` : ""}</a>`;
}

function Topbar({ route, swarmLabel, claimTitle, viewTitle, onSettings }) {
  const theme = document.documentElement.dataset.theme || "";
  const toggle = () => {
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    const cur = document.documentElement.dataset.theme || (dark ? "dark" : "light");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("stemma-theme", next); } catch {}
  };
  return html`<header class="topbar">
    <a class="brand" href="#/"><${Logo} />Stemma</a>
    <nav class="crumbs" aria-label="breadcrumb">
      ${route.jobs ? html`<span class="sep">/</span><a href="#/jobs" class=${route.job ? "" : "cur"}>Jobs</a>${route.job ? html`<span class="sep">/</span><span class="cur mono">${route.job}</span>` : ""}`
        : route.swarm ? html`<span class="sep">/</span><a href=${href({ swarm: route.swarm })} class=${route.claim ? "" : "cur"}>${swarmLabel || route.swarm}</a>` : html`<span class="sep">/</span><span class="cur">Swarms</span>`}
      ${route.claim ? html`<span class="sep">/</span><a href=${href({ swarm: route.swarm, claim: route.claim })} class=${viewTitle ? "" : "cur"} title=${claimTitle}>${claimTitle || route.claim}</a>` : ""}
      ${viewTitle ? html`<span class="sep">/</span><span class="cur" title=${viewTitle}>${viewTitle}</span>` : ""}
    </nav>
    <div class="tb-actions">
      ${EMBEDDED ? html`<span class="small muted">Exported ${BOOT.exported_at || ""} from the Stemma explorer</span>` : html`
        <${JobsButton} route=${route} />
        <button class="btn ghost small" onClick=${toggle} title="Switch light or dark">${theme === "dark" ? "Light" : "Dark"}</button>
        <button class="btn ghost small" onClick=${onSettings}>Workspace</button>`}
    </div></header>`;
}

function Home() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => { api("/api/swarms").then(setData, setErr); }, []);
  useEffect(() => { if (data) markReady({ view: "home", components: [] }); }, [data]);
  if (err) return html`<div class="home"><div class="empty">Could not load swarms: ${String(err.message)}</div></div>`;
  if (!data) return html`<div class="home"><div class="skel"></div></div>`;
  const groups = [["real", "Real swarms"], ["synthetic", "Test swarms with a known answer key"]];
  return html`<div class="home">
    <h1>Swarms</h1>
    <p class="lede">Open a swarm to see its claims ranked by interest, then a claim to see how it spread, changed and was corrected. Click any mark for the raw texts behind it.
      ${EMBEDDED ? "" : html` To add a swarm, <a href="#/jobs">load logs and trace claims</a>.`}</p>
    ${data.swarms.length ? "" : html`<div class="empty">No traces yet. <a href="#/jobs">Load logs and trace a claim</a>, or point the workspace at ledger folders: <code>stemma serve --ledgers out/ledgers --traceall out/traceall</code>.</div>`}
    ${groups.map(([fam, title]) => {
      const ss = data.swarms.filter((s) => s.family === fam);
      return ss.length ? html`<h2>${title}</h2><div class="swarms">${ss.map((s) => html`<a class="sc" href=${href({ swarm: s.swarm })}>
        <h3>${s.label}</h3><div class="id">${s.swarm}</div>
        <div class="st"><span><b>${n0(s.claims)}</b> claims</span><span><b>${n0(s.with_ledger)}</b> traced on disk</span><span><b>${n0(s.agents)}</b> actors</span></div>
        <div class="st"><span>${s.first_ts ? `${fmtTime(s.first_ts)} to ${fmtTime(s.last_ts)}` : ""}</span>${s.seeded ? html`<span>${s.seeded} seeded</span>` : ""}${s.meta ? html`<span>trace-all</span>` : ""}</div></a>`)}</div>` : "";
    })}
  </div>`;
}

// ------------------------------------------------------------------ render report (for the headless render check)
const RENDER = { components: [] };
function markReady(info) {
  window.__stemmaRender = { ready: false };
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const anchors = new Set();
    document.querySelectorAll("[data-anchor]").forEach((el) => anchors.add(el.getAttribute("data-anchor")));
    document.querySelectorAll('a[href^="#anchor:"]').forEach((el) => anchors.add(el.getAttribute("href").slice(8)));
    const cards = [...document.querySelectorAll(".card")].map((c) => {
      const b = c.querySelector(".body");
      return { title: c.querySelector("h2")?.textContent || "", height: c.offsetHeight, width: c.offsetWidth,
        overflow: b ? Math.max(0, b.scrollWidth - b.clientWidth) : 0 };
    });
    const out = { ready: true, ...info, anchors: [...anchors], cards, ms: info.t0 ? Math.round(performance.now() - info.t0) : null };
    if (!EMBEDDED && info.swarm && anchors.size) {
      post("/api/anchors", { swarm: info.swarm, claim: info.claim, anchors: [...anchors] })
        .then((r) => { window.__stemmaRender = { ...out, unresolved: r.unresolved, checked: r.checked }; },
          (e) => { window.__stemmaRender = { ...out, unresolved: ["(check failed) " + e.message] }; });
    } else window.__stemmaRender = { ...out, unresolved: [], checked: anchors.size };
  }));
}

// ------------------------------------------------------------------ view body
function Card({ item, ctx }) {
  const entry = COMPONENTS[item.component];
  if (!entry) {
    ctx.report(item._idx, { component: item.component, status: "error", message: "unknown component" });
    return html`<section class="card err"><div class="body">Unknown component ${item.component}</div></section>`;
  }
  const [Comp, defTitle] = entry;
  const title = item.title || defTitle;
  return html`<section class="card" data-component=${item.component}>
    ${title ? html`<header><h2>${title}</h2>${item.note ? html`<span class="sub">${item.note}</span>` : ""}</header>` : ""}
    <div class="body"><${ErrorBoundary} item=${item} ctx=${ctx}><${Comp} item=${item} ctx=${ctx} /><//></div></section>`;
}

class ErrorBoundary extends Component {
  constructor() { super(); this.state = { err: null }; }
  componentDidCatch(err) {
    this.setState({ err });
    this.props.ctx.report(this.props.item._idx, { component: this.props.item.component, status: "error", message: String(err) });
  }
  render() { return this.state.err ? html`<div class="empty" style="color:var(--bad)">This component failed: ${String(this.state.err.message || this.state.err)}</div>` : this.props.children; }
}

function ViewBody({ spec, ctx }) {
  const items = (spec.layout || []).map((it, i) => ({ ...it, _idx: i }));
  return html`<div class="grid">${items.map((it) => html`<${Card} key=${spec.id + ":" + it._idx + JSON.stringify(ctx.filter)} item=${it} ctx=${ctx} />`)}</div>`;
}

// ------------------------------------------------------------------ filter bar
function FilterBar({ info, filter, setFilter, labels }) {
  const [open, setOpen] = useState(false);
  if (!info) return "";
  const f = filter || {};
  const toggle = (k, v) => {
    const cur = new Set(f[k] || []);
    cur.has(v) ? cur.delete(v) : cur.add(v);
    const nf = { ...f, [k]: [...cur] };
    if (!nf[k].length) delete nf[k];
    setFilter(nf);
  };
  const setTime = (i, v) => {
    const t = [...(f.time || [null, null])];
    t[i] = v ? v.replace(" ", "T") + (v.length === 16 ? ":00" : "") : null;
    const nf = { ...f, time: t };
    if (!t[0] && !t[1]) delete nf.time;
    setFilter(nf);
  };
  const n = Object.keys(f).length;
  const actors = info.actors || [];
  const tval = (i) => (f.time && f.time[i] ? f.time[i].slice(0, 16) : "");
  if (EMBEDDED) return n ? html`<div class="fbar"><span class="fl">Filters at export:</span><code class="small">${JSON.stringify(f)}</code></div>` : "";
  return html`<div class="fbar" role="toolbar" aria-label="filters">
    <span class="fl">Time</span>
    <input type="datetime-local" aria-label="from" value=${tval(0)} min=${(info.first_ts || "").slice(0, 16)} max=${(info.last_ts || "").slice(0, 16)} onChange=${(e) => setTime(0, e.target.value)} />
    <span class="fl">to</span>
    <input type="datetime-local" aria-label="to" value=${tval(1)} min=${(info.first_ts || "").slice(0, 16)} max=${(info.last_ts || "").slice(0, 16)} onChange=${(e) => setTime(1, e.target.value)} />
    <span class="div"></span>
    <span class="fl">Actors</span>
    <div class="grp">${actors.slice(0, open ? 200 : 8).map((a) => html`<button class=${"tog" + ((f.agents || []).includes(a) ? " on" : "")} onClick=${() => toggle("agents", a)}><span class="sw" style=${{ background: actorColour(a) }}></span>${String(a).slice(0, 18)}</button>`)}
      ${actors.length > 8 && !open ? html`<button class="tog" onClick=${() => setOpen(true)}>+${actors.length - 8}</button>` : ""}</div>
    <span style="flex:1"></span>
    <button class=${"btn small" + (open ? " primary" : "")} onClick=${() => setOpen(!open)}>${open ? "Fewer filters" : "More filters"}</button>
    ${n ? html`<button class="btn small" onClick=${() => setFilter({})}>Clear ${n}</button>` : ""}
    ${open ? html`<div class="fpanel">
      <div class="row"><span class="fl">Grades</span>${["A", "B", "C", "D"].map((g) => html`<button class=${"tog" + ((f.grades || []).includes(g) ? " on" : "")} title=${GRADE_TEXT[g]} onClick=${() => toggle("grades", g)}>${g}</button>`)}
        <span class="fl" style="margin-left:14px">Min. probability</span>
        <input type="range" min="0" max="1" step="0.05" value=${f.p_min ?? 0} aria-label="minimum probability" onChange=${(e) => { const v = +e.target.value; const nf = { ...f }; if (v > 0) nf.p_min = v; else delete nf.p_min; setFilter(nf); }} />
        <span class="small num">${f.p_min ? fmtP(f.p_min) : "any"}</span></div>
      <div class="row"><span class="fl">Labels</span>${(labels || Object.keys(LABEL_KIND)).map((l) => html`<button class=${"tog" + ((f.labels || []).includes(l) ? " on" : "")} onClick=${() => toggle("labels", l)}>${LABEL_SHORT[l] || l}</button>`)}</div>
      <div class="row"><span class="fl">Stances</span>${Object.keys(STANCE_GLYPH).map((s) => html`<button class=${"tog" + ((f.stances || []).includes(s) ? " on" : "")} onClick=${() => toggle("stances", s)}>${STANCE_GLYPH[s]} ${s.replace("_", " ")}</button>`)}</div>
      <div class="row"><span class="fl">Kinds</span>${["message", "memory", "revision", "tool_call", "tool_result", "file"].map((k) => html`<button class=${"tog" + ((f.kinds || []).includes(k) ? " on" : "")} onClick=${() => toggle("kinds", k)}>${k.replace("_", " ")}</button>`)}</div>
      ${(info.channels || []).length > 1 ? html`<div class="row"><span class="fl">Channels</span>${info.channels.slice(0, 40).map((c) => html`<button class=${"tog" + ((f.channels || []).includes(c) ? " on" : "")} onClick=${() => toggle("channels", c)}>${c}</button>`)}</div>` : ""}
    </div>` : ""}
  </div>`;
}

// ------------------------------------------------------------------ evidence drawer
function Raw({ m }) {
  if (!m) return "";
  const text = m.text || "";
  const spans = [...(m.spans || [])].sort((a, b) => a[0] - b[0]);
  const parts = [];
  let i = 0;
  for (const [s, e, kind] of spans) {
    if (s < i) continue;
    parts.push(text.slice(i, s));
    parts.push(html`<mark class=${kind === "shared" ? "shared" : ""} title=${kind === "shared" ? "detail shared with the other text" : "matched span"}>${text.slice(s, e)}</mark>`);
    i = e;
  }
  parts.push(text.slice(i));
  return html`<div class="raw">${m.span_outside ? html`<div style="margin-bottom:8px"><mark>${m.span_text}</mark><div class="small muted">matched span; it lies beyond the 4,000 characters the ledger stores of this text</div></div>` : ""}${parts}${m.truncated ? html`<div class="small muted">(text truncated at 4,000 characters in the ledger)</div>` : ""}</div>`;
}

function MentionHead({ m, multi }) {
  return html`<div class="meta-row"><${Actor} name=${m.actor} bold /><span title=${fmtFull(m.ts)}>${fmtFull(m.ts)}</span><span>${m.channel}</span><span>${m.kind}</span>
    <span>${STANCE_GLYPH[m.stance] || ""} ${m.stance}</span>${m.certainty != null ? html`<span>certainty <b>${(+m.certainty).toFixed(2)}</b></span>` : ""}
    ${m.is_root ? html`<span class="chip k-flat">origin</span>` : ""}${m.is_correction ? html`<span class="chip k-fix">correction</span>` : ""}${m.is_relapse ? html`<span class="chip k-bad">relapse</span>` : ""}
    ${m.cited_source ? html`<span>cites <b>${m.cited_source}</b></span>` : ""}</div>`;
}

function EdgeBlock({ ev, multi }) {
  return html`<div>
    <h5>Link: ${ev.parent.actor} → ${ev.child.actor}</h5>
    <div class="meta-row" style="margin-bottom:6px"><${Grade} g=${ev.grade} /><span>${GRADE_TEXT[ev.grade] || ""}</span>${ev.p != null ? html`<span>p(this source) <b>${fmtP(ev.p)}</b>${ev.p_rank > 1 ? ` (rank ${ev.p_rank})` : ""}</span>` : ""}<span>chosen by ${ev.chosen_by || "rule"}</span></div>
    ${(ev.labels || []).length ? html`<div style="display:flex;gap:4px;flex-wrap:wrap;margin-bottom:6px">${ev.labels.map((l) => html`<${Chip} label=${l} short=${false} />`)}</div>` : ""}
    ${ev.label_rationale ? html`<p class="small" style="margin:0 0 6px"><b>Why these labels:</b> ${ev.label_rationale} <span class="muted">(${ev.labeller})</span></p>` : html`<p class="small muted" style="margin:0 0 6px">Labels by ${ev.labeller || "rule"}.</p>`}
    <p class="small" style="margin:0 0 8px"><b>Evidence:</b> ${ev.evidence}</p>
    <div class="hop"><div><h5>Source text (${ev.parent.actor}, ${fmtTime(ev.parent.ts, multi)})</h5><${MentionHead} m=${ev.parent} multi=${multi} /><${Raw} m=${ev.parent} /></div>
      <div class="arr">↓ ${KIND_NAME[strongest(ev.labels)]}</div>
      <div><h5>This text (${ev.child.actor}, ${fmtTime(ev.child.ts, multi)})</h5><${MentionHead} m=${ev.child} multi=${multi} /><${Raw} m=${ev.child} /></div></div>
    <p class="small muted">Highlighted: the matched span; shared rare details in blue. Raw refs: <span class="mono">${(ev.raw_refs || []).join(", ")}</span></p>
  </div>`;
}

function Drawer({ anchor, ctx, onClose, onAsk, swarmClaims }) {
  const [ev, setEv] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => {
    if (!anchor) return;
    setEv(null); setErr(null);
    evidence(ctx.swarm, ctx.claim, anchor).then(setEv, setErr);
  }, [anchor]);
  useEffect(() => {
    document.querySelectorAll(".sel").forEach((el) => el.classList.remove("sel"));
    if (anchor) document.querySelectorAll(`[data-anchor="${CSS.escape(anchor)}"]`).forEach((el) => el.classList.add("sel"));
  }, [anchor, ev]);
  const multi = ctx.multi;
  let body = html`<div class="skel"></div>`;
  let title = "Evidence";
  if (err) body = html`<div class="empty">${String(err.message || err)}</div>`;
  else if (ev && ev.type === "claim") {
    const id = anchor.slice(2);
    const r = (swarmClaims || {})[id];
    title = "Claim";
    body = r ? html`<div><h3 style="font-size:15px">${r.title}</h3><p class="mono small muted">${r.claim_id} · ${r.kind}</p>
      <dl class="kv"><dt>Actors reached</dt><dd>${r.n_reached}</dd><dt>Mentions</dt><dd>${n0(r.mentions)}</dd><dt>Hops</dt><dd>${r.hops}</dd>
      <dt>Correction reach</dt><dd>${r.corrections ? pct(r.correction_reach) : "no correction"}</dd><dt>Relapses</dt><dd>${r.relapses}</dd>
      <dt>Unbacked verifications</dt><dd>${r.unbacked_verifications}</dd><dt>First and last</dt><dd>${fmtFull(r.first_ts)} to ${fmtFull(r.last_ts)}</dd></dl>
      ${r.has_ledger ? html`<p><a class="btn primary" href=${href({ swarm: ctx.swarm, claim: id })}>Open this claim</a></p>` : html`<p class="muted">Its ledger is not in the workspace; run <code>python -m stemma trace-all ${ctx.swarm}</code>.</p>`}</div>`
      : html`<div class="empty">Claim ${id}</div>`;
  } else if (ev && ev.type === "edge") {
    title = `Link into ${ev.child.actor}'s mention`;
    body = html`<${EdgeBlock} ev=${ev} multi=${multi} />
      <div><h5>Candidate sources for this mention</h5><${SourcesView} focus=${ev.sources} multi=${multi} /></div>`;
  } else if (ev) {
    const m = ev.mention;
    title = `${m.actor}, ${fmtTime(m.ts, true)}`;
    body = html`<div><h5>${ev.type === "event" ? "Event" : "Mention"}</h5><${MentionHead} m=${m} multi=${multi} /><div style="height:6px"></div><${Raw} m=${m} />
        ${m.statement ? html`<dl class="kv" style="margin-top:8px"><dt>Statement</dt><dd>${m.statement.sentence}</dd><dt>About</dt><dd>${m.statement.about}</dd>
          <dt>Value</dt><dd>${m.statement.value ?? "none"} ${m.statement.unit || ""}</dd><dt>Hedged</dt><dd>${m.statement.hedged ? "yes" : "no"}</dd>
          ${m.statement.source ? html`<dt>Source named</dt><dd>${m.statement.source}</dd>` : ""}</dl>` : ""}
        <p class="small muted">Raw ref: <span class="mono">${m.raw_ref}</span> · anchor <span class="mono">${anchor}</span></p></div>
      ${(ev.checks || []).length ? html`<div><h5>Checks</h5>${ev.checks.map((c) => html`<p class="small"><span class="chip k-false">${CHECK_TEXT[c.check_type] || c.check_type}</span> ${c.detail}</p>`)}</div>` : ""}
      ${ev.edge ? html`<${EdgeBlock} ev=${ev.edge} multi=${multi} />` : html`<p class="muted">An origin: no earlier source among its candidates.</p>`}
      <div><h5>Where it came from: candidate sources</h5><${SourcesView} focus=${ev.sources} multi=${multi} /></div>`;
  }
  return html`<aside class=${"drawer" + (anchor ? " open" : "")} aria-hidden=${!anchor} aria-label="evidence">
    <div class="dh"><h3>${title}</h3>
      ${anchor && !EMBEDDED ? html`<button class="btn small" onClick=${() => onAsk(anchor)} title="Start a question about this element">Ask about this</button>` : ""}
      <button class="btn small" onClick=${() => { navigator.clipboard?.writeText(anchor); toast("Anchor copied"); }}>Copy anchor</button>
      <button class="btn ghost" onClick=${onClose} aria-label="Close">✕</button></div>
    <div class="db">${anchor ? body : ""}</div></aside>`;
}

// ------------------------------------------------------------------ side panel: views, ask, generate
const STAGES = ["Reading the trace profile", "Choosing components", "Checking the specification", "Checking data", "Checking provenance",
  "Rendering headless", "Critique", "Revising", "Saved"];

function JobPanel({ job, onClose }) {
  if (!job) return "";
  const stages = job.stages || [];
  return html`<div class="job" role="status">
    <div style="display:flex;justify-content:space-between;align-items:center"><b>${job.kind === "ask" ? "Answering your question" : "Generating the default view"}</b>
      ${job.status !== "running" ? html`<button class="btn ghost small" onClick=${onClose}>Close</button>` : html`<span class="spinner"></span>`}</div>
    <ol>${stages.map((s, i) => html`<li class=${i === stages.length - 1 && job.status === "running" ? "cur" : ""}>${s.stage}${s.detail ? html` <span class="faint">${s.detail}</span>` : ""} <span class="faint">${s.t}s</span></li>`)}</ol>
    ${job.status === "failed" ? html`<p style="color:var(--bad)">${job.error}</p>` : ""}
    ${job.status === "done" && job.result?.fallback ? html`<p class="small muted">${job.result.message}</p>` : ""}
  </div>`;
}

function Side({ route, views, onAsk, askText, setAskText, askRef, onGenerate, busy, claimInfo }) {
  const vs = views?.views || [];
  const dflt = views?.default;
  const cur = route.view || dflt || "fixed";
  const kindName = { fixed: "fixed layout, no LLM", default: "generated default", question: "question" };
  const hasDefault = vs.some((v) => v.kind === "default");
  return html`<aside class="side">
    <h4>Views</h4>
    <ul class="vlist">${vs.map((v) => html`<li><a class=${cur === v.id ? "on" : ""} href=${href({ ...route, view: v.id, anchor: null })}>
      ${v.kind === "question" ? v.question || v.title : v.title}${v.id === dflt ? " ★" : ""}
      <span class="vk">${kindName[v.kind] || v.kind}${v.stale ? " · stale" : ""}${v.checks && v.kind !== "fixed" ? (v.checks.passed ? " · checked" : " · checks failed") : ""}${v.pinned ? " · pinned" : ""}</span></a></li>`)}</ul>
    ${route.claim && !EMBEDDED ? html`<p style="margin:8px 4px"><button class="btn small" disabled=${busy} onClick=${() => onGenerate(hasDefault)}>${hasDefault ? "Regenerate default view" : "Generate default view (LLM)"}</button></p>` : ""}
    ${!EMBEDDED ? html`<h4>Ask a question</h4>
    <div class="ask"><textarea ref=${askRef} value=${askText} onInput=${(e) => setAskText(e.target.value)} placeholder=${route.claim ? "Which agents never saw the correction?" : "Which claims hardened, and who started them?"}
      onKeyDown=${(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) onAsk(); }} aria-label="question"></textarea>
      <button class="btn primary" disabled=${busy || !askText.trim()} onClick=${() => onAsk()}>Ask</button>
      <span class="hint">The answer is a new view built from the same components, checked before it is saved. Alt-click any mark to ask about it.</span></div>` : ""}
    ${claimInfo?.command ? html`<h4>Reproduce</h4><p class="small mono" style="margin:0 4px;word-break:break-all">${claimInfo.command}</p>` : ""}
  </aside>`;
}

// ------------------------------------------------------------------ main page (swarm or claim)
function Page({ route, setTitles, openAnchor }) {
  const [info, setInfo] = useState(null);
  const [swarmInfo, setSwarmInfo] = useState(null);
  const [views, setViews] = useState(null);
  const [spec, setSpec] = useState(null);
  const [err, setErr] = useState(null);
  const [askText, setAskText] = useState("");
  const [job, setJob] = useState(null);
  const [showSpec, setShowSpec] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [claimsIdx, setClaimsIdx] = useState({});
  const askRef = useRef(null);
  const reports = useRef({});
  const t0 = useRef(performance.now());
  const { swarm, claim } = route;

  const loadViews = useCallback(() => {
    if (EMBEDDED) { setViews({ views: [{ id: BOOT.route.view, title: BOOT.view.title, kind: BOOT.view.kind }], default: BOOT.route.view }); return; }
    api("/api/views", { swarm, claim: claim || "" }).then(setViews, () => {});
  }, [swarm, claim]);

  useEffect(() => {
    setInfo(null); setErr(null); setSwarmInfo(null);
    api("/api/swarm", { swarm }).then(setSwarmInfo, setErr);
    if (claim) api("/api/claim", { swarm, claim }).then((i) => { setActors(i.actors); setInfo(i); }, setErr);
    loadViews();
  }, [swarm, claim]);
  useEffect(() => {
    if (!swarm) return;
    query("claims", { swarm, claim: null, filter: null })
      .then((r) => setClaimsIdx(Object.fromEntries(r.rows.map((x) => [x.claim_id, x])))).catch(() => {});
  }, [swarm]);
  useEffect(() => {
    setSpec(null);
    window.__stemmaRender = { ready: false };
    reports.current = {};
    t0.current = performance.now();
    if (EMBEDDED) { setSpec(BOOT.view); return; }
    api("/api/view", { swarm, claim: claim || "", id: route.view || "default" }).then(setSpec, setErr);
  }, [swarm, claim, route.view]);
  useEffect(() => {
    setTitles({ swarm: swarmInfo?.label, claim: info ? (info.row?.title || claim) : null, view: spec && route.view && spec.title !== (info?.row?.title || claim) ? spec.title : null });
  }, [swarmInfo, info, spec]);

  const multi = info ? multiDay(info.first_ts, info.last_ts) : swarmInfo ? multiDay(swarmInfo.first_ts, swarmInfo.last_ts) : true;
  const filter = useMemo(() => {
    const out = { ...(spec?.filter || {}) };
    for (const [k, v] of Object.entries(route.filter || {})) out[k] = v;
    return out;
  }, [spec, JSON.stringify(route.filter)]);
  const n = spec?.layout?.length || 0;
  const ctx = useMemo(() => ({
    swarm, claim, info, swarmInfo, filter, multi,
    report: (idx, r) => {
      reports.current[idx] = r;
      if (Object.keys(reports.current).length === n) {
        markReady({ view: spec.id, swarm, claim, components: Object.values(reports.current), t0: t0.current });
      }
    },
  }), [swarm, claim, info, swarmInfo, JSON.stringify(filter), multi, spec]);

  const setFilter = (f) => go({ ...route, filter: f, anchor: null }, true);

  const runJob = (path, body) => {
    post(path, body).then(({ job: jid }) => {
      setJob({ id: jid, status: "running", kind: path.includes("ask") ? "ask" : "default", stages: [] });
      const poll = () => api("/api/job", { id: jid }).then((j) => {
        setJob(j);
        if (j.status === "running") setTimeout(poll, 800);
        else if (j.status === "done") {
          loadViews();
          if (j.result?.view_id) go({ swarm, claim, view: j.result.view_id });
          clearCache();
        }
      });
      poll();
    }, (e) => toast("Could not start: " + e.message));
  };
  const onAsk = (anchor) => {
    if (typeof anchor === "string") {
      setAskText(`About [${anchor}]: `);
      setTimeout(() => askRef.current?.focus(), 30);
      return;
    }
    runJob("/api/ask", { swarm, claim, question: askText });
  };
  window.__stemmaAsk = onAsk;
  const onGenerate = (force) => runJob("/api/views/generate", { swarm, claim, force });

  const doExport = async () => {
    setExporting(true);
    try {
      const anchors = [...new Set([...document.querySelectorAll("[data-anchor]")].map((e) => e.getAttribute("data-anchor"))
        .concat([...document.querySelectorAll('a[href^="#anchor:"]')].map((e) => e.getAttribute("href").slice(8))))];
      const ev = claim ? (await post("/api/evidence/batch", { swarm, claim, anchors })).evidence : {};
      const queries = {}, apis = {};
      for (const [k, v] of fetched.entries()) (k.startsWith("/api/") ? apis : queries)[k] = v;
      const out = await post("/api/export", { swarm, claim, view_id: spec.id, view: spec, route: { swarm, claim, view: spec.id, filter },
        embedded: { queries, api: apis, evidence: ev } });
      toast(`Exported to ${out.name}`);
      window.__stemmaExported = out.path;
      if (route.render) { setExporting(false); return out; }
      const a = document.createElement("a");
      a.href = out.url + "?dl=1"; a.download = out.name; a.click();
    } catch (e) { toast("Export failed: " + e.message); }
    setExporting(false);
  };
  window.__stemmaExport = doExport;
  const pin = () => post("/api/views/update", { swarm, claim, id: spec.id, pinned: !spec.pinned }).then((v) => { setSpec({ ...spec, pinned: v.pinned }); loadViews(); });
  const del = () => { if (confirm("Remove this view from the list? (The file is kept, marked deleted.)")) post("/api/views/update", { swarm, claim, id: spec.id, deleted: true }).then(() => { loadViews(); go({ swarm, claim }); }); };

  if (err) return html`<div class="main"><div class="empty">${String(err.message || err)}</div><p><a href=${href({ swarm })}>Back to the swarm</a></p></div>`;
  const ck = spec?.checks;
  const made = spec?.made_by || {};
  const labelsPresent = info?.row?.labels ? Object.keys(info.row.labels) : null;
  return html`<div class="page">
    <${Side} route=${route} views=${views} onAsk=${onAsk} askText=${askText} setAskText=${setAskText} askRef=${askRef} onGenerate=${onGenerate} busy=${job?.status === "running"} claimInfo=${info} />
    <main class="main">
      ${!spec ? html`<div class="skel"></div>` : html`
      <div class="vhead"><div>
        <h1>${spec.title}</h1>
        ${spec.question ? html`<p class="q">“${spec.question}”</p>` : ""}
        ${spec.why ? html`<p class="why">${spec.why}</p>` : ""}
        <div class="badges">
          ${spec.kind === "fixed" ? html`<span class="badge">fixed layout, no LLM</span>` : html`<span class="badge">${spec.kind === "default" ? "generated default" : "question"} · ${made.model || "?"}</span>`}
          ${ck ? html`<span class=${"badge " + (ck.passed ? "ok" : "bad")} title=${(ck.log || []).join("\n")}>${ck.passed ? "✓ checked" : "checks failed"}${ck.at ? " " + fmtTime(ck.at) : ""}</span>` : ""}
          ${ck?.takeaway_dropped ? html`<span class="badge warn">takeaway dropped: failed provenance</span>` : ""}
          ${spec.stale ? html`<span class="badge warn">stale: the ledger changed since this view was made</span>` : ""}
          ${info?.row?.kind ? html`<span class="badge">${info.row.kind} trace</span>` : ""}
          ${info?.ledger_hash ? html`<span class="badge mono" title="ledger hash">${info.ledger_hash.slice(0, 8)}</span>` : ""}
        </div></div>
        <div class="vh-actions">
          ${!EMBEDDED ? html`<button class="btn small" onClick=${doExport} disabled=${exporting}>${exporting ? html`<span class="spinner"></span> Exporting` : "Export HTML"}</button>` : ""}
          ${!EMBEDDED && spec.kind !== "fixed" ? html`<button class="btn small" onClick=${pin}>${spec.pinned ? "Unpin" : "Pin"}</button>` : ""}
          ${!EMBEDDED && spec.kind === "question" ? html`<button class="btn small" onClick=${del}>Remove</button>` : ""}
          <button class="btn small" onClick=${() => setShowSpec(true)}>Specification</button>
        </div></div>
      ${claim ? html`<${FilterBar} info=${info} filter=${route.filter} setFilter=${setFilter} labels=${labelsPresent} />` : ""}
      ${(claim && !info) || !swarmInfo ? html`<div class="skel"></div>` : html`<${ViewBody} spec=${spec} ctx=${ctx} />`}
      ${EMBEDDED ? html`<div class="foot"><p>Exported view. Trace: <code>${BOOT.command || ""}</code> · ledger ${info?.ledger_hash || ""}. The specification is embedded in this file (script#stemma-spec).</p></div>` : ""}
      `}
    </main>
    <${JobPanel} job=${job} onClose=${() => setJob(null)} />
    ${showSpec ? html`<div class="modal-bg" onClick=${(e) => e.target === e.currentTarget && setShowSpec(false)}><div class="modal" role="dialog" aria-label="specification">
      <div class="mh"><b>View specification</b><span><button class="btn small" onClick=${() => download((spec.id || "view") + ".json", JSON.stringify(spec, null, 2))}>Download</button> <button class="btn ghost" onClick=${() => setShowSpec(false)}>✕</button></span></div>
      <div class="mb"><pre>${JSON.stringify(spec, null, 2)}</pre></div></div></div>` : ""}
    <${Drawer} anchor=${route.anchor} ctx=${ctx} swarmClaims=${claimsIdx} onClose=${() => go({ ...route, anchor: null }, true)} onAsk=${(a) => { go({ ...route, anchor: null }, true); onAsk(a); }} />
  </div>`;
}

function Settings({ onClose }) {
  const [d, setD] = useState(null);
  const [u, setU] = useState(null);
  useEffect(() => { api("/api/swarms").then(setD); api("/api/usage").then(setU); }, []);
  return html`<div class="modal-bg" onClick=${(e) => e.target === e.currentTarget && onClose()}><div class="modal" role="dialog" aria-label="workspace">
    <div class="mh"><b>Workspace</b><button class="btn ghost" onClick=${onClose}>✕</button></div>
    <div class="mb">${!d ? html`<div class="skel"></div>` : html`
      <dl class="kv"><dt>Folder</dt><dd class="mono">${d.workspace}</dd>
        <dt>Ledger sources</dt><dd class="mono">${(d.sources?.ledgers || []).join(", ") || "none"}</dd>
        <dt>Trace-all sources</dt><dd class="mono">${(d.sources?.traceall || []).join(", ") || "none"}</dd>
        <dt>Swarms</dt><dd>${d.swarms.length}</dd></dl>
      <h4 style="margin:16px 0 6px">LLM usage (explorer only)</h4>
      ${u ? html`<dl class="kv"><dt>Prompts</dt><dd>${u.prompts} (${u.calls} real calls, ${u.cached} from cache)</dd><dt>Notional cost</dt><dd>$${u.notional_usd.toFixed(2)} (on the plan)</dd>
        ${Object.entries(u.by_model || {}).map(([m, x]) => html`<dt>${m}</dt><dd>${x.prompts} prompts, ${x.calls} calls, $${x.notional_usd.toFixed(2)}</dd>`)}</dl>` : ""}
      <p class="small muted">Every action is logged as the equivalent command in <span class="mono">recipe.log</span> in the workspace.</p>
      <button class="btn small" onClick=${() => post("/api/reload", {}).then(() => { clearCache(); toast("Reloaded traces"); })}>Reload traces from disk</button>`}
    </div></div></div>`;
}

// ------------------------------------------------------------------ app
function App() {
  const [route, setRoute] = useState(parseRoute());
  const [titles, setTitles] = useState({});
  const [settings, setSettings] = useState(false);
  // new traces from jobs: refresh what is shown without a restart (an open claim refreshes only if it was re-traced)
  const [version, setVersion] = useState({ n: 0, swarms: {}, claims: {}, whole: {} });
  useEffect(() => {
    if (EMBEDDED || parseRoute().render) return;
    connectJobs((ev, d) => {
      if (ev !== "workspace" && ev !== "views") return;
      setVersion((v) => {
        const n = v.n + 1;
        return { n, swarms: { ...v.swarms, [d.swarm]: n },
          claims: d.claim ? { ...v.claims, [d.swarm + "/" + d.claim]: n } : v.claims,
          whole: d.claim ? v.whole : { ...v.whole, [d.swarm]: n } };
      });
    });
    onJobFinish((j) => toast(`${j.title}: ${j.status}${j.status === "failed" && j.error ? ": " + j.error.slice(0, 120) : ""}`));
  }, []);
  useEffect(() => {
    const on = () => setRoute(parseRoute());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    const open = (a, alt) => {
      if (alt && window.__stemmaAsk) { window.__stemmaAsk(a); return; }
      if (EMBEDDED) { setRoute((r) => ({ ...r, anchor: a })); return; }
      go({ ...parseRoute(), anchor: a }, true);
    };
    const click = (e) => {
      const va = e.target.closest && e.target.closest('a[href^="#anchor:"]');
      if (va) { e.preventDefault(); open(va.getAttribute("href").slice(8), e.altKey || e.shiftKey); return; }
      const el = e.target.closest && e.target.closest("[data-anchor]");
      if (!el || e.target.closest("a[href]:not([href^='#anchor:'])")) return;
      open(el.getAttribute("data-anchor"), e.altKey || e.shiftKey);
    };
    const key = (e) => {
      if (e.key === "Escape") { const r = parseRoute(); if (r.anchor || EMBEDDED) (EMBEDDED ? setRoute((x) => ({ ...x, anchor: null })) : go({ ...r, anchor: null }, true)); }
      if ((e.key === "Enter" || e.key === " ") && e.target.getAttribute && e.target.getAttribute("data-anchor")) { e.preventDefault(); open(e.target.getAttribute("data-anchor"), e.altKey); }
    };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("click", click); document.removeEventListener("keydown", key); };
  }, []);
  useEffect(() => {
    document.title = [titles.view, titles.claim, titles.swarm, "Stemma"].filter(Boolean).map((t) => String(t).slice(0, 50)).join(" · ");
  }, [titles]);
  return html`<div class=${"shell" + (EMBEDDED ? " exported" : "") + (route.render ? " render" : "")}>
    <${Topbar} route=${route} swarmLabel=${titles.swarm} claimTitle=${titles.claim} viewTitle=${titles.view} onSettings=${() => setSettings(true)} />
    ${route.jobs ? html`<${JobsPage} route=${route} markReady=${markReady} />`
      : route.swarm ? html`<${Page} key=${route.swarm + "/" + route.claim + "/" + pageVersion(route, version)} route=${route} setTitles=${setTitles} />` : html`<${Home} key=${version.n} />`}
    ${settings ? html`<${Settings} onClose=${() => setSettings(false)} />` : ""}
    <${Toast} />
  </div>`;
}

function pageVersion(route, v) {
  // the swarm page refreshes when its swarm gets new traces; a claim page when that claim was re-traced or got views
  // (or when its whole swarm was traced again)
  if (!route.claim) return v.swarms[route.swarm] || 0;
  return Math.max(v.claims[route.swarm + "/" + route.claim] || 0, v.whole[route.swarm] || 0);
}

export function start(el) {
  try { const t = localStorage.getItem("stemma-theme"); if (t) document.documentElement.dataset.theme = t; } catch {}
  if (BOOT.theme) document.documentElement.dataset.theme = BOOT.theme;
  render(html`<${App} />`, el);
}
