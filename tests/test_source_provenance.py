"""Pin the verified redistribution-source snapshots without network dependencies."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def test_reproducible_wordfreq_and_cmudict_provenance_p288():
    report = json.loads((ROOT / "docs/source-provenance-p288.json").read_text())
    data = ROOT / "data"
    freq, extra = (data / "zipf.tsv").read_bytes(), (data / "extra_words.tsv").read_bytes()
    w, c = report["wordfreq"], report["cmudict"]
    assert w["version"] == "3.1.1"
    assert w["exact_frequency_file_bytes"] and w["exact_order_except_omission"]
    assert w["frequency_rows"] == len(freq.splitlines()) == 235851
    assert w["extra_rows"] == len(extra.splitlines()) == 135947
    assert w["omitted_candidate"] == "nwc"
    assert digest(freq) == w["zipf_sha256"] == w["regenerated_sha256"]
    assert digest(extra) == w["extra_sha256"]
    assert c["exact_dictionary_bytes"] and c["exact_license_bytes"]
    assert digest((data / "cmudict.dict").read_bytes()) == c["dictionary_sha256"]
    assert digest((data / "CMUdict-LICENSE.txt").read_bytes()) == c["license_sha256"]
    notice = (data / "WORDFREQ-NOTICE.txt").read_bytes()
    assert digest(notice) == w["packaged_notice_sha256"]
    upstream_notice = notice.split(b"===== BEGIN UPSTREAM WORDFREQ NOTICE =====\n", 1)[1].split(
        b"\n===== END UPSTREAM WORDFREQ NOTICE =====", 1)[0]
    upstream_license = notice.split(b"===== BEGIN UPSTREAM WORDFREQ PACKAGE LICENSE =====\n", 1)[1].split(
        b"\n===== END UPSTREAM WORDFREQ PACKAGE LICENSE =====", 1)[0]
    assert digest(upstream_notice) == w["upstream_notice_sha256"]
    assert digest(upstream_license) == w["upstream_package_license_sha256"]
    for value in (b"Copyright 2022 Robyn Speer", b"235,851", b"135,947",
                  b"Creative Commons Attribution-ShareAlike 4.0", b"share-alike",
                  b"not license the application's software", w["wheel_sha256"].encode()):
        assert value in notice


def test_raw_pronunciation_supplement_reproduction_p289():
    p = json.loads((ROOT / "docs/pronunciation-provenance-p289.json").read_text())
    raw = (ROOT / "data/extra_words.tsv").read_bytes()
    rows = [line.split(b"\t", 2) for line in raw.splitlines()]
    assert p["exact_bytes"] and not p["changed_rows"] and not p["missing_rows"]
    assert p["omitted"] == ["nwc"]
    assert p["candidate_count"] == p["generated_rows"]+len(p["omitted"]) == 135948
    assert len(rows) == p["generated_rows"] == 135947
    assert sum(confidence == b"derived" for _, confidence, _ in rows) == p["derived_rows"] == 20876
    assert sum(confidence == b"g2p" for _, confidence, _ in rows) == p["estimated_rows"] == 115071
    assert digest(raw) == p["stored_sha256"] == p["reconstructed_sha256"]
    assert digest((ROOT / "prepare_words.py").read_bytes()) == p["prepare_words_sha256"]
    assert digest((ROOT / "data/cmudict.dict").read_bytes()) == p["cmudict_sha256"]
    assert p["dependencies"]["g2p-en"] == "2.1.0"
    # Scope: reproduction is provenance, not an authorization to promote guesses.
    source_page = (ROOT / "static/data-sources.html").read_text()
    assert "does not make an estimate a verified dictionary reading" in source_page
    assert "model weights and initialization corpora are not distributed" in source_page


def test_association_source_reproduction_p290():
    p = json.loads((ROOT / "docs/association-provenance-p290.json").read_text())
    original = p["all_artifact_hashes"]
    current = ROOT / "data/assoc"
    assert len(original) == p["exact_artifacts"] == 78
    assert not p["mismatched_artifacts"]
    assert p["vocabulary"] == p["query_rows"] == 51512
    assert p["group_rows"] == 49928 and p["group_unique_words"] == 48728
    assert p["phrase_rows"] == 30003
    assert p["cn_old_count"] == p["cn_reproduced_count"] == 14555
    assert p["raw_phrase_exact_given_original_non_cn_rows"] and not p["cn_missing"] and not p["cn_added"]
    assert digest((ROOT / "data/phrases.txt").read_bytes()) == p["raw_phrase_sha256"]
    assert all(p["wordnet_verified_members"].values()) and len(p["wordnet_verified_members"]) == 11
    assert len(p["current_assoc_delta"]) == 1 and "p-AH.json" in p["current_assoc_delta"]
    assert set(original) == {f.name for f in current.iterdir() if f.is_file()}
    for name, hashes in original.items():
        assert hashes["original"] == hashes["reproduced"]
        assert digest((current / name).read_bytes()) == p["current_assoc_delta"].get(name, {}).get("current", hashes["original"])
    phrase = [row for row in json.loads((current/"p-AH.json").read_text()) if row[0] == "good-for-nothing"]
    assert phrase == [["good-for-nothing", "G UH2 D F ER0 N AH1 TH IH0 NG", "wikt"]]
    notice = (ROOT / "data/ASSOCIATION-NOTICE.txt").read_bytes()
    assert digest(notice) == "372c65d75e53f47964ac701a8676331d3d9d24fbab8ed6b4adb6883603152f9a"
    upstream = notice.split(b"===== BEGIN UPSTREAM NUMBERBATCH LICENSE =====\n", 1)[1].split(
        b"\n===== END UPSTREAM NUMBERBATCH LICENSE =====", 1)[0]
    assert digest(upstream) == "80fe44b88a5d698f179e8928c5af9f94b59026170ca7ac0419ee415a65466508"
    for value in (b"Luminoso Technologies, Inc.", b"Creative\nCommons Attribution-ShareAlike 4.0",
                  b"do not license the application's software", p["source_hashes"]["glove"].encode(),
                  p["source_hashes"]["numberbatch"].encode()):
        assert value in notice


def test_wiktionary_reference_reconciliation_p291():
    import csv
    import collections
    p = json.loads((ROOT / "docs/wiktionary-provenance-p291.json").read_text())
    raw = (ROOT / "data/phrases.txt").read_bytes()
    wanted = {s for s,tag in (line.split("\t") for line in raw.decode().splitlines()) if tag == "wikt"}
    assert digest(raw) == p["raw_phrase_sha256"]
    table = ROOT/"docs/wiktionary-reference-p291.tsv"
    assert digest(table.read_bytes()) == p["table_sha256"]
    with table.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f,delimiter="\t"))
    assert len(rows) == p["candidate_rows_including_unresolved"] == 13145
    assert len(wanted) == p["historical_wikt_rows"] == 13121
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row["historical_normalized_phrase"]].append(row)
    assert set(groups) == wanted
    counts = collections.Counter(row["current_reference_status"] for row in rows)
    assert counts["category_unique"] == p["unique_category_matches"] == 13085
    assert sum(g[0]["current_reference_status"]=="category_ambiguous" for g in groups.values()) == p["ambiguous_category_matches"] == 22
    assert counts["current_title_outside_categories"] == p["direct_title_references"] == 9
    assert counts["current_search_title_outside_categories"] == p["search_title_references"] == 3
    assert counts["current_redirect"] == counts["redirect_target"] == p["redirect_references"] == 1
    assert p["unresolved_current_revision"] == ["room for doubt"]
    assert len(groups["room for doubt"]) == 1 and groups["room for doubt"][0]["revisionid"] == ""
    assert groups["room for doubt"][0]["current_reference_status"] == "deleted_title_log"
    assert int(groups["room for doubt"][0]["pageid"]) == p["historical_deletion_log"]["logpage"] == 4802763
    assert p["historical_deletion_log"]["logid"] == 57239387
    for row in rows:
        if row["current_reference_status"] != "deleted_title_log":
            assert int(row["pageid"]) > 0 and int(row["revisionid"]) > 0 and row["current_title"]
    sample = p["verified_revision_sample"]
    assert sample["total"] == sample["exact"] == 123 and not sample["mismatch"]
    assert set(sample["verified_ids"]) <= {int(row["revisionid"]) for row in rows if row["revisionid"]}
    assert "original" in (ROOT/"docs/wiktionary-provenance-p291.md").read_text()
