"""Guard the exact provenance of source-reviewed past forms and culinary vocabulary."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/n).read_text())

def test_p374_lexical_provenance_and_actual_results(engine):
    source=load("docs/lexical-quality-sources-p374.json")["entries"]
    assert set(source)=={"overclock","overclocked","uninstall","uninstalled","suss","sussed","farro"}
    local=load("data/reviewed-words.json")
    for w,v in source.items():
        assert local[w]==(load("docs/lexical-quality-sources-p377.json")["farro_after"] if w=="farro" else v) and not v.get("names_only")
        x=engine.info[w]
        assert x["conf"]==("derived" if v.get("past_of") else "dict")
        assert x["prons"]==[v["phones"], *local[w].get("alternate_phones",[])] and x["pos"]==sorted(v["pos"])
        if v.get("past_of"):
            base=source[v["past_of"]]["phones"].split()
            suffix={"K":"T","L":"D","S":"T"}[base[-1]]
            assert v["phones"].split()==base+[suffix]
    assert engine.info["nithered"]["conf"]=="derived"
    assert engine.info["nithered"]["prons"]==["N IH1 DH AH0 D"]
    d=load("docs/lexical-quality-parity-p374.json")
    assert d["index"]["words"]==251515 and d["index"]["pos_only_changes"]==7
    assert d["index"]["exact_all_posting_maps"]
    assert all(x["unchanged"]==115 for x in d["index"]["data_assets"].values())
    assert d["leads"]=={"before":348,"after":343,"default_suggestions_before":3241,"default_suggestions_after":3241}
    assert d["formats"]["primary"]==d["formats"]["phone/"]
    for f in d["formats"].values():
        assert (f["line_cases"],f["rhyme_cases"])==(128,64)
        assert len(f["line_deltas"])==5 and len(f["rhyme_deltas"])==2
        assert {r["row"][0] for d in f["rhyme_deltas"] for r in d["added"]}=={"sussed"}

def test_p374_exact_historical_inverse_ledgers():
    a=load("docs/accent-oracle-delta-p374.json")["formats"]
    prior=load("docs/accent-oracle-delta-p371.json")["formats"]
    assert a["primary"]==a["phone/"]
    for f,x in a.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(24,14115,14127)
        assert {v["index"] for v in x["changed"]}=={2,3,4,5}
        for d in x["changed"]:
            previous=next(e for e in prior[f]["changed"] if e["index"]==d["index"])
            assert d["old_js"]==previous["new_js"] and d["before"]==previous["after"]
            assert d["after"]==d["before"]+len(d["added"])
            assert {r["row"][0] for r in d["added"]}==({"suss","sussed"} if d["index"]<4 else {"overclock","overclocked","uninstall","uninstalled"})
    s=load("docs/singing-oracle-delta-p374.json")["formats"]
    prior=load("docs/singing-oracle-delta-p371.json")["formats"]
    assert s["primary"]==s["phone"]
    for f,x in s.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(12,67931,67938)
        assert {v["index"] for v in x["changed"]}=={85,88}
        for d in x["changed"]:
            previous=next(e for e in prior[f]["changed"] if e["index"]==d["index"])
            assert d["old_digest"]==previous["new_digest"] and d["before"]==previous["after"]
            assert not d["removed"] and not d["modified"]
            assert d["after"]==d["before"]+len(d["added"])
            assert {r["row"][0] for r in d["added"]}==({"suss","sussed"} if d["index"]==85 else {"farro","overclock","overclocked","uninstall","uninstalled"})
