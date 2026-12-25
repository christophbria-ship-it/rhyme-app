"""Proper possessives must be attested base-derived words, not promoted readings."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(n):return json.loads((ROOT/n).read_text())

def test_p379_reviewed_geographic_possessives(engine):
    s=load("docs/lexical-quality-sources-p379.json")
    local=load("data/reviewed-words.json")
    assert set(s["entries"])=={"mumbai's","dubai's","madrid's"}
    case_only=set((ROOT/"data/wordnet/case_only.txt").read_text().splitlines())
    for w,e in s["entries"].items():
        base=e["possessive_of"]
        assert w==base+"'s" and base in case_only
        assert local[w]==e and e["names_only"]
        assert engine.info[base]["conf"]=="dict"
        assert engine.info[base]["prons"]==[s["base_phones"][base]]
        assert engine.info[w]["conf"]=="derived"
        assert engine.info[w]["prons"]==[s["base_phones"][base]+" Z"]==[e["phones"]]
        assert engine.info[w]["pos"]==["n"]
    d=load("docs/lexical-quality-parity-p379.json")
    assert d["index"]["words"]==251515 and d["index"]["pos_only_changes"]==3 and d["index"]["exact_posting_maps"]
    f=d["formats"]["primary"]
    assert f==d["formats"]["phone/"]
    assert set(f["removed_names"])==set(s["entries"]) and sum(f["removed_names"].values())==5
    assert len(f["line_deltas"])==6 and not f["rhyme_deltas"] and not f["fallback"]
    assert (d["leads"]["before"],d["leads"]["after"])==(327,324)
    assert not d["leads"]["new_unclassified"]
    assert (d["leads"]["default_suggestions_before"],d["leads"]["default_suggestions_after"])==(3224,3219)

def test_p379_historical_counts_unchanged():
    a=load("docs/accent-oracle-delta-p379.json")["formats"]
    s=load("docs/singing-oracle-delta-p379.json")["formats"]
    assert a["primary"]==a["phone/"] and s["primary"]==s["phone"]
    for d in a.values():assert (d["cases"],d["baseline_rows"],d["candidate_rows"])==(24,14129,14129) and not d["changed"]
    for d in s.values():assert (d["cases"],d["baseline_rows"],d["candidate_rows"])==(12,67942,67942) and not d["changed"]

def test_p379_broad_strict_optin_evidence_and_controls():
    d=load("docs/derived-name-optin-p379.json")
    for mode in ("baseline","candidate"):
        assert d[mode]["primary"]==d[mode]["phone/"]
        assert len(d[mode]["primary"])==20
    for a,b in zip(d["baseline"]["primary"],d["candidate"]["primary"],strict=True):
        assert (a["q"],a["range"],a["names"])==(b["q"],b["range"],b["names"])
        assert a["controls"]==b["controls"]
        assert not a["targets"]
        if not b["names"]:assert not b["targets"]
    eye=next(c for c in d["candidate"]["primary"] if (c["q"],c["range"],c["names"])==("eyes",0,True))
    kids=next(c for c in d["candidate"]["primary"] if (c["q"],c["range"],c["names"])==("kids",0,True))
    assert {(e["row"][0],e["row"][1],e["row"][7]) for e in eye["targets"]}=={("dubai's",100,"derived"),("mumbai's",100,"derived")}
    assert [(e["row"][0],e["row"][1],e["row"][7]) for e in kids["targets"]]==[("madrid's",100,"derived")]
