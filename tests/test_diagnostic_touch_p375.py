"""Exact reproduction and correction of an asynchronous touch retarget."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_diagnostic_touch_race_evidence_p375():
    d=json.loads((ROOT/"docs/diagnostic-touch-race-p375.json").read_text())
    assert d["data_assets_each_unchanged"]==121 and d["uncontrolled_baseline_full_workflow_passes"]==6
    assert len(d["baseline"])==len(d["candidate"])==4
    assert {(x["scope"],x["width"]) for x in d["baseline"]}=={("primary",320),("primary",360),("phone/",320),("phone/",360)}
    for a,b in zip(d["baseline"],d["candidate"],strict=True):
        assert (a["scope"],a["width"])==(b["scope"],b["width"])
        assert a["after"]["y"]-a["before"]["y"]>60
        assert not a["report_visible"] and not a["report_text"]
        assert a["target_after"] in {"packState","devicePanel"}
        assert [x["id"] for x in a["events"] if x["type"]=="pointerdown"]==["diagnose"]
        assert [x["id"] for x in a["events"] if x["type"]=="click"]==[a["target_after"]]
        assert b["after"]==b["before"] and b["target_after"]=="diagnose"
        assert [x["id"] for x in b["events"] if x["type"]=="click"]==["diagnose"]
        report=json.loads(b["report_text"])
        assert b["report_visible"] and report["online"] is False and report["controlled"] and not report["errors"]
