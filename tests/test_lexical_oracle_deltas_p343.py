"""The P339 ranking correction must not replace existing strict reference evidence."""
import json
from collections import Counter
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_exact_reversible_lexical_oracle_delta_inventory():
    d=json.loads((DOCS/"lexical-ranking-oracle-deltas-p343.json").read_text())
    assert d["total"]==len(d["cases"])==52
    assert d["rows"]==sum(x["count"] for x in d["cases"].values())==19898
    changed={k:v for k,v in d["cases"].items() if not v.get("unchanged")}
    assert len(changed)==d["changed_cases"]==28
    assert Counter(k.split("|")[0] for k in changed)=={"echo":6,"accent":20,"five":2}
    assert {k for k in changed if k.startswith("five|")}=={"five|strict:forget","five|named:forget"}
    contributions=Counter()
    for row in changed.values():
        assert sorted(row["order"])==list(range(row["count"]))
        assert len({r[0] for r in row["scores"]})==len(row["scores"])
        for i,j,word,prior,current,delta in row["scores"]:
            assert row["order"][i]==j and word and delta in (-10,6)
            assert abs(current-prior-delta)<1e-8
            contributions[delta]+=1
        for k in ("old_py","new_py","old_js","new_js","old_five_js","new_five_js"):
            assert len(row[k])==64
        assert row["old_py"]!=row["new_py"]
    assert contributions=={-10:74,6:137}
    assert sum(contributions.values())==d["changed_scores"]==211
