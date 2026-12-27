# Words That Kind of Sound Similar . Com

**Public beta — made by the Gooch.** This is a usable preview release, not a final acceptance declaration. The documented remaining requirements stay open.

A sound-first rhyming dictionary and songwriting workspace, formerly Rhymer. The existing URL, installed-app identity, and on-device storage keys are retained for compatible saved lyrics, settings, and favorites. Physical device migration acceptance remains open.
Search supports exact, near, slant and multi-syllable modes, with syllable / part-of-speech / popularity / length filters. The legacy dictionary includes recorded, rule-derived and estimated entries; verified-result filtering and labelled query estimates distinguish recorded or reviewed readings from estimates. Entry counts are not a count of available exact rhymes.
Data: CMU Pronouncing Dictionary, wordfreq 'large' English list + zipf frequencies, g2p_en (neural grapheme-to-phoneme), WordNet 3.0 (POS; inflected forms mapped to base forms). See [data-source notices](static/data-sources.html) and the [P251 provenance and redistribution audit](docs/source-provenance-p251.md). Historical raw input revisions and generation dependencies were not fully pinned; regenerating source data is not guaranteed to reproduce the existing inventory.
Generated pronunciations are lower confidence (`conf`: dict > derived > g2p). The legacy interface may expose estimated entries; the static verified-sound search restricts them and labels estimated queries.
`prepare_words.py` (needs `pip install wordfreq g2p_en`) regenerates `data/extra_words.tsv` and `data/zipf.tsv`; set `TARGET` for vocabulary size.

## Development songwriting search

The development builds described here are not an assertion of the current public deployment or full release acceptance. See [the master checklist](docs/directive-checklist.md), [test evidence through P400](docs/acceptance.md), [continuing evidence](docs/acceptance-continuation.md), and [conditional comparator evaluation](docs/songwriter-choice-p244.md).

Build with Python 3.12 using `python build_index.py && python build_static.py` and serve `site/` over localhost or HTTPS. The first static build downloads Princeton WordNet 3.0 from the NLTK archive and checks its SHA-256. For disconnected builds, put the archive at `data/wordnet.zip` first. The WordNet license ships in the site alongside the data. The generated static builds load the newer search and dictionary. The development server retains the original Python interface. The [P288 provenance audit](docs/source-provenance-p288.md) reproduces the stored wordfreq file byte for byte and confirms the exact upstream CMUdict and license bytes. Both offline formats package the relevant third-party notices, including the [wordfreq-derived data notice](data/WORDFREQ-NOTICE.txt). The [P289 pronunciation reproduction](docs/pronunciation-provenance-p289.md) verifies the complete raw derived/estimated supplement without treating model predictions as dictionary facts. The [P290 association reconstruction](docs/association-provenance-p290.md) verifies the matching historical association inputs and derived artifacts, with a scoped [association notice](data/ASSOCIATION-NOTICE.txt). The [P291 Wiktionary reference audit](docs/wiktionary-provenance-p291.md) recovers current title/revision/author-history references for the historical normalized phrase inventory without claiming original revision identity. The [P389 legacy source provenance](docs/legacy-source-provenance-p389.md) identifies byte-exact pinned origins for the two stored legacy data files and their [repository redistribution notices](data/LEGACY-SOURCES-NOTICE.txt); neither legacy file is distributed by the generated app.

The search compares CMU phones, primary and secondary stress, coda edits, vowel runs and meter. The displayed strength is a rule-based similarity rating, not a probability. Relevance adds frequency, stress pattern, theme and genre weights. Exact endings score 100. Move the slider right to admit stress shifts, family, additive, subtractive and looser sound matches. Starting sounds, assonance, consonance and embedded sounds are separate searches. Use Filters & sort to select the final word’s pronunciation.

The static edition uses one continuous numbered column with an initial batch of 32 and subsequent batches of 40. Tap a result for its phones, approximate syllable boundaries, stresses and available WordNet senses. Voice playback depends on the browser. The phrases use the repository’s Wiktionary-derived expression list plus a small set of hand-selected phrases and lines. Their readings combine component phones. Related words use the existing association model. Definition files and association vectors load on demand and are cached after use. The main index and phrase file are precached for offline use.

Search state, expanded results, recent searches, collections and lyrics are stored on this device. Clear site storage to remove all saved data. In the static writing workflow, lyrics stay on the device unless explicitly sent to AI or shared/exported by the writer. Sound adjustments model selected mergers and reductions only. The common-profanity filter is a short blocklist. Genre boosts use small curated lists.

## Reading rhyme results on the Python server
Main search results use numbered, outlined rows. Numbers continue across syllable groups and rhyme tiers. Phone screens show one word per row; wider screens use two or three columns in left-to-right reading order. **30 common rhymes** shows up to 30 frequency-ranked matches, with perfect rhymes before genuinely close rhymes. **Full results** restores the wider list without clearing the search or changing other filters.

The default legacy server Rhymes tab uses a verified-word filter that excludes guessed pronunciations, known case-only proper names or abbreviations, loose slants, and coined spellings. Static searches also offer explicit broader or opt-in modes. Standard dictionary-backed forms, including supported inflections, are allowed. Perfect results match the sounds from the last stressed vowel. Close results match the vowel pattern with small consonant differences (for example, *tickets* and *biscuits*). Theme can prioritize matching words or restrict matches to the theme; it does not add unrelated words to search. Pronunciation coverage is primarily U.S. English and not exhaustive.

The case-only list is derived from Princeton WordNet 3.0's database, with the license in `data/wordnet/LICENSE`. Rebuild with `python tools/build_case_lexicon.py /path/to/WordNet-3.0/dict > data/wordnet/case_only.txt`; upstream archive SHA-256: `640db279c949a88f61f851dd54ebbb22d003f8b90b85267042ef85a3781d3a52`.

## Recent searches
The most recent 12 searches stay on this device. Opening the app without a word in the link restores the last search and the selected results view. Select a recent search to run it again, or clear the list without touching saved lyrics or the Word bank.

## Run (server)
    python3 -m venv .venv && . .venv/bin/activate
    python build_index.py          # -> data/index.pkl
    WORKERS=4 python server.py 8765  # pre-fork workers, http://localhost:8765
API: `/api/rhymes?word=&syllables=1,2&pos=n,v,adj,adv&min_len=&max_len=&min_freq=&sort=score|freq|alpha|length&limit=`, `/api/suggest?q=`, `/api/health`

## Static build (GitHub Pages)
`python build_static.py` → `site/` (UI + 4 JSON data shards + in-browser engine `api-shim.js`, parity-tested against the Python engine).
`.github/workflows/pages.yml` builds and deploys it on push to `main` (Settings → Pages → Source: GitHub Actions).

## Tests
    pip install pytest playwright && python -m playwright install --with-deps chromium
    python -m pytest -v tests     # engine, API, UI (Playwright, 3 widths), static build parity
    python tests/stress.py         # 10k lookups + 2k HTTP @16 concurrency

## Installable app (PWA)
The static site ships `manifest.webmanifest`, icons (`static/icons/`, regenerate with `python tools/make_icons.py`), iOS meta tags and `sw.js`.
The service worker precaches the app shell + all data shards (works offline); its cache name is a content hash set by `build_static.py`, so each deploy installs a fresh cache and deletes the old one.

## Songwriting tools
- **Themed rhymes toggle**: pick one of 20 themes (love, heartbreak, night, ocean, city, …). On-theme rhymes are marked ✦ and listed first; "On-theme only" filters to them. Theme word sets (`data/themes.json`) are generated by `build_themes.py` from curated seed words expanded through full WordNet 3.0 (synonyms, hyponyms, meronyms, derivations, gloss words) plus inflections. API: `/api/themes`, `/api/rhymes?...&theme=love&theme_only=1`.
- **Line helper**: give the line to rhyme with and the start of your next line; it shows per-word syllables and stress (● stressed, ○ unstressed) and suggests endings that rhyme *and* bring your line to the same syllable count (falls back to any length). API: `/api/line?prev=&line=&theme=`.
- **Lyrics pad**: a notebook-style editor with live per-line syllable counts, rhyme-scheme letters (solid = perfect/repeat, dashed = near rhyme; letters restart each stanza), internal rhyme pairs, optional possible line-ending rhyme combinations (separate verified sound groups, including alternate readings), autosave to localStorage (`rhymer-pad`), copy/download/clear, and click-an-end-word to look up rhymes. API: `GET /api/analyze?text=` or `POST /api/analyze {"text": ...}`; opt in to grouped combinations with `combinations=1` or `"combinations": true`.
- **Word bank**: tap ★ on a rhyme, phrase, or AI line to save it on this device (`rhymer-bank`, separate from the lyrics). View, copy, remove, or insert it into the pad. Clearing the pad does not clear the bank.
- **Suno export**: **Copy for Suno** and **Suno file** copy or download the pad text unchanged, including tags you already wrote. Buttons insert `[Intro]`, `[Verse 1]`, `[Pre-Chorus]`, `[Chorus]`, `[Bridge]`, and `[Outro]` on their own lines. A line that is only a section tag is not a lyric line, so it does not get a scheme letter.
- **Multi-syllable** filters to perfect rhymes whose match is ×2 or ×3 or more (`matched_syllables`). Word syllables (how long the word is) stays a separate filter. API: `/api/rhymes?word=nation&min_match=2`.
- **Target scheme**: type or pick AABB, ABAB, ABCB, and so on (letters A–H, 2–8). The existing scheme letters stay. A line that fits its partner is marked; a mismatch says which end word should rhyme with which; an unpaired end word “still needs a rhyme.” API: `POST /api/analyze {"text","plan":"ABAB"}`.
All of these work in the static/offline PWA build too (same logic ported to `api-shim.js`, parity-tested).

## Related-rhyme API and data

The association tools support theme and developer APIs. The static Rhymes tab offers strict phonetic, broader sound and explicitly related-word modes.

How it works:

- **Data:** GloVe 6B 100d is concatenated with ConceptNet Numberbatch 19.08 (weighted 0.4/0.6) and reduced by PCA to 64 dims int8, covering 51.5k words. Each query uses the word vector plus half the mean of its top neighbours. Words common in lyrics get a boost.
- **Ranking:** score = association × rhyme quality. Rhyme quality uses the tier (perfect 1, near .85, slant .7, assonant .5 adjusted by the trailing vowel run and coda similarity) × a multi-syllable bonus. Proper nouns, function words and stem repeats are dropped.
- **Phrase bank:** `data/phrases.txt` has about 30k entries from three sources:
  - Wiktionary English idioms and phrases (CC BY-SA)
  - ConceptNet terms (CC BY-SA; used only as vectors, not shown)
  - a lyric-phrase list generated once with Workers AI
- **Build:** `build_phrases.py` and then `build_assoc.py` write `data/assoc/`, about 13 MB in total. Lazy loading keeps the static site light:
  - `vocab.json`
  - 32 query shards (`q-XX.bin`)
  - per-stressed-vowel candidate files (`g-V.bin`)
  - per-stressed-vowel phrase files (`p-V.*`)

  A search loads about 1 MB.
- **API:**
  - `GET /api/related?word=snow&limit=300&phrases=80`
  - `POST /api/verify {"word","items"}`
  - `GET /api/rhymes?word=snow&theme=related`
- **Pad:** the lyrics pad shows **rhyme density**, a Malmi et al.-style measure: the average longest vowel-sequence match of each word against the 15 words before it. Typical pop scores about 0.7–0.9; dense rap scores 1.1 and up.

## AI line writer (Cloudflare Worker)

`worker/` holds the `rhymer-ai` Worker, which runs Workers AI **`@cf/meta/llama-3.3-70b-instruct-fp8-fast`**.

Before a response is returned, the worker applies vocabulary and contextual-ending filters. These reduce certain errors but do not guarantee natural, relevant or correctly rhyming lines. The app independently ranks eligible returned candidates. A token has to be in the CMUdict/WordNet list (`worker/src/dict.js`, about 39k real words plus function words). A rhyme landing after a determiner or an adjective is dropped when WordNet says the last word is the wrong part of speech ("a soft bestow" is a verb in a noun slot) or when its zipf frequency is under 3.8 and an adjective was only there to set up the rhyme ("the frozen tow"; "tow" is 3.72, "woe" is 3.31, "glow" at 3.91 stays). A rare noun that is already in the previous line is kept. "let it go", "in the cold below", and "call someone for a tow" stay. The older scaffolds ("through the woe", "let it grow", "forest flow") stay rejected too. If fewer than three lines survive, the worker asks for one fresh batch and keeps the union. The in-browser verifier applies corresponding ending checks independently of cached worker responses; this is not a guarantee that all awkward candidates are detected. Invented slant spellings (`soo`, `forso`, `beho`, `kno`) never had a part of speech, so the app already hid them; the worker removes them too.

A brainstorm asks for about 40 items and caps the completion at 420 tokens. The previous prompt asked for about 100 items and 1400 tokens, which took about 18 seconds cold. The shorter call is the same kind of list, just not long enough to spend that long. It has not been timed on the live worker, because this change is not deployed.

For each request the app sends:
- the line
- its syllable count and stress pattern (DUM/da)
- the 10 strongest related true rhymes
- "echo" words for multi-syllable rhymes

How a request is processed:
1. The model writes 24 candidates. Its prompt asks for a songwriter / rap ghostwriter style: real end rhymes, multi-syllable echoes, internal rhymes, concrete images, no filler endings and no clichés.
2. In a second, cheap **editor pass**, the model rates each candidate 0–10 for sense and naturalness.
3. The local engine (`POST /api/rank_lines`, also ported to JS for the static site) scores the submitted candidate batch (up to 40) on a 0–100 rule-based scale. This is not a probability or proof of rhyme accuracy or lyric quality. The factors are:
   - end-rhyme tier on the stressed vowel
   - multi-syllable match
   - internal rhymes
   - syllable fit (±1)
   - fit with the topic
   - the editor's sense score
   - penalties for filler, dangling function words, a determiner in front of a non-noun, parroting the input's lead-in word, clichés, rare forced words, and repeated end words or near-duplicate lines
4. The app initially shows up to eight eligible ranked candidates with score badges. **More lines** first shows unused eligible candidates and, when needed, requests a new batch with an exclusion list.

Quota and caching:
- Worker AI pricing and quota depend on the configured provider account; this development build does not verify remaining quota or live request cost.
- Opt-in word brainstorms may use the seven-day edge cache and a device cache. Lyric suggestions use a POST body, not a URL query, and are not saved in the app’s AI response cache. The Worker in this repo does not cache lyric requests; this server-side change takes effect when that Worker is separately deployed.
- The worker restricts CORS to the Pages origin, rate-limits each IP to 20 a minute and 400 a day, and caps input sizes.
- A live opt-in quality check: `python tests/live_quality.py "walking through the falling snow"`.

Deploy:

```
cd worker && npx wrangler deploy      # needs CLOUDFLARE_API_TOKEN (Workers Scripts:Edit, Workers AI) + account
echo "https://rhymer-ai.<subdomain>.workers.dev" > URL   # build_static.py writes it into site/config.js
```

When the AI endpoint is unconfigured or unavailable, the AI writing controls report the failure and offer local rhyme suggestions when available. The Python server can proxy `/api/ai/lines` when `RHYMER_AI_URL` / `RHYMER_AI_KEY` are set. Worker tests: `cd worker && node --test test/`.


### Dictionary meanings

Enable **Show meanings** once to display a first definition directly beneath submitted word searches. Expand other senses or languages as needed. Meanings come from the [English Wiktionary dictionary endpoint](https://www.mediawiki.org/wiki/Wikimedia_REST_API#Wiktionary), attributed to the source entry and [CC BY-SA 4.0](https://en.wiktionary.org/wiki/Wiktionary:Copyrights); the app displays them as plain text rather than importing markup. Only a submitted headword goes to Wiktionary, not keystrokes, pasted lines, lyrics, or search history; recent definitions are cached in memory for the open page. Missing entries and unavailable service are distinguished. Rhyming still uses mainly U.S. English pronunciation data and works offline; dictionary coverage should not be interpreted as rhyme or accent coverage.


Use **Themed rhymes** to put related perfect and close rhymes first. Enable **Rhymes only** in that bar to narrow the list to words that also match the theme. Rhymes-only search does not add meaning-only associations or AI brainstorm words to its numbered results. Explicit related-word modes are separate. The Theme switch starts off on a new device; a saved setting is kept.
