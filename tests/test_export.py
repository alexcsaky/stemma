from pathlib import Path

from stemma.export import to_docent, to_prov
from stemma.schema import read_jsonl

FIX = Path(__file__).parent / "fixtures" / "sample_ledger.jsonl"


def test_prov_and_docent():
    rows = read_jsonl(FIX)
    doc = to_prov(rows)
    n_m = sum(r["type"] == "mention" for r in rows)
    n_e = sum(r["type"] == "edge" for r in rows)
    assert len(doc["entity"]) == n_m and len(doc["wasDerivedFrom"]) == n_e
    assert all(v["prov:usedEntity"] in doc["entity"] for v in doc["wasDerivedFrom"].values())
    d = to_docent(rows)
    assert len(d) == n_m and all("stemma" in r["metadata"] for r in d)
