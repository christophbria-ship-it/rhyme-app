"""Validate retained evidence of independently identified missing functionality."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_missing_feature_review_evidence_p304():
    data = json.loads((DOCS/"missing-feature-review-p238.json").read_text())
    inventory = data["checklist_before_review"]
    assert sum(v["total"] for v in inventory.values()) == 509
    assert sum(v["checked"] for v in inventory.values()) == 408
    assert len(data["baseline_ui"]) == 4
    assert all(r["ranking_count"] == 0 for r in data["baseline_ui"])
    assert {r["focus"] for r in data["baseline_ui"]} == {
        "Assonance","Consonance","Beginning","End rhyme"}
    def key(r):
        return r["scope"],r["q"],json.dumps(r["options"],sort_keys=True)
    baseline = {key(r):r for r in data["baseline"]}
    assert len(baseline) == 28
    assert len(data["final"]) == 84
    assert {(r["scope"],r["ranking"]) for r in data["baseline"]} == {
        ("primary",True),("phone/",False)}
    for r in data["final"]:
        old = baseline[key(r)]
        assert r["ranking"] and not r["errors"]
        assert (r["count"],r["hash"]) == (old["count"],old["hash"])
    assert sum(r["count"] for r in data["final"]) == 201198
    assert sum(r["checked"] for r in data["final"]) == 201060
