"""Positive name attestations preserve the existing pronunciation and optional discovery."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text())


def test_p425_names_are_source_attested_and_existing_readings_preserved(engine):
    source = read("docs/lexical-quality-sources-p425.json")
    entries = source["entries"]
    assert len(entries) == 9
    assert set(entries) == set(source["official_attestations"])
    assert hashlib.sha256((ROOT / "data/cmudict.dict").read_bytes()).hexdigest() == source["source_sha256"]["cmudict"]
    reviewed = read("data/reviewed-words.json")
    for word, entry in entries.items():
        records = source["official_attestations"][word]
        assert records and ("ssa" in records or records["census"]["row"][0].lower() == word)
        record = engine.info[word]
        assert reviewed[word] == entry and entry["names_only"] and word in engine.case_only
        assert record["conf"] == "dict" and record["pos"] == ["n"] and not record["pos_inferred"]
        assert record["prons"] == [entry["phones"]]
    for held in ("accel", "lago", "sato", "urbano", "renamo"):
        assert not reviewed.get(held, {}).get("names_only")


def test_p425_exact_index_and_historical_inverse():
    source = read("docs/lexical-quality-sources-p425.json")["entries"]
    index = read("docs/pos-repair-index-p425.json")
    assert index["words"] == 251515 and index["all_non_record_fields_exact"]
    assert set(index["records"]) == set(source)
    for pair in index["records"].values():
        before, after = pair["before"], pair["after"]
        assert before["pos"] == [] and after["pos"] == ["n"]
        assert {k:v for k,v in before.items() if k!="pos"} == {k:v for k,v in after.items() if k!="pos"}
    delta = read("docs/name-only-review-p425.json")
    assert delta["cases"]["primary"] == delta["cases"]["phone/"]
    assert set(delta["cases"]["primary"]) == {"five|named:forget"}
    row = delta["cases"]["primary"]["five|named:forget"]
    assert row["before"] == 167 and row["after"] == 170
    assert len(row["order"]) == len(set(row["order"])) == 167
    assert {r["five"][0] for r in row["added"]} == {"arlette","follette","lisette"}
