"""Version-history audit fail-closed behavior without mutating the repository."""
import pytest
from tools.audit_version_history import audit_versions, parse_checklist


def test_retained_requirements_and_reopened_history():
    versions=[
        ("first","- [x] 1.1 Keep history\n- [ ] 1.2 Test"),
        ("second","- [ ] 1.1 Keep history · Reopened after failure\n- [x] 1.2 Test\n- [ ] 1.3 Backup"),
        ("third","- [x] 1.1 Keep history · **P3**\n- [x] 1.2 Test\n- [ ] 1.3 Backup"),
    ]
    report=audit_versions(versions)
    assert report["revisions"]==3 and report["added"]==1
    assert report["first"]["checked"]==1 and report["latest"]["checked"]==2
    assert report["reopened"]==[{"commit":"second","requirements":["1.1"]}]
    assert report["removed"]==report["duplicate_ids"]==report["changed_wording"]==0


@pytest.mark.parametrize("text,error", [
    ("- [x] 1.1 Keep history\n- [ ] 1.1 Duplicate","Duplicate requirement"),
    ("- [x] Keep history","Malformed checklist entry"),
    ("notes only","No checklist requirements"),
])
def test_malformed_or_duplicate_requirements_fail_closed(text,error):
    with pytest.raises(ValueError,match=error):
        parse_checklist(text)


@pytest.mark.parametrize("replacement,error", [
    ("- [x] 1.2 Test","removed requirements"),
    ("- [x] 1.1 Skip history\n- [ ] 1.2 Test","changed requirement wording"),
])
def test_deletions_and_changed_wording_fail_closed(replacement,error):
    with pytest.raises(ValueError,match=error):
        audit_versions([("first","- [x] 1.1 Keep history\n- [ ] 1.2 Test"),("second",replacement)])
