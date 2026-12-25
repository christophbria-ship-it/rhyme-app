"""Recorded proper names are retained for explicit names opt-in."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT/name).read_text())


def test_p410_exact_source_attested_names(engine):
    proof=read("docs/lexical-quality-sources-p410.json")
    entries=proof["entries"]
    assert len(entries)==19
    assert set(proof["name_attestations"])==set(entries)
    assert hashlib.sha256((ROOT/"data/cmudict.dict").read_bytes()).hexdigest()==proof["cmudict_sha256"]
    reviewed=read("data/reviewed-words.json")
    for word,e in entries.items():
        attestation=proof["name_attestations"][word]
        assert attestation["census"] or attestation["ssa"]
        if attestation["census"]:
            assert attestation["census"]["name"].lower()==word and attestation["census"]["count"]>=100
        if attestation["ssa"]:
            assert attestation["ssa"]["name"].lower()==word
        r=engine.info[word]
        assert r["conf"]=="dict" and r["pos"]==["n"] and not r["pos_inferred"]
        assert r["prons"]==[e["phones"],*e.get("alternate_phones",[])]
        assert word in engine.case_only
        assert reviewed[word]==e and e["names_only"]
    assert not any(reviewed.get(w,{}).get("names_only") for w in ("foley","serrano","romano","shaikh","tong","otto","cate","clarke","sharpe","broome","coombe","broun","hurtado","furtado","jake","hoon","hoose","choon","fest","moly"))


def test_p410_index_changes_only_reviewed_records():
    source=read("docs/lexical-quality-sources-p410.json")["entries"]
    proof=read("docs/pos-repair-index-p410.json")
    assert proof["words"]==251515 and proof["all_non_record_fields_exact"] and proof["only_pos_changes"]
    assert set(proof["records"])==set(source)
    for p in proof["records"].values():
        assert p["before"]["pos"]==[] and p["after"]["pos"]==["n"]
        assert {k:v for k,v in p["before"].items() if k!="pos"}=={k:v for k,v in p["after"].items() if k!="pos"}

def test_p410_actual_cohort_and_reversible_five_query_delta():
    source=read("docs/lexical-quality-sources-p410.json")["entries"]
    parity=read("docs/lexical-quality-parity-p410.json")
    assert parity["formats"]["primary"]==parity["formats"]["phone/"]
    assert parity["python_default_lines_exact"]==64
    cohort=parity["formats"]["primary"]
    assert (cohort["line_cases"],cohort["rhyme_cases"])==(128,64)
    assert set(cohort["removed_names"])==set(source)
    assert set(cohort["named_seen"])|set(cohort["named_not_in_capped_cohort"])==set(source)
    assert not set(cohort["named_seen"])&set(cohort["named_not_in_capped_cohort"])
    assert all(x["unchanged"]==115 for x in parity["data_assets"].values())
    audit=read("docs/lexical-quality-leads-p410.json")
    assert audit["before_excluding_known"]==audit["after_excluding_known"]==221
    assert set(audit["resolved"])==set(source)
    assert len(audit["newly_exposed"])==19
    assert all(x["identical"] for x in read("docs/name-oracles-unchanged-p410.json").values())
    review=read("docs/name-only-review-p410.json")
    assert review["changed_cohorts"]==2
    for delta in review["cases"].values():
        assert set(delta)=={"five|named:forget"}
        d=delta["five|named:forget"]
        assert (d["before"],d["after"],d["unrelated_order_positions_changed"])==(160,164,24)
        assert len(set(d["order"]))==160
        assert {x["five"][0] for x in d["added"]}=={"paulette","collette","fayette","odette"}
