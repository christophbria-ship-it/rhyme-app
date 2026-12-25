"""Official aggregate surname attestations retain exact observed sound inventory."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def load(n):
    return json.loads((ROOT/n).read_text())


def test_p388_official_surname_attestation_and_readings(engine):
    source=load("docs/lexical-quality-sources-p388.json")
    entries=source["entries"]
    assert len(entries)==112
    assert source["leading_cohort"]==318
    assert source["matched_surname_candidates"]==219
    attest=source["surname_attestation"]
    assert set(entries)==set(attest)
    assert all(a["published_name"].lower()==w and a["count"]>=100 and isinstance(a["rank"],int)
               for w,a in attest.items())
    assert source["source_archive"]["sha256"]=="2e773c7edd934bb340b09be46e5d991b74a65cd63f547c94f80b6e233db462b3"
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
    held={"foley","serrano","romano","shaikh","tong","otto","cate","clarke","sharpe","broome","coombe","broun"}
    assert not held&set(entries)
    assert not any(reviewed.get(w,{}).get("names_only") for w in held)


def test_p388_actual_paired_cohort_and_postings():
    source=load("docs/lexical-quality-sources-p388.json")
    evidence=load("docs/lexical-quality-parity-p388.json")
    f=evidence["formats"]["primary"]
    assert f==evidence["formats"]["phone/"]
    assert (f["line_cases"],f["rhyme_cases"])==(128,64)
    assert set(f["removed_names"])==set(source["entries"])
    assert evidence["index"]["words"]==251515
    assert evidence["index"]["exact_posting_maps"] and evidence["index"]["pos_only_changes"]==112
    assert evidence["leads"]["before"]==318


def test_p388_historical_accent_singing_and_echo_unchanged():
    for label,key,rows in [("accent","phone/",14129),("singing","phone",67942)]:
        old=load(f"docs/{label}-oracle-delta-p387.json")["formats"]
        d=load(f"docs/{label}-oracle-delta-p388.json")["formats"]
        assert d["primary"]==d[key]
        for scope,current in d.items():
            assert current["cases"]==old[scope]["cases"]
            assert current["baseline_rows"]==current["candidate_rows"]==rows
            assert not current["changed"]
    echo=load("docs/echo-oracle-unchanged-p388.json")["formats"]
    assert len(echo["primary"])==len(echo["phone/"])==18
    assert all(len(c["sha256"])==64 for cases in echo.values() for c in cases)


def test_p388_reversible_historical_name_additions():
    data=load("docs/name-only-review-p388.json")
    prior=load("docs/name-only-review-p387.json")
    key="five|named:forget"
    assert data["cases"]["primary"]==data["cases"]["phone/"]
    for scope,cases in data["cases"].items():
        assert set(cases)=={key}
        c=cases[key]
        assert c["before"]==prior["cases"][scope][key]["after"]==158
        assert c["after"]==160
        assert c["old_five_js"]==prior["cases"][scope][key]["new_five_js"]
        assert {x["five"][0] for x in c["added"]}=={"barnett","arnett"}
        assert sorted(c["order"]+[x["index"] for x in c["added"]])==list(range(160))
        assert len(data["unchanged"][scope])==9
