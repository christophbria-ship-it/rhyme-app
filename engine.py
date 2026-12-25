"""Rhyme engine: loads precomputed indices, answers queries."""
import os, pickle, re, bisect, json, struct, math, operator
from build_index import PERFORMANCE_READINGS, INFORMAL_SPELLING_CHOICES, CONTRACTION_FORMS, DOUBLE_CONTRACTIONS, INFORMAL_BASES, DOCUMENTED_WORDS, keys, strip, VOWELS, rhyme_tail, segments, cons_sim, FAM, MANNER
import functools, copy, threading
strip = functools.lru_cache(maxsize=4096)(strip)  # hot path: phone stress-stripping (a few hundred distinct phones)
SLANT_MIN = 0.6
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
with open(os.path.join(D, "expression-repairs.json"), encoding="utf-8") as _source:
    EXPRESSION_REPAIRS = json.load(_source)
WITHHELD_EXPRESSIONS = frozenset(EXPRESSION_REPAIRS["withhold"])
with open(os.path.join(D,"reviewed-query-aliases.json"),encoding="utf-8") as _source:
    REVIEWED_QUERY_ALIASES = json.load(_source)
CASE_FORMS = {form: word for word, entry in DOCUMENTED_WORDS.items() for form in entry.get("case_forms", ())}

PAD_ALTERNATES = {"cant":"can't", "wont":"won't", "ill":"i'll", "im":"i'm",
                  "id":"i'd", "well":"we'll", "were":"we're", "wed":"we'd",
                  "shell":"she'll", "hell":"he'll", "shed":"she'd",
                  "chasin":"chasin'", "lovin":"lovin'", "talkin":"talkin'",
                  "whats":"what's", "'n":"n"}

def case_only_words():
    path = os.path.join(D, "wordnet", "case_only.txt")
    with open(path, encoding="ascii") as source:
        upstream = {line.strip() for line in source if line.strip() and not line.startswith("#")}
    # Do not infer new proper names from spelling alone. Individually documented
    # name-only additions remain explicit opt-ins without changing older names.
    reviewed_names = {word for word, entry in DOCUMENTED_WORDS.items() if entry.get("names_only")}
    return (upstream - DOCUMENTED_WORDS.keys() - CONTRACTION_FORMS) | reviewed_names


_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()
_UNITS = ((10**9, "billion"), (10**6, "million"), (1000, "thousand"), (100, "hundred"))
_NUMBER = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\b", re.ASCII)


def _cardinal(n):
    if n < 20:
        return _SMALL[n]
    if n < 100:
        tens, rest = divmod(n, 10)
        return _TENS[tens] + (" " + _SMALL[rest] if rest else "")
    for unit, name in _UNITS:
        if n >= unit:
            count, rest = divmod(n, unit)
            return _cardinal(count) + " " + name + (" " + _cardinal(rest) if rest else "")


def expand_numbers(text):
    """Mirror the browser's spoken reading without editing the source line."""
    def digits(s):
        return " ".join(_SMALL[int(d)] for d in s)

    def spoken(match):
        whole, fraction = match.groups()
        n = whole.replace(",", "")
        reading = digits(n) if len(n) > 12 or n.startswith("0") else _cardinal(int(n))
        return reading + " point " + digits(fraction) if fraction else reading

    return _NUMBER.sub(spoken, text)


WORD_RE = re.compile(r"^[a-zà-öø-ÿ][a-zà-öø-ÿ'.\-]{0,44}$")

def one_inner_coda_change(a, b):
    """With matching vowels, allow one added/dropped consonant before the last sound."""
    if len(a) != len(b) or not a or a[:-1] != b[:-1]: return False
    short, long = sorted((a[-1], b[-1]), key=len)
    if len(short) < 2 or len(short) + 1 != len(long) or short[-1] != long[-1]: return False
    return any(long[:i] + long[i+1:] == short for i in range(len(long) - 1))


def verified_inner_change(a, b):
    if not a or len(a) != len(b): return False
    changes = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(changes) != 1: return False
    i = changes[0]
    short, long = sorted((a[i], b[i]), key=len)
    first = 1 if i == len(a) - 1 else 0
    if len(short) < 1 + first or len(short) + 1 != len(long) or short[-1] != long[-1]:
        return False
    return any(long[:j] + long[j+1:] == short for j in range(first, len(long) - 1))


# A shared vowel pattern is mandatory. Score one articulatory change without
# resorting to spelling, unrelated consonance, or the legacy loose tiers.
VOICING_PAIRS = {frozenset(pair.split()) for pair in ("P B", "T D", "K G", "F V", "TH DH", "S Z", "SH ZH", "CH JH")}
PLACE_GROUPS = [set(group.split()) for group in ("M N NG", "P T K", "B D G", "F TH", "S SH", "Z ZH", "V DH")]
NASAL_CLUSTERS = {("M", "B"), ("N", "D"), ("N", "JH"), ("NG", "G")}


def close_coda_score(a, b):
    if not a or len(a) != len(b):
        return 0
    changes = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(changes) != 1:
        return 0
    i, x, y = changes[0]
    if len(x) == len(y):
        edits = [(p, q) for p, q in zip(x, y) if p != q]
        if len(edits) == 1:
            p, q = edits[0]
            if frozenset((p, q)) in VOICING_PAIRS:
                return 1
            pair = {p, q}
            if (pair <= PLACE_GROUPS[0] or
                (i < len(a) - 1 and (any(pair <= g for g in PLACE_GROUPS) or pair == {"DH", "Z"})) or
                (len(x) == 2 and x[0] == y[0] and x[0] in PLACE_GROUPS[0] and pair == {"S", "TH"})):
                return .82
        if i < len(a) - 1 and x in NASAL_CLUSTERS and y in NASAL_CLUSTERS:
            return .72
        return 0
    if verified_inner_change(a, b):
        return .9
    short, long = sorted((x, y), key=len)
    if len(short) != 1 or len(long) != 2 or short[-1] != long[-1]:
        return 0
    # The lighter cluster edit keeps an audible anchor, such as depth/death
    # or world/word. It does not give every -st or -nt word a bare -t rhyme.
    if len(a) > 1 or (long[0] in {"L", "R"} and short[0] in {"B", "D", "G", "P", "T", "K"}) or (
        long[0] in {"B", "D", "G", "P", "T", "K"} and short[0] in {"F", "V", "TH", "DH", "SH", "ZH", "CH", "JH"}
    ):
        return .76
    return 0


# Reviewed contractions and informal spellings that can lack WordNet tags.
LYRIC_SPELLINGS = frozenset("""
        ain't bussin' couldn't didn't doesn't don't hadn't hasn't haven't isn't mightn't
        mustn't needn't oughtn't shouldn't wasn't weren't wouldn't
        could've i've might've must've should've would've we've they've you've who've
        how're they're you're what're where're why're there're
        it'll that'll there'll they'll what'll who'll you'll y'all
        comin' cookin' dancin' doin' feelin' fightin' gettin' givin' hangin' havin'
        livin' lookin' payin' playin' rockin' runnin' sayin' shootin' singin' sittin'
        somethin' standin' steppin' sweatin' takin' tellin' tryin' waitin' walkin'
        watchin' workin' talkin' thinkin' rock'n'roll singin' payin' shootin' rollin'
        freakin' friggin' trippin' drippin' sippin' smokin' chillin' jammin' bitchin' flippin' bangin'
    """.split())


def lyric_aliases(info):
    """Missing apostrophes in informal lyrics. Never replace an existing reliable reading."""
    aliases = {}
    for target in sorted(LYRIC_SPELLINGS):
        source = target.replace("'", "")
        if (info.get(target, {}).get("conf") == "dict" and
                (source not in info or info[source]["conf"] == "g2p")):
            aliases[source] = target
    return aliases


def performed_aliases(info):
    """Restore reviewed informal endings only over absent or estimated readings."""
    aliases = {}
    # Don't generalize this pattern to names with multiple apostrophes.
    if info.get("rock'n'roll", {}).get("conf") == "dict":
        for spelling in ("rock'nroll", "rockn'roll", "rock-n-roll", "rock-'n'-roll"):
            if spelling not in info or info[spelling]["conf"] == "g2p":
                aliases[spelling] = "rock'n'roll"
    for target, root in DOUBLE_CONTRACTIONS.items():
        if info.get(target, {}).get("conf") not in ("derived", "dict"):
            continue
        for ending in ("ntve", "n'tve", "nt've"):
            spelling = root + ending
            if spelling not in info or info[spelling]["conf"] == "g2p":
                aliases[spelling] = target
    for base in sorted(INFORMAL_BASES):
        bare = base[:-1]
        target = bare + "'"
        if (info.get(target, {}).get("conf") == "derived" and
                (bare not in info or info[bare]["conf"] == "g2p")):
            aliases[bare] = target
    return aliases


def reviewed_query_aliases(info):
    """Explicit spelling-error input assistance; never promote the spelling."""
    aliases = {}
    for source, entry in REVIEWED_QUERY_ALIASES.items():
        target = entry["target"]
        if info.get(target, {}).get("conf") not in ("dict", "derived"):
            raise ValueError(f"Unverified target for reviewed query alias: {source}")
        # A later dictionary reading can be a genuine homograph. Do not replace it.
        if source not in info or info[source]["conf"] == "g2p":
            aliases[source] = target
    return aliases


def all_query_aliases(info):
    """One shared lookup inventory for Python and both browser formats."""
    return performed_aliases(info) | lyric_aliases(info) | reviewed_query_aliases(info)


class Engine:
    def __init__(self, path=os.path.join(D, "index.pkl")):
        d = pickle.load(open(path, "rb"))
        self.words, self.info, self.idx, self.suffix = d["words"], d["info"], d["idx"], d["suffix"]
        self.lyric_aliases = lyric_aliases(self.info)
        self.lookup_aliases = all_query_aliases(self.info)
        self.assonsig = d["assonsig"]
        self.case_only = case_only_words()
        self.sorted_words = sorted(self.words)
        self._cache = {}
        self._cache_lock = threading.Lock()
        self._related_cache = {}
        self._related_lock = threading.Lock()
        # Construct the reader once; its potentially expensive files remain lazy.
        self.assoc = Assoc()
        tp = os.path.join(D, "themes.json")
        t = json.load(open(tp)) if os.path.exists(tp) else {}
        self.themes = {k: set(v["words"]) for k, v in t.items()}
        self.theme_labels = {k: v["label"] for k, v in t.items()}

    @classmethod
    def normalize(cls, w):
        raw = (w or "").strip().translate(cls._PUNCT)
        return cls.abbreviation_key(CASE_FORMS.get(raw,raw.lower()))

    @staticmethod
    def abbreviation_key(raw):
        candidate = raw[:-1] if raw.endswith(".") else raw
        if DOCUMENTED_WORDS.get(candidate, {}).get("register") == "Written abbreviation":
            return candidate
        return raw

    def pronunciations(self, w):
        """returns (list of phone lists, guessed: bool, source word)"""
        if w in self.info:
            return [p.split() for p in self.info[w]["prons"]], False, w
        for n in range(min(len(w), 6), 1, -1):  # OOV: borrow tail from longest spelling-suffix match
            src = self.suffix.get(w[-n:])
            if src: return [p.split() for p in self.info[src]["prons"]], True, src
        return [], True, None

    @staticmethod
    def _matched_stripped(a, b):
        """Count a shared suffix; a is already stress-stripped, b is raw."""
        n = 0
        for x, y in zip(reversed(a), reversed(b)):
            if x != strip(y): break
            n += x in VOWELS
        return n

    @staticmethod
    def matched_syllables(a, b):
        return Engine._matched_stripped(tuple(strip(p) for p in a), b)

    def verified_result_word(self, word):
        info = self.info[word]
        eligible = (info["pos"] and info["conf"] in ("dict", "derived") or
                    info["conf"] == "dict" and (word in LYRIC_SPELLINGS or word in CONTRACTION_FORMS) or
                    info["conf"] in ("dict", "derived") and word in DOCUMENTED_WORDS)
        return bool(eligible and word not in self.case_only)

    def common_contraction(self, word):
        # WordNet often omits contractions. Require a common dictionary reading.
        if not re.fullmatch(r"[a-z]+(?:n't|'(?:ll|re|ve|m|d)|'all)|(?:he|she|it|that|here|there|what|who|let)'s", word):
            return False
        info = self.info[word]
        return info["conf"] == "dict" and info["freq"] >= 4.5 and word not in self.case_only

    def suggest(self, q, limit=8, verified_words=False):
        q = self.normalize(q)
        if not q: return []
        i = bisect.bisect_left(self.sorted_words, q); out = []
        while i < len(self.sorted_words) and self.sorted_words[i].startswith(q) and len(out) < 400:
            w = self.sorted_words[i]
            if not verified_words or self.verified_result_word(w) or ("'" in q and self.common_contraction(w)):
                out.append(w)
            i += 1
        out.sort(key=lambda w: (-self.info[w]["freq"], len(w)))
        return out[:limit]

    def _candidates(self, w):
        """unfiltered candidates per tier: list of (word, matched_syllables, slant_score). Cached."""
        hit = self._cache.get(w)
        if hit is not None: return hit
        prons, guessed, src = self.pronunciations(w)
        out = {"prons": prons, "guessed": guessed, "src": src, "perfect": [], "near": [], "slant": []}
        seen = {w}
        ks = [dict(zip(("perfect", "family", "asson", "conson"), keys(ph))) for ph in prons]
        segs = [tuple(tuple(coda) for coda in segments(ph)) for ph in prons]
        stripped = [tuple(strip(p) for p in ph) for ph in prons]
        for tier, name in (("perfect", "perfect"), ("near", "family")):
            for ph, k in zip(stripped, ks):
                for i in self.idx[name].get(k[name], ()):
                    c = self.words[i]
                    if c in seen: continue
                    seen.add(c)
                    m = max(self._matched_stripped(ph, q.split()) for q in self.info[c]["prons"]) if tier == "perfect" else 0
                    out[tier].append((c, m, 1.0))
        slant = {}
        for sg, k in zip(segs, ks):
            if k["asson"].startswith("u:"): continue  # no stressed vowel: assonance is meaningless
            for sig, ids in self.assonsig.get(k["asson"], {}).items():
                if one_inner_coda_change(sg, sig):
                    for i in ids:
                        c = self.words[i]
                        if c in seen: continue
                        seen.add(c)
                        slant.pop(c, None)
                        out["near"].append((c, 0, 0.9))
                    continue
                sc = cons_sim(sg, sig)
                if sc < SLANT_MIN: continue
                for i in ids:
                    c = self.words[i]
                    if c not in seen and sc > slant.get(c, 0): slant[c] = sc
            if sum(len(x) for x in sg) >= 2:  # consonance only when there is a real consonant skeleton
                for i in self.idx["conson"].get(k["conson"], ()):
                    c = self.words[i]
                    if c not in seen and c not in slant: slant[c] = SLANT_MIN
        out["slant"] = [(c, 0, round(sc, 3)) for c, sc in slant.items()]
        with self._cache_lock:
            hit = self._cache.get(w)
            if hit is not None: return hit
            if len(self._cache) > 4000: self._cache.clear()
            self._cache[w] = out
        return out

    def verified_close_candidates(self, cd, word):
        seen = {word, *(c for c, _, _ in cd["perfect"])}
        scores = {}
        for phones in cd["prons"]:
            asson = keys(phones)[2]
            if asson.startswith("u:"):
                continue
            coda = tuple(tuple(part) for part in segments(phones))
            for sig, ids in self.assonsig.get(asson, {}).items():
                score = close_coda_score(coda, sig)
                if score:
                    for idx in ids:
                        c = self.words[idx]
                        if c not in seen and score > scores.get(c, 0):
                            scores[c] = score
        return [(c, 0, score) for c, score in scores.items()]

    def rhymes(self, word, syllables=None, pos=None, min_len=None, max_len=None,
               min_freq=None, sort="score", limit=200, include=("perfect", "near", "slant"), theme=None, theme_only=False,
               min_match=None, verified_words=False, line_names=None, line_classified=False):
        w = self.normalize(word)
        if not WORD_RE.match(w): raise ValueError("invalid word")
        original = w
        w = self.lookup_aliases.get(w, w)
        if min_match is not None and not (isinstance(min_match, int) and not isinstance(min_match, bool) and 1 <= min_match <= 8):
            raise ValueError("invalid min_match")
        if theme and theme != "related" and theme not in self.themes: raise ValueError("unknown theme")
        tset = (self.related_set(w) if theme == "related" else self.themes.get(theme)) if theme else None
        cd = self._candidates(w)
        res = {"word": w, "known": not cd["guessed"], "confidence": self.info[w]["conf"] if w in self.info else "guess", "guessed_from": cd["src"] if cd["guessed"] else None,
               "pronunciations": [" ".join(p) for p in cd["prons"]], "perfect": [], "near": [], "slant": []}
        if original != w:
            res.update(word=original, reading=w)
        if verified_words:
            include = ("perfect", "near") if res["confidence"] in ("dict", "derived") else ()
        pos = set(pos) if pos else None
        key = {"score": lambda x: (x["conf"] != "dict", -x["matched_syllables"], -x["score"], -x["freq"], x["word"]),
               "freq": lambda x: (-x["freq"], x["word"]), "alpha": lambda x: x["word"],
               "length": lambda x: (x["len"], x["word"]), "syllables": lambda x: (x["syllables"], -x["freq"])}
        for tier in ("perfect", "near", "slant"):
            if tier not in include:
                res[tier + "_total"] = 0
                continue
            items = []
            candidates = self.verified_close_candidates(cd, w) if verified_words and tier == "near" else cd[tier]
            for c, m, sc in candidates:
                inf = self.info[c]
                if verified_words and not self.verified_result_word(c): continue
                if line_names is not None and (inf["conf"] not in ("dict", "derived")
                    or not re.search(r"[aeiouy]", c) or (not line_names and c in self.case_only)):
                    continue
                if line_classified and not (self.verified_result_word(c) or
                                            (line_names and c in self.case_only)):
                    continue
                if syllables and inf["syl"] not in syllables: continue
                if pos and not (pos & set(inf["pos"])): continue
                if min_len and inf["len"] < min_len: continue
                if max_len and inf["len"] > max_len: continue
                if min_freq is not None and inf["freq"] < min_freq: continue
                if min_match and m < min_match: continue  # multi-syllable: how many ending syllables match
                items.append({"word": c, "syllables": inf["syl"], "freq": inf["freq"], "pos": inf["pos"],
                              "len": inf["len"], "matched_syllables": m, "score": sc, "conf": inf["conf"],
                              "themed": bool(tset) and c in tset})
            if tset is not None and theme_only: items = [x for x in items if x["themed"]]
            items.sort(key=key.get(sort, key["score"]))
            if line_names is not None:
                # Keep legitimate unclassified words available, but list known
                # lexical forms first instead of rewarding spelling/name artifacts.
                items.sort(key=lambda x: not x["pos"] and not self.verified_result_word(x["word"]))
            if tset is not None: items.sort(key=lambda x: not x["themed"])  # stable: on-theme words first
            res[tier + "_total"] = len(items)
            res[tier] = items[:limit]
        res["theme"] = theme
        res["themed_total"] = sum(1 for t in ("perfect", "near", "slant") for x in res[t] if x["themed"]) if tset is not None else 0
        return res

    # ---------------- songwriting: lyrics analysis & line helper ----------------
    # Keep the writer's original spelling for display, fold only for lookups.
    TOKEN = re.compile(r"(?:(?:[Uu]\.[Ss]|[Aa]\.[Ii]|[Ii]\.[DdTt])\.?(?![A-Za-zÀ-ÖØ-öø-ÿ])|(?:['’ʼ]|‘(?=[nN]['’ʼ](?![A-Za-zÀ-ÖØ-öø-ÿ])))?[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’‘ʼ]*(?:[-‐‑][A-Za-zÀ-ÖØ-öø-ÿ'’‘ʼ]+)*)")
    _PUNCT = str.maketrans("’‘ʼ‐‑", "'''--")

    _HELD = re.compile(r"([a-z])\1{2,}", re.I | re.ASCII)

    def _held_word(self, match):
        """Resolve stretched letters against real entries, preserving normal doubles."""
        raw = match.group()
        word = raw.lower()
        if not self._HELD.search(word) or self.info.get(word, {}).get("conf") == "dict":
            return raw
        prefixes, start = [""], 0
        for run in self._HELD.finditer(word):
            fixed = word[start:run.start()]
            start = run.end()
            remaining = []
            for prefix in prefixes:
                for count in (1, 2):
                    candidate = prefix + fixed + run[1] * count
                    i = bisect.bisect_left(self.sorted_words, candidate)
                    if i < len(self.sorted_words) and self.sorted_words[i].startswith(candidate):
                        remaining.append(candidate)
            if not remaining:
                return raw
            prefixes = remaining
        best, frequency = raw, -1
        for prefix in prefixes:
            candidate = prefix + word[start:]
            info = self.info.get(candidate)
            if info and info["conf"] != "g2p" and info["freq"] > frequency:
                best, frequency = candidate, info["freq"]
        return best

    def _lyric_reading(self, text):
        text = text.translate(self._PUNCT)
        if not self._HELD.search(text):
            return text
        return re.sub(r"[A-Za-zÀ-ÖØ-öø-ÿ]+", self._held_word, text)

    # Only restore a lowercase connector between these words on one line.
    # A capital N, punctuation or an unrelated pair keeps the letter name.
    _CONNECTOR = re.compile(
        r"(?<![-‐‑])\b((?i:rock)[ \t]+)n(?=[ \t]+(?i:roll)\b(?![-‐‑]))|"
        r"(?<![-‐‑])\b((?i:rhythm)[ \t]+)n(?=[ \t]+(?i:blues)\b(?![-‐‑]))|"
        r"(?<![-‐‑])\b((?i:drum)[ \t]+)n(?=[ \t]+(?i:bass)\b(?![-‐‑]))", re.ASCII)

    def performed_text(self, text):
        text = re.sub(r"(^|[^A-Za-z'])'([A-Z][A-Za-z]+(?:[ \t]+[A-Za-z]+)+)'(?![A-Za-z'])",
                      lambda m: m[1] + "‘" + m[2] + "’", text)
        return self._CONNECTOR.sub(lambda m: (m[1] or m[2] or m[3]) + "'n'", text) if "n" in text else text

    def lookup_tokens(self, text):
        # Tokenize before folding curly opening quotes into apostrophes.
        text = self.performed_text(text)
        if "‘" not in text:
            return self.TOKEN.findall(expand_numbers(self._lyric_reading(text)))
        tokens = self.TOKEN.findall(expand_numbers(text))
        return [self._lyric_reading(token) for token in tokens]

    def lyric_key(self, raw):
        token = self.abbreviation_key(CASE_FORMS.get(raw,raw.lower()))
        if token == "'n'":
            return "'n"
        if token.startswith("'") and self.info.get(token, {}).get("conf") == "dict":
            return token
        if token.endswith("in'") and self.info.get(token, {}).get("conf") in ("dict", "derived"):
            return token
        word = token.strip("'")
        return self.lookup_aliases.get(word, word)

    def selectable_readings(self, word):
        ordinary = self.info.get(word, {}).get("prons", [])
        extra = PERFORMANCE_READINGS.get(word, {}).get("choices", [])
        return ordinary + [c["phones"] for c in extra] if extra else ordinary

    def selected_phones(self, word):
        readings = self.selectable_readings(word["norm"])
        index = word.get("selected", 0)
        return readings[index].split() if word["known"] and 0 <= index < len(readings) else []

    def word_info(self, raw, choice=None):
        w = self.lyric_key(self._lyric_reading(raw))
        prons, guessed, src = self.pronunciations(w) if w else ([], True, None)
        selected = None
        base = w
        if isinstance(choice, dict):
            alternate = INFORMAL_SPELLING_CHOICES.get(w, {}).get("target") or PAD_ALTERNATES.get(w)
            norm, phones = choice.get("norm"), choice.get("phones")
            if isinstance(norm, str) and isinstance(phones, str) and norm in (w, alternate):
                record = self.info.get(norm)
                options = self.selectable_readings(norm)
                if record and record["conf"] != "g2p" and phones in options:
                    selected = options.index(phones)
                    w, prons, guessed = norm, [phones.split()], False
        ph = prons[0] if prons else []
        stress = "".join("/" if p[-1] in "12" else "u" for p in ph if strip(p) in VOWELS)
        if not ph: stress = "u" * max(1, len(re.findall(r"[aeiouy]+", w)))  # crude fallback
        # A borrowed spelling suffix can estimate length but cannot prove
        # the writer's stress pattern or connect two rhyme groups.
        known = not guessed and self.info[w]["conf"] != "g2p"
        if not known:
            stress = "?" * max(1, len(stress))
            prons = []
        return {"word": raw, "norm": w, "syllables": len(stress), "stress": stress, "known": known,
                "keys": sorted({keys(p)[0] for p in prons}), "fkeys": sorted({keys(p)[1] for p in prons}),
                **({"selected": selected, "base": base} if selected is not None else {})}

    def internal_pairs(self, words):
        """Conservative suggestions: distinct, known content words in one line."""
        picks = [
            (i, w, set(w["keys"]), set(w["fkeys"]))
            for i, w in enumerate(words)
            if w["known"] and "/" in w["stress"] and len(w["norm"]) > 1
            and w["norm"] not in STOPWORDS and self.info[w["norm"]]["conf"] != "g2p"
        ]
        found = []
        for a, (i, left, exact, family) in enumerate(picks):
            for b in range(a + 1, min(a + 15, len(picks))):
                j, right, other_exact, other_family = picks[b]
                if j - i > 14:
                    break
                if left["norm"] == right["norm"]:
                    continue
                tier = "perfect" if exact & other_exact else "near" if family & other_family else None
                if tier:
                    found.append((tier != "perfect", j - i, i, j, left["norm"], right["norm"], tier))
        unique, seen = [], set()
        for _, _, i, j, left, right, tier in sorted(found):
            pair = tuple(sorted((left, right)))
            if pair in seen:
                continue
            seen.add(pair)
            unique.append({"left": left, "right": right, "tier": tier, "start": i, "end": j})
        return unique + self._internal_phrase_pairs(words)

    def _internal_phrase_pairs(self, words):
        """Find distinct, nonoverlapping spans sharing two or three final vowel sounds and their consonants."""
        if len(words) < 3:
            return []
        readings = [self.selected_phones(w) for w in words]
        matches = {}
        recent = {}
        for end in range(len(words)):
            phones = []
            count = 0
            stressed = False
            for start in range(end, max(-1, end - 3), -1):
                if not readings[start] or count == 3:
                    break
                for phone in reversed(readings[start]):
                    sound = strip(phone)
                    phones.append(sound)
                    if sound not in VOWELS:
                        continue
                    count += 1
                    stressed |= phone[-1] in "12"
                    if count >= 2 and stressed:
                        key = tuple(reversed(phones))
                        label = " ".join(word["norm"] for word in words[start:end + 1])
                        prior = recent.get(key, [])
                        nearby = [span for span in prior if end - span[0] <= 14]
                        for left_start, left_end, left_label in nearby:
                            if left_end >= start or left_label == label:
                                continue
                            if left_start == left_end and start == end:
                                continue
                            pair = (left_end, end)
                            old = matches.get(pair)
                            if old is None or old["matched_syllables"] < count:
                                matches[pair] = {"left": left_label, "right": label, "tier": "perfect",
                                                 "start": left_start, "end": end, "left_end": left_end,
                                                 "right_start": start, "matched_syllables": count}
                        recent[key] = nearby + [(start, end, label)]
                    if count == 3:
                        break
        ordered = sorted(matches.values(), key=lambda p: (-p["matched_syllables"], p["end"] - p["start"], p["start"], p["end"]))
        seen = set()
        unique = []
        for pair in ordered:
            key = tuple(sorted((pair["left"], pair["right"])))
            if key not in seen:
                seen.add(key)
                unique.append(pair)
        return unique

    def analyze(self, text, plan=None, combinations=False, readings=None):
        """Per-line syllable counts, stress patterns and a rhyme scheme (letters restart at each blank-line stanza).

        A line that is only a section tag such as ``[Chorus]`` is kept verbatim and is not a lyric line.
        ``plan`` (AABB, ABAB, …) adds ``plan_notes`` and a ``plan`` mark on each lyric line. Letters stay.
        """
        if text is None: raise ValueError("missing text")
        if readings is not None and not isinstance(readings, dict):
            raise ValueError("invalid pronunciation choices")
        # Use the same UTF-16 length and physical line budget as the offline pad.
        if (len(text) > 60000 or text.count("\n") >= 2000
                or len(text.encode("utf-16-le", errors="surrogatepass")) > 120000):
            raise ValueError("For analysis, use up to 60,000 characters and 2,000 lines. Your pad text is unchanged.")
        if plan in ("", "free"): plan = None
        if plan is not None:
            if not isinstance(plan, str) or not PLAN_RE.fullmatch(plan.upper()): raise ValueError("invalid plan")
            plan = plan.upper()
        lines, scheme_parts, stanza = [], [], []
        endings, ending_stanzas = [], []
        groups = []  # (letter, perfect keys, family keys, end word) for the current stanza
        def letter(i):
            label = ""
            while True:
                i, digit = divmod(i, 26)
                label = chr(65 + digit) + label
                if not i: return label
                i -= 1

        def format_scheme(labels):
            return ("·" if any(len(label) > 1 for label in labels) else "").join(labels)

        def family(key):
            return " ".join(p if p in VOWELS else FAM.get(p, p) for p in key.split())

        for raw in text.split("\n"):
            sec = SECTION_RE.match(raw)
            if sec:
                lines.append({"text": raw, "words": [], "syllables": 0, "end": None, "letter": None, "match": None,
                              "section": sec.group(1).strip()})
                continue
            expanded = expand_numbers(raw)
            toks = self.TOKEN.findall(expanded)
            if not toks:
                lines.append({"text": raw, "words": [], "syllables": 0, "end": None, "letter": None, "match": None})
                if stanza: scheme_parts.append(format_scheme(stanza)); stanza = []; groups = []
                if endings: ending_stanzas.append(endings); endings = []
                continue
            performed = self.performed_text(expanded)
            spoken = toks if performed == expanded else self.TOKEN.findall(performed)
            choices = (readings or {}).get(str(len(lines)), (readings or {}).get(len(lines), {}))
            if not isinstance(choices, dict): choices = {}
            ws = [self.word_info(t, choices.get(str(i), choices.get(i))) for i, t in enumerate(spoken)]
            if spoken is not toks:
                for word, original in zip(ws, toks):
                    word["word"] = original
            end = ws[-1]; pk, fk = set(end["keys"]), set(end["fkeys"])
            if combinations and end["known"]:
                # Filter each alternative, not just the first reading's stress.
                # A reduced function-word reading cannot supply a rhyme anchor.
                candidates = self.info[end["norm"]]["prons"] if "selected" not in end else [" ".join(self.selected_phones(end))]
                anchored = [keys(p.split()) for p in candidates
                            if any(phone.endswith(("1", "2")) for phone in p.split())]
                if anchored:
                    endings.append((len(lines)+1, end["norm"],
                                    {k[0] for k in anchored}, {k[1] for k in anchored}))
            let = match = None
            for g in groups:
                if end["norm"] == g[3] and ((not g[4] and "selected" not in end) or not pk or pk & g[1]):
                    let, match = g[0], "repeat"; break
                if pk & g[1]: let, match = g[0], "perfect"; break
            if let is None:
                for g in groups:
                    if fk & g[2]: let, match = g[0], "near"; break
            if let is None:
                let = letter(len(groups)); groups.append([let, pk, fk, end["norm"], "selected" in end])
            elif match != "repeat" or "selected" in end:
                g[4] |= "selected" in end
                # A single occurrence of "read" cannot link both seed and red.
                # Keep only families consistent with every line and prior match.
                shared = {family(k) for k in pk & g[1]} if match != "near" else fk & g[2]
                exact = {k for k in g[1] | pk if family(k) in shared}
                g[1], g[2] = exact, shared
            stanza.append(let)
            lines.append({"text": raw, "words": [{k: v for k, v in x.items() if k not in ("keys", "fkeys")} for x in ws],
                          "syllables": sum(x["syllables"] for x in ws), "stress": " ".join(x["stress"] for x in ws),
                          "end": end["norm"], "letter": let, "match": match, "internal": self.internal_pairs(ws)})
        if stanza: scheme_parts.append(format_scheme(stanza))
        if endings: ending_stanzas.append(endings)
        metrics = self.rhyme_metrics(_without_sections(text), lines=lines if readings is not None else None)
        out = {"lines": lines, "scheme": " ".join(scheme_parts), **metrics,
               "total_lines": sum(1 for l in lines if l["words"]), "total_syllables": sum(l["syllables"] for l in lines)}
        if combinations:
            out["rhyme_combinations"] = rhyme_combinations(ending_stanzas)
        if plan:
            notes, marks = plan_marks(lines, plan)
            out["plan"] = plan
            out["plan_notes"] = notes
            for i, mark in marks.items(): lines[i]["plan"] = mark
        return out

    def line_help(self, prev, line="", theme=None, limit=40, theme_only=False, include_names=False, classified_only=False):
        """Suggest end words that rhyme with the previous line and complete `line` to the same syllable count."""
        a = self.analyze((prev or "").strip() + "\n" + (line or "").strip())
        p, l = a["lines"][0], a["lines"][1]
        if not p["words"]: raise ValueError("previous line has no words")
        if theme and theme != "related" and theme not in self.themes: raise ValueError("unknown theme")
        needed = p["syllables"] - l["syllables"]
        tiers = ("perfect", "near", "slant")
        base = dict(theme=theme, limit=limit, sort="score", theme_only=theme_only, line_names=include_names, line_classified=classified_only)
        def verified(r):
            return {t: [x for x in r[t] if x["conf"] in ("dict", "derived")
                        and re.search(r"[aeiouy]", x["word"])] for t in tiers}
        fit = needed >= 1 and p["words"][-1]["known"]
        if not p["words"][-1]["known"]:
            suggestions = {t: [] for t in tiers}
        else:
            suggestions = verified(self.rhymes(p["end"], syllables=[needed] if fit else None, min_freq=2, **base))
            if fit and not (suggestions["perfect"] or suggestions["near"]):
                suggestions = verified(self.rhymes(p["end"], min_freq=2, **base))
                fit = False
        return {"prev": p, "line": l, "target_syllables": p["syllables"], "needed": needed if needed >= 1 else None,
                "fits_count": fit, "end_word": p["end"], "theme": theme, "echo": self.echo(p),
                "suggestions": suggestions}

# ---------------- shared phonetic helpers: phrase phones, rhyme-tail tiers, multi-syllable vowel matching ----------------
STOPWORDS = set("""a an the and or but if so though although because while since until unless whether as than then that this these
those there here where when what which who whom whose why how it its i me my mine you your yours he him his she her hers we us our
ours they them their theirs one ones be am is are was were been being do does did done doing have has had having can could would
should will shall may might must go goes going gone went get gets got getting just like also very much more most some any all such
only even still well yet both each either neither every about above across after against along among around before behind beside
between beyond during into onto over through under within without upon not no nor too something nothing anything everything someone
anyone everyone thing things stuff way lot many few own same other another okay oh yeah wow ok say says said make makes made know
in on at to for from of with by near off out up down per via mph pm am km two three four five six seven eight nine ten wo ca""".split())
# monosyllabic grammar words lose their stress inside a phrase ("let it GO", "HOLD me"); particles keep it at the end ("give it UP")
FUNC = set("""a an the and or but nor of to in on at for from with by as is it its i me my you your he him his she her we us our they
them their be am are was were if so that this than then do does did not no can will would could should has have had i'm i'll i'd
it's don't can't won't ain't you're we're they're im""".split())
PARTICLES = set("up down out in on off away back over around through along apart aside by".split())
FILLER = set("though tho so too oh ooh yeah yea uh huh it that this then and but or the a an to of just anyway somehow indeed".split())
DETS = {"the", "a", "an", "my", "your", "his", "her", "our", "their", "this", "every", "each"}
SECTION_RE = re.compile(r"^\s*\[([^\[\]]{1,40})\]\s*$")
PLAN_RE = re.compile(r"^[A-H]{2,8}$")

def _without_sections(text):
    return "\n".join("" if SECTION_RE.match(raw) else raw for raw in (text or "").split("\n"))

# Endings the model uses only to land a rhyme. Kept in sync with static/api-shim.js and worker/src/filter.js.
# Zipf below this, after an adjective, is a rare landing (tow 3.72, woe 3.31, bestow 2.98). glow is 3.91.
RARE_END = 3.8
BAD_END_RE = [
    re.compile(r"\b(?:through|in|on|over|under|about|as)\s+the\s+(?:woe|tow|slow|show|grow|flow)\b"),
    re.compile(r"\ball\s+about\s+the\s+[a-z]+\b"),
    re.compile(r"\blet\s+it\s+(?!go\b)[a-z]+\b"),
    re.compile(r"\bto\s+bestow\b"),
    re.compile(r"\b(?:forest|street|streets|footstep|footsteps)\s+(?:flow|tow|woe|grow)\b"),
    re.compile(r"\bthe\s+(?:tow|woe)\b"),
]
_TOK_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")

def _ending_slot(toks, is_adj):
    """det: "a tow". det-adj: "the frozen tow". adj: "frozen tow" / "white below"."""
    if len(toks) < 2: return None
    if toks[-2] in DETS: return "det"
    if not is_adj(toks[-2]): return None
    i = len(toks) - 2
    while i >= 0 and is_adj(toks[i]) and toks[i] not in DETS: i -= 1
    if i >= 0 and toks[i] in DETS: return "det-adj"
    return "adj"

_ADLIB = {"oh", "ooh", "yeah", "yea", "uh", "huh"}
_DANGLING = {"and", "but", "or", "the", "a", "an", "to", "of"}


def meaningless_padding(text, source=""):
    """Reject obvious generated padding, not meaningful dictionary words.

    Preserve an explicitly supplied ad-lib or repeated-filler style.
    A meaningful sentence such as 'I love you too' is not padding.
    """
    tokens = _TOK_RE.findall((text or "").lower())
    original = _TOK_RE.findall((source or "").lower())
    if not tokens: return False
    def filler_only(items):
        return bool(items) and all(t in FILLER for t in items)
    def padded_tail(items):
        return len(items) >= 2 and ((items[-1] == items[-2] and items[-1] in FILLER)
                                     or all(t in _ADLIB for t in items[-2:]))
    if filler_only(tokens) and not filler_only(original): return True
    if tokens[-1] in _DANGLING and (not original or original[-1] != tokens[-1]): return True
    return padded_tail(tokens) and not (filler_only(original) or padded_tail(original))


def bad_ending(text, info=None, allow=()):
    """True when a line exists only to land a rhyme.

    A determiner opens a noun slot ("the slow", "a bestow"). An adjective in that slot
    also rejects a rare noun ("the frozen tow") and an easy landing ("the distant show").
    A common adverb still fits ("in the cold below", "white below"). `allow` is the set of
    words already in the source line: a rare noun the writer used is not a forced landing.
    Wrong part of speech in the noun slot is rejected even then.
    """
    toks = _TOK_RE.findall((text or "").lower())
    s = " ".join(toks)
    if any(r.search(s) for r in BAD_END_RE): return True
    slot = _ending_slot(toks, lambda w: "adj" in (info or {}).get(w, {}).get("pos", []))
    if not slot: return False
    end = toks[-1]
    if end in WEAK_END and slot in ("adj", "det-adj"): return True
    inf = (info or {}).get(end)
    if not inf or not inf.get("pos"): return False
    noun = "n" in inf["pos"]
    rare = inf["freq"] < RARE_END
    # A verb or adverb in the noun slot is wrong even when the source line used the word.
    if not noun and (slot == "det" or (rare and slot in ("adj", "det-adj"))): return True
    # A rare noun after an adjective is only there for the rhyme, unless the source already said it.
    if noun and rare and slot in ("adj", "det-adj") and end not in allow: return True
    return False

def suno_export(text):
    """Lossless Suno copy: section tags and line breaks are the lyric text, unchanged."""
    if not isinstance(text, str): raise ValueError("missing text")
    if len(text) > 10000: raise ValueError("text too long")
    return text

def rhyme_combinations(stanzas):
    """Group distinct, known line endings by actual shared sound, not spelling.

    Alternatives are separate possible groups. A shared exact sound is shown
    once; broader family groups are useful only when not entirely exact.
    Grouped membership avoids quadratic pair lists for long songs.
    """
    output = []
    for stanza in stanzas:
        for tier, column in (("perfect", 2), ("family", 3)):
            by_key = {}
            for member in stanza:
                for key in sorted(member[column]):
                    by_key.setdefault(key, []).append(member)
            groups = []
            for key, members in by_key.items():
                if len({m[1] for m in members}) < 2:
                    continue
                if tier == "family" and set.intersection(*(m[2] for m in members)):
                    continue  # already represented by an exact group
                groups.append({"tier": tier, "sound": key,
                               "lines": [{"line": m[0], "word": m[1]} for m in members]})
            output.extend(sorted(groups, key=lambda g: (g["lines"][0]["line"], g["sound"])))
    return output


def plan_marks(lines, plan):
    """Compare sounded scheme letters with a target pattern. Returns (notes, {line_index: hit|miss|need})."""
    notes, marks = [], {}
    stanzas, cur = [], []
    for i, l in enumerate(lines):
        if l.get("section"): continue
        if not l["words"]:
            if cur: stanzas.append(cur); cur = []
            continue
        cur.append(i)
    if cur: stanzas.append(cur)
    def excerpt(i):
        word = lines[i]["end"]
        return word if len(word) <= 80 else "…" + word[-79:]

    for st in stanzas:
        slots, first_by_sound = {}, {}
        for n, i in enumerate(st):
            slot = plan[n % len(plan)]
            group = slots.setdefault(slot, [])
            group.append(i)
            anchor = group[0]
            letter = lines[i]["letter"]
            if i == anchor:
                marks[i] = "anchor"
            elif letter == lines[anchor]["letter"]:
                marks[i] = "hit"
            else:
                marks[i] = "miss"
                notes.append('Line %d "%s" should rhyme with line %d "%s".' %
                             (i + 1, excerpt(i), anchor + 1, excerpt(anchor)))
            # Keep the earliest conflict in stanza order. At most eight slots.
            first = first_by_sound.setdefault(letter, {})
            for other, j in first.items():
                if other != slot:
                    marks[i] = "miss"
                    notes.append('Line %d "%s" rhymes with line %d "%s", but %s wants a different sound.' %
                                 (i + 1, excerpt(i), j + 1, excerpt(j), plan))
                    break
            first.setdefault(slot, i)
        for slot, idxs in slots.items():
            if plan.count(slot) >= 2 and len(idxs) == 1 and marks.get(idxs[0]) == "anchor":
                i = idxs[0]
                marks[i] = "need"
                notes.append('"%s" still needs a rhyme.' % excerpt(i))
    return notes, marks
# Easy landings the model glues on ("silent slow", "steady go", "distant show").
WEAK_END = {"go", "show", "slow", "low", "woe", "so", "though", "tho"}
PREP = set("in on through from by at to of with for over under into across around upon within without along".split())
TIER_Q = {"perfect": 1.0, "near": 0.85, "slant": 0.7}
ASSONANT_Q = 0.5
REDUCED = {"AH", "IH", "UH"}

def _stem_clash(w, c):
    return (len(w) >= 4 and c.startswith(w[:4])) or w.startswith(c) or (len(c) >= 4 and w.startswith(c[:4]))

def phrase_phones(toks, info, guess=None, lyric_key=None):
    """phones of a word sequence (first pronunciation of each word), grammar words destressed. None if a word is unknown
    and no `guess` function is given (guess(w) -> phone list or None)."""
    out = []
    for k, t in enumerate(toks):
        t = lyric_key(t) if lyric_key else t.lower().strip("'")
        if not t: continue
        if t in info: ph = info[t]["prons"][0].split()
        elif guess: ph = guess(t)
        else: ph = None
        if not ph: return None
        if t in FUNC and not (k == len(toks) - 1 and t in PARTICLES): ph = [p[:-1] + "0" if p[-1] in "12" else p for p in ph]
        out.extend(ph)
    return out

def _nv(p):
    s = strip(p)
    return "@" if s in REDUCED and p[-1:] == "0" else "AA" if s == "AO" else s  # schwa-like vowels merge; cot-caught merger

def vowel_match(a, b):
    """number of trailing vowels the two phone sequences share (multi-syllable / compound rhyme length)"""
    va = [_nv(p) for p in a if strip(p) in VOWELS]; vb = [_nv(p) for p in b if strip(p) in VOWELS]
    n = 0
    while n < len(va) and n < len(vb) and va[-1 - n] == vb[-1 - n]: n += 1
    return n

def tail_tier(qph, cph):
    """rhyme tier of candidate phones vs query phones, comparing rhyme tails (from the last stressed vowel):
    perfect / near / slant / assonant, or None when the stressed vowels differ."""
    qt, ct = rhyme_tail(qph), rhyme_tail(cph)
    if not qt or not ct or strip(qt[0]) not in VOWELS or strip(qt[0]) != strip(ct[0]): return None
    qv = [p for p in qt if strip(p) in VOWELS]; cv = [p for p in ct if strip(p) in VOWELS]
    if len(qv) != len(cv): return "assonant"
    qn, cn = [_nv(p) for p in qt], [_nv(p) for p in ct]
    if qn == cn: return "perfect"
    fam = lambda xs: [x if x in VOWELS or x == "@" else FAM.get(x, x) for x in xs]
    if fam(qn) == fam(cn): return "near"
    if [_nv(p) for p in qv] != [_nv(p) for p in cv]: return "assonant"
    return "slant" if cons_sim(segments(qt), segments(ct)) >= SLANT_MIN else "assonant"

# ---------------- related rhymes (association vectors, see build_assoc.py) ----------------
class Assoc:
    """Lazy, thread-safe reader for the immutable association shards."""
    def __init__(self, path=os.path.join(D, "assoc")):
        self.path = path
        self._v = None
        self._g, self._q, self._p, self._gm = {}, {}, {}, {}
        self._lock = threading.RLock()

    def available(self):
        return os.path.exists(os.path.join(self.path, "vocab.json"))

    def vocab(self):
        if self._v is None:
            with self._lock:
                if self._v is None:
                    with open(os.path.join(self.path, "vocab.json"), encoding="utf-8") as source:
                        v = json.load(source)
                    words = v["words"]
                    index = {w: i for i, w in enumerate(words)}
                    lyric = {words[i] for i in v.get("lyric", [])}
                    self.words, self.index, self.lyric = words, index, lyric
                    self.dim, self.k_gen, self.per = v["dim"], v["k_gen"], v["q_per_shard"]
                    # Publish the readiness sentinel last, after all dependent
                    # fields have been built. Concurrent warm readers are safe.
                    self._v = v
        return self._v

    def query(self, w):
        """(vector, norm, [general neighbour words]) or None."""
        self.vocab()
        i = self.index.get(w)
        if i is None: return None
        sh, off = divmod(i, self.per)
        b = self._q.get(sh)
        if b is None:
            with self._lock:
                b = self._q.get(sh)
                if b is None:
                    with open(os.path.join(self.path, f"q-{sh:02d}.bin"), "rb") as source:
                        b = source.read()
                    self._q[sh] = b
        rec = self.dim + 2 * self.k_gen
        o = off * rec
        vec = struct.unpack_from(f"<{self.dim}b", b, o)
        gen = struct.unpack_from(f"<{self.k_gen}H", b, o + self.dim)
        return vec, math.sqrt(sum(x * x for x in vec)), [self.words[g] for g in gen if g != 65535]

    def group(self, v):
        """[(word, vector, norm)] for vowel group v."""
        out = self._g.get(v)
        if out is None:
            with self._lock:
                out = self._g.get(v)
                if out is None:
                    self.vocab()
                    n = self._v["groups"].get(v, 0)
                    out = []
                    if n:
                        with open(os.path.join(self.path, f"g-{v}.bin"), "rb") as source:
                            b = source.read()
                        ids = struct.unpack_from(f"<{n}H", b, 0)
                        for k, i in enumerate(ids):
                            vec = struct.unpack_from(f"<{self.dim}b", b, 2 * n + k * self.dim)
                            out.append((self.words[i], vec, math.sqrt(sum(x * x for x in vec))))
                    self._g[v] = out
        return out

    def lookup(self, v, w):
        """(vector, norm) of word w inside vowel group v, or None."""
        lookup = self._gm.get(v)
        if lookup is None:
            with self._lock:
                lookup = self._gm.get(v)
                if lookup is None:
                    lookup = {c: (vec, n) for c, vec, n in self.group(v)}
                    self._gm[v] = lookup
        return lookup.get(w)

    def phrases(self, v):
        """[(text, phones, source, vector, norm)] for vowel group v."""
        out = self._p.get(v)
        if out is None:
            with self._lock:
                out = self._p.get(v)
                if out is None:
                    self.vocab()
                    n = self._v["phrase_groups"].get(v, 0)
                    out = []
                    if n:
                        with open(os.path.join(self.path, f"p-{v}.json"), encoding="utf-8") as source:
                            meta = json.load(source)
                        with open(os.path.join(self.path, f"p-{v}.bin"), "rb") as source:
                            b = source.read()
                        for k, (t, ph, src) in enumerate(meta):
                            vec = struct.unpack_from(f"<{self.dim}b", b, k * self.dim)
                            out.append((t, ph.split(), src, vec, math.sqrt(sum(x * x for x in vec))))
                    self._p[v] = out
        return out

def coda_sim(a, b):
    """0..1 similarity of two consonant codas (lists of phones): greedy best matches, identical 1 / family .6 / manner .4"""
    if not a and not b: return 1.0
    if not a or not b: return 0.3
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    pool = list(long_); tot = 0.0
    for x in short:
        best, bi = 0.0, -1
        for k, y in enumerate(pool):
            s = 1.0 if x == y else 0.6 if FAM.get(x) == FAM.get(y) else 0.4 if MANNER.get(x) == MANNER.get(y) else 0.0
            if s > best: best, bi = s, k
        if bi >= 0: pool.pop(bi)
        tot += best
    return tot / len(long_)

def _coda(ph):
    t = [strip(p) for p in rhyme_tail(ph)]
    return t[1:] if len(t) > 0 and t[0] in VOWELS and not any(x in VOWELS for x in t[1:]) else None

def _cos(a, na, b, nb):
    return sum(map(operator.mul, a, b)) / (na * nb) if na and nb else 0.0

A_MIN, A_MIN_RHYME, P_MIN = 0.12, 0.05, 0.2         # association floors for words / phrases (cosine in the reduced space)
SRC_W = {"ai": 1.0, "wikt": 0.9, "cn": 0.5, "combo": 0.8}
LYRIC_BOOST = 1.35
# pure grammar words never make useful related rhymes (but verbs like go / know / say do)
REL_STOP = FUNC | set("""these those there here where when what which who whom whose why how mine yours hers ours theirs one ones been
being doing having shall may might must also very much more most some any all such only even still both each either neither every
about after against among during into onto over through under nor too something nothing anything everything someone anyone everyone okay oh yeah wow ok per via mph pm km wo ca
though although because while since until unless whether thereof whereof hereof ceo cfo cto joe mike bordeaux
thus hence therefore however nevertheless nonetheless cannot furthermore moreover whereas whilst""".split())
GROUP_ORDER = ("perfect", "multi", "slant")

def _svowels_ph(prons):
    out = []
    for p in prons:
        v = [strip(x) for x in rhyme_tail(p) if strip(x) in VOWELS]
        if v and v[0] not in out: out.append(v[0])
    return out

def association_phrase_reading(text, phones, info, aliases=None):
    """An association vector is not pronunciation evidence.

    Preserve attested compound spellings or verified components; never use
    a phonetic guess for a missing component. Verify the entire sequence.
    """
    if text in WITHHELD_EXPRESSIONS:
        return None
    tokens = []
    aliases = aliases or {}
    for written in text.split():
        token = aliases.get(written, written)
        if info.get(token, {}).get("conf") in ("dict", "derived"):
            tokens.append(token)
        elif "-" in token and all(info.get(part, {}).get("conf") in ("dict", "derived")
                                  for part in token.split("-")):
            tokens.extend(token.split("-"))
        else:
            return None
    if len(tokens) < 2 and " " not in text and "-" not in text:
        return None
    plain = [strip(p) for p in phones]
    offsets = {0}
    for token in tokens:
        offsets = {offset + len(reading.split()) for offset in offsets
                   for reading in info[token]["prons"]
                   if plain[offset:offset+len(reading.split())] == [strip(p) for p in reading.split()]}
        if not offsets:
            return None
    return phones if len(plain) in offsets else None


def _related(self, word, limit=300, min_freq=None, phrases=80):
    w = self.normalize(word)
    if not WORD_RE.match(w): raise ValueError("invalid word")
    A = self.assoc
    q = A.query(w) if A.available() else None
    res = {"word": w, "in_vocab": q is not None, "associations": [], "related": [], "phrases": [], "related_total": 0, "phrase_total": 0,
           "groups": {g: 0 for g in GROUP_ORDER}}
    if q is None: return res
    qv, qn_, gen = q
    res["associations"] = [c for c in dict.fromkeys(gen)
                           if c != w and not _stem_clash(w, c) and c not in REL_STOP and c in self.info
                           and (min_freq is None or self.info[c]["freq"] >= min_freq)]
    if self.info.get(w, {}).get("conf") not in ("dict", "derived"):
        return res  # semantics alone cannot establish a phonetic match
    cd = self._candidates(w)
    tier_of = {}
    for t in ("slant", "near", "perfect"):
        for c, m, _ in cd[t]: tier_of[c] = (t, m)
    qph = cd["prons"][0] if cd["prons"] else []
    qtail_v = sum(1 for p in rhyme_tail(qph) if strip(p) in VOWELS) if qph else 1
    qcoda = _coda(qph) if qph else None
    items, seen = [], {w}
    query_anchors = set(_svowels_ph(cd["prons"]))
    for v in _svowels_ph(cd["prons"]):
        for c, vec, n in A.group(v):
            if c in seen or _stem_clash(w, c) or c in REL_STOP or c not in self.info: continue
            seen.add(c); inf = self.info[c]
            if inf["conf"] not in ("dict", "derived"): continue
            if not inf["pos"] and c not in A.lyric: continue  # mostly names / foreign words
            if min_freq is not None and inf["freq"] < min_freq: continue
            a = _cos(qv, qn_, vec, n)
            t, m = tier_of.get(c, ("assonant", 0))
            # The packaged association groups predate some reviewed readings.
            # Group membership alone is not current evidence of assonance.
            if t == "assonant" and not query_anchors.intersection(
                    _svowels_ph([p.split() for p in inf["prons"]])):
                continue
            if a < (A_MIN_RHYME if t in ("perfect", "near") else A_MIN): continue
            vm = max(vowel_match(qph, p.split()) for p in self.info[c]["prons"][:2]) if qph else 0
            ml = max(m, vm)
            qual = TIER_Q.get(t, ASSONANT_Q)
            if t == "assonant":
                if qtail_v >= 2 and vm >= qtail_v: qual = 0.65  # whole vowel run matches: frozen ~ golden
                ctail = min(sum(1 for x in rhyme_tail(p.split()) if strip(x) in VOWELS) for p in inf["prons"][:2])
                for _ in range(max(0, ctail - qtail_v)): qual *= 0.7  # trailing extra syllables weaken assonance: snow ~ cold > overcast
                if qcoda is not None:  # one-syllable rhyme part: how close are the final consonants? heart ~ dark > shock > cause
                    cc = [x for x in (_coda(p.split()) for p in inf["prons"][:2]) if x is not None]
                    if cc: qual *= 0.2 + 0.8 * max(coda_sim(qcoda, x) for x in cc)
            if ml >= 2: qual *= 1.0 + 0.15 * (ml - 1)
            if c in A.lyric: qual *= LYRIC_BOOST
            elif inf["freq"] < 3.5: qual *= 0.8
            sc = a * qual
            if sc < 0.07: continue
            if (qtail_v >= 2 and ml >= 2) or (qtail_v == 1 and t in ("perfect", "near") and inf["syl"] >= 2): g = "multi"
            elif t in ("perfect", "near"): g = "perfect"
            else: g = "slant"
            items.append({"word": c, "assoc": round(a, 3), "tier": t, "group": g, "matched": ml, "score": round(sc, 4), "_s": sc,
                          "syllables": inf["syl"], "freq": inf["freq"], "pos": inf["pos"], "conf": inf["conf"]})
    items.sort(key=lambda x: (-x["_s"], x["word"]))
    # phrases: phrase bank entries whose rhyme part rhymes with the word, ranked by association x rhyme x source
    out, pseen = [], set()
    for v in _svowels_ph(cd["prons"]):
        for text, ph, src, vec, n in A.phrases(v):
            if text in pseen or src == "cn": continue  # ConceptNet phrases were mostly junk ("cardiac part")
            if association_phrase_reading(text, ph, self.info, self.lookup_aliases) is None: continue
            if src == "ai" and meaningless_padding(text, w): continue
            toks = text.split()
            parts = text.replace("-", " ").split()
            if any(x == w or _stem_clash(w, x) for x in parts): continue  # "quick-fire" repeats, doesn't rhyme
            if any(len(x) == 1 and x not in ("a", "i") for x in parts): continue  # "e-thumb"
            t = tail_tier(qph, ph) if qph else None
            if t is None: continue
            vm = vowel_match(qph, ph)
            if t == "assonant" and vm < 2: continue
            a = _cos(qv, qn_, vec, n)
            if a < P_MIN: continue
            sc = a * TIER_Q.get(t, ASSONANT_Q) * SRC_W.get(src, 0.7) * (1.0 + 0.15 * max(0, vm - qtail_v))
            if src == "wikt" and len(parts) == 2: sc *= 0.6  # two-word dictionary compounds ("side part") are rarely lyrical
            pseen.add(text)
            out.append({"text": text, "end": toks[-1], "tier": t, "source": src, "score": round(sc, 4), "_s": sc})
    out.sort(key=lambda x: (-x["_s"], x["text"]))
    per_end, kept = {}, []
    for x in out:  # variety: at most 4 phrases per ending word
        if per_end.get(x["end"], 0) < 4: kept.append(x); per_end[x["end"]] = per_end.get(x["end"], 0) + 1
    out = kept
    for x in items + out: x.pop("_s", None)
    res["related_total"] = len(items); res["related"] = items[:limit]
    res["phrase_total"] = len(out); res["phrases"] = out[:phrases]
    for x in items: res["groups"][x["group"]] += 1
    return res

def _related_set(self, w):
    r = _related(self, w, limit=100000, phrases=0)
    s = {x["word"] for x in r["related"]}
    # Reuse the same filtered association list as semantic-only search.
    s.update(r["associations"])
    return s

def _related_cached(self, word, *a, **kw):
    key = (word, a, tuple(sorted(kw.items())))
    with self._related_lock:
        hit = self._related_cache.get(key)
    if hit is None:
        computed = _related(self, word, *a, **kw)
        # Expensive ranking stays outside the lock; check/eviction/insertion
        # is atomic, and separate engine instances cannot share stale results.
        with self._related_lock:
            hit = self._related_cache.get(key)
            if hit is None:
                if len(self._related_cache) >= 256:
                    self._related_cache.pop(next(iter(self._related_cache)))
                self._related_cache[key] = hit = computed
    return copy.deepcopy(hit)
Engine.related = _related_cached
Engine.related_set = _related_set

# ---------------- verify AI brainstorm items against the rhyme engine ----------------
def _verify(self, word, items):
    w = self.normalize(word)
    if not WORD_RE.match(w): raise ValueError("invalid word")
    if not isinstance(items, list) or len(items) > 200 or not all(isinstance(x, str) and 0 < len(x) <= 60 for x in items): raise ValueError("invalid items")
    reading = self.word_info(w)
    if not reading["known"]: return {"word": w, "items": []}
    cd = self._candidates(reading["norm"]); qph = cd["prons"][0] if cd["prons"] else []
    tier_of = {}
    for t in ("slant", "near", "perfect"):
        for c, m, _ in cd[t]: tier_of[c] = t
    qtail_v = sum(1 for p in rhyme_tail(qph) if strip(p) in VOWELS) if qph else 1
    out, seen, pre, ends = [], set(), {}, {}
    for raw in items:
        # Tokenize before lowercasing, so generated US never becomes the pronoun us.
        clean_raw = raw.translate(self._PUNCT)
        if any(token in CASE_FORMS for token in self.TOKEN.findall(clean_raw)):
            units = [CASE_FORMS.get(token, token.lower()) for token in self.TOKEN.findall(clean_raw)]
            toks = " ".join(units).replace("-", " ").split()
            text = " ".join(DOCUMENTED_WORDS.get(token, {}).get("display", token) for token in units)
        else:
            text = re.sub(r"\s+", " ", re.sub(r"[^a-z' \-]", " ", clean_raw.lower())).strip()
            toks = text.replace("-", " ").split()
        if not toks or text in seen or toks[-1] in (w, reading["norm"]) or bad_ending(text, self.info, {w}) or meaningless_padding(text, w): continue
        seen.add(text)
        # only real, common words: AI brainstorms invent spellings ("nyte", "vart") and dredge up names ("moe")
        last = self.info.get(toks[-1])
        if not last or not last["pos"] or (last["freq"] < 2.8 and not DOCUMENTED_WORDS.get(toks[-1],{}).get("display")) or len(toks[-1]) < 2 or (len(toks) == 1 and toks[-1] in REL_STOP) or toks[-1] in FILLER: continue
        if any(x not in self.info or self.info[x]["conf"] == "g2p" or (self.info[x]["freq"] < 2.5 and not DOCUMENTED_WORDS.get(x,{}).get("display")) for x in toks): continue
        # "in the slow" / "through the woe": function words plus a non-noun or a thin rhyme.
        # "let it go" stays (it has a verb). "in the glow" stays (glow is a common noun).
        if len(toks) > 1 and all(x in FUNC or x in PREP or x in DETS or x in REL_STOP for x in toks[:-1]):
            if "n" not in last["pos"] or toks[-1] in WEAK_END or last["freq"] < 3.6: continue
        if len(toks) > 1:
            k2 = " ".join(toks[:2]); pre[k2] = pre.get(k2, 0) + 1; ends[toks[-1]] = ends.get(toks[-1], 0) + 1
            if pre[k2] > 2 or ends[toks[-1]] > 2: continue  # "gonna be the light / might / sight / right ..."
        if len(toks) == 1 and toks[0] in tier_of: t = tier_of[toks[0]]
        else:
            ph = phrase_phones(toks, self.info)
            t = tail_tier(qph, ph) if ph and qph else None
        if t is None: continue
        ph = phrase_phones(toks, self.info) or []
        vm = vowel_match(qph, ph) if qph else 0
        if t == "assonant" and vm < 2 and len(toks) > 1: continue
        syl = sum(1 for p in ph if strip(p) in VOWELS)
        if len(toks) > 1: g = "phrase"
        elif (qtail_v >= 2 and vm >= 2) or (qtail_v == 1 and t in ("perfect", "near") and syl >= 2): g = "multi"
        elif t in ("perfect", "near"): g = "perfect"
        else: g = "slant"
        out.append({"text": text, "tier": t, "group": g, "matched": vm, "syllables": syl})
    return {"word": w, "items": out}

Engine.verify = _verify

# ---------------- AI line post-check: score candidate lines like a songwriter would ----------------
RANK_ORDER = {"perfect": 0, "near": 1, "slant": 2, "assonant": 3, "none": 4, "repeat": 5}
TIER_BASE = {"perfect": 55, "near": 47, "slant": 38, "assonant": 26, "none": 0, "repeat": 4}
CLICHES = ["deep inside", "end of time", "set me free", "heart of stone", "fire in my soul", "like the rain", "shining star",
           "never let you go", "break my heart", "burning bright", "dark of night", "dreams come true", "all night long",
           "by my side", "touch the sky", "light the way", "heart and soul", "shattered dreams", "lost in your eyes",
           "whispers in the wind", "dance in the rain", "stars above", "fly so high", "cold as ice", "white as snow",
           "winter wonderland", "feel so alive", "forever and always", "rise above", "spread my wings", "against the odds",
           "tear me apart", "take my breath away", "heart beats", "in the moonlight", "come what may"]

def _stressed_vowels(self, w):
    if not self.word_info(w)["known"]: return set()
    prons, _, _ = self.pronunciations(w)
    out = set()
    for p in prons:
        v = [strip(x) for x in rhyme_tail(p) if strip(x) in VOWELS]
        if v: out.add(v[0])
    return out

def _line_phones(self, toks):
    suffix = []
    for token in reversed(toks[-4:]):
        if not self.word_info(token)["known"]: break
        suffix.insert(0, token)
    return phrase_phones(suffix, self.info, None, self.lyric_key) or []

def _internal(self, toks):
    """internal rhyme pairs among the line's content words (same rhyme key, different words)"""
    ks = {}
    for t in toks:
        t = t.lower().strip("'")
        if t in STOPWORDS or len(t) < 2: continue
        wi = self.word_info(t)
        for k in wi["keys"][:1]: ks.setdefault(k.replace("AO", "AA"), set()).add(t)
    return sum(len(v) - 1 for v in ks.values() if len(v) > 1)

def _rank_lines(self, line, lines, keep=8, sense=None):
    if not isinstance(line, str) or not line.strip(): raise ValueError("missing line")
    if sense is not None and not (isinstance(sense, list) and len(sense) == len(lines) and all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 10 for x in sense)):
        raise ValueError("invalid sense")
    if not isinstance(lines, list) or len(lines) > 40 or not all(isinstance(x, str) and len(x) <= 200 for x in lines): raise ValueError("invalid lines")
    if len(line) > 200: raise ValueError("line too long")
    src = self.analyze(line.strip())["lines"][0]
    if not src["words"]: raise ValueError("line has no words")
    end = src["end"]; ew = self.word_info(end)
    tiers = {}
    if ew["known"] and WORD_RE.match(end):
        cd = self._candidates(end)
        for t in ("slant", "near", "perfect"):
            for c, _, _ in cd[t]: tiers[c] = t
    sv = _stressed_vowels(self, end)
    stoks = self.lookup_tokens(line); sph = _line_phones(self, stoks)
    qa = self.assoc.query(end) if ew["known"] and self.assoc.available() and WORD_RE.match(end) else None
    evs = _svowels_ph(self.pronunciations(end)[0]) if qa else []
    tail_v = sum(1 for p in rhyme_tail(self.pronunciations(end)[0][0]) if strip(p) in VOWELS) if ew["known"] else 1
    allow = set(_TOK_RE.findall(line.lower()))
    out = []
    for i, text in enumerate(lines):
        a = self.analyze(text.strip())["lines"][0] if text.strip() else {"words": []}
        if not a["words"]:
            out.append({"text": text, "end": None, "tier": "none", "syllables": 0, "syllable_diff": src["syllables"], "multi": 0,
                        "internal": 0, "filler": False, "cliche": False, "forced": False, "assoc": None, "sense": None, "score": 0, "_i": i}); continue
        e = a["end"]
        if e == end: t = "repeat"
        elif not ew["known"] or not self.word_info(e)["known"]: t = "none"
        elif e in tiers: t = tiers[e]
        elif set(self.word_info(e)["keys"]) & set(ew["keys"]): t = "perfect"
        elif sv & _stressed_vowels(self, e): t = "assonant"
        else: t = "none"
        toks = self.lookup_tokens(text)
        filler = e in FILLER and end not in FILLER
        vm = vowel_match(sph, _line_phones(self, toks)) if t in ("perfect", "near", "slant", "assonant") else 0
        multi = max(0, vm - tail_v)
        # parroting the input's lead-in word ("falling snow" -> "falling dough") is a template swap, not a multi rhyme
        parrot = len(toks) >= 2 and len(stoks) >= 2 and toks[-2].lower() == stoks[-2].lower() and t != "repeat"
        if parrot: multi = 0
        internal = _internal(self, toks[:-1] + [e])
        prev = toks[-2].lower().strip("'") if len(toks) >= 2 else ""
        forced = t not in ("none", "repeat") and e in WEAK_END and "adj" in (self.info.get(prev) or {}).get("pos", [])
        sd = abs(a["syllables"] - src["syllables"])
        low = " " + " ".join(x.lower() for x in toks) + " "
        cliche = any(" " + c + " " in low for c in CLICHES)
        sc = TIER_BASE[t] * (0.35 if filler else 1.0)
        if t not in ("none", "repeat") and not filler: sc += min(20, 10 * multi)
        sc += min(12, 4 * internal)
        sc += {0: 13, 1: 10, 2: 4}.get(sd, -8 * (sd - 2))
        if cliche: sc -= 15
        if parrot: sc -= 10
        if len(toks) >= 2 and toks[-2].lower() in DETS and e in self.info and self.info[e]["pos"] and "n" not in self.info[e]["pos"]: sc -= 20  # "to the succumb"
        if not filler and e in STOPWORDS and e not in PARTICLES and end not in STOPWORDS: sc -= 15  # dangling "from"/"them"/"some"
        if forced: sc -= 60
        if len(toks) < 3: sc -= 10
        ef = self.info[e]["freq"] if e in self.info else 0
        if t not in ("none", "repeat"): sc -= 12 if ef < 3.0 else 6 if ef < 3.5 else 0  # forced, obscure rhyme words
        coh = None
        if qa and t in ("perfect", "near", "slant", "assonant"):
            for v in evs:
                hit = self.assoc.lookup(v, e)
                if hit: coh = _cos(qa[0], qa[1], hit[0], hit[1]); break
            if coh is not None: sc += 6 if coh >= 0.3 else 3 if coh >= 0.18 else -6 if coh < 0.06 else 0  # does the rhyme word belong?
        sc += max(0, 6 - i // 4)  # the model lists its best ideas first
        sn = None
        # A high self-score is not proof the line is good. A low one still counts against it.
        if sense is not None and t not in ("none", "repeat"):
            sn = round(sense[i])
            if sn <= 3: sc -= 24
            elif sn <= 5: sc -= 10
        if bad_ending(text, self.info, allow) or meaningless_padding(text, line):
            forced = True
            sc = 0
        out.append({"text": text.strip(), "end": e, "tier": t, "syllables": a["syllables"], "syllable_diff": sd, "multi": multi,
                    "internal": internal, "filler": filler, "cliche": cliche, "forced": forced, "assoc": round(coh, 3) if coh is not None else None, "sense": sn,
                    "score": max(0, min(100, round(sc))), "_i": i})
    # variety: penalise reused end words and near-duplicate lines (bag of content words)
    out.sort(key=lambda x: (-x["score"], x["_i"]))
    ends, bags = {}, []
    for x in out:
        if x["end"] is None: continue
        bag = {t.lower() for t in self.lookup_tokens(x["text"]) if t.lower() not in STOPWORDS}
        pen = 0
        if ends.get(x["end"], 0): pen += 15 * ends[x["end"]]
        if any(bag and len(bag & b) / len(bag | b) >= 0.6 for b in bags): pen += 25
        x["score"] = max(0, x["score"] - pen); ends[x["end"]] = ends.get(x["end"], 0) + 1; bags.append(bag)
    out.sort(key=lambda x: (-x["score"], RANK_ORDER[x["tier"]], x["syllable_diff"], x["_i"]))
    for k, x in enumerate(out):
        x["keep"] = k < keep and x["score"] >= 40 and x["tier"] != "none" and not x["forced"]; x.pop("_i")
    return {"line": line.strip(), "end": end, "syllables": src["syllables"], "lines": out}

Engine.rank_lines = _rank_lines

# ---------------- rhyme density (Malmi et al. 2016: mean longest vowel-sequence match per word vs the previous 15 words) ----------------
def rhyme_metrics(self, text, lines=None):
    """Separate longest-match distribution and union coverage of verified vowels.

    Preserve the historical density stream and exact previous-15-word matching
    rules. Coverage counts each verified vowel position once, on either side of
    any accepted nonoverlapping match, not a sum of possibly overlapping lengths.
    It is a dictionary-reading vowel-pattern measure, not audio or performance.
    """
    seq, ends = [], []
    unverified = no_vowel = 0
    words = [word for line in lines for word in line["words"]] if lines is not None else self.lookup_tokens(text or "")
    for raw in words:
        w = raw["norm"] if lines is not None else self.lyric_key(raw)
        if w not in self.info or self.info[w]["conf"] == "g2p":
            # Unknown words occupy a position but cannot join two vowel runs.
            seq.append(None)
            ends.append((len(seq)-1, w))
            unverified += 1
            continue
        prons = self.pronunciations(w)[0] if lines is None else []
        ph = self.selected_phones(raw) if lines is not None else (prons[0] if prons else [])
        vs = [strip(p).replace("AO", "AA") for p in ph if strip(p) in VOWELS] if ph else []
        if not vs:
            no_vowel += 1
            continue
        seq.extend(vs)
        ends.append((len(seq)-1, w))
    # All matched spans ending at one endpoint are nested. Keep the longest
    # covering span for each endpoint, then union those intervals in one sweep.
    endpoint_cover = [0] * len(ends)
    distribution = {}
    tot = 0
    for k in range(1, len(ends)):
        pi, wi = ends[k]
        best = 0
        for j in range(max(0, k-15), k):
            pj, wj = ends[j]
            if wj == wi:
                continue
            n = 0
            while pj-n >= 0 and pi-n > pj and seq[pi-n] is not None and seq[pi-n] == seq[pj-n]:
                n += 1
            if n > endpoint_cover[j]:
                endpoint_cover[j] = n
            best = max(best, n)
        endpoint_cover[k] = max(endpoint_cover[k], best)
        tot += best
        distribution[best] = distribution.get(best, 0) + 1
    covered = [0] * (len(seq)+1)
    for (end, _), length in zip(ends, endpoint_cover):
        if length:
            covered[end-length+1] += 1
            covered[end+1] -= 1
    active = matched = verified = 0
    for i, vowel in enumerate(seq):
        active += covered[i]
        if vowel is not None:
            verified += 1
            matched += active > 0
    density = round(tot/(len(ends)-1), 3) if len(ends)>1 else 0.0
    return {"rhyme_density": density,
            "rhyme_length_distribution": [[length,count] for length,count in sorted(distribution.items())],
            "rhyme_coverage": {"matched_syllables": matched, "verified_syllables": verified,
                               "unverified_words": unverified, "no_vowel_words": no_vowel}}


def rhyme_density(self, text, lines=None):
    return self.rhyme_metrics(text, lines)["rhyme_density"]


Engine.rhyme_metrics = rhyme_metrics
Engine.rhyme_density = rhyme_density

# ---------------- vowel "echo" words for multi-syllable rhymes: same vowels from the stressed syllable on ----------------
def _echo(self, pline, limit=12):
    """For the word before the line's end word (e.g. "falling" in "...the falling snow"): common words with the same
    stressed-vowel pattern (calling, crawling, stalling) - building blocks for multi-syllable and internal rhymes."""
    ws = pline["words"] if pline else []
    if len(ws) < 2: return None
    w = ws[-2]["norm"]
    if w in STOPWORDS or not ws[-2]["known"]: return None
    best = {}
    for p in self.info[w]["prons"][:1]:
        ph = p.split(); k = keys(ph)[2]; sg = segments(ph)
        if k.startswith("u:"): continue
        ks = {k, " ".join("AO" if x == "AA" else x for x in k.split()), " ".join("AA" if x == "AO" else x for x in k.split())}
        for kk in sorted(ks):
            for sig, ids in self.assonsig.get(kk, {}).items():
                sc = cons_sim(sg, sig)
                if sc < 0.5: continue
                for i in ids:
                    c = self.words[i]; inf = self.info[c]
                    if c == w or c in STOPWORDS or inf["conf"] == "g2p" or inf["freq"] < 3.5 or not inf["pos"] or "'" in c or _stem_clash(w, c): continue
                    if sc > best.get(c, 0): best[c] = sc
    out = [(-round(sc, 3), -self.info[c]["freq"], c) for c, sc in best.items()]
    out.sort()
    return {"word": w, "words": [c for _, _, c in out[:limit]]} if out else None

Engine.echo = _echo
