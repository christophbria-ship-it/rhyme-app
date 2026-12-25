"""Current concrete product inventory and its scoped utility review."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_songwriter_feature_utility_inventory():
    d=json.loads((DOCS/"songwriter-feature-utility-p344.json").read_text())
    assert d["parent"]=="98d3d1c865a7ec32edd3e677f3c51c6180c4f3cb"
    assert len(d["named_feature_families"])==11
    mapping={i:f["name"] for f in d["named_feature_families"] for i in f["controls"]}
    assert len(mapping)==71==sum(len(f["controls"]) for f in d["named_feature_families"])
    assert all(f["songwriter_use"] and f["prior_actual_evidence"] and f["limitations"] for f in d["named_feature_families"])
    assert set(d["formats"])=={"primary","phone/"}
    for fmt in d["formats"].values():
        assert fmt["state_count"]==26 and fmt["named_control_count"]==71
        assert fmt["visible_control_count"]==66 and fmt["dynamic_signatures"]==45
        assert fmt["errors"]==fmt["external_requests"]==0
        assert set(fmt["control_ids"])==set(mapping)
        assert {k for k,v in fmt["control_ids"].items() if not v["ever_visible"]}==set(d["conditional_not_visible"])
        assert all(v["review_family"]==mapping[k] for k,v in fmt["control_ids"].items())
    assert len(d["dynamic_control_reviews"])==45
    assert len(d["prior_role_reviews"])==9
    assert len(d["additional_dynamic_features"])==5
