"""Verify real failed-phrase dependency evidence, not subjective acceptance."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_no_vowel_phrase_evidence_p360():
    d=json.loads((DOCS/"no-vowel-phrase-p360.json").read_text())
    assert d["data_assets_unchanged"]=={"primary":121,"phone":121}
    a,b=({r["scope"]:r for r in d[v]} for v in ("baseline","candidate"))
    assert set(a)==set(b)=={"primary","phone/"}
    for k in a:
        x,y=a[k],b[k]
        assert x["initial_attempts"]==y["initial_attempts"]==1
        assert (x["after_direct"],x["after_combined"],x["ui"]["attempts"])==(5,6,7)
        assert (y["after_direct"],y["after_combined"],y["ui"]["attempts"])==(1,1,1)
        assert x["ui"]["retry"]==1 and y["ui"]["retry"]==0
        assert "Phrases unavailable" in x["ui"]["status"] and "Phrases unavailable" not in y["ui"]["status"]
        assert all(r["phraseError"] and not r["count"] for r in x["cases"])
        assert all(not r["phraseError"] and not r["count"] for r in y["cases"])
        assert len(x["combined"]["related"])==24 and x["combined"]["related"]==y["combined"]["related"]
        assert not y["combined"]["phraseError"] and not y["combined"]["sound"]
        assert y["eligible"]==x["eligible"]=={"phraseError":True,"count":255}
        assert x["recovery"]==y["recovery"] and y["recovery"]["count"]==284 and not y["recovery"]["phraseError"]
    assert a["primary"]["recovery"]==a["phone/"]["recovery"]
    m=d["unaffected_matrix"]
    assert m["cases"]==m["exact"]==152 and m["rows_each"]==208365
    assert m["prior_sha256"]==m["current_sha256"]
