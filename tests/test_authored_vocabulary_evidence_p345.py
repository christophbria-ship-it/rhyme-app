"""Preserve the distinction between exact author text and subjective intent."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_actual_authored_vocabulary_evidence():
    d=json.loads((DOCS/"authored-vocabulary-p345.json").read_text())
    assert d["parent"]=="c963d6d016470a03b41f319ea139911b8eb40c29"
    assert d["new_fixtures"]*d["new_fixture_repeats"]==18
    assert d["mock_ai_p261_repeated_cases"]==6 and d["punctuation_existing_cases"]==2
    assert d["worker_repeats"]*d["worker_pass_per_run"]==45
    assert not d["actual_ai_generation"] and not d["physical_or_subjective_validation"]
    assert "plain text export exact bytes" in d["verified_actions"]
    assert "Suno text export exact bytes" in d["verified_actions"]
    assert "offline reload exact bytes" in d["verified_actions"]
    assert len(d["logs"])==7
    assert all(len(x["sha256"])==64 for x in d["logs"].values())
