"""Preserve measured Singing expression candidate correctness and work reduction."""
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_singing_prefilter_evidence_p363():
    p=json.loads((DOCS/"singing-prefilter-parity-p363.json").read_text())
    assert p["total_cases"]==p["exact_cases"]==102 and p["rows_each"]==634328
    assert p["primary_generated_files_unchanged"]==143
    assert p["data_assets_unchanged"]=={"primary":121,"phone":121}
    assert p["baseline_primary_manifest_sha256"]==p["baseline_phone_manifest_sha256"]==p["candidate_phone_manifest_sha256"]
    assert "Target crashed" in p["candidate_primary_full_retry"]
    assert len(p["cases"])==102
    assert sum(x["count"] for x in p["cases"])==634328
    samples=json.loads((DOCS/"singing-prefilter-cases-p363.json").read_text())
    assert len(samples)==12 and all(s==p["cases"][s["index"]] for s in samples)
    pools=json.loads((DOCS/"singing-prefilter-pools-p363.json").read_text())
    a,b=pools["baseline"],pools["candidate"]
    assert len(a)==len(b)==10
    assert [r["digest"] for r in a]==[r["digest"] for r in b]
    assert sum(v["phrases"] for q in a for v in q["counts"])==175210
    assert sum(v["phrases"] for q in b for v in q["counts"])==22743
    assert sum(v["pool"] for q in a for v in q["counts"])==478046
    assert sum(v["pool"] for q in b for v in q["counts"])==325579

def test_singing_prefilter_repeated_warm_measurements_p363():
    w=json.loads((DOCS/"singing-prefilter-warm-p363.json").read_text())
    assert w["order"]==[["baseline","candidate"],["candidate","baseline"],["baseline","candidate"]]
    assert len(w["rows"])==6
    for r in w["rows"]:
        assert len(r["trials"])==2
        assert all(t["summary"]["completed"]==10 and not t["summary"]["errors_or_timeouts"] for t in r["trials"])
    a=w["totals"]["baseline"]["phone/"]["typical_nonempty"]
    b=w["totals"]["candidate"]["phone/"]["typical_nonempty"]
    assert a["count"]==b["count"]==30
    assert (a["median_ms"],b["median_ms"])==(996.45,683.9)
    assert (a["p95_ms"],b["p95_ms"])==(1796.3,1199.2)
    assert (a["frame_proxy_p95_ms"],b["frame_proxy_p95_ms"])==(1818,1236.6)
    assert a["over_100_ms"]==b["over_100_ms"]==30
    pairs={}
    for r in w["rows"]:
        pairs.setdefault(r["pair"],{})[r["variant"]]=next(t["summary"]["typical_nonempty"] for t in r["trials"] if t["format"]=="phone/")
    assert all(p["candidate"][k]<p["baseline"][k] for p in pairs.values() for k in ("median_ms","p95_ms","frame_proxy_p95_ms"))
