"""Retain exact before/after performance and score evidence without claiming native speed."""
import json
import statistics
from pathlib import Path
from tools.audit_mobile_search_speed import summarize

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_coda_allocation_evidence_p315():
    micro=json.loads((DOCS/"coda-allocation-micro-p315.json").read_text())
    assert micro["real_pairs"]==13139 and micro["synthetic_pairs"]==2116
    assert micro["calls_per_trial"]==610200
    assert set(micro["score_counts"])=={"0","1","0.76","0.82","0.9","0.72"}
    assert sum(micro["score_counts"].values())==15255
    assert len({r["checksum"] for r in micro["rows"]})==1
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="baseline")==937.5
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="candidate")==603.8
    data=json.loads((DOCS/"coda-allocation-offline-p315.json").read_text())["rows"]
    assert len(data)==6
    for trial in (1,2,3):
        a,b=[r for r in data if r["trial"]==trial]
        assert len(a["response_digests"])==27 and a["response_digests"]==b["response_digests"]
    measures={}
    for variant in ("baseline","candidate"):
        samples=[q for r in data if r["variant"]==variant for q in r["samples"]]
        assert len(samples)==48
        measures[variant]=summarize(samples)["typical_nonempty"]
    assert measures["baseline"]["median_ms"]==134.35
    assert measures["candidate"]["median_ms"]==105.15
    assert measures["baseline"]["frame_proxy_p95_ms"]==422.4
    assert measures["candidate"]["frame_proxy_p95_ms"]==230.9
