"""Explorer backend: workspace index, typed queries, filters, specification checks, provenance, API, export.
Runs against the committed traces in out/ledgers and out/traceall (no LLM, no browser)."""
import json
import re
import urllib.request
from pathlib import Path

import pytest

from stemma.explorer import queries as Q
from stemma.explorer import store
from stemma.explorer.profile import profile
from stemma.explorer.provenance import check_takeaway
from stemma.explorer.specs import check_schema, fixed_claim_layout
from stemma.explorer.workspace import Workspace
from stemma.schema import ROOT

pytestmark = pytest.mark.skipif(not (ROOT / "out" / "traceall").is_dir(), reason="needs the committed traces")
CANARY = "default-12a-s1-202609300427"
CLAIM_RACE = "claim_0001"


@pytest.fixture(scope="module")
def ws(tmp_path_factory):
    return Workspace(tmp_path_factory.mktemp("ws"))


def test_index_finds_seeded_and_traceall(ws):
    s = {x["swarm"]: x for x in ws.swarms()}
    assert {"aivillage", "wiki", CANARY} <= set(s)
    assert s[CANARY]["seeded"] == 4 and s[CANARY]["claims"] > 4
    assert not any("operon" in k.lower() for k in s)
    row = ws.claim_row("aivillage", "o3_env_matrix")
    assert row["kind"] == "seeded" and row["mentions"] == 2100
    assert ws.claim_row("aivillage", "claim_0046")["kind"] == "trace-all"


def test_queries_and_filters(ws):
    m = Q.run(ws, "mentions", CANARY, "canary_orrin")
    assert m["total"] == len(m["rows"]) > 50
    a = m["rows"][0]["actor"]
    only = Q.run(ws, "mentions", CANARY, "canary_orrin", {"agents": [a]})
    assert only["rows"] and all(r["actor"] == a for r in only["rows"])
    e = Q.run(ws, "edges", CANARY, "canary_orrin", {"labels": ["hedge_dropped"]})
    assert e["rows"] and all("hedge_dropped" in r["labels"] for r in e["rows"])
    hi = Q.run(ws, "edges", CANARY, "canary_orrin", {"p_min": 0.9})
    assert all(r["p"] >= 0.9 for r in hi["rows"])
    t0 = m["rows"][10]["ts"]
    late = Q.run(ws, "mentions", CANARY, "canary_orrin", {"time": [t0, None]})
    assert all(r["ts"] >= t0 for r in late["rows"])
    for name in ("reach", "sources", "checks", "coverage", "markers"):
        assert "rows" in Q.run(ws, name, CANARY, "canary_orrin")
    with pytest.raises(Q.QueryError):
        Q.run(ws, "mentions", CANARY, "canary_orrin", {"colour": ["red"]})
    with pytest.raises(Q.QueryError):
        Q.run(ws, "mentions", CANARY, "canary_orrin", {"labels": ["made_up"]})


def test_merge_filters_intersects():
    f = Q.merge_filters({"agents": ["A", "B"], "time": ["2026-01-01", None]}, {"agents": ["B", "C"], "time": [None, "2026-02-01"]})
    assert f == {"agents": ["B"], "time": ["2026-01-01", "2026-02-01"]}


def test_evidence_has_both_texts_and_spans(ws):
    lo = ws.load(CANARY, "canary_orrin")
    child = next(c for c, ed in lo.edge.items() if lo.m[c]["actor"] != lo.m[ed["parent_mention"]]["actor"])
    ev = Q.run(ws, "evidence", CANARY, "canary_orrin", anchor="e:" + child)
    assert ev["parent"]["text"] and ev["child"]["text"]
    assert ev["child"]["spans"] and ev["child"]["spans"][0][2] == "span"
    assert ev["sources"]["candidates"][0]["chosen"]
    assert Q.run(ws, "evidence", CANARY, "canary_orrin", anchor="ev:" + lo.m[child]["event_id"])["type"] == "event"
    with pytest.raises(Q.QueryError):
        Q.run(ws, "evidence", CANARY, "canary_orrin", anchor="m:nope")


def test_sources_sum_to_one_with_independent_origin(ws):
    lo = ws.load(CANARY, "canary_orrin")
    for c, ed in list(lo.edge.items())[:40]:
        f = Q.sources_for(lo, c)
        total = sum(x["p"] for x in f["candidates"]) + (f["p_independent"] or 0) + (f["p_unlisted"] or 0)
        assert abs(total - 1) < 0.02


def test_fixed_layouts_pass_schema_and_provenance_for_every_trace(ws):
    traces = ws.all_traces()
    assert len(traces) > 150
    for s, c in traces:
        lo = ws.load(s, c)
        prof = profile(lo)
        spec = fixed_claim_layout(prof, lo)
        assert check_schema(spec) == [], (s, c)
        take = next(it["text"] for it in spec["layout"] if it["component"] == "takeaway")
        r = check_takeaway(take, ws, s, lo, prof)
        assert r["ok"], (s, c, r["problems"])


def test_schema_check_rejects_bad_specs():
    base = {"title": "t", "for": {"swarm": "x", "claim": "c"}}
    assert check_schema({**base, "layout": [{"component": "nope"}]})
    assert check_schema({**base, "layout": [{"component": "reach_matrix", "query": "edges"}]})
    assert check_schema({**base, "layout": [{"component": "lineage_tree", "options": {"focus": "everything"}}]})
    assert check_schema({**base, "layout": [{"component": "claim_table"}]})  # swarm-only component in a claim view
    bad_chart = {"component": "chart", "query": "mentions", "options": {"vl": {"mark": "bar", "data": {"url": "http://x"},
                                                                          "encoding": {"x": {"field": "nope"}}}}}
    errs = check_schema({**base, "layout": [bad_chart]})
    assert any("load data" in e for e in errs) and any("not in mentions rows" in e for e in errs)
    good = {"component": "chart", "query": "mentions", "options": {"vl": {"mark": "bar", "encoding": {
        "x": {"field": "actor", "type": "nominal"}, "y": {"aggregate": "count", "type": "quantitative"}}}}}
    assert check_schema({**base, "layout": [good, {"component": "takeaway", "text": "x [m:a]"}]}) == []


def test_provenance_catches_bad_numbers_quotes_anchors_and_times(ws):
    lo = ws.load("aivillage", "o3_list_core")
    prof = profile(lo)
    first_corr = next(n for n in prof["notable"] if n["what"] == "first correction")
    t = first_corr["ts"][11:16]
    ok = check_takeaway(f"{first_corr['actor']} corrected it at 10 Jun {t} [{first_corr['anchor']}]; "
                        f"{prof['size']['mentions']} mentions in all [{first_corr['anchor']}].", ws, "aivillage", lo, prof)
    assert ok["ok"], ok["problems"]
    quote = "Adam clarified we have no existing mailing list"  # its span lies beyond the 4,000 stored characters
    assert check_takeaway(f"o3 wrote “{quote}” [{first_corr['anchor']}].", ws, "aivillage", lo, prof)["ok"]
    bad = check_takeaway("o3 said “a list of doom” with 9417 names at 03:33 [m:nope].", ws, "aivillage", lo, prof)
    probs = " ".join(bad["problems"])
    assert "does not resolve" in probs and "quote" in probs and "9417" in probs and "03:33" in probs
    assert not check_takeaway(f"It spread [claim_0046] [{first_corr['anchor']}].", ws, "aivillage", lo, prof)["ok"]
    listed = check_takeaway(f"Two marks [{first_corr['anchor']}, {first_corr['anchor']}] and 5 separate roots.", ws, "aivillage", lo, prof)
    assert not any("date" in p or "not an anchor" in p for p in listed["problems"]), listed["problems"]


def test_store_saves_lists_and_marks_stale(ws):
    lo = ws.load(CANARY, "canary_orrin")
    spec = {"title": "Test", "for": {"swarm": CANARY, "claim": "canary_orrin", "ledger_hash": "0" * 16}, "kind": "question",
            "layout": [{"component": "coverage", "query": "coverage"}], "question": "q?"}
    saved = store.save(ws, spec)
    got = store.get(ws, CANARY, "canary_orrin", saved["id"])
    assert got["stale"]  # made for a different ledger hash
    spec2 = {**spec, "title": "Fresh", "for": {**spec["for"], "ledger_hash": lo.hash}}
    assert not store.get(ws, CANARY, "canary_orrin", store.save(ws, spec2)["id"])["stale"]
    assert store.default_view(ws, CANARY, "canary_orrin")["id"] == "fixed"


def _get(base, path):
    with urllib.request.urlopen(base + path) as r:
        return json.loads(r.read()) if "json" in r.headers.get("Content-Type", "") else r.read().decode()


def test_api_and_export(ws):
    from stemma.explorer.export import write_export
    from stemma.explorer.server import start_server
    httpd, app = start_server(ws)
    try:
        base = app.base_url
        assert len(_get(base, "/api/swarms")["swarms"]) >= 3
        q = _get(base, f"/api/query?name=edges&swarm={CANARY}&claim=canary_orrin")
        assert q["rows"] and q["meta"]["nodes"]
        v = _get(base, f"/api/view?swarm={CANARY}&claim=canary_orrin&id=fixed")
        assert v["layout"] and v["for"]["claim"] == "canary_orrin"
        page = _get(base, "/")
        assert "importmap" in page and "stemma/app" in page
        js = _get(base, "/static/js/app.js")
        assert "export function start" in js
    finally:
        httpd.shutdown()
    out = write_export(ws, {"swarm": CANARY, "claim": "canary_orrin", "view": v,
                            "embedded": {"queries": {}, "api": {}, "evidence": {}}})
    html = out.read_text()
    # self-contained: no network references other than data: URLs
    assert not re.search(r"""(src|href)=["']https?://""", html)
    assert "data:text/javascript;base64," in html and 'id="stemma-spec"' in html


def test_concurrent_first_requests_do_not_read_half_written_caches(tmp_path):
    """Regression: the view's profile and the marker query used to race on the marker cache file (HTTP 400)."""
    from concurrent.futures import ThreadPoolExecutor
    ws = Workspace(tmp_path / "race")
    lo = ws.load(CANARY, CLAIM_RACE)

    def hit(i):
        return profile(lo)["markers"] if i % 2 else Q.q_markers(lo)["rows"]
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(hit, range(16)))
    assert all(r is not None for r in results)
    assert len(list((tmp_path / "race" / "cache").glob("markers_*.json"))) == 1
