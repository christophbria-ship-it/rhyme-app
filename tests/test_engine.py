import pytest
def words(r, tier): return {x["word"] for x in r[tier]}

def test_vocab_size(engine): assert len(engine.words) > 120000

@pytest.mark.parametrize("w,expected", [
    ("cat", {"hat", "bat", "that", "flat"}), ("light", {"night", "bright", "write", "bite"}),
    ("phlegm", {"them", "gem", "stem"}),          # uncommon spelling
    ("colonel", {"journal", "eternal", "kernel"}), # spelling unrelated to sound
    ("through", {"blue", "do", "true"}), ("tough", {"rough", "stuff", "enough"}),
    ("silver", {"quicksilver"}),                    # multi-syllable perfect
    ("nation", {"station", "creation", "relation"}),
    ("computer", {"commuter", "polluter"}),
])
def test_perfect(engine, w, expected):
    assert expected <= words(engine.rhymes(w, limit=5000), "perfect")

def test_multisyllable_score(engine):
    r = engine.rhymes("nation", limit=5000)
    m = {x["word"]: x["matched_syllables"] for x in r["perfect"]}
    assert m["station"] == 2 and m["dissipation"] >= 2
    r = engine.rhymes("combat", limit=5000)
    assert {x["word"]: x["matched_syllables"] for x in r["perfect"]}.get("wombat", 0) >= 2

@pytest.mark.parametrize("w", ["orange", "month", "purple"])
def test_famously_hard_words_get_near_or_slant(engine, w):
    r = engine.rhymes(w, limit=5000)
    assert r["known"] and len(r["near"]) + len(r["slant"]) > 0
    assert w not in words(r, "perfect") | words(r, "near") | words(r, "slant")

def test_month_near(engine): assert "once" in words(engine.rhymes("month", limit=5000), "near")
def test_orange_no_common_perfect(engine):
    assert not [x for x in engine.rhymes("orange")["perfect"] if x["freq"] >= 3]
def test_purple_near(engine): assert {"circle", "turtle"} <= words(engine.rhymes("purple", limit=5000), "near")

def test_tiers_disjoint(engine):
    r = engine.rhymes("love", limit=100000)
    p, n, s = words(r, "perfect"), words(r, "near"), words(r, "slant")
    assert not (p & n) and not (p & s) and not (n & s) and "dove" in p

def test_oov_guess(engine):
    r = engine.rhymes("glorbify")
    assert not r["known"] and r["guessed_from"] and len(r["perfect"]) > 0
    assert "identify" in words(engine.rhymes("zzentify", limit=5000), "perfect")

def test_oov_nothing(engine):
    r = engine.rhymes("q")
    assert isinstance(r["perfect"], list)

def test_case_and_whitespace(engine):
    assert engine.rhymes("  CAT ")["word"] == "cat"

@pytest.mark.parametrize("bad", ["", "123", "a b<script>", "x" * 60])
def test_invalid(engine, bad):
    with pytest.raises(ValueError): engine.rhymes(bad)

def test_filters(engine):
    r = engine.rhymes("cat", syllables=[2], pos=["n"], min_len=5, max_len=8, min_freq=2, limit=5000)
    allx = r["perfect"] + r["near"] + r["slant"]
    assert allx and all(x["syllables"] == 2 and "n" in x["pos"] and 5 <= x["len"] <= 8 and x["freq"] >= 2 for x in allx)

def test_sorts(engine):
    f = [x["freq"] for x in engine.rhymes("day", sort="freq")["perfect"]]; assert f == sorted(f, reverse=True)
    a = [x["word"] for x in engine.rhymes("day", sort="alpha")["perfect"]]; assert a == sorted(a)
    l = [x["len"] for x in engine.rhymes("day", sort="length")["perfect"]]; assert l == sorted(l)

def test_suggest(engine):
    s = engine.suggest("rhy"); assert "rhyme" in s and len(s) <= 8
    assert engine.suggest("") == [] and engine.suggest("zzzzqqq") == []

# ---- tighter slant rhymes ----
JUNK = {"the", "a", "of", "and", "to", "it", "is", "what", "have", "that", "was", "but", "just", "up", "one"}
@pytest.mark.parametrize("w", ["cat", "month", "dog", "love", "day", "go", "it", "night"])
def test_slant_no_function_word_junk(engine, w):
    s = words(engine.rhymes(w, limit=100000), "slant")
    assert not (s & (JUNK - {w})), s & JUNK

@pytest.mark.parametrize("w", ["cat", "month", "silver", "orange", "love", "dog"])
def test_slant_shares_stressed_vowel_or_consonants(engine, w):
    from build_index import rhyme_tail, strip, VOWELS
    def sv(ph): return next(strip(p) for p in rhyme_tail(ph) if strip(p) in VOWELS)
    tv = {sv(p.split()) for p in engine.info[w]["prons"]}
    r = engine.rhymes(w, limit=100000)
    for x in r["slant"]:
        assert x["score"] >= 0.6
        cv = {sv(p.split()) for p in engine.info[x["word"]]["prons"]}
        if not (tv & cv):  # consonance-only matches must keep the full consonant skeleton
            assert x["score"] == 0.6

def test_slant_examples(engine):
    assert {"bad", "camp"} & words(engine.rhymes("cat", limit=100000), "slant")
    s = words(engine.rhymes("cat", limit=100000), "slant"); assert "cash" not in s and "back" not in s
    assert {"storage", "porridge"} <= words(engine.rhymes("orange", limit=100000), "slant")
    assert {"river", "deliver"} <= words(engine.rhymes("silver", limit=100000), "slant")

def test_slant_volume_reasonable(engine):
    for w in ["cat", "month", "dog", "it"]:
        assert engine.rhymes(w, min_freq=3, limit=100000)["slant_total"] < 400

def test_slant_sorted_by_score(engine):
    r = engine.rhymes("silver", limit=100000)["slant"]
    for dict_group in (True, False):
        sc = [x["score"] for x in r if (x["conf"] == "dict") == dict_group]; assert sc == sorted(sc, reverse=True)

# ---- POS for inflected forms ----
@pytest.mark.parametrize("w,tag", [("cats", "n"), ("churches", "n"), ("studies", "n"), ("walked", "v"), ("stopped", "v"),
                                   ("running", "v"), ("happier", "adj"), ("biggest", "adj"), ("rhymes", "n")])
def test_inflected_pos(engine, w, tag): assert tag in engine.info[w]["pos"]

def test_pos_coverage(engine):
    assert sum(1 for v in engine.info.values() if v["pos"]) > 50000

def test_nonnegotiable_closed_spelling_is_a_verified_adjective(engine):
    closed = engine.info["nonnegotiable"]
    hyphenated = engine.info["non-negotiable"]
    assert closed["conf"] == hyphenated["conf"] == "dict"
    assert closed["prons"] == hyphenated["prons"]
    assert "adj" in closed["pos"]
    rows = engine.rhymes("non-negotiable", limit=5000, verified_words=True, pos=["adj"])["perfect"]
    assert [row["word"] for row in rows].count("nonnegotiable") == 1

# ---- expanded vocabulary (wordfreq + derived / g2p pronunciations) ----
def test_vocab_doubled(engine):
    assert len(engine.words) > 240000
    c = {}
    for v in engine.info.values(): c[v["conf"]] = c.get(v["conf"], 0) + 1
    assert c["dict"] > 120000 and c["derived"] > 15000 and c["g2p"] > 80000

@pytest.mark.parametrize("w,conf", [("covid", "dict"), ("emojis", "g2p"), ("rizz", "dict"), ("podcasts", "dict"),
                                    ("tweeting", "dict"), ("hashtags", "derived")])
def test_new_words_present(engine, w, conf):
    assert engine.info[w]["conf"] == conf and engine.rhymes(w)["known"]

def test_derived_inflection_pron(engine):
    assert engine.info["tweeting"]["prons"] == ["T W IY1 T IH0 NG"]
    assert engine.info["hashtags"]["prons"][0].endswith("G Z") and engine.info["podcasts"]["prons"][0].endswith("T S")

def test_new_words_rhyme(engine):
    assert "covid" in words(engine.rhymes("ovid", limit=5000), "perfect") | words(engine.rhymes("ovid", limit=5000), "near")
    assert {"fizz", "biz"} <= words(engine.rhymes("rizz", limit=5000), "perfect")

def test_generated_ranked_after_dictionary(engine):
    r = engine.rhymes("cat", limit=5000)["perfect"]
    conf = [x["conf"] == "dict" for x in r]; assert conf == sorted(conf, reverse=True) and not all(conf)

def test_no_abbreviation_junk(engine):
    for w in ["atc", "grt", "att"]:
        assert engine.info.get(w, {"conf": "dict"})["conf"] == "dict"

def test_popularity_filter_hides_obscure(engine):
    r = engine.rhymes("cat", min_freq=3, limit=5000)
    assert all(x["freq"] >= 3 for x in r["perfect"] + r["near"] + r["slant"])
    assert r["perfect_total"] < engine.rhymes("cat", limit=5000)["perfect_total"] / 2

def test_api_limit_raised(engine):
    r = engine.rhymes("cat", limit=5000); assert len(r["slant"]) == r["slant_total"] > 400  # old UI cap was 400


def test_near_keeps_a_shared_ending_cluster(engine):
    for word, close in [("fields", "feels"), ("feels", "fields"), ("worlds", "whirls")]:
        d = engine.rhymes(word, limit=5000)
        assert close in {x["word"] for x in d["near"]}
        assert close not in {x["word"] for t in ("perfect", "slant") for x in d[t]}
    d = engine.rhymes("fields", limit=5000)
    assert {"shields", "yields", "wields"} <= {x["word"] for x in d["perfect"]}
    assert "please" not in {x["word"] for t in ("perfect", "near") for x in d[t]}


@pytest.mark.parametrize("word,original,alternative", [
    ("house", "HH AW1 S", "HH AW1 Z"),
    ("mouth", "M AW1 TH", "M AW1 DH"),
    ("entrance", "EH1 N T R AH0 N S", "IH0 N T R AE1 N S"),
    ("refuse", "R AH0 F Y UW1 Z", "R EH1 F Y UW2 S"),
    ("row", "R OW1", "R AW1"),
    ("does", "D AH1 Z", "D OW1 Z"),
])
def test_additional_readings_indexed_once(engine, word, original, alternative):
    from build_index import keys
    readings = engine.info[word]["prons"]
    assert readings[0] == original
    assert readings.count(alternative) == 1
    index = engine.words.index(word)
    for name, key in zip(("perfect", "family", "asson", "conson"), keys(alternative.split())):
        assert engine.idx[name][key].count(index) == 1, (word, name, key)


@pytest.mark.parametrize("word,match", [
    ("house", "browse"), ("house", "mouse"), ("entrance", "dance"),
    ("row", "cow"), ("row", "show"), ("does", "rose"), ("does", "buzz"),
])
def test_alternate_ending_reciprocal(engine, word, match):
    for query, target in [(word, match), (match, word)]:
        assert target in words(engine.rhymes(query, limit=5000), "perfect"), query

def test_reviewed_written_abbreviations(engine):
    from build_index import REVIEWED_WORDS
    expected={"rd":"road","blvd":"boulevard","dept":"department","approx":"approximately",
              "prof":"professor","ave":"avenue","dr":"doctor","st":"saint","vs":"versus",
              "mr":"mister","mrs":"missus"}
    for short,expanded in expected.items():
        row=REVIEWED_WORDS[short]
        assert row["register"]=="Written abbreviation" and row["url"].startswith("https://dictionary.cambridge.org/")
        assert engine.verified_result_word(short)
        assert set(engine.info[short]["prons"]) & set(engine.info[expanded]["prons"])
        assert set(row["expanded_readings"])==set(engine.info[short]["prons"])
        plain=engine.rhymes(short,verified_words=True)
        dotted=engine.rhymes(short+".",verified_words=True)
        assert plain==dotted and engine.word_info(short+".")["known"]
    assert engine.info["dr"]["prons"]==["D R AY1 V","D AA1 K T ER0"]
    assert engine.info["st"]["prons"]==["S T R IY1 T","S EY1 N T"]
    assert "AA1 V EY2" in engine.info["ave"]["prons"]
    assert "P R AA1 F" in engine.info["prof"]["prons"]
    assert engine.word_info("etc.")["known"]
    assert not engine.word_info("zzqx.")["known"]
    original="Dr. Lee saw Mr. Smith\nI left the dept.\nMain Rd."
    assert "\n".join(x["text"] for x in engine.analyze(original)["lines"])==original

def test_acronyms_and_initialisms_preserve_case_and_spoken_words(engine):
    from build_index import REVIEWED_WORDS
    for word in ["nasa","nato","unesco","unicef","asap","fbi","gps","usb","dna"]:
        entry=REVIEWED_WORDS[word]
        assert entry["display"]==word.upper()
        assert engine.verified_result_word(word)
        assert entry["phones"] in engine.info[word]["prons"]
    for lower,upper,ordinary,spelled in [
        ("us","US","AH1 S","Y UW2 EH1 S"),
        ("ai","AI","AY1","EY1 AY1"),
        ("id","ID","IH1 D","AY1 D IY1"),
        ("it","IT","IH1 T","AY2 T IY1"),
    ]:
        canonical=".".join(lower)+"."
        for written in [upper,canonical,canonical.upper(),canonical.upper()[:-1]]:
            reading=engine.word_info(written)
            assert reading["norm"]==canonical and reading["known"] and reading["syllables"]==2
            assert engine.rhymes(written,verified_words=True)["pronunciations"]==[spelled]
        assert ordinary in engine.info[lower]["prons"] and spelled not in engine.info[lower]["prons"]
        assert engine.word_info(lower)["syllables"]==1
        assert engine.verified_result_word(lower) and engine.verified_result_word(canonical)
    original="They saw us\nThey saw US\nMeet ID\nMeet id\nWe use AI\nIt is IT\nU.S. and A.I."
    data=engine.analyze(original)
    assert "\n".join(row["text"] for row in data["lines"])==original
    assert [r["words"][-1]["norm"] for r in data["lines"]]==["us","u.s.","i.d.","id","a.i.","i.t.","a.i."]
    found=engine.verify("yes",["US","us","less"])["items"]
    assert any(x["text"]=="US" and x["tier"]=="perfect" for x in found)
    assert not any(x["text"]=="US" and x["tier"]=="perfect" for x in engine.verify("fuss",["US","bus"])["items"])

def test_reviewed_compound_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    entries="soundscape wordplay heartstrings songwriting beatboxing beatboxer backbeat soundboard windblown sandcastle sandcastles foghorn babysit nonwhite nonpaying soundcheck overdub".split()
    for word in entries:
        row=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word)
        assert row["phones"] in engine.info[word]["prons"]
        assert set(row["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word[:-1],limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["heartstrings"]["prons"]==["HH AA1 R T S T R IH0 NG Z"]
    assert engine.info["overdub"]["prons"]==["OW2 V ER0 D AH1 B"]
    assert engine.info["sandcastles"]["conf"]=="derived"
    assert engine.info["sandcastles"]["prons"][0]==engine.info["sandcastle"]["prons"][0]+" Z"
    for pair in [("babysit","baby-sit"),("nonwhite","non-white"),("nonpaying","non-paying"),("overdub","club")]:
        for a,b in [pair,pair[::-1]]:
            assert b in {r["word"] for r in engine.rhymes(a,limit=5000,verified_words=True)["perfect"]},(a,b)

def test_verified_hyphenated_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    entries="lo-fi low-fi singer-songwriter old-school high-pitched low-pitched one-liner hard-hitting life-changing heart-wrenching mind-blowing jaw-dropping off-the-cuff hand-me-down make-believe back-to-back sun-baked over-the-top self-esteem self-doubt finger-picking fingerpicking".split()
    for word in entries:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word) and entry["phones"] in engine.info[word]["prons"]
        assert entry["pos"] and set(entry["pos"])<=set(engine.info[word]["pos"])
        for sep in ("-","‐","‑"):
            written=word.replace("-",sep)
            assert engine.word_info(written)["norm"]==word
            assert engine.word_info(written)["known"]
            assert engine.rhymes(written,verified_words=True)["pronunciations"]==engine.info[word]["prons"]
    for pair in [("lo-fi","low-fi"),("finger-picking","fingerpicking"),("high-pitched","low-pitched")]:
        for a,b in [pair,pair[::-1]]:
            assert b in {r["word"] for r in engine.rhymes(a,limit=5000,verified_words=True)["perfect"]},(a,b)
    original="That old‑school singer‐songwriter\nA one-liner, off‑the‑cuff\nFinger‑picking through self‐doubt"
    analyzed=engine.analyze(original)
    assert "\n".join(r["text"] for r in analyzed["lines"])==original
    assert [r["words"][-1]["norm"] for r in analyzed["lines"]]==["singer-songwriter","off-the-cuff","self-doubt"]

def test_documented_vocalizations_not_invented_words(engine):
    from build_index import REVIEWED_WORDS
    entries="uh-huh hmm shh phew whew whoa ah uh um ugh nah yep yup nope yikes ow ouch oi oy yippee yo hey psst woah umm argh boop boing woo-hoo woohoo doo-wop pow".split()
    for word in entries:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word) and entry["phones"] in engine.info[word]["prons"]
        assert engine.word_info(word)["known"]
    assert engine.info["boing"]["prons"]==["B OY1 NG"]
    assert engine.info["woohoo"]["conf"]=="derived"
    assert engine.info["woah"]["conf"]=="derived"
    assert engine.info["hmm"]["prons"]==["HH M","HH AH1 M"]
    for word in ("psst","shh"):
        assert engine.word_info(word)["syllables"]==0 and engine.word_info(word)["stress"]==""
    result=engine.rhymes("flow",pos=["interj"],verified_words=True,limit=5000)
    assert {"whoa","woah","yo"}<={r["word"] for r in result["perfect"]}
    assert all("interj" in r["pos"] for rows in (result["perfect"],result["near"],result["slant"]) for r in rows)
    assert not engine.word_info("zzqxvocal")["known"]
    original="Shh! Hmm, psst!\nWoo-hoo, woah\nDoo-wop boing"
    analyzed=engine.analyze(original)
    assert "\n".join(r["text"] for r in analyzed["lines"])==original
    assert all(w["known"] for line in analyzed["lines"] for w in line["words"])

def test_attested_spoken_reductions_preserve_real_readings(engine):
    from build_index import INFORMAL_WORDS
    entries="gimme lemme hafta dunno ya c'mon outta shoulda coulda woulda oughta lotta whaddya gotcha betcha dontcha didja innit tryna imma getcha yessir nothin' goin' i'mma don'tcha outa".split()
    for word in entries:
        entry=INFORMAL_WORDS[word]
        assert engine.verified_result_word(word) and entry["phones"] in engine.info[word]["prons"]
        assert engine.word_info(word)["known"]
    assert engine.info["shoulda"]["prons"]==["SH UH1 D AH0"]
    assert engine.info["coulda"]["prons"]==["K UH1 D AH0"]
    assert engine.info["woulda"]["prons"]==["W UH1 D AH0"]
    assert engine.info["tryna"]["prons"]==["T R AY1 N AH0","T R AY1 AH0 N AH0"]
    assert engine.info["imma"]["prons"]==["AY1 M AH0"]
    assert engine.info["whaddya"]["prons"]==["W AH1 D AH0 Y AH0"]
    assert engine.info["dontcha"]["pos"]==[]  # explicit pronunciation evidence, not a fabricated POS
    assert engine.info["don'tcha"]["conf"]=="derived"
    assert engine.info["i'mma"]["conf"]=="derived"
    for a,b in [("coulda","shoulda"),("woulda","coulda"),("imma","i'mma"),("dontcha","don'tcha"),("outta","outa")]:
        assert b in {r["word"] for r in engine.rhymes(a,verified_words=True,limit=5000)["perfect"]},(a,b)
    original="Imma go, shoulda stayed\nWhaddya want, dontcha know\nI'mma try, tryna rhyme\nGoin' home, nothin' left"
    data=engine.analyze(original)
    assert "\n".join(row["text"] for row in data["lines"])==original
    assert all(w["known"] for row in data["lines"] for w in row["words"])

def test_verified_uncommon_lyric_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="susurrus susurration petrichor sibilance solipsism desideratum threnody lacuna aphelion elegiac dolorous numinous crepuscular desuetude".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert engine.info[word]["prons"]==[entry["phones"]]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert not engine.info[word]["pos_inferred"]
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    for a,b in [("lacuna","tuna"),("susurration","station")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    # These published US readings must replace estimates, not supplement them.
    assert engine.info["sibilance"]["prons"]==["S IH1 B IH0 L AH0 N T S"]
    assert engine.info["elegiac"]["prons"]==["EH2 L AH0 JH EY1 AH0 K"]
    assert engine.info["desideratum"]["prons"]==["D IH0 S IH0 D AH0 R AA1 T AH0 M"]
    original="Susurrus and sibilance\nDolorous threnody\nPetrichor in the lacuna"
    lines=engine.analyze(original)["lines"]
    assert "\n".join(r["text"] for r in lines)==original
    assert all(w["known"] for r in lines for w in r["words"])

def test_documented_contemporary_slang(engine):
    from build_index import INFORMAL_WORDS
    words="noob simp stan fam bruh bougie hangry adulting delulu cheugy doomscroll doomscrolling low-key lowkey".split()
    for word in words:
        entry=INFORMAL_WORDS[word]
        assert engine.verified_result_word(word)
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["bruh"]["prons"]==["B R AH1"]
    assert engine.info["hangry"]["prons"]==["HH AE1 NG G R IY0"]
    assert engine.info["lowkey"]["prons"]==["L OW2 K IY1"]
    for a,b in [("noob","tube"),("fam","jam"),("stan","fan"),("simp","limp"),("hangry","angry"),("lowkey","low-key")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    assert "B UW1 ZH IY2" in engine.info["bougie"]["prons"]

def test_documented_street_and_hiphop_vocabulary(engine):
    from build_index import DOCUMENTED_WORDS
    words="homie homey homeboy dawg shawty shorty bling swag banger diss gangsta opp opps street-smart beatbox emcee".split()
    for word in words:
        entry=DOCUMENTED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["bling"]["prons"]==["B L IH1 NG"]
    assert engine.info["shawty"]["prons"]==["SH AO1 T IY0"]
    assert engine.info["opps"]["prons"]==["AA1 P S"]
    assert engine.info["opps"]["conf"]=="derived"
    assert set(engine.info["gangsta"]["prons"])=={"G AE1 NG S T AH0","G AE1 NG K S T AH0"}
    for a,b in [("homie","homey"),("bling","sing"),("swag","bag"),("opp","top"),("opps","tops"),("diss","kiss")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_regional_expressions(engine):
    from build_index import DOCUMENTED_WORDS
    words="y'all yinz yous youse chuffed knackered gobsmacked bairn craic eejit arvo bogan dinkum nowt owt summat toonie".split()
    for word in words:
        entry=DOCUMENTED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
        if entry.get("override_pos"):
            assert not engine.info[word]["pos"]
    assert engine.info["craic"]["prons"]==["K R AE1 K"]
    assert "Y AO2 L" in engine.info["y'all"]["prons"]
    assert "Y AA1 L" in engine.info["y'all"]["prons"]
    for a,b in [("yinz","pins"),("yous","youse"),("chuffed","stuffed"),("craic","crack"),("nowt","owt"),("toonie","loony")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    original="Y’all, yinz, youse\nNowt and summat\nCraic and a toonie"
    data=engine.analyze(original)
    assert "\n".join(r["text"] for r in data["lines"])==original
    assert all(w["known"] for r in data["lines"] for w in r["words"])

def test_verified_historical_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="manorial suzerainty villein corvée corvee prohibitionist sachem caravel legionary privateer yeoman knight-errant suffragette".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["suzerainty"]["prons"]==["S UW1 Z ER0 IH0 N T IY0"]
    assert engine.info["privateer"]["prons"]==["P R AY2 V AH0 T IH1 R"]
    assert engine.info["prohibitionist"]["prons"]==["P R OW2 HH IH0 B IH1 SH AH0 N IH0 S T"]
    assert set(engine.info["sachem"]["prons"])=={"S EY1 CH AH0 M","S AE1 CH AH0 M"}
    assert engine.info["corvee"]["conf"]=="derived"
    import pytest
    for invalid in ("corv×e","語","corvée"*10):
        with pytest.raises(ValueError,match="invalid word"):
            engine.rhymes(invalid)
    for a,b in [("villein","villain"),("corvee","corvée"),("privateer","fear"),("suffragette","regret")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    original="A villein in corvée\nA wandering knight‑errant\nThe privateer and yeoman"
    data=engine.analyze(original)
    assert "\n".join(r["text"] for r in data["lines"])==original
    assert all(w["known"] for r in data["lines"] for w in r["words"])
    assert data["lines"][0]["words"][-1]["norm"]=="corvée"

def test_verified_archaic_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="forsooth alack prithee sooth mayhap gadzooks fie methinks dost doth hath wast verily victuals forfend".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["prithee"]["prons"]==["P R IH1 DH IY0"]
    assert engine.info["victuals"]["prons"]==["V IH1 T AH0 L Z"]
    assert engine.info["gadzooks"]["prons"]==["G AE2 D Z UW1 K S"]
    assert engine.info["methinks"]["prons"]==["M IH0 TH IH1 NG K S"]
    assert not engine.info["methinks"]["pos"]
    assert "D AA1 S T" in engine.info["dost"]["prons"] and "D AH1 S T" in engine.info["dost"]["prons"]
    for a,b in [("forsooth","truth"),("sooth","truth"),("alack","back"),("gadzooks","dukes"),("fie","fly"),("forfend","end")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    original="Prithee, forsooth, methinks\nHe doth forfend\nAlack, no victuals"
    data=engine.analyze(original)
    assert "\n".join(r["text"] for r in data["lines"])==original
    assert all(w["known"] for r in data["lines"] for w in r["words"])

def test_verified_scientific_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="enthalpy chiral magnetosphere heliosphere bioluminescence perihelion perigee chromosphere lepton boson graviton tachyon chemiluminescence nucleosynthesis phototropism abiogenesis synthesis genesis".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert engine.info[word]["prons"]==[entry["phones"],*entry.get("alternate_phones",[])]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["chiral"]["prons"]==["K AY1 R AH0 L"]
    assert engine.info["tachyon"]["prons"]==["T AE1 K IY0 AA2 N"]
    assert engine.info["boson"]["prons"]==["B OW1 S AH0 N","B OW1 S AA0 N"]
    for a,b in [("chiral","viral"),("bioluminescence","chemiluminescence"),("nucleosynthesis","synthesis"),("abiogenesis","genesis")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_medical_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="anhedonia dysphoria dysarthria anoxia cyanosis paresthesia neuralgia myalgia leukocytosis catatonia akathisia analgesia anosmia dysgeusia hematoma ecchymosis petechiae".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert engine.info[word]["prons"]==[entry["phones"],*entry.get("alternate_phones",[])]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["cyanosis"]["prons"]==["S AY2 AH0 N OW1 S IH0 S"]
    assert engine.info["myalgia"]["prons"]==["M AY0 AE1 L JH AH0"]
    assert engine.info["anosmia"]["prons"]==["AE0 N AA1 Z M IY0 AH0"]
    assert engine.info["petechiae"]["prons"][0]=="P AH0 T IY1 K IY0 IY2"
    for a,b in [("anhedonia","catatonia"),("cyanosis","ecchymosis"),("ecchymosis","leukocytosis"),("neuralgia","myalgia"),("hematoma","coma")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_technical_vocabulary(engine):
    from build_index import REVIEWED_WORDS
    words="vocoder soundstage multitrack subwoofer preamp pre-amp preamplifier checksum metadata codec lossy lossless cryptography quantization virtualization resample resampling".split()
    for word in words:
        entry=REVIEWED_WORDS[word]
        assert engine.verified_result_word(word),word
        assert entry["phones"] in engine.info[word]["prons"]
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
        assert engine.word_info(word)["known"]
    assert engine.info["soundstage"]["prons"]==["S AW1 N D S T EY2 JH"]
    assert engine.info["preamp"]["prons"]==["P R IY1 AE0 M P"]
    assert engine.info["codec"]["prons"]==["K OW1 D EH0 K"]
    assert engine.info["resampling"]["prons"]==["R IY2 S AE1 M P L IH0 NG"]
    assert engine.info["pre-amp"]["conf"]=="derived"
    for a,b in [("preamp","pre-amp"),("resample","sample"),("cryptography","photography"),("quantization","virtualization")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_proper_names(engine):
    from build_index import REVIEWED_WORDS
    names="Shakespeare Beethoven Mozart Galileo Socrates Aristotle Plato Picasso Michelangelo Rembrandt Tchaikovsky Vivaldi Euripides Aeschylus Herodotus Sophocles Aristophanes".split()
    for name in names:
        word=name.lower()
        entry=REVIEWED_WORDS[word]
        assert entry["register"]=="Proper name" and entry["display"]==name
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict" and engine.info[word]["pos"]==["n"]
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert word in engine.suggest(name,limit=100,verified_words=True)
        assert engine.word_info(name)["known"]
        assert engine.word_info(name)["word"]==name
    assert engine.info["euripides"]["prons"]==["Y UH0 R IH1 P IH0 D IY0 Z","Y UH0 R IH1 P AH0 D IY2 Z"]
    assert engine.info["aeschylus"]["prons"]==["EH1 S K AH0 L AH0 S","EH1 S K IH0 L AH0 S"]
    assert engine.info["herodotus"]["prons"]==["HH AH0 R AA1 D AH0 T AH0 S"]
    assert not engine.verified_result_word("o'brien")
    assert engine.word_info("potato")["known"]
    for a,b in [("Plato","nato"),("Galileo","mayo"),("Galileo","cacao")]:
        assert b in {r["word"] for r in engine.rhymes(a,limit=5000,verified_words=True)["perfect"]}
        assert a.lower() in {r["word"] for r in engine.rhymes(b,limit=5000,verified_words=True)["perfect"]}

def test_verified_geographical_names(engine):
    from build_index import REVIEWED_WORDS
    names="Oregon Willamette Yosemite Nevada Tucson Boise Spokane Seattle Albuquerque Arkansas Connecticut Massachusetts Tennessee Edinburgh Leicester Worcester Quebec".split()
    for name in names:
        word=name.lower()
        entry=REVIEWED_WORDS[word]
        assert entry["register"]=="Geographical name" and entry["display"]==name
        assert engine.verified_result_word(word)
        assert engine.info[word]["pos"]==["n"] and engine.info[word]["conf"]=="dict"
        assert engine.info[word]["prons"][0]==entry["phones"]
        assert set(entry.get("alternate_phones",[]))<=set(engine.info[word]["prons"])
        assert word in engine.suggest(name,limit=100,verified_words=True)
        assert engine.word_info(name)["word"]==name and engine.word_info(name)["known"]
        if entry.get("expanded_readings"):
            assert set(entry["expanded_readings"])==set(engine.info[word]["prons"])
    assert engine.info["nevada"]["prons"]==["N AH0 V AE1 D AH0","N AH0 V AA1 D AH0"]
    assert engine.info["boise"]["prons"][0]=="B OY1 S IY0"
    assert engine.info["willamette"]["prons"]==["W IH0 L AE1 M IH0 T","W AH0 L AE1 M AH0 T"]
    assert "get" not in {r["word"] for r in engine.rhymes("Willamette",limit=5000,verified_words=True)["perfect"]}
    for a,b in [("Seattle","battle"),("Quebec","check"),("Tennessee","see"),("Spokane","can")]:
        assert b in {r["word"] for r in engine.rhymes(a,limit=5000,verified_words=True)["perfect"]}
        assert a.lower() in {r["word"] for r in engine.rhymes(b,limit=5000,verified_words=True)["perfect"]}

def test_american_english_sound_inventory(engine):
    from build_index import strip
    from collections import Counter
    expected_phones=set("AA AE AH AO AW AY B CH D DH EH ER EY F G HH IH IY JH K L M N NG OW OY P R S SH T TH UH UW V W Y Z ZH".split())
    eligible=[w for w in engine.words if engine.verified_result_word(w)]
    counts=Counter(engine.info[w]["conf"] for w in eligible)
    assert counts["dict"]>=48000 and counts["derived"]>=9000
    assert set(counts)=={"dict","derived"}
    assert sum(len(engine.info[w]["prons"])>1 for w in eligible)>=4500
    actual={strip(p) for w in eligible for pr in engine.info[w]["prons"] for p in pr.split()}
    assert actual==expected_phones
    # Representative independently documented US stressed vowel contrasts,
    # not spelling suffixes. Include all 15 CMU vowel categories.
    pairs=[("rock","lock","AA"),("cat","hat","AE"),("luck","truck","AH"),
           ("thought","bought","AO"),("out","doubt","AW"),("light","night","AY"),
           ("red","bed","EH"),("bird","word","ER"),("day","way","EY"),
           ("sit","fit","IH"),("see","tree","IY"),("go","show","OW"),
           ("toy","boy","OY"),("book","look","UH"),("blue","true","UW")]
    for a,b,vowel in pairs:
        assert all(any(vowel+"1" in r.split() for r in engine.info[w]["prons"]) for w in (a,b)),(a,b)
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)
    assert "caught" in {r["word"] for r in engine.rhymes("cot",limit=5000,verified_words=True)["perfect"]}
    assert "caught" in {r["word"] for r in engine.rhymes("thought",limit=5000,verified_words=True)["perfect"]}
    for a,b in [("cot","thought"),("pin","pen"),("pet","pit"),("write","ride"),("writer","rider"),("luck","look")]:
        assert b not in {r["word"] for r in engine.rhymes(a,limit=5000,verified_words=True)["perfect"]},(a,b)

def test_verified_british_english_readings(engine):
    from build_index import REVIEWED_WORDS
    terms="courgette aluminium sarnie nappy brolly telly lorry bollocks scone schedule advertisement lieutenant garage laboratory privacy zebra mobile aubergine".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "British English" in entry["register"] or "UK/US" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])<=set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    assert engine.info["aluminium"]["prons"]==["AE2 L Y AH0 M IH1 N IY0 AH0 M","AE2 L Y UH0 M IH1 N IY0 AH0 M"]
    assert engine.info["aluminum"]["prons"]!=engine.info["aluminium"]["prons"]
    assert "L EH0 F T EH1 N AH0 N T" in engine.info["lieutenant"]["prons"]
    assert "SH EH1 JH UW0 L" in engine.info["schedule"]["prons"]
    for a,b in [("courgette","get"),("nappy","happy"),("brolly","folly"),("telly","belly"),("scone","cone"),("scone","con"),("aluminium","condominium")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_scottish_english_readings(engine):
    from build_index import REVIEWED_WORDS, INFORMAL_WORDS
    terms="scunner outwith blether glaikit gallus crabbit numpty braw guddle clarty ceilidh sporran stramash laddie haar nae".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "Scottish" in entry["register"] or "Scots" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    assert INFORMAL_WORDS["bairn"]["phones"]=="B EH1 R N" and engine.verified_result_word("bairn")
    assert engine.info["ceilidh"]["prons"]==["K EY1 L IY0"]
    assert engine.info["outwith"]["prons"]==["AW2 T W IH1 TH"]
    assert engine.info["gallus"]["pos"]==["adj"]
    for a,b in [("scunner","runner"),("blether","weather"),("guddle","cuddle"),("stramash","crash"),("laddie","daddy"),("nae","day")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_irish_english_readings(engine):
    from build_index import REVIEWED_WORDS, DOCUMENTED_WORDS
    terms="banjax banjaxed boreen gombeen sleeveen shebeen culchie omadhaun gossoon gobshite gobshites banshee shillelagh eejits poteen poitín musha".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "Irish" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"] in {"dict","derived"}
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    for word in ("eejit","craic"):
        assert word in DOCUMENTED_WORDS and engine.verified_result_word(word)
    assert engine.info["shillelagh"]["prons"]==["SH IH0 L EY1 L AH0","SH IH0 L EY1 L IY0"]
    assert engine.info["shebeen"]["prons"][0]=="SH IH0 B IY1 N"
    assert engine.info["eejits"]["prons"]==["IY1 JH IH0 T S"] and engine.info["eejits"]["conf"]=="derived"
    assert engine.info["gobshites"]["prons"]==["G AA1 B SH AY0 T S"] and engine.info["gobshites"]["conf"]=="derived"
    assert engine.info["musha"]["prons"]==["M AH1 SH AH0"]
    for a,b in [("boreen","seen"),("shebeen","green"),("gossoon","moon"),("poteen","poitín"),("shillelagh","ceilidh")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_australian_english_readings(engine):
    from build_index import REVIEWED_WORDS, DOCUMENTED_WORDS
    terms="ambo servo drongo chook ute esky bludger dunny rort bikkie bickie mozzie larrikin footy firie tradie sook strewth barbie".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "Australian" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    for w in ("arvo","bogan","dinkum"):
        assert w in DOCUMENTED_WORDS and engine.verified_result_word(w)
    assert engine.info["footy"]["prons"]==["F UH1 T IY0"]
    assert engine.info["rort"]["prons"]==["R AO1 T","R AO1 R T"]
    assert engine.info["chook"]["prons"]==["CH UH1 K","CH UW1 K"]
    for a,b in [("chook","look"),("dunny","funny"),("bikkie","bickie"),("tradie","lady"),("sook","book"),("strewth","truth"),("esky","pesky")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_canadian_english_readings(engine):
    from build_index import REVIEWED_WORDS, DOCUMENTED_WORDS
    terms="loonie toque tuque poutine parkade garburator eavestrough depanneur dépanneur serviette chesterfield washroom canuck hoser snowbird skookum mukluk toboggan".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "Canadian" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    assert "toonie" in DOCUMENTED_WORDS and engine.verified_result_word("toonie")
    assert engine.info["poutine"]["prons"]==["P UW0 T IY1 N"]
    assert engine.info["serviette"]["prons"]==["S ER2 V IY0 EH1 T"]
    assert engine.info["canuck"]["prons"]==["K AH0 N AH1 K"]
    assert engine.info["toque"]["prons"]==["T UW1 K","T OW1 K"]
    for a,b in [("loonie","toonie"),("toque","tuque"),("poutine","routine"),("parkade","arcade"),("depanneur","dépanneur"),("serviette","get"),("hoser","poser")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_new_zealand_english_readings(engine):
    from build_index import REVIEWED_WORDS
    terms="jandal jandals scroggin pavlova haka kai mana hangi marae kauri tui puku moa kumara waka rimu pukeko kea weta".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "New Zealand" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"] in {"dict","derived"}
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    assert engine.info["jandals"]["prons"]==["JH AE1 N D AH0 L Z"] and engine.info["jandals"]["conf"]=="derived"
    assert engine.info["hangi"]["prons"]==["HH AH1 NG IY0"]
    assert engine.info["marae"]["prons"]==["M AH0 R AY1"]
    assert engine.info["kea"]["prons"]==["K EY1 AH0","K IY1 AH0"]
    assert "key" not in {r["word"] for r in engine.rhymes("kea",limit=5000,verified_words=True)["perfect"]}
    for a,b in [("jandal","sandal"),("jandals","sandals"),("pavlova","nova"),("haka","waka"),("kai","high"),("marae","try"),("moa","boa")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_yorkshire_english_readings(engine):
    from build_index import REVIEWED_WORDS, DOCUMENTED_WORDS
    terms="mardy ginnel snicket laik nesh maungy nither nithered fettle claggy beck garth mash midden brass thwaite".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert "Yorkshire" in entry["register"] or "Northern" in entry["register"]
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"] in {"dict","derived"}
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    for w in ("nowt","owt","summat"):
        assert w in DOCUMENTED_WORDS and engine.verified_result_word(w)
    assert engine.info["nithered"]["prons"]==["N IH1 DH AH0 D"] and engine.info["nithered"]["conf"]=="derived"
    assert engine.info["ginnel"]["prons"]==["G IH1 N AH0 L","JH IH1 N AH0 L"]
    for a,b in [("mardy","body"),("snicket","ticket"),("laik","lake"),("nesh","fresh"),("fettle","kettle"),("claggy","shaggy"),("midden","hidden"),("thwaite","wait")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)

def test_verified_other_english_readings(engine):
    from build_index import REVIEWED_WORDS
    terms="prepone lakh crore tiffin dhaba braai bakkie biltong lekker boerewors kiasu shiok duppy lime liming".split()
    for word in terms:
        entry=REVIEWED_WORDS[word]
        assert any(label in entry["register"] for label in ("Indian", "South African", "Singapore", "Caribbean"))
        assert engine.verified_result_word(word),word
        assert engine.info[word]["conf"]=="dict"
        assert set([entry["phones"],*entry.get("alternate_phones",[])])<=set(engine.info[word]["prons"])
        assert set(entry["pos"])==set(engine.info[word]["pos"])
        assert word in engine.suggest(word,limit=100,verified_words=True)
    assert engine.info["braai"]["prons"]==["B R AY1"]
    assert engine.info["bakkie"]["prons"]==["B AH1 K IY0"]
    assert engine.info["duppy"]["prons"]==["D AH1 P IY0"]
    assert engine.info["lakh"]["prons"]==["L AA1 K","L AE1 K"]
    assert engine.info["kiasu"]["prons"]==["K IY0 AA1 S UW0","K IY1 AH0 S UW2"]
    for a,b in [("prepone","alone"),("lakh","lock"),("lakh","back"),("crore","more"),("braai","try"),("bakkie","lucky"),("duppy","puppy"),("lime","time"),("liming","timing")]:
        for x,y in [(a,b),(b,a)]:
            assert y in {r["word"] for r in engine.rhymes(x,limit=5000,verified_words=True)["perfect"]},(x,y)


def test_matched_syllables_lazy_suffix_matches_reference(engine):
    import random
    from build_index import strip,VOWELS
    from engine import Engine
    r=random.Random(190)
    samples=r.sample([w for w in engine.words if engine.info[w]["prons"]],300)
    samples+=["coronation","ionization","stems","amend","selves","de","lemley","yukari","venice","turns","pharma","hanes","guilt","pindari"]
    for word in samples:
        a=engine.info[word]["prons"][0].split()
        matches=engine.idx["perfect"].get(__import__("build_index").keys(a)[0],())
        targets=[engine.words[i] for i in matches[:8]]+r.sample(samples,3)
        for target in targets:
            for raw in engine.info[target]["prons"]:
                b=raw.split()
                expected=0
                for x,y in zip(map(strip,reversed(a)),map(strip,reversed(b))):
                    if x!=y:break
                    expected+=x in VOWELS
                assert Engine.matched_syllables(a,b)==expected
                assert Engine._matched_stripped(tuple(map(strip,a)),b)==expected


def test_closed_compound_reference_audit(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows = json.loads((Path(__file__).resolve().parents[1] / "docs/closed-compound-review-p192.json").read_text())
    assert len(rows) == len({r["closed"] for r in rows}) == 43
    assert {rule: sum(r["decision"] == rule for r in rows) for rule in ("admit", "retain", "withhold")} == {
        "admit": 27, "retain": 10, "withhold": 6
    }
    for row in rows:
        word, reference = row["closed"], row["hyphen"]
        assert engine.words.count(word) == engine.words.count(reference) == 1
        info = engine.info[word]
        assert info["prons"] == row["expected_readings"], word
        assert set(info["pos"]) == set(row["expected_pos"]), word
        assert engine.info[reference]["prons"] == row["reference_readings"], reference
        eligible = row["decision"] != "withhold"
        assert engine.verified_result_word(word) == eligible, word
        assert (word in engine.suggest(word, limit=100, verified_words=True)) == eligible, word
        if row["decision"] == "admit":
            entry = REVIEWED_WORDS[word]
            assert entry["meaning"] and entry["url"] == row["source"]
        # Same spelling-pair readings are checked in exact search without
        # merging their spelling or adding a duplicate candidate.
        if eligible and info["prons"] == engine.info[reference]["prons"]:
            for a, b in [(word, reference), (reference, word)]:
                res = engine.rhymes(a, limit=5000, verified_words=True)
                assert [x["word"] for x in res["perfect"]].count(b) == 1, (a, b)
    assert engine.info["mixup"]["prons"] == ["M IH1 K S AH2 P"]
    assert engine.info["failsafe"]["prons"] == ["F EY1 L S EY2 F"]
    assert len(engine.info["shortlived"]["prons"]) == len(engine.info["realtime"]["prons"]) == 2


def test_contextual_noun_verb_readings(engine):
    import json
    from pathlib import Path
    from build_index import CONTEXTUAL_READINGS, ADDITIONAL_READINGS, keys
    examples=json.loads((Path(__file__).resolve().parents[1]/"data/reading-examples.json").read_text())
    assert len(CONTEXTUAL_READINGS)==20
    assert sum(len(x["added"]) for x in CONTEXTUAL_READINGS.values())==12
    for word, metadata in CONTEXTUAL_READINGS.items():
        rec=engine.info[word]
        assert set(rec["prons"])==set(examples[word])
        assert metadata["url"].startswith("https://") and metadata["source"]
        assert set(metadata["added"])<=set(rec["prons"])
        assert len(rec["prons"])==len(set(rec["prons"]))
        for raw in metadata["added"]:
            i=engine.words.index(word)
            for name,k in zip(("perfect","family","asson","conson"),keys(raw.split())):
                assert engine.idx[name][k].count(i)==1
        result=engine.rhymes(word,limit=5000,verified_words=True)
        ranked=[r["word"] for tier in ("perfect","near","slant") for r in result[tier]]
        assert word not in ranked and len(ranked)==len(set(ranked))
    assert set(ADDITIONAL_READINGS) <= set(CONTEXTUAL_READINGS)
    for q, hits in [("port",["export"]),("sort",["consort"]),("lap",["overlap"]),("freeze",["grease"]),("browse",["mouse"])]:
        result=engine.rhymes(q,limit=5000,verified_words=True)
        for hit in hits:
            assert [r["word"] for r in result["perfect"]].count(hit)==1, (q,hit)
    assert engine.info["refuse"]["prons"]==["R AH0 F Y UW1 Z","R EH1 F Y UW2 Z","R IH0 F Y UW1 Z","R EH1 F Y UW2 S"]
    assert engine.info["house"]["prons"]==["HH AW1 S","HH AW1 Z"]
    # No invented stress shift for ordinary noun/verb conversions.
    for word in ("contact","dispute","interview"):
        assert len(engine.info[word]["prons"])==1


def test_double_contraction_performance_readings_are_not_dictionary_variants(engine):
    from build_index import PERFORMANCE_READINGS, DOUBLE_CONTRACTIONS, is_v
    assert set(PERFORMANCE_READINGS)==set(DOUBLE_CONTRACTIONS)
    for word, reference in PERFORMANCE_READINGS.items():
        record=engine.info[word]
        assert len(record["prons"])==2 and record["conf"]=="derived"
        assert all(p.endswith(" V") for p in record["prons"])
        choices=reference["choices"]
        assert len(choices)==len({x["phones"] for x in choices})==4
        assert not set(record["prons"]) & {c["phones"] for c in choices}
        assert [sum(is_v(p) for p in c["phones"].split()) for c in choices]==[3,3,2,2]
        assert [c["phones"].endswith(" V") for c in choices]==[False,False,True,False]
        assert reference["url"].startswith("https://") and "syllabic" in reference["note"]
        assert engine.word_info(word)["syllables"]==3


def test_bare_informal_verb_and_name_collisions(engine):
    from build_index import INFORMAL_SPELLING_CHOICES, INFORMAL_BASES, REVIEWED_WORDS
    assert len(INFORMAL_SPELLING_CHOICES)==13
    collision={"chasin":["CH AE1 S IH0 N"],"lovin":["L OW1 V IH0 N"],
               "talkin":["T AA1 K AH0 N"],"fallin":["F AE1 L IH0 N"],
               "pullin":["P UH1 L IH0 N"],"rollin":["R AA1 L IH0 N"],
               "liftin":["L IH1 F T IH0 N"],"statin":["S T AE1 T IH0 N","S T AE1 T AH0 N"],
               "fuckin":["F AH1 K IH0 N"],"goin":["G OY1 N"],"flippin":["F L IH1 P IH0 N"],
               "cause":["K AA1 Z","K AO1 Z"],"cos":["K AO1 S"]}
    for word,ref in INFORMAL_SPELLING_CHOICES.items():
        assert word not in engine.lookup_aliases
        assert engine.info[word]["prons"]==collision[word]
        assert engine.word_info(word)["norm"]==word
        assert ref["target"] in engine.info and engine.verified_result_word(ref["target"])
        assert ref["url"].startswith("https://")
    assert engine.info["statins"]["prons"]==["S T AE1 T IH0 N Z","S T AE1 T AH0 N Z"]
    assert engine.verified_result_word("statin") and engine.verified_result_word("fuckin")
    assert REVIEWED_WORDS["statin"]["excluded_phones"]==["S T EY1 T IH0 N"]
    for bare in ("singin","payin","shootin"):
        assert engine.lookup_aliases[bare]==bare+"'"
    for word in ("ceilin'","sprin'","zzqxwinnin"):
        assert not engine.word_info(word)["known"]
    # Preserve both independently attested readings of ambiguous base verbs.
    assert engine.info["puttin'"]["prons"]==["P AH1 T IH0 N","P UH1 T IH0 N"]
    assert engine.info["carryin'"]["prons"]==["K AE1 R IY0 IH0 N","K EH1 R IY0 IH0 N"]

def test_reviewed_rare_regional_readings(engine):
    assert engine.info["orange"]["prons"][:2] == ["AO1 R AH0 N JH", "AO1 R IH0 N JH"]
    assert "AA1 R IH0 N JH" in engine.info["orange"]["prons"]
    assert engine.info["gorringe"]["prons"] == ["G AA1 R IH0 N JH"]
    assert engine.info["hirple"]["prons"] == ["HH IH1 R P AH0 L", "HH ER1 P AH0 L"]
    for w in ("gorringe","sporange","hirple","impurple","bepurple","hacksilver"):
        assert engine.verified_result_word(w)
    exact=lambda w: words(engine.rhymes(w,verified_words=True,limit=100000),"perfect")
    assert "gorringe" in exact("orange") and "orange" in exact("gorringe")
    assert "sporange" not in exact("orange")
    assert {"curple","empurple","hirple","impurple","bepurple"} <= exact("purple")
    assert "chinthe" not in exact("month")


def test_reviewed_zero_stress_source_cohort(engine):
    import json
    import re
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    root=Path(__file__).resolve().parents[1]
    rows=json.loads((root/"docs/reduced-source-review-p197.json").read_text())["rows"]
    raw=[]
    for line in (root/"data/cmudict.dict").read_text().splitlines():
        w,*phones=line.split()
        if phones and not any(p[-1] in "12" for p in phones):
            raw.append((w," ".join(phones)))
    assert len(raw)==96
    assert [(r["entry"],r["phones"]) for r in rows]==raw
    for r in rows:
        w=re.sub(r"\(\d+\)$","",r["entry"])
        assert w==r["word"]
        assert (r["phones"] in engine.info[w]["prons"]) == r["in_final_index"]
        if not r["in_final_index"]:
            assert r["decision"]=="correct"
            assert r["phones"] in REVIEWED_WORDS[w]["excluded_phones"]
            assert all(any(p[-1] in "12" for p in reading.split()) for reading in engine.info[w]["prons"])
    assert sum(not r["in_final_index"] for r in rows)==5
    assert "SH AE2 M AH0 N IY1" in engine.info["chamonix"]["prons"]


def test_common_generated_reading_cohort_p202(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    root=Path(__file__).resolve().parents[1]
    cohort=json.loads((root/"docs/generated-reading-cohort-p202.json").read_text())["cohort"]
    audit=json.loads((root/"docs/generated-reading-audit-p202.json").read_text())
    assert len(cohort)==57 and len(audit["records"])==57
    assert sum(row["decision"]=="admit_source_reviewed" for row in cohort)==36
    assert sum(row["decision"]=="retain_input_alias" for row in cohort)==13
    assert sum(row["decision"]=="withhold_estimate" for row in cohort)==8
    by_word={r["word"]:r for r in audit["records"]}
    deltas={r["word"]:r for r in json.loads((root/"docs/generated-reading-p252-delta.json").read_text())}
    compound_deltas={r["word"]:r for r in json.loads((root/"docs/generated-reading-p262-delta.json").read_text())}
    assert set(compound_deltas)=={"quran"}
    loanword_deltas={r["word"]:r for r in json.loads((root/"docs/generated-reading-p267-delta.json").read_text())}
    assert set(loanword_deltas)=={"quran"}
    omission_deltas={r["word"]:r for r in json.loads((root/"docs/generated-reading-p318-delta.json").read_text())}
    assert set(omission_deltas)=={"ncaa","ucla"}
    for row in cohort:
        w=row["word"];i=engine.info[w];a=by_word[w]
        assert i["prons"]==a["after_phones"] and i["conf"]==a["after_confidence"]
        assert engine.verified_result_word(w)==a["verified_result_eligible"]
        query=engine.rhymes(w,verified_words=True,limit=1)
        delta=deltas.get(w)
        expected=a["after_verified_exact_query_count"]
        if delta:
            assert delta["before"]==expected and delta["added"]==["beignet"] and not delta["removed"]
            expected=delta["after"]
            actual={x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]}
            assert "beignet" in actual
        compound_delta=compound_deltas.get(w)
        if compound_delta:
            assert compound_delta["before"]==expected and compound_delta["added"]==["head-on"] and not compound_delta["removed"]
            expected=compound_delta["after"]
            assert "head-on" in {x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]}
        loanword_delta=loanword_deltas.get(w)
        if loanword_delta:
            assert loanword_delta["before"]==expected and loanword_delta["added"]==["balagan"] and not loanword_delta["removed"]
            expected=loanword_delta["after"]
            assert "balagan" in {x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]}
        if w in omission_deltas:
            import hashlib
            change=omission_deltas[w]
            assert change["before"]==expected and change["added"]==["piquet"] and not change["removed"]
            expected=change["after"]
            ordered=[x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]]
            assert "piquet" in ordered
            assert hashlib.sha256(json.dumps(ordered).encode()).hexdigest()==change["after_order_sha256"]
            assert hashlib.sha256(json.dumps([x for x in ordered if x!="piquet"]).encode()).hexdigest()==change["before_order_sha256"]
        grammar_deltas={r["word"]:r for r in json.loads((root/"docs/generated-reading-p327-delta.json").read_text())}
        assert set(grammar_deltas)=={"quran"}
        if w in grammar_deltas:
            import hashlib
            change=grammar_deltas[w]
            assert change["before"]==expected and change["added"]==["upon"] and not change["removed"]
            expected=change["after"]
            ordered=[x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]]
            assert "upon" in ordered
            assert hashlib.sha256(json.dumps(ordered).encode()).hexdigest()==change["after_order_sha256"]
            assert hashlib.sha256(json.dumps([x for x in ordered if x!="upon"]).encode()).hexdigest()==change["before_order_sha256"]
        assert query["perfect_total"]==expected
        if row["decision"]=="admit_source_reviewed":
            assert w in REVIEWED_WORDS and REVIEWED_WORDS[w]["url"]==row["source"]
            assert i["conf"]=="dict" and engine.verified_result_word(w)
            assert i["prons"]==row["source_recorded_phones"]
            anchor=a["verified_receiver_query"]
            if anchor:
                assert any(x["word"]==w for x in engine.rhymes(anchor,verified_words=True,limit=5000)["perfect"])
        elif row["decision"]=="retain_input_alias":
            assert engine.lookup_aliases[w]==row["existing_alias"]
            assert not engine.verified_result_word(w) and query["confidence"] in ("dict","derived")
        else:
            assert i["conf"]=="g2p" and not engine.verified_result_word(w) and query["perfect_total"]==0
    text="\n".join(row["word"] for row in cohort)
    analysis=engine.analyze(text)
    assert "\n".join(line["text"] for line in analysis["lines"])==text
    assert audit["summary"]["guess_only_peers"]==69
    assert audit["summary"]["source_only_peers"]==461
    assert audit["summary"]["verified_reference_peers"]==515


def test_reviewed_given_names_preserve_explicit_opt_in(engine):
    expected={"annette":"AH0 N EH1 T","babette":"B AE0 B EH1 T"}
    for word,phones in expected.items():
        assert engine.info[word]["conf"]=="dict" and phones in engine.info[word]["prons"]
        assert word in engine.case_only and not engine.verified_result_word(word)
        assert any(r["word"]=="forget" for r in engine.rhymes(word,verified_words=True,limit=5000)["perfect"])
    def words(**kwargs):
        return {r["word"] for r in engine.rhymes("forget",limit=5000,**kwargs)["perfect"]}
    assert not expected.keys() & words(verified_words=True)
    assert not expected.keys() & words(line_names=False)
    assert expected.keys() <= words(line_names=True)


def test_reviewed_music_terms_and_alternate_spellings_p259(engine):
    from build_index import REVIEWED_WORDS
    readings = {
        "theremin": "TH EH1 R AH0 M AH0 N",
        "tabla": "T AA1 B L AH0",
        "bouzouki": "B UW0 Z UW1 K IY0",
        "balalaika": "B AE2 L AH0 L AY1 K AH0",
        "cimbalom": "S IH1 M B AH0 L AH0 M",
        "cymbalom": "S IH1 M B AH0 L AH0 M",
        "kalimba": "K AH0 L IH1 M B AH0",
        "gamelan": "G AE1 M AH0 L AE2 N",
        "castanet": "K AE2 S T AH0 N EH1 T",
        "castanets": "K AE2 S T AH0 N EH1 T S",
        "ocarina": "AA2 K AH0 R IY1 N AH0",
        "euphonium": "Y UW0 F OW1 N IY0 AH0 M",
        "vibraphone": "V AY1 B R AH0 F OW2 N",
        "djembe": "JH EH1 M B EY0",
    }
    for word, phones in readings.items():
        assert engine.info[word]["prons"][0] == phones
        assert engine.info[word]["conf"] == ("derived" if word == "castanets" else "dict")
        assert engine.verified_result_word(word)
        assert REVIEWED_WORDS[word]["meaning"] and REVIEWED_WORDS[word]["url"].startswith("https://")
    def exact(word):
        return {r["word"] for r in engine.rhymes(word, verified_words=True, limit=5000)["perfect"]}
    for a,b in [("ocarina","ballerina"),("castanets","regrets"),
                ("cimbalom","cymbalom"),("didgeridoo","didjeridoo"),
                ("corvee","corvée")]:
        assert b in exact(a) and a in exact(b), (a,b)
    assert "Alternate spelling" in REVIEWED_WORDS["cymbalom"]["register"]
    assert "Alternate spelling" in REVIEWED_WORDS["didjeridoo"]["register"]


def test_source_reviewed_wordnet_hyphen_omissions_p262(engine):
    from build_index import REVIEWED_WORDS
    words = ["hard-on","good-for-nothing","walkie-talkie","small-time","open-minded","head-on",
             "modern-day","single-handedly","yo-yo","hide-and-seek","sit-down","warm-up","fifty-fifty",
             "run-in","drive-in","half-brother","all-powerful","would-be","high-class","award-winning",
             "know-it-all","boo-boo","in-between","show-off","off-key","top-notch","two-faced","self-pity","ice-cold"]
    for w in words:
        record=REVIEWED_WORDS[w]
        assert engine.verified_result_word(w)
        assert engine.info[w]["conf"]=="dict"
        assert engine.info[w]["prons"]==[record["phones"],*record.get("alternate_phones",[])]
        assert record["url"].startswith("https://dictionary.cambridge.org/")
        assert record["meaning"]
    def exact(w):
        return {x["word"] for x in engine.rhymes(w,verified_words=True,limit=5000)["perfect"]}
    for a,b in [("open-minded","blinded"),("hide-and-seek","unique"),("in-between","green"),
                ("off-key","free"),("top-notch","watch"),("two-faced","waste"),("ice-cold","old"),
                ("head-on","con"),("high-class","pass")]:
        assert b in exact(a) and a in exact(b),(a,b)


def test_reviewed_closed_compounds_and_nonpromoting_input_alias_p263(engine):
    from engine import reviewed_query_aliases,REVIEWED_QUERY_ALIASES
    from build_index import REVIEWED_WORDS
    words={"showoff":"derived","smalltime":"derived","booboo":"derived","singlehandedly":"dict",
           "awardwinning":"derived","topnotch":"dict","rip-off":"dict","ripoff":"dict","warmup":"dict"}
    for w,confidence in words.items():
        record=REVIEWED_WORDS[w]
        assert engine.info[w]["conf"]==confidence and engine.verified_result_word(w)
        assert record["phones"] in engine.info[w]["prons"]
        assert record["url"].startswith("https://")
    assert engine.lookup_aliases["inbetween"]=="in-between"
    assert engine.info["inbetween"]["conf"]=="g2p" and not engine.verified_result_word("inbetween")
    assert "inbetween" not in engine.suggest("inbetween",verified_words=True)
    result=engine.rhymes("inbetween",verified_words=True,limit=5000)
    assert result["word"]=="inbetween" and result["reading"]=="in-between"
    assert result["confidence"]=="dict"
    assert any(r["word"]=="green" for r in result["perfect"])
    assert not any(r["word"]=="inbetween" for r in engine.rhymes("green",verified_words=True,limit=5000)["perfect"])
    assert REVIEWED_QUERY_ALIASES["inbetween"]["url"].startswith("https://")
    # An independently added real homograph must never be overwritten by a correction.
    all_literals={w:{"conf":"dict"} for w in ("inbetween","in-between","cmon","c'mon","whadya","whaddaya")}
    assert reviewed_query_aliases(all_literals)=={}
    with pytest.raises(ValueError,match="Unverified target for reviewed query alias"):
        reviewed_query_aliases({"inbetween":{"conf":"dict"},"in-between":{"conf":"dict"}})
    for w in ("headon","wouldbe","highfive","highclass"):
        assert w not in engine.lookup_aliases and not engine.verified_result_word(w)
    for a,b in [("showoff","show-off"),("smalltime","small-time"),("booboo","boo-boo"),
                ("singlehandedly","single-handedly"),("awardwinning","award-winning"),
                ("topnotch","top-notch"),("ripoff","rip-off"),("warmup","warm-up")]:
        assert any(x["word"]==b for x in engine.rhymes(a,verified_words=True,limit=5000)["perfect"]),(a,b)


def test_zero_popularity_represents_missing_measurement_p265(engine):
    from pathlib import Path
    source=Path(__file__).resolve().parents[1]/"data/zipf.tsv"
    recorded=dict((w,float(z)) for w,z in (line.rstrip("\n").split("\t") for line in source.open()))
    # Current UI uses zero as the missing-value sentinel. If the future
    # dataset contains an actual measured zero, require explicit schema review.
    assert not any(v==0 for v in recorded.values())
    assert {w for w,row in engine.info.items() if row["freq"]==0}==set(engine.info)-set(recorded)
    assert engine.info["open-minded"]["freq"]==0 and engine.verified_result_word("open-minded")
    assert 0<engine.info["topnotch"]["freq"]<3 and engine.verified_result_word("topnotch")
    for min_freq in (2,3,4):
        rows=engine.rhymes("blinded",verified_words=True,min_freq=min_freq,limit=5000)["perfect"]
        assert all(row["freq"]>=min_freq for row in rows)
        assert not any(row["word"]=="open-minded" for row in rows)
    assert any(row["word"]=="open-minded" for row in engine.rhymes("blinded",verified_words=True,limit=5000)["perfect"])


def test_reviewed_nonhyphenated_wordnet_omissions_p267(engine):
    from build_index import REVIEWED_WORDS
    expected={"balagan":["B AA0 L AA0 G AA1 N"],
              "oyabun":["OY1 AH0 B UH2 N","OW1 Y AH0 B UH2 N"]}
    for word,phones in expected.items():
        assert engine.verified_result_word(word)
        assert engine.info[word]["prons"]==phones
        assert engine.info[word]["conf"]=="dict"
        assert engine.info[word]["freq"]==0
        assert REVIEWED_WORDS[word]["url"].startswith("https://")
        assert REVIEWED_WORDS[word]["meaning"]
    def exact(word):
        return {r["word"] for r in engine.rhymes(word,verified_words=True,limit=5000)["perfect"]}
    assert "balagan" in exact("con") and "con" in exact("balagan")
    assert "oyabun" not in exact("bun") and "bun" not in exact("oyabun")


def test_common_source_reviewed_readings_p274(engine):
    from build_index import REVIEWED_WORDS
    expected={
        "webcam":["W EH1 B K AE2 M"], "cosplay":["K AA1 Z P L EY2","K AA1 S P L EY2"],
        "hoodie":["HH UH1 D IY0"], "synth":["S IH1 N TH"],
        "mixtape":["M IH1 K S T EY2 P"], "ramen":["R AA1 M AH0 N"],
        "opioid":["OW1 P IY0 OY2 D"], "relatable":["R IH0 L EY1 T AH0 B AH0 L"],
        "cybersecurity":["S AY2 B ER0 S AH0 K Y UH1 R AH0 T IY0"],
        "cryptocurrency":["K R IH1 P T OW0 K ER2 AH0 N S IY0"],
        "crowdfunding":["K R AW1 D F AH0 N D IH0 NG"],
        "fracking":["F R AE1 K IH0 NG"], "skincare":["S K IH1 N K EH2 R"],
        "playable":["P L EY1 AH0 B AH0 L"], "centric":["S EH1 N T R IH0 K"],
        "positivity":["P AA2 Z AH0 T IH1 V AH0 T IY0"],
    }
    for w,phones in expected.items():
        item=engine.info[w]
        assert item["prons"]==phones and item["conf"]=="dict"
        assert engine.verified_result_word(w)
        assert item["freq"]>=3.3 and REVIEWED_WORDS[w]["meaning"]
        assert REVIEWED_WORDS[w]["url"].startswith("https://")
    def exact(w):
        return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("hoodie","woody"),("fracking","packing"),("centric","eccentric"),
                ("positivity","activity"),("relatable","debatable"),("synth","plinth"),
                ("cybersecurity","security")]:
        assert a in exact(b) and b in exact(a),(a,b)
    for a,b in [("hoodie","foodie"),("ramen","amen"),("mixtape","tape"),("fracking","faking")]:
        assert a not in exact(b) and b not in exact(a),(a,b)
    assert not engine.verified_result_word("lmao")


def test_british_spellings_source_review_p275(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows=json.loads((Path(__file__).resolve().parents[1]/"docs/british-reading-p275.json").read_text())
    assert len(rows)==18 and sum(r["prior"]!=r["phones"] for r in rows)==13
    for r in rows:
        w,us=r["word"],r["counterpart"]
        a,b=engine.info[w],engine.info[us]
        assert a["prons"]==b["prons"]==r["phones"]
        assert a["conf"]==b["conf"]=="dict" and engine.verified_result_word(w)
        assert a["freq"]==r["freq"] and w not in engine.lookup_aliases
        assert REVIEWED_WORDS[w]["url"]==r["url"] and "British spelling" in REVIEWED_WORDS[w]["register"]
        assert REVIEWED_WORDS[w]["meaning"]
    def exact(w):return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("tumour","rumor"),("flavours","favors"),("saviour","behavior"),
                ("criticise","criticize"),("analysing","analyzing"),("specialised","specialized"),
                ("calibre","caliber"),("litres","meters"),("labourers","laborers")]:
        assert a in exact(b) and b in exact(a),(a,b)


def test_common_source_reviewed_readings_p276(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows=json.loads((Path(__file__).resolve().parents[1]/"docs/common-words-p276.json").read_text())
    assert len(rows)==18
    for r in rows:
        w=r["word"]
        item=engine.info[w]
        assert item["prons"]==r["phones"] and item["conf"]=="dict"
        assert engine.verified_result_word(w) and item["freq"]==r["freq"]
        assert REVIEWED_WORDS[w]["url"]==r["url"] and REVIEWED_WORDS[w]["meaning"]
    assert not engine.verified_result_word("lmao")
    assert not engine.verified_result_word("atleast")
    def exact(w):return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("dodgy","stodgy"),("kiddo","widow"),("emoji","shoji"),
                ("undead","red"),("merch","search"),("ahem","gem"),("scrum","drum"),
                ("frat","cat"),("remastered","mastered"),("untitled","entitled")]:
        assert a in exact(b) and b in exact(a),(a,b)
    assert "movie" not in exact("smoothie") and "smoothie" not in exact("movie")


def test_reviewed_regular_inflections_p279(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows=json.loads((Path(__file__).resolve().parents[1]/"docs/inflections-p279.json").read_text())
    assert len(rows)==20 and sum(r["prior"] is None for r in rows)==1
    for r in rows:
        w=r["word"];item=engine.info[w]
        assert item["prons"]==r["phones"] and item["conf"]=="dict"
        assert item["freq"]==r["freq"] and engine.verified_result_word(w)
        assert REVIEWED_WORDS[w]["url"]==r["url"] and REVIEWED_WORDS[w]["meaning"]
    def exact(w):return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("gif","cliff"),("gifs","riffs"),("remixed","fixed"),("remixes","mixes"),
                ("remaster","master"),("remastering","mastering"),("rebrand","brand"),
                ("rebranding","branding"),("artefacts","artifacts"),("criticising","criticizing"),
                ("tumours","tumors")]:
        assert a in exact(b) and b in exact(a),(a,b)
    assert not engine.verified_result_word("atleast")


def test_source_reviewed_vocabulary_p282(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows=json.loads((Path(__file__).resolve().parents[1]/"docs/vocabulary-p282.json").read_text())
    assert len(rows)==22 and sum(r["prior"]!=r["phones"] for r in rows)==12
    for r in rows:
        w=r["word"];item=engine.info[w]
        assert item["prons"]==r["phones"] and item["conf"]=="dict"
        assert item["freq"]==r["freq"] and engine.verified_result_word(w)
        assert REVIEWED_WORDS[w]["url"]==r["url"] and REVIEWED_WORDS[w]["meaning"]
    def exact(w):return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("customization","organization"),("bachelorette","get"),("offside","side"),
                ("relegation","delegation"),("kart","art"),("girly","early"),
                ("selector","collector"),("aunty","auntie"),("turd","bird"),("spelt","felt")]:
        assert a in exact(b) and b in exact(a),(a,b)


def test_source_reviewed_vocabulary_p285(engine):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows=json.loads((Path(__file__).resolve().parents[1]/"docs/vocabulary-p285.json").read_text())
    assert len(rows)==16 and sum(r["prior"]!=r["phones"] for r in rows)==5
    assert all(r["prior_conf"]=="derived" for r in rows)
    for r in rows:
        w=r["word"];item=engine.info[w]
        assert item["prons"]==r["phones"] and item["conf"]=="dict"
        assert item["freq"]==r["freq"] and engine.verified_result_word(w)
        assert REVIEWED_WORDS[w]["url"]==r["url"] and REVIEWED_WORDS[w]["meaning"]
    def exact(w):return words(engine.rhymes(w,verified_words=True,limit=5000),"perfect")
    for a,b in [("maths","baths"),("refs","chefs"),("honours","goners"),
                ("favoured","wavered"),("tweeting","meeting"),("sourced","forced"),
                ("millennials","perennials"),("doping","hoping"),("meds","beds"),
                ("mods","odds"),("insanely","mainly")]:
        assert a in exact(b) and b in exact(a),(a,b)


def test_reviewed_lyric_spellings_p286(engine):
    import json
    from pathlib import Path
    from build_index import INFORMAL_WORDS
    review=json.loads((Path(__file__).resolve().parents[1]/"docs/informal-review-p286.json").read_text())
    assert len(review["words"])==11 and set(review["choices"])=={"goin","flippin"}
    for row in review["words"]:
        w,bare=row["word"],row["bare"]
        assert engine.info[w]["prons"]==row["phones"] and engine.info[w]["conf"]=="dict"
        assert engine.verified_result_word(w) and INFORMAL_WORDS[w]["url"]==row["url"]
        assert engine.info[bare]["prons"]==row["bare_prior"] and engine.info[bare]["conf"]==row["bare_conf"]
        if row["choice"]:
            assert bare not in engine.lookup_aliases and engine.word_info(bare)["norm"]==bare
        else:
            assert engine.lookup_aliases[bare]==w and not engine.verified_result_word(bare)
            info=engine.word_info(bare)
            assert info["word"]==bare and info["norm"]==w and info["known"]
            result=engine.rhymes(bare,verified_words=True,limit=5000)
            assert result["word"]==bare and result["reading"]==w and result["confidence"]=="dict"
            assert not {w,bare}&{x["word"] for x in result["perfect"]}
    for a,b in [("trippin'","drippin'"),("trippin'","sippin'"),("flippin'","drippin'")]:
        assert b in words(engine.rhymes(a,verified_words=True,limit=5000),"perfect")
        assert a in words(engine.rhymes(b,verified_words=True,limit=5000),"perfect")
    assert not engine.word_info("qzflippin")["known"]


def test_source_reviewed_clipped_words_p287(engine):
    import json
    from pathlib import Path
    from build_index import INFORMAL_WORDS
    review=json.loads((Path(__file__).resolve().parents[1]/"docs/clipped-words-p287.json").read_text())
    assert len(review["words"])==8 and set(review["aliases"])=={"cmon","whadya"}
    assert set(review["choices"])=={"cause","cos"}
    for row in review["words"]:
        w=row["word"]
        assert engine.info[w]["prons"]==row["phones"] and engine.info[w]["conf"]=="dict"
        assert engine.verified_result_word(w) and INFORMAL_WORDS[w]["url"]==row["url"]
        info=engine.word_info(w)
        assert info["word"]==w and info["norm"]==w and info["known"]
    for w,entry in review["aliases"].items():
        target=entry["target"]
        assert engine.lookup_aliases[w]==target
        assert w not in engine.info or not engine.verified_result_word(w)
        info=engine.word_info(w)
        assert info["word"]==w and info["norm"]==target and info["known"]
        assert engine.rhymes(w,verified_words=True,limit=5000)["pronunciations"]==engine.info[target]["prons"]
    for w,entry in review["choices"].items():
        assert w not in engine.lookup_aliases and engine.word_info(w)["norm"]==w
        target=entry["target"];phones=engine.info[target]["prons"][0]
        chosen=engine.word_info(w,{"norm":target,"phones":phones})
        assert chosen["word"]==w and chosen["norm"]==target and chosen["known"]
    assert "HH EH2 L UW1 V AH0" not in engine.info["helluva"]["prons"]
    assert "cuz" in words(engine.rhymes("buzz",verified_words=True,limit=5000),"perfect")


def test_reviewed_function_and_compound_words_p326(engine):
    from build_index import REVIEWED_WORDS
    expected={"into":"prep","of":"prep","although":"conj","non-fat":"adj","great-circle":"adj","number-one":"adj"}
    for w,pos in expected.items():
        assert engine.info[w]["pos"]==[pos]
        assert engine.verified_result_word(w)
        assert REVIEWED_WORDS[w]["url"].startswith("https://")
        assert REVIEWED_WORDS[w]["meaning"]
    assert engine.info["into"]["prons"]==["IH1 N T UW0","IH0 N T UW1","IH0 N T AH0"]
    assert "true-view" in engine.case_only and not engine.verified_result_word("true-view")


def test_source_reviewed_grammatical_coverage_p327(engine):
    from build_index import REVIEWED_WORDS
    prep={"with","without","from","during","against","among","upon","since","until"}
    conj={"and","because","if","unless","whether","nor","whereas","since","until"}
    for w in prep|conj:
        assert engine.info[w]["pos"]==sorted(({"prep"} if w in prep else set())|({"conj"} if w in conj else set()))
        assert engine.verified_result_word(w)
        assert REVIEWED_WORDS[w]["url"].startswith("https://dictionary.cambridge.org/")
        assert REVIEWED_WORDS[w]["meaning"]


def test_reviewed_mixed_grammatical_senses_p328(engine):
    expected={
        "before":{"adv","prep","conj"},"after":{"adj","adv","prep","conj"},
        "through":{"adj","adv","prep"},"under":{"adj","adv","prep"},
        "within":{"adv","prep"},"between":{"adv","prep"},
        "near":{"adj","adv","v","prep"},"about":{"adj","adv","prep"},
        "across":{"adv","prep"},"beyond":{"adv","prep"},
        "but":{"adv","conj"},"though":{"adv","conj"},
        "while":{"n","conj"},"yet":{"adv","conj"},
    }
    for word,tags in expected.items():
        assert set(engine.info[word]["pos"])==tags
        assert engine.verified_result_word(word)
