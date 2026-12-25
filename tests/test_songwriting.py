"""Songwriting features: themed rhymes, lyrics analysis (syllables / stress / rhyme scheme) and the line helper."""
import pytest

def test_themes_loaded(engine):
    assert len(engine.themes) == 20 and engine.theme_labels["love"] == "Love & romance"
    assert all(len(v) > 300 for v in engine.themes.values())
    assert {"kiss", "heart", "romance"} <= engine.themes["love"] and {"moon", "starlight"} <= engine.themes["night"]

@pytest.mark.parametrize("word,theme,expected", [("night", "night", {"light", "bright"}), ("fire", "fire", {"desire"}),
                                                  ("feet", "love", {"sweet", "heat"})])
def test_themed_rhymes_marked_and_first(engine, word, theme, expected):
    r = engine.rhymes(word, theme=theme, limit=5000)
    on = {x["word"] for t in ("perfect", "near", "slant") for x in r[t] if x["themed"]}
    assert expected <= on and r["theme"] == theme and r["themed_total"] == len(on)
    for t in ("perfect", "near", "slant"):
        flags = [x["themed"] for x in r[t]]; assert flags == sorted(flags, reverse=True)  # on-theme first

def test_theme_only_and_off(engine):
    r = engine.rhymes("night", theme="night", theme_only=True, limit=5000)
    allx = r["perfect"] + r["near"] + r["slant"]; assert allx and all(x["themed"] for x in allx)
    plain = engine.rhymes("night", limit=5000)
    assert plain["theme"] is None and not any(x["themed"] for x in plain["perfect"]) and plain["themed_total"] == 0
    assert [x["word"] for x in plain["perfect"]] != [x["word"] for x in engine.rhymes("night", theme="night", limit=5000)["perfect"]]

def test_unknown_theme(engine):
    with pytest.raises(ValueError): engine.rhymes("cat", theme="nope")

@pytest.mark.parametrize("line,syl", [("orange silver month", 5), ("The waves were crashing at my feet", 8),
                                      ("I couldn't take it anymore", 8), ("", 0), ("Fire!", 2)])
def test_syllable_counts(engine, line, syl):
    assert engine.analyze(line)["lines"][0]["syllables"] == syl

def test_stress_pattern(engine):
    l = engine.analyze("Shall I compare thee to a summer's day")["lines"][0]
    assert l["syllables"] == 10 and l["words"][2]["stress"] == "u/" and l["words"][-1]["stress"] == "/"
    assert engine.analyze("banana")["lines"][0]["stress"] == "u/u"

@pytest.mark.parametrize("text,scheme", [
    ("I walked along the lonely shore\nThe waves were crashing at my feet\nI couldn't take it anymore\nMy heart was skipping every beat", "ABAB"),
    ("roses are red\nviolets are blue\nsugar is sweet\nand so are you", "ABCB"),
    ("the cat\nthe hat\nthe dog\nthe log", "AABB"),
    ("one two\nred shoe\n\nbig tree\nsee me", "AA AA"),          # letters restart per stanza
])
def test_rhyme_scheme(engine, text, scheme):
    assert engine.analyze(text)["scheme"] == scheme

def test_match_types(engine):
    a = engine.analyze("my love\nthe sky above\nthe month\nonce\nmy love")
    m = [l["match"] for l in a["lines"]]
    assert m == [None, "perfect", None, "near", "repeat"] and a["scheme"] == "AABBA"

def test_unknown_words_and_limits(engine):
    l = engine.analyze("glorbify the zzyzx")["lines"][0]
    assert l["words"][0]["known"] is False and l["words"][0]["syllables"] >= 3 and l["syllables"] >= 5
    with pytest.raises(ValueError): engine.analyze("x" * 60001)
    assert engine.analyze("a\n" * 1000)["total_lines"] == 1000

def test_line_helper_fits_meter(engine):
    h = engine.line_help("The waves were crashing at my feet", "My heart was skipping")
    assert h["end_word"] == "feet" and h["target_syllables"] == 8 and h["needed"] == 3 and h["fits_count"]
    sug = h["suggestions"]["perfect"]; assert sug and all(x["syllables"] == 3 for x in sug)
    assert {"incomplete", "obsolete"} & {x["word"] for x in sug}

def test_section_tags_are_not_lyric_lines(engine):
    from engine import suno_export
    src = "[Chorus]\nlet it go\n\n[Verse 1]\nthrough the snow"
    a = engine.analyze(src)
    assert suno_export(src) == src
    assert "\n".join(l["text"] for l in a["lines"]) == src
    assert [l.get("section") for l in a["lines"]] == ["Chorus", None, None, "Verse 1", None]
    assert a["scheme"] == "A A" and a["total_lines"] == 2
    assert engine.analyze("[Pre-Chorus]\nthe cat\nthe hat")["scheme"] == "AA"

def test_target_scheme_marks(engine):
    text = "the cat\nthe dog\nthe hat\nthe log"  # sounded ABAB
    hit = engine.analyze(text, plan="ABAB")
    assert hit["plan"] == "ABAB" and hit["plan_notes"] == []
    assert [l.get("plan") for l in hit["lines"]] == ["anchor", "anchor", "hit", "hit"]
    miss = engine.analyze(text, plan="AABB")
    assert any('should rhyme with' in n for n in miss["plan_notes"])
    assert "dog" in miss["plan_notes"][0]
    short = engine.analyze("the cat\nthe dog", plan="ABAB")
    assert any("still needs a rhyme" in n for n in short["plan_notes"])
    assert "plan" not in engine.analyze(text)
    with pytest.raises(ValueError): engine.analyze(text, plan="nope")

def test_min_match_keeps_multis_only(engine):
    r = engine.rhymes("nation", min_match=2, limit=50)
    assert r["perfect"] and all(x["matched_syllables"] >= 2 for x in r["perfect"])
    assert r["near"] == [] and r["slant"] == []
    with pytest.raises(ValueError): engine.rhymes("nation", min_match=0)

def test_line_helper_theme_and_fallback(engine):
    h = engine.line_help("The waves were crashing at my feet", "My", theme="love")
    flags = [x["themed"] for x in h["suggestions"]["perfect"]]; assert flags == sorted(flags, reverse=True)
    full = engine.line_help("I walked along the lonely shore", "I walked along the lonely shore and then")
    assert full["needed"] is None and not full["fits_count"] and full["suggestions"]["perfect"]
    assert all(any(c in x["word"] for c in "aeiouy") for t in full["suggestions"].values() for x in t)
    with pytest.raises(ValueError): engine.line_help("  ", "abc")


def test_complete_song_density_and_internal_pairs(engine):
    result = engine.analyze(" " * 10001 + "night\nlight")
    assert result["rhyme_density"] == 1
    text = "the " * 41 + "night light sight bright flight right"
    pairs = engine.analyze(text)["lines"][0]["internal"]
    assert len(pairs) > 8
    assert any(p["start"] == 41 and p["end"] == 42 for p in pairs)
    assert not engine.analyze("night " + "the " * 14 + "light")["lines"][0]["internal"]


def test_plan_conflict_order_and_excerpt(engine):
    text = "night\nlight\nsight\nbright\n\n" + "zx" * 5001 + "\nlight"
    result = engine.analyze(text, plan="AABB")
    assert result["lines"][3]["plan"] == "miss"
    assert 'line 1 "night"' in result["plan_notes"][1]
    assert result["lines"][5]["text"] == "zx" * 5001
    assert "…" in result["plan_notes"][-1] and len(result["plan_notes"][-1]) < 180


def test_dictionary_backed_informal_readings(engine):
    assert {"dont", "shouldve", "couldve", "walkin", "ive", "yall"} <= engine.lyric_aliases.keys()
    for spelling, target in engine.lyric_aliases.items():
        assert engine.info.get(spelling, {}).get("conf") in (None, "g2p")
        assert engine.info[target]["conf"] == "dict"
        assert target.replace("'", "") == spelling
        raw = engine.word_info(spelling)
        canonical = engine.word_info(target)
        assert raw["known"] and raw["norm"] == target
        assert raw == dict(canonical, word=spelling)
    for word in ["cant", "wont", "well", "were", "ill", "shell", "its", "talkin", "thinking"]:
        assert engine.word_info(word)["norm"] == word
    for text, density in [("dont\nwont", 1), ("shouldve\ncouldve", 2),
                          ("walkin’\ntalkin’", 2), ("yall\nfall", 1)]:
        result = engine.analyze(text)
        assert result["scheme"] == "AA"
        assert result["rhyme_density"] == density
        assert [line["text"] for line in result["lines"]] == text.splitlines()
    assert engine.analyze("shouldve couldve")["lines"][0]["internal"][0]["tier"] == "perfect"
    assert not engine.word_info("zzqxwalkin")["known"]
    hits = engine.rhymes("shouldve", verified_words=True)
    assert hits["reading"] == "should've" and hits["word"] == "shouldve"
    assert {"could've", "would've"} <= {x["word"] for x in hits["perfect"]}


@pytest.mark.parametrize("a,b", [
    ("drivin", "strivin"), ("ridin", "hidin"), ("cryin", "flyin"),
    ("dreamin", "screamin"), ("missin", "kissin"), ("turnin", "burnin"),
    ("breakin", "shakin"), ("leavin", "believin"), ("prayin", "stayin"),
    ("chasin", "racin"), ("lovin", "shovin"),
])
def test_informal_verb_readings(engine, a, b):
    pair = engine.analyze(f"{a}’\n{b}’")
    assert pair["scheme"] == "AA" and pair["rhyme_density"] == 2
    assert engine.analyze(f"{a}' {b}'")["lines"][0]["internal"][0]["tier"] == "perfect"
    for left, right in [(a, b), (b, a)]:
        entry = engine.info[left + "'"]
        assert entry["conf"] == "derived" and entry["pos"] == ["v"]
        assert entry["prons"] == [engine.info[left + "g"]["prons"][0].removesuffix(" NG") + " N"]
        assert engine.word_info(left + "'")["stress"] == engine.word_info(left + "g")["stress"]
        result = engine.rhymes(left + "'", verified_words=True, limit=5000)
        exact = {row["word"] for row in result["perfect"]}
        assert right + "'" in exact and right + "g" not in exact
    assert "ceilin'" not in engine.info and "sprin'" not in engine.info


def test_reviewed_bare_performances(engine):
    forms = """drivin strivin ridin hidin cryin flyin dreamin screamin missin kissin
               turnin burnin breakin shakin leavin believin prayin stayin racin shovin shittin""".split()
    forms += "winnin losin plannin puttin cuttin carryin creatin lyin hopin dyin droppin stoppin hittin swimmin throwin lettin addin hurtin helpin holdin climbin callin washin breathin bleedin bitin writin".split()
    double = {root + ending for root in ("could", "should", "would") for ending in ("ntve", "n'tve", "nt've")}
    compounds = {"rock'nroll", "rockn'roll", "rock-n-roll", "rock-'n'-roll"}
    from engine import reviewed_query_aliases
    spelling_aliases=reviewed_query_aliases(engine.info)
    assert spelling_aliases=={"inbetween":"in-between","cmon":"c'mon","whadya":"whaddaya"}
    assert engine.lookup_aliases.keys() - engine.lyric_aliases.keys() - spelling_aliases.keys() == set(forms) | double | compounds
    for raw in forms:
        target = raw + "'"
        assert engine.info.get(raw, {}).get("conf") in (None, "g2p")
        assert engine.word_info(raw) == dict(engine.word_info(target), word=raw)
        response = engine.rhymes(raw, verified_words=True)
        assert response["reading"] == target and response["confidence"] == "derived"
        assert response["perfect"] == engine.rhymes(target, verified_words=True)["perfect"]
    for raw in ["lovin", "chasin", "talkin", "robin", "cousin", "within", "fuckin"]:
        assert engine.word_info(raw)["norm"] == raw
    assert not engine.word_info("zzqxridin")["known"]
    for a, b in zip(forms[:18:2], forms[1:18:2]):
        assert engine.analyze(f"{a}\n{b}")["scheme"] == "AA"
        assert engine.analyze(f"{a} {b}")["lines"][0]["internal"][0]["tier"] == "perfect"


@pytest.mark.parametrize("ending", ["n't've", "n’t’ve", "ntve", "n'tve", "nt’ve", "nʼtve", "nt've"])
def test_negative_perfect_forms(engine, ending):
    roots = ["could", "should", "would"]
    originals = [root + ending for root in roots]
    targets = {root + "n't've" for root in roots}
    verse = engine.analyze("\n".join(originals))
    assert verse["scheme"] == "AAA" and verse["rhyme_density"] == 3
    assert verse["total_syllables"] == 9
    assert [line["text"] for line in verse["lines"]] == originals
    assert engine.analyze(" ".join(originals))["lines"][0]["internal"][0]["tier"] == "perfect"
    for root, word in zip(roots, originals):
        target = root + "n't've"
        result = engine.rhymes(word, verified_words=True)
        assert result["confidence"] == "derived"
        stem = engine.info[root + "n't"]["prons"][0]
        assert result["pronunciations"] == [stem + " AH0 V", stem.removesuffix(" T") + " AH0 V"]
        assert {x["word"] for x in result["perfect"]} == targets - {target}
        assert engine.word_info(word)["norm"] == target
        assert engine.word_info(root + "'ve")["syllables"] == 2
        assert not engine.word_info("zzqx" + ending)["known"]


def test_rock_and_roll_dictionary_variants(engine):
    from engine import lyric_aliases, performed_aliases
    target = "rock'n'roll"
    exact = engine.rhymes(target, verified_words=True)["perfect"]
    assert "soul" in {x["word"] for x in exact}
    for raw in ["rocknroll", "rock'nroll", "rockn'roll", "rock-n-roll", "rock-'n'-roll"]:
        assert engine.rhymes(raw, verified_words=True)["perfect"] == exact
        assert engine.word_info(raw)["stress"] == "/u/"
        for conf in ("dict", "derived"):
            info = {target: engine.info[target], raw: {"conf": conf}}
            assert raw not in lyric_aliases(info) | performed_aliases(info)
    for raw in ["rockne", "rockwell", "rock-and-roll", "n"]:
        assert engine.word_info(raw)["norm"] == raw


def test_initial_elisions_in_lyrics(engine):
    for raw, norm in [("’cause", "'cause"), ("ʼem", "'em"), ("'til", "'til"),
                      ("’tis", "'tis"), ("’twas", "'twas"), ("'cause'", "cause"),
                      ("‘cause’", "cause"), ("'night'", "night")]:
        line = engine.analyze(raw)["lines"][0]
        assert line["text"] == raw and line["words"][0]["norm"] == norm
        assert line["words"][0]["known"]
    assert engine.analyze("’cause\nlaws")["scheme"] == "AB"
    assert engine.analyze("cause\nlaws")["scheme"] == "AA"
    words = engine.analyze("rock ’n’ roll")["lines"][0]["words"]
    assert [(x["norm"], x["stress"]) for x in words] == [("rock", "/"), ("'n", "u"), ("roll", "/")]
    assert engine.word_info("n")["stress"] == "/"


@pytest.mark.parametrize("phrase", ["rock n roll", "Rhythm n Blues", "‘Rock n Roll’", "I play rhythm  n\tblues"])
def test_spaced_music_connector(engine, phrase):
    marked = phrase.replace(" n", " ’n’")
    result = engine.analyze(phrase + "\nrun and hide")
    other = engine.analyze(marked + "\nrun and hide")
    assert result["rhyme_density"] == other["rhyme_density"]
    line = result["lines"][0]
    assert line["text"] == phrase
    middle = line["words"][-2]
    assert (middle["word"], middle["norm"], middle["stress"]) == ("n", "'n", "u")
    assert engine.lookup_tokens(phrase) == engine.lookup_tokens(marked)


def test_connector_boundaries_and_quoted_phrases(engine):
    for raw in ["N", "rock N roll", "rock, n roll", "rock n roll-call",
                "bed-rock n roll", "R n B", "A N Smith", "rock\nn roll", "rock n rollers"]:
        assert engine.performed_text(raw) == raw
    assert engine.lookup_tokens("‘cause and effect’")[0] == "cause"
    assert engine.lookup_tokens("’cause I can")[0] == "'cause"
    assert engine.analyze("‘cause and effect’")["lines"][0]["words"][0]["stress"] == "/"


def test_line_tools_require_verified_pronunciation(engine):
    for source in ("zzqxnight","vlog"):
        assert not engine.word_info(source)["known"]
        suggestions=engine.line_help(source)["suggestions"]
        assert not any(suggestions.values())
        ranked=engine.rank_lines(source,["light","fog","dog",source])["lines"]
        assert all(row["tier"] in ("none","repeat") and row["multi"]==0 for row in ranked)
    candidates={row["text"]:row for row in engine.rank_lines("night",["zzqxnight","light"])["lines"]}
    assert candidates["zzqxnight"]["tier"]=="none" and not candidates["zzqxnight"]["keep"]
    assert candidates["light"]["tier"]=="perfect"
    candidates={row["text"]:row for row in engine.rank_lines("blue night",["true zzqxnight light","true light"])["lines"]}
    assert candidates["true zzqxnight light"]["tier"]=="perfect"
    assert candidates["true zzqxnight light"]["multi"]==0
    assert candidates["true light"]["multi"]>=1
    for source in ("zzqxnight","vlog"):
        assert engine.verify(source,["light","fog","dog"])["items"]==[]
    verified=engine.verify("night",["light","vlog light","zzqxnight light"])
    assert [x["text"] for x in verified["items"]]==["light"]
    assert engine.line_help("night")["suggestions"]["perfect"]
    assert all(row["conf"] in ("dict","derived") for rows in engine.line_help("night")["suggestions"].values() for row in rows)

def test_generated_padding_is_rejected_without_censoring_meaningful_endings(engine):
    from engine import meaningless_padding
    source="I know I will never go"
    padded=["I can not let go so so","Oh oh oh oh","I wanted to go and","I will go yeah oh"]
    meaningful=["I just wanted to know","I saw the gentle glow","I watch the river flow though","I know that too"]
    for line in padded:
        assert meaningless_padding(line,source),line
    for line in meaningful:
        assert not meaningless_padding(line,source),line
    assert not meaningless_padding("I still believe in you too","I never thought I'd see you")
    assert not meaningless_padding("yeah oh yeah","oh yeah oh")
    assert not meaningless_padding("I remember seeing you and","I came to see you and")
    ranked={x["text"]:x for x in engine.rank_lines(source,padded+meaningful)["lines"]}
    for line in padded:
        assert ranked[line]["forced"] and ranked[line]["score"]==0 and not ranked[line]["keep"],line
    assert ranked["I just wanted to know"]["keep"]
    assert ranked["I saw the gentle glow"]["keep"]
    verified=engine.verify("go",["so so","oh oh oh","river glow"])
    assert not any(x["text"] in ("so so","oh oh oh") for x in verified["items"])


def test_possible_rhyme_combinations_are_optional_and_sound_specific(engine):
    text="[Verse]\nseed\nread\nred\nbed\nneed\nzzqxnight\n\ncat\ncap\nmat\n\nnight\nnight"
    assert "rhyme_combinations" not in engine.analyze(text)
    result=engine.analyze(text,combinations=True)
    assert "\n".join(line["text"] for line in result["lines"])==text
    assert result["scheme"]==engine.analyze(text)["scheme"]
    groups=result["rhyme_combinations"]
    assert [(g["tier"],g["sound"],[m["line"] for m in g["lines"]]) for g in groups]==[
        ("perfect","IY D",[2,3,6]),("perfect","EH D",[3,4,5]),
        ("perfect","AE T",[9,11]),("family","AE STOP_U",[9,10,11])]
    assert all(len({m["word"] for m in g["lines"]})>=2 for g in groups)
    assert not any(m["word"]=="zzqxnight" for g in groups for m in g["lines"])
    long="\n".join("night" if i%2 else "light" for i in range(405))
    group=engine.analyze(long,combinations=True)["rhyme_combinations"]
    assert len(group)==1 and len(group[0]["lines"])==405
    assert group[0]["lines"][-1]["line"]==405
    assert not engine.analyze("night\n\nlight\n\nzzqxnight",combinations=True)["rhyme_combinations"]
    # Unstressed variants do not create false groups; a documented stressed
    # alternative is still available when the default reading is reduced.
    reduced=engine.analyze("to\nwho\nduh\n\na\nsay",combinations=True)["rhyme_combinations"]
    assert [(g["sound"],[m["word"] for m in g["lines"]]) for g in reduced]==[
        ("UW",["to","who"]),("EY",["a","say"])]

def test_line_helper_proper_names_opt_in_and_lexical_priority(engine):
    prev,cur="The waves were crashing at my feet","My heart was skipping"
    default=engine.line_help(prev,cur)
    opted=engine.line_help(prev,cur,include_names=True)
    by=lambda result:{x["word"] for rows in result["suggestions"].values() for x in rows}
    assert all(w not in engine.case_only for w in by(default))
    assert {"mozambique","dominique","martinique"} <= by(opted)-by(default)
    assert by(default) <= by(opted)
    assert {"non-compete","incomplete","obsolete","marguerite"} <= by(default)
    assert [x["word"] for x in default["suggestions"]["perfect"]][:2]==["incomplete","obsolete"]
    for result in (default,opted):
        assert result["needed"]==3 and result["fits_count"]
        assert all(row["syllables"]==3 for rows in result["suggestions"].values() for row in rows)
    # Normal searches must not inherit this separate helper preference.
    assert "mozambique" in {x["word"] for x in engine.rhymes("feet",syllables=[3],limit=500)["near"]}


def test_separate_rhyme_length_and_verified_syllable_coverage_p293(engine):
    from pathlib import Path
    import json
    cases=json.loads((Path(__file__).resolve().parents[1]/"docs/rhyme-metrics-p293-fixtures.json").read_text())
    for c in cases:
        r=engine.analyze(c["text"],readings=c.get("readings"))
        assert r["rhyme_density"]==c["density"],c
        assert r["rhyme_length_distribution"]==c["distribution"],c
        coverage=r["rhyme_coverage"]
        assert coverage["verified_syllables"]==c["verified"] and coverage["matched_syllables"]==c["matched"] and coverage["unverified_words"]==c["unverified"] and coverage["no_vowel_words"]==c.get("no_vowel",0),c


def test_rhyme_metrics_preserve_legacy_analysis_p293(engine):
    from pathlib import Path
    import hashlib,json
    for c in json.loads((Path(__file__).resolve().parents[1]/"docs/rhyme-metrics-p293-legacy.json").read_text()):
        r=engine.analyze(**{k:v for k,v in c.items() if k not in ("density","legacy_sha256")})
        assert r["rhyme_density"]==c["density"]
        cov=r.pop("rhyme_coverage")
        dist=r.pop("rhyme_length_distribution")
        assert 0<=cov["matched_syllables"]<=cov["verified_syllables"]
        assert all(count>0 for _,count in dist)
        assert hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()==c["legacy_sha256"],c


def test_rhyme_metrics_overlap_oracle_p293(engine):
    import random, collections
    from build_index import VOWELS, strip
    randomizer=random.Random(293)
    vocabulary=["cat","hat","bat","rat","dog","log","walking","talking","night","light","read","red","seed",
                "a","the","fall","call","forget","regret","qzxvunknown","hm","ninety","nine","should've"]
    for trial in range(240):
        words=randomizer.choices(vocabulary,k=trial%39+1)
        seq=[];ends=[]
        unverified=no_vowels=0
        for word in words:
            info=engine.info.get(word)
            if not info or info["conf"]=="g2p":
                seq.append(None);ends.append((len(seq)-1,word));unverified+=1
                continue
            ph=engine.pronunciations(word)[0][0]
            vowels=[strip(p).replace("AO","AA") for p in ph if strip(p) in VOWELS]
            if not vowels:
                no_vowels+=1;continue
            seq.extend(vowels);ends.append((len(seq)-1,word))
        # Deliberately independent, explicit set/slice oracle; no interval or
        # longest-per-end reduction used by the production calculation.
        covered=set();lengths=collections.Counter()
        for k,(current,word) in enumerate(ends):
            if k==0:continue
            best=0
            for prior,other in ends[max(0,k-15):k]:
                if word==other:continue
                for n in range(1,min(prior+1,current-prior)+1):
                    current_run=seq[current-n+1:current+1]
                    prior_run=seq[prior-n+1:prior+1]
                    if None in current_run or current_run!=prior_run:break
                    best=max(best,n)
                    covered.update(range(prior-n+1,prior+1))
                    covered.update(range(current-n+1,current+1))
            lengths[best]+=1
        actual=engine.rhyme_metrics(" ".join(words))
        assert actual["rhyme_length_distribution"]==[[k,v] for k,v in sorted(lengths.items())],words
        assert actual["rhyme_coverage"]=={"matched_syllables":len(covered),"verified_syllables":sum(x is not None for x in seq),
            "unverified_words":unverified,"no_vowel_words":no_vowels},words
        expected=round(sum(k*v for k,v in lengths.items())/(len(ends)-1),3) if len(ends)>1 else 0
        assert actual["rhyme_density"]==expected,words


def test_phone_and_primary_truthful_copy_handlers_match_p294():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    def read(path):
        text=path.read_text()
        return text.split("// Keep the button intact across rapid taps.",1)[1].split("// ---------------- AI line writer",1)[0]
    assert read(root/"static/app.js")==read(root/"phone/static/app.js")
    phone=(root/"phone/static/app.js").read_text()
    assert "copyText(b.dataset.copy,b.closest('.bankitem')?.querySelector('.banktxt'),b)" in phone
    assert "copyText(c.dataset.copy,c.classList.contains('cp')?c.parentElement.querySelector('.txt'):c,c.classList.contains('cp')?c:null)" in phone
    assert "navigator.clipboard.writeText(b.dataset.copy).then" not in phone
    for path in ["static/songsheet.js","phone/static/songsheet.js"]:
        script=(root/path).read_text()
        assert 'if (copy) await copyText(soundData().W.lex.reviewedWords.get(x.word)?.display||x.word, li.querySelector(".w span"));' in script
