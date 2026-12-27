"""Preserve the actual previously missed hosted keyboard failure and correction evidence."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_diagnostics_keyboard_p364_evidence():
    d=json.loads((DOCS/"diagnostics-keyboard-p364.json").read_text())
    assert d["hosted_failure"]["run"]==51794491227
    assert d["hosted_failure"]["job"]==160123226042
    assert sum(s.startswith("FAILED tests/test_static.py") for s in d["current_local_failures"])==8
    assert d["data_assets_unchanged"]=={"primary":121,"phone":121}
    repeated=d["same_failure_subsequent_hosted_runs"]
    assert [r["run_id"] for r in repeated]==[51795214305,51796083625,51796613842]
    assert all(sum("FAILED tests/test_static.py" in line for line in r["failures"])==8 for r in repeated)
    cases={(f,w,s) for f in ("primary","phone/") for w in (320,360)
           for s in ("start","opened","unknown-with-bank")}
    a,b=({(x["format"],x["width"],x["state"]):x for x in d["captures"][k]} for k in ("baseline","candidate"))
    assert set(a)==set(b)==cases
    for key in cases:
        old,new=a[key],b[key]
        assert old["firstTab"]=={"id":"","tag":"SUMMARY","insideRhymes":False,"parent":"devicePanel"}
        assert new["firstTab"]["id"]=="q" and new["firstTab"]["insideRhymes"]
        assert all(not x["overflow"] and x["bankCount"]=="10" and x["scrollY"]==0 and len(x["sha256"])==64 for x in (old,new))
        assert 0<=new["summary"]["top"]<new["summary"]["bottom"]<=new["viewport"]
        assert new["summary"]["height"]>=48
        if key[-1]=="unknown-with-bank":
            assert new["rows"]==old["rows"]==0
            assert new["status"]["bottom"]<=new["viewport"] and new["status"]["bottom"]<=new["bank"]["top"]
        else:
            assert new["rows"]==old["rows"]==32
        if key[-1]=="opened":
            assert new["diagnosticsOpen"] and old["diagnosticsOpen"]
