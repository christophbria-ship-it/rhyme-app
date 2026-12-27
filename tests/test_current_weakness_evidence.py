"""Retain and independently validate the recorded current weakness evidence."""
import json
from pathlib import Path
from tools.audit_mobile_search_speed import summarize

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_current_weakness_evidence_p303():
    warm = json.loads((DOCS / "current-weakness-warm-p303.json").read_text())
    cold = json.loads((DOCS / "current-weakness-cold-p303.json").read_text())
    expected = {(i, fmt) for i in (1, 2, 3) for fmt in ("static", "phone/")}
    assert {(r["trial"], r["format"]) for r in warm["trials"]} == expected
    assert {(r["trial"], r["format"]) for r in cold["rows"]} == expected
    assert all(len(r["samples"]) == 16 and r["summary"] == summarize(r["samples"])
               for r in warm["trials"])
    for summary in warm["combined"]:
        samples = [s for trial in warm["trials"] if trial["format"] == summary["format"]
                   for s in trial["samples"]]
        assert summary["summary"] == summarize(samples)
    # Preserve actual adverse observations, not a relaxed timing threshold.
    phone = next(r["summary"] for r in warm["combined"] if r["format"] == "phone/")
    assert phone["typical_nonempty"]["over_100_ms"] == 32
    assert phone["typical_nonempty"]["median_ms"] == 168.5
    primary = next(r["summary"] for r in warm["combined"] if r["format"] == "static")
    assert primary["typical_nonempty"]["over_100_ms"] == 5
    assert all(r["outcome"] == "done" and r["rows"] > 0 and not r["page_errors"]
               for r in cold["rows"])
    assert all(r["input_ms"] >= 2000 for r in cold["rows"] if r["format"] == "phone/")
    assert all(r["result_frame_ms"] >= 10000 for r in cold["rows"])
    assert all(r["scroll_width"] <= r["viewport"] for r in cold["rows"])
    for f in ("10.3", "10.4", "14.9", "16.13"):
        assert f in (DOCS / "directive-checklist.md").read_text()
