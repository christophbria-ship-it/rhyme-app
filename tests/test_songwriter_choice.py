import copy

import pytest

from tools.evaluate_songwriter_choice import ROOT, comparison, counts, evidence


def test_choice_comparison_preserves_unknown_and_mixed_observations():
    ledger=evidence(ROOT/"docs/competitor-criteria-p179.json")
    summary=comparison(ledger)
    assert summary["RhymeZone"]["native_exact"]["found"]==18
    assert summary["Rhymer"]["native_exact"]["found"]==18
    assert summary["RapPad"]["listed"]["found"]==16
    assert summary["RapPad"]["native_exact"]["unmeasured"]==18
    assert summary["MasterWriter"]["listed"]["unmeasured"]==18
    assert summary["RhymeBrain"]["native_exact"]["missed"]==18
    broken=copy.deepcopy(ledger)
    broken["competitors"]["RapPad"]["native_exact"]["unmeasured"]=0
    with pytest.raises(ValueError):
        comparison(broken)


def test_review_summary_does_not_hide_failures_or_missing_workflows():
    review=evidence(ROOT/"docs/frustration-review-p243.json")
    key="corrected_workflow"
    assert counts(review,key,"external_requests","page_errors")=={
        "contexts":6,"passed":36,"total":36,"external_requests":0,"page_errors":0}
    review[key][0]["tasks"][0]["passed"]=False
    review[key][1]["external_requests"].append("https://example.invalid")
    summary=counts(review,key,"external_requests","page_errors")
    assert summary["passed"]==35 and summary["total"]==36 and summary["external_requests"]==1
    review[key][0]["tasks"].pop()
    with pytest.raises(ValueError):
        counts(review,key,"external_requests","page_errors")


def test_choice_rejects_duplicate_context_even_when_total_stays_six():
    review=evidence(ROOT/"docs/frustration-review-p243.json")
    review["corrected_workflow"][-1]=review["corrected_workflow"][0]
    with pytest.raises(ValueError):
        counts(review,"corrected_workflow","external_requests","page_errors")
