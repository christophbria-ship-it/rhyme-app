import json
from pathlib import Path
import pytest
from tools.audit_hosted_ledger import validate_ledger, RUN_URL

DATA=Path(__file__).resolve().parents[1]/"docs/hosted-acceptance-ledger-p124-p173.json"


def fixture():
    rows=[
        {"checkpoint":1,"commit":"a","run_id":101,"url":RUN_URL+"101","status":"completed","conclusion":"success"},
        {"checkpoint":2,"commit":"b","run_id":102,"url":RUN_URL+"102","status":"completed","conclusion":"failure",
         "failed_steps":["Test"],"failed_tests":["test_regression"],"reported_counts":"1 failed, 6 passed","timeout":False},
        {"checkpoint":3,"commit":"c","run_id":103,"url":RUN_URL+"103","status":"in_progress","conclusion":None},
    ]
    return {"first_checkpoint":1,"last_checkpoint":3,"records":rows},{1:"a",2:"b",3:"c"}


def test_ledger_reports_complete_denominator_and_non_passes():
    data,commits=fixture()
    assert validate_ledger(data,commits)=={"checkpoints":3,"success":1,"non_success":1,"incomplete":1}
    data=json.loads(DATA.read_text())
    index={r["checkpoint"]:r["commit"] for r in data["records"]}
    assert validate_ledger(data,index)=={"checkpoints":50,"success":29,"non_success":17,"incomplete":4}


@pytest.mark.parametrize("mutate,reason", [
    (lambda x: x["records"].pop(1),"Missing, duplicate or unordered"),
    (lambda x: x["records"][2].update(conclusion="success"),"Incomplete run"),
    (lambda x: x["records"][1].update(conclusion="success"),"Successful run contains adverse"),
    (lambda x: x["records"][1].update(failed_tests=[],reported_counts=None,timeout=False),"Missing adverse"),
    (lambda x: x["records"][0].update(commit="wrong"),"Commit mismatch"),
    (lambda x: x["records"][2].update(run_id=101,url=RUN_URL+"101"),"Duplicate run"),
])
def test_ledger_cannot_hide_or_relabel_adverse_result(mutate,reason):
    data,commits=fixture()
    mutate(data)
    with pytest.raises(ValueError,match=reason):
        validate_ledger(data,commits)
