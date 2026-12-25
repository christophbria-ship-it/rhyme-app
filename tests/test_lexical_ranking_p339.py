"""Verify the bounded actual ranking evidence, not subjective songwriter approval."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_actual_lexical_rank_parity_evidence_p339():
    d=json.loads((DOCS/"lexical-ranking-p339.json").read_text())
    assert d["baseline_affected_cases"]==len(d["cases"])==65
    assert d["rows_per_format"]==sum(x["rows"] for x in d["cases"])==21165
    assert d["primary_unchanged"] and d["corrected_full_order_score_and_sound_equal_cases"]==65
    assert d["score_differences"]=={"fragment":99,"lexical-stop":41}
    assert all(x["old_top3"]!=x["corrected_top3"] for x in d["cases"])
    c=d["controls"]
    assert c["cases"]==203 and c["rows"]==154062
    assert c["score_increases"]==844 and c["score_decreases"]==341
    assert c["top_ten_changes"]==66 and c["exact_first_violations"]==0
    assert not any(c[k] for k in ("membership_differences","sound_differences","unexpected_score_changes"))
