"""Prepare static phrase and definition data. Definitions are loaded by prefix on demand."""
from collections import defaultdict
from pathlib import Path
import hashlib, json, re, urllib.request, zipfile

ROOT = Path(__file__).parent
DIGEST = 'cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59'
URL = 'https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip'


def build(out, info):
    out = Path(out) / 'data'
    phrases = {}
    for file in sorted((ROOT / 'data/assoc').glob('p-*.json')):
        for text, phones, src in json.loads(file.read_text()):
            if src == 'wikt' and re.fullmatch("[a-z'-]+( [a-z'-]+)+", text):
                phrases[text] = phones
    for text in ("better yet|never met|place your bet|heavy debt|breaking a sweat|something i said|"
                 "hard to forget|no regret|not quite yet|out of breath|ready set|door hinge|"
                 "four inch|spilled ink|still hurt|in the middle|out of time|on the run|"
                 "turn out the light|in the dead of night|falling apart|off the ground|"
                 "all around|set me free|let it be|over the hill|under the sun|"
                 "i remember every word you said|we danced until the morning light|"
                 "i never thought we'd meet again|you left me standing in the rain").split('|'):
        if all(w in info for w in text.split()):
            phrases[text] = ' '.join(info[w]['prons'][0] for w in text.split())
    (out / 'expressions.json').write_text(json.dumps(phrases, separators=(',', ':')))
    archive = ROOT / 'data/wordnet.zip'
    if not archive.exists():
        with urllib.request.urlopen(URL, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError('Unexpected WordNet archive')
        archive.write_bytes(data)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('WordNet checksum mismatch')
    dest = out / 'definitions'
    dest.mkdir()
    shards = defaultdict(dict)
    with zipfile.ZipFile(archive) as z:
        (out / 'WordNet-LICENSE.txt').write_bytes(z.read('wordnet/LICENSE'))
        for part in ['noun','verb','adj','adv']:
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
                    opposites = []
                    for _, target, _, pair in links:
                        src, dst = int(pair[:2],16),int(pair[2:],16)
                        if target in sets and src and dst and words[src-1].lower()==word:
                            opposites.append(sets[target][0][dst-1])
                    example_suffix = re.search(r'(?:; "[^"]+")+$', gloss)
                    examples = re.findall(r'"([^"]+)"', example_suffix[0]) if example_suffix else []
                    definition = gloss[:example_suffix.start()] if example_suffix else gloss
                    sense = [part, definition, [w for w in words if w.lower() != word], opposites]
                    if examples:
                        sense.append(examples)
                    senses.append(sense)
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
            for _, gloss, synonyms, _, *rest in shards[word[0]].get(word, []):
                # Preserve the exact prior sentiment indexing input after
                # separating the source examples for accessible display.
                full_gloss = gloss + (''.join('; "' + example + '"' for example in rest[0]) if rest else '')
                if re.search(r'\b'+mood.lower()+r'\b',full_gloss.lower()):
                    terms.update(t.lower() for t in synonyms if t.lower() in info)
        index[mood] = sorted(terms)
    (out / 'feelings.json').write_text(json.dumps(index))
