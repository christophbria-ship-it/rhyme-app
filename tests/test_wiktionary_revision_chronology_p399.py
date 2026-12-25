"""Every recorded revision ID is accounted for without claiming original authorship."""
import csv
import hashlib
import io
import json
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_complete_p399_revision_metadata_reconstructs_reference_rows():
    proof=json.loads((ROOT/"docs/wiktionary-chronology-p399.json").read_text())
    ref=ROOT/"docs/wiktionary-reference-p291.tsv"
    assert hashlib.sha256(ref.read_bytes()).hexdigest()==proof["reference_sha256"]
    with ref.open(encoding="utf-8",newline="") as f:source=list(csv.DictReader(f,delimiter="\t"))
    assert len(source)==proof["reference_rows"]==13145
    assert len(proof["capture_hash_sha256"])==263
    assert not proof["missing_revision_ids"] and not proof["mismatches"]
    cutoff=datetime.fromisoformat(proof["commit_timestamp"])
    counts=Counter();by_phrase=defaultdict(set);ids=set();dates=[];full=[]
    for part in proof["sidecar_parts"]:
        path=ROOT/"docs/wiktionary-chronology-p399"/part["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==part["sha256"]
        with path.open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f,delimiter="\t"))
        assert len(rows)==part["row_count"] and part["first_reference_row"]==len(full)+1
        for meta in rows:
            i=int(meta["reference_row"]); assert i==len(full)+1
            row=source[i-1]; rid=row["revisionid"]
            assert meta["revisionid"]==rid
            timestamp=meta["observed_revision_timestamp"];parentid=meta["observed_parent_revisionid"]
            if rid:
                assert rid not in ids;ids.add(rid)
                assert rid.isdigit() and parentid.isdigit()
                d=datetime.fromisoformat(timestamp.replace("Z","+00:00"));dates.append(d)
                status="not_later_than_first_commit" if d<=cutoff else "later_than_first_commit"
                pid,title=row["pageid"],row["current_title"]
            else:
                assert not timestamp and not parentid
                status="no_recorded_revision";pid=title=""
            assert meta["chronology_status"]==status
            counts[status]+=1;by_phrase[row["historical_normalized_phrase"]].add(status)
            full.append({**row,"observed_revision_timestamp":timestamp,"observed_parent_revisionid":parentid,
                         "observed_pageid":pid,"observed_title":title,"chronology_status":status})
    assert len(full)==13145 and len(ids)==proof["requested_distinct_revision_ids"]==proof["observed_revision_ids"]==13144
    assert counts==proof["row_classifications"]=={"not_later_than_first_commit":10041,"later_than_first_commit":3103,"no_recorded_revision":1}
    assert len(by_phrase)==proof["distinct_normalized_phrases"]==13121
    assert Counter("|".join(sorted(v)) for v in by_phrase.values())==proof["phrase_classification_sets"]
    assert [min(dates).isoformat(),max(dates).isoformat()]==[proof["timestamp_min"],proof["timestamp_max"]]
    stream=io.StringIO(newline="")
    w=csv.DictWriter(stream,fieldnames=list(full[0]),delimiter="\t",lineterminator="\n")
    w.writeheader();w.writerows(full)
    assert hashlib.sha256(stream.getvalue().encode()).hexdigest()==proof["output_sha256"]
    assert "not proof" in proof["limitation"]
