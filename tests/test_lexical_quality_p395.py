"""Direct dictionary alternatives and source-backed UK/US spelling variants."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def test_p395_direct_and_derived_variants(engine):
    proof=json.loads((ROOT/"docs/lexical-quality-sources-p395.json").read_text())
    reviewed=json.loads((ROOT/"data/reviewed-words.json").read_text())
    assert set(proof["entries"])=={"duel","duelled","duelling","jewelled","jeweled"}
    for file,digest in proof["sources"]["source_sha256"].items():
        assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest
    for word,e in proof["entries"].items():
        assert reviewed[word]==e
        r=engine.info[word]
        assert r["prons"]==[e["phones"],*e.get("alternate_phones",[])]
        assert r["conf"]==("dict" if word=="duel" else "derived")
        assert set(e["pos"])<=set(r["pos"])
        if word!="duel":
            base=e.get("past_of") or e["progressive_of"]
            assert engine.info[base]["prons"]==e["base_readings"]
    assert engine.info["jeweled"]["prons"]==engine.info["jewelled"]["prons"]
    assert engine.info["dueled"]["prons"]==["D UW1 AH0 L D"]
    assert engine.info["dueling"]["prons"]==["D UW1 L IH0 NG"]


def test_p395_exact_index_and_unchanged_oracle_evidence():
    def load(name):return json.loads((ROOT/"docs"/name).read_text())
    index=load("derived-repair-index-p395.json")
    assert index["words"]==251515
    assert index["suffix_exact"] and index["non_target_posting_ids_exact"]
    assert set(index["records"])=={"duel","duelled","duelling","jewelled","jeweled"}
    parity=load("lexical-quality-parity-p395.json")
    assert parity["formats"]["primary"]==parity["formats"]["phone/"]
    assert parity["formats"]["primary"]["line_cases"]==128
    assert parity["formats"]["primary"]["rhyme_cases"]==64
    assert parity["python_default_lines_exact"]==64
    assert all(v["unchanged"]==116 for v in parity["data_assets"].values())
    exact=load("derived-oracle-unchanged-p395.json")
    assert all(v["identical"] for v in exact.values())
