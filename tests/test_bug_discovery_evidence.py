"""Verify retained actual bug observations, distinct from final bug-free claims."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_independent_bug_discovery_evidence_p305():
    data = json.loads((DOCS/"frustration-review-p243.json").read_text())
    before, after = data["actual_baseline"], data["actual_after"]
    assert len(before) == len(after) == 14
    assert sum(not r["pass"] for r in before) == 10
    assert all(r["pass"] == (r["actual"] == r["expected"]) for r in before)
    for a, b in zip(before, after):
        assert (a["scope"],a["draft"],a["selection"],a["expected"]) == (
            b["scope"],b["draft"],b["selection"],b["expected"])
        assert b["pass"] and b["actual"] == b["expected"]
    extracted = json.loads((DOCS/"bug-discovery-evidence-p305.json").read_text())["rows"]
    copy = [r for r in extracted if r["revision"]=="P294"]
    privacy = [r for r in extracted if r["revision"]=="P302"]
    assert len(copy)==3 and sum(len(r["failures"]) for r in copy)==3
    assert len(privacy)==1 and len(privacy[0]["failures"])==4
    assert all("phone/" in name for r in copy for name in r["failures"])
    assert any("Copied ✓" in observation for r in copy for observation in r["observations"])
    assert all("checked" in observation for observation in privacy[0]["observations"]
               if "Actual value:" in observation)
    assert all(len(r["original_log_sha256"])==64 and r["observations"] for r in extracted)
