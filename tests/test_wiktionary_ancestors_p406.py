"""Reconcile published candidate chains against P291/P399 and every new parent."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SIDECAR = DOCS / "wiktionary-ancestors-p406"
REPORT = json.loads((DOCS / "wiktionary-ancestors-p406.json").read_text())


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_ancestor_candidate_ledger_is_complete_and_hash_exact():
    reference = DOCS / "wiktionary-reference-p291.tsv"
    assert hashlib.sha256(reference.read_bytes()).hexdigest() == REPORT["reference_sha256"]
    old = rows(reference)
    chronology = [
        row for path in sorted((DOCS / "wiktionary-chronology-p399").glob("*.tsv"))
        for row in rows(path)
    ]
    assert len(old) == len(chronology) == 13145
    mapping = {}
    later = set()
    for ordinal, (src, observed) in enumerate(zip(old, chronology), 1):
        assert int(observed["reference_row"]) == ordinal
        assert src["revisionid"] == observed["revisionid"]
        if not src["revisionid"]:
            continue
        rid = src["revisionid"]
        metadata = (src["pageid"], src["current_title"],
                    observed["observed_revision_timestamp"],
                    observed["observed_parent_revisionid"])
        assert rid not in mapping or mapping[rid] == metadata
        mapping[rid] = metadata
        if observed["chronology_status"] == "later_than_first_commit":
            later.add(rid)
    assert len(mapping) == 13144
    assert len(later) == 3103
    initial_ids = set(mapping)
    candidates = []
    for part in REPORT["parts"]:
        path = SIDECAR / part["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == part["sha256"]
        entries = rows(path)
        assert len(entries) == part["row_count"]
        if path.name.startswith("ancestor-metadata"):
            for row in entries:
                rid = row["revisionid"]
                assert rid not in mapping
                mapping[rid] = (row["pageid"], row["title"], row["timestamp"], row["parentid"])
        else:
            assert part["first_row"] == len(candidates) + 1
            candidates.extend(entries)
    assert len(set(mapping) - initial_ids) == REPORT["new_observed_revision_ids"] == 4961
    assert len(candidates) == len(later)
    assert {row["current_revisionid"] for row in candidates} == later
    cutoff = REPORT["cutoff"]
    used = set()
    for row in candidates:
        origin = row["current_revisionid"]
        assert row["status"] == "candidate_at_or_before_cutoff"
        assert not row["unresolved_next"]
        # Reconstruct without trusting the recorded path or terminal ID.
        trace = [origin]
        while mapping[trace[-1]][2] > cutoff:
            parent = mapping[trace[-1]][3]
            assert parent in mapping and parent not in trace
            assert mapping[parent][:2] == mapping[origin][:2]
            assert mapping[parent][2] <= mapping[trace[-1]][2]
            trace.append(parent)
        assert trace == row["chain"].split("|")
        assert row["candidate_revisionid"] == trace[-1]
        assert row["candidate_timestamp"] == mapping[trace[-1]][2]
        assert mapping[trace[-2]][2] > cutoff >= mapping[trace[-1]][2]
        used.update(trace)
    assert len(used) == REPORT["used_revision_ids"] == 8064
    assert max(len(row["chain"].split("|")) for row in candidates) == REPORT["chain_length_max"] == 14
    assert REPORT["missing_ids"] == []
    assert REPORT["statuses"] == {"candidate_at_or_before_cutoff": 3103}
    assert len(REPORT["capture_sha256"]) == 109
    assert "does not" in REPORT["limitation"] or "not inferred" in REPORT["limitation"]
