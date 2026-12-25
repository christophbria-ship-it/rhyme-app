"""Source-attested names retain explicit discovery and all existing phonetics."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text())


def test_p416_exact_source_attested_names(engine):
    source = read("docs/lexical-quality-sources-p416.json")
    entries = source["entries"]
    assert len(entries) == 17
    assert set(entries) == set(source["official_attestations"])
    leads = ROOT / "docs/name-source-leads-p416.json"
    assert hashlib.sha256(leads.read_bytes()).hexdigest() == source["candidate_name_source_leads_sha256"]
    metadata = json.loads(leads.read_text())
    assert source["candidate_name_source_counts"] == {"census":136, "ssa":79, "distinct":148}
    assert (len(metadata["census"]), len(metadata["ssa"]), len(set(metadata["census"]) | set(metadata["ssa"]))) == (136,79,148)
    assert hashlib.sha256((ROOT / "data/cmudict.dict").read_bytes()).hexdigest() == source["source_sha256"]["cmudict"]
    reviewed = read("data/reviewed-words.json")
    for word, e in entries.items():
        records = source["official_attestations"][word]
        assert records
        for r in records.values():
            assert r["name"].lower() == word
        r = engine.info[word]
        assert r["conf"] == "dict" and r["pos"] == ["n"] and not r["pos_inferred"]
        assert r["prons"] == [e["phones"]]
        assert reviewed[word] == e and e["names_only"] and word in engine.case_only
    for word in ("hurtado", "furtado", "romano", "serrano", "palazzo", "jess", "ollie", "hoon", "choon"):
        assert not reviewed.get(word, {}).get("names_only")


def test_p416_exact_index_cohort_and_reversible_strict_delta():
    source = read("docs/lexical-quality-sources-p416.json")["entries"]
    index = read("docs/pos-repair-index-p416.json")
    assert index["words"] == 251515 and index["all_non_record_fields_exact"] and index["only_pos_changes"]
    assert set(index["records"]) == set(source)
    for pair in index["records"].values():
        before, after = pair["before"], pair["after"]
        assert before["pos"] == [] and after["pos"] == ["n"]
        assert {k:v for k,v in before.items() if k!="pos"} == {k:v for k,v in after.items() if k!="pos"}
    parity = read("docs/lexical-quality-parity-p416.json")
    assert parity["formats"]["primary"] == parity["formats"]["phone/"]
    assert parity["python_default_lines_exact"] == 64
    cohort = parity["formats"]["primary"]
    assert (cohort["line_cases"], cohort["rhyme_cases"]) == (128, 64)
    assert set(cohort["removed_names"]) == set(source)
    assert set(cohort["named_seen"]) | set(cohort["named_not_in_capped_cohort"]) == set(source)
    assert not set(cohort["named_seen"]) & set(cohort["named_not_in_capped_cohort"])
    assert all(v["unchanged"] == 115 for v in parity["data_assets"].values())
    leads = read("docs/lexical-quality-leads-p416.json")
    assert (leads["before_raw_no_pos"], leads["after_raw_no_pos"]) == (233,230)
    assert set(leads["removed"]) == set(source) and len(leads["newly_exposed"]) == 14
    delta = read("docs/name-only-review-p416.json")
    assert delta["changed_cohorts"] == 2 and delta["cases"]["primary"] == delta["cases"]["phone/"]
    row = delta["cases"]["primary"]["five|named:forget"]
    assert (row["before"], row["after"], row["unrelated_order_positions_changed"]) == (164,167,25)
    assert len(row["order"]) == len(set(row["order"])) == 164
    assert {e["five"][0] for e in row["added"]} == {"arquette", "janette", "nanette"}
