"""Real service-worker serial-transfer evidence, not a handset certification."""
import json
from pathlib import Path
DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_worker_sequential_association_evidence_p357():
    d=json.loads((DOCS/"worker-sequential-associations-p357.json").read_text())
    assert d["link_bytes_per_second"]==65536
    assert d["scope"]=="actual controlled Chromium with local server pacing; not physical cellular or spoken acceptance"
    rows=d["final"]
    assert len(rows)==12
    for offset in range(0,12,4):
        group=rows[offset:offset+4]
        assert [(r["scope"],r["slow"]) for r in group]==[
            ("primary",False),("phone/",False),("primary",True),("phone/",True)]
        for r in group:
            assert r["controller"]=="sw.js"
            assert r["offline_hint"]=={"online":False,"controlled":True}
            assert r["offline_confirmed"] and r["uncached_unavailable"]
            assert not r["offline_transfers"] and not r["external"] and not r["errors"]
            assert [q["query"] for q in r["queries"]]==["forget","love","night","time"]
            assert [q["row_count"] for q in r["queries"]]==[24,24,16,24]
            assert [len(q["transfers"]) for q in r["queries"]]==[4,4,3,0]
            assert [q["digest"] for q in r["queries"]]==[q["digest"] for q in r["offline_queries"]]
            transfers=[t for q in r["queries"] for t in q["transfers"]]
            assert len(transfers)==len(r["cache"])==11
            assert sum(t["bytes"] for t in transfers)==2160247
            for t in transfers:
                assert not t["error"] and t["bytes"]==t["expected"]
                assert r["cache"][t["asset"]]=={"expected":t["bytes"],"bytes":t["bytes"],"verified":True}
            if r["slow"]:
                # Aggregate real wire time must demonstrate a genuinely paced
                # transfer, not just a simulated slow network label.
                assert sum(q["seconds"] for q in r["queries"])>=2160247/65536
        for a,b in zip(group[:2],group[2:]):
            assert a["cache"]==b["cache"]
            assert [q["digest"] for q in a["queries"]]==[q["digest"] for q in b["queries"]]
