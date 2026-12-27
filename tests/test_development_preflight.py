"""Preflight checks are fail-closed, with no repository or network writes."""
import copy
import json
from pathlib import Path
import pytest
from tools.check_development_preflight import validate, DEV_REF, PROTECTED, identity_digest

DOCS=Path(__file__).resolve().parents[1]/"docs"

@pytest.fixture
def observed_preflight():
    return json.loads((DOCS/"development-preflight-p332.json").read_text())

def test_actual_initial_preflight_p332(observed_preflight):
    d=observed_preflight
    assert d["checked"]==434 and d["open"]==75
    assert d["open_target_ids"]==["16.1"]
    assert all(validate(d,226,d["head"]).values())
    assert d["checks"]==validate(d,226,d["head"])
    assert len(d["head"])==len(d["tree"])==40
    assert len(d["inspected"])==4
    assert identity_digest((DOCS/"directive-checklist.md").read_text())[0]==d["identity_sha256"]

@pytest.mark.parametrize("field,value,expected",[
    ("origin","https://github.com/example/wrong.git","correct_repository"),
    ("branch","main","correct_branch"),
    ("dirty"," M some-source.js","clean_checkout"),
    ("head","0"*40,"exact_remote_development"),
    ("identity_sha256","bad","checklist_identity"),
    ("queue",1,"expected_queue"),
    ("open_target_ids",[],"target_open"),
    ("inspected",[{"tracked":False,"bytes":1}],"inspected_files_tracked"),
])
def test_preflight_rejects_wrong_snapshot_p332(observed_preflight,field,value,expected):
    d=copy.deepcopy(observed_preflight);d[field]=value
    with pytest.raises(ValueError,match=expected):
        validate(d,226,observed_preflight["head"])

@pytest.mark.parametrize("ref",[DEV_REF,*PROTECTED])
def test_preflight_rejects_changed_remote_refs_p332(observed_preflight,ref):
    d=copy.deepcopy(observed_preflight);d["remote"][ref]="0"*40
    with pytest.raises(ValueError,match="exact_remote_development|unchanged_protected_refs"):
        validate(d,226,d["head"])

def test_preflight_rejects_unexpected_head_p332(observed_preflight):
    with pytest.raises(ValueError,match="expected_head"):
        validate(observed_preflight,226,"0"*40)
