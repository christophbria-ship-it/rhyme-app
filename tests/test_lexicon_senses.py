"""Reviewed morphology must not connect known unrelated dictionary senses."""
from build_lexicon import inflection_references


def test_medication_plural_never_inherits_education_degree_p300():
    info={
        "med":{"conf":"dict","pos":["n"],"prons":["M EH1 D"]},
        "meds":{"conf":"dict","pos":["n"],"prons":["M EH1 D Z"]},
        "bed":{"conf":"dict","pos":["n"],"prons":["B EH1 D"]},
        "beds":{"conf":"dict","pos":["n"],"prons":["B EH1 D Z"]},
    }
    shards={"m":{"med":[["noun","a master's degree in education",[],[]]]},
            "b":{"bed":[["noun","furniture for sleeping",[],[]]]}}
    # Test both the regular-suffix and exception-table pathways.
    for listed in ({},{"meds":["med"]}):
        exceptions={"noun":listed,"verb":{},"adj":{},"adv":{}}
        refs=inflection_references(shards,info,exceptions)
        assert "meds" not in refs.get("m",{})
        assert refs["b"]["beds"]==[("noun","bed")]
