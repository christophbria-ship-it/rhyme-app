"""Source-attested vernacular and ordinary words retain exact readings."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={"fest","hoon","moly","shaikh","jake","hoose","choon"}

def test_p408_ordinary_pos(engine):
    proof=json.loads((ROOT/"docs/lexical-quality-sources-p408.json").read_text())
    reviewed=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert set(proof["entries"])==EXPECTED
    for file,digest in proof["source_sha256"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest
    for word,entry in proof["entries"].items():
        assert reviewed[word]==entry
        r=engine.info[word]
        assert r["pos"]==sorted(entry["pos"]) and r["conf"]=="dict" and not r["pos_inferred"]
        assert r["prons"]==[entry["phones"]]
        assert word not in engine.case_only

def test_p408_only_exact_records_change():
    proof=json.loads((ROOT/"docs/pos-repair-index-p408.json").read_text())
    assert proof["words"]==251515 and proof["all_non_record_fields_exact"] and proof["only_pos_changes"]
    assert set(proof["records"])==EXPECTED
    for pair in proof["records"].values():
        assert pair["before"]["pos"]==[] and pair["after"]["pos"]
        assert {k:v for k,v in pair["before"].items() if k!="pos"}=={k:v for k,v in pair["after"].items() if k!="pos"}

def test_p408_exact_cohorts_and_eligible_inverse():
    def load(name):return json.loads((ROOT/"docs"/name).read_text())
    parity=load("lexical-quality-parity-p408.json")
    assert parity["formats"]["primary"]==parity["formats"]["phone/"]
    assert parity["python_default_lines_exact"]==64
    c=parity["formats"]["primary"]
    assert (c["line_cases"],c["rhyme_cases"])==(128,64)
    delta=c["verified_delta"]
    assert len(delta["metadata_changes"])==34
    assert len(delta["order_or_admission_changes"])==24
    assert sum(len(x["displaced_cutoff"]) for x in delta["order_or_admission_changes"])==5
    assert all(x["unchanged"]==115 for x in parity["data_assets"].values())
    assert all(x["identical"] for x in load("pos-oracle-unchanged-p408.json").values())
    v=load("eligibility-delta-p408.json")
    assert v["primary"]==v["phone/"]
    a=v["primary"]
    assert (a["count"],a["eligible"],a["inverseEligible"])==(251515,59031,59024)
    assert {x["word"] for x in a["changed"]}==EXPECTED

def test_p408_historical_ranking_delta_is_bounded_and_exact():
    proof=json.loads((ROOT/"docs/ranking-invariant-delta-p408.json").read_text())
    assert len(proof["reviewed_targets"])==25 and EXPECTED<=set(proof["reviewed_targets"])
    primary,phone=[proof["formats"][fmt] for fmt in ("primary","phone/")]
    assert primary["cases"]==phone["cases"]==41
    strip=lambda row:{k:v for k,v in row.items() if k not in ("old_digest","new_digest")}
    assert [strip(row) for row in primary["changed"]]==[strip(row) for row in phone["changed"]]
    out=primary
    assert out["cases"]==41
    changes={x["index"]:x for x in out["changed"]}
    assert changes.keys()=={26,30,33,38,40}
    assert changes[30]["non_target_order_positions_changed"]==1004
    assert all(x["non_target_order_positions_changed"]==0 for i,x in changes.items() if i!=30)
    assert all(not x["removed"] and x["after"]-x["before"]==len(x["added"]) for x in changes.values())
