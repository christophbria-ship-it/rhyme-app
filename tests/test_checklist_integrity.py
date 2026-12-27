"""Check maintained requirement identity and actual evidence anchors without full Git history."""
import json
from tools.audit_checklist_evidence_p330 import DOCS, parse, identity, sha, headings

def test_stable_checklist_identity_and_traceable_evidence_p330():
    report=json.loads((DOCS/"checklist-integrity-p330.json").read_text())
    rows=parse((DOCS/"directive-checklist.md").read_text())
    assert len(rows)==report["baseline_count"]==report["current_count"]==509
    assert sha(identity(rows))==report["identity_sha256"]
    assert len(report["historical_revisions"])==172
    assert all(r["total"]==509 for r in report["historical_revisions"])
    assert report["current_checked"]==433 and report["current_open"]==76
    assert len(report["checked_evidence"])==433
    assert all(report["checked_evidence"].values())
    anchor=headings()
    for row in rows.values():
        if row["checked"]:
            assert row["refs"] and set(row["refs"])<=anchor.keys()
    for ref,recorded in report["evidence_anchors"].items():
        assert all(item in anchor[ref] for item in recorded)
    for key,ref in {"7.7":"P211","7.8":"P210","7.12":"P212","10.9":"P209","12.35":"P224"}.items():
        assert ref in rows[key]["refs"]
        assert report["recovered_inline_refs"][key]["reference"]==ref
        assert len(report["recovered_inline_refs"][key]["commit"])==40
