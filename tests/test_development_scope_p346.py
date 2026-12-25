"""Verify scoped repository evidence without claiming unknown paid-account usage."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_current_no_purchase_scope_evidence():
    d=json.loads((DOCS/"development-scope-p346.json").read_text())
    assert d["base_before_takeover_commits"]=="0371514db13a0d8517ab0a801312b1197b6b5408"
    assert d["head"]=="52b445e42757b833ac02f9bdeaa5b64bb1ddb648"
    assert d["first_parent_commits"]==238
    assert d["public_repo"]=={"full_name":"christophbria-ship-it/rhyme-app","private":False,"visibility":"public","default_branch":"main"}
    assert d["deployment_config_diff"]==["A\t.github/workflows/pwa-installability.yml","M\t.github/workflows/test.yml"]
    assert set(d["unchanged_config_blobs"])=={".github/workflows/pages.yml","worker/wrangler.toml"}
    assert all(d["checks"].values())
    assert d["protected_refs"]["refs/heads/main"]=="337dbdcb60e9bf35647c104a1053b53c0a4304b2"
    assert d["protected_refs"]["refs/heads/preview/chris-p199-20261224"]=="23d3c6f89ed4a6ef804c14033df16d912b19ae16"
    assert d["no_purchase_or_paid_service_order_by_dot"]
    assert d["no_person_directed_third_party_messages_for_project_by_dot"]
    assert "not a claim" in d["explicit_limitations"]
