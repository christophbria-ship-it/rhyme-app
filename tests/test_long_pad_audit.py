from tools.audit_long_pad import COMMON,EDITED,BOUNDARY,LONG,MID,metrics


def test_fixed_pad_workloads_hit_documented_sizes():
    assert len(COMMON.split("\n"))==len(EDITED.split("\n"))==2000
    assert len(COMMON)<10000 and EDITED==COMMON[:MID]+"cat"+COMMON[MID+2:]
    assert len(BOUNDARY)==60000 and len(BOUNDARY.split("\n"))==2000
    assert len(LONG)==9999 and "\n" not in LONG


def test_timing_summary_retains_tail_and_empty():
    assert metrics([5,10,200])=={"count":3,"median":10,"p95":200,"maximum":200}
    assert metrics([])["p95"] is None
