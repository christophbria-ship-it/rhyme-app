"""Check the source ledger against the observed complete browser audit."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_lexical_quality_p367_evidence():
    d=json.loads((ROOT/"docs/lexical-quality-parity-p367.json").read_text())
    s=json.loads((ROOT/"docs/lexical-quality-sources-p367.json").read_text())
    entries=s["entries"];names=set(d["names"]);terms=set(d["terms"])
    assert len(names)==15 and terms=={"indochinese","amaro","adsl","uss","self-professed","reinvest"}
    assert set(entries)==names|terms
    local=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert all(local[w]==e for w,e in entries.items())
    assert all(entries[w]["names_only"] for w in names)
    assert not any(entries[w].get("names_only") for w in terms)
    assert entries["uss"]["pos"]==[] and entries["uss"]["display"]=="USS"
    assert not set(s["held"])&set(local)
    assert d["source_inventory"]=={"words":251515,"changed_pos_only":20,"unchanged_records":251495,
        "pronunciations_frequencies_and_all_posting_maps_unchanged":True,"unchanged_generated_data_assets":{"primary":115,"phone":115}}
    assert d["server_default_line_parity"]=={"both_formats_exact_server_default_suggestions":True,"cases_each":64,
        "baseline_unclassified_distinct":376,"candidate_unclassified_distinct":355,"baseline_suggestions":3265,"candidate_suggestions":3241}
    for r in d["formats"].values():
        assert (r["line_cases"],r["rhyme_cases"])==(128,64)
        assert set(r["line_default_names_removed"])==set(r["line_optin_names"])==names
        assert sum(r["line_default_names_removed"].values())==25
        assert r["line_default_names_removed"]==r["baseline_default_names"]
        assert (r["line_changed_count"],r["rhyme_changed_cases"])==(47,14)
        assert (r["baseline_default_ambiguous"],r["candidate_default_ambiguous"])==(3,3)
        assert len(r["line_fallback_changes"])==1
        f=r["line_fallback_changes"][0]
        assert (f["q"],f["current"],f["removed_only_matching_name"],f["delta"])==("promise","I will never",["glonass"],{"fits_count":[True,False]})
    q=json.loads((ROOT/"docs/lexical-quality-unclassified-p367.json").read_text())
    assert q["count"]==len(q["rows"])==355
    assert not set(entries)&{r["word"] for r in q["rows"]}


def test_lexical_quality_p367_historical_oracle_preserved():
    history=json.loads((ROOT/"docs/singing-oracle-delta-p367.json").read_text())["formats"]
    older=json.loads((ROOT/"docs/singing-oracle-delta-p365.json").read_text())["formats"]
    original={d["index"]:d for d in json.loads((ROOT/"docs/singing-prefilter-cases-p363.json").read_text())}
    assert history["primary"]==history["phone"]
    for f,h in history.items():
        assert (h["cases"],h["baseline_rows"],h["candidate_rows"])==(12,67920,67922)
        assert {d["index"] for d in h["changed"]}=={88,97}
        for d in h["changed"]:
            i=d["index"];delta=older[f]["changed"][0] if i==88 else None
            assert not d["modified"] and not d["removed"]
            assert d["before"]+1==d["after"]
            assert {e["row"][0] for e in d["added"]}=={88:{"amaro"},97:{"indochinese"}}[i]
            assert d["old_digest"]==(delta["new_digest"] if delta else original[i]["digest"])
            assert d["before"]==(delta["after"] if delta else original[i]["count"])
