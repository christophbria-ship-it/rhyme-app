"""Related rhymes v2 (GloVe+ConceptNet association x multi-syllable rhyme quality), phrases, brainstorm verify,
AI-line ranking, rhyme density, echo words."""
import os, pytest

def rel(engine, w, **kw): return engine.related(w, limit=1000, **kw)

def test_snow_related_plentiful(engine):
    r = engine.related("snow"); words = [x["word"] for x in r["related"]]; phrases = [p["text"] for p in r["phrases"]]
    assert r["in_vocab"] and len(words) >= 100, len(words)                       # spec: >= 40; target 100-300
    assert len(words) + len(phrases) >= 150
    hits = {"cold", "glow", "below", "frozen", "let it go"} & (set(words) | set(phrases))
    assert len(hits) >= 4, hits
    assert {"blow", "below", "glow", "low", "flow"} & set(words[:20]), words[:20]
    assert any(p.endswith(("go", "glow", "flow", "blow", "ago")) and len(p.split()) >= 3 for p in phrases), phrases[:20]

@pytest.mark.parametrize("w,must", [("night", {"light", "bright", "fight", "sight"}), ("heart", {"apart", "start", "part"}), ("love", {"above"}), ("rain", {"pain"})])
def test_common_words_plentiful(engine, w, must):
    r = engine.related(w); words = [x["word"] for x in r["related"]]
    assert len(words) >= 100 and len(r["phrases"]) >= 20, (len(words), len(r["phrases"]))
    assert must <= set(words[:60]), words[:60]

def test_groups_and_fields(engine):
    r = engine.related("snow")
    g = {x["group"] for x in r["related"]}; assert g <= {"perfect", "multi", "slant"} and len(g) == 3
    assert set(r["groups"]) >= {"perfect", "multi", "slant"}
    multi = [x for x in r["related"] if x["group"] == "multi"]; assert multi and all(x["syllables"] >= 2 for x in multi)
    for x in r["related"]:
        assert x["tier"] in ("perfect", "near", "slant", "assonant") and 0 < x["score"] and x["matched"] >= 0
        if x["group"] == "perfect": assert x["tier"] in ("perfect", "near")
    sc = [x["score"] for x in r["related"]]; assert sc == sorted(sc, reverse=True)
    assert all(x["word"] not in ("so", "though", "snows", "snowy", "thereof") for x in r["related"])
    perfect = {x["word"] for x in r["related"] if x["tier"] == "perfect"}; assert {"below", "low", "slow"} <= perfect

def test_multisyllable_matches(engine):
    r = rel(engine, "frozen"); words = {x["word"]: x for x in r["related"]}
    assert "chosen" in words and words["chosen"]["tier"] == "perfect" and words["chosen"]["matched"] >= 2

def test_related_phrases(engine):
    r = engine.related("snow")
    assert 20 <= len(r["phrases"]) <= 80
    for p in r["phrases"]:
        assert 2 <= len(p["text"].replace("-", " ").split()) <= 6 and p["tier"] in ("perfect", "near", "slant", "assonant")
    sc = [p["score"] for p in r["phrases"]]; assert sc == sorted(sc, reverse=True)
    ends = {}
    for p in r["phrases"]: ends[p["text"].split()[-1]] = ends.get(p["text"].split()[-1], 0) + 1
    assert max(ends.values()) <= 4

def test_related_oov_and_errors(engine):
    r = engine.related("glorbify"); assert not r["in_vocab"] and r["related"] == [] and r["phrases"] == []
    with pytest.raises(ValueError): engine.related("<b>")

def test_related_theme_mode(engine):
    r = engine.rhymes("snow", theme="related", limit=5000)
    on = {x["word"] for x in r["perfect"] if x["themed"]}; assert {"below", "low", "slow"} <= on
    flags = [x["themed"] for x in r["perfect"]]; assert flags == sorted(flags, reverse=True)
    only = engine.rhymes("snow", theme="related", theme_only=True, limit=5000)
    assert only["perfect"] and all(x["themed"] for x in only["perfect"]) and len(only["perfect"]) < len(r["perfect"])

def test_related_min_freq(engine):
    r = engine.related("night", min_freq=4.5)
    assert r["related"] and all(x["freq"] >= 4.5 for x in r["related"])

def test_assoc_data_size():
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "assoc")
    files = os.listdir(d); assert sum(os.path.getsize(os.path.join(d, f)) for f in files) < 16_000_000
    assert max(os.path.getsize(os.path.join(d, f)) for f in files) < 2_500_000   # lazy-loaded per stressed vowel

def test_verify_brainstorm(engine):
    v = engine.verify("snow", ["glow", "let it go", "below zero", "white glow", "cold", "banana", "snow", "<b>", "overflow"])
    by = {x["text"]: x for x in v["items"]}
    assert by["glow"]["group"] == "perfect" and by["let it go"]["group"] == "phrase" and by["let it go"]["tier"] == "perfect"
    assert by["overflow"]["group"] == "multi" and by["white glow"]["tier"] == "perfect"
    assert "banana" not in by and "snow" not in by and "<b>" not in by and "cold" in by and by["cold"]["tier"] in ("slant", "assonant")
    with pytest.raises(ValueError): engine.verify("snow", "nope")
    with pytest.raises(ValueError): engine.verify("snow", ["x"] * 201)

def test_rank_lines(engine):
    r = engine.rank_lines("walking through the falling snow", ["The city sleeps in frozen light", "Feeling the winter in my bones",
        "walking through the falling snow", "Our footprints fading as we go", "The world is hushed and white below", "",
        "I miss you so though", "calling through the crawling snow"])
    by = {x["text"]: x for x in r["lines"]}
    assert by["The world is hushed and white below"]["tier"] == "perfect" and by["walking through the falling snow"]["tier"] == "repeat"
    assert by["I miss you so though"]["filler"] and by["I miss you so though"]["score"] < 40
    assert by["The city sleeps in frozen light"]["tier"] == "none" and not by["The city sleeps in frozen light"]["keep"]
    assert r["end"] == "snow" and r["syllables"] == 7
    sc = [x["score"] for x in r["lines"]]; assert sc == sorted(sc, reverse=True) and all(0 <= s <= 100 for s in sc)
    assert r["lines"][0]["tier"] == "perfect" and r["lines"][0]["keep"]
    assert engine.rank_lines("I love the night", ["we dance till the morning light"])["lines"][0]["tier"] == "perfect"

def test_rank_multi_and_internal_beats_plain(engine):
    r = engine.rank_lines("walking through the falling snow", ["the river by the road below", "the stars are calling, crawling slow"])
    a, b = sorted(r["lines"], key=lambda x: x["text"])
    assert b["text"].startswith("the stars") and b["internal"] >= 1 and b["score"] > a["score"]
    c = engine.rank_lines("my heart is frozen", ["the path I've chosen", "we drank a soda"])["lines"]
    assert c[0]["text"].startswith("the path") and c[0]["tier"] == "perfect"

@pytest.mark.parametrize("args", [("", ["a"]), ("snow", "nope"), ("snow", ["x"] * 41), ("snow", ["x" * 201]), ("x" * 201, ["a"]), ("!!!", ["a"])])
def test_rank_lines_validation(engine, args):
    with pytest.raises(ValueError): engine.rank_lines(*args)

def test_rhyme_density(engine):
    plain = engine.analyze("I went to the store today\nthe weather was fine and warm\nwe ate some bread for lunch")["rhyme_density"]
    dense = engine.analyze("I'm falling, calling, crawling through the night\nstalling, sprawling, balling with the light")["rhyme_density"]
    assert 0 <= plain < dense and dense > 1.0, (plain, dense)
    assert engine.analyze("")["rhyme_density"] == 0

def test_echo_words(engine):
    e = engine.line_help("walking through the falling snow", "")["echo"]
    assert e["word"] == "falling" and {"calling", "crawling"} <= set(e["words"])

def test_rank_parrot_penalty(engine):
    r = {x["text"]: x for x in engine.rank_lines("walking through the falling snow", ["hours pass by like falling dough", "hours pass by like drifting dough"])["lines"]}
    assert r["hours pass by like falling dough"]["multi"] == 0 and r["hours pass by like falling dough"]["score"] < r["hours pass by like drifting dough"]["score"]

def test_rank_sense_and_grammar(engine):
    line = "my heart is beating like a drum"
    c = ["got my fingers snapping to the succumb", "till the feeling in my chest goes numb", "the crowd is cheering waiting for some"]
    r = {x["text"]: x for x in engine.rank_lines(line, c, sense=[9, 9, 9])["lines"]}
    assert r[c[1]]["score"] > r[c[0]]["score"] and r[c[1]]["score"] > r[c[2]]["score"]   # "the succumb" (verb after "the"), dangling "some"
    hi = engine.rank_lines(line, c, sense=[10, 10, 10])["lines"]; lo = engine.rank_lines(line, c, sense=[0, 0, 0])["lines"]
    # A verb after "the" is rejected outright, so a self-score of 10 cannot lift it. The other lines still move.
    paired = list(zip(sorted(hi, key=lambda x: x["text"]), sorted(lo, key=lambda x: x["text"])))
    assert any(a["score"] == b["score"] == 0 and a["forced"] for a, b in paired)
    assert all(a["score"] > b["score"] for a, b in paired if a["score"] or b["score"])
    assert {x["sense"] for x in hi} == {10}
    for bad in ([1, 2], [11, 0, 0], ["a", 1, 1], [True, 1, 1]):
        with pytest.raises(ValueError): engine.rank_lines(line, c, sense=bad)

def test_rank_sense_nonsense_penalty(engine):
    lines = ["my fingers tapping out a nervous gum", "till the feeling in my chest goes numb"]
    r = {x["text"]: x for x in engine.rank_lines("my heart is beating like a drum", lines, sense=[2, 8])["lines"]}
    r6 = {x["text"]: x for x in engine.rank_lines("my heart is beating like a drum", lines, sense=[6, 8])["lines"]}
    assert r[lines[0]]["sense"] == 2 and r6[lines[0]]["score"] - r[lines[0]]["score"] == 24 and r[lines[1]]["score"] > r[lines[0]]["score"]
    praised = engine.rank_lines("my heart is beating like a drum", [lines[1]], sense=[10])["lines"][0]["score"]
    neutral = engine.rank_lines("my heart is beating like a drum", [lines[1]], sense=[6])["lines"][0]["score"]
    assert praised == neutral  # a self-reported 10 is not extra credit

def test_live_worker_junk_is_rejected(engine):
    """Lines the live worker returned for snow, and slant non-words from brainstorm."""
    junk = ["every step I take is through the woe", "the city streets are empty as the tow",
            "frosty mornings turn to let it grow", "memories of you begin to bestow",
            "my footsteps quiet on the forest flow", "all about the woe"]
    good = "The world is hushed and white below"
    r = {x["text"]: x for x in engine.rank_lines("walking through the falling snow", [good, *junk], sense=[10] * 7)["lines"]}
    assert r[good]["keep"] and r[good]["score"] >= 60
    for line in junk:
        assert r[line]["score"] == 0 and not r[line]["keep"], line
    keep = {x["text"] for x in engine.verify("snow", ["soo", "forso", "beho", "kno", "all about the woe", "the tow",
                                                      "forest flow", "let it grow", "let it go", "glow", "below"])["items"]}
    assert keep == {"let it go", "glow", "below"}, keep

def test_rare_adjective_landings_are_rejected(engine):
    """Live worker v10 still returned these for "walking through the falling snow"."""
    src = "walking through the falling snow"
    bad = ["footsteps quiet on the frozen tow", "night air whispering a soft bestow"]
    good = ["The world is hushed and white below", "Our footprints fading as we go",
            "I feel the winter wind blow", "stalling in the cold below", "call someone for a tow"]
    r = {x["text"]: x for x in engine.rank_lines(src, bad + good, sense=[8] * (len(bad) + len(good)))["lines"]}
    for line in bad:
        assert r[line]["forced"] and r[line]["score"] == 0 and not r[line]["keep"], line
    for line in good:
        assert not r[line]["forced"] and r[line]["keep"] and r[line]["score"] >= 40, (line, r[line]["score"])
    # A rare noun the source already used is a real choice. A verb parked in a noun slot is not.
    kept = engine.rank_lines("the frozen tow sat in the snow", ["still stuck on the frozen tow"])["lines"][0]
    assert not kept["forced"] and kept["score"] >= 40
    still = engine.rank_lines(src, ["a soft bestow"])["lines"][0]
    assert still["forced"] and still["score"] == 0
    keep = {x["text"] for x in engine.verify("snow", bad + ["the frozen tow", "a soft bestow", "let it go", "glow", "below", "in the glow", "white glow"])["items"]}
    assert keep == {"let it go", "glow", "below", "in the glow", "white glow"}, keep

def test_verify_rejects_forced_snow_phrases(engine):
    keep = {x["text"] for x in engine.verify("snow", ["soo", "in the slow", "through the woe", "let it go", "glow", "in the glow", "white glow"])["items"]}
    assert "soo" not in keep and "in the slow" not in keep and "through the woe" not in keep
    assert {"let it go", "glow", "in the glow", "white glow"} <= keep

def test_rank_forced_snow_lines_lose(engine):
    good = "The world is hushed and white below"
    bad = ["moments lost in the silent slow", "midnight hours tick by in a steady go", "a lonely figure in the distant show"]
    r = {x["text"]: x for x in engine.rank_lines("walking through the falling snow", [good, *bad], sense=[6, 10, 10, 10])["lines"]}
    assert r[good]["keep"] and not r[good]["forced"] and r[good]["score"] >= 60
    for b in bad:
        assert r[b]["forced"] and r[b]["score"] < 40 and not r[b]["keep"], (b, r[b]["score"])
    crawl = engine.rank_lines("walking through the falling snow", ["the stars are calling, crawling slow", "Our footprints fading as we go"])["lines"]
    by = {x["text"]: x for x in crawl}
    assert not by["the stars are calling, crawling slow"]["forced"] and by["the stars are calling, crawling slow"]["keep"]
    assert not by["Our footprints fading as we go"]["forced"] and by["Our footprints fading as we go"]["keep"]

def test_verify_rejects_junk(engine):
    keep = {x["text"] for x in engine.verify("night", ["nyte", "nite", "plight", "upright", "might", "gonna be the delight", "gonna be the right",
        "gonna be the sight", "with all my might", "in plain sight"])["items"]}
    assert keep == {"plight", "upright", "gonna be the delight", "gonna be the right", "with all my might", "in plain sight"}, keep
    keep = {x["text"] for x in engine.verify("heart", ["vart", "shart", "kart", "airt", "cart", "impart", "falling apart"])["items"]}
    # P282: kart is a documented independent vehicle noun, not a typo.
    assert keep == {"cart", "kart", "impart", "falling apart"}, keep


def test_related_words_can_be_connected_by_meaning_without_rhyming(engine):
    for word, concept in [("fields", "farmland"), ("snow", "blizzard"), ("grief", "heartache")]:
        result = engine.related(word)
        assert concept in result["associations"]
        assert concept not in {x["word"] for x in result["related"]}
    assert engine.related("glorbify")["associations"] == []

def test_association_candidates_require_current_pronunciation(engine):
    from engine import association_phrase_reading
    import glob,json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/"data"/"assoc"
    audited=accepted=0
    rejected=set()
    accepted_rows=[]
    for path in sorted(root.glob("p-*.json")):
        for text,raw,source in json.loads(path.read_text()):
            if source=="cn":
                continue
            audited+=1
            if association_phrase_reading(text,raw.split(),engine.info,engine.lookup_aliases):
                accepted+=1
                accepted_rows.append(["data/assoc/"+path.name,text,raw,source])
            else:
                rejected.add(text)
    import hashlib
    delta=json.loads((root.parent.parent/"docs/expression-delta-p292.json").read_text())["association"]
    assert (audited,accepted)==(15448,15248)
    assert delta["before"]-len(delta["removed"])==delta["after"]==accepted
    assert not delta["added"] and {row[1] for row in delta["removed"]}=={"party like it's","plus a change"}
    assert hashlib.sha256(json.dumps(accepted_rows,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()==delta["after_sha256"]
    assert {"party like it's","plus a change"}<=rejected
    # P286: exactly one established colloquial phrase is restored.
    assert "chillin' like a villain" not in rejected
    assert association_phrase_reading("chillin' like a villain","CH IH1 L IH0 N L AY1 K AH0 V IH1 L AH0 N".split(),engine.info,engine.lookup_aliases)
    # P282: verified turd restores three source-recorded vulgar idioms.
    for text,raw in {"polish a turd":"P AA1 L IH0 SH AH0 T ER1 D","you can't polish a turd":"Y UW0 K AE0 N T P AA1 L IH0 SH AH0 T ER1 D","king shit of turd island":"K IH1 NG SH IH1 T AH0 V T ER1 D AY1 L AH0 N D"}.items():
        assert text not in rejected
        assert association_phrase_reading(text,raw.split(),engine.info,engine.lookup_aliases)
    # P276: the exactly documented scrum reading restores the existing phrase.
    assert "scrum up" not in rejected
    assert association_phrase_reading("scrum up","S K R AH1 M AH1 P".split(),engine.info,engine.lookup_aliases)
    # Three previously phonetic-valid but malformed normalized entries were
    # withheld in P223; two leading-hyphen artifacts were already rejected.
    assert {"e mc","th commandment","th reason why","-ounce curls","-pound gorilla"} <= rejected
    # P202 independently reviewed offence and restored this exact existing UK expression.
    assert association_phrase_reading("hanging offence","HH AE1 NG IH0 NG AH0 F EH1 N S".split(),engine.info,engine.lookup_aliases)
    # Restored documented Northern idiom following the reviewed nowt reading.
    assert association_phrase_reading("there's nowt so queer as folk","DH EH1 R Z N AW1 T S OW0 K W IH1 R AE0 Z F OW1 K".split(),engine.info,engine.lookup_aliases)
    # P262: source-backed lexical reading replaces the formerly component-built
    # pronunciation while preserving the vector and exact written expression.
    assert "good-for-nothing" not in rejected
    assert association_phrase_reading("good-for-nothing","G UH2 D F ER0 N AH1 TH IH0 NG".split(),engine.info,engine.lookup_aliases)
    assert not association_phrase_reading("good-for-nothing","G UH1 D F AO0 R N AH1 TH IH0 NG".split(),engine.info,engine.lookup_aliases)
    assert "off-the-cuff" in rejected  # older AO1 compound sequence superseded by the reviewed AA2 reading
    assert {"we'll get throught it","ala pend that note"}<=rejected
    # New reviewed informal hitting → hittin' restores exactly this previous
    # unverified association, without changing the general rejection gate.
    assert "hittin every stop" not in rejected
    assert association_phrase_reading("hittin every stop","HH IH1 T IH0 N EH1 V ER0 IY0 S T AA1 P".split(),engine.info,engine.lookup_aliases)
    assert association_phrase_reading("from the get-go","F R AH1 M DH AH0 G EH1 T G OW1".split(),engine.info)
    assert not association_phrase_reading("from the get-go","F R AH1 M DH AH0 G EH1 T G AA1".split(),engine.info)
    for query in ("night","light","heart","snow","death","go","rap","world"):
        data=engine.related(query,limit=1000,phrases=300)
        assert data["related"] and data["phrases"]
        assert all(row["conf"] in ("dict","derived") for row in data["related"])
        assert not any(row["text"] in rejected for row in data["phrases"])
    assert "cold" in {row["word"] for row in engine.related("snow")["related"]}


def test_association_relevance_uses_current_sound_and_filtered_semantics(engine):
    from engine import REL_STOP, _svowels_ph
    # The association vowel index was compiled before the written abbreviation
    # readings were separated. Its stale IY bucket still contains lowercase id.
    engine.related("people",limit=1000,phrases=0)
    assert "id" in {w for w, _, _ in engine.assoc.group("IY")}
    examples={
        "people":({"id"},{"equal"}),
        "read":({"id","however","therefore"},{"lead"}),
        "love":({"thus"},{"above"}),
        "heart":({"cannot"},{"apart"}),
        "death":({"nevertheless","nonetheless","hence","however","therefore"},{"breath"}),
        "world":({"furthermore"},{"word"}),
        "go":({"moreover"},{"show"}),
        "snow":(set(),{"glow","cold"}),
    }
    for query,(excluded,positive) in examples.items():
        result=engine.related(query,limit=100000,phrases=0)
        rows={r["word"]:r for r in result["related"]}
        assert not excluded&rows.keys(),(query,excluded&rows.keys())
        assert positive<=rows.keys(),(query,positive-rows.keys())
        assert not REL_STOP&rows.keys()
        anchors=set(_svowels_ph([p.split() for p in engine.info[query]["prons"]]))
        for word,row in rows.items():
            if row["tier"]=="assonant":
                assert anchors.intersection(_svowels_ph([p.split() for p in engine.info[word]["prons"]])),(query,word)
        assert engine.related_set(query)==set(result["associations"])|rows.keys()
    # A raw-neighbour filter must not be bypassed just because the caller
    # switched on the related theme instead of semantic-only search.
    for query,excluded in [("company","ceo"),("mark","mike"),("john","joe")]:
        assert excluded in engine.assoc.query(query)[2]
        assert excluded not in engine.related_set(query)
    # Grammar words remain useful as rhymes, just not as topical evidence.
    assert "thus" in {r["word"] for r in engine.rhymes("bus",limit=5000,verified_words=True)["perfect"]}
    assert "farmland" in engine.related("fields")["associations"]


def test_phrase_import_does_not_erase_meaningful_numbers_or_symbols():
    # The historical one-off importer also reads cached source corpora at
    # module import time. Exercise its pure cleaner without rebuilding or
    # overwriting the preserved raw source corpus.
    import ast
    import re
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "build_phrases.py"
    tree = ast.parse(path.read_text())
    fn = next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=="clean")
    namespace = {"re":re}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),"exec"),namespace)
    clean=namespace["clean"]
    for original in ("E=mc²","11th commandment","13th reason why","12-ounce curls","800-pound gorilla","15 minutes of fame"):
        assert clean(original)==""
    assert clean("X marks the spot")=="x marks the spot"
    assert clean("Nudge nudge, wink wink")=="nudge nudge wink wink"
    assert clean("There’s nowt so queer as folk")=="there's nowt so queer as folk"
