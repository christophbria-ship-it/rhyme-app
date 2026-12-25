"""Preserve honest cold performance variability and complete index equivalence."""
import json
import statistics
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_fused_decode_evidence_p317():
    phases=json.loads((DOCS/"fused-decode-phases-p317.json").read_text())["rows"]
    for width in (320,360,412):
        a,b=[r for r in phases if r["width"]==width]
        assert len(a["checks"])==23 and a["checks"]==b["checks"]
    for version,expected in (("before",7773.6),("after",6230.6)):
        values=[r["phase_metrics"]["marks"]["index-built"]-r["phase_metrics"]["marks"]["shards-decoded"] for r in phases if r["version"]==version]
        assert round(statistics.median(values),1)==expected
    series=[json.loads((DOCS/f"fused-decode-cold{s}-p317.json").read_text())["rows"] for s in ("","-repeat","-confirm")]
    wins=0
    for rows in series:
        assert len(rows)==6 and all(r["rows"]==32 and not r["page_errors"] for r in rows)
        for trial in (1,2,3):
            pair={r["variant"]:r for r in rows if r["trial"]==trial}
            wins+=pair["candidate"]["result_frame_ms"]<pair["baseline"]["result_frame_ms"]
    all_rows=sum(series,[])
    assert wins==6
    for v,inp,frame in (("baseline",2001.9,10139.7),("candidate",2002.6,9416.3)):
        rows=[r for r in all_rows if r["variant"]==v]
        assert statistics.median(r["input_ms"] for r in rows)==inp
        assert statistics.median(r["result_frame_ms"] for r in rows)==frame
    assert statistics.median(r["result_frame_ms"] for r in series[0] if r["variant"]=="candidate")>statistics.median(r["result_frame_ms"] for r in series[0] if r["variant"]=="baseline")
    exact=json.loads((DOCS/"fused-decode-fingerprint-p317.json").read_text())
    assert exact["baseline"]==exact["candidate"]
    assert exact["candidate"]["info"]["count"]==251515
    assert exact["candidate"]["idx"]["perfect"]["count"]==93506
    assert exact["candidate"]["codas"]["count"]==4304
