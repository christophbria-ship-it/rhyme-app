"""Exact recognition parity and documented performance tradeoffs."""
import json,math,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def read(name):return json.loads((ROOT/"docs"/name).read_text())

def test_p405_exact_full_ordered_results_and_eligibility():
    rows=read("eligibility-invariant-p405.json")
    assert len(rows)==12
    for i in (1,2,3):
        for fmt in ("primary","phone/"):
            a,b=[next(x for x in rows if x["pair"]==i and x["format"]==fmt and x["variant"]==v) for v in ("baseline","candidate")]
            assert len(a["data"])==len(b["data"])==41
            for x,y in zip(a["data"],b["data"],strict=True):
                assert {k:v for k,v in x.items() if k!="ms"}=={k:v for k,v in y.items() if k!="ms"}
            ea,eb=a["eligibility"],b["eligibility"]
            assert not ea["direct"] and eb["direct"]
            assert {k:v for k,v in ea.items() if k!="direct"}=={k:v for k,v in eb.items() if k!="direct"}
            assert ea["count"]==251515 and ea["eligible"]==59024
            assert all(x["status"]==200 for x in ea["api"])
            assert sum(x["ms"] for x in b["data"])<sum(x["ms"] for x in a["data"])
    def stats(fmt,variant):
        ms=sorted(t["ms"] for r in rows if r["format"]==fmt and r["variant"]==variant for t in r["data"])
        return statistics.median(ms),ms[math.ceil(.95*len(ms))-1]
    assert stats("primary","candidate")[1]<stats("primary","baseline")[1]
    assert stats("phone/","candidate")[1]>stats("phone/","baseline")[1]


def test_p405_source_review_leads_reconciled_and_profile_complete():
    p=read("lexical-quality-unclassified-p405.json")
    assert (p["baseline"],p["current_count"])==(244,228)
    assert len(p["excluded_existing"])==12 and len(p["resolved_source_review"])==16
    assert not p["new_unclassified"] and len(p["rows"])==228
    reviewed={**read("lexical-quality-sources-p400.json")["entries"],**read("lexical-quality-sources-p404.json")["entries"]}
    assert set(p["resolved_source_review"])<=reviewed.keys()
    assert not ({x["word"] for x in p["rows"]}&set(p["resolved_source_review"]))
    profile=read("current-lookup-profile-p405.json")["rows"]
    assert len(profile)==6 and all(len(r["samples"])==16 for r in profile)
    assert all(v["state"] in {"done","empty"} for r in profile for v in r["samples"])
    assert all(r["top_js_self_samples"][0]["function"]=="capturePosition" for r in profile if r["format"]=="phone/")
