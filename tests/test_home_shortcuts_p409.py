"""Manifest-only quick actions and exact upgrade evidence."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_home_shortcut_manifest_and_exact_upgrade_evidence():
    manifest=json.loads((ROOT/"static/manifest.webmanifest").read_text())
    assert (manifest["id"],manifest["start_url"],manifest["scope"],manifest["display"])==("./","./","./","standalone")
    assert {s["name"]:s["url"] for s in manifest["shortcuts"]}=={"Find rhymes":"./#rhymes","Lyrics pad":"./#pad"}
    assert all(s["icons"][0]["src"]=="icons/icon-192.png" for s in manifest["shortcuts"])
    assets=json.loads((ROOT/"docs/home-shortcuts-assets-p409.json").read_text())
    assert assets["assets"]==286 and assets["unchanged"]==280
    assert assets["all_data_exact"] and assets["manifest_identity_exact"]
    assert set(assets["changed"])=={s+n for s in ("","phone/") for n in ("index.html","sw.js","manifest.webmanifest")}
    result=json.loads((ROOT/"docs/home-shortcuts-migration-p409.json").read_text())
    assert {(r["scope"],r["trial"]) for r in result}=={(s,i) for s in ("root","phone/") for i in (1,2)}
    for r in result:
        assert r["old_version"]!=r["new_version"] and not r["page_errors"]
        assert len(r["steps"])==5 and all(s["ok"] for s in r["steps"])
        scope="" if r["scope"]=="root" else r["scope"]
        pair=assets["changed"][scope+"manifest.webmanifest"]
        assert r["changed_assets_before"]["manifest.webmanifest"]==pair["before"]
        assert r["changed_assets_after"]["manifest.webmanifest"]==pair["after"]
        assert r["definition_before"]==r["definition_after"]==r["expected_definition"]
