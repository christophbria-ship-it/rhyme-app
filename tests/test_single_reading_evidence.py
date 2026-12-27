"""Preserve measured adverse and beneficial outcomes of a rejected startup candidate."""
import json
import statistics
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_single_reading_candidate_rejected_p333():
    f=json.loads((DOCS/"single-reading-fingerprint-p333.json").read_text())
    assert f["baseline"]==f["candidate"]
    assert f["baseline"]["info"]["count"]==251515
    a=json.loads((DOCS/"single-reading-cold-p333.json").read_text())["rows"]
    b=json.loads((DOCS/"single-reading-cold-repeat-p333.json").read_text())["rows"]
    def med(rows,key,variant):
        return statistics.median(x[key] for x in rows if x["variant"]==variant)
    assert len(a)==len(b)==6
    assert all(x["rows"]==32 and not x["page_errors"] for x in a+b)
    assert med(a,"result_frame_ms","baseline")==11586.2
    assert med(a,"result_frame_ms","candidate")==9810.4
    assert med(b,"result_frame_ms","baseline")==8546.3
    assert med(b,"result_frame_ms","candidate")==9066.6
    assert sum(next(x["result_frame_ms"] for x in r if x["trial"]==i and x["variant"]=="candidate")<
               next(x["result_frame_ms"] for x in r if x["trial"]==i and x["variant"]=="baseline")
               for r in (a,b) for i in (1,2,3))==3
    phases=json.loads((DOCS/"single-reading-phases-p333.json").read_text())["rows"]
    for width in (320,360,412):
        old,new=[next(x for x in phases if x["width"]==width and x["version"]==v) for v in ("before","after")]
        assert len(old["checks"])==23 and old["checks"]==new["checks"]
    def median_index(v):
        return statistics.median(x["phase_metrics"]["marks"]["index-built"]-x["phase_metrics"]["marks"]["shards-decoded"] for x in phases if x["version"]==v)
    assert median_index("after")>median_index("before")
    pre=json.loads((DOCS/"single-reading-preflight-p333.json").read_text())
    assert all(pre["checks"].values()) and pre["queue"]==227
    assert pre["checked"]==435 and pre["open"]==74
