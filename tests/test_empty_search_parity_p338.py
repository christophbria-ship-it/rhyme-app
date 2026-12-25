"""Retain actual scoped evidence; browser tests exercise the corrected phrase retrieval."""
import json
from collections import Counter
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_empty_and_phrase_coverage_p338():
    d = json.loads((DOCS / "empty-search-parity-p338.json").read_text())
    assert d["primary"] == d["phone"]
    assert d["primary"] == {"eligible":58965,"entries":251515,"queries":5000,"nonempty":4581,"exact":152045,"duplicates":0,"errors":0}
    assert len(d["empty_cases"]) == 419
    assert len({x[0] for x in d["empty_cases"]}) == 419
    assert all(any(x[2]) and len(x[2]) == 7 for x in d["empty_cases"])
    assert d["all_empty_recovered_by_at_least_one_option"]
    assert d["empty_recoveries"] == {k:sum(bool(x[2][i]) for x in d["empty_cases"]) for i,k in enumerate(d["empty_option_order"])}
    assert d["empty_recoveries"]["wide100names"] == 415
    assert d["default_affected_count"] == len(d["restored_rows"]) == 267
    assert d["default_matches_restored"] == sum(len(x) for x in d["restored_rows"].values()) == 800
    assert len({w for words in d["restored_rows"].values() for w in words}) == 530
    assert d["default_primary_count_matches"] == 5000 and d["unaffected_count_matches"] == 4733
    assert all(d[k] == 0 for k in ("unauthorized_or_extra_additions","missing_after","removed","modified_existing","control_removed","control_modified"))
    assert d["controls"] == 240 and d["changed_controls"] == 60
    assert d["control_added_types"] == {"Weak vowel shift":165}
    assert d["control_changed_settings"] == {"16|Phrases":20,"24|Phrases":20,"46|Phrases":20}
    assert d["empty_format_top_differences"] == 46
