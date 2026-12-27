"""Preserve the result and the adverse visible-frame evidence of P407."""
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_rejected_pre_render_position_p407():
    actual=json.loads((DOCS/"pre-render-position-correctness-p407.json").read_text())
    base,candidate=actual
    for field in ("new_query_captures","filter_captures"):
        assert base[field] and candidate[field]
        assert all(r["rows"]>0 for r in base[field])
        assert all(r["rows"]==0 for r in candidate[field])
    for field in ("first","second","restored"):
        assert {k:v for k,v in base[field].items() if k!="y"} == {k:v for k,v in candidate[field].items() if k!="y"}
    for trial in actual:
        assert abs(trial["restored"]["y"]-trial["second_movement"])<2
    timing=json.loads((DOCS/"pre-render-position-warm-p407.json").read_text())
    assert timing["order"]==[["baseline","candidate"],["candidate","baseline"],["baseline","candidate"]]
    count=0
    for pair in range(1,4):
        a,b=[next(x for x in timing["rows"] if (x["pair"],x["variant"])==(pair,v)) for v in ("baseline","candidate")]
        for fmt in ("static","phone/"):
            x,y=[next(t for t in z["trials"] if t["format"]==fmt)["samples"] for z in (a,b)]
            assert [(s["word"],s["state"],s["visible_rows"]) for s in x]==[(s["word"],s["state"],s["visible_rows"]) for s in y]
            count+=len(x)
    assert count==96
    before,after=[timing["combined"][v]["phone/"]["typical_nonempty"] for v in ("baseline","candidate")]
    assert after["median_ms"]<before["median_ms"]
    assert after["frame_proxy_p95_ms"]>before["frame_proxy_p95_ms"]
