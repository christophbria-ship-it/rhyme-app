"""Paired real-browser disclosure/status measurements preserve the root-cause evidence."""
import json
from pathlib import Path
DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_diagnostics_navigation_p356_evidence():
    d = json.loads((DOCS / "diagnostics-navigation-p356.json").read_text())
    assert d["data_assets_unchanged"] == {"primary": 121, "phone": 121}
    cases = {(f,w,s) for f in ("primary", "phone/") for w in (320,360)
             for s in ("start","opened","unknown-with-bank")}
    before, after = ({(r["format"],r["width"],r["state"]): r for r in d["captures"][v]}
                     for v in ("baseline","candidate"))
    assert set(before) == set(after) == cases
    for k in cases:
        a,b=before[k],after[k]
        assert all(not r["overflow"] and r["bankCount"]=="10" and len(r["sha256"])==64 for r in (a,b))
        assert 0<=b["summary"]["top"]<b["summary"]["bottom"]<=b["viewport"]
        assert b["summary"]["height"] >= 48
        if k[-1]=="opened":
            assert a["diagnosticsOpen"] and b["diagnosticsOpen"]
            assert a["summary"]["top"]>a["viewport"] and a["rows"]>32
            assert b["rows"]==32 and b["scrollY"]==0
        if k[-1]=="unknown-with-bank":
            assert a["status"]["top"]>a["viewport"]
            assert 0<=b["status"]["top"]<b["status"]["bottom"]<=b["viewport"]
            assert b["status"]["bottom"]<=b["bank"]["top"] and a["rows"]==b["rows"]==0
