"""Verify preserved, scoped repeat evidence from the actual corrected test runs."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_repeated_corrected_regression_evidence():
    d = json.loads((DOCS / "repeated-correction-p337.json").read_text())
    pre = json.loads((DOCS / "repeated-correction-preflight-p337.json").read_text())
    assert d["commit"] == pre["head"] == "29be04c9a20fda4c6a436ec5c071dc5d9d6f6670"
    assert d["checks"] == pre["checks"] and all(d["checks"].values())
    assert pre["queue"] == 231 and d["trial_count"] == 3
    total = 0
    for name, count in (("browser", 25), ("build", 13)):
        group = d["suites"][name]
        assert len(set(group["node_ids"])) == len(group["node_ids"]) == count
        assert [r["trial"] for r in group["trials"]] == [1, 2, 3]
        for r in group["trials"]:
            assert r["summary"].startswith(f"{count} passed")
            assert len(r["sha256"]) == 64 and r["bytes"] > 0
            total += count
    assert total == d["total_passed"] == 114
    assert not d["historical_original_p328_cause_known"]
