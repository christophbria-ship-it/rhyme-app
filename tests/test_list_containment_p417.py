"""Preserve the full adverse tier-level containment measurements."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_list_containment_p417_rejected_with_exact_order():
    proof = json.loads((ROOT / "docs/list-containment-p417.json").read_text())
    assert len(proof["pairs"]) == 8
    assert all(x["expectedRows"] == 1646 and x["sticky"] and not x["overflow"] for x in proof["pairs"])
    for x in proof["pairs"]:
        assert x["down"]["finalRows"] == x["up"]["finalRows"] == 1646
    for pair in (1,2):
        compact = {x["variant"]:x for x in proof["pairs"] if x["pair"] == pair and x["scope"] == "phone/"}
        assert compact["after"]["down"]["p95FrameMs"] > compact["before"]["down"]["p95FrameMs"]
    primary2 = {x["variant"]:x for x in proof["pairs"] if x["pair"] == 2 and x["scope"] == "primary"}
    assert primary2["after"]["down"]["maxFrameMs"] > primary2["before"]["down"]["maxFrameMs"]
    assert proof["restoration_assets"] == 286 and proof["restoration_exact"]
