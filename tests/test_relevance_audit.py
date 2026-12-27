from pathlib import Path
import json
import pytest

from tools.audit_result_relevance import grade, summarize, load_cmu

ROOT = Path(__file__).resolve().parents[1]


def test_reference_reads_multiple_stressed_forms(tmp_path):
    p = tmp_path/"dict"
    p.write_text(";;; header\nread R IY1 D\nread(2) R EH1 D\nsaid S EH1 D\nempty AH0\n")
    d = load_cmu(p)
    assert d["read"] == {("IY","D"), ("EH","D")}
    assert d["read"] & d["said"] == {("EH","D")}
    assert "empty" not in d


def test_relevance_grading_keeps_adverse_and_unjudged_results():
    case = {"query":"read", "range":0, "good":["bed","seed","said"], "bad":["road"]}
    rows = [{"word":w} for w in ["road","seed","unlisted","bed"]]
    reference = {"read":{("IY","D"),("EH","D")}, "road":{("OW","D")},
                 "seed":{("IY","D")}, "bed":{("EH","D")}}
    r = grade(case, rows, reference)
    assert r["positive_ranks"] == {"bed":4,"seed":2,"said":None}
    assert r["negative_ranks"] == {"road":1}
    assert r["reciprocal_rank"] == .5 and r["judged_top_10"] == 3
    assert r["reference_strict_top_10"] == {"matching":["seed","bed"],"divergent":["road"],"unjudged":["unlisted"]}
    s = summarize([r])
    assert s["labeled_positives_found"] == 2 and s["labeled_positives_total"] == 3
    assert s["labeled_negative_hits_at_10"] == 1 and s["actual_top_10_slots"] == 4
    assert s["strict_reference_top_10"] == {"matching":2,"divergent":1,"unjudged":1}


def test_empty_and_duplicate_results_are_not_counted_as_success():
    assert summarize([])["mean_reciprocal_rank"] is None
    c = {"query":"a","range":45,"good":["b"],"bad":["c"]}
    r = grade(c, [], {})
    assert summarize([r])["empty_queries"] == ["a"]
    assert r["reciprocal_rank"] == 0 and r["positive_ranks"] == {"b":None}
    with pytest.raises(ValueError, match="Duplicate"):
        grade(c, [{"word":"b"},{"word":"b"}], {})


def test_frozen_labels_are_disjoint_and_strict_positives_reference_checked():
    cases = json.loads((ROOT/"docs/relevance-audit-cases.json").read_text())["cases"]
    d = load_cmu(ROOT/"data/cmudict.dict")
    assert len(cases) == len({c["query"] for c in cases}) == 24
    for c in cases:
        assert c["good"] and not set(c["good"]) & set(c["bad"])
        if c["range"] == 0:
            for word in c["good"]:
                assert d[c["query"]] & d[word], (c["query"],word)
            for word in c["bad"]:
                assert not d[c["query"]] & d.get(word,set()), (c["query"],word)
