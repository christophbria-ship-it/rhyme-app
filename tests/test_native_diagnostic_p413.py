"""Native diagnostic capture and exact upgrade evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_native_diagnostic_exact_upgrade_evidence():
    assert (ROOT / "static/device.js").read_bytes() == (ROOT / "phone/static/device.js").read_bytes()
    assets = json.loads((ROOT / "docs/native-diagnostic-assets-p413.json").read_text())
    assert (assets["assets"], assets["unchanged"]) == (286, 278)
    assert assets["data_exact"] and assets["diagnostic_source_mirror_exact"]
    assert set(assets["changed"]) == {
        scope + name for scope in ("", "phone/")
        for name in ("index.html", "sw.js", "device.js", "songsheet.js")
    }
    results = json.loads((ROOT / "docs/native-diagnostic-migration-p413.json").read_text())
    assert len(results) == 4
    assert {(r["scope"], r["trial"]) for r in results} == {
        (scope, trial) for scope in ("root", "phone/") for trial in (1, 2)
    }
    for result in results:
        assert result["old_version"] != result["new_version"]
        assert not result["page_errors"]
        assert len(result["steps"]) == 5 and all(step["ok"] for step in result["steps"])
        scope = "" if result["scope"] == "root" else result["scope"]
        for name in ("device.js", "songsheet.js"):
            pair = assets["changed"][scope + name]
            assert result["changed_assets_before"][name] == pair["before"]
            assert result["changed_assets_after"][name] == pair["after"]
        assert result["definition_before"] == result["definition_after"] == result["expected_definition"]
