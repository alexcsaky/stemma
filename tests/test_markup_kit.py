"""The human markup kit (tools/markup/): sheet building, embedding, and a browser round trip when Chromium is present."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("markup_sheet", ROOT / "tools" / "markup" / "sheet.py")
sheet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sheet)
SHEET_MD = ROOT / "docs" / "design" / "o3_markup" / "SHEET.md"


def test_parse_sheet_md_rows():
    rows = sheet.parse_md(SHEET_MD.read_text())
    assert len(rows) == 85
    assert rows[0]["row"] == "A1" and rows[0]["speaker"] == "o3" and rows[0]["time"] == "18:11:22"
    assert rows[1]["speaker"] == "adam (human)"


def test_sample_embed_and_lines(tmp_path):
    s = sheet.from_md(SHEET_MD, 30, None, sheet.O3_CLAIM, "t", None)
    assert [r["row"] for r in s["rows"]][-1] == "A30"
    html = sheet.embed(s)
    assert '"sheet_id": "t"' in html and "</script>" in html
    assert html.count('id="sheet-data"') == 1
    marks = {"marks": [{"row": "A6", "source": "O", "codes": ["I"]}, {"row": "A8", "source": "A6", "codes": ["V", "A"]}]}
    assert sheet.lines(marks) == ["A6, O, I", "A8, A6, V A"]


def _chromium():
    for p in ("/opt/pw-browsers/chromium", os.environ.get("STEMMA_CHROMIUM", "")):
        if p and Path(p).exists():
            return p
    return None


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="playwright not installed")
def test_browser_round_trip(tmp_path):
    from playwright.sync_api import Error, sync_playwright
    s = sheet.from_md(SHEET_MD, 30, None, sheet.O3_CLAIM, "rt", None)
    page_path = tmp_path / "rt.html"
    page_path.write_text(sheet.embed(s))
    with sync_playwright() as pw:
        try:
            exe = _chromium()
            browser = pw.chromium.launch(**({"executable_path": exe} if exe else {}))
        except Error:
            pytest.skip("no Chromium available")
        page = browser.new_page(accept_downloads=True)
        page.goto(page_path.as_uri())
        assert page.locator(".row").count() == 30
        page.fill("#marker", "test")
        for row, src, codes in (("A6", "O", ["I"]), ("A8", "A6", ["V", "A"]), ("A2", "H", ["C"])):
            card = page.locator(f"#row-{row}")
            card.locator(".about-box").check()
            card.locator("select.source").select_option(src)
            for c in codes:
                card.locator(f".codes label[title={c}]").click()
        page.locator("#row-A2 .about-box").uncheck()          # unmark again
        with page.expect_download() as d:
            page.click("#download")
        out = json.loads(Path(d.value.path()).read_text())
        browser.close()
    assert out["format"] == "stemma-markup/1" and out["marker"] == "test" and out["rows_shown"] == 30
    assert out["lines"] == ["A6, O, I", "A8, A6, V A"]
