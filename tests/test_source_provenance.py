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
