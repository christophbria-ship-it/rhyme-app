"""Validate exact paired and adverse benchmark evidence for bounded normalization."""
import json
from pathlib import Path
import statistics
from tools.audit_mobile_search_speed import summarize

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_phoneme_fastpath_evidence_p308():
    micro=json.loads((DOCS/"phoneme-fastpath-micro-p308.json").read_text())
    assert len(micro["dictionary_tokens"])==69 and micro["table_entries"]==156
    assert micro["verified_inputs"]==169 and micro["invalid_inputs"]==5
    assert len(micro["rows"])==10 and len({r["checksum"] for r in micro["rows"]})==1
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="baseline")==263.9
    assert statistics.median(r["ms"] for r in micro["rows"] if r["variant"]=="candidate")==108.8
    def report(name):
        rows=json.loads((DOCS/name).read_text())["rows"]
        assert len(rows)==6
        for trial in (1,2,3):
            pair=[r for r in rows if r["trial"]==trial]
            assert len(pair)==2 and len(pair[0]["response_digests"])==27
            assert pair[0]["response_digests"]==pair[1]["response_digests"]
        stats={}
        for variant in ("baseline","candidate"):
            queries=[q for r in rows if r["variant"]==variant for q in r["samples"]]
            assert len(queries)==48 and all(q["state"] in ("done","empty") for q in queries)
            stats[variant]=summarize(queries)["typical_nonempty"]
        return stats
    loop=report("phoneme-fastpath-loopback-p308.json")
    assert loop["candidate"]["median_ms"]>loop["baseline"]["median_ms"]
    phase=report("phoneme-fastpath-phase-p308.json")
    assert phase["candidate"]["median_ms"]<phase["baseline"]["median_ms"]
    production=report("phoneme-fastpath-offline-p308.json")
    assert production["baseline"]["median_ms"]==162.55 and production["candidate"]["median_ms"]==142.05
    assert production["baseline"]["frame_proxy_p95_ms"]==447.1 and production["candidate"]["frame_proxy_p95_ms"]==407.3
    cold=json.loads((DOCS/"phoneme-fastpath-cold-p308.json").read_text())["rows"]
    assert len(cold)==6 and all(r["rows"]==32 and not r["page_errors"] for r in cold)
    assert statistics.median(r["result_frame_ms"] for r in cold if r["variant"]=="baseline")==10830.3
    assert statistics.median(r["result_frame_ms"] for r in cold if r["variant"]=="candidate")==9972.3
