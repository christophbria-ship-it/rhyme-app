"""Retain complete parity manifests and isolated optional-reading delta evidence."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_drop_reading_parity_p358_evidence():
    d=json.loads((DOCS/"drop-reading-parity-p358.json").read_text())
    assert d["data_assets_unchanged"]=={"primary":121,"phone":121}
    assert d["primary_generated_files_unchanged"]
    matrix=d["matrix"]
    assert len(matrix)==152
    assert sum(c["count"] for c in matrix)==208365
    assert all(c["before_primary"]==c["before_phone"]==c["after_primary"]==c["after_phone"] for c in matrix)
    dropped=d["dropped_cases"]
    assert len(dropped)==32 and sum(c["count"] for c in dropped)==1879
    assert all(c["before_primary"]==c["after_primary"]==c["after_phone"] for c in dropped)
    assert sum(c["before_primary"]!=c["before_phone"] for c in dropped)==16
    assert all(c["before_primary"]==c["before_phone"] and not c["changes"]
               for c in dropped if "pron" in c["options"])
    changes=[r for c in dropped for r in c["changes"]]
    assert len(changes)==712
    penalties=[r for r in changes if r["before"][18]!=r["after"][18]]
    assert len(penalties)==710
    for r in penalties:
        a,b=r["before"],r["after"]
        assert a[18]=="" and b[18] in {"T","D","G"}
        assert abs(a[2]-b[2]-3)<1e-8
        assert all(x==y for i,(x,y) in enumerate(zip(a,b,strict=True)) if i not in (2,18))
    alternate=[r for r in changes if r not in penalties]
    assert len(alternate)==2
    for r in alternate:
        a,b=r["before"],r["after"]
        assert a[0]==b[0]=="dong" and a[2]==b[2]
        assert all(x==y for i,(x,y) in enumerate(zip(a,b,strict=True)) if i not in (4,5,6,19))
