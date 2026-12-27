"""Reconcile historical candidate evidence without reproducing retrieved source text."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EVIDENCE = DOCS / "wiktionary-historical-content-p428"


def read_tsv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def sha(value):
    return hashlib.sha256(value).hexdigest()


def test_historical_candidate_content_evidence_identity_and_packets():
    references = {r["revisionid"]: r for r in read_tsv(DOCS / "wiktionary-reference-p291.tsv") if r["revisionid"]}
    ancestor = []
    for file in sorted((DOCS / "wiktionary-ancestors-p406").glob("ancestor-candidates-*.tsv")):
        ancestor.extend(read_tsv(file))
    assert len(ancestor) == 3103
    report = json.loads((DOCS / "wiktionary-historical-content-p428.json").read_text())
    assert report["candidates"] == len(ancestor)
    records = {}
    for part in report["parts"]:
        path = EVIDENCE / part["file"]
        assert sha(path.read_bytes()) == part["sha256"]
        rows = read_tsv(path)
        assert len(rows) == part["count"]
        for row in rows:
            assert set(row) == {"current_revisionid","candidate_revisionid","pageid","candidate_timestamp",
                                "current_category_codes","status","english_section","lexical_headings",
                                "markers","explicit_verb_phrase","content_sha256"}
            for key in ("english_section", "explicit_verb_phrase"):
                assert row[key] in ("True", "False")
                row[key] = row[key] == "True"
            key = row["current_revisionid"]
            assert key not in records
            records[key] = row
    assert len(records) == len(ancestor)
    sample=json.loads((EVIDENCE/"sample-repeat.json").read_text())
    assert sample["count"]==len(sample["repeat"])==24
    by_candidate={r["candidate_revisionid"]:r for r in records.values()}
    for repeat in sample["repeat"]:
        current=by_candidate[repeat["candidate_revisionid"]]
        assert all(current[k]==v for k,v in repeat.items())
    for old in ancestor:
        r = records[old["current_revisionid"]]
        ref = references[r["current_revisionid"]]
        assert r["candidate_revisionid"] == old["candidate_revisionid"]
        assert r["candidate_timestamp"] == old["candidate_timestamp"]
        assert r["pageid"] == ref["pageid"] and r["current_category_codes"] == ref["current_category_codes"]
        assert set(r["markers"]) <= set("IVPS")
        if r["status"] == "content retrieved":
            assert len(r["content_sha256"]) == 64 and int(r["content_sha256"], 16) >= 0
        else:
            assert not r["content_sha256"] and not r["english_section"] and not r["markers"]
    assert dict(Counter(r["status"] for r in records.values())) == report["statuses"]
    assert sum(r["english_section"] for r in records.values()) == report["english_section"]
    assert sum(bool(r["lexical_headings"]) for r in records.values()) == report["lexical_heading"]
    assert len(report["batch_ledger"]) == 78
    for i, packet in enumerate(report["batch_ledger"]):
        group = ancestor[i*40:i*40+40]
        rows = sorted((records[r["current_revisionid"]] for r in group), key=lambda r: int(r["current_revisionid"]))
        assert packet["batch"] == i+1 and packet["requested"] == packet["rows"] == len(rows)
        assert len(packet["response_sha256"]) == 64
        reconstructed = json.dumps({"response_sha256": packet["response_sha256"], "rows":rows},
                                   ensure_ascii=False,separators=(",",":"))+"\n"
        assert sha(reconstructed.encode()) == packet["retained_packet_sha256"]


def test_historical_candidate_content_marker_counts_are_not_license_clearance():
    report = json.loads((DOCS / "wiktionary-historical-content-p428.json").read_text())
    rows = []
    for p in report["parts"]:
        rows.extend(read_tsv(EVIDENCE / p["file"]))
    cohorts = report["markers_by_current_cohort"]
    for code, counts in cohorts.items():
        c = [r for r in rows if r["current_category_codes"] == code]
        assert len(c) == counts["rows"]
        assert sum(r["english_section"] == "True" for r in c) == counts["english_section"]
        assert sum(bool(r["lexical_headings"]) for r in c) == counts["any_lexical_heading"]
        assert sum(bool(code) and set(code) <= set(r["markers"]) for r in c) == counts["all_current_codes_supported_by_markers"]
        for k, flag in (("explicit_idiom","I"),("verb_or_phrase_heading","V"),
                        ("proverb_heading","P"),("explicit_simile","S")):
            assert sum(flag in r["markers"] for r in c) == counts[k]
        assert sum(r["explicit_verb_phrase"] == "True" for r in c) == counts["explicit_verb_phrase"]
    assert "not proof of the original scrape inputs" in report["limitation"]
    assert "No clearance" in report["limitation"]
