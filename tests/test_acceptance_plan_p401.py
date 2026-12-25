"""Keep human checks explicit and preserve rejected scroll/source evidence."""
import hashlib,json,re
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_p401_native_and_writer_plan_maps_existing_requirements():
    plan=(ROOT/"docs/native-acceptance-plan-p401.md").read_text()
    mobile,writer=plan.split("## B. Twelve",1)
    def ids(text):
        return {identifier for line in text.splitlines() if line.startswith("|")
                for identifier in re.findall(r"\b\d+\.\d+\b",line.split("|")[2])}
    a,b=ids(mobile),ids(writer)
    assert len(a)==16 and len(b)==12 and not (a&b)
    remaining=json.loads((ROOT/"docs/remaining-gates-p361.json").read_text())["rows"]
    assert a|b=={x["id"] for x in remaining if x["category"]=="human"}
    assert "does not mark anything passed" in plan


def test_p401_rejected_scroll_retains_complete_adverse_results():
    evidence=json.loads((ROOT/"docs/scroll-block-p401.json").read_text())
    assert evidence["restored_asset_count"]==len(evidence["restored_assets_sha256"])==286
    assert evidence["gate"]=={"p95_ms_max":33.4,"max_frame_ms_exclusive":250}
    for a,b in zip(evidence["before"],evidence["after"],strict=True):
        assert (a["scope"],a["width"],a["expectedRows"])==(b["scope"],b["width"],b["expectedRows"])
        assert a["expectedRows"]==1646
        for r in (a,b):
            assert r["sticky"] and not r["overflow"]
            assert all(r[d]["backward"]==0 and r[d]["finalRows"]==1646 for d in ("up","down"))
        assert b["down"]["p95FrameMs"]>a["down"]["p95FrameMs"]>33.4
        assert 250<b["down"]["maxFrameMs"]<a["down"]["maxFrameMs"]
        assert b["cdpPerfDelta"]["LayoutDuration"]<a["cdpPerfDelta"]["LayoutDuration"]


def test_p401_retained_generated_phrase_audit():
    raw=(ROOT/"data/phrases.txt").read_bytes()
    lines=[line for line in raw.splitlines() if line.endswith(b"\tai")]
    assert len(lines)==2328
    assert hashlib.sha256(b"\n".join(lines)+b"\n").hexdigest()=="6a6c5c23a52c7a01a04cfc29b9796d74a42e6508717ee100eca65acabc81e6f2"
    assert Counter(len(r.rsplit(b"\t",1)[0].replace(b"-",b" ").split()) for r in lines)=={2:45,3:454,4:1192,5:513,6:124}
    notice=(ROOT/"docs/generated-phrase-provenance-p401.md").read_text()
    assert "Do not claim legal clearance or close 2.1" in notice
