# Human markup kit

A static page for marking real swarm data by hand, so Stemma can be scored against a person rather than against a
generator or another model (`docs/design/VALIDATION_PROTOCOL.md`, "Human markup").

- `markup.html`: the page. It shows a sheet of messages; for each message about the claim the person ticks "About the
  claim", picks the source row (an earlier row, H, O or ?) and ticks change codes (V P N S I A C R). Marks are kept in
  the browser as they go; "Download JSON" saves them. No server, no network: open the file in any browser.
- `sheet.py`: builds a sheet from a Markdown sheet such as `docs/design/o3_markup/SHEET.md`, embeds it in a copy of the
  page, and turns a saved marks file into the `row, source, codes` lines that `scripts/o3_markup_score.py` reads.
- `o3_sample30.html` (with `o3_sample30.sheet.json`): ready to send. The first 30 rows (A1 to A30, 10 June 2025) of the
  public AI Village o3 mailing-list sheet. About 20 minutes.

```bash
python tools/markup/sheet.py from-md docs/design/o3_markup/SHEET.md my.sheet.json --rows A1-A30 --id o3-a30
python tools/markup/sheet.py embed my.sheet.json o3-a30.html        # send this one file
python tools/markup/sheet.py lines o3-a30.marks.json > answer.txt    # after the person sends the JSON back
python scripts/o3_markup_score.py docs/design/o3_markup <ledger.jsonl> answer.txt --detail
```

The page can also open any sheet JSON (`{"sheet_id", "title", "claim", "rows": [{"row", "time", "speaker", "text"}]}`)
with "Open sheet…". The saved file (`format: stemma-markup/1`) holds the marker's name, start and save times, the
number of rows shown, and one record per marked row (`row`, `source`, `codes`, `note`), plus the same marks as lines.

Rules for a fair markup: the person sees only the sheet, not Stemma's output or the model markup in
`docs/design/o3_markup/answer.fable.txt`; the marks file is committed before Stemma is scored against it.

Tested in `tests/test_markup_kit.py`: parsing all 85 rows of `SHEET.md`, the 30-row sample, and a headless Chromium
round trip (mark three rows, unmark one, download, check the JSON and the lines).
