"""Protect the observed repeat-query performance and unchanged UI evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "docs" / name).read_text())


def test_p397_repeat_query_evidence_keeps_unique_controls_and_adverse_runs():
    trials = read("repeat-query-memo-p397.json")
    assert len(trials) == 12
    for trial in (1, 2, 3):
        for scope in ("primary", "phone/"):
            before, after = [next(r for r in trials if (r["trial"], r["scope"], r["variant"])
                                  == (trial, scope, variant)) for variant in ("baseline", "candidate")]
            assert len(before["samples"]) == len(after["samples"]) == 25
            assert after["summaries"]["repeat"]["median"] < before["summaries"]["repeat"]["median"]
            for old, new in zip(before["samples"], after["samples"], strict=True):
                for field in ("word", "phase", "state", "visible_rows", "render_digest"):
                    assert old[field] == new[field]
                assert old["engine_calls"] == 1
                assert new["engine_calls"] == (0 if new["phase"] == "repeat" else 1)
    # Keep the adverse original compact control evidence rather than hide it.
    adverse = next(r for r in trials if (r["trial"],r["scope"],r["variant"]) == (2,"phone/","candidate"))
    assert adverse["summaries"]["unique"]["median"] == 114.4


def test_p397_separate_miss_controls_and_retained_heap():
    trials = read("repeat-query-memo-memory-p397.json")
    assert len(trials) == 6
    improvements = 0
    for pair in (1,2,3):
        before, after = [next(r for r in trials if (r["pair"],r["variant"]) == (pair,variant))
                         for variant in ("baseline","candidate")]
        assert len(before["samples"]) == len(after["samples"]) == 9
        assert all(r["state"] == "done" for r in before["samples"] + after["samples"])
        assert [r["word"] for r in before["samples"]] == [r["word"] for r in after["samples"]]
        assert after["heap"]["usedSize"] - before["heap"]["usedSize"] < 100_000
        improvements += after["ui_median"] < before["ui_median"]
    assert improvements == 2
    assets = read("repeat-query-memo-assets-p397.json")
    assert all(v["count"] == 121 and v["identical"] for v in assets.values())
