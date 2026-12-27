"""Prepare static phrase and definition data. Definitions are loaded by prefix on demand."""
from collections import defaultdict
from pathlib import Path
import hashlib, http.client, json, os, re, tempfile, time, urllib.error, urllib.request, zipfile

ROOT = Path(__file__).parent
DIGEST = 'cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59'
URL = 'https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip'

# The exact pinned upstream archive is 10,775,600 bytes. Bound each read
# and retry only transport/transient server failures, never a bad digest.
ARCHIVE_BYTES = 10775600
ARCHIVE_ATTEMPTS = 3
ARCHIVE_TIMEOUT = 20


def wordnet_archive(archive):
    """Return the checksum-verified cached or freshly acquired archive."""
    if archive.exists():
        if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError('WordNet checksum mismatch')
        return archive
    for attempt in range(1, ARCHIVE_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(URL, timeout=ARCHIVE_TIMEOUT) as response:
                data = response.read(ARCHIVE_BYTES + 1)
        except urllib.error.HTTPError as error:
            if error.code not in (408, 429) and not 500 <= error.code <= 599:
                raise RuntimeError(f'WordNet source returned HTTP {error.code}; archive not cached') from error
            reason = f'HTTP {error.code}'
            cause = error
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as error:
            reason = type(error).__name__
            cause = error
        else:
            if len(data) != ARCHIVE_BYTES or hashlib.sha256(data).hexdigest() != DIGEST:
                raise ValueError('Unexpected WordNet archive size or checksum; archive not cached')
            # A terminated build cannot leave a partially written archive at
            # the final path. Publish only the verified bytes atomically.
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=archive.parent, prefix='.wordnet-', suffix='.tmp', delete=False) as f:
                    temporary = Path(f.name)
                    f.write(data)
                os.replace(temporary, archive)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            return archive
        if attempt == ARCHIVE_ATTEMPTS:
            raise RuntimeError(f'WordNet source unavailable after {attempt} attempts ({reason}); archive not cached') from cause
        print(f'WordNet acquisition attempt {attempt} failed ({reason}); retrying', flush=True)
        time.sleep(attempt)

# Regular forms require a dictionary base and a matching spoken suffix.
# WordNet's exception tables provide the irregular cases directly.
_S = {'S', 'Z', 'IH Z', 'AH Z'}
_ED = {'D', 'T', 'IH D', 'AH D'}
_ING = {'IH NG', 'AH NG'}
_STRESS_DIGITS = str.maketrans('', '', '012')
_REGULAR = {
    'noun': [('s', '', _S), ('es', '', _S), ('ies', 'y', _S)],
    'verb': [('s', '', _S), ('es', '', _S), ('ies', 'y', _S),
             ('ed', '', _ED), ('d', '', _ED), ('ied', 'y', _ED),
             ('ing', '', _ING), ('ing', 'e', _ING)],
}
_TAGS = {'noun': 'n', 'verb': 'v', 'adj': 'adj', 'adv': 'adv'}
# A verified pronunciation and regular plural ending can still connect
# unrelated senses. WordNet's "med" here is an education degree, not
# the abbreviation for medications confirmed by the reviewed entry.
_WITHHELD_FORM_REFERENCES = {('meds', 'noun', 'med')}


def split_gloss(gloss):
    examples = re.search(r'(?:; "[^"]+")+$', gloss)
    if not examples:
        return gloss, []
    return gloss[:examples.start()], re.findall(r'"([^"]+)"', examples[0])


def inflection_references(shards, info, exceptions):
    def root_exists(root, part):
        return any(row[0] == part for row in shards.get(root[0], {}).get(root, ()))

    def regular_roots(word, part):
        pronounced = [reading.translate(_STRESS_DIGITS).split() for reading in info[word]['prons']]
        for suffix, ending, allowed in _REGULAR.get(part, ()):
            if not word.endswith(suffix) or len(word) <= len(suffix) + 1:
                continue
            root = word[:-len(suffix)] + ending
            if not root_exists(root, part):
                continue
            for reading in info[root]['prons']:
                base = reading.translate(_STRESS_DIGITS).split()
                if any(ph[:len(base)] == base and ' '.join(ph[len(base):]) in allowed for ph in pronounced):
                    yield root
                    break

    aliases = defaultdict(dict)
    for word, row in info.items():
        if row['conf'] == 'g2p' or not re.fullmatch(r'[a-z]+', word) or word in shards.get(word[0], {}):
            continue
        roots = []
        for part, tag in _TAGS.items():
            listed = [root for root in exceptions[part].get(word, ()) if root_exists(root, part)]
            if not listed and tag in row['pos']:
                listed = list(regular_roots(word, part))
            roots.extend((part, root) for root in dict.fromkeys(listed)
                         if (word, part, root) not in _WITHHELD_FORM_REFERENCES)
        if roots:
            aliases[word[0]][word] = roots
    return aliases


def expression_has_verified_phones(text, raw, info):
    """Can every phone be accounted for by the exact known token spellings?"""
    tokens = text.split()
    if len(tokens) < 2 or any(t not in info or info[t]["conf"] not in ("dict", "derived") for t in tokens):
        return False
    if not isinstance(raw, str) or not raw.strip():
        return False
    phones = raw.split()
    if any(not re.fullmatch(r"[A-Z]+[012]?", p) for p in phones):
        return False
    plain = [p.translate(_STRESS_DIGITS) for p in phones]
    offsets = {0}
    for token in tokens:
        following = set()
        for offset in offsets:
            for reading in info[token]["prons"]:
                base = reading.translate(_STRESS_DIGITS).split()
                if plain[offset:offset+len(base)] == base:
                    following.add(offset+len(base))
        offsets = following
        if not offsets:
            break
    return len(plain) in offsets


def reviewed_expression(text, raw, info):
    """Preserve an attested reading or recombine only current verified tokens."""
    from engine import WITHHELD_EXPRESSIONS
    if text in WITHHELD_EXPRESSIONS:
        return None
    tokens = text.split()
    if len(tokens) < 2 or any(t not in info or info[t]["conf"] not in ("dict", "derived") for t in tokens):
        return None
    if expression_has_verified_phones(text, raw, info):
        return raw
    # Preserve the exact dictionary spelling, including leading apostrophes.
    # The generic phrase helper otherwise strips 'em to the unrelated em.
    from engine import phrase_phones
    current = phrase_phones(tokens, info, lyric_key=lambda token: token)
    result = " ".join(current) if current else None
    if not expression_has_verified_phones(text, result, info):
        raise ValueError(f"Cannot verify expression reading: {text}")
    return result


def build(out, info, curated_words=()):
    out = Path(out) / 'data'
    from engine import EXPRESSION_REPAIRS, WITHHELD_EXPRESSIONS
    phrases = {}
    for file in sorted((ROOT / 'data/assoc').glob('p-*.json')):
        for text, phones, src in json.loads(file.read_text()):
            if src == 'wikt' and text not in WITHHELD_EXPRESSIONS and re.fullmatch("[a-z'-]+( [a-z'-]+)+", text):
                reviewed = reviewed_expression(text, phones, info)
                if reviewed is not None:
                    phrases[text] = reviewed
    for text in ("better yet|never met|place your bet|heavy debt|breaking a sweat|something i said|bad debt|cold sweat|chess set|not yet|"
                 "hard to forget|no regret|not quite yet|out of breath|ready set|door hinge|"
                 "four inch|spilled ink|still hurt|in the middle|out of time|on the run|"
                 "turn out the light|in the dead of night|falling apart|off the ground|"
                 "all around|set me free|let it be|over the hill|under the sun|"
                 "i remember every word you said|we danced until the morning light|"
                 "i never thought we'd meet again|you left me standing in the rain").split('|'):
        if all(w in info and info[w]["conf"] in ("dict", "derived") for w in text.split()):
            phrases[text] = " ".join(info[w]["prons"][0] for w in text.split())
    for text in EXPRESSION_REPAIRS['spoken']:
        if text in phrases:
            continue
        verified = reviewed_expression(text, None, info)
        if verified is None:
            raise ValueError(f"Reviewed spoken expression lost a verified token: {text}")
        phrases[text] = verified
    (out / 'expressions.json').write_text(json.dumps(phrases, separators=(',', ':')))
    archive = wordnet_archive(ROOT / 'data/wordnet.zip')
    dest = out / 'definitions'
    dest.mkdir()
    shards = defaultdict(dict)
    exceptions = {}
    with zipfile.ZipFile(archive) as z:
        (out / 'WordNet-LICENSE.txt').write_bytes(z.read('wordnet/LICENSE'))
        for part in ['noun','verb','adj','adv']:
            exceptions[part] = defaultdict(list)
            for line in z.read(f'wordnet/{part}.exc').decode().splitlines():
                if line.strip():
                    word, *roots = line.split()
                    exceptions[part][word].extend(root.replace('_', ' ') for root in roots)
            sets = {}
            for line in z.read('wordnet/data.'+part).decode().splitlines():
                if not line[:1].isdigit():
                    continue
                row, gloss = line.split('|',1)
                fields = row.split()
                end = 4 + 2*int(fields[3],16)
                words = [re.sub(r'\(.*?\)$','',w.replace('_',' ')) for w in fields[4:end:2]]
                links = [fields[i:i+4] for i in range(end+1,end+1+4*int(fields[end]),4) if fields[i]=='!']
                sets[fields[0]] = words, gloss.strip(), links
            for line in z.read('wordnet/index.'+part).decode().splitlines():
                if line.startswith(' '):
                    continue
                row = line.split()
                word = row[0].replace('_',' ')
                if word not in info and word not in phrases:
                    continue
                senses = shards[word[0]].setdefault(word,[])
                for key in row[-int(row[2]):]:
                    words, gloss, links = sets[key]
                    if word in {"us","ai","id","it","pow"} and word not in words:
                        continue
                    opposites = []
                    for _, target, _, pair in links:
                        src, dst = int(pair[:2],16),int(pair[2:],16)
                        if target in sets and src and dst and words[src-1].lower()==word:
                            opposites.append(sets[target][0][dst-1])
                    definition, examples = split_gloss(gloss)
                    sense = [part, definition, [w for w in words if w.lower() != word], opposites]
                    if examples:
                        sense.append(examples)
                    senses.append(sense)
    # Use the reviewed sense of each verified hyphenated spelling.
    from build_index import CLOSED_COMPOUNDS, EXTERNAL_COMPOUND_SENSES

    for closed, (hyphenated, part, gloss) in CLOSED_COMPOUNDS.items():
        entries = shards[closed[0]]
        reviewed = [sense for sense in entries.get(hyphenated, ()) if sense[:2] == [part, gloss]]
        if len(reviewed) != 1:
            raise ValueError(f"Expected one reviewed WordNet sense for {closed}")
        if closed not in entries:
            entries[closed] = reviewed
            entries.setdefault("_spellings", {})[closed] = hyphenated
        for sense in EXTERNAL_COMPOUND_SENSES.get(closed, ()):
            if sense not in entries[closed]:
                entries[closed].append(sense)
    for prefix, forms in inflection_references(shards, info, exceptions).items():
        shards[prefix]["_forms"] = forms
    for prefix, entries in shards.items():
        if prefix.isalpha():
            (dest / (prefix+'.json')).write_text(json.dumps(entries,separators=(',',':')))

    # Seed terms plus synonyms from a sense whose gloss explicitly names the feeling.
    # A tag indicates a possible association, not the sentiment of a whole line.
    moods = {
        'Joy': 'joy happy happiness joyful delight delighted bliss cheerful cheers celebrate celebration sunshine laugh laughter smile smiling glad playful merry elated pleasure thrilled bright',
        'Grief': 'grief sad sorrow sadness lonely loneliness despair loss tears mourning regret mourn cry crying heartbreak broken weep sorrowful pain misery miserable tragic mournful grief',
        'Anger': 'anger angry fury furious rage hate hatred wrath bitter resentment resent scream fight riot outrage mad revenge spite temper hostility hostile defiant',
        'Fear': 'fear afraid terror panic anxiety anxious dread horror fright frightened scared worry worried danger nightmare terror haunted haunting eerie nervous threat',
        'Hope': 'hope hopeful faith believe trust dream dreams promise dawn light tomorrow wish better heal rise courage brave future freedom survive triumph victory',
        'Love': 'love lover loving beloved romance tender tenderness kiss darling heart affection passion devotion desire intimacy embrace adore sweetheart longing touch',
        'Calm': 'peace calm still quiet rest peaceful silence gentle serene serenity tranquil soothing ease relaxed harmony comfort safe breathe soft slow',
    }
    index = {}
    for mood, seed in moods.items():
        terms = set(seed.split())
        for word in list(terms):
            for _, gloss, synonyms, _, *examples in shards[word[0]].get(word, []):
                context = ' '.join([gloss, *(examples[0] if examples else [])])
                if re.search(r'\b'+mood.lower()+r'\b',context.lower()):
                    terms.update(t.lower() for t in synonyms if t.lower() in info)
        index[mood] = sorted(terms)
    (out / 'feelings.json').write_text(json.dumps(index))

    # Only offer additional WordNet detail for curated entries with actual
    # packaged direct senses or a verified inflection reference.
    return sorted(word for word in curated_words
                  if word and re.fullmatch("[a-z]", word[0]) and
                  (shards[word[0]].get(word) or shards[word[0]].get("_forms", {}).get(word)))
