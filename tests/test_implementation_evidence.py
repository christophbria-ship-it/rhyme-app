"""Demonstrated implementation history; not a final completion assertion."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def test_continued_concrete_implementation_p310():
    evidence=json.loads((ROOT/"docs/implementation-evidence-p310.json").read_text())
    assert {r["checkpoint"] for r in evidence["rows"]}=={"P300","P301","P302","P308"}
    for r in evidence["rows"]:
        assert r["before_sha256"]!=r["after_sha256"]
        assert all(r[k] for k in ["marker_absent_before","marker_present_after_and_current","ancestor_of_reviewed_head"])
        assert r["marker"] in (ROOT/r["changed_implementation_file"]).read_text()
    for file in ("static/songsheet.js","phone/static/songsheet.js"):
        src=(ROOT/file).read_text()
        assert "async function appendAdditionalSenses" in src
        assert "addResultLookup(box, word, true)" in src
