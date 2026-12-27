"""Keep adverse real scroll result; explicit state candidate is not shipped."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_rejected_explicit_scroll_state_p325():
    before=json.loads((DOCS/"scroll-explicit-state-baseline-p325.json").read_text())
    after=json.loads((DOCS/"scroll-explicit-state-candidate-p325.json").read_text())
    assert len(before)==len(after)==2
    for a,b in zip(before,after):
        assert a["scope"]==b["scope"]
        for r in (a,b):
            assert r["expectedRows"]==1634 and r["sticky"] and not r["overflow"]
            assert r["down"]["finalRows"]==1634
            assert r["down"]["backward"]==r["up"]["backward"]==0
    a,b=before[1],after[1]
    assert a["scope"]=="phone/"
    assert round(a["down"]["p95FrameMs"],1)==118.2
    assert round(b["down"]["p95FrameMs"],1)==173.1
    assert b["down"]["p95FrameMs"]>a["down"]["p95FrameMs"]*1.4
    assert b["down"]["maxFrameMs"]>a["down"]["maxFrameMs"]*2
