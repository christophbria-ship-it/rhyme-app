"""Audit retained source evidence and exact controlled lexical changes."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_lexical_quality_p365_evidence():
    d=json.loads((ROOT/"docs/lexical-quality-parity-p365.json").read_text())
    s=json.loads((ROOT/"docs/lexical-quality-sources-p365.json").read_text())
    entries=s["entries"];names=set(d["names"]);terms=set(d["terms"])
    assert len(names)==16 and terms=={"recheck","non-event"} and set(entries)==names|terms
    assert all(entries[w].get("names_only") for w in names)
    assert not any(entries[w].get("names_only") for w in terms)
    local=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert all(local[w]==e for w,e in entries.items())
    assert "eastern-west" in s["unresolved"] and "eastern-west" not in local
    assert s["ssa_archive_sha256"]=="cd78e975ed7bb358e018dd62fbe14ced89295e9581c49172ca4eedcb011b3724"
    assert all(n>0 for n in s["ssa_reported_counts_1880_2025"].values())
    assert d["source_inventory"]["words"]==251515
    assert d["source_inventory"]["changed_pos_only"]==len(entries)
    assert d["source_inventory"]["unchanged_records"]==251497
    assert d["source_inventory"]["pronunciations_frequencies_and_all_posting_maps_unchanged"]
    assert d["source_inventory"]["unchanged_generated_data_assets"]=={"primary":115,"phone":115}
    assert d["server_default_line_parity"]["both_formats_exact_server_default_suggestions"]
    assert d["server_default_line_parity"]["cases_each"]==64
    assert (d["server_default_line_parity"]["baseline_unclassified_distinct"],d["server_default_line_parity"]["candidate_unclassified_distinct"])==(394,376)
    for f,r in d["formats"].items():
        assert (r["line_cases"],r["rhyme_cases"])==(128,64)
        assert set(r["line_default_names_removed"])==names
        assert r["line_default_names_removed"]==r["baseline_default_names"]
        assert sum(r["line_default_names_removed"].values())==27
        assert set(r["line_optin_names"])==names-{"st-thomas"}
        assert len(r["line_fallback_changes"])==1
        changed=r["line_fallback_changes"][0]
        assert changed["q"]=="hope" and changed["removed_only_matching_name"]==["terre-haute"]
        assert changed["delta"]=={"fits_count":[True,False]}
        assert (r["baseline_default_ambiguous"],r["candidate_default_ambiguous"])==(3,3)
        assert r["line_changed_count"]==36 and r["rhyme_changed_cases"]==7
    assert d["cross_format_parity"]=={"baseline_exact_line_cases":128,"candidate_exact_line_cases":128,
        "baseline_exact_rhyme_cases":64,"candidate_exact_rhyme_cases":64,
        "baseline_rhyme_rows_each":6776,"candidate_rhyme_rows_each":6777}
    queue=json.loads((ROOT/"docs/lexical-quality-unclassified-p365.json").read_text())
    assert queue["count"]==len(queue["rows"])==376
    assert len({r["word"] for r in queue["rows"]})==376
    assert not (set(entries)&{r["word"] for r in queue["rows"]})
    assert any(r["word"]=="eastern-west" for r in queue["rows"])
    history=json.loads((ROOT/"docs/singing-oracle-delta-p365.json").read_text())["formats"]
    for f in ("primary","phone"):
        h=history[f]
        assert (h["cases"],h["baseline_rows"],h["candidate_rows"])==(12,67922,67920)
        assert len(h["changed"])==1
        c=h["changed"][0]
        assert (c["index"],c["q"],c["before"],c["after"])==(88,"cot",11607,11605)
        assert not c["added"] and not c["modified"]
        assert {r["row"][0] for r in c["removed"]}=={"st-thomas","thomas'"}
