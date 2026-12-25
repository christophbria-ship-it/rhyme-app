"""Guard the source-reviewed spelling audit, including independently reproduced ranking."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_expression_self_equivalence_evidence_p368():
    d=json.loads((ROOT/"docs/expression-self-equivalence-p368.json").read_text())
    assert d["data_assets_unchanged_each"]==121
    assert set(d["source_review"])=={"question mark","gift horse"}
    assert d["preserved_personal_lyric_cases"]==[60,61]
    assert d["cross_format_public_row_parity"]["baseline_rows"]==71039
    assert d["cross_format_public_row_parity"]["candidate_rows"]==71020
    for f,x in d["formats"].items():
        assert (x["cases"],x["exact_cases"],x["baseline_rows"],x["candidate_rows"])==(62,43,71039,71020)
        assert len(x["changed"])==19
        assert x["rank_recomputed"]["cases"]==19
        assert x["rank_recomputed"]["rediversified_cases"]==11
        before=d["manifests"]["baseline"][f];after=d["manifests"]["candidate"][f]
        assert len(before)==len(after)==62
        changed={r["index"]:r for r in x["changed"]}
        for i,(a,b) in enumerate(zip(before,after,strict=True)):
            assert a["case"]==b["case"]
            if i in changed:
                c=changed[i];assert c["before"]==a["rows"]==b["rows"]+1 and c["after"]==b["rows"]
                assert (c["old_digest"],c["new_digest"])==(a["digest"],b["digest"])
                assert c["removed"][0]["row"]["word"] in {"question-mark","gift horse"}
                assert c["relative_order_preserved"]==(i not in x["rank_recomputed"]["indices"])
            else:
                assert a==b
        assert set(changed).isdisjoint({60,61})
