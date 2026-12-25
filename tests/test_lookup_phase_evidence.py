"""Validate current profile evidence without claiming native-device timing."""
import json
from pathlib import Path
import statistics

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_current_lookup_phase_opportunity_p306():
    report=json.loads((DOCS/"current-lookup-phases-p306.json").read_text())
    rows=report["rows"]
    assert {(r["trial"],r["format"]) for r in rows}=={
        (i,f) for i in (1,2,3) for f in ("static","phone/")}
    by_format={}
    for r in rows:
        assert len(r["samples"])==16 and r["sample_count"]>0
        typical=[q for q in r["samples"] if q["kind"]=="typical"]
        assert len(typical)==12 and all(q["engine_calls"]>=1 for q in typical)
        assert r["engine_median_ms"]==round(statistics.median(q["engine_ms"] for q in typical),2)
        assert r["ui_residual_median_ms"]==round(statistics.median(q["ui_residual_ms"] for q in typical),2)
        by_format.setdefault(r["format"],[]).extend(typical)
        if r["format"]=="phone/":
            top=r["top_js_self_samples"][0]
            assert top["function"]=="capturePosition" and top["file"]=="songsheet.js"
            assert top["self_sample_ms"]>=600
    assert round(statistics.median(q["engine_ms"] for q in by_format["phone/"]),2)==81.3
    assert round(statistics.median(q["ui_residual_ms"] for q in by_format["phone/"]),2)==79.55
    assert round(statistics.median(q["engine_ms"] for q in by_format["static"]),2)==34.95
    assert round(statistics.median(q["ui_residual_ms"] for q in by_format["static"]),2)==27.3
