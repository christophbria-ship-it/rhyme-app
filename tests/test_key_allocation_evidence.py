"""Permanent measured compact key-allocation evidence, not real phone acceptance."""
import json
import statistics
from pathlib import Path
from tools.audit_mobile_search_speed import summarize

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_key_allocation_evidence_p316():
    micro=json.loads((DOCS/"key-allocation-micro-p316.json").read_text())
    assert micro["actual"]==260830 and micro["synthetic"]==20
    assert micro["sampled"]==3922 and micro["calls_per_trial"]==235320
    assert len({r["checksum"] for r in micro["rows"]})==1
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="baseline")==1424.8
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="candidate")==757.6
    data=json.loads((DOCS/"key-allocation-offline-p316.json").read_text())["rows"]
    assert len(data)==6
    for trial in (1,2,3):
        a,b=[r for r in data if r["trial"]==trial]
        assert len(a["response_digests"])==27 and a["response_digests"]==b["response_digests"]
    measures={}
    for variant in ("baseline","candidate"):
        samples=[q for r in data if r["variant"]==variant for q in r["samples"]]
        assert len(samples)==48
        measures[variant]=summarize(samples)["typical_nonempty"]
    assert measures["baseline"]["median_ms"]==137.45
    assert measures["candidate"]["median_ms"]==100.35
    assert measures["baseline"]["frame_proxy_p95_ms"]==500.2
    assert measures["candidate"]["frame_proxy_p95_ms"]==369.9
    pair={r["variant"]:r["summary"]["typical_nonempty"]["median_ms"] for r in data if r["trial"]==2}
    assert pair["candidate"]>pair["baseline"]
