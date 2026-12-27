"""Explicit lexical filtering of line endings without changing default behavior."""
import pytest
TIERS=("perfect","near","slant")

def reference(engine,prev,line,*,names,limit,theme=None,theme_only=False):
    """Independently filter the complete prior-style ranked list before the cap."""
    p,l=engine.analyze(prev.strip()+"\n"+line.strip())["lines"][:2]
    needed=p["syllables"]-l["syllables"]
    known=p["words"][-1]["known"]
    fit=known and needed>=1
    def find(syl):
        raw=engine.rhymes(p["end"],syllables=[syl] if syl else None,min_freq=2,
                          limit=5000,sort="score",theme=theme,theme_only=theme_only,line_names=names)
        return {t:[r for r in raw[t] if engine.verified_result_word(r["word"]) or
                       (names and r["word"] in engine.case_only)][:limit] for t in TIERS}
    suggestions=find(needed if fit else None) if known else {t:[] for t in TIERS}
    if fit and not (suggestions["perfect"] or suggestions["near"]):
        fit=False
        suggestions=find(None)
    return fit,suggestions

@pytest.mark.parametrize("names",[False,True])
@pytest.mark.parametrize("prev,line,theme,theme_only",[
    ("I remember grief","I still",None,False),
    ("I remember hope","I still",None,False),
    ("I remember shame","I will never",None,False),
    ("I remember motion","I still",None,False),
    ("moon","",None,False),
    ("forget","",None,False),
    ("I walk alone at night","I search","love",True),
    ("I walk alone at night","I search","related",True),
])
def test_line_classified_pre_cap_parity_p411(engine,names,prev,line,theme,theme_only):
    for limit in (1,40):
        actual=engine.line_help(prev,line,theme=theme,theme_only=theme_only,limit=limit,
                                include_names=names,classified_only=True)
        fit,expected=reference(engine,prev,line,names=names,limit=limit,theme=theme,theme_only=theme_only)
        assert actual["fits_count"]==fit and actual["suggestions"]==expected
        default=engine.line_help(prev,line,theme=theme,theme_only=theme_only,include_names=names,limit=limit)
        assert default==engine.line_help(prev,line,theme=theme,theme_only=theme_only,
                                         include_names=names,limit=limit,classified_only=False)
        for tier in actual["suggestions"].values():
            for row in tier:
                assert engine.verified_result_word(row["word"]) or (names and row["word"] in engine.case_only)

def test_line_classified_preserves_legitimate_slang_and_opted_names_p411(engine):
    def words(prev,names):
        return {r["word"] for t in engine.line_help(prev,"",limit=500,include_names=names,classified_only=True)["suggestions"].values() for r in t}
    assert {"hoon","choon"}<=words("moon",False)
    assert {"collette","odette","paulette"}<=words("forget",True)
    assert not {"collette","odette","paulette"}&words("forget",False)

def test_line_classified_full_offline_cohort_evidence_p411():
    import json
    from pathlib import Path
    docs=Path(__file__).resolve().parents[1]/"docs"
    proof=json.loads((docs/"line-classified-cohort-p411.json").read_text())
    assert proof["primary"]==proof["phone/"]
    c=proof["primary"]
    assert c["cases"]==128 and c["default_exact"] and c["python_exact"]
    assert c["distinct_unclassified_omitted"]==len(c["unclassified_omitted"])==221
    assert c["default_named_off_rows"]==3131 and c["classified_named_off_rows"]==2871
    assets=json.loads((docs/"line-classified-assets-p411.json").read_text())
    assert assets["assets"]==286 and assets["unchanged"]==278 and assets["data_exact"]
    assert set(assets["changed"])=={s+n for s in ("","phone/") for n in ("index.html","api-shim.js","sw.js","app.js")}
