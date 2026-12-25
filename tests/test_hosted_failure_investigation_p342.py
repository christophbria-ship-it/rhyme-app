"""Historical failure investigation is distinct from proving each underlying root."""
import collections
import json
from pathlib import Path

DOCS=Path(__file__).resolve().parents[1]/"docs"


def test_complete_observed_failure_investigation():
    d=json.loads((DOCS/"hosted-failure-investigation-p342.json").read_text())
    assert d["parent"]=="64a0c271145c77376e077a0985d76db43b1fceb3"
    assert d["snapshot_total"]==len(d["snapshot_runs"])==352
    assert len({x[0] for x in d["snapshot_runs"]})==352
    assert d["status_counts"]=={"success":249,"failure":98,"in_progress":5}
    rows=d["failed_runs"]
    assert len(rows)==98 and {x["run"] for x in rows}=={r[0] for r in d["snapshot_runs"] if r[4]=="failure"}
    assert all(r["log_bytes"]>0 and r["failed_steps"] and r["review"] for r in rows)
    assert collections.Counter(r["category"] for r in rows)==d["failed_categories"]=={"shared-build":2,"regression":84,"stage-timeout":6,"pwa-harness":5,"stress-http500":1}
    assert {f for r in rows for f in r["families"]}==set(d["families"])
    assert len(d["families"])==d["current_original_family_count"]==31
    assert d["current_static_pass"]==61 and d["current_server_pass"]==12
    assert set(d["still_open_original_root_ids"])=={51759961809,51763444466,51607859606}
    assert d["empty_defaults_individually_investigated"]==419
    assert d["all_recovered_at_least_one_opt_in"] and not d["physical_signoff"]
