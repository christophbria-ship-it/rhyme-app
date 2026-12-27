"""Precompute rhyme indices from CMUdict + WordNet POS + frequency list -> data/index.pkl"""
import re, pickle, math, os, collections, json
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
WORDNET_POS = {"noun": "n", "verb": "v", "adj": "adj", "adv": "adv"}
VOWELS = {"AA","AE","AH","AO","AW","AY","EH","ER","EY","IH","IY","OW","OY","UH","UW"}
# consonant families for slant ("family") rhymes
FAM = {}
for grp, ps in {"STOP_V":"B D G","STOP_U":"P T K","FRIC_V":"V DH Z ZH","FRIC_U":"F TH S SH HH",
                "NAS":"M N NG","LIQ":"L R","AFF":"CH JH","GLD":"W Y"}.items():
    for p in ps.split(): FAM[p] = grp

def strip(p): return re.sub(r"\d", "", p)
def is_v(p): return strip(p) in VOWELS

def rhyme_tail(phones):
    """phones from last primary stressed vowel (fallback secondary, then last vowel)."""
    for mark in ("1", "2"):
        idx = [i for i, p in enumerate(phones) if p.endswith(mark)]
        if idx: return phones[idx[-1]:]
    idx = [i for i, p in enumerate(phones) if is_v(p)]
    return phones[idx[-1]:] if idx else phones

def keys(phones):
    raw = rhyme_tail(phones)
    t = [strip(p) for p in raw]
    stressed = any(p[-1] in "12" for p in raw)
    perfect = " ".join(t)
    family = " ".join(p if p in VOWELS else FAM.get(p, p) for p in t)
    asson = ("" if stressed else "u:") + " ".join(p for p in t if p in VOWELS)
    conson = " ".join("*" if p in VOWELS else p for p in t)
    return perfect, family, asson, conson

# Supplement existing spellings without moving saved pronunciation indices.
# See docs/acceptance.md P46 for how these contrasts were checked.
ADDITIONAL_READINGS = {
    "house": "HH AW1 Z",             # verb, as in housed
    "mouth": "M AW1 DH",            # verb, as in mouthed
    "entrance": "IH0 N T R AE1 N S", # verb, as in entranced
    "refuse": "R EH1 F Y UW2 S",     # noun, unvoiced ending
    "row": "R AW1",                  # argument
    "does": "D OW1 Z",               # plural of doe
}


# Additional source-reviewed noun/verb contrasts. Keep original CMUdict
# ordering and append only explicitly documented missing readings.
with open(os.path.join(D, "contextual-readings.json"), encoding="utf-8") as source:
    CONTEXTUAL_READINGS = json.load(source)
with open(os.path.join(D, "performance-readings.json"), encoding="utf-8") as source:
    PERFORMANCE_READINGS = json.load(source)
with open(os.path.join(D, "informal-spelling-choices.json"), encoding="utf-8") as source:
    INFORMAL_SPELLING_CHOICES = json.load(source)




# Dictionary readings transcribed into the rhotic phone inventory used
# here. See P65 for sources and exclusions. No estimated frequency boost.
RARE_ENTRIES = {
    "starstruck": ("S T AA1 R S T R AH2 K", "adj", "Overawed by a celebrity or fascinated by fame.", "CMUdict and Merriam-Webster"),
    "chilver": ("CH IH1 L V ER0", "n", "Dialect in England · A young female sheep.", "Wiktionary and Merriam-Webster"),
    "curple": ("K ER1 P AH0 L", "n", "Scottish · The rear of a horse, or the strap that runs under its tail to hold a saddle in place.", "Wiktionary and Merriam-Webster"),
    "empurple": ("IH0 M P ER1 P AH0 L", "v", "To give something a purple hue or to turn purple.", "Merriam-Webster"),
}

# Review the pronunciation, part of speech and exact shared WordNet sense
# for each spelling. Keep the original dictionary readings and frequencies.
CLOSED_COMPOUNDS = {
    "ceasefire": ("cease-fire", "noun", "a state of peace agreed to between opponents so they can discuss peace terms"),
    "coworker": ("co-worker", "noun", "an associate that one works with"),
    "coverup": ("cover-up", "noun", "concealment that attempts to prevent something scandalous from becoming public"),
    "nondiscrimination": ("non-discrimination", "noun", "fairness in treating people without prejudice"),
    "nonnegotiable": ("non-negotiable", "adj", "cannot be bought or sold"),
    "offline": ("off-line", "adj", "not connected to a computer network"),
    "timeout": ("time-out", "noun", "a brief suspension of play"),
}

# Reviewed senses that are documented for a closed spelling but absent from
# the bundled WordNet release. Keep these separate from the WordNet gloss used
# above to validate pronunciation and part-of-speech eligibility.
EXTERNAL_COMPOUND_SENSES = {
    "nonnegotiable": [
        ["adj", "cannot be changed by discussion", [], []],
    ],
}

with open(os.path.join(D, "informal-words.json"), encoding="utf-8") as source:
    INFORMAL_WORDS = json.load(source)
with open(os.path.join(D, "reviewed-words.json"), encoding="utf-8") as source:
    REVIEWED_WORDS = json.load(source)
if INFORMAL_WORDS.keys() & REVIEWED_WORDS.keys():
    raise ValueError("Overlapping documented vocabulary")
DOCUMENTED_WORDS = INFORMAL_WORDS | REVIEWED_WORDS

# Explicitly reviewed grammatical short forms: dictionary readings where
# available, and a small number of source-transcribed US readings otherwise.
# Eligibility does not imply a WordNet part-of-speech tag or a missing-apostrophe alias.
with open(os.path.join(D, "contractions.json"), encoding="utf-8") as source:
    CONTRACTION_DATA = json.load(source)
CONTRACTION_FORMS = frozenset(CONTRACTION_DATA["forms"])


# Restrict the informal -ing variant to reviewed verb forms. Spelling
# alone would also generate false variants for nouns like "ceiling".
INFORMAL_BASES = frozenset("""
    driving striving riding hiding crying flying dreaming screaming missing kissing
    turning burning breaking shaking leaving believing praying staying chasing racing
    loving shoving fucking shitting
    winning losing planning putting cutting carrying creating lying hoping dying
    dropping stopping hitting swimming throwing letting adding lifting stating
    hurting helping holding climbing falling calling pulling washing breathing
    bleeding biting writing
""".split())


# Keep this list narrow. Both components must have a dictionary reading.
DOUBLE_CONTRACTIONS = {root + "n't've": root for root in ("could", "should", "would")}


def load():
    prons = collections.OrderedDict()
    for line in open(os.path.join(D, "cmudict.dict"), encoding="utf-8"):
        line = line.split("#")[0].strip()
        if not line: continue
        w, *ph = line.split()
        w = re.sub(r"\(\d+\)$", "", w).lower()
        prons.setdefault(w, []).append(ph)
    for word, reading in ADDITIONAL_READINGS.items():
        phones = reading.split()
        if phones not in prons[word]:
            prons[word].append(phones)
    for word, entry in CONTEXTUAL_READINGS.items():
        if word not in prons:
            raise ValueError(f"Contextual reading has no CMUdict spelling: {word}")
        for reading in entry["added"]:
            phones = reading.split()
            if phones in prons[word]:
                raise ValueError(f"Duplicate contextual reading for {word}: {reading}")
            prons[word].append(phones)
    conf = {w: "dict" for w in prons}
    extra = os.path.join(D, "extra_words.tsv")  # generated by prepare_words.py (derived / g2p pronunciations)
    if os.path.exists(extra):
        for line in open(extra, encoding="utf-8"):
            w, c, ph = line.rstrip("\n").split("\t")
            if c == "g2p" and (len(w) <= 3 or not re.search(r"[aeiouy]", w)): continue  # mostly abbreviations
            if w not in prons: prons[w] = [ph.split()]; conf[w] = c
    freq = {}  # wordfreq zipf (0..8)
    for line in open(os.path.join(D, "zipf.tsv"), encoding="utf-8"):
        w, z = line.rstrip("\n").split("\t"); freq[w] = float(z)
    pos = collections.defaultdict(set)
    for f, tag in WORDNET_POS.items():
        for line in open(os.path.join(D, "wordnet", "index." + f), encoding="utf-8"):
            if line.startswith(" "): continue
            pos[line.split(" ", 1)[0].replace("_", " ")].add(tag)
        # exceptions (inflected forms): went -> verb etc.
        for line in open(os.path.join(D, "wordnet", f + ".exc"), encoding="utf-8"):
            pos[line.split()[0]].add(tag)
    for target, root in DOUBLE_CONTRACTIONS.items():
        if target in prons and conf[target] != "g2p":
            continue
        negative, perfect = root + "n't", root + "'ve"
        if conf.get(negative) != "dict" or conf.get(perfect) != "dict":
            raise ValueError(f"Missing contraction components for {target}")
        stem, suffix = prons[negative][0], prons[perfect][0][-2:]
        if stem[-3:] != ["AH0", "N", "T"] or suffix != ["AH0", "V"]:
            raise ValueError(f"Unexpected contraction ending for {target}")
        # Full and reduced medial /t/ readings, both retaining final /v/.
        prons[target] = [stem + suffix, stem[:-1] + suffix]
        conf[target] = "derived"
    for base in sorted(INFORMAL_BASES):
        target = base[:-1] + "'"
        if target in prons:
            continue
        readings = [ph[:-1] + ["N"] for ph in prons.get(base, []) if ph[-2:] == ["IH0", "NG"]]
        if not readings or conf.get(base) != "dict" or not base.endswith("ing"):
            raise ValueError(f"Missing dictionary -ing reading for {base}")
        prons[target] = readings
        conf[target] = "derived"
    return prons, freq, pos, conf

MANNER = {}
for grp, ps in {"stop":"B D G P T K","fric":"V DH Z ZH F TH S SH HH","aff":"CH JH","nas":"M N NG","liq":"L R","gld":"W Y"}.items():
    for p in ps.split(): MANNER[p] = grp

def segments(phones):
    """rhyme tail split into consonant clusters following each vowel: [[cons...], ...]"""
    segs = []
    for p in (strip(x) for x in rhyme_tail(phones)):
        if p in VOWELS: segs.append([])
        elif segs: segs[-1].append(p)
    return segs

def cons_sim(a, b):
    """0..1 consonant similarity of two equal-length segment lists (slant rhyme score)."""
    if len(a) != len(b) or not a: return 0.0
    tot = 0.0
    for x, y in zip(a, b):
        if not x and not y: sc = 1.0
        elif not x or not y: sc = 0.0
        else:
            p, q = x[-1], y[-1]
            sc = 1.0 if p == q else 0.8 if FAM.get(p) == FAM.get(q) else 0.6 if MANNER.get(p) == MANNER.get(q) else 0.2
            if len(x) != len(y): sc *= 0.8
        tot += sc
    return tot / len(a)

def infer_pos(w, pos):
    """POS for inflected forms (plurals, -ed, -ing, -er/-est) from their base form."""
    out = set()
    def has(b, tags): return [t for t in tags if t in pos.get(b, ())]
    cands = []
    if w.endswith("ies"): cands.append((w[:-3] + "y", ("n", "v")))
    if w.endswith("es"): cands.append((w[:-2], ("n", "v")))
    if w.endswith("s") and not w.endswith("ss"): cands.append((w[:-1], ("n", "v")))
    for suf in ("ed", "ing"):
        if w.endswith(suf) and len(w) > len(suf) + 2:
            b = w[:-len(suf)]
            cands += [(b, ("v",)), (b + "e", ("v",)), (b[:-1], ("v",)) if len(b) > 2 and b[-1] == b[-2] else (b, ())]
            if suf == "ed" and b.endswith("i"): cands.append((b[:-1] + "y", ("v",)))
            if suf == "ing": out.add("n") if any(has(c, ("v",)) for c, _ in cands[-3:]) else None
    for suf in ("er", "est"):
        if w.endswith(suf):
            b = w[:-len(suf)]
            cands += [(b, ("adj",)), (b + "e", ("adj",)), (b[:-1] + "y", ("adj",)) if b.endswith("i") else (b, ()), (b[:-1], ("adj",)) if len(b) > 2 and b[-1] == b[-2] else (b, ())]
    for b, tags in cands:
        out.update(has(b, tags))
    if out & {"v"} and (w.endswith("ed")): out.add("adj")
    return out if (out - {"n", "adj"} or any(has(b, t) for b, t in cands)) else set()

def zipf(count, total):  # zipf-like scale 0..~8
    return round(math.log10(count / total * 1e9), 2) if count else 0.0

def build():
    prons, freq, pos, conf = load()
    for word, entry in CONTRACTION_DATA["readings"].items():
        reviewed = [reading.split() for reading in entry["phones"]]
        if conf.get(word) == "dict":
            if any(reading not in prons[word] for reading in reviewed):
                raise ValueError(f"Review overlapping contraction reading for {word}")
        else:
            prons[word] = reviewed
            conf[word] = "dict"
    if any(conf.get(word) != "dict" for word in CONTRACTION_FORMS):
        raise ValueError("Unverified contraction in reviewed list")
    for closed, (hyphenated, part, _) in CLOSED_COMPOUNDS.items():
        if (conf.get(closed) != "dict" or conf.get(hyphenated) != "dict"
                or prons[closed] != prons[hyphenated] or WORDNET_POS[part] not in pos.get(hyphenated, ())):
            raise ValueError(f"Review the compound spelling {closed} and its reference {hyphenated}")
    for word, (reading, _, _, _) in RARE_ENTRIES.items():
        if word in prons:
            # A reviewed gloss can supply a missing part of speech without
            # duplicating or replacing an existing pronunciation.
            if conf[word] != "dict" or reading.split() not in prons[word] or pos.get(word):
                raise ValueError(f"Review overlapping dictionary entry for {word}")
            continue
        prons[word] = [reading.split()]
        conf[word] = "dict"
    for word, entry in DOCUMENTED_WORDS.items():
        if "plural_of" in entry or "spelling_of" in entry or "past_of" in entry or "possessive_of" in entry or "progressive_of" in entry or "multiple_verb_bases" in entry:
            continue
        readings = [entry["phones"], *entry.get("alternate_phones", ())]
        if conf.get(word) != "dict":
            prons[word] = []
            conf[word] = "dict"
        for reading in readings:
            phones = reading.split()
            if phones not in prons[word]:
                prons[word].append(phones)
        excluded = [p.split() for p in entry.get("excluded_phones", ())]
        if excluded:
            # Explicit source-reviewed corrections only, never a blanket
            # pronunciation filter. Keep the replacement reading available.
            if any(p not in prons[word] for p in excluded) or any(p.split() in excluded for p in readings):
                raise ValueError(f"Review excluded reading for {word}")
            prons[word] = [p for p in prons[word] if p not in excluded]
        if entry.get("prefer_reviewed"):
            # A source-backed local place-name reading takes priority without
            # discarding other documented pronunciations.
            preferred = [reading.split() for reading in readings]
            prons[word] = preferred + [p for p in prons[word] if p not in preferred]
    # Separate a documented letter-name reading from its lowercase homograph.
    for word, entry in DOCUMENTED_WORDS.items():
        base = entry.get("separate_from")
        if base:
            moved = entry["phones"].split()
            if moved in prons[base]:
                prons[base].remove(moved)
            if not prons[base]:
                raise ValueError(f"Missing lowercase reading for {base}")
    # Review a source-backed proper possessive without upgrading a derived
    # reading to dictionary confidence or retagging its already-known base.
    with open(os.path.join(D, "wordnet", "case_only.txt"), encoding="utf-8") as source:
        proper_bases = {line.strip() for line in source if line.strip()}
    # A source-reviewed dictionary name is an equally documented base.
    proper_bases.update(w for w, e in DOCUMENTED_WORDS.items()
                        if e.get("names_only") and not e.get("possessive_of")
                        and conf.get(w) == "dict")
    for word, entry in DOCUMENTED_WORDS.items():
        base = entry.get("possessive_of")
        if not base:
            continue
        if (word != base + "'s" or base not in proper_bases or conf.get(base) != "dict"
                or not entry.get("names_only") or conf.get(word) != "derived"
                or entry.get("alternate_phones") or len(prons[base]) != 1):
            raise ValueError(f"Review proper possessive base for {word}")
        base_phones = prons[base][0]
        # Explicitly reviewed bases end in a vowel, voiced /d/ or /l/.
        if not (is_v(base_phones[-1]) or base_phones[-1] in {"D", "L"}):
            raise ValueError(f"Review proper possessive allomorph for {word}")
        reading = base_phones + ["Z"]
        if prons[word] != [reading] or entry["phones"].split() != reading:
            raise ValueError(f"Review existing derived possessive reading for {word}")
    # Explicit verb-exception repairs preserve the legacy generated file and
    # derived confidence, while checking the exact old and new phone sets.
    with open(os.path.join(D, "wordnet", "verb.exc"), encoding="utf-8") as source:
        verb_exceptions = {parts[0]: parts[1:] for line in source
                           if (parts := line.split())}
    # A source-reviewed homograph can have more than one genuine verb base.
    # Keep the old reading first (existing selections) and add the other
    # explicitly verified allomorphs, rather than replacing a valid sense.
    for word, entry in DOCUMENTED_WORDS.items():
        bases = entry.get("multiple_verb_bases")
        if not bases:
            continue
        suffix = entry["inflection_suffix"].split()
        if (len(bases) != 2 or suffix not in (["D"], ["IH0", "NG"])
                or not word.endswith("ed" if suffix == ["D"] else "ing")
                or conf.get(word) != "derived"
                or prons[word] != [entry["previous_phones"].split()]
                or not any(base in verb_exceptions.get(word, ()) for base in bases)):
            raise ValueError(f"Review homograph verb bases for {word}")
        readings = []
        for base, expected in bases.items():
            if (conf.get(base) != "dict" or "v" not in pos.get(base, ())
                    or prons[base] != [p.split() for p in expected]
                    or any(phones[-1] != "L" for phones in prons[base])):
                raise ValueError(f"Review homograph base pronunciation {base} for {word}")
            for phones in prons[base]:
                reading = phones + suffix
                if reading not in readings:
                    readings.append(reading)
        if (readings[0] != prons[word][0] or
                readings != [p.split() for p in [entry["phones"], *entry.get("alternate_phones", ())]]):
            raise ValueError(f"Review homograph verb inflection for {word}")
        prons[word] = readings
    for word, entry in DOCUMENTED_WORDS.items():
        if not entry.get("base_readings"):
            continue
        past = entry.get("past_of")
        progressive = entry.get("progressive_of")
        base = past or progressive
        # Directly documented silent-e forms and phrasal verb inflections
        # also have a validated regular spelling relation, even when WordNet
        # does not list them as exceptions.
        regular = entry.get("regular_spelling")
        spelling_ok = (base in verb_exceptions.get(word, ()) or
                       (regular == "silent-e" and base and base.endswith("e") and
                        word == (base + "d" if past else base[:-1] + "ing")) or
                       (regular == "phrasal" and base and progressive and word == base + "ing") or
                       (regular == "single-l" and base and base.endswith("l") and past and word == base + "ed"))
        if (bool(past) == bool(progressive) or not base or not spelling_ok
                or not word.endswith("ed" if past else "ing")
                or conf.get(base) != "dict" or conf.get(word) != "derived"
                or prons[base] != [p.split() for p in entry["base_readings"]]
                or prons[word] != [entry["previous_phones"].split()]):
            raise ValueError(f"Review verb-exception derivation for {word}")
        readings = []
        for phones in prons[base]:
            if progressive:
                readings.append(phones + ["IH0", "NG"])
            elif phones[-1] == "L":
                readings.append(phones + ["D"])
            else:
                raise ValueError(f"Review explicit past allomorph for {word}")
        counterpart = entry.get("inflection_counterpart")
        if counterpart:
            # A separately attested American single-l form may have a
            # reduced syllable. Preserve its exact dictionary pronunciation.
            if (not progressive or not counterpart.endswith("ling")
                    or word != counterpart[:-3] + "ling"
                    or conf.get(counterpart) != "dict"
                    or prons[counterpart] != [p.split() for p in entry["counterpart_readings"]]
                    or any(p[-2:] != ["IH0", "NG"] for p in prons[counterpart])):
                raise ValueError(f"Review inflection counterpart for {word}")
            for reading in prons[counterpart]:
                if reading not in readings:
                    readings.append(reading)
        if readings != [p.split() for p in [entry["phones"], *entry.get("alternate_phones", ())]]:
            raise ValueError(f"Review verb-exception derived reading for {word}")
        prons[word] = readings
    for word, entry in DOCUMENTED_WORDS.items():
        if entry.get("base_readings"):
            continue
        base = entry.get("plural_of") or entry.get("spelling_of") or entry.get("past_of")
        if not base:
            continue
        if conf.get(base) != "dict":
            raise ValueError(f"Unverified base {base} for {word}")
        if ("spelling_of" in entry and entry.get("base_phones")
                and entry.get("previous_phones") and entry.get("previous_conf")):
            reading = entry["base_phones"].split()
            # Exact doubled-l spelling variant, directly documented in the
            # dictionary. Retain original raw generated file for provenance.
            if (not base.endswith("led") or word != base[:-2] + "led"
                    or prons[base] != [reading] or conf.get(word) != entry["previous_conf"]
                    or prons[word] != [entry["previous_phones"].split()]):
                raise ValueError(f"Review source-backed spelling correction for {word}")
        elif base in DOCUMENTED_WORDS:
            reading = DOCUMENTED_WORDS[base]["phones"].split()
        elif "plural_of" in entry and entry.get("base_phones") and entry.get("previous_phones"):
            # A documented plural may correct a specific historical derivation
            # without modifying the already verified underlying dictionary base.
            reading = entry["base_phones"].split()
            if (word != base + "s" or reading not in prons[base]
                    or conf.get(word) != "derived"
                    or prons[word] != [entry["previous_phones"].split()]):
                raise ValueError(f"Review previously derived plural reading for {word}")
        else:
            raise ValueError(f"Unverified base {base} for {word}")
        if "plural_of" in entry:
            # Validate the documented plural's allomorph rather than
            # promoting a spelling-model guess. Current reviewed bases end
            # in either a voiced sound or voiceless /p/ or /t/.
            if is_v(reading[-1]) or reading[-1] in {"B", "L"}:
                reading = reading + ["Z"]
            elif reading[-1] in {"P", "T"}:
                reading = reading + ["S"]
            else:
                raise ValueError(f"Review plural ending for {word}")
        elif "past_of" in entry:
            # Validate explicitly sourced allomorphs only. Preserve the
            # derived confidence, not an invented dictionary-attested reading.
            # Current reviewed bases end in a vowel or /l/, or voiceless /k,s/.
            if is_v(reading[-1]) or reading[-1] == "L":
                reading = reading + ["D"]
            elif reading[-1] in {"K", "S"}:
                reading = reading + ["T"]
            else:
                raise ValueError(f"Review past ending for {word}")
        if reading != entry["phones"].split():
            raise ValueError(f"Review sourced derived reading for {word}")
        if conf.get(word) == "dict":
            if reading not in prons[word]:
                prons[word].append(reading)
        else:
            prons[word] = [reading]
            conf[word] = "derived"
    words, info = [], {}
    idx = {k: collections.defaultdict(list) for k in ("perfect","family","asson","conson")}
    assonsig = collections.defaultdict(dict)
    for w, pl in prons.items():
        if "." in w and w not in DOCUMENTED_WORDS: continue  # only reviewed dotted forms
        i = len(words); words.append(w)
        syl = min(sum(is_v(p) for p in ph) for ph in pl)
        # Keep reviewed tags local to the exact spelling. Feeding them to
        # infer_pos would also retag existing names such as Chilvers.
        wp = {RARE_ENTRIES[w][1]} if w in RARE_ENTRIES else pos.get(w) or infer_pos(w, pos)
        if w in CLOSED_COMPOUNDS:
            wp = wp | {WORDNET_POS[CLOSED_COMPOUNDS[w][1]]}
        if w in DOCUMENTED_WORDS:
            entry = DOCUMENTED_WORDS[w]
            wp = set(entry["pos"]) if entry.get("override_pos") else wp | set(entry["pos"])
        informal = w.endswith("in'") and w[:-1] + "g" in INFORMAL_BASES
        if (informal or w in DOUBLE_CONTRACTIONS) and conf[w] == "derived":
            wp = {"v"}
        info[w] = dict(syl=syl, freq=round(freq.get(w, 0.0), 2), conf=conf[w], pos=sorted(wp), pos_inferred=w not in pos and w not in RARE_ENTRIES and w not in DOCUMENTED_WORDS and w not in CLOSED_COMPOUNDS and bool(wp),
                       segs=[segments(ph) for ph in pl],
                       len=len(w), prons=[" ".join(ph) for ph in pl])
        seen = set()
        for ph in pl:
            for name, k in zip(("perfect","family","asson","conson"), keys(ph)):
                if (name, k) in seen: continue
                seen.add((name, k)); idx[name][k].append(i)
            # assonance bucket grouped by consonant signature so slant scoring runs once per signature
            sig = tuple(tuple(x) for x in segments(ph)); ak = keys(ph)[2]
            if ("sig", ak, sig) not in seen:
                seen.add(("sig", ak, sig)); assonsig[ak].setdefault(sig, []).append(i)
    # spelling-suffix table for out-of-vocabulary guessing: suffix -> best pron (most frequent word)
    suf = {}
    for w in sorted(words, key=lambda w: -info[w]["freq"]):
        if not re.fullmatch(r"[a-zà-öø-ÿ]+", w) or info[w]["conf"] != "dict": continue  # guess OOV words from dictionary words only
        for n in range(2, min(len(w), 6) + 1):
            suf.setdefault(w[-n:], w)
    out = dict(words=words, info=info, idx={k: dict(v) for k, v in idx.items()}, suffix=suf, assonsig=dict(assonsig))
    pickle.dump(out, open(os.path.join(D, "index.pkl"), "wb"), protocol=5)
    print(f"words={len(words)} perfect_keys={len(idx['perfect'])}")

if __name__ == "__main__": build()
