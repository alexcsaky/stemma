// Jobs (phase 2): load logs, validate, ingest, discover, trace one claim, trace every claim.
// Every job is a `python -m stemma ...` command run by the server (stemma/explorer/jobs.py); this screen builds the
// command from a form, shows its cost estimate, and follows its progress over server-sent events (/api/events).
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { api, post, clearCache } from "stemma/api";
import { html, n0, fmtFull } from "stemma/util";

// ------------------------------------------------------------------ live job store (one EventSource per page)
const store = { jobs: new Map(), subs: new Set(), logSubs: new Set(), es: null, connected: false, onWorkspace: null };
function emit() { store.subs.forEach((f) => f()); }
function upsert(j) { store.jobs.set(j.id, j); emit(); }

export function connectJobs(onWorkspace) {
  store.onWorkspace = onWorkspace;
  if (store.es || typeof EventSource === "undefined") return;
  const es = new EventSource("/api/events");
  store.es = es;
  es.addEventListener("hello", (e) => {
    const d = JSON.parse(e.data);
    store.jobs = new Map(d.jobs.map((j) => [j.id, j]));
    store.connected = true;
    emit();
  });
  es.addEventListener("job", (e) => {
    const j = JSON.parse(e.data);
    const before = store.jobs.get(j.id);
    upsert(j);
    if (before && before.status !== j.status && ["done", "failed", "cancelled"].includes(j.status) && store.onFinish) store.onFinish(j);
  });
  es.addEventListener("log", (e) => { const d = JSON.parse(e.data); store.logSubs.forEach((f) => f(d)); });
  for (const ev of ["workspace", "datasets", "views"]) {
    es.addEventListener(ev, (e) => { clearCache(); store.onWorkspace && store.onWorkspace(ev, JSON.parse(e.data)); emit(); });
  }
  es.onerror = () => { store.connected = false; emit(); }; // EventSource reconnects by itself ("retry: 2000")
}
export function onJobFinish(fn) { store.onFinish = fn; }

export function useJobs() {
  const [, setN] = useState(0);
  useEffect(() => { const f = () => setN((n) => n + 1); store.subs.add(f); return () => store.subs.delete(f); }, []);
  return { jobs: [...store.jobs.values()].sort((a, b) => (a.created < b.created ? 1 : -1)), connected: store.connected };
}
export function runningCount() { return [...store.jobs.values()].filter((j) => j.status === "running" || j.status === "queued").length; }

const STATUS = { queued: "queued", running: "running", done: "done", failed: "failed", cancelled: "cancelled", interrupted: "interrupted" };
function StatusBadge({ s }) { return html`<span class=${"jstat js-" + s} data-status=${s}>${STATUS[s] || s}</span>`; }
const usd = (x) => (x == null ? "n/a" : `$${Number(x).toFixed(2)}`);
const live = (j) => j && (j.status === "running" || j.status === "queued");

// ------------------------------------------------------------------ cost estimate
export function Estimate({ est }) {
  const [open, setOpen] = useState(false);
  if (!est) return "";
  if (!est.llm) return html`<p class="small muted est" data-usd-high="0">Cost: none (${est.method}).</p>`;
  return html`<div class="small est" data-usd-high=${est.usd_high}>
    <b>Estimated cost:</b> ${usd(est.usd_low)} to ${usd(est.usd_high)} notional, ${n0(est.prompts_low)} to ${n0(est.prompts_high)} LLM prompts${est.cached ? `; ${n0(est.cached)} already answered (cached, free)` : ""}.
    <button class="btn ghost small" onClick=${() => setOpen(!open)}>${open ? "Hide" : "How"}</button>
    ${open ? html`<table class="jt"><thead><tr><th>Stage</th><th>Model</th><th>Prompts</th><th>Cost</th><th></th></tr></thead><tbody>
      ${(est.stages || []).map((s) => html`<tr><td>${s.stage}</td><td>${s.model}</td><td class="num">${s.prompts_low === s.prompts_high ? s.prompts_low : `${s.prompts_low} to ${s.prompts_high}`}</td>
        <td class="num">${usd(s.usd_low)} to ${usd(s.usd_high)}</td><td class="muted">${s.note || ""}</td></tr>`)}</tbody></table>
      <p class="muted">${est.method}.${(est.notes || []).map((n) => " " + n + ".")}</p>` : ""}
  </div>`;
}

// ------------------------------------------------------------------ form pieces
function Field({ label, hint, children }) {
  return html`<label class="jf"><span class="jl">${label}</span>${children}${hint ? html`<span class="hint">${hint}</span>` : ""}</label>`;
}
function Check({ label, value, set, name }) {
  return html`<label class="jc"><input type="checkbox" name=${name} checked=${!!value} onChange=${(e) => set(e.target.checked)} /> ${label}</label>`;
}
const slug = (s) => (s || "").replace(/\.[^.]*$/, "").replace(/[^A-Za-z0-9_.-]+/g, "-").replace(/^[-.]+|-+$/g, "").slice(0, 60);

function PathInput({ value, set, name, placeholder, upload, onInspect }) {
  const ref = useRef(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!onInspect || !value) return;
    const t = setTimeout(() => api("/api/inspect", { path: value }).then(onInspect, () => {}), 350);
    return () => clearTimeout(t);
  }, [value]);
  const up = async (f) => {
    if (!f) return;
    setBusy(true);
    try {
      const r = await fetch(`/api/upload?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f, headers: { "X-Stemma": "1" } });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || `HTTP ${r.status}`);
      set(d.path);
    } catch (e) { alert(`Upload failed: ${e.message}`); }
    setBusy(false);
  };
  return html`<span class="jpath"><input type="text" name=${name} value=${value} placeholder=${placeholder} onInput=${(e) => set(e.target.value.trim())} spellcheck="false" />
    ${upload ? html`<input type="file" ref=${ref} style="display:none" onChange=${(e) => up(e.target.files[0])} />
      <button type="button" class="btn small" disabled=${busy} onClick=${() => ref.current.click()}>${busy ? "Uploading…" : "Upload…"}</button>` : ""}</span>`;
}

function DatasetSelect({ value, set, datasets }) {
  return html`<select name="dataset" value=${value} onChange=${(e) => set(e.target.value)}>
    <option value="">Choose a dataset</option>
    ${datasets.map((d) => html`<option value=${d.name} selected=${d.name === value}>${d.name} (${d.events == null ? "?" : n0(d.events)} events${d.source === "workspace" ? ", this workspace" : ""})</option>`)}
  </select>`;
}

// Preview (command + estimate), budget and Run: shared by every form
function RunBar({ kind, params, onStarted, disabled, label }) {
  const [pv, setPv] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [budget, setBudget] = useState("");
  const key = JSON.stringify([kind, params]);
  useEffect(() => {
    if (disabled) { setPv(null); setErr(null); return; }
    let ok = true;
    setErr(null);
    const t = setTimeout(() => post("/api/jobs/preview", { kind, params }).then((r) => ok && setPv(r), (e) => { if (ok) { setPv(null); setErr(e.message); } }), 400);
    return () => { ok = false; clearTimeout(t); };
  }, [key, disabled]);
  const run = async () => {
    setBusy(true);
    try {
      const r = await post("/api/jobs", { kind, params, budget_usd: budget || null });
      upsert(r.job);
      (r.follow_ups || []).forEach(upsert);
      onStarted && onStarted(r.job);
    } catch (e) { setErr(e.message); }
    setBusy(false);
  };
  return html`<div class="runbar">
    ${err ? html`<p class="jerr" role="alert">${err}</p>` : ""}
    ${pv ? html`<div><span class="jl">Command</span><code class="cmd">${pv.command || "(built when the previous job has finished)"}</code>
      ${(pv.follow_ups || []).length ? html`<p class="small muted">Then: ${pv.follow_ups.map((f) => f.title.toLowerCase()).join(", then ")}.</p>` : ""}
      <${Estimate} est=${pv.estimate} /></div>` : ""}
    <div class="row">
      ${pv && pv.estimate && pv.estimate.llm ? html`<label class="small">Stop if it spends more than $ <input type="number" min="0" step="0.5" name="budget" value=${budget} onInput=${(e) => setBudget(e.target.value)} style="width:70px" /></label>` : ""}
      <span style="flex:1"></span>
      <button class="btn primary" name="run" disabled=${disabled || busy || !pv} onClick=${run}>${label || "Run"}</button>
    </div></div>`;
}

// ------------------------------------------------------------------ forms
function LoadForm({ go }) {
  const [mode, setMode] = useState("import");
  const [log, setLog] = useState("");
  const [fmt, setFmt] = useState("auto");
  const [name, setName] = useState("");
  const [ingest, setIngest] = useState(true);
  const [noLlm, setNoLlm] = useState(false);
  const [guess, setGuess] = useState(null);
  const touched = useRef(false);
  const onInspect = (r) => {
    setGuess(r);
    if (!touched.current && r.exists) setName(slug(r.path.split("/").pop()));
  };
  const params = mode === "import" ? { format: fmt, log, name, ingest } : { sample: log, name, no_llm: noLlm };
  return html`<div class="jform">
    <div class="grp"><button class=${"tog" + (mode === "import" ? " on" : "")} onClick=${() => setMode("import")}>Framework log</button>
      <button class=${"tog" + (mode === "map" ? " on" : "")} onClick=${() => setMode("map")}>Flat JSON Lines log</button></div>
    <p class="small muted">${mode === "import" ? "OpenTelemetry GenAI, Inspect AI, LangSmith, AutoGen or CrewAI logs, converted into a swarm folder (stemma import)."
      : "Any flat log: an LLM drafts the field mapping (stemma map), you check and confirm it, then it is converted (stemma convert)."}</p>
    <${Field} label="Log file" hint=${guess ? (guess.exists ? (guess.kind === "file" ? (guess.format ? `looks like ${guess.format}` : guess.format_note || "") : "this is a folder; give a file") : "no such file") : "a path on this computer, or upload"}>
      <${PathInput} name="log" value=${log} set=${setLog} placeholder="/path/to/trace.json" upload onInspect=${onInspect} /><//>
    ${mode === "import" ? html`<${Field} label="Format"><select name="format" value=${fmt} onChange=${(e) => setFmt(e.target.value)}>
      ${["auto", "otel", "inspect", "langsmith", "autogen", "crewai"].map((f) => html`<option value=${f}>${f}</option>`)}</select><//>` : ""}
    <${Field} label="Name" hint="the swarm folder and dataset name"><input type="text" name="name" value=${name} onInput=${(e) => { touched.current = true; setName(e.target.value); }} /><//>
    ${mode === "import" ? html`<${Check} name="ingest" label="Then ingest it, so it can be traced" value=${ingest} set=${setIngest} />`
      : html`<${Check} name="no_llm" label="Rule-based guess only (no LLM)" value=${noLlm} set=${setNoLlm} />`}
    <${RunBar} kind=${mode} params=${params} disabled=${!log || !name} label=${mode === "import" ? "Import" : "Draft mapping"} onStarted=${(j) => go(j.id)} />
  </div>`;
}

function ValidateForm({ go }) {
  const [folder, setFolder] = useState("");
  return html`<div class="jform">
    <p class="small muted">Check a swarm folder against the default (Hugging Face AI Village) layout: what is present, what is missing, and what each gap costs.</p>
    <${Field} label="Swarm folder"><${PathInput} name="folder" value=${folder} set=${setFolder} placeholder="/path/to/swarm" /><//>
    <${RunBar} kind="validate" params=${{ folder }} disabled=${!folder} label="Validate" onStarted=${(j) => go(j.id)} />
  </div>`;
}

function IngestForm({ go }) {
  const [folder, setFolder] = useState("");
  const [name, setName] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [village, setVillage] = useState("");
  const [info, setInfo] = useState(null);
  const onInspect = (r) => {
    setInfo(r);
    if (r.kind === "folder" && r.start) { setStart(r.start); setEnd(r.end); }
    if (r.villages && r.villages.length === 1) setVillage("");
    if (!name && r.exists) setName(slug(r.path.split("/").pop()));
  };
  return html`<div class="jform">
    <p class="small muted">Load a swarm folder into an event table (stemma ingest hf), so its claims can be traced.</p>
    <${Field} label="Swarm folder" hint=${info && info.exists === false ? "no such folder" : info && info.note ? info.note : ""}><${PathInput} name="folder" value=${folder} set=${setFolder} placeholder="/path/to/swarm" onInspect=${onInspect} /><//>
    <${Field} label="Dataset name"><input type="text" name="name" value=${name} onInput=${(e) => setName(e.target.value)} /><//>
    <div class="row"><${Field} label="First date"><input type="date" name="start" value=${start} onInput=${(e) => setStart(e.target.value)} /><//>
      <${Field} label="Last date"><input type="date" name="end" value=${end} onInput=${(e) => setEnd(e.target.value)} /><//></div>
    ${info && info.villages && info.villages.length > 1 ? html`<${Field} label="Village"><select name="village" value=${village} onChange=${(e) => setVillage(e.target.value)}>
      <option value="">Choose one</option>${info.villages.map((v) => html`<option value=${v}>${v}</option>`)}</select><//>` : ""}
    <${RunBar} kind="ingest" params=${{ folder, name, start, end, village }} disabled=${!folder || !name} label="Ingest" onStarted=${(j) => go(j.id)} />
  </div>`;
}

function DiscoverForm({ go, datasets, preset }) {
  const [dataset, setDataset] = useState(preset.dataset || "");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [llm, setLlm] = useState(false);
  const ds = datasets.find((d) => d.name === dataset);
  useEffect(() => { if (ds) { setStart((ds.first_ts || "").slice(0, 10)); setEnd((ds.last_ts || "").slice(0, 10)); } }, [dataset]);
  return html`<div class="jform">
    <p class="small muted">Rank recurring claims across agents with rising certainty (stemma discover), to find what is worth tracing.</p>
    <${Field} label="Dataset"><${DatasetSelect} value=${dataset} set=${setDataset} datasets=${datasets} /><//>
    <div class="row"><${Field} label="First date"><input type="date" name="start" value=${start} onInput=${(e) => setStart(e.target.value)} /><//>
      <${Field} label="Last date"><input type="date" name="end" value=${end} onInput=${(e) => setEnd(e.target.value)} /><//></div>
    <${Check} name="llm" label="Ask an LLM to judge the top 30 (Claude Haiku)" value=${llm} set=${setLlm} />
    <${RunBar} kind="discover" params=${{ dataset, start, end, llm }} disabled=${!dataset} label="Discover" onStarted=${(j) => go(j.id)} />
  </div>`;
}

function TraceForm({ go, datasets, preset }) {
  const [dataset, setDataset] = useState(preset.dataset || "");
  const [describe, setDescribe] = useState(preset.describe || "");
  const [claimId, setClaimId] = useState("");
  const [llm, setLlm] = useState(true);
  const [matchLlm, setMatchLlm] = useState(false);
  const [views, setViews] = useState(true);
  useEffect(() => { if (preset.describe) setDescribe(preset.describe); if (preset.dataset) setDataset(preset.dataset); }, [preset.n]);
  const params = { dataset, describe, claim_id: claimId, no_llm: !llm, match: matchLlm ? "llm" : "exact", default_views: llm && views };
  return html`<div class="jform">
    <p class="small muted">Trace one claim from a plain description (stemma trace --describe): the names and figures in it become the seed.</p>
    <${Field} label="Dataset"><${DatasetSelect} value=${dataset} set=${setDataset} datasets=${datasets} /><//>
    <${Field} label="The claim" hint="e.g. “Halvorsen's survey: 37.4% of trial users churned in Q3”"><textarea name="describe" rows="2" value=${describe} onInput=${(e) => setDescribe(e.target.value)}></textarea><//>
    <${Field} label="Claim id" hint="optional; made from the description if empty"><input type="text" name="claim_id" value=${claimId} onInput=${(e) => setClaimId(e.target.value)} /><//>
    <${Check} name="llm" label="Refine change labels with an LLM (Claude Haiku)" value=${llm} set=${setLlm} />
    <${Check} name="match_llm" label="Also find reworded mentions (--match llm: Haiku extracts, Sonnet judges)" value=${matchLlm} set=${setMatchLlm} />
    ${llm ? html`<${Check} name="default_views" label="Then generate and check its default view (LLM)" value=${views} set=${setViews} />` : ""}
    <${RunBar} kind="trace" params=${params} disabled=${!dataset || !describe.trim()} label="Trace" onStarted=${(j) => go(j.id)} />
  </div>`;
}

function TraceAllForm({ go, datasets, preset }) {
  const [dataset, setDataset] = useState(preset.dataset || "");
  const [llm, setLlm] = useState(true);
  const [minAgents, setMinAgents] = useState(2);
  const [views, setViews] = useState(false);
  return html`<div class="jform">
    <p class="small muted">Find and trace every claim with no seed (stemma trace-all), ranked for the analyst.</p>
    <${Field} label="Dataset"><${DatasetSelect} value=${dataset} set=${setDataset} datasets=${datasets} /><//>
    <${Check} name="llm" label="LLM statements and grouping (Haiku extracts, Sonnet groups); off: rules only" value=${llm} set=${setLlm} />
    <${Field} label="Trace claims stated by at least"><span><input type="number" name="min_agents" min="1" max="100" value=${minAgents} onInput=${(e) => setMinAgents(e.target.value)} style="width:70px" /> agents</span><//>
    ${llm ? html`<${Check} name="default_views" label="Then generate default views for every traced claim (LLM)" value=${views} set=${setViews} />` : ""}
    <${RunBar} kind="trace-all" params=${{ dataset, no_llm: !llm, min_agents: minAgents, default_views: llm && views }} disabled=${!dataset} label="Trace every claim" onStarted=${(j) => go(j.id)} />
  </div>`;
}

const TABS = [["load", "Load logs"], ["validate", "Validate"], ["ingest", "Ingest"], ["discover", "Discover"], ["trace", "Trace a claim"], ["trace-all", "Trace every claim"]];

// ------------------------------------------------------------------ mapping review (stemma map: a person confirms)
function MapReview({ job }) {
  const [text, setText] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const { jobs } = useJobs();
  const name = job.params.name;
  useEffect(() => { api("/api/mapping", { name }).then((r) => setText(r.yaml), (e) => setErr(e.message)); }, [job.id, job.status]);
  const confirms = jobs.filter((j) => j.kind === "map-confirm" && j.params.name === name && j.created > job.created);
  const lastConfirm = confirms[0];
  const converts = jobs.filter((j) => j.kind === "convert" && j.params.name === name && j.created > job.created);
  const confirm = async () => {
    setBusy(true); setErr(null);
    try {
      await post("/api/mapping", { name, yaml: text });
      const r = await post("/api/jobs", { kind: "map-confirm", params: { sample: job.params.sample, name } });
      upsert(r.job);
    } catch (e) { setErr(e.message); }
    setBusy(false);
  };
  const convert = async () => {
    try {
      const r = await post("/api/jobs", { kind: "convert", params: { log: job.params.sample, name, ingest: true } });
      upsert(r.job); (r.follow_ups || []).forEach(upsert);
    } catch (e) { setErr(e.message); }
  };
  const ok = lastConfirm && lastConfirm.status === "done" && lastConfirm.result && lastConfirm.result.confirmed;
  return html`<div class="mapreview">
    <h3>Check the draft mapping</h3>
    <p class="small muted">Each key names the field of your log that holds it. Check every field against the log, edit if needed, then confirm. <code>stemma convert</code> refuses a mapping that is not confirmed.</p>
    ${(job.result && job.result.lines || []).length ? html`<pre class="checks">${job.result.lines.join("\n")}</pre>` : ""}
    ${text == null ? html`<div class="skel"></div>` : html`<textarea name="mapping" class="mono" rows=${Math.min(24, text.split("\n").length + 2)} value=${text} onInput=${(e) => setText(e.target.value)} spellcheck="false"></textarea>`}
    ${err ? html`<p class="jerr" role="alert">${err}</p>` : ""}
    ${lastConfirm ? html`<p class="small">Check: <${StatusBadge} s=${lastConfirm.status} /> ${lastConfirm.status === "done" ? (lastConfirm.result?.confirmed ? "confirmed; the mapping file is ready." : "not confirmed: the checks failed (see below).") : lastConfirm.error || ""}</p>
      ${lastConfirm.result && !lastConfirm.result.confirmed ? html`<pre class="checks">${(lastConfirm.result.lines || []).join("\n")}</pre>` : ""}` : ""}
    <div class="row"><button class="btn" name="confirm" disabled=${busy || text == null || live(lastConfirm)} onClick=${confirm}>Save and confirm</button>
      <button class="btn primary" name="convert" disabled=${!ok || converts.some(live)} onClick=${convert}>Convert and ingest</button></div>
  </div>`;
}

// ------------------------------------------------------------------ job detail
function useLog(job) {
  const [lines, setLines] = useState([]);
  const next = useRef(null); // line number expected next; null until the stored log has been fetched
  useEffect(() => {
    let alive = true;
    setLines([]); next.current = null;
    const pending = [];
    const sub = (d) => {
      if (d.id !== job.id) return;
      if (next.current == null) pending.push(d);
      else if (d.n >= next.current) { next.current = d.n + 1; setLines((l) => [...l, d.line].slice(-2000)); }
    };
    store.logSubs.add(sub);
    api("/api/jobs/log", { id: job.id }).then((r) => {
      if (!alive) return;
      const extra = pending.filter((d) => d.n >= r.next).sort((a, b) => a.n - b.n);
      setLines([...r.lines, ...extra.map((d) => d.line)].slice(-2000));
      next.current = extra.length ? extra[extra.length - 1].n + 1 : r.next;
    });
    return () => { alive = false; store.logSubs.delete(sub); };
  }, [job.id]);
  return lines;
}

function Progress({ job }) {
  const st = job.step;
  const frac = st && st.total ? Math.min(1, st.done / st.total) : null;
  return html`<div class="jprog">
    <ol class="jsteps">${(job.stages || []).map((s, i) => html`<li class=${i === job.stages.length - 1 && job.status === "running" ? "cur" : ""}>${s.name}${s.detail ? html` <span class="faint">${s.detail}</span>` : ""} <span class="faint">${s.t} s</span></li>`)}</ol>
    ${st && job.status === "running" ? html`<div class="pbar" role="progressbar" aria-valuenow=${st.done} aria-valuemax=${st.total || ""}><span style=${{ width: frac == null ? "100%" : `${(100 * frac).toFixed(1)}%` }} class=${frac == null ? "indef" : ""}></span></div>
      <p class="small muted">${st.name}: ${n0(st.done)}${st.total ? ` of ${n0(st.total)}` : ""}</p>` : ""}
  </div>`;
}

function Discovered({ job, onTrace }) {
  const [d, setD] = useState(null);
  useEffect(() => { if (job.status === "done") api("/api/jobs/output", { id: job.id }).then(setD, () => {}); }, [job.status]);
  if (!d || !d.candidates) return "";
  if (!d.candidates.length) return html`<p class="small muted">No claim recurred across ${job.params.min_agents} or more agents.</p>`;
  return html`<table class="jt"><thead><tr><th>#</th><th>Key</th><th>Agents</th><th>Mentions</th><th>First</th><th>Example</th><th></th></tr></thead><tbody>
    ${d.candidates.map((c) => html`<tr><td class="num">${c.rank}</td><td class="mono">${c.key}</td><td class="num">${c.agents}</td><td class="num">${c.mentions}</td>
      <td class="nowrap">${fmtFull(c.first_ts)}</td><td>${c.example || ""}</td>
      <td><button class="btn small" onClick=${() => onTrace({ dataset: job.params.dataset, describe: c.example || c.key })}>Trace this</button></td></tr>`)}</tbody></table>`;
}

function JobDetail({ job, onTrace, onDataset }) {
  const lines = useLog(job);
  const [showLog, setShowLog] = useState(true);
  const logRef = useRef(null);
  useEffect(() => { const el = logRef.current; if (el) el.scrollTop = el.scrollHeight; }, [lines.length]);
  const sp = job.spent || {};
  const est = job.estimate || {};
  const out = job.outputs || {};
  const cancel = () => post("/api/jobs/cancel", { id: job.id }).then(upsert, (e) => alert(e.message));
  const rerun = () => post("/api/jobs/rerun", { id: job.id }).then((j) => { upsert(j); location.hash = `#/jobs/${j.id}`; }, (e) => alert(e.message));
  return html`<section class="card jdetail" data-job=${job.id} data-status=${job.status}>
    <header><h2>${job.title}</h2><${StatusBadge} s=${job.status} />${job.status === "running" ? html`<span class="spinner"></span>` : ""}
      <span style="flex:1"></span>
      ${live(job) ? html`<button class="btn small" name="cancel" onClick=${cancel} disabled=${job.cancel_requested}>${job.cancel_requested ? "Cancelling…" : "Cancel"}</button>` : html`<button class="btn small" name="rerun" onClick=${rerun}>Run again</button>`}</header>
    <div class="body">
      <dl class="kv">
        <dt>Command</dt><dd><code class="cmd">${job.command || "(built when the job it waits for has finished)"}</code></dd>
        <dt>Started</dt><dd>${job.started ? fmtFull(job.started) : "not yet"}${job.seconds != null ? `; ran ${job.seconds} s` : ""}${job.after && job.after.length ? html`; after <a href=${"#/jobs/" + job.after[0]}>${job.after[0]}</a>` : ""}</dd>
        <dt>Cost</dt><dd class="spent" data-usd=${sp.usd}>${est.llm === false && !sp.calls ? "none (no LLM calls)" : html`${usd(sp.usd)} spent notional, ${n0(sp.calls)} LLM calls${sp.cached ? `, ${n0(sp.cached)} answered from cache` : ""}${sp.errors ? `, ${sp.errors} errors` : ""}; estimated ${usd(est.usd_low)} to ${usd(est.usd_high)}${job.budget_usd ? `; budget ${usd(job.budget_usd)}` : ""}`}
          ${Object.keys(sp.by_model || {}).length ? html`<br /><span class="small muted">${Object.entries(sp.by_model).map(([m, x]) => `${m}: ${x.calls} calls, ${usd(x.usd)}`).join("; ")}</span>` : ""}</dd>
      </dl>
      ${job.error ? html`<p class="jerr" role="alert"><b>${job.status === "failed" ? "Failed" : job.status === "cancelled" ? "Cancelled" : "Stopped"}:</b> ${job.error}</p>` : ""}
      <${Progress} job=${job} />
      ${(job.parent_of || []).length ? html`<p class="small">Then: ${job.parent_of.map((id, i) => { const c = store.jobs.get(id); return html`${i ? ", " : ""}<a href=${"#/jobs/" + id} data-next=${id}>${c ? c.title : id}</a> ${c ? html`<${StatusBadge} s=${c.status} />` : ""}`; })}</p>` : ""}
      ${job.status === "done" ? html`<div class="jnext">
        ${out.makes_traces && out.claim ? html`<a class="btn primary" href=${`#/s/${encodeURIComponent(out.swarm)}/c/${encodeURIComponent(out.claim)}`}>Open the trace</a>` : ""}
        ${out.makes_traces && !out.claim ? html`<a class="btn primary" href=${`#/s/${encodeURIComponent(out.swarm)}`}>Open the swarm</a>` : ""}
        ${out.makes_dataset ? html`<button class="btn primary" onClick=${() => onDataset(out.dataset, "trace")}>Trace a claim in ${out.dataset}</button>
          <button class="btn" onClick=${() => onDataset(out.dataset, "trace-all")}>Trace every claim</button><button class="btn" onClick=${() => onDataset(out.dataset, "discover")}>Discover</button>` : ""}
        ${out.makes_views ? html`<a class="btn" href=${`#/s/${encodeURIComponent(out.swarm)}` + (out.claim ? `/c/${encodeURIComponent(out.claim)}` : "")}>Open the view</a>` : ""}
        ${job.kind === "validate" || job.kind === "import" ? html`<span class=${job.result && job.result.valid ? "ok" : "bad"}>${job.result && job.result.valid ? "Valid" : ""}</span>` : ""}
      </div>` : ""}
      ${job.kind === "map" && job.status === "done" ? html`<${MapReview} job=${job} />` : ""}
      ${job.kind === "discover" ? html`<${Discovered} job=${job} onTrace=${onTrace} />` : ""}
      <p><button class="btn ghost small" onClick=${() => setShowLog(!showLog)}>${showLog ? "Hide" : "Show"} the full log (${n0(lines.length)} lines)</button></p>
      ${showLog ? html`<pre class="jlog" ref=${logRef}>${lines.join("\n")}</pre>` : ""}
    </div></section>`;
}

function JobList({ jobs, current }) {
  if (!jobs.length) return html`<div class="empty">No jobs yet.</div>`;
  return html`<table class="jt jlist"><thead><tr><th>Job</th><th>Status</th><th>Started</th><th>Time</th><th>Cost</th><th></th></tr></thead><tbody>
    ${jobs.slice(0, 80).map((j) => html`<tr class=${j.id === current ? "on" : ""} data-job=${j.id}>
      <td><a href=${"#/jobs/" + j.id}>${j.title}</a> <span class="small muted">${jobLabel(j)}</span></td>
      <td><${StatusBadge} s=${j.status} />${j.status === "running" && j.step && j.step.total ? html` <span class="small muted">${Math.round((100 * j.step.done) / j.step.total)}%</span>` : ""}</td>
      <td class="nowrap small">${j.started ? fmtFull(j.started) : ""}</td><td class="num small">${j.seconds != null ? `${j.seconds} s` : ""}</td>
      <td class="num small">${j.spent && j.spent.calls ? usd(j.spent.usd) : ""}</td>
      <td>${live(j) ? html`<button class="btn ghost small" onClick=${() => post("/api/jobs/cancel", { id: j.id }).then(upsert)}>Cancel</button>` : ""}</td></tr>`)}</tbody></table>`;
}
function jobLabel(j) {
  const p = j.params || {};
  return p.name || (p.describe ? `${p.dataset}: ${p.describe.slice(0, 60)}` : p.dataset || p.swarm || (p.folder || "").split("/").pop() || "");
}

// ------------------------------------------------------------------ page
export function JobsPage({ route, markReady }) {
  const { jobs, connected } = useJobs();
  const [tab, setTab] = useState(route.tab || "load");
  const [datasets, setDatasets] = useState([]);
  const [preset, setPreset] = useState({ n: 0 });
  const [err, setErr] = useState(null);
  const loadDs = () => api("/api/datasets").then((d) => setDatasets(d.datasets), (e) => setErr(e.message));
  useEffect(() => { loadDs(); }, [jobs.filter((j) => j.kind === "ingest" && j.status === "done").length]);
  useEffect(() => {
    markReady && markReady({ view: "jobs", components: [] });
    api("/api/jobs").catch((e) => setErr(`Jobs cannot run here: ${e.message}`));
  }, []);
  const go = (id) => { location.hash = `#/jobs/${id}`; };
  const cur = route.job ? jobs.find((j) => j.id === route.job) : null;
  const onTrace = (p) => { setPreset({ ...p, n: preset.n + 1 }); setTab("trace"); window.scrollTo(0, 0); };
  const onDataset = (dataset, t) => { setPreset({ dataset, n: preset.n + 1 }); setTab(t); window.scrollTo(0, 0); };
  const props = { go, datasets, preset };
  return html`<div class="home jobs">
    <h1>Jobs</h1>
    <p class="lede">Load logs, check them, and trace claims. Each job runs the same command as the terminal, shown before it runs and written to <span class="mono">recipe.log</span>, so every result can be reproduced.
      ${connected ? "" : html` <span class="small" style="color:var(--bad)">(not connected to live progress; retrying)</span>`}</p>
    ${err ? html`<p class="jerr">${err}</p>` : ""}
    <section class="card"><header><h2>New job</h2></header><div class="body">
      <div class="grp tabs" role="tablist">${TABS.map(([k, t]) => html`<button role="tab" aria-selected=${tab === k} class=${"tog" + (tab === k ? " on" : "")} onClick=${() => setTab(k)}>${t}</button>`)}</div>
      ${tab === "load" ? html`<${LoadForm} ...${props} />` : tab === "validate" ? html`<${ValidateForm} ...${props} />` : tab === "ingest" ? html`<${IngestForm} ...${props} />`
        : tab === "discover" ? html`<${DiscoverForm} key=${"d" + preset.n} ...${props} />` : tab === "trace" ? html`<${TraceForm} ...${props} />` : html`<${TraceAllForm} key=${"a" + preset.n} ...${props} />`}
    </div></section>
    ${cur ? html`<${JobDetail} key=${cur.id} job=${cur} onTrace=${onTrace} onDataset=${onDataset} />` : route.job ? html`<div class="empty">Loading job ${route.job}…</div>` : ""}
    <h2>Recent jobs</h2>
    <${JobList} jobs=${jobs} current=${route.job} />
  </div>`;
}
