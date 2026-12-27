"""Retain rejected measurements; the candidate is not production code."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_rejected_lazy_reading_experiment_p341():
    d=json.loads((ROOT/"docs/lazy-compact-readings-p341.json").read_text())
    assert d["decision"].startswith("rejected")
    assert d["fingerprint"]["baseline"]==d["fingerprint"]["candidate"]
    assert d["fingerprint"]["baseline"]["info"]["count"]==251515
    assert d["successful_pairs"]==4 and len(d["cold"]["rows"])==12
    assert d["cold_medians_ms"]=={"baseline":10927.25,"candidate":9723.0}
    assert max(r["result_frame_ms"] for r in d["cold"]["rows"] if r["variant"]=="candidate")==23536.4
    rows=d["phases"]["rows"]
    for w in (320,360,412):
        a,b=(next(r for r in rows if r["width"]==w and r["version"]==v) for v in ("before","after"))
        assert a["checks"]==b["checks"] and len(a["checks"])==23
        assert b["retained_heap"]<a["retained_heap"]
        def index(r):
            m=r["phase_metrics"]["marks"]
            return m["index-built"]-m["shards-decoded"]
        assert index(b)>index(a)
    assert d["restored_source_sha256"]!=d["candidate_sha256"]
