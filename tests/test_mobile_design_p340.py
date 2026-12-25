"""Design evidence is independent of unperformed physical device acceptance."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_current_mobile_first_design_evidence():
    d=json.loads((DOCS/"mobile-design-p340.json").read_text())
    pre=json.loads((DOCS/"mobile-design-preflight-p340.json").read_text())
    assert all(pre["checks"].values()) and pre["queue"]==234
    assert pre["head"]=="2d74daa97151994a7fa93fc3f595c803aad14938"
    assert d["method"]=={"cpu":4,"touch":True,"height":780,"native_keyboard":False,"physical_handset":False,"offline_after_install":True}
    assert {(c["scope"],c["width"],c["iteration"]) for c in d["cases"]}=={
        (s,w,i) for s in ("primary","phone/") for w in (320,360,412) for i in (1,2,3)}
    assert len(d["cases"])==18
    tasks=[t for c in d["cases"] for t in c["tasks"]]
    assert len(tasks)==162 and all(t["ok"] and not t["horizontal_overflow"] and not t["hidden_focus"] for t in tasks)
    assert all(c["all_ok"] and not c["errors"] for c in d["cases"])
    assert sum(t["taps"] for t in tasks)==378
    assert not d["summary"]["undersized_touches"]
    assert all(min(x["width"],x["height"])>=44 for c in d["cases"] for x in c["target_observations"])
    assert d["summary"]["task_median_ms"]["find rhymes"]==7654.15
    assert d["summary"]["task_median_ms"]["install and offline"]>2000
