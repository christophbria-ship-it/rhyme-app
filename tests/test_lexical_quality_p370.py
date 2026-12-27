"""Evidence guard for legitimate grammar/modern forms, not bulk name filtering."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_lexical_quality_p370_evidence():
    d=json.loads((ROOT/"docs/lexical-quality-parity-p370.json").read_text())
    s=json.loads((ROOT/"docs/lexical-quality-sources-p370.json").read_text())
    entries=s["entries"]
    assert set(entries)=={"whom","vape","commish","photoshopped","bake-off","'tis","'course"}
    assert d["names"]==[] and set(d["terms"])==set(entries)
    local=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert all(local[w]==e and not e.get("names_only") for w,e in entries.items())
    assert entries["whom"]["pos"]==[] and entries["whom"]["register"]=="Pronoun"
    assert entries["'tis"]["pos"]==[] and entries["'tis"]["register"]=="Poetic contraction"
    new=json.loads((ROOT/"docs/lexical-quality-sources-p374.json").read_text())["entries"]
    resolved=set(s["held"])&set(local)
    assert resolved=={"overclocked","uninstalled"}
    assert all(local[w]==new[w] and new[w]["past_of"] in new for w in resolved)
    assert d["source_inventory"]=={"words":251515,"changed_pos_only":5,"unchanged_records":251510,
        "pronunciations_frequencies_and_all_posting_maps_unchanged":True,"unchanged_generated_data_assets":{"primary":116,"phone":116}}
    assert d["server_default_line_parity"]=={"both_formats_exact_server_default_suggestions":True,"cases_each":64,
        "baseline_unclassified_distinct":355,"candidate_unclassified_distinct":348,"baseline_suggestions":3241,"candidate_suggestions":3241}
    for f,r in d["formats"].items():
        assert (r["line_cases"],r["rhyme_cases"])==(128,64)
        assert not r["line_fallback_changes"] and not r["line_default_names_removed"]
        assert (r["line_changed_count"],r["rhyme_changed_cases"])==(16,1)
        changes=[x for x in r["line_deltas"] if x["removed"] or x["added"]]
        assert [(x["names"],x["removed"],x["added"],x["before_count"],x["after_count"]) for x in changes]==[
            (False,["plait"],["vape"],40,40),(True,["fete"],["vape"],40,40)]
    q=json.loads((ROOT/"docs/lexical-quality-unclassified-p370.json").read_text())
    assert q["count"]==len(q["rows"])==348
    assert not set(entries)&{r["word"] for r in q["rows"]}


def test_lexical_quality_p370_exact_historical_deltas():
    accent=json.loads((ROOT/"docs/accent-oracle-delta-p370.json").read_text())["formats"]
    assert accent["primary"]==accent["phone/"]
    for x in accent.values():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(24,14101,14107)
        assert {r["index"] for r in x["changed"]}=={0,1,4,5}
        for r in x["changed"]:
            assert r["after"]==r["before"]+len(r["added"])
            assert {a["row"][0] for a in r["added"]}=={0:{"commish"},1:{"commish"},4:{"bake-off","photoshopped"},5:{"bake-off","photoshopped"}}[r["index"]]
    singing=json.loads((ROOT/"docs/singing-oracle-delta-p370.json").read_text())["formats"]
    prior=json.loads((ROOT/"docs/singing-oracle-delta-p369.json").read_text())["formats"]
    original={r["index"]:r for r in json.loads((ROOT/"docs/singing-prefilter-cases-p363.json").read_text())}
    assert singing["primary"]==singing["phone"]
    for f,x in singing.items():
        assert (x["cases"],x["baseline_rows"],x["candidate_rows"])==(12,67922,67926)
        assert {r["index"] for r in x["changed"]}=={25,84,88}
        for r in x["changed"]:
            i=r["index"]
            assert r["after"]==r["before"]+len(r["added"])
            assert not r["removed"] and not r["modified"]
            assert {a["row"][0] for a in r["added"]}=={25:{"commish"},84:{"commish"},88:{"bake-off","photoshopped"}}[i]
            assert r["old_digest"]==(prior[f]["changed"][0]["new_digest"] if i==88 else original[i]["digest"])
