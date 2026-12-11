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


def test_verified_rhymes_keep_tight_ends_and_dictionary_words(engine):
    tickets = engine.rhymes("tickets", limit=1000, verified_words=True)
    assert "biscuits" in {item["word"] for item in tickets["near"]}
    assert "crickets" in {item["word"] for item in tickets["perfect"]}
    assert "pickups" not in {item["word"] for item in tickets["near"]}
    assert not tickets["slant"]
    fields = engine.rhymes("fields", limit=1000, verified_words=True)
    assert "feels" in {item["word"] for item in fields["near"]}
    assert "please" not in {item["word"] for tier in ("perfect", "near") for item in fields[tier]}
    forget = engine.rhymes("forget", limit=1000, verified_words=True)
    assert {"silhouette", "regret", "baguette"} <= {item["word"] for item in forget["perfect"]}
    assert not {"burnett", "tibet", "et", "shtetl"} & {item["word"] for tier in ("perfect", "near") for item in forget[tier]}
    assert not engine.rhymes("glorbify", verified_words=True)["perfect"]
    suggestions = engine.suggest("nigh", verified_words=True)
    assert "night" in suggestions and all(engine.verified_result_word(w) for w in suggestions)


@pytest.mark.parametrize("query,near,unrelated", [
    ("banjo", {"tango", "mango", "fandango"}, {"window", "banjos", "bongo"}),
    ("orange", {"porridge"}, {"sponge", "arrange"}),
    ("rhythm", {"prism", "schism"}, {"ribbon", "rhythms", "random"}),
    ("depth", {"death", "breath"}, {"steps", "reps", "debt"}),
    ("purple", {"circle", "turtle"}, {"people", "apple"}),
    ("time", {"line"}, {"trim", "tame"}),
    ("world", {"word", "heard"}, {"would", "weld"}),
    ("month", {"once"}, {"mouth", "moth"}),
    ("tickets", {"biscuits"}, {"pickups", "pockets"}),
])
def test_expanded_close_rhymes_keep_shared_vowels_and_consonant_anchors(engine, query, near, unrelated):
    result = engine.rhymes(query, verified_words=True, limit=1000)
    close = [item["word"] for item in result["near"]]
    perfect = {item["word"] for item in result["perfect"]}
    assert near <= set(close)
    assert not unrelated & (set(close) | perfect)
    assert not set(close) & perfect
    assert len(set(close)) == len(close)
    assert not result["slant"]
    assert all(engine.verified_result_word(w) for w in set(close) | perfect)


def test_expanded_rhymes_do_not_pad_an_already_rich_perfect_list(engine):
    result = engine.rhymes("forget", verified_words=True, limit=1000)
    assert result["perfect_total"] >= 30
    assert result["near_total"] < result["perfect_total"]
