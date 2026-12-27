"""Retain complete rejected trial evidence, not a faster microbenchmark claim."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_p412_stress_pattern_exact_trial_and_adverse_outcome():
    micro=json.loads((DOCS/"stress-pattern-micro-p412.json").read_text())
    for r in micro.values():
        assert r["pronunciations"]==260863 and r["synthetic"]==8
        assert r["hashes"]["baseline"]==r["hashes"]["candidate"]
        assert len(r["results"])==12 and len({x["checksum"] for x in r["results"]})==1
    trial=json.loads((DOCS/"stress-pattern-paired-p412.json").read_text())
    assert len(trial)==12
    for fmt in ("primary","phone/"):
        for pair in (1,2,3):
            a,b=[next(r["data"] for r in trial if (r["format"],r["pair"],r["variant"])==(fmt,pair,v)) for v in ("baseline","candidate")]
            assert len(a)==len(b)==41
            assert [{k:v for k,v in x.items() if k!="ms"} for x in a]==[{k:v for k,v in x.items() if k!="ms"} for x in b]
            if fmt=="primary":
                assert sum(c["ms"] for c in b)>sum(c["ms"] for c in a)
