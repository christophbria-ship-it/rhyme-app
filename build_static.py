"""Build a fully static version into site/: UI + JSON data shards + in-browser rhyme engine (api-shim.js).
Deployable to GitHub Pages; lookups run client-side, no server needed."""
import base64, hashlib, os, json, pickle, shutil
ROOT = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(ROOT, "site"); SHARDS = 8
d = pickle.load(open(os.path.join(ROOT, "data", "index.pkl"), "rb"))
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(os.path.join(OUT, "data"))
rows = [[w, d["info"][w]["syl"], d["info"][w]["freq"], ",".join(d["info"][w]["pos"]), "|".join(d["info"][w]["prons"]), {"dict": 0, "derived": 1, "g2p": 2}[d["info"][w]["conf"]]] for w in d["words"]]
# A short code per phone reduces bytes on the wire and repeated string splitting
# on the device. The loader and all shards share the same versioned codebook.
alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+,-./:;<=>?@[]^_{}~"
phones = sorted({phone for row in rows for phone in row[4].replace("|", " ").split()})
if len(phones) > len(alphabet):
    raise ValueError("Dictionary phone codebook is full")
codes = dict(zip(phones, alphabet))
for row in rows:
    row[4] = "|".join("".join(codes[phone] for phone in reading.split()) for reading in row[4].split("|"))
n = (len(rows) + SHARDS - 1) // SHARDS
integrity = {}
for i in range(SHARDS):
    path = f"data/words-{i}.json"
    payload = json.dumps(rows[i*n:(i+1)*n], separators=(",", ":")).encode("utf-8")
    with open(os.path.join(OUT, path), "wb") as shard:
        shard.write(payload)
    integrity[path] = "sha256-" + base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")
shutil.copy(os.path.join(ROOT, "data", "themes.json"), os.path.join(OUT, "data", "themes.json"))
# association shards (lazy-loaded by the browser only in "Related to my word" mode)
import engine as E
from build_index import ADDITIONAL_READINGS, CONTEXTUAL_READINGS, PERFORMANCE_READINGS, INFORMAL_SPELLING_CHOICES, CONTRACTION_DATA, INFORMAL_WORDS, RARE_ENTRIES, REVIEWED_WORDS

# Key examples by phones so a dictionary reorder cannot swap meanings.
with open(os.path.join(ROOT, "data", "reading-examples.json"), encoding="utf-8") as f:
    reading_examples = json.load(f)
for word, entry in INFORMAL_SPELLING_CHOICES.items():
    if (d["info"][word]["conf"] != "dict" or d["info"][entry["target"]]["conf"] not in ("dict", "derived")
            or word in E.performed_aliases(d["info"]) or word in E.lyric_aliases(d["info"])):
        raise ValueError(f"Ambiguous spelling must preserve the original: {word}")
for word, entry in PERFORMANCE_READINGS.items():
    choices = entry["choices"]
    phones = [c["phones"] for c in choices]
    if (d["info"][word]["conf"] != "derived" or len(phones) != len(set(phones))
            or set(phones) & set(d["info"][word]["prons"])
            or len({c["id"] for c in choices}) != len(choices)):
        raise ValueError(f"Invalid explicit performance readings for {word}")
for word, examples in reading_examples.items():
    if set(examples) != set(d["info"][word]["prons"]):
        raise ValueError(f"Check pronunciation examples for {word} and rebuild the index")

shutil.copytree(os.path.join(ROOT, "data", "assoc"), os.path.join(OUT, "data", "assoc"))
# word lists + tuning constants shared with engine.py, so the in-browser port can't drift from the Python engine
rare = {word: {"meaning": gloss, "source": source}
        for word, (_, _, gloss, source) in RARE_ENTRIES.items()}
json.dump({"rare": rare, "contractions": CONTRACTION_DATA, "informal_words": INFORMAL_WORDS, "reviewed_words": REVIEWED_WORDS, "reading_examples": reading_examples, "supplements": ADDITIONAL_READINGS, "contextual_readings": CONTEXTUAL_READINGS, "performance_readings": PERFORMANCE_READINGS, "informal_spelling_choices": INFORMAL_SPELLING_CHOICES,
           "withheld_expressions": sorted(E.WITHHELD_EXPRESSIONS), "lyric_spellings": sorted(E.LYRIC_SPELLINGS), "lyric_aliases": E.performed_aliases(d["info"]) | E.lyric_aliases(d["info"]), "stop": sorted(E.STOPWORDS), "rel_stop": sorted(E.REL_STOP), "func": sorted(E.FUNC), "particles": sorted(E.PARTICLES),
           "filler": sorted(E.FILLER), "cliches": E.CLICHES, "case_only": sorted(E.case_only_words()),
           "params": {"A_MIN": E.A_MIN, "A_MIN_RHYME": E.A_MIN_RHYME, "P_MIN": E.P_MIN, "LYRIC_BOOST": E.LYRIC_BOOST}},
          open(os.path.join(OUT, "data", "lex.json"), "w"), separators=(",", ":"))
import build_lexicon
build_lexicon.build(OUT, d["info"])
# Bind optional filters and related vocabulary to the same build. A valid
# JSON object or a full-length vector can still contain the wrong data.
associations = sorted(os.listdir(os.path.join(OUT, "data", "assoc")))
for path in ["data/lex.json", "data/themes.json", "data/expressions.json", "data/feelings.json",
             *("data/assoc/" + filename for filename in associations),
             *(f"data/definitions/{letter}.json" for letter in "abcdefghijklmnopqrstuvwxyz")]:
    with open(os.path.join(OUT, path), "rb") as asset:
        integrity[path] = "sha256-" + base64.b64encode(hashlib.sha256(asset.read()).digest()).decode("ascii")
manifest = json.dumps({"shards": SHARDS, "words": len(rows), "phones": {code: phone for phone, code in codes.items()},
                       "integrity": integrity, "bytes": {path: os.path.getsize(os.path.join(OUT,path)) for path in integrity}})
with open(os.path.join(OUT, "data", "manifest.json"), "w") as metadata:
    metadata.write(manifest)
for f in ("app.css", "app.js", "meanings.js", "manifest.webmanifest", "data-sources.html"):
    shutil.copy(os.path.join(ROOT, "static", f), OUT)
shutil.copytree(os.path.join(ROOT, "static", "icons"), os.path.join(OUT, "icons"))
with open(os.path.join(OUT, "app.js"), "wb") as app:
    for asset in ("word-bank.js", "app.js"):
        with open(os.path.join(ROOT, "static", asset),"rb") as source:
            shutil.copyfileobj(source,app)

# Bind the dictionary metadata to this loader, even during an offline upgrade.
with open(os.path.join(ROOT, "static", "api-shim.js")) as source:
    shim = source.read()
if shim.count("__DICTIONARY_MANIFEST__") != 1:
    raise ValueError("Missing dictionary manifest slot")
with open(os.path.join(OUT, "api-shim.js"), "w") as script:
    script.write(shim.replace("__DICTIONARY_MANIFEST__", manifest))
html = open(os.path.join(ROOT, "static", "index.html")).read()
install_slot = "<!-- static-install-metadata -->"
if html.count(install_slot) != 1:
    raise ValueError("Expected one static install metadata slot in index.html")
html = html.replace(install_slot, """<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" sizes="192x192" href="icons/icon-192.png"><link rel="icon" type="image/svg+xml" href="icons/icon.svg">
<link rel="apple-touch-icon" sizes="180x180" href="icons/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default"><meta name="apple-mobile-web-app-title" content="Words That Kind of Sound Similar . Com">
<meta name="application-name" content="Words That Kind of Sound Similar . Com">""")
html = html.replace('<script src="/app.js"></script>', '<script src="/app.js"></script><script>if("serviceWorker" in navigator)addEventListener("load",()=>navigator.serviceWorker.register("sw.js",{scope:"./"}).then(r=>window.SW_REG=r).catch(e=>console.warn("SW failed",e)));</script>')
html = html.replace('href="/app.css"', 'href="app.css"')
# AI worker endpoint for the static site (no secrets: the worker holds the Workers AI binding)
ai_url = os.environ.get("RHYMER_AI_URL") or (open(os.path.join(ROOT, "worker", "URL")).read().strip() if os.path.exists(os.path.join(ROOT, "worker", "URL")) else "")
ai_base = ai_url.rstrip("/") + "/" if ai_url else ""
open(os.path.join(OUT, "config.js"), "w").write(f"window.RHYMER_AI_BASE={json.dumps(ai_base)};window.RHYMER_AI_URL={json.dumps(ai_base + 'lines' if ai_base else '')};\n")
html = html.replace('<script src="api-shim.js"></script>', '<script src="config.js"></script><script src="api-shim.js"></script>').replace('<script src="/app.js"></script>', '<script src="config.js"></script><script src="api-shim.js"></script><script src="app.js"></script>')
html = html.replace("</head>", '<link rel="stylesheet" href="songsheet.css"></head>').replace('<script src="app.js">','<script src="sounds.js"></script><script src="app.js">').replace("</body>",'<script src="songsheet.js"></script><script src="drafts.js"></script></body>')
shutil.copy(os.path.join(ROOT, "data", "CMUdict-LICENSE.txt"), os.path.join(OUT, "data"))
html = html.replace("CMU Pronouncing Dictionary", '<a href="data/CMUdict-LICENSE.txt">CMU Pronouncing Dictionary license</a>')
open(os.path.join(OUT, "index.html"), "w").write(html)
open(os.path.join(OUT, ".nojekyll"), "w").close()
with open(os.path.join(OUT, "sounds.js"), "wb") as sounds:
    for asset in ("genre-words.js", "compound-boundaries.js", "stress-review.js", "suggestion-language.js", "rank-diversity.js", "sounds.js"):
        with open(os.path.join(ROOT, "static", asset), "rb") as source:
            shutil.copyfileobj(source, sounds)
for asset in ("songsheet.css", "device.js", "drafts.js"):
    shutil.copy(os.path.join(ROOT, "static", asset), OUT)
with open(os.path.join(OUT, "songsheet.js"), "wb") as sheet:
    for asset in ("search-history.js", "collections.js", "stanza-readings.js", "songsheet.js"):
        with open(os.path.join(ROOT, "static", asset), "rb") as source:
            shutil.copyfileobj(source, sheet)
# service worker: precache list + content-hash version
allfiles = sorted(os.path.relpath(os.path.join(dp, f), OUT).replace(os.sep, "/") for dp, _, fs in os.walk(OUT) for f in fs if f not in (".nojekyll",))
# association shards are fetched lazily and cached at runtime by the service worker (not precached)
assets = ["./"] + [a for a in allfiles if not a.startswith("data/definitions/") and not (a.startswith("data/assoc/") and a != "data/assoc/vocab.json")]
optional = [[a,os.path.getsize(os.path.join(OUT,a)),hashlib.sha256(open(os.path.join(OUT,a),"rb").read()).hexdigest()] for a in allfiles if a not in assets]
with open(os.path.join(OUT,"offline-files.json"),"w") as f:
    json.dump(optional,f)
integrity["offline-files.json"] = "sha256-" + base64.b64encode(hashlib.sha256(open(os.path.join(OUT,"offline-files.json"),"rb").read()).digest()).decode("ascii")
assets.append("offline-files.json")
# Every immutable precache resource gets a build-pinned digest. The shell
# navigation and index are always freshly fetched; index embeds the version.
for asset in assets:
    if asset not in ("./", "index.html") and asset not in integrity:
        with open(os.path.join(OUT, asset), "rb") as source:
            integrity[asset] = "sha256-" + base64.b64encode(hashlib.sha256(source.read()).digest()).decode("ascii")
h = hashlib.sha256(b"rhymer-v8")
h.update(json.dumps(integrity, sort_keys=True).encode())
h.update(open(os.path.join(ROOT,"static","sw.js"),"rb").read())
h.update(open(os.path.join(OUT,"offline-files.json"),"rb").read())
for a in allfiles: h.update(a.encode()); h.update(open(os.path.join(OUT, a), "rb").read())
html = html.replace('<script src="meanings.js">',f'<script src="device.js" data-build="{h.hexdigest()[:12]}" data-pack-integrity="{integrity["offline-files.json"]}"></script><script src="meanings.js">')
open(os.path.join(OUT,"index.html"),"w").write(html)
sw = open(os.path.join(ROOT, "static", "sw.js")).read().replace("__VERSION__", h.hexdigest()[:12]).replace("__ASSETS__", json.dumps(assets))
sw = sw.replace("__WORD_INTEGRITY__", json.dumps(integrity))
open(os.path.join(OUT, "sw.js"), "w").write(sw)
print("sw version", h.hexdigest()[:12], "precache", len(assets), "files")
print("site built:", sum(os.path.getsize(os.path.join(OUT, "data", f)) for f in os.listdir(os.path.join(OUT, "data"))) // 1024, "KB data")

# Assemble the preview after hashing the main build so its cache remains independent.
from build_phone import build as build_phone
build_phone(ROOT, OUT)
