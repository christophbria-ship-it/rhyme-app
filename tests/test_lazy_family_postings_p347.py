"""Rejected candidate: no production startup gate change."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_actual_deferred_family_experiment_retains_adverse_measurements():
    d=json.loads((DOCS/"lazy-family-postings-p347.json").read_text())
    assert d["decision"].startswith("rejected")
    assert d["fingerprint"]["baseline"]==d["fingerprint"]["candidate"]
    assert d["fingerprint"]["baseline"]["info"]["count"]==251515
    rows=d["phases"]["rows"]
    regressions=0
    for width in (320,360,412):
        a,b=(next(r for r in rows if r["width"]==width and r["version"]==v) for v in ("before","after"))
        assert a["checks"]==b["checks"] and len(a["checks"])==23
        assert b["retained_heap"]<a["retained_heap"]
        assert next(x["ms"] for x in b["query_timings"] if x["query"]=="love")>2.5*next(x["ms"] for x in a["query_timings"] if x["query"]=="love")
        regressions+=b["frame_ms"]>a["frame_ms"]
    assert regressions==2
    assert d["restored_source_sha256"]!=d["candidate_sha256"]
