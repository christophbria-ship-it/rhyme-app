"""Check explicitly sourced verb exceptions without promoting derived confidence."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_p392_verb_exception_source_and_exact_readings(engine):
    proof = json.loads((ROOT / "docs/lexical-quality-sources-p392.json").read_text())
    data = json.loads((ROOT / "data/reviewed-words.json").read_text())
    raw = set((ROOT / "data/extra_words.tsv").read_text().splitlines())
    exceptions = {p[0]: p[1:] for line in (ROOT / "data/wordnet/verb.exc").read_text().splitlines()
                  if (p := line.split())}
    assert len(proof["entries"]) == 14 and len(proof["held"]) == 5
    for file, digest in proof["source_sha256"].items():
        assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == digest
    for word, entry in proof["entries"].items():
        assert data[word] == entry
        base = entry.get("past_of") or entry["progressive_of"]
        assert base in exceptions[word]
        assert engine.info[base]["prons"] == entry["base_readings"]
        assert engine.info[base]["conf"] == "dict"
        assert f"{word}\tderived\t{entry['previous_phones']}" in raw
        rec = engine.info[word]
        suffix = " D" if entry.get("past_of") else " IH0 NG"
        assert rec["prons"] == [p + suffix for p in entry["base_readings"]]
        assert rec["prons"] == [entry["phones"], *entry.get("alternate_phones", [])]
        assert rec["conf"] == "derived" and "v" in rec["pos"]
    resolved = json.loads((ROOT / "docs/lexical-quality-sources-p393.json").read_text())["entries"]
    later = json.loads((ROOT / "docs/lexical-quality-sources-p395.json").read_text())["entries"]
    for word, hold in proof["held"].items():
        if word in later:
            assert data[word] == later[word]
            assert later[word]["previous_phones"] == hold["lead"]["old"]
            assert engine.info[word]["prons"] == [later[word]["phones"], *later[word].get("alternate_phones", [])]
        elif word in resolved:
            assert data[word] == resolved[word]
            assert engine.info[word]["prons"][0] == hold["lead"]["old"]
        else:
            assert word not in data
            assert engine.info[word]["prons"] == [hold["lead"]["old"]]


def test_p392_exact_index_and_historical_ledger():
    def load(name):
        return json.loads((ROOT / "docs" / name).read_text())
    source = load("lexical-quality-sources-p392.json")
    index = load("derived-repair-index-p392.json")
    assert index["words"] == 251515
    assert index["suffix_exact"] and index["non_target_posting_ids_exact"]
    assert set(index["records"]) == set(source["entries"])
    for w, x in index["records"].items():
        assert x["before"]["prons"] == [source["entries"][w]["previous_phones"]]
        assert x["before"]["freq"] == x["after"]["freq"]
        assert x["before"]["conf"] == x["after"]["conf"] == "derived"
    parity = load("lexical-quality-parity-p392.json")
    assert parity["formats"]["primary"] == parity["formats"]["phone/"]
    assert parity["formats"]["primary"]["line_cases"] == 128
    assert parity["formats"]["primary"]["rhyme_cases"] == 64
    assert parity["python_default_lines_exact"] == 64
    assert all(v["unchanged"] == 115 for v in parity["data_assets"].values())
    for kind, count, before, after in (("accent", 4, 14129, 14125),
                                        ("singing", 7, 67943, 67947)):
        formats = load(f"{kind}-oracle-delta-p392.json")["formats"]
        assert formats["primary"] == formats["phone"]
        row = formats["primary"]
        assert (len(row["changed"]), row["baseline_rows"], row["candidate_rows"]) == (count, before, after)
        for delta in row["changed"]:
            assert not delta["modified"]
            assert all(e["row"][0] in source["entries"] for e in delta["removed"] + delta["added"])
            assert delta["before"] + len(delta["added"]) - len(delta["removed"]) == delta["after"]
    assert all(v["identical"] for v in load("derived-oracle-unchanged-p392.json").values())
