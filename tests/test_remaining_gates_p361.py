"""Keep the frozen 64-gate disposition distinct from actual checked boxes."""
import json,re
from collections import Counter
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_remaining_gate_disposition_p361():
    d=json.loads((DOCS/"remaining-gates-p361.json").read_text())
    assert d["checkpoint"]=="9874803f1e71c7d245aec85fe835750d93d7a3c9"
    assert d["verified_at_snapshot"]==445 and d["open_at_snapshot"]==64
    assert d["counts"]==dict(Counter(r["category"] for r in d["rows"]))=={
        "technical":14,"human":28,"final":21,"authorization":1}
    checklist=dict(re.findall(r"^- \[[ x]\] (\d+\.\d+) (.+)$",
                                  (DOCS/"directive-checklist.md").read_text(),re.M))
    assert len(d["rows"])==len({r["id"] for r in d["rows"]})==64
    for r in d["rows"]:
        assert checklist[r["id"]].split(" · **",1)[0]==r["requirement"]
        assert r["evidence"] and r["next_action"]
    assert [r["id"] for r in d["rows"] if r["category"]=="authorization"]==["13.14"]
    warm=json.loads((DOCS/"current-warm-p361.json").read_text())
    assert len(warm["trials"])==6
    summaries={r["format"]:r["summary"]["typical_nonempty"] for r in warm["combined"]}
    assert summaries["static"]["count"]==summaries["phone/"]["count"]==36
    assert summaries["static"]["over_100_ms"]==4 and summaries["phone/"]["over_100_ms"]==33
    assert summaries["phone/"]["median_ms"]==138.35
    cold=json.loads((DOCS/"current-cold-p361.json").read_text())
    assert len(cold["rows"])==6
    assert all(r["outcome"]=="done" and not r["page_errors"] for r in cold["rows"])
    assert any(r["input_ms"]>2000 for r in cold["rows"])
    assert all(r["result_frame_ms"]>2000 for r in cold["rows"])
