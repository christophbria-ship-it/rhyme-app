# Songwriter release acceptance

**Decision — development only.** The main branch builds the regular application and a separate phone preview. Changes here are not automatically published. A public URL or a passing build cannot establish product acceptance. The requirements below remain open unless the specific behavior and test scope are stated. The test evidence applies to the GitHub Pages build. The Python server UI is a separate legacy interface.

| Directive | What is implemented | What still needs proof or work |
|---|---|---|
| 1. Rhyme engine | End, near, slant, family, half, additive, subtractive, identical, multi-syllable, assonance, consonance, beginning, alliteration, embedded, and stress-shift searches. Filters for single, double and triple endings. Cross-word and mosaic labels use matched phones spanning a word boundary. Internal pairs and hyphenated line-break checks live in the pad. | A broken word detector is only one part of broken rhyme. Compound and forced rhyme coverage, unmarked breaks, salience of internal phrase matches, and feminine versus unstressed classification need listening and writer tests. Exact phone agreement alone cannot establish usefulness. |
| 2. Vocabulary | CMUdict, WordNet, frequency and inflection data, expressions and generated query readings. Optional names and numbers spoken as integers or digits. | The index total includes estimates and non-result entries. Slang, profanity, historical, scientific, geographic, technical, medical, names, acronyms, contractions, uncommon and non-dictionary expressions have no exhaustive coverage test. No complete regional dictionaries. |
| 3. Sound matching | Phones, endings, stress, alternate final-word readings, simple elongation, common speech contractions, manual Read as, consonant adjustments and vowel mergers. | The sound options approximate individual features. American, British, Irish, Scottish, Australian, Canadian, New Zealand and Yorkshire accents have no independent dialect validation. Singing, rap, connected speech and reductions still need context and audio tests. |
| 4. Search controls | Slider, syllables, words, letters, word or phrase, personal lines, stress, onset and ending phones, pronunciation, accent features, frequency, part of speech, meter, genre, emotion, themes, common profanity. | Genre and emotion have limited term sets. Profanity is a blocklist. Unusual readings, filter interactions and continuous perceived strength need wider evaluation. |
| 5. Songwriter tools | Scheme, internal pairs, cadence, counts, repetition, multisyllable opportunities, synonyms by sense, matching against personal lines. No automatic lyric replacement. | No proof of preserved artistic intent or voice. Individual line comparisons skip unknown readings. The development pad analyzes up to 60,000 characters and 2,000 lines. Test worst-case songs on a physical device before release. Internal matching uses a 14-word neighborhood. |
| 6. Reference | One-tap details, phone groups, stress, pronunciation alternatives, native speech when present, WordNet definitions, usage examples when included, synonyms, antonyms, part of speech, reason and score. Separate rhyme, related and combined modes. | Dictionary coverage varies by form. Approximate syllable divisions and the device voice can differ from the chosen reading. Association vocabulary and example coverage are incomplete. |
| 7. Mobile | Session, unsent drafts, history, saves, collections, undo, copy, back navigation, offline shell, optional download for all built-in definitions and association files. | Physical Galaxy A16, keyboard obstruction, one-handed use, interruption, low storage, cache eviction, and upgrade behavior across installed browsers need device testing. Updates reuse verified optional files. Changed or missing files still need a download. |
| 8. Visual | Numbered single-column rows, cream and brown theme, larger text and night appearance. | Screen-reader, contrast across all states, motor access, zoom and extended-use fatigue still need assessment. |
| 9. Relevance | Phone comparison, stress, frequency, vocabulary boosts, matching meter, distinct result strings and sorted or batched results. | No blinded human relevance score. Common mode deliberately selects 30. Related words have a finite source vocabulary. Data errors and inflections can still yield poor results. |
| 10. Performance | Progressive web app, local index, incremental rendering, service worker, downloadable data and a local event report. | Initial results missed the two-second goal under throttling in the published revision. No final hardware, battery or long-session targets verified. Diagnostics are per-session, with no remote monitoring or full crash recovery. |
| 11. Competition | See the [comparison notes](songwriter-release.md) for the reference pages and limitations of the forget example. | No equivalent full-corpus comparison across the six named products. No substantiated superiority claim. |
| 12. Testing | Python and browser regressions, worker tests, reproducible index and sample audits. | Additional adversarial, disconnected, long-session and physical-device cases remain. Human judgments must be separated from mechanical suffix checks. |
| 13. Development | Changes isolated from main. Prior production revision retained. | No production update from this branch. Recheck the exact build and rollback procedure before a release. |
| 14. Acceptance | Engineering review and reproducible tests provide narrow evidence. | No signed-off evaluations from the requested writer, rapper, beginner, recording artist, accessibility, engineering, interface and everyday smartphone perspectives. |

## Reproduce

Build using Python 3.12 with the WordNet archive or network access. Run the Python suite and the worker suite as configured in the repository. Rebuild the production static site after the tests because the static test fixture sets a mock AI endpoint. Serve the site under a subpath on localhost. Run [the audit](../tools/audit-sounds.js) in its browser console. The audit checks every index key and a deterministic sample of 5,000 dictionary words. Missing exact keys, duplicate strings and mismatching suffixes are mechanical failures. A query returning zero results is recorded separately. The check cannot prove semantic correctness or song quality.

The device report displays only local timings and sanitized script locations. It never uploads lyrics or error reports. To test recovery, interrupt an offline download, reconnect, retry, disable networking and reload before opening a previously unused entry and association set.

## Development evidence

The dedicated static suite passed 23 tests in local Chromium 131. The worker suite passed 12 tests. The audit found 251,317 indexed entries, 58,054 eligible dictionary-backed terms for sampling, 5,000 sample searches, 4,591 nonempty searches, 160,927 exact results, zero duplicate strings, zero exact suffix disagreements and zero missing index keys. Fourteen readings contain no vowels. Eleven initially appeared to be missing because the checker sliced at position −1 when it found no vowel. The corrected audit uses the whole consonant sequence. The app also distinguishes consonant-only matches from perfect vowel rhymes.

The optional pack contained 103 files totaling 26,400,316 bytes before compression. The server returned a deliberate 503 for the Z dictionary file in one local browser test. The UI reported an incomplete download. A retry succeeded, and the file opened after disconnection and reload. This test covers a server error, not device storage exhaustion or sudden power loss.

### Follow-up after reviewing empty searches

Of 409 empty defaults, the 24 highest-frequency queries all produced suggestions at maximum flexibility. The sample included wonderful, poetry and district. A result at this setting may share only vowel or consonant structure and should not be counted as a verified close rhyme. Empty searches now offer an explicit control to widen the match. Loose scores incorporate consonant similarity and a ranking penalty for some spelling variants. This does not establish that every empty query has a useful answer. The 5,000-term audit was repeated with the same counts.

The local full suite passed 293 tests before the final ranking and empty-state change. The final static suite passed 24 tests including the new opt-in exploration case. The server stress run passed its configured thresholds. The automated checks cover the behaviors asserted in the tests only.


### Phone preview and subsequent development

The [phone preview](https://christophbria-ship-it.github.io/rhyme-app/phone/) uses separate local storage keys, service worker cache names and a distinct manifest. The preview source is under phone/ on main. Preserve the manual save promotion and retention tests from 16ffb04 when integrating future changes. Download a backup before clearing browser storage. Device-local copies share the origin storage quota.

The next development changes group repeated multisyllabic endings by sound within a stanza, label the 27th distinct rhyme AA instead of collapsing everything after Z, include late words in density, offer first-letter corrections and let the writer widen sparse results voluntarily. A 342-line song test checks the final pair and unchanged text. A separate 1,002-line local check found the final motion/ocean pair. These are functional checks, not measurements on a physical phone. The legacy Python server does not include these changes.

### Storage failure checks

Development handles denied reads and quota failures in the editor, history, preferences, collections and word bank. A warning explains when changes exist only in the active tab. Download lyrics before leaving that tab. If a key was unreadable when opened, writes to that key stay in memory for the rest of the session to avoid replacing an unseen saved draft. A quota failure can recover on the next successful edit.

The two storage tests simulate browser exceptions, confirm that search and scheme analysis still run, check the exact downloaded text and force both clipboard methods to fail. They also verify that a restored storage permission cannot overwrite an unseen draft, while a subsequent edit after a quota failure persists. Actual Android storage eviction and process termination still require device testing.

### Interrupted phrase downloads

The static development app starts the phrase download alongside dictionary loading. Words, 30 common rhymes, personal lyric lines and related-only searches can proceed independently. A search that needs phrases waits up to four seconds for the pending fetch before falling back to available words. The background request also has a 30-second timeout. These limits apply to the download, not total startup time. Slow networks can still require a retry.

Search again after an error to fetch a fresh copy. Simulated timeouts, HTTP 503 responses and malformed data exercise the retry path in tests/test_static.py. Two concurrent searches should share a single download. The tests require “regret” to remain available and “never met” to reappear after recovery without reloading the page.

### Best match ranking and repeated phrase endings

Best match now varies the final words of equally strong results within each block of 20. This bounds the adjustment so a useful phrase cannot move behind hundreds of single words. An equally good standalone ending can lead its group unless a phrase matches more syllables or fits the stress pattern better. Short forms without a documented part of speech and some trailing-apostrophe fragments receive a ranking penalty. They remain searchable. Other sort modes keep their selected primary order. The 30 common words view uses its own frequency ranking.

Compared with a622499 on the same deterministic 5,000 searches, all result strings and their strengths were retained. Among 3,439 searches with at least ten results, 631 showed more distinct final words in the first ten and none showed fewer. The number with ten distinct final words went from 2,593 to 3,145. The audit counts the final space-delimited word, so hyphenated words count as single terms. This measures repetition, not musical quality or the diversity of sounds.

In separate local Chromium runs on the same sample, warm search time excluding rendering went from 2.1 to 2.2 ms at the median and 8.1 to 8.5 ms at the 95th percentile. Timing varies by environment. This is not a physical handset benchmark. Use tools/audit-sounds.js to reproduce the counts.

### Browser Back and Forward

Within the current page, each submitted search has its own filter, pronunciation, view, drawer, expanded results and scroll snapshot. Clearing a submitted query leaves a Back entry. Browser history state contains just an identifier, while the URL retains the submitted query as before. Search navigation leaves current lyrics, line helper drafts, text size and night mode alone.

The prior implementation returned to “forget” with the “Phrases” filter from “night” and lost the expanded “regret” row. Tests cover mobile Back and Forward, clearing before a new search and restoring an expanded result beyond the first 32 rows while offline. Older visit snapshots are held in page memory. Reload or browser process eviction can discard them. The current session still uses device storage when available. Physical Android Back gestures and keyboard interactions require device checks.

### Accent search performance

The development engine uses the existing vowel index for default accent searches and filters impossible final sounds before applying pronunciation rules. Very loose searches, consonance and other broad modes can still scan the vocabulary. No extra dictionary download is required.

Two local Chromium comparisons against 05fd805 each returned the same ordered words, rhyme strengths, types, scores and candidate pronunciations across 168 searches (40,745 rows per run). Timings cover the 119 default-range cases per run, after loading the dictionary and excluding rendering. Median engine times changed from 393.8 to 40.8 ms and from 348.3 to 42.1 ms. The 95th percentiles changed from 672.6 to 110.9 ms and from 682.3 to 132.7 ms. The 100 ms target remains open for slower searches and physical handsets.

For each of Merged, Nonrhotic, Flap, North, PinPen, Cluster and Sung, the timed terms were night, caught, singing, forget, love, beautiful, better yet, world, month, orange, pin, letter, you, lost, water, internet and rhythm. The remaining comparisons per accent used her at range 0, below in Assonance, silver at 46, running in Phrases, shh at 24, yesterday at 26 and right with names included. The previous algorithm ran first for each pair. Agreement demonstrates consistency with that version, not the authenticity of a regional accent.

### Rhyme flexibility boundaries

The slider runs from 0 (exact) to 100 (creative). For end rhymes the minimum strength is 100 minus the slider position. With 98 sample terms on 8900473, slider position 52 omitted 53,454 qualifying half-rhyme results across queries compared with filtering each full creative list at strength 48. This counts query/result pairs, not unique dictionary entries. The old default also missed “break the internet” for “forget”.

Candidate retrieval now shares thresholds with scoring. Weak vowel shifts enter at position 16, secondary stress at 18 and half rhymes at 52. An unstressed ending that requires shifting stress, such as “close season” for “sun”, is scored 55 instead of 82 to separate it from syllables that already carry secondary stress. This is an editorial ranking choice, not a listener rating.

The browser test checks both sides of each boundary, comparing returned words and scores with the filtered maximum-flexibility results. This is a consistency test, not proof that all possible rhymes appear. The standard 5,000-query audit returned 4,592 nonempty defaults and 160,927 exact rows with no duplicate strings or exact suffix disagreements. The number of searches with ten distinct final words at the top decreased from 3,145 to 3,140, while searches with at least ten results grew from 3,439 to 3,453.

### Mobile punctuation in lyrics · 2026-12-15

The pad used to count “I’m sure we can’t” as six syllables and rhyme on “t”. The static and Python analyzers now recognize curly and modifier apostrophes and typographic or nonbreaking hyphens. They retain the original words for display and use ASCII punctuation for dictionary lookups. Em dashes still separate words.

The 360 × 800 Chromium regression goes offline after loading, checks four syllables and the ending “can't”, verifies the AABB scheme across mixed punctuation and compares saved lyrics with the original. Two local passes of 14 tests succeeded. Both 5,000-query audits matched the prior 4,592 nonempty searches and 160,927 exact matches with no duplicates or exact-key mismatches. Actual Galaxy keyboard input and dialect accuracy remain unverified.

### Phone autocomplete and direct lookups · 2026-12-15

Both don’ and don' used to produce an empty verified suggestion list. When the prefix contains an apostrophe, autocomplete now also accepts common contractions with dictionary pronunciations, frequency of at least 4.5 and no case-only flag. The ordinary result filter is unchanged. Rhyme, related, verification and suggestion lookups fold the same mobile punctuation as lyric analysis. This covers the server UI and static API. The static sound search already understood curly apostrophes.

Two local passes each covered 127 Python tests and nine Chromium tests including offline tap and keyboard acceptance at 360 × 800. Two separate server UI passes found 69 results for can’t, 90 for weʼll and 65 for well‑known under default filters. Counts measure retrieval only. Physical keyboard and screen reader behavior still need handset testing.

### Offline data across updates · 2026-12-15

A simulated version change previously discarded all 103 optional files (26,400,316 uncompressed bytes) and removed a separate cache under another path. Installation now copies matching files from prior caches identified by this scope's manifest URL. It checks the actual byte count and SHA-256 against the incoming manifest one file at a time. Cleanup follows successful installation. Upgrades temporarily require space for both versions.

Local Chromium retained all 103 files in a clean update. Two runs with one missing and one same-size corrupted file retained exactly 101, preserved the other scope and opened WordNet and related words offline. Six browser tests passed twice. Two separate simulated quota exceptions during copying left the prior version usable offline. These simulations do not cover physical storage eviction or a browser killing the worker mid-update.

### Long lyric search performance · 2026-12-15

Sound search builds the phone prefix once, compares suffixes backwards and reuses query vowels and pronunciation comparisons across candidates. The regression checks full readings for a long input ending in “read”, unknown final words, bounded phone processing and stable ranking across repeated prefixes.

Local Chromium, loaded index, default SoundSearch.run after one “forget” query. Repeating “walking through the falling snow ” 600 times and appending “forget” produced 19,806 characters. Two passes took 2,172.3 and 2,463.1 ms before, 85.9 and 93.7 ms after. All 275 rows kept their order. Across 12 inputs and settings, fingerprints of readings, missing words and ranked row fields matched in both passes. Each of two passes covered 15 browser tests and a 5,000-query audit. Both audits reported 4,592 nonempty queries, 160,927 exact matches, zero duplicates and zero exact-key mismatches. Timings exclude rendering, keyboard and startup. They do not establish Galaxy A16 performance or a universal 100 ms bound.

### Quoted searches and spoken contractions · 2026-12-15

Single quotation marks previously turned all 16 difficult search terms into unknown endings. For example, ‘forget’ returned zero results versus 275 without quotes. Static sound search now distinguishes closing quotes from dictionary apostrophes, recognizes initial elisions such as ’em and ’cause, and keeps the middle syllable of rock ’n’ roll. The input and displayed personal lines retain their punctuation. Ambiguous straight opening apostrophes before a known elision at the start of a longer phrase favor the elision. Read as remains available to override it.

Two local Chromium passes each covered 11 tests. Offline comparisons found identical readings and ranked word, classification, strength and score fields across 21 curly-quoted and plain inputs, including all 16 directive terms. Each 5,000-search audit retained 4,592 nonempty searches, 160,927 exact rows, zero duplicate rows and zero exact-key mismatches. These checks cover static sound search, not every transcription convention or physical keyboard.

### Spoken numbers in lyrics · 2026-12-15

The pad previously ignored standalone numbers, treated number-only lines as stanza breaks and ended “Wait till 8” on “till”. Search and analysis now use the same English readings for integers, comma-grouped thousands and decimal fractions. Leading zeros and strings longer than 12 digits use individual digits. The source line stays intact. Years use ordinary cardinal readings. Dates, times, ordinals, currencies and alternative performances need explicit wording for precise meter.

Two local passes each covered 182 Python tests and 17 Chromium tests. The offline pad at 360 × 800 preserved the original draft and recognized AABBCC for 8/late, 21/sun and 007/heaven. The line helper counted three syllables for “Wait till 8”. Two seeded comparisons of the JavaScript and Python expansion functions agreed on 11,009 inputs each. Agreement measures consistency, not intended delivery.

### Held notes in sound search · 2026-12-15

The old resolver shortened ordinary doubled letters alongside held notes. It lost fall, freedom and goodbye when written faaaall, freedoooom and goooodbyeee. Static search now checks only runs of three or more, preserves exact dictionary entries, and looks up possible single and double spellings using sorted dictionary prefixes. Frequency selects a default. Eligible alternatives for a single alphabetic input have Read as buttons. The query stays as typed. In phrases, use the manual Read as field for other interpretations.

Synthetic check in local Chromium. Select the 5,000 most frequent verified alphabetic words of at least three letters containing a/e/i/o/u, breaking ties alphabetically. Replace the first vowel with four copies. Original spellings recovered by default rose from 4,188 to 4,989 and missing readings fell from 433 to zero. Both final passes offered the original as an alternative for the remaining 11, including met/meet and too/to. This tests spelling recovery, not human intent or singing accuracy. Two passes of 12 browser tests included offline touch selection. Both regular 5,000-search audits retained 4,592 nonempty results, 160,927 exact rows, zero duplicate rows and zero exact-key mismatches.

### Held notes in pad and line tools · 2026-12-15

The pad previously counted five syllables in “Say goooodbyeee” and missed the rhyme with “sky”. The browser now shares the held-note resolver between search, analysis, line help and ranking. Python uses the same prefix and frequency rules. The six-line offline fixture changed from AABCDE to AABBCC with three syllables per line and the saved text unchanged.

Two local passes each covered 182 Python tests and 19 Chromium tests. On the prior 5,000-word sample, repeating the first vowel four times and separately the last vowel five times gave 10,000 comparisons. Browser search, pad analysis and Python word analysis agreed on the normalized ending in all cases. This measures consistency. Ambiguous spellings still use the frequency default in the pad and may differ from the writer's intent.

### 2026-12-15 — Repeated phrase endings across ranking windows

On 4ac290e the first 65 best matches for “underground” all ended in “around”. The new 360 × 800 regression failed there. The revised static search keeps “come around” first and includes “common ground” and “safe and sound” among ten distinct endings. For repeated phrases in the first ten, best-match end rhyme can now look beyond the local window for an unseen ending with equal strength, at least as many matched syllables and a score within six points below the original. Displaced phrases remain available in order. Explicit alternative sorts are unchanged.

Two Chromium passes each passed 13 focused tests. Two comparisons against 4ac290e on the same 5,000 default searches retained every result, every word's strength and each rank's strength. Of 3,453 searches with ten or more results, 67 gained distinct final words in the first ten and none lost any. Searches with ten different endings increased from 3,140 to 3,178. Both audits reported 160,927 exact matches with zero exact-key mismatches and zero duplicates. These counts measure variety and consistency, not artistic preference or physical handset performance.

### 2026-12-15 — Offline copy and repeated taps

On 228d43b, tapping Copy twice 150 ms apart left a checkmark in place of the icon after both timers expired. Missing clipboard access produced “Error” without selecting the rhyme. Saved words could fail silently and suggested lines could report success after a failed fallback.

Static results, saved items and line suggestions now share one status region and keep their controls intact. When the modern API fails, the fallback selects the exact text without badges or syllable counts and checks the copy command's return value. On failure the selection remains available with manual copy guidance. The lyrics editor retains its separate selection handling.

Two local passes each passed ten Chromium cases including offline touch retries at 360 × 800, blocked and full storage, search, navigation, and mocked line suggestions. Separate clipboard readbacks twice confirmed result, saved word, mocked line and fallback word contents. Manual selection was checked with both APIs blocked. Physical Android clipboard menus and TalkBack announcements remain unverified.

The first CI pass on 462694e caught three missing inline “Copied ✓” confirmations in the server line writer. Restored inline feedback alongside the shared status, clearing it before subsequent attempts. The unchanged server line-writer test then passed twice at mobile, tablet and desktop widths locally. Both static passes again passed all ten cases, plus repeated line copy and reset checks.

### 2026-12-15 — Recovering earlier lyric edits offline

At 20e6ce9, replacing a chorus and typing one character made the original unreachable with the pad's Undo button. The development pad now has independent Undo and Redo controls. It groups nearby keystrokes, restores selection and scroll, reruns analysis and autosaves restored text. Starting a different edit discards the redo path. History stays in the open page and is limited per direction to 40 entries and 600,000 UTF-16 units, always allowing one previous edit. Reload restores the saved text only.

Two local Chromium passes each covered 13 cases, including offline touch edits, tags, confirmed clear, autosave, search drafts, blocked storage and navigation. A search history naming conflict detected during development was corrected before both passes. Layout checks covered 320, 360, 640 and 768 CSS pixels. Two further runs each cycled 40 undo/redo steps at 100 characters and 10 at 60,000 characters after 55 changes, then confirmed restored text survived reload. Physical keyboard composition and Android memory pressure still need handset testing.

### 2026-12-15 — Beginning sounds and alliteration

At 40ebdcd the initial sound filter compared raw dictionary readings with an accent-adjusted query. The offline regression failed for “in” / “end” with PinPen. Beginning and Alliteration now build a shared index on demand, retaining stress and following nasal context for the accent rules. Individual pronunciations still receive the complete adjustment. Repeated query token joins and unnecessary scoring of unrelated onsets were removed.

Two runs of 13 focused Chromium tests passed. Both comparisons against 40ebdcd kept 60 default ranked lists unchanged and recovered 2,468 result occurrences across 42 accent searches without losing or changing existing matches. Applying the accent to each reading in the previous full scan gave identical ranked results across all 84,478 rows of those 42 searches. These checks measure consistency with the software rules, not dialect authenticity.

Two local browser runs timed the engine after app startup on love, light, street, flow, bring, time, beautiful, sing, forget, silver, night and walking. Beginning medians fell from 127/137 ms to 48/55 ms including index construction on the first query. Alliteration followed with medians down from 118/104.5 ms to 36/29.5 ms. Beginning still peaked at 109/113 ms. These are browser measurements without rendering or physical Galaxy A16 validation.

### 2026-12-15 — Multisyllable phrase recall and personal lines

On 35f2eda, “never met” and “better yet” had the same final three vowels EH ER EH, but only the last vowel was part of the uninterrupted matching phone suffix. Strict ×2 correctly returned no matches. Of 12 phrase queries, 10 had no strict ×2 result. A separate comparison of their ending vowels found candidates for all 12. The development Multi-syllable control now offers two or three matching ending vowels independently of the strict options. This counts consecutive vowels from the end, ignoring intervening consonants and stress. Cadence is a separate filter. The result must still pass the selected search mode and strength threshold. No changes to scoring or default retrieval were needed.

Three local passes each ran 16 focused tests and an additional pair of tests covering the phrase and personal-line cases. At 360 × 800 offline, “never met” with three ending vowels returned “better yet” with its vowel sequence, and the selection survived reload. The lyric “I need a pen” found “We need a pin” only with the pin/pen adjustment in the fixture. Two misspellings suggested “forget” without supplying invented matches. Three before/after runs using the audit's deterministic 5,000 words each retained 443,653 default rows with no differences in word order, type, score or strength. Human assessment of delivery, actual handset behavior, and exhaustive regional coverage remain open.

### Shared-runner stress follow-up for 4935592

Both [GitHub Actions attempts](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/49705115155) passed all 322 pytest cases. The first attempt failed the separate server stress test at 213.94 ms cold HTTP p99 for 2,000 requests at concurrency 16. The unchanged rerun passed at 50.11 ms. The 200 ms threshold stayed fixed. Cause is unconfirmed. Keep 17.6 open until the variance is understood. This is separate from local browser search performance.

### 2026-12-15 — Stress, alternate readings and empty vowel sequences

On 7ac2ab4, “the” returned a fully unstressed reading of “inquiry” as perfect and masculine, with the unrelated primary reading listed first. The rhyme panel now puts the matched reading next to its stress sequence and separates other readings. Unstressed-only end matches are available at the existing weak-vowel threshold (84, flexibility 16) instead of receiving 100. This is a ranking choice, not a measured probability. Exact stress labels distinguish a stressed final vowel (night/light) from a stressed vowel followed by unstressed syllables (river/liver). The latter also retains its double label. See the [Poetry Foundation rhyme glossary](https://www.poetryfoundation.org/education/glossary/Rhyme). Secondary stress in performance still needs review.

Previously “hm” returned “mm” and “fs” as assonance by comparing two empty vowel sequences. Three offline UI passes covered fs, hm, hmm, hmmm, mm, sh, shh, ths, hms, mms, mm's, tasc, hmms and hm's. Each selected consonant-only reading produced no vowel matches, explained why and suggested consonant searches. Selecting the vowel reading of fs cleared the warning.

Three fresh local Chromium runs each passed 18 focused tests. Three comparisons with 7ac2ab4 using the same 5,000 default searches found six changed lists (a, good, ratchet, will, can, inquiry). Nine previously top-strength matches lacked a stressed anchor, now zero. No other result changed type, strength or score. No words were lost, added or duplicated. Neither physical Android nor human interpretation of delivery was tested.

### 2026-12-15 — Overlapping rhyme classifications

On 6633be8, “ice cream” and “I scream” matched both syllables but only appeared under Identical. Conversely, “my prayer” and “the player” were labeled Cross-word or Mosaic depending on search direction even though the two matched syllables fit inside each final word. The engine had used the first dictionary pronunciation of “prayer” instead of the selected two-syllable reading.

In the static app, Compound now selects either direction of an exact multisyllable span. Cross-word checks the performed search, Mosaic checks the result, and both can apply simultaneously. The controls preserve Identical as a separate way to find homophones. Expanded details state which side crosses a boundary. Performed queries and personal lines retain the final word offset during pronunciation resolution. For indexed expressions without offsets, the engine compares the suffix with dictionary readings ignoring stress digits and uses the longest plausible final syllable count when ambiguous. Additional human review is needed for reductions and intentional stress shifts.

Three fresh local browser runs each passed 19 focused cases. Three additional offline runs passed the expanded boundary test including both prayer/player directions. Three comparisons using the deterministic 5,000 default queries each preserved all 443,653 rows in order with identical scores, strengths and primary classifications. That sample tests default single-word retrieval. The paired lyric tests exercise the changed behavior. Physical Android remains untested.

### 2026-12-15 — Search preference and empty result review

On 51c4787, selecting Hide common profanity still allowed “ass” and “hard-ass” for grass, “horseshit” for hit, “dickhead” for head and “fuck” as a spelling suggestion for fuk. Static search now uses one token check on results, corrections, prefix suggestions and optional held-word buttons. Disabling the option restores unrestricted suggestions. Three fresh local Chromium runs passed 20 focused cases each. The new offline touch test toggles off/on/off at 360 × 800, checks dictionary, class, cockpit and other controls, preserves typed text and checks horizontal fit. The list is lexical and may hide innocent senses. It does not sanitize definitions, history, saved lyrics or other tools. Prefix filtering can leave fewer than eight suggestions. Three 5,000-query comparisons with 51c4787 each matched all 443,653 default rows by word, order, strength, score and type.

The earlier investigation sampled 24 frequent empty searches. Three offline passes now used every empty default from the audit-sounds.js sequence (verified words at i × 5279 modulo eligible count). All 408 had vowel readings. Allowing names at the default setting recovered 16, overlapping the flexibility experiment. Independently, range 46 recovered 331 and range 100 recovered another 69. Examples at 46 include weaknesses / geniuses and pharmacist / pharmacists. A returned result alone gives no assurance of songwriting value.

Three further offline passes found the same eight queries empty even at 100 with names, the v2 filter, Assonance or Consonance tested separately. Comparing the last two vowel phones across all verified dictionary readings after removing stress digits and excluding the query found unwaveringly (1,216 other words), sorrowfully (2,653), mushrooming (102), intuitively (1,216), cumulatively (1,216), warmongering (888), caterwauling (774) and porterages (1,498). These are possible partial echoes only. The current v2 filter narrows existing matches and cannot retrieve these shorter suffixes by itself. Further review should prioritize agreement in final consonants and cadence before offering such matches. Main and its separate phone build were left unchanged.

### 2026-12-15 — Opt-in vowel echoes

Reproduced all eight P31 empty results on d55f474. A new Match option searches the final two vowel sounds and all consonants after the last vowel independently of the stressed ending. A shortcut appears for eligible empty end rhyme searches at maximum flexibility. The writer must opt in. A lazy index includes alternate dictionary readings and retains only one accent at a time. Longer matching phone runs and agreement in the final two stress positions improve rank. Strength stays below 100. The existing strict, assonance and ending vowel filters retain their original behavior.

Three offline Chromium passes each found 935 rows for unwaveringly, 2,083 for sorrowfully, 47 for mushrooming, 935 each for intuitively and cumulatively, 534 for warmongering, 283 for caterwauling and 232 for porterages. Independent scans grouped all verified word pronunciations by their last two vowel codes (stress digits removed regardless of stress level) and trailing consonants. No eligible word other than the query was missing. The total includes expressions and counts separate searches independently. Examples among leading results include intuitively / inquisitively and warmongering / lingering. Shared sounds can yield weak choices such as mushrooming / shuffling. These counts measure retrieval, not artistic suitability.

Three fresh local browser runs passed 22 cases each, including offline 360 × 800 touch navigation, row explanations, no horizontal overflow, all returned signatures, lyric lines, one-vowel and vowel-free controls and switching to Nonrhotic and back. Three comparisons against d55f474 each matched all 443,653 default rows across 5,000 queries in word, order, score, strength and type. After loading the app and index data, the first echo call took 180, 140 and 171 ms respectively including building its own index. Subsequent calls across the remaining seven words took 11–38 ms excluding rendering. First use exceeds the 100 ms target here. No physical handset measurement. Main and phone preview remain separate.

### 2026-12-15 — Reusing vowel pairs across accents

On 11e90cd, every accent switch rebuilt the echo index from all dictionary pronunciations and each search visited every expression. The static search now indexes the original last two vowels lazily for words and phrases separately. It considers possible source vowels for each merger, then verifies adjusted readings and final consonants before scoring. Changing accents retains the same indexes. A new 360 × 800 offline Chromium regression switches six adjustments on and off, covering words, expressions, duplicates and restoration of the original order.

Three fresh local Chromium runs per version at 375 × 812, offline after loading forget, timed SoundSearch.run for warmongering with performance.now, excluding rendering. First lookup took 176, 143 and 110 ms before and 76, 55 and 59 ms after. The next eight calls switched through Nonrhotic, North, PinPen, Merged, Cluster, Sung, Flap and back to the original. They took 120–270 ms before and 4–34 ms after. In separate paired runs the increase in Chromium used JS heap after the sequence, forcing garbage collection before each reading, fell from 1,415,492 / 1,456,260 / 1,405,148 bytes to 838,488 / 1,080,052 / 837,356 bytes. These are noisy heap deltas including other browser activity. Peak memory, physical device performance and battery impact remain unverified.

Each of three comparisons checked the same nine settings over the eight P31 words plus running, income, forget, payment, again, better yet, morning, beautiful, underground, yesterday, behind and weekend. All 85,869 echo rows matched in order, word, raw pronunciation, type, score and strength. Three further comparisons matched all 443,653 default rows by word, order, type, strength and score on the deterministic 5,000 queries. Three focused browser passes each passed 23 cases. The timing sample does not establish the general mobile latency goal. Main and its phone preview were inspected read-only.

### 2026-12-16 — Saved words and collection recovery

On 27f7dfe, saving regret as Song, adding debt, replacing Song and pressing Undo removed debt from the working bank while leaving the replacement in Song. Each tab also saved its whole original list of collections, risking loss of another tab's additions. The development build now keeps separate one-step undo/redo for bank edits and collection saves. It rechecks the affected snapshot before applying a change, preserves unrelated collections, refreshes on storage events and reports conflicts. Invalid collection data blocks writes without preventing search startup. A live status identifies tab-only saves.

Three local Chromium runs each passed 26 focused cases. The new 360 × 800 touch case goes offline after loading. It checks creation, undo, redo, replacement cancellation and confirmation, restoration without editing working words, loading, word undo/redo, a 64-character unbroken name, changed snapshots and malformed storage. Three separate 320 × 640 two-tab passes checked propagation, undo of one collection while retaining another, stale bank undo rejection, loading and persistence after reconnecting and refreshing. Each pass also ran the existing blocked and full storage editor regressions. Three more runs each covered denied storage and quota failure for offline collection creation, warnings, undo and redo.

Undo history is local to the current page and does not persist after reload. Browser storage has no atomic check-and-write across tabs. The tests cover ordered edits, not precisely simultaneous writes or recovery from conflicting pending tab-only changes. Physical Galaxy A16 behavior remains unverified. Main and its phone preview were left unchanged.

### 2026-12-16 — Common sorting and ranking explanations

On 226a75b, Best match, A–Z, syllables and popularity in 30 common rhymes all began get, let, set, yet. The view re-sorted after the engine had applied the writer's choice. It now selects a stable shortlist by strength and frequency and displays those entries in engine order. For forget, Best match now starts upset and regret, A–Z starts bet and brunette, and popularity starts get and let. Full results remain available. Expanded sound results offer How this ranks, with active additions and deductions from the same calculation used to sort, plus an explanation of exact priority and ending variety. Best match points can exceed 100. Sound strength remains separate.

Three offline runs for forget at flexibility 100 gave the same ranks among all results. Upset (1) and regret (2) share both stressed EH T and the weak–strong meter. The frequency bonus breaks their tie. Better yet (34), cigarette (38) and never met (39) also share ER before EH with one reading of forget. Place your bet (41), heavy debt (50), silhouette (66) and breaking a sweat (79) match the stressed ending but differ in earlier vowels or rhythm. All nine score 100 for sound. Frequency, phrase cost and variation among equally strong endings affect their exact order. Something I said (144) keeps primary EH but ends in voiced D instead of T, scoring 89. Internet (235) keeps EH T and an earlier ER, with secondary stress on EH, scoring 82. The latter could work better when performed with a stronger last beat. The evaluation supports separating the first nine from the two less exact readings. The relative preference between the last two remains delivery dependent.

Three fresh local Chromium passes each passed 27 cases including offline touch checks at 360 × 800 for all six sorts, consistent shortlist, numbering, expanded point details, horizontal fit, the eleven example strengths and the Rock bonus for night against light. Three deterministic 5,000-query comparisons each preserved 443,653 default rows in word, rank, type, strength and score. The unrounded factor sums matched scores within 1e-8. This verifies arithmetic and observed behavior, not subjective quality or physical handset readiness. Main and the phone preview were left unchanged.

### 2026-12-16 — Reduced stress in both directions

On 404ae20, can / fun, will / skull and and / fund received 82 in the forward direction and 55 in reverse. The shifted vowel was weak on one side in both directions. The engine only checked reduction on the result side. It also allowed a secondary ending to match a fully reduced result at 82, as in amateur / leer. Both paths now use 55 for shifts requiring a weak vowel to take stress. The row details distinguish that adjustment from leaning on an existing secondary beat. The original 82 and 55 thresholds remain unchanged.

Three local Chromium passes each passed 28 focused cases. The new offline 360 × 800 regression checks the reading selector, explanation, layout and both directions at flexibility 44, 45 and 100. Forget / internet retains 82 in both directions at 18 and drops out at 17. Amphorae / inquiry still qualifies at 82 using an alternate reading with stress. These are tests against dictionary entries, not independent validation of each pronunciation.

Three comparisons with the prior build used the same 5,000 deterministic queries each. Default rows fell from 443,653 to 443,381 across 42 changed lists. All 272 omitted rows were recovered as reduced shifts at flexibility 100. Another 25 retained entries changed reading or scoring details. Each affected prior entry was an 82-point shift or secondary match with an entirely unstressed reading on at least one side.

Three separate offline passes each compared internet and something I said at maximum flexibility for forget, never forget, regret, upset, better yet and heavy debt under the original reading and all seven adjustments. All 48 settings scored the voiced coda change at 89 and the secondary landing at 82. The current controls do not model deliberately accenting the last syllable of internet. This comparison alone does not justify reversing the weights. No physical phone test or publication. Main and the separate phone preview remain untouched.

### 2026-12-16 — Performing a final secondary beat

P36 found that changing sound adjustments alone never let a writer favor the final beat of internet over the voiced consonant change in something I said. On 4fcc2c9, internet was absent at flexibility 6 even with a requested emphasis flag. A new optional end rhyme control now favors a matching final vowel and coda when both final syllables carry stress and one carries secondary stress. The eligible 82-point match becomes 94, above the 89-point consonant change and below 100. This is a ranking choice for an explicitly requested delivery. Dictionary phones, default weights and words in the lyric pad do not change. Expanded results say which side needs emphasis.

Three fresh Chromium passes each passed 29 focused cases. The new 360 × 800 offline regression checks the switch, label and explanation, both directions, expression and lyric matches, slider positions 5 and 6, reduced vowels, and restoration of ordinary ordering. Three 5,000-query comparisons each preserved all 443,381 default rows by word, order, type, score and strength, with matching point totals.

Three runs each compared forget, never forget, regret, upset, better yet and heavy debt across the ordinary reading and seven sound adjustments at flexibility 24. In all 48 cases per pass, something I said ranked higher under ordinary delivery. Internet ranked higher with final emphasis and stayed behind every 100-point result. A separate three-pass check added internet, yesterday, butterfly, ground, can, day, sun, amateur, will and inquiry for 128 combinations per pass. Across 14,087 emphasized rows per pass, every row matched at least one ending syllable and had final secondary stress on at least one side. No cutoff discrepancies appeared between flexibility 6 and the eligible subset of 24. No listener ratings, recording analysis or physical phone measurements were collected. Main and the separate phone preview remain untouched.

### 2026-12-16 — Song limits and incomplete pronunciations

On 3171eeb, the pad reported three matching syllables between “never met zzzqx” and “never met” because it skipped the unknown final token. The scanner now uses the contiguous known suffix within its five-word window and marks estimated word counts in the analysis notes. A missing token before motion still allows a two-syllable link to ocean. The scheme and density engines can still use estimated readings.

After two valid lines, submitting 60,001 characters or 2,001 lines previously left both old line rows and four previous word choices visible below the limit warning. A failed analysis now clears derived rows, internal matches, cadence, links and alternatives while retaining the draft. Editing also invalidates outstanding requests immediately. In three paired offline tests, delaying the response to motion / ocean until after an edit to “new light” briefly displayed ocean on all three old runs and none of the new ones.

Three fresh local Chromium passes each passed 31 cases including offline 360 × 800 touch tests. A 2,000-line sample of 60,000 ASCII characters returned 12,000 words and 12,000 syllables, 1,999 occurrences of night and no horizontal overflow. Both overflows preserved the full editor and local storage value and the next valid input restored analysis. Three additional direct input and analysis measurements at 360 × 800 took 170, 204 and 184 ms at the combined limit, excluding the debounce delay and subsequent paint. This synthetic repeated stanza does not measure physical phone latency or realistic song diversity. Character limits use JavaScript string length. Main and the separate phone preview remain unchanged.

### 2026-12-16 — P39 · Evidence for lyric matches and consistent stanza sounds

At c0fcd96, zzqxnight followed by light produced AA and density 1. Reversing them did too. Estimated zzzqwalking followed by talking scored 2. The suffix fallback borrowed real pronunciation data from a different word. The pad now shows ? for unknown stress and preserves an estimated syllable count. Borrowed and generated readings cannot establish a rhyme. They occupy a position in the density window and interrupt consecutive vowel runs. These examples now give AB and zero. Repeating the same unknown spelling gives AA marked repeat, with zero density. Night and light retain AA and 1.

Seed / read / red, read / red / seed, bow / now / show and wind / mind / sinned previously returned AAA. Each group accumulated every reading, even after one had been ruled out. Both engines now keep only compatible families and their exact endings. These sequences give AAB. A new stanza can choose a different reading. Python also follows the static Z to AA transition instead of merging all later groups under Z.

Three passes on the combined changes each passed 182 Python tests (5.97, 5.63 and 7.67 seconds across the runs, one pytest deprecation warning each), 31 focused Chromium regressions and six browser tests covering the two new cases, songwriting parity, punctuation, spoken numbers and held notes. New coverage includes offline 360 × 740 editing, seven density examples, eight planned stanza comparisons including the 27th label and recovery to known readings. An intermediate runner read a partially appended test file and failed to parse it. All counts above use fresh runs after the file was complete.

In three Python sweeps, for each eligible alphabetic multi-reading word with at least three letters, take the first single-key example for each exact ending from the same normalized dictionary subset, excluding generated readings. Select two different families where available. Place the ambiguous word first or second in both orders. All 8,192 triples per sweep gave AAB with a perfect second line. This tests consistency against the index, not independent pronunciation accuracy. Three separate word checks covered 117,493 dictionary, 13,899 derived and 102,382 generated alphabetic entries, excluding 489 normalized forms. With 14 intervening unknowns between night and light density was 0.067, with 15 it was zero. The initial audit expected two decimal places and was corrected to the engine's three.

The conservative rule can miss real rhymes for generated vocabulary. Grouping is greedy and cadence and density still use first readings for known words. Server length limits, human listening and Galaxy A16 verification remain open. No change to the published site or phone preview.

### 2026-12-16 — P40 · Full songs, target schemes and density help

At 6293fab, 400 lines of night followed by light returned 400 lines ending in night. The density and scheme could describe different parts of a song. Python now checks the static pad budget up front (60,000 UTF-16 units, 2,000 physical lines including blanks). It processes the complete accepted text. The analysis POST envelope accommodates escaped JSON, including 30,000 supplementary characters. Other endpoints retain their body limits. Internal matches use the same 14-position window across the full line without the old 40-word and eight-pair cutoffs.

Plan marking now indexes the first occurrence of each sound by slot. The first conflicting line still wins. Long tokens in feedback use an ellipsis and the last 79 characters to avoid repeating an entire long token thousands of times. Original lyrics remain intact. Three seeded runs per engine compared 1,000 generated plans per run with the previous implementation, including sections and blank lines. The same seed repeated each time. Timings for plan marking alone, nine observations per implementation under variable local load:

| Input | Before | After |
| --- | ---: | ---: |
| Python, 400 lines matching ABCD | 84.27–129.29 ms | 0.135–0.274 ms |
| Node, 2,000 lines matching ABCD | 17.16–29.42 ms | 0.28–0.87 ms |
| Node, 2,000 identical letters against ABCD | 35.47–73.32 ms | 0.52–2.30 ms |

The server layout measured 29,252 px wide at a 360 px viewport with a 2,000-letter scheme. Applying wrapping to the shared stats container fixed it in three Chromium passes at 360 × 760 with both 500 and 2,000 lines. Each included recovery after overflow. Three offline checks at 320 px opened the new guide by touch, checked the two displayed examples against live scores, closed it by keyboard and preserved the lyrics.

Each of three Python runs passed 185 tests (6.39, 6.50, 6.00 s, one pytest dependency warning each). An initial excerpt fixture repeated one letter, which the held-note normalizer correctly shortened. An alternating token now exercises the actual limit. Browser checks were staged. Three runs each covered 31 focused regressions against the updated engine, seven engine parity and lyric cases, then four guide and pad cases after adding help. The last set overlaps earlier tests. Three fresh builds of the browser context using the same generated service worker 4a7168c2906e confirmed offline reload of 2,000 lines at 375 × 812 with no horizontal overflow.

The Playwright fill through row-count assertion took 8.48–9.96 seconds offline and 8.68–11.32 seconds on the padded server example. These timings include automation and assertion costs. In three separate offline in-page measurements for 2,000 short lines, the analysis request took 28.3, 37.7 and 27.2 ms. Direct input to DOM update including debounce took 251, 243 and 238 ms. Two animation frames after the mutation were reached at 634, 660 and 597 ms from input. This leaves significant rendering work. These are synthetic local Chromium results and do not establish Galaxy A16 latency.

**Research review.** The [RapPad Blueprint FAQ](https://www.rappad.co/blueprints/faq) defines density as a proportion of syllables and describes visual rhyme-length cues. Three public reports ([67643](https://www.rappad.co/blueprints/67643), [96344](https://www.rappad.co/blueprints/96344), [306285](https://www.rappad.co/blueprints/306285)) showed separate density and length sections. That separation helps distinguish frequency from length. RapPad advises careful spelling and punctuation. No comparative accuracy or recurring complaint is established by these pages. Our density is an average length of matching vowel sequences and can exceed one. The guide now explains this distinction through examples without requiring hover. Performance-dependent pronunciations and syllable coverage remain open.
