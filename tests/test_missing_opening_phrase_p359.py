"""Record actual false retries and unchanged explicit-reading recovery."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_missing_opening_phrase_evidence_p359():
    d=json.loads((DOCS/"missing-opening-phrase-p359.json").read_text())
    assert d["primary_generated_files_unchanged"]
    assert d["data_assets_unchanged"]=={"primary":121,"phone":121}
    a,b=({(r["scope"],r["width"]):r for r in d[v]} for v in ("baseline","candidate"))
    assert set(a)==set(b)=={(f,w) for f in ("primary","phone/") for w in (320,360)}
    for k in a:
        x,y=a[k],b[k]
        assert x["initial_attempts"]==y["initial_attempts"]==1
        assert y["after_direct_attempts"]==y["ui"]["attempts"]==1
        assert y["ui"]["retry"]==0 and "Phrases unavailable" not in y["ui"]["status"]
        assert "first word" in y["ui"]["empty"] and not y["ui"]["overflow"]
        assert all(r["openingMissing"] and not r["phraseError"] and r["count"]==0 for r in y["cases"])
        if k[0]=="phone/":
            assert x["after_direct_attempts"]==8 and x["ui"]["attempts"]==9
            assert x["ui"]["retry"]==1 and "Phrases unavailable" in x["ui"]["status"]
            assert all(r["phraseError"] for r in x["cases"])
        else:
            assert x["cases"]==y["cases"]
        assert x["recovery"]["digest"]==y["recovery"]["digest"]
        assert x["recovery"]["count"]==y["recovery"]["count"]==83
        assert y["recovery"]["contains_cattle"] and not y["recovery"]["phraseError"]
