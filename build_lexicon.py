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
                    senses.append([part,gloss,[w for w in words if w.lower()!=word],opposites])
    for prefix, entries in shards.items():
        if prefix.isalpha():
            (dest / (prefix+'.json')).write_text(json.dumps(entries,separators=(',',':')))
