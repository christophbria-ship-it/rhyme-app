"""Preserve the actual paired browser evidence for narrow analysis labels."""
import json
from pathlib import Path
DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_pad_ending_layout_p355_evidence():
    d = json.loads((DOCS / "pad-ending-layout-p355.json").read_text())
    assert d["data_assets_unchanged"] == {"primary": 121, "phone": 121}
    captures = d["captures"]
    expected = {(v, s, w, z) for v in ("baseline", "candidate")
                for s in ("primary", "phone/")
                for w, z in ((320, 100), (320, 130), (360, 130), (412, 100))}
    assert {(c["variant"], c["scope"], c["width"], c["scale"]) for c in captures} == expected
    for c in captures:
        assert len(c["sha256"]) == 64
        assert [r["word"] for r in c["rows"]] == [
            "night", "regret", "light", "forget", "uncharacteristically"]
        if c["variant"] == "candidate":
            assert not c["overflow"]
            assert all(r["fits"] and r["height"] >= 48 - 1/1024 and
                       r["width"] >= 48 - 1/1024 for r in c["rows"])
    assert sum(not r["fits"] for c in captures if c["variant"] == "baseline"
               for r in c["rows"]) == 25
    assert d["scope"] == "actual offline Chromium geometry and screenshots; not physical A16 or eye-fatigue acceptance"
