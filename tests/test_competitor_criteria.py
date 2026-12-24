import pytest

from tools.audit_competitor_criteria import PROBES, PRODUCTS, evaluate, aggregate, ResultLinks, load_reviewed_observations


def test_uniform_whole_word_membership_and_casefold():
    row=evaluate("cat",["Bat","HAT","gnats","combat"],["Bat"],"source","exact","distinct")
    assert row["listed"]=={"bat":True,"hat":True,"gnat":False}
    assert row["native_exact"]=={"bat":True,"hat":False,"gnat":False}
    assert row["rows"]==4 and row["exact_rows"]==1


def test_unavailable_differs_from_zero_and_mixed_exact_unknown():
    rows=[evaluate(q,None,None,"source","blocked","unmeasured") for q in PROBES]
    assert aggregate(rows,"listed")=={"found":0,"missed":0,"unmeasured":18,"possible":18}
    mixed=evaluate("cat",["bat","hat"],None,"source","mixed","distinct")
    assert mixed["listed"]["gnat"] is False and mixed["native_exact"]["gnat"] is None
    empty=evaluate("cat",[],[],"source","exact","distinct")
    assert empty["native_exact"]["bat"] is False
    with pytest.raises(ValueError):
        evaluate("cat",["hat"],["bat"],"source","invalid","distinct")


def test_result_parsers_exclude_navigation_and_prose():
    content='<p>hat</p><a href="/index">gnat</a><a class="btn c" href="bat.html">BAT</a><a href="/rhymes-with/hat">Hat</a>'
    r=ResultLinks("Rhymer");r.feed(content);assert r.words==["bat"]
    r=ResultLinks("RapPad");r.feed(content);assert r.words==["hat"]


def test_cached_and_unavailable_rows_use_same_denominator():
    obs=load_reviewed_observations()
    assert set(obs)<set(PRODUCTS)
    for name,rows in obs.items():
        assert aggregate(rows,"listed")["possible"]==18
        if name=="RhymeZone":
            assert aggregate(rows,"listed")["found"]==18
            assert all(r["rows"] is None and r["reported_rows"]>0 and r["direct_http"]==403 for r in rows)
        else:
            assert aggregate(rows,"listed")["unmeasured"]==18
