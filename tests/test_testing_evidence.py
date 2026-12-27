"""Regression guard for the recorded continuing-testing evidence, not release approval."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_continuing_testing_retains_success_and_failure():
    entries = json.loads((ROOT / "docs/testing-process-evidence-p311.json").read_text())
    assert len({e["run_id"] for e in entries}) == 7
    expected = [(350,677,94),(351,680,94),(351,682,94),(351,692,94),
                (352,692,94),(353,692,94)]
    for entry, counts in zip(entries[:6], expected):
        assert entry["conclusion"] == "success"
        lines = "\n".join(entry["summary"])
        assert tuple(int(x) for x in re.findall(r"(\d+) passed in", lines)) == counts
        assert "# pass 15" in lines and "# fail 0" in lines
        assert "STRESS PASS" in lines
        assert float(re.search(r"p99=([0-9.]+)", lines).group(1)) < 200
        assert "engine p95<50ms, HTTP cold p99<200ms, related p95<2000ms" in lines
    adverse = entries[-1]
    assert adverse["conclusion"] == "failure"
    assert adverse["run_id"] == 51731823220
    joined = "\n".join(adverse["summary"])
    for viewport in ("mobile", "tablet", "desktop"):
        assert f"FAILED tests/test_ui.py::test_word_bank_suno_scheme_and_multis[{viewport}]" in joined
    assert "3 failed, 91 passed" in joined
    assert "STRESS PASS" not in joined
