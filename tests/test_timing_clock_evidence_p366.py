"""Retain actual independent-clock mismatch and real unchanged HTTP response evidence."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_timing_clock_evidence_p366():
    d=json.loads((DOCS/"timing-clock-consistency-p366.json").read_text())
    h=d["hosted"]
    assert (h["run_id"],h["job_id"])==(51798980839,160137502923)
    assert any("563.96 <= (563.81 + 0.1)" in l for l in h["core_failure"])
    assert d["exact_canonical_http_bodies"]==63
    a,b=(d[k]["samples"] for k in ("http_baseline","http_candidate"))
    assert len(a)==len(b)==63
    assert [(r["trip"],r["index"],r["word"],r["body_sha256"]) for r in a]==[(r["trip"],r["index"],r["word"],r["body_sha256"]) for r in b]
    assert all(r["clock_status"] is None for r in a+b)
    clock=d["actual_independent_clock_probe"]
    assert len(clock["samples"])==30
    assert sum(r["cpu_ms"]>r["wall_ms"] for r in clock["samples"])==9
    assert all(r["cpu_ms"]<=r["raw_wall_ms"] for r in clock["samples"])
    actual=d["actual_current_helper_samples"]
    events=d["actual_current_warning_events"]
    assert len(actual)==40 and len(events)==6
    flagged=[r for r in actual if r["status"]]
    assert len(flagged)==6 and all(bool(r["status"])==(r["cpu_ms"]>r["wall_ms"]) for r in actual)
    for r,e in zip(flagged,events,strict=True):
        assert e["error_type"]=="TimingClockInconsistency" and e["severity"]=="warning"
        assert round(e["wall_ms"],2)==r["wall_ms"]
        assert round(e["thread_cpu_ms"],2)==r["cpu_ms"]
        assert e["raw_monotonic_ms"]>=e["thread_cpu_ms"]
        assert "cpu-exceeds-wall; excess-ms=0.01" in r["status"]
    paired=d["paired_cold_http"]
    assert paired["exact_response_pairs"]==6000
    assert paired["order"]==[["baseline","candidate"],["candidate","baseline"],["baseline","candidate"]]
    ts=paired["trials"]
    assert len(ts)==6 and all(t["queries"]==2000 for t in ts)
    assert len({t["canonical_responses_sha256"] for t in ts})==1
    assert all(t["clock_inconsistent_count"]==t["raw_cpu_exceeds_wall_count"]==0 for t in ts)
    pairs={i:{t["variant"]:t for t in ts if t["pair"]==i} for i in (1,2,3)}
    assert [pairs[i]["baseline"]["p99_ms"] for i in (1,2,3)]==[267.064,165.116,141.792]
    assert [pairs[i]["candidate"]["p99_ms"] for i in (1,2,3)]==[142.517,138.385,172.833]
    assert pairs[3]["candidate"]["p99_ms"]>pairs[3]["baseline"]["p99_ms"]
    stress=d["full_stress"]
    assert stress["exit_code"]==1 and stress["http_cold_p99_ms"]==242.29
    assert stress["gate"]=={"engine_p95_lt":50,"http_cold_p99_lt":200,"related_p95_lt":2000}
    assert stress["http_cold_p99_ms"]>stress["gate"]["http_cold_p99_lt"]
    assert any("STRESS FAIL" in l for l in stress["log"])
