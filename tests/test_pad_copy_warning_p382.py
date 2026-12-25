"""Guard the exact real-browser conflicting-draft copy reproduction."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_p382_reproduced_warning_and_candidate():
    e=json.loads((ROOT/"docs/pad-copy-warning-p382.json").read_text())
    assert e["data_assets_unchanged_per_format"]==121
    assert set(e["changed_assets"])=={"app.js","index.html","sw.js","phone/app.js","phone/index.html","phone/sw.js"}
    for a,b in zip(e["baseline"],e["candidate"],strict=True):
        assert a["scope"]==b["scope"]
        assert "different draft is saved" in a["before"] and a["before"]==b["before"]
        assert not a["warning_remains"] and a["after"]=="Suno copy"
        assert b["warning_remains"] and b["after"]==b["before"] and b["transfer"]=="Suno copy"
        assert a["copied"]==b["copied"]==a["visible_value"]==b["visible_value"]
        assert a["persisted"]==b["persisted"] and b["persisted"]!=b["visible_value"]
