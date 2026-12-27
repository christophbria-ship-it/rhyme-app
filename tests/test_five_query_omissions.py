"""Exact bounded five-query omission deltas, source-reviewed only."""
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"
ADDED={"unmet","unset","luncheonette","nyet","charrette","charette","vedette","falconet","piquette","rillette","piquet"}


def test_five_query_omission_evidence_p318():
    old=json.loads((DOCS/"five-query-omissions-before-p318.json").read_text())
    new=json.loads((DOCS/"five-query-omissions-after-p318.json").read_text())
    for scope in ("primary","phone/"):
        for mode,count in (("strict",111),("named",124)):
            for query,a in old[scope][mode].items():
                b=new[scope][mode][query]
                if query=="forget":
                    assert len(a)==count and len(b)==count+11
                    assert {r[0] for r in b}-{r[0] for r in a}==ADDED
                    retained=[row for row in b if row[0] not in ADDED]
                    assert {row[0]:row for row in retained}=={row[0]:row for row in a}
                    assert [row for row in retained if " " not in row[0]]==[row for row in a if " " not in row[0]]
                    # Diversity ordering interleaves the existing phrases differently
                    # once new verified words enter the result set. Preserve the
                    # complete before/after rows and the measured position changes.
                    changed=sum(x!=y for x,y in zip(a,retained))
                    assert changed=={("primary","strict"):41,("phone/","strict"):42,("primary","named"):57,("phone/","named"):57}[scope,mode]
                else:assert b==a
        for word in ADDED:
            r=new[scope]["entries"][word]
            assert r["record"]["conf"]=="dict" and r["record"]["pos"] and r["reverseForget"]
        for word in set(old[scope]["entries"])-ADDED:
            assert old[scope]["entries"][word]==new[scope]["entries"][word]
