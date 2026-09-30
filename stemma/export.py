"""`stemma export`: W3C PROV-JSON and Docent-style metadata from a trace ledger (stretch S2).

PROV mapping: each mention is a prov:Entity; each actor a prov:Agent; wasAttributedTo links a mention to
its actor; wasDerivedFrom links child to parent with Stemma attributes (grade, labels, labeller, evidence).
Docent-style output: one record per source event with a `metadata.stemma` block, for joining onto
transcripts by event id. The Docent field layout is a best guess from its public docs, not validated.
"""
from __future__ import annotations

import json
from pathlib import Path

from stemma.schema import ROOT, read_jsonl


def _q(s: str) -> str:
    return "stemma:" + "".join(c if c.isalnum() or c in "-_.:" else "_" for c in s)


def to_prov(rows: list[dict]) -> dict:
    meta = next((r for r in rows if r["type"] == "meta"), {})
    ms = [r for r in rows if r["type"] == "mention"]
    es = [r for r in rows if r["type"] == "edge"]
    doc = {"prefix": {"stemma": "https://github.com/alexcsaky/stemma#", "prov": "http://www.w3.org/ns/prov#"},
           "entity": {}, "agent": {}, "wasAttributedTo": {}, "wasDerivedFrom": {}}
    for m in ms:
        doc["entity"][_q(m["mention_id"])] = {
            "prov:label": m["span_text"][:300], "prov:generatedAtTime": m["ts"], "stemma:claim": m["claim_id"],
            "stemma:stance": m["stance"], "stemma:certainty": m["certainty"], "stemma:channel": m["channel"],
            "stemma:kind": m["kind"], "stemma:raw_ref": m["raw_ref"], "stemma:is_root": m.get("is_root", False)}
        doc["agent"].setdefault(_q("actor:" + m["actor"]), {"prov:label": m["actor"]})
        doc["wasAttributedTo"][_q("attr:" + m["mention_id"])] = {
            "prov:entity": _q(m["mention_id"]), "prov:agent": _q("actor:" + m["actor"])}
    for i, e in enumerate(es):
        ev = e.get("evidence")
        doc["wasDerivedFrom"][_q(f"d{i}")] = {
            "prov:generatedEntity": _q(e["child_mention"]), "prov:usedEntity": _q(e["parent_mention"]),
            "stemma:grade": e["grade"], "stemma:labels": " ".join(e["labels"]), "stemma:labeller": e["labeller"],
            "stemma:evidence": ev.get("text") if isinstance(ev, dict) else ev}
    doc["stemma:meta"] = {"dataset": meta.get("dataset"), "seed_id": meta.get("seed_id"), "created": meta.get("created")}
    return doc


def to_docent(rows: list[dict]) -> list[dict]:
    ms = {r["mention_id"]: r for r in rows if r["type"] == "mention"}
    inc = {r["child_mention"]: r for r in rows if r["type"] == "edge"}
    out = []
    for mid, m in ms.items():
        e = inc.get(mid)
        out.append({"transcript_id": m["event_id"], "metadata": {"stemma": {
            "claim_id": m["claim_id"], "mention_id": mid, "actor": m["actor"], "ts": m["ts"], "stance": m["stance"],
            "parent_event": ms[e["parent_mention"]]["event_id"] if e and e["parent_mention"] in ms else None,
            "edge_grade": e["grade"] if e else None, "mutation_labels": e["labels"] if e else [],
            "is_root": m.get("is_root", False)}}})
    return out


def export_cmd(args) -> int:
    ledgers = [Path(args.ledger)] if args.ledger else sorted((ROOT / "out" / "ledgers").glob("*.jsonl"))
    outdir = ROOT / "out" / "export"
    outdir.mkdir(parents=True, exist_ok=True)
    for led in ledgers:
        rows = read_jsonl(led)
        if str(next((r for r in rows if r["type"] == "meta"), {}).get("dataset", "")).startswith("operon"):
            continue  # private data never leaves local/
        p1 = outdir / f"{led.stem}.prov.json"
        p1.write_text(json.dumps(to_prov(rows), indent=1, ensure_ascii=False))
        p2 = outdir / f"{led.stem}.docent.jsonl"
        p2.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in to_docent(rows)) + "\n")
        print(f"{p1.relative_to(ROOT)}  {p2.relative_to(ROOT)}")
    return 0
