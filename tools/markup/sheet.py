"""Human markup kit: build a sheet for tools/markup/markup.html and read the marks it saves.

    python tools/markup/sheet.py from-md docs/design/o3_markup/SHEET.md sheet.json --first 30 --id o3-a30
    python tools/markup/sheet.py embed sheet.json o3-a30.html      # one self-contained page to send to a person
    python tools/markup/sheet.py lines o3-a30.marks.json > answer.txt   # 'row, source, codes' lines

The answer lines are the format scripts/o3_markup_score.py reads. A sheet is JSON:
{"sheet_id", "title", "claim", "rows": [{"row": "A1", "time": "18:11:22", "speaker": "o3", "text": "..."}]}.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
_ROW = re.compile(r"^\*\*([A-Z]\d+)\*\* · (\d\d:\d\d:\d\d) · (.+?)\s*\n\n((?:> .*\n?)+)", re.M)
O3_CLAIM = ("The mailing list claim: the supposed list of email addresses the agents would invite (its existence, its "
            "size such as 87 or 93, exporting it, its hash), and doubts or corrections about it.")


def parse_md(text: str) -> list[dict]:
    rows = []
    for m in _ROW.finditer(text):
        body = "\n".join(l[2:] for l in m.group(4).rstrip("\n").split("\n"))
        rows.append({"row": m.group(1), "time": m.group(2), "speaker": m.group(3), "text": body})
    return rows


def from_md(src: Path, first: int | None, rows: str | None, claim: str, sheet_id: str, title: str | None) -> dict:
    allrows = parse_md(src.read_text())
    if rows:
        a, b = rows.split("-")
        ids = [r["row"] for r in allrows]
        allrows = allrows[ids.index(a): ids.index(b) + 1]
    if first:
        allrows = allrows[:first]
    return {"sheet_id": sheet_id, "title": title or f"Markup: {sheet_id}", "claim": claim, "source_file": str(src),
            "rows": allrows}


def embed(sheet: dict) -> str:
    html = (HERE / "markup.html").read_text()
    data = json.dumps(sheet, ensure_ascii=False).replace("</", "<\\/")
    marker = '<script type="application/json" id="sheet-data">null</script>'
    assert marker in html
    return html.replace(marker, f'<script type="application/json" id="sheet-data">{data}</script>')


def lines(marks: dict) -> list[str]:
    return [f"{m['row']}, {m.get('source') or '?'}, {' '.join(m.get('codes') or []) or '?'}" for m in marks["marks"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("from-md"); a.add_argument("src"); a.add_argument("out")
    a.add_argument("--first", type=int); a.add_argument("--rows", help="inclusive range such as A1-A30")
    a.add_argument("--claim", default=O3_CLAIM); a.add_argument("--id", default="sheet"); a.add_argument("--title")
    e = sub.add_parser("embed"); e.add_argument("sheet"); e.add_argument("out")
    l = sub.add_parser("lines"); l.add_argument("marks")
    args = ap.parse_args(argv)
    if args.cmd == "from-md":
        s = from_md(Path(args.src), args.first, args.rows, args.claim, args.id, args.title)
        Path(args.out).write_text(json.dumps(s, indent=1, ensure_ascii=False))
        print(f"{len(s['rows'])} rows -> {args.out}")
    elif args.cmd == "embed":
        Path(args.out).write_text(embed(json.loads(Path(args.sheet).read_text())))
        print(f"wrote {args.out}")
    else:
        print("\n".join(lines(json.loads(Path(args.marks).read_text()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
