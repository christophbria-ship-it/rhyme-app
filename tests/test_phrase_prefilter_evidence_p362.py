"""Preserve paired candidate-work and end-to-end performance evidence."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_phrase_prefilter_evidence_p362():
    d=json.loads((DOCS/"phrase-prefilter-parity-p362.json").read_text())
    assert d["primary_generated_files_unchanged"] and d["data_assets_unchanged"]=={"primary":121,"phone":121}
    assert d["total_cases"]==d["exact_cases"]==159 and d["rows_each"]==49662
    assert d["prior_sha256"]==d["candidate_sha256"]
    assert len(d["cases"])==159
    pools=json.loads((DOCS/"phrase-prefilter-pools-p362.json").read_text())
    a,b=pools["baseline"],pools["candidate"]
    assert len(a)==len(b)==15
    assert [r["digest"] for r in a]==[r["digest"] for r in b]
    assert sum(v["phrases"] for q in a for v in q["counts"])==23353
    assert sum(v["phrases"] for q in b for v in q["counts"])==2721
    warm=json.loads((DOCS/"phrase-prefilter-warm-p362.json").read_text())
    assert warm["order"]==[["baseline","candidate"],["candidate","baseline"],["baseline","candidate"]]
    assert len(warm["rows"])==6
    old=warm["combined"]["baseline"]["phone/"]["typical_nonempty"]
    new=warm["combined"]["candidate"]["phone/"]["typical_nonempty"]
    assert old["count"]==new["count"]==36
    assert (old["median_ms"],new["median_ms"])==(160.0,98.35)
    assert (old["p95_ms"],new["p95_ms"])==(276.7,158.3)
    assert (old["frame_proxy_p95_ms"],new["frame_proxy_p95_ms"])==(296.8,200.5)
    assert (old["over_100_ms"],new["over_100_ms"])==(35,17)
    # Retain the adverse pair and do not claim the 100ms gate passed.
    pairs={}
    for r in warm["rows"]:
        pairs.setdefault(r["pair"],{})[r["variant"]]=next(s["summary"]["typical_nonempty"] for s in r["combined"] if s["format"]=="phone/")
    assert all(p["candidate"]["median_ms"]<p["baseline"]["median_ms"] for p in pairs.values())
    assert pairs[1]["candidate"]["p95_ms"]>pairs[1]["baseline"]["p95_ms"]
    assert new["p95_ms"]>100 and new["over_100_ms"]>0
