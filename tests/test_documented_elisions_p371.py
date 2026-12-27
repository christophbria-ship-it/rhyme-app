"""Exact source/evidence gates for the finite leading-elision review."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FORMS={"'cause","'cos","'tis","'course"}

def read(name):return json.loads((ROOT/name).read_text())

def test_documented_elision_source_and_full_result_evidence():
    d=read("docs/documented-leading-elisions-p371.json")
    assert set(d["sources"])==FORMS
    local={**read("data/informal-words.json"),**read("data/reviewed-words.json")}
    assert all(local[w]==v and v["source"] and v["url"] and not v.get("names_only") for w,v in d["sources"].items())
    p,q=d["formats"]["primary"],d["formats"]["phone"]
    for x in (p,q):
        assert x["cases"]==55 and x["name_enabled_cases"]==25
        assert x["after"]-x["before"]==sum(x["additions"].values())
        assert set(x["additions"])==FORMS
        assert x["unchanged"]+len(x["changing_cases"])==55
        assert x["ranking"]["cases"]==len(x["changing_cases"])
        for c in x["changing_cases"]:
            assert not c["case"]["options"].get("names")
            assert c["after"]==c["before"]+len(c["added"])
            assert all(a["row"]["word"] in FORMS for a in c["added"])
    for field in ("cases","before","after","unchanged","name_enabled_cases","additions","ranking"):
        assert p[field]==q[field]

def test_documented_elision_exact_historical_evidence():
    accent=read("docs/accent-oracle-delta-p371.json")["formats"]
    assert accent["primary"]==accent["phone/"]
    for r in accent.values():
        assert (r["cases"],r["baseline_rows"],r["candidate_rows"])==(24,14107,14115)
        assert {x["index"] for x in r["changed"]}=={0,1,2,3,4,5}
        for x in r["changed"]:
            assert x["after"]==x["before"]+len(x["added"])
            assert {a["row"][0] for a in x["added"]}==({"'tis"} if x["index"]<2 else {"'cause"} if x["index"]<4 else {"'cos","'course"})
    singing=read("docs/singing-oracle-delta-p371.json")["formats"]
    assert singing["primary"]==singing["phone"]
    prior=read("docs/singing-oracle-delta-p370.json")["formats"]
    original={r["index"]:r for r in read("docs/singing-prefilter-cases-p363.json")}
    for name,r in singing.items():
        assert (r["cases"],r["baseline_rows"],r["candidate_rows"])==(12,67926,67931)
        assert {x["index"] for x in r["changed"]}=={25,84,85,88}
        for x in r["changed"]:
            i=x["index"];previous=next((p for p in prior[name]["changed"] if p["index"]==i),None)
            assert x["old_digest"]==(previous["new_digest"] if previous else original[i]["digest"])
            assert x["after"]==x["before"]+len(x["added"])
            assert not x["removed"] and not x["modified"]
            assert {a["row"][0] for a in x["added"]}=={25:{"'tis"},84:{"'tis"},85:{"'cause"},88:{"'cos","'course"}}[i]
