from tools.audit_mobile_search_speed import summarize,p95,PROFILES,QUERIES,select_profiles


def test_percentile_and_gate_keep_adverse_latencies():
    samples=[
        {"word":"fast","kind":"typical","state":"done","ms":20,"frame_ms":35},
        {"word":"slow","kind":"typical","state":"done","ms":100,"frame_ms":115},
        {"word":"edge","kind":"edge","state":"empty","ms":300,"frame_ms":315},
        {"word":"missing","kind":"typical","state":"timeout","ms":20000,"frame_ms":None}
    ]
    result=summarize(samples)
    assert result["total"]==4 and result["completed"]==3
    assert result["typical_nonempty"]["median_ms"]==60
    assert result["typical_nonempty"]["p95_ms"]==100
    assert result["typical_nonempty"]["over_100_ms"]==1
    assert result["all_completed"]["over_100_ms"]==2
    assert result["empty"]==["edge"]
    assert result["errors_or_timeouts"]==[{"word":"missing","state":"timeout"}]
    assert p95([]) is None


def test_fixed_profiles_and_queries_use_distinct_samples():
    assert [p["cpu"] for p in PROFILES]==[1,2,4]
    assert len({q["word"] for q in QUERIES})==16
    assert sum(q["kind"]=="typical" for q in QUERIES)==12


def test_profile_selection_preserves_default_and_rejects_unknown():
    import pytest
    assert select_profiles()==PROFILES
    assert select_profiles("midrange-mobile-proxy")==[PROFILES[1]]
    with pytest.raises(ValueError):select_profiles("nonexistent phone")
