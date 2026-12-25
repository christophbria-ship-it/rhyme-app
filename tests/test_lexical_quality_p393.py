"""Retain and distinguish the ordinary pal/pall verb homographs."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_p393_multiple_verb_bases_are_exact_and_derived(engine):
    proof = json.loads((ROOT / "docs/lexical-quality-sources-p393.json").read_text())
    reviewed = json.loads((ROOT / "data/reviewed-words.json").read_text())
    assert set(proof["entries"]) == {"palled", "palling"}
    for file, digest in proof["sources"]["local_source_sha256"].items():
        assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == digest
    for word, entry in proof["entries"].items():
        assert reviewed[word] == entry
        readings = []
        for base, phones in entry["multiple_verb_bases"].items():
            assert engine.info[base]["conf"] == "dict"
            assert "v" in engine.info[base]["pos"]
            assert engine.info[base]["prons"] == phones
            readings.extend(p + " " + entry["inflection_suffix"] for p in phones)
        record = engine.info[word]
        assert record["prons"] == readings == [entry["phones"], *entry["alternate_phones"]]
        assert readings[0] == entry["previous_phones"]
        assert record["conf"] == "derived" and record["pos"] == ["v"]


def test_p393_exact_non_target_index_and_historical_references():
    def load(name):
        return json.loads((ROOT / "docs" / name).read_text())
    index = load("derived-repair-index-p393.json")
    assert index["words"] == 251515
    assert index["suffix_exact"] and index["non_target_posting_ids_exact"]
    assert set(index["records"]) == {"palled", "palling"}
    for r in index["records"].values():
        assert r["before"]["prons"] == r["after"]["prons"][:1]
        assert len(r["after"]["prons"]) == 3
        assert r["before"]["freq"] == r["after"]["freq"]
    parity = load("lexical-quality-parity-p393.json")
    assert parity["formats"]["primary"] == parity["formats"]["phone/"]
    assert parity["formats"]["primary"]["line_cases"] == 128
    assert parity["formats"]["primary"]["rhyme_cases"] == 64
    assert parity["python_default_lines_exact"] == 64
    assert all(v["unchanged"] == 117 for v in parity["data_assets"].values())
    accent = load("accent-oracle-delta-p393.json")["formats"]
    assert accent["primary"] == accent["phone"]
    for fmt in accent.values():
        assert (fmt["cases"],fmt["baseline_rows"],fmt["candidate_rows"]) == (24,14125,14127)
        assert {x["index"] for x in fmt["changed"]} == {14,15}
        for d in fmt["changed"]:
            assert not d["removed"] and not d["modified"]
            assert len(d["added"]) == 1 and d["added"][0]["row"][0] == "palled"
    assert all(v["identical"] for v in load("derived-oracle-unchanged-p393.json").values())
