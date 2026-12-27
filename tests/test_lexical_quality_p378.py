"""Guard source-attested names, preserved readings, and reversible historical results."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/n).read_text())
def test_p378_names_and_inventory(engine):
    s=load("docs/lexical-quality-sources-p378.json"); entries=s["entries"]
    assert len(entries)==27 and len(s["personal_name_attestation"])==20
    assert all(v["published_count"]>=5 for v in s["personal_name_attestation"].values())
    local=load("data/reviewed-words.json")
    for w,e in entries.items():
        assert local[w]==e and e["names_only"] and e["pos"]==["n"]
        assert engine.info[w]["prons"]==[e["phones"],*e.get("alternate_phones",[])]
        assert engine.info[w]["conf"]=="dict" and engine.info[w]["pos"]==["n"]
    resolved=load("docs/lexical-quality-sources-p379.json")["entries"]
    assert set(resolved)==set(s["held"]["derived_possessives"]["words"])
    for w,e in resolved.items():
        assert local[w]==e and e["possessive_of"]+"'s"==w
        assert engine.info[w]["conf"]=="derived"
    d=load("docs/lexical-quality-parity-p378.json")
    assert d["index"]["words"]==251515 and d["index"]["pos_only_changes"]==27 and d["index"]["exact_posting_maps"]
    assert all(v["unchanged"]==115 for v in d["index"]["data_assets"].values())
    assert d["formats"]["primary"]==d["formats"]["phone/"]
    f=d["formats"]["primary"]
    assert set(f["removed_names"])==set(entries)
    assert sum(f["removed_names"].values())==33
    assert len(f["line_deltas"])==36 and len(f["rhyme_deltas"])==10
    assert not f["fallback"]
    assert (d["leads"]["before"],d["leads"]["after"])==(338,327)
    assert len(d["leads"]["new_unclassified"])==16
    assert (d["leads"]["default_suggestions_before"],d["leads"]["default_suggestions_after"])==(3241,3224)

def test_p378_exact_historical_inverse():
    a=load("docs/accent-oracle-delta-p378.json")["formats"]; prior=load("docs/accent-oracle-delta-p377.json")["formats"]
    assert a["primary"]==a["phone/"]
    for f,x in a.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(24,14131,14129)
        assert {d["index"] for d in x["changed"]}=={4,5}
        for d in x["changed"]:
            old=next(p for p in prior[f]["changed"] if p["index"]==d["index"])
            assert d["old_js"]==old["new_js"] and d["before"]==old["after"]
            assert not d["added"] and not d["modified"] and len(d["removed"])==1 and d["removed"][0]["row"][0]=="little-rock"
            assert d["after"]==d["before"]-1
    s=load("docs/singing-oracle-delta-p378.json")["formats"];prior=load("docs/singing-oracle-delta-p377.json")["formats"]
    assert s["primary"]==s["phone"]
    for f,x in s.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(12,67943,67942)
        assert len(x["changed"])==1
        d=x["changed"][0];old=next(p for p in prior[f]["changed"] if p["index"]==88)
        assert d["index"]==88 and d["old_digest"]==old["new_digest"] and d["before"]==old["after"]
        assert not d["added"] and not d["modified"] and len(d["removed"])==1 and d["removed"][0]["row"][0]=="little-rock"
        assert d["after"]==d["before"]-1
