"""Keep measured primary retention and compact rejection evidence exact."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_p398_exact_paired_rank_results_and_format_decision():
    rows=json.loads((ROOT/"docs/ranking-invariant-p398.json").read_text())
    assert len(rows)==12
    compact_adverse=0
    for pair in (1,2,3):
        for fmt in ("primary","phone/"):
            before,after=[next(r for r in rows if (r["pair"],r["format"],r["variant"])==(pair,fmt,v))
                          for v in ("baseline","candidate")]
            assert before["width"]==after["width"]==360
            assert len(before["data"])==len(after["data"])==41
            for a,b in zip(before["data"],after["data"],strict=True):
                for key in ("q","o","count","sha256","phraseError"):
                    assert a[key]==b[key]
            x,y=[sum(q["ms"] for q in r["data"]) for r in (before,after)]
            if fmt=="primary":assert y<x
            else:compact_adverse+=y>x
    assert compact_adverse==2
    proof=json.loads((ROOT/"docs/ranking-invariant-assets-p398.json").read_text())
    assert proof["primary_data_exact"] and proof["compact_all_assets_exact"]
