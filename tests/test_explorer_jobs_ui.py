"""Explorer jobs in a real browser (Playwright, headless Chromium), with a stubbed LLM: import a small log and trace a
claim rules-only from the Jobs screen, see the trace appear on an open home page without a reload, open it with
every anchor resolving; and cancel a running job from the screen."""
import time

import pytest

from jobs_util import CLAIM, FIXTURE, call, install_fake_claude, start, stop, wait
from stemma.explorer.render import CHROMIUM, chromium_available

pytestmark = pytest.mark.skipif(not chromium_available(), reason="needs Playwright with Chromium")


@pytest.fixture
def browser_app(tmp_path, monkeypatch):
    from pathlib import Path
    from playwright.sync_api import sync_playwright
    pids = install_fake_claude(tmp_path, monkeypatch)
    ws, httpd, app = start(tmp_path)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM) if Path(CHROMIUM).exists() else p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 1000})
        errors = []
        ctx.on("weberror", lambda e: errors.append(str(e.error)))
        yield ws, app, ctx, errors, pids
        b.close()
    stop(httpd, app)


def test_import_and_rules_only_trace_end_to_end(browser_app):
    ws, app, ctx, errors, _ = browser_app
    home = ctx.new_page()
    home.goto(app.base_url + "/#/")
    home.wait_for_selector("text=No traces yet")
    pg = ctx.new_page()
    pg.goto(app.base_url + "/#/jobs")
    pg.wait_for_selector("text=New job")
    pg.fill("input[name=log]", str(FIXTURE))
    pg.wait_for_selector("text=looks like otel")
    pg.fill("input[name=name]", "relay")
    pg.wait_for_selector("code.cmd:has-text('python -m stemma import auto')")
    pg.wait_for_selector(".est:has-text('Cost: none')")
    pg.click("button[name=run]")
    pg.wait_for_selector(".jdetail[data-status=done]", timeout=30000)
    pg.click("a[data-next]")  # the ingest job chained after the import
    pg.wait_for_selector(".jdetail[data-status=done] >> text=Trace a claim in relay", timeout=30000)
    pg.click("text=Trace a claim in relay")
    pg.wait_for_function("document.querySelector('select[name=dataset]').value === 'relay'", timeout=5000)
    pg.fill("textarea[name=describe]", CLAIM)
    pg.uncheck("input[name=llm]")
    pg.wait_for_selector("code.cmd:has-text('--no-llm')")
    cmd = pg.inner_text("code.cmd")
    assert "--describe" in cmd and pg.inner_text(".est").startswith("Cost: none")
    pg.click("button[name=run]")
    pg.wait_for_selector(".jdetail[data-status=done] >> text=Open the trace", timeout=30000)
    detail = pg.inner_text(".jdetail")
    assert "finding mentions" in detail and "inferring parents" in detail and "none (no LLM calls)" in detail
    # the open home page picked the new swarm up from the server-sent event, without a reload
    home.wait_for_selector(".sc:has-text('relay')", timeout=10000)
    pg.evaluate("window.__stemmaRender = null")
    pg.click("text=Open the trace")
    pg.wait_for_function("window.__stemmaRender && window.__stemmaRender.ready && window.__stemmaRender.view === 'fixed' "
                         "&& window.__stemmaRender.unresolved", timeout=30000)
    pg.wait_for_function("window.__stemmaRender.checked !== undefined", timeout=10000)
    info = pg.evaluate("window.__stemmaRender")
    assert info["unresolved"] == [] and len(info["anchors"]) > 5
    assert all(c["status"] == "ok" for c in info["components"]), info["components"]
    assert "python -m stemma trace --dataset relay" in pg.inner_text("aside.side")
    assert errors == []
    lines = (ws.root / "recipe.log").read_text()
    assert lines.count("  python -m stemma ") == 3 and "trace --dataset relay" in lines


def test_cancel_from_the_jobs_screen(browser_app, monkeypatch):
    ws, app, ctx, errors, pids = browser_app
    call(app, "/api/jobs", {"kind": "import", "params": {"log": str(FIXTURE), "name": "relay"}})
    for j in app.runner.list():
        wait(app, j["id"])
    monkeypatch.setenv("FAKE_CLAUDE_SLEEP", "60")
    pg = ctx.new_page()
    pg.goto(app.base_url + "/#/jobs")
    pg.click("button[role=tab]:has-text('Trace every claim')")
    pg.wait_for_selector("select[name=dataset] option[value=relay]", state="attached")
    pg.select_option("select[name=dataset]", "relay")
    pg.wait_for_selector(".est:has-text('Estimated cost')")
    pg.click("button[name=run]")
    pg.wait_for_selector(".jdetail[data-status=running] >> text=extracting statements", timeout=30000)
    t0 = time.time()
    while not list(pids.iterdir()):
        assert time.time() - t0 < 20
        time.sleep(0.1)
    assert pg.is_visible("a[name=jobs] .badge")
    pg.click(".jdetail button[name=cancel]")
    pg.wait_for_selector(".jdetail[data-status=cancelled]", timeout=15000)
    assert "cancelled by the researcher" in pg.inner_text(".jerr")
    pg.wait_for_selector("a[name=jobs] .badge", state="detached", timeout=5000)
    assert errors == []
