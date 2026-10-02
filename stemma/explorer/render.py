"""Headless rendering of views (Q7_EXPLORER.md, section 6, check 4) with Playwright and Chromium.

One worker thread owns the browser (Playwright's sync API is bound to one thread); jobs hand it URLs through a
queue. Each render waits until every component has reported (`window.__stemmaRender`), then records component
statuses, the anchors drawn and which of them do not resolve, the time to ready, and a full-page screenshot.
"""
from __future__ import annotations

import os
import queue
import threading
import time
from concurrent.futures import Future
from pathlib import Path

CHROMIUM = "/opt/pw-browsers/chromium"


def chromium_available() -> bool:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return Path(CHROMIUM).exists() or bool(os.environ.get("PLAYWRIGHT_BROWSERS_PATH"))


class Renderer:
    def __init__(self, width: int = 1400, height: int = 1000):
        self.width, self.height = width, height
        self.q: queue.Queue = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            kw = {"executable_path": CHROMIUM} if Path(CHROMIUM).exists() else {}
            browser = p.chromium.launch(**kw)
            while True:
                item = self.q.get()
                if item is None:
                    break
                fut, args = item
                try:
                    fut.set_result(self._render(browser, **args))
                except Exception as exc:
                    fut.set_exception(exc)
            browser.close()

    def _render(self, browser, url: str, shot: Path | None, timeout: float = 30.0, dark: bool = False,
                full_page: bool = True, element_shots: Path | None = None) -> dict:
        ctx = browser.new_context(viewport={"width": self.width, "height": self.height}, device_scale_factor=1,
                                  color_scheme="dark" if dark else "light")
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        t0 = time.time()
        try:
            page.goto(url)
            page.wait_for_function("window.__stemmaRender && window.__stemmaRender.ready && window.__stemmaRender.unresolved",
                                   timeout=timeout * 1000)
            ready = round(time.time() - t0, 3)
            page.wait_for_timeout(250)  # charts finish drawing after their data arrives
            info = page.evaluate("window.__stemmaRender")
            info["seconds_to_ready"] = ready
            info["errors"] = errors
            if shot:
                shot.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(shot), full_page=full_page)
                info["screenshot"] = str(shot)
            if element_shots:
                element_shots.mkdir(parents=True, exist_ok=True)
                info["card_shots"] = []
                for i, c in enumerate(page.query_selector_all(".card")):
                    comp = c.get_attribute("data-component") or f"card{i}"
                    p = element_shots / f"{i:02d}_{comp}.png"
                    c.screenshot(path=str(p))
                    info["card_shots"].append(str(p))
            return info
        except Exception as exc:
            return {"ready": False, "error": f"{type(exc).__name__}: {exc}", "errors": errors,
                    "seconds_to_ready": None}
        finally:
            ctx.close()

    def render(self, url: str, shot: Path | None = None, **kw) -> dict:
        fut: Future = Future()
        self.q.put((fut, {"url": url, "shot": shot, **kw}))
        return fut.result(timeout=kw.get("timeout", 30.0) + 60)

    def close(self):
        self.q.put(None)


_SHARED: Renderer | None = None
_LOCK = threading.Lock()


def shared() -> Renderer:
    global _SHARED
    with _LOCK:
        if _SHARED is None:
            _SHARED = Renderer()
        return _SHARED
