"""Source-only phrase admission and exact observed dedup evidence."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_canonical_expression_admission_evidence():
    d=json.loads((ROOT/"docs/canonical-expression-admission-p369.json").read_text())
    assert d["inventory"]=={"expressions_before":12515,"expressions_after":12516,
        "definition_shard_before":243,"definition_shard_after":244,
        "only_changed_data_assets_each":["data/definitions/q.json","data/expressions.json","data/manifest.json"],
        "unchanged_assets_each":118,"all_other_expression_and_definition_records_exact":True}
    source=json.loads((ROOT/"data/expression-repairs.json").read_text())
    assert source["spoken"]["question mark"]["source"]==d["source"]["url"]
    for f,x in d["formats"].items():
        assert (x["cases"],x["untouched_cases"],x["before_rows"],x["raw_rows"],x["final_rows"])==(62,61,71020,71021,71020)
        assert d["rank_recomputation"][f]=={"cases":1,"indices":[46]}
        assert len(x["changed"])==1
        c=x["changed"][0]
        assert c["index"]==46 and c["case"]["q"]=="heart" and c["case"]["options"]["kind"]=="All"
        assert (c["added"]["word"],c["removed_duplicate"]["word"])==("question mark","question-mark")
        assert c["added"]["raw"]==c["removed_duplicate"]["raw"]==d["source"]["local_reading"].split()
        assert c["added"]["strength"]==c["removed_duplicate"]["strength"]==73
        assert c["added"]["type"]==c["removed_duplicate"]["type"]=="Family"
        assert c["common_unchanged"]==1905
        before,raw,final=(x["manifests"][k] for k in ("before","raw","final"))
        for i,(a,b,z) in enumerate(zip(before,raw,final,strict=True)):
            if i!=46:assert a==b==z
    for label,reports in d["three_way_probe"].items():
        assert reports["primary"]==reports["phone/"]
        for row in reports["primary"]:
            if row["q"]!="heart":continue
            words=[x["word"] for x in row["rows"]]
            counts={"before":{"Words":1134,"Phrases":772,"All":1906},
                "admission_only":{"Words":1134,"Phrases":773,"All":1907},
                "final":{"Words":1134,"Phrases":773,"All":1906}}
            assert row["count"]==counts[label][row["kind"]]
            if row["kind"]=="Words":assert words==["question-mark"]
            elif row["kind"]=="Phrases":assert words==([] if label=="before" else ["question mark"])
            else:assert words==({"before":["question-mark"],"admission_only":["question-mark","question mark"],"final":["question mark"]}[label])


def test_canonical_expression_exact_historical_oracle():
    d=json.loads((ROOT/"docs/singing-oracle-delta-p369.json").read_text())["formats"]
    older=json.loads((ROOT/"docs/singing-oracle-delta-p367.json").read_text())["formats"]
    assert d["primary"]==d["phone"]
    for f,h in d.items():
        assert (h["cases"],h["baseline_rows"],h["candidate_rows"])==(12,67922,67922)
        assert len(h["changed"])==1
        c=h["changed"][0];prior=next(x for x in older[f]["changed"] if x["index"]==88)
        assert (c["index"],c["before"],c["after"],c["old_digest"])==(88,11606,11606,prior["new_digest"])
        assert not c["modified"]
        assert [x["row"][0] for x in c["added"]]==["question mark"]
        assert [x["row"][0] for x in c["removed"]]==["question-mark"]


def test_canonical_expression_inventory_inverse_p373():
    d=json.loads((ROOT/"docs/expression-delta-p369-inventory-p373.json").read_text())["formats"]
    previous=json.loads((ROOT/"docs/expression-delta-p292.json").read_text())
    source=json.loads((ROOT/"docs/canonical-expression-admission-p369.json").read_text())
    assert d["primary"]==d["phone/"]
    for x in d.values():
        assert x["before"]==previous["after"]==source["inventory"]["expressions_before"]
        assert x["before_sha256"]==previous["after_sha256"]
        assert x["after"]==source["inventory"]["expressions_after"]==x["before"]+1
        assert x["added"]=={"question mark":source["source"]["local_reading"]}
        assert not x["removed"] and not x["changed"]
        assert len(x["after_sha256"])==64 and x["after_sha256"]!=x["before_sha256"]
