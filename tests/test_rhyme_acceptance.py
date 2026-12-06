"""Writer-facing acceptance cases, independent of internal scoring weights."""
import pytest


@pytest.mark.parametrize("query,expected,tier", [
    ("orange", "porridge", "slant"),
    ("month", "once", "near"),
    ("banjo", "tango", "slant"),
    ("purple", "circle", "near"),
    ("silver", "quicksilver", "perfect"),
    ("frozen", "chosen", "perfect"),
    ("colonel", "kernel", "perfect"),
    ("through", "threw", "perfect"),
    ("bough", "plough", "perfect"),
    ("rain", "reign", "perfect"),
    ("wind", "pinned", "perfect"),
    ("wind", "mind", "perfect"),
    ("night", "light", "perfect"),
    ("nation", "station", "perfect"),
])
def test_recognizable_rhymes(engine, query, expected, tier):
    result = engine.rhymes(query, limit=5000)
    assert expected in {item["word"] for item in result[tier]}
    assert all(query != item["word"] for group in ("perfect", "near", "slant") for item in result[group])


@pytest.mark.parametrize("query,not_perfect", [
    ("bough", "cough"),
    ("through", "though"),
    ("mat", "mate"),
    ("orange", "porridge"),
    ("orange", "door hinge"),
    ("night", "mint"),
    ("nation", "notion"),
    ("purple", "nurple"),
])
def test_no_false_perfect_claim(engine, query, not_perfect):
    result = engine.rhymes(query, limit=5000)
    assert not_perfect not in {item["word"] for item in result["perfect"]}


def test_internal_pairs_are_sound_based_and_stay_inside_the_line(engine):
    verse="[Chorus]\nBright light cuts the night\nThe month comes once\nCat cat sleeps\nFight the fyte in the sky"
    data=engine.analyze(verse)
    tag, bright, month, repeat, guessed=data["lines"]
    assert tag["section"] == "Chorus" and not tag.get("internal")
    pairs={(p["left"],p["right"],p["tier"]) for p in bright["internal"]}
    assert ("bright","light","perfect") in pairs and ("light","night","perfect") in pairs
    assert [(p["left"],p["right"],p["tier"]) for p in month["internal"]] == [("month","once","near")]
    assert repeat["internal"] == [] and guessed["internal"] == []
    assert all(p["start"] < p["end"] < len(bright["words"]) for p in bright["internal"])
