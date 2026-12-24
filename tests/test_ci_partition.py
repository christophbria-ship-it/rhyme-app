import pytest
from tools.audit_ci_partition import verify, verify_workflow_commands, ROOT


def test_partition_accepts_exact_collection():
    assert verify(["a","b","c"],{"core":["a"],"browser":["b","c"]})=={"core":1,"browser":2}


@pytest.mark.parametrize("groups",[
    {"core":["a"],"browser":["b"]},
    {"core":["a"],"browser":["a","b","c"]},
    {"core":["a"],"browser":["b","c","d"]},
])
def test_partition_rejects_missing_duplicate_or_extra(groups):
    with pytest.raises(ValueError,match="Partition mismatch"):
        verify(["a","b","c"],groups)

def test_workflow_commands_match_partition():
    verify_workflow_commands((ROOT/".github/workflows/test.yml").read_text())


def test_workflow_changed_command_is_rejected():
    workflow=(ROOT/".github/workflows/test.yml").read_text()
    with pytest.raises(ValueError,match="Workflow pytest stages"):
        verify_workflow_commands(workflow.replace("run: python -m pytest -v tests/test_ui.py",
                                                  "run: python -m pytest -v tests/test_ui.py -k xyz"))
