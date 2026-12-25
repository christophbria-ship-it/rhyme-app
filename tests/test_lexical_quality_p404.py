"""Known ordinary possessives must not disappear from grammatical filters."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={"trustees'","reports'","resorts'","report's","resort's","baseball's","cashier's","premier's"}

def test_p404_ordinary_possessives(engine):
    proof=json.loads((ROOT/"docs/lexical-quality-sources-p404.json").read_text())
    reviewed=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert set(proof["entries"])==EXPECTED
    for file,digest in proof["source_sha256"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest
    for word,entry in proof["entries"].items():
        assert reviewed[word]==entry
        r=engine.info[word]
        assert r["pos"]==["n"] and r["conf"]=="dict" and not r["pos_inferred"]
        assert r["prons"]==[entry["phones"],*entry.get("alternate_phones",[])]
        base,root=proof["base_nouns"][word]
        assert "n" in engine.info[root]["pos"] and "n" in engine.info[base]["pos"]
        if word.endswith("s'"):expected=set(engine.info[base]["prons"])
        else:expected={p+(" S" if p.split()[-1] in {"P","T","K","F","TH"} else " Z") for p in engine.info[base]["prons"]}
        assert set(r["prons"])<=expected
        assert word not in engine.case_only

def test_p404_only_exact_records_change():
    proof=json.loads((ROOT/"docs/pos-repair-index-p404.json").read_text())
    assert proof["words"]==251515 and proof["all_non_record_fields_exact"] and proof["only_pos_changes"]
    assert set(proof["records"])==EXPECTED
    for pair in proof["records"].values():
        assert pair["before"]["pos"]==[] and pair["after"]["pos"]==["n"]
        assert {k:v for k,v in pair["before"].items() if k!="pos"}=={k:v for k,v in pair["after"].items() if k!="pos"}


def test_p404_complete_cohort_and_historical_oracle_deltas():
    def load(name):return json.loads((ROOT/"docs"/name).read_text())
    parity=load("lexical-quality-parity-p404.json")
    assert parity["formats"]["primary"]==parity["formats"]["phone/"]
    assert parity["python_default_lines_exact"]==64
    cohort=parity["formats"]["primary"]
    assert (cohort["line_cases"],cohort["rhyme_cases"])==(128,64)
    changes=cohort["verified_delta"]["order_or_admission_changes"]
    assert len(changes)==12
    assert sum(len(c["displaced_cutoff"]) for c in changes)==8
    assert len(cohort["verified_delta"]["metadata_changes"])==32
    assert all(x["unchanged"]==116 for x in parity["data_assets"].values())
    for kind,count,old,new in (("accent",4,14133,14145),("singing",4,67959,67968)):
        formats=load(f"{kind}-oracle-delta-p404.json")["formats"]
        assert formats["primary"]==formats["phone"]
        a=formats["primary"]
        assert (len(a["changed"]),a["baseline_rows"],a["candidate_rows"])==(count,old,new)
        for d in a["changed"]:
            assert not d["removed"] and not d["modified"]
            assert all(e["row"][0] in EXPECTED for e in d["added"])
    assert all(x["identical"] for x in load("pos-oracle-unchanged-p404.json").values())
