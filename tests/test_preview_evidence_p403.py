"""Private preview acceptance evidence, not a physical-phone check."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_p403_exact_owner_preview_evidence():
    p=json.loads((ROOT/"docs/private-preview-p395.json").read_text())
    c=p["hosted_checks"]
    assert c["total"]==sum(c[k] for k in ("core","offline_browser","server_browser","worker"))==1391
    assert c["stress"]=="passed"
    a=p["assets"]
    assert a["old_match"] and len(a["before"])==len(a["after"])==p["archive_product_assets"]==286
    assert a["before"].keys()==a["after"].keys()
    assert sorted(k for k in a["before"] if a["before"][k]!=a["after"][k])==a["changed"]
    assert len(a["changed"])==26
    for scope in ("","phone/"):
        k=scope+"config.js"
        assert a["before"][k]==a["after"][k]==p["ai_config_sha256"]
    site=p["native_site"]
    assert site["deployment"]["status"]=="succeeded" and site["site"]["version"]==6
    assert site["site"]["role"]=="owner" and site["site"]["policy"]=={
        "allowed":1,"users":[{"role":"owner"}],"editors":0,"groups":0,"external":0}
    assert p["cors_options_status"]=={"private_origin":204,"public_origin":204,"unrelated_origin":403}
    assert not p["physical_device_tested"] and p["paid_calls"]==0


def test_p403_both_definition_cache_migrations():
    p=json.loads((ROOT/"docs/private-preview-p395.json").read_text())
    for mode,rows in p["migration"].items():
        assert len(rows)==4 and {(x["scope"],x["trial"]) for x in rows}=={
            ("root",1),("phone/",1),("root",2),("phone/",2)}
        for x in rows:
            assert len(x["steps"])==5 and all(s["ok"] for s in x["steps"]) and not x["page_errors"]
            for k in ("words-1.json","lex.json"):
                assert x["changed_assets_before"][k]!=x["changed_assets_after"][k]
            if mode=="changed_b_definition":
                assert x["definition_before"]!=x["expected_definition"]==x["definition_refetched"]
            else:
                assert x["definition_before"]==x["definition_after"]==x["expected_definition"]
