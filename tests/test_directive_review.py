"""Evidence that prior work was reviewed before distinct new experiments."""
import hashlib
import json
from pathlib import Path
from tools.audit_checklist_evidence_p330 import parse, identity, sha

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/"docs"

def test_directive_review_and_distinct_experiments_p331():
    d=json.loads((DOCS/"directive-review-p331.json").read_text())
    rows=parse((DOCS/"directive-checklist.md").read_text())
    assert len(rows)==d["reviewed_directive_count"]==509
    assert sha(identity(rows))==d["original_identity_sha256"]
    assert all((ROOT/p).is_file() for p in d["reviewed_documents"])
    entries=d["reviewed_decisions"]
    assert len(entries)==len({x["distinct_issue"] for x in entries})==6
    assert {x["revision"] for x in entries if x["decision"]=="rejected"}=={"P307","P325"}
    for e in entries:
        assert len(e["commit"])==40
        if e["decision"]=="rejected":
            assert not e["production_source_paths"] and not e["source_hunks"]
        else:
            assert e["production_source_paths"]==["phone/static/api-shim.js"] and e["source_hunks"]
        for evidence in e["evidence"]:
            assert hashlib.sha256((ROOT/evidence["path"]).read_bytes()).hexdigest()==evidence["sha256"]
    assert len({tuple(e["source_hunks"]) for e in entries if e["decision"]=="accepted"})==4
    original=json.loads((DOCS/"checklist-integrity-p330.json").read_text())
    assert all(key not in original["checked_evidence"] for key in d["final_gates_retained"])
    checkpoint=(DOCS/"development-checkpoint.md").read_text()
    assert "## Current resume pointer" in checkpoint
    assert checkpoint.index("## Current resume pointer")<checkpoint.index("## Historical checkpoint entries")
    assert d["checkpoint_header_was_stale_p212"]
