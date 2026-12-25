"""Retain both beneficial and adverse evidence for rejected compact candidate."""
import json
from pathlib import Path
import statistics
from tools.audit_mobile_search_speed import summarize

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_selective_top_position_candidate_not_accepted_p307():
    def medians(name):
        data=json.loads((DOCS/name).read_text())
        rows=data["rows"]
        assert len(rows)==6
        all_queries={}
        for trial in (1,2,3):
            pair=[r for r in rows if r["trial"]==trial]
            assert len(pair)==2 and pair[0]["response_digests"]==pair[1]["response_digests"]
            assert len(pair[0]["response_digests"])==27
        for v in ("baseline","candidate"):
            samples=[s for r in rows if r["variant"]==v for s in r["samples"]]
            assert len(samples)==48 and all(s["state"] in ("done","empty") for s in samples)
            all_queries[v]=summarize(samples)["typical_nonempty"]
        return all_queries
    loop=medians("selective-top-persistence-loopback-p307.json")
    production=medians("selective-top-persistence-offline-p307.json")
    assert loop["baseline"]["median_ms"]==128.5 and loop["candidate"]["median_ms"]==102.9
    assert production["baseline"]["median_ms"]==140.65 and production["candidate"]["median_ms"]==115.15
    assert production["baseline"]["frame_proxy_p95_ms"]==376.8
    assert production["candidate"]["frame_proxy_p95_ms"]==559.3
    assert production["candidate"]["frame_proxy_p95_ms"]>production["baseline"]["frame_proxy_p95_ms"]*1.10
