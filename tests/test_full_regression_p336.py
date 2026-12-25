"""Preserve comprehensive exact-candidate evidence without claiming device signoff."""
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"
def test_comprehensive_candidate_regression_evidence_p336():
    d=json.loads((DOCS/"full-regression-p336.json").read_text())
    assert d["commit"]=="fdffd4b514244c1b681d283dfafa51b4619dab7d"
    expected={"core":402,"offline_browser":718,"server_browser":94}
    assert d["python_partition"]==expected and d["worker_tests"]==15
    assert sum(expected.values())+d["worker_tests"]==d["total_tests"]==1229
    assert set(d["local"])=={"worker","partition","core","offline","server","stress"}
    assert all(s["exit_code"]==0 and len(s["log_sha256"])==64 and s["log_bytes"]>0 for s in d["local"].values())
    assert "402 passed" in d["local"]["core"]["summary"]
    assert "718 passed" in d["local"]["offline"]["summary"]
    assert "94 passed" in d["local"]["server"]["summary"]
    assert "# pass 15" in d["local"]["worker"]["summary"] or any("pass 15" in s for s in d["local"]["worker"]["summary"])
    assert any("p99=198.57" in s for s in d["local"]["stress"]["summary"])
    assert any("STRESS PASS" in s for s in d["local"]["stress"]["summary"])
    exact=next(r for r in d["hosted"] if r["rev"]=="P335")
    assert exact["id"]==51766846512 and exact["job"]==160034740893 and exact["conclusion"]=="success"
    for count in (402,718,94):
        assert any(f"{count} passed" in s for s in exact["lines"])
    assert any("p99=121.57" in s for s in exact["lines"])
    assert any("STRESS PASS" in s for s in exact["lines"])
    assert d["restored_test_generated_screenshots"]==46 and d["protected_refs_unchanged"]
    assert not d["original_p328_build_cause_known"]
    for name in ("full-regression-preflight-p336.json","full-regression-posttest-p336.json"):
        pre=json.loads((DOCS/name).read_text())
        assert all(pre["checks"].values()) and pre["head"]==d["commit"] and pre["queue"]==230
