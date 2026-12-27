"""Source-attested personal names retain exact dictionary readings and opt-in."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def load(n):
    return json.loads((ROOT/n).read_text())


def test_p387_common_name_inventory_and_raw_readings(engine):
    source=load("docs/lexical-quality-sources-p387.json")
    entries=source["entries"]
    assert len(entries)==24
    attest=source["personal_name_attestation"]
    assert set(entries)==set(attest)
    assert all(a["published_count"]>=5 and a["last_year_rows"] for a in attest.values())
    cmu=ROOT/source["cmudict"]["path"]
    assert hashlib.sha256(cmu.read_bytes()).hexdigest()==source["cmudict"]["sha256"]
    readings={}
    for line in cmu.read_text().splitlines():
        if not line or line.startswith(";;;"):
            continue
        raw,*phones=line.split()
        word=raw.split("(")[0]
        if word in entries:
            readings.setdefault(word,[]).append(" ".join(phones))
    reviewed=load("data/reviewed-words.json")
    for word,entry in entries.items():
        raw=[entry["phones"],*entry.get("alternate_phones",[])]
        assert readings[word]==raw==engine.info[word]["prons"]
        assert engine.info[word]["conf"]=="dict" and engine.info[word]["pos"]==["n"]
        assert reviewed[word]==entry and entry["names_only"]
    assert not any(reviewed.get(w,{}).get("names_only") for w in ("cate","otto"))


def test_p387_exact_cohort_review_and_optin_preservation():
    source=load("docs/lexical-quality-sources-p387.json")
    evidence=load("docs/lexical-quality-parity-p387.json")
    f=evidence["formats"]["primary"]
    assert f==evidence["formats"]["phone/"]
    assert (f["line_cases"],f["rhyme_cases"])==(128,64)
    assert set(f["removed_names"])==set(source["entries"])
    assert sum(f["removed_names"].values())==24
    assert len(f["line_deltas"])==18 and len(f["rhyme_deltas"])==4
    assert not f["fallback"]
    assert evidence["index"]["words"]==251515
    assert evidence["index"]["exact_posting_maps"] and evidence["index"]["pos_only_changes"]==24
    assert evidence["leads"]["before"]==324


def test_p387_reversible_historical_name_additions():
    data=load("docs/name-only-review-p387.json")
    prior=load("docs/name-only-review-p384.json")
    key="five|named:forget"
    assert data["cases"]["primary"]==data["cases"]["phone/"]
    for scope,cases in data["cases"].items():
        assert set(cases)=={key}
        c=cases[key]
        assert c["before"]==prior["cases"][scope][key]["after"]==156
        assert c["after"]==158
        assert c["old_five_js"]==prior["cases"][scope][key]["new_five_js"]
        assert {x["five"][0] for x in c["added"]}=={"jeannette","claudette"}
        assert sorted(c["order"]+[x["index"] for x in c["added"]])==list(range(158))
        assert len(data["unchanged"][scope])==9


def test_p387_singing_and_accent_cohorts_unchanged():
    for label,key,rows in [("accent","phone/",14129),("singing","phone",67942)]:
        old=load(f"docs/{label}-oracle-delta-p379.json")["formats"]
        d=load(f"docs/{label}-oracle-delta-p387.json")["formats"]
        assert d["primary"]==d[key]
        for scope,current in d.items():
            assert current["cases"]==old[scope]["cases"]
            assert current["baseline_rows"]==current["candidate_rows"]==rows
            assert not current["changed"]
