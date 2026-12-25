"""Preserve exact existing pronunciations while making ordinary words filterable."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERIES = {
    "admin": "maddening", "admins": "wins", "reperfusion": "fusion",
    "reconnect": "connect", "reconnects": "connects", "whereby": "buy",
    "drive-by": "buy", "criss-cross": "cross", "bake-offs": "coughs",
    "get-well": "well",
}

def test_p400_documented_pos_preserves_pronunciations(engine):
    proof = json.loads((ROOT/"docs/lexical-quality-sources-p400.json").read_text())
    reviewed = json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert set(proof["entries"]) == set(QUERIES)
    for file, expected in proof["source_sha256"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest() == expected
    for word, entry in proof["entries"].items():
        assert reviewed[word] == entry
        record = engine.info[word]
        assert record["prons"] == [entry["phones"], *entry.get("alternate_phones", [])]
        assert record["conf"] == "dict"
        assert record["pos"] == sorted(entry["pos"])
        assert not record["pos_inferred"]

def test_p400_exact_index_metadata_only():
    evidence = json.loads((ROOT/"docs/pos-repair-index-p400.json").read_text())
    assert evidence["words"] == 251515
    assert evidence["all_non_record_fields_exact"] and evidence["only_pos_changes"]
    assert set(evidence["records"]) == set(QUERIES)
    for pair in evidence["records"].values():
        assert not pair["before"]["pos"]
        assert pair["after"]["pos"]
        assert {k:v for k,v in pair["before"].items() if k!="pos"} == {k:v for k,v in pair["after"].items() if k!="pos"}


def test_p400_complete_cohort_and_historical_parity():
    def load(name):return json.loads((ROOT/"docs"/name).read_text())
    parity=load("lexical-quality-parity-p400.json")
    assert parity["formats"]["primary"]==parity["formats"]["phone/"]
    assert parity["python_default_lines_exact"]==64
    cohort=parity["formats"]["primary"]
    assert (cohort["line_cases"],cohort["rhyme_cases"])==(128,64)
    changes=cohort["verified_delta"]["order_or_admission_changes"]
    assert len(changes)==22
    assert sum(len(c["displaced_cutoff"]) for c in changes)==7
    assert len(cohort["verified_delta"]["metadata_changes"])==34
    assert all(x["unchanged"]==115 for x in parity["data_assets"].values())
    expected={"accent":(4,14127,14133),"singing":(6,67952,67959)}
    for kind,(count,old,new) in expected.items():
        formats=load(f"{kind}-oracle-delta-p400.json")["formats"]
        assert formats["primary"]==formats["phone"]
        a=formats["primary"]
        assert (len(a["changed"]),a["baseline_rows"],a["candidate_rows"])==(count,old,new)
        for d in a["changed"]:
            assert not d["removed"] and not d["modified"]
            assert all(e["row"][0] in QUERIES for e in d["added"])
    assert all(x["identical"] for x in load("pos-oracle-unchanged-p400.json").values())
