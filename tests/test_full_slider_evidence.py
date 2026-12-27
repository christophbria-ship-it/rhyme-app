"""Full integer scan: two genuine compact gaps, separate focus is intentionally independent."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_full_slider_evidence_p322():
    before=json.loads((DOCS/"slider-baseline-p322.json").read_text())["formats"]
    after=json.loads((DOCS/"slider-corrected-p322.json").read_text())
    for scope in ("primary","phone/"):
        assert len(before[scope])==len(after[scope])==6
        for a,b in zip(before[scope],after[scope]):
            assert a["word"]==b["word"] and a["options"]==b["options"]
            assert a["all_count"]==b["all_count"]
            assert [r["range"] for r in b["rows"]]==list(range(101))
            assert all(r["count"]==r["expected"] for r in b["rows"])
            assert not b["anomalies"]
            if b["options"]["focus"]!="End rhyme":
                assert all(r["count"]==b["all_count"] for r in b["rows"])
    phone={r["word"]:r for r in before["phone/"]}
    river=phone["river"]["anomaly_groups"]
    assert len(river)==1 and river[0]["ranges"]==[16,17]
    assert {tuple(r) for r in river[0]["missing"]}=={("privy",84),("divvy",84)}
    read=phone["read"]["anomaly_groups"]
    assert len(read)==1 and read[0]["ranges"]==list(range(52,60))
    assert len(read[0]["missing"])==457 and all(r[1]==48 for r in read[0]["missing"])
    assert not river[0]["extra"] and not read[0]["extra"]
