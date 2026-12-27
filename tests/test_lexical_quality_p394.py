"""Verify direct source-backed corrections exposed by exact-match review."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_p394_direct_source_readings(engine):
    proof = json.loads((ROOT / "docs/lexical-quality-sources-p394.json").read_text())
    reviewed = json.loads((ROOT / "data/reviewed-words.json").read_text())
    assert set(proof["entries"]) == {"baled", "paling", "unrivalled", "doll", "dolled", "dolling"}
    for file, digest in proof["sources"]["source_sha256"].items():
        assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == digest
    for word, entry in proof["entries"].items():
        assert reviewed[word] == entry
        record = engine.info[word]
        assert record["prons"] == [entry["phones"]]
        assert set(entry["pos"]) <= set(record["pos"])
        assert record["conf"] == ("dict" if word in {"doll", "dolled"} else "derived")
    assert engine.info["unrivaled"]["prons"] == engine.info["unrivalled"]["prons"]
    assert engine.info["bale"]["prons"] == ["B EY1 L"]
    assert engine.info["pale"]["prons"] == ["P EY1 L"]


def test_p394_index_and_complete_historical_evidence():
    def load(name):
        return json.loads((ROOT / "docs" / name).read_text())
    source = load("lexical-quality-sources-p394.json")
    index = load("derived-repair-index-p394.json")
    assert index["words"] == 251515
    assert index["suffix_exact"] and index["non_target_posting_ids_exact"]
    assert set(index["records"]) == set(source["entries"])
    for w, r in index["records"].items():
        assert r["after"]["prons"] == [source["entries"][w]["phones"]]
        assert r["before"]["freq"] == r["after"]["freq"]
    assert index["records"]["unrivalled"]["before"]["conf"] == "g2p"
    assert index["records"]["unrivalled"]["after"]["conf"] == "derived"
    parity = load("lexical-quality-parity-p394.json")
    assert parity["formats"]["primary"] == parity["formats"]["phone/"]
    assert parity["formats"]["primary"]["line_cases"] == 128
    assert parity["formats"]["primary"]["rhyme_cases"] == 64
    assert parity["python_default_lines_exact"] == 64
    assert all(v["unchanged"] == 115 for v in parity["data_assets"].values())
    for kind, count, before, after in (("accent",4,14127,14127),("singing",4,67947,67952)):
        formats = load(f"{kind}-oracle-delta-p394.json")["formats"]
        assert formats["primary"] == formats["phone"]
        r = formats["primary"]
        assert (len(r["changed"]),r["baseline_rows"],r["candidate_rows"]) == (count,before,after)
        for delta in r["changed"]:
            assert not delta["modified"]
            assert all(x["row"][0] in source["entries"] for x in delta["added"]+delta["removed"])
            if kind=="singing":assert not delta["removed"]
            elif delta["index"]<10:assert [e["row"][0] for e in delta["added"]]==["dolled"] and not delta["removed"]
            else:assert [e["row"][0] for e in delta["removed"]]==["baled"] and not delta["added"]
    assert all(v["identical"] for v in load("derived-oracle-unchanged-p394.json").values())
