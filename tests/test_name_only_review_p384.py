"""Preserve the exact historical query chain after independently reviewed names."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def load(name):
    return json.loads((DOCS / name).read_text())


def test_p384_exact_additions_and_unchanged_queries():
    ledger = load("name-only-review-p384.json")
    previous = load("name-only-review-p354.json")["cases"]
    reviewed = load("lexical-quality-sources-p378.json")["entries"]
    key = "five|named:forget"
    assert ledger["cases"]["primary"] == ledger["cases"]["phone/"]
    for scope, cases in ledger["cases"].items():
        assert set(cases) == {key}
        case = cases[key]
        prior = previous[scope][key]
        assert case["old_five_js"] == prior["new_five_js"]
        assert case["before"] == prior["after"] == 153
        assert case["after"] == 156
        assert {r["five"][0] for r in case["added"]} == {"jeanette", "lynette", "yvette"}
        assert all(reviewed[r["five"][0]]["names_only"] and r["five"][1] == 100
                   for r in case["added"])
        assert sorted(case["order"]+[r["index"] for r in case["added"]]) == list(range(156))
        assert set(ledger["unchanged"][scope]) == {
            "five|"+mode+":"+q for mode in ("strict","named")
            for q in ("forget","orange","purple","silver","month")
        } - {key}
