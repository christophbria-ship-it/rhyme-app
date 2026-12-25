"""Guard an additive reviewed pronunciation and narrowly sourced lexical status."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/name).read_text())

def test_p377_source_review_and_exact_inventory(engine):
    s=load("docs/lexical-quality-sources-p377.json")
    local=load("data/reviewed-words.json")
    d=load("docs/lexical-quality-parity-p377.json")
    assert set(s["entries"])=={"spake","sark","hong","overbought","sci-fi"}
    assert local["farro"]==s["farro_after"]
    assert s["farro_after"]["phones"]==s["farro_before"]["phones"]=="F AA1 R OW0"
    assert engine.info["farro"]["prons"]==["F AA1 R OW0","F AE1 R OW0"]
    for word,entry in s["entries"].items():
        assert local[word]==entry
        assert engine.info[word]["prons"]==[entry["phones"]]
        assert engine.info[word]["pos"]==sorted(entry["pos"])
        assert engine.info[word]["conf"]=="dict"
    assert d["index"]["words"]==251515
    assert set(d["index"]["records"])==set(s["entries"])|{"farro"}
    assert d["leads"]=={"before":343,"after":338,"default_suggestions_before":3241,"default_suggestions_after":3241}
    assert all(x["unchanged"]==116 for x in d["index"]["data_assets"].values())
    assert d["formats"]["primary"]==d["formats"]["phone/"]
    assert len(d["formats"]["primary"]["line_deltas"])==12
    assert len(d["formats"]["primary"]["rhyme_deltas"])==6

def test_p377_exact_historical_inverse_ledgers():
    a=load("docs/accent-oracle-delta-p377.json")["formats"]
    prior=load("docs/accent-oracle-delta-p374.json")["formats"]
    assert a["primary"]==a["phone/"]
    for f,x in a.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(24,14127,14131)
        assert {d["index"] for d in x["changed"]}=={4,5}
        for d in x["changed"]:
            prev=next(p for p in prior[f]["changed"] if p["index"]==d["index"])
            assert d["old_js"]==prev["new_js"] and d["before"]==prev["after"]
            assert not d["removed"] and not d["modified"]
            assert {e["row"][0] for e in d["added"]}=={"overbought","sark"}
            assert d["after"]==d["before"]+2
    s=load("docs/singing-oracle-delta-p377.json")["formats"]
    assert s["primary"]==s["phone"]
    base=load("docs/singing-oracle-delta-p374.json")["formats"]
    for f,x in s.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(12,67938,67943)
        assert {d["index"] for d in x["changed"]}=={2,88,93,100}
        for d in x["changed"]:
            assert not d["removed"] and not d["modified"]
            assert {e["row"][0] for e in d["added"]}==({"overbought","sark"} if d["index"]==88 else {"sci-fi"})
            assert d["after"]==d["before"]+len(d["added"])
            if d["index"]==88:
                prev=next(p for p in base[f]["changed"] if p["index"]==88)
                assert d["old_digest"]==prev["new_digest"] and d["before"]==prev["after"]
