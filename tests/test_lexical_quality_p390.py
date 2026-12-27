"""Keep the corrected plural source-backed and proper possessives derived."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT/name).read_text())


def test_p390_reviewed_readings_and_derived_confidence(engine):
    source=load("docs/lexical-quality-sources-p390.json")
    entries=source["entries"]
    reviewed=load("data/reviewed-words.json")
    assert len(entries)==8
    assert "shes\tderived\tSH IH0 Z" in (ROOT/"data/extra_words.tsv").read_text().splitlines()
    assert engine.info["she"]["prons"]==["SH IY1"] and engine.info["she"]["conf"]=="dict"
    assert engine.info["she's"]["prons"]==["SH IY1 Z"]
    for word,entry in entries.items():
        assert reviewed[word]==entry
        rec=engine.info[word]
        assert rec["prons"]==[entry["phones"]] and rec["pos"]==["n"]
        if entry.get("plural_of") or entry.get("possessive_of"):
            assert rec["conf"]=="derived"
        else:
            assert rec["conf"]=="dict"
        if entry.get("names_only"):
            assert word in engine.case_only
        else:
            assert word not in engine.case_only
    assert "nepal" in engine.case_only
    assert engine.info["nepal"]["prons"]==["N AH0 P AO1 L"]
    assert not any(x["word"]=="shes" for x in engine.line_help("I remember forgive","I still")["suggestions"]["near"])


def test_p390_exact_index_and_reproduced_browser_repair():
    index=load("docs/derived-repair-index-p390.json")
    assert index["words"]==251515 and index["pos_only"]==7 and index["reading_and_pos"]==1
    assert index["suffix_exact"] and index["all_non_shes_posting_ids_exact"]
    assert index["shes_memberships"]["before"]["perfect"]==["IH Z"]
    assert index["shes_memberships"]["after"]["perfect"]==["IY Z"]
    probe=load("docs/derived-repair-browser-p390.json")
    for scope,a in probe["before"].items():
        b=probe["after"][scope]
        assert len(a["rows"])==len(b["rows"])==48
        assert any(x["word"]=="shes" for x in a["line"]["near"])
        assert not any(x["word"]=="shes" for x in b["line"]["near"])
        for old,new in zip(a["rows"],b["rows"],strict=True):
            assert (old["q"],old["range"],old["names"])==(new["q"],new["range"],new["names"])
            if old["q"]!="shes":
                assert old["controls"]==new["controls"] and old["variants"]==new["variants"]
        cheese=next(r for r in b["rows"] if (r["q"],r["range"],r["names"])==("cheese",0,False))
        assert any(x[0]=="shes" and x[1]==100 for x in cheese["targets"])


def test_p390_exact_historical_oracle_chain():
    singing=load("docs/singing-oracle-delta-p390.json")["formats"]
    assert singing["primary"]==singing["phone"]
    for x in singing.values():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(12,67942,67943)
        assert len(x["changed"])==1
        d=x["changed"][0]
        assert d["index"]==97 and d["q"]=="read"
        assert not d["removed"] and not d["modified"] and len(d["added"])==1
        assert d["added"][0]["row"][:2]==["shes",86]
        assert d["added"][0]["row"][4]==["SH","IY1","Z"]
    accent=load("docs/accent-oracle-delta-p390.json")["formats"]
    for x in accent.values():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(24,14129,14129)
        assert not x["changed"]
    unchanged=load("docs/derived-oracle-unchanged-p390.json")
    assert all(v["cases"]==18 and v["identical"] for v in unchanged["echo"].values())
    assert all(v["cases"]==10 and v["identical"] for v in unchanged["five"].values())
