# Songwriter release acceptance

### P110 · December 23, 2026 · Theme-independent phonetic result gate (queue 3 / 6.19)

Both engines now explicitly reject a zero-strength candidate in Rhymes only mode at the sole sound-result insertion path, irrespective of all other filter values. Only modes that explicitly allow associations can admit a zero-strength Related row. This is an unconditional code invariant rather than a finite list of permitted option combinations. The new browser test compares all 21 themes and both highlight/intersection states with an unthemed exact-match reference, crosses each available sound-focus option with all four result kinds and both related-theme states, exercises individual values of the other select controls and numeric/boolean boundaries, checks alternate readings and verifies actual UI mode transitions. Positive control requires Related-only to contain a zero-strength association.

Three repetitions covered 209 filter scenarios (173 nonempty) on the primary engine and 181 (161 nonempty) on the separate preview per repetition: 1,170 scenario checks total. All 15 test cases passed in 112.74s, including theme intersection and Python association/ranking parity. Initial four focused tests also passed in 51.59s. Chromium headless 158.0.8127.0 / Playwright 1.65.0; junit reporting emitted six non-failing record_property warnings. The invariant covers all combinations logically; the matrix is not a literal exhaustive Cartesian search of arbitrary free-text inputs. P107 hosted tests succeeded (run 51351860608). P108 later hosted run 51352960850 failed a separate existing 320px touch-size test, with 502 passing; investigate without weakening the 48px requirement.

### P109 · December 23, 2026 · Single-tap word details (queue 2 / 6.15)

Opening a result now reveals every available local sense and ranking explanation without another tap; sections remain individually collapsible and the whole row can close. The isolated preview also separates sourced WordNet usage examples, synonyms, phrases, antonyms, pronunciation and alternate readings, and shows the actual ranking total. Its definition builder preserves the original mood-indexing text when splitting examples. Nothing is fetched from a third-party dictionary without the writer's optional lookup. Audio remains a deliberate playback action, not automatic.

The initial regression found two duplicate antonym locators and the preview's separate legacy renderer and glossary format; corrected both instead of skipping the preview. Three runs of the new two-scope test and existing sound-detail, dictionary-reference and ranking tests passed all 15 cases in 85.26s. After preserving the preview mood-indexing input, three repeats of the two-scope test plus mood/phonetics passed all 9 cases in 44.71s. The test compares all 21 documented senses of “hot,” opens and closes sections, reopens cached details offline, and checks the alternate readings of “bow” at 320px. Chromium headless 158.0.8127.0 / Playwright 1.65.0. The preview is still a separate older engine; full vocabulary coverage, device speech and physical mobile testing remain open.

### P108 · December 23, 2026 · Full application branding (queue 1 / 0.1)

The development primary and isolated phone-preview builds now visibly use the requested name on the data-source screen too. The preview short install label retains the brand (“Sound Similar Test”) while its full manifest name explicitly identifies it as a test build. The primary long and short names, app identity, storage keys and start URL are unchanged. A new offline 320px touch test verifies the title, heading across all tool tabs, share metadata, application and Apple metadata, full and short manifest labels, identity/scope, separate-preview indicator, data-source document and back navigation for both builds. Existing dynamic branding/keyboard access, saved lyric and word-bank migration, manifest and offline source notices were included. Three repeats passed all 33 cases in 117.93s (Chromium headless 158.0.8127.0, Playwright 1.65.0). This verifies the development surfaces, not actual handset installation or production publishing. Physical installation checks remain open.

### P107 · December 23, 2026 · Deterministic cache-eviction regression fixture

P106 hosted run 51328433741 reported 500 passed and one failure in test_offline_cache_loss_reconnect: expected a missing words-2.json error, observed successful rhyme results. The unchanged focused case passed locally. Cache Storage deletion alone does not remove the separate Chromium HTTP cache; the prior fixture could therefore succeed without proving the intended failure path. The fixture now waits for the correct service worker controller, clears the HTTP cache after each simulated eviction and explicitly verifies the Cache Storage entry is absent before offline reload. It still requires the original error, online retry and subsequent offline results. No production code or acceptance threshold was removed.

Three consecutive repetitions of test_offline_cache_loss_reconnect, test_dictionary_cache_repair and test_service_worker_offline passed (9 cases, 72.01s, Chromium headless 158.0.8127.0 / Playwright 1.65.0 on the Dot development host). This establishes deterministic simulated eviction recovery in that environment, not genuine OS eviction; the hosted rerun and physical-device gates remain open. No new master checkbox is claimed.

### P106 · December 23, 2026 · Spelling choices in context

Short unknown pairs can offer a reversed dictionary word after longer errors. Existing words remain untouched. Among equally close choices a spelling present in the submitted line comes first. Closer choices still win, so ddable favors doable even beside dabble. Replacements preserve mixed capitals positionally and align unchanged suffixes after insertions or deletions.

Five local browser tests passed after correcting the ddable expectation. The offline sequence “Tommorow, FO course!” needed two explicit taps and Back restored the intermediate version. Two reconstructions of P56 at stride 7919, over eligible entries and over the full index respectively, recovered 500/500 each with 468 and 454 first. A repeated target moved 2 and 8 more to first. Neither sample reproduced the exact historical 55, leaving 17.80 open. Two 500-token unknown pastes yielded to timers 39 and 49 times in 382 and 571 ms on this host. P103 hosted run 51326206887 passed.

### P105 · December 23, 2026 · Restore filters after offline history navigation

Before this fix, Back after reload restored “all night” with Words and the next search's theme, losing “hold the light” from My lyric lines. Each tab now retains the settings for earlier visits in session storage. The phone build also preserves the previous visit when clearing the field. History state contains only a visit ID. Expanded rows and offsets for earlier visits are retained in memory only.

Eleven focused local Chromium tests passed. Both builds crossed four entries backwards and forwards offline after a reload, checking theme, result type, pad content, private URL and query. The primary build also passed restart and deep scroll regressions. Keep 7.23 open for other paths, including the line helper and repeated visits with different settings.

### P104 · December 23, 2026 · Reading examples for ambiguous lyrics

The primary search pairs the written and performed examples with the word position. Cant and wont share their recorded sounds with their contractions. Ill and talkin have different recorded alternatives. The choice is optional and its description is available to assistive technology. The build checks the eight example readings against the index. Five local browser tests passed, including all four phrases offline at 320 px, selection, reload, original capitalization, reset, existing reading examples and line ranking. Examples illustrate meanings and do not infer intent.

### P103 · December 23, 2026 · Dropped endings and performed lines

Both offline builds identify the omitted sound on each side of a match. Six pairs including cold/goal and gift/if matched both ways only with cluster reduction in strict search. Six controls preserved their endings or internal consonants. The dictionary inventory was unchanged. The initial beltway control had no strict partner so winter and hunter exercise internal NT instead. Three personal line comparisons verified complete endings first, a three-point reduction only when competing readings exist and agreement with the score explanation. P52 multiple-mark contractions were retested. This covers the specified sound rules. Dialect and subjective listening checks remain separate.

P101 hosted run 51319734313 failed on a 47.99999237060547 viewport measurement. P102 run 51320475443 passed. The local check now verifies layout dimensions and rounds viewport coordinates to four decimals at a 48px minimum. All 12 focused Chromium tests and 12 worker tests passed locally.

### P102 · December 23, 2026 · Optional musical genre preferences

The two development formats share ten genre cue lists. Bluegrass, Blues, Metal, Pop, Reggae and Soul join Rap, Country, Rock and Folk. Any remains the default. A result receives at most three extra ranking points for a matching cue, and its expanded details identify the cue. Both interfaces disclose the limited vocabulary preference. No dictionary pronunciation, rhyme strength or eligibility rule changes.

Three local passes covered both offline interfaces and ten strict-search fixtures each, verifying identical word sets, classification and strength against Any, the exact score difference for every result, Bluegrass train details, 320 px layout, reload persistence and reset. Existing ranking arithmetic and filter matrix tests passed each time. The final pytest run passed 15 cases including all six scroll regressions, both visit paths and theme intersections. The other two passes ran four focused browser functions each against the isolated build. Genre usefulness remains subjective and the cue lists are editorial rather than a comprehensive corpus.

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

### 2026-12-16 — P41 · Informal spellings and dropped final consonants

On dcb7794, dont gave want and font as its first two static results. The pad gave shouldve / couldve and walkin’ / talkin’ different letters and zero density. Missing apostrophes sent a query to generated speech or an unknown reading. Stripping the explicit final mark could also change the dictionary pronunciation of talkin’. The new build shares a small reviewed list between Python and the static lexicon. Only dictionary targets can supply a reading and only missing or generated bare spellings are eligible. Matching dictionary contractions and informal forms can also be results without inventing grammatical tags. The pad discloses restored marks and keeps the writer’s input.

Across 73 bare forms (60 generated, 13 absent), three comparisons each produced the same default static order, scores, types and strengths as their punctuated counterparts. Previously only 29 lists agreed, including empty lists. Empty searches fell from 19 to 3. At flexibility 50, hasnt, mustve and whove had 22, 28 and 20 results respectively. The default stays stricter. Python verified search returned matches for 68 of 73 versus zero before. The two pad examples now give AA and density 2.00. These measurements concern a selected spelling set, not overall vocabulary coverage.

The bundled dictionary also supplies a second reading of don't ending in N. Known and phone originally tied with won't under that lookup, putting them first alphabetically. End rhyme now subtracts three ranking points when the chosen reading is exactly another active reading minus one final consonant. The adjustment is the size of the existing cadence bonus. Sound strength is unchanged. The row and explanation identify the omitted sound, and explicitly choosing that pronunciation removes the adjustment. Won't now leads dont, and text leads next. As an independent check, Cambridge lists full final T sounds for [don't](https://dictionary.cambridge.org/pronunciation/english/don-t), [won't](https://dictionary.cambridge.org/pronunciation/english/won-t) and [next](https://dictionary.cambridge.org/pronunciation/english/next), and matching stressed endings for [could've](https://dictionary.cambridge.org/pronunciation/english/could-ve) and [should've](https://dictionary.cambridge.org/us/pronunciation/english/should-ve). This does not establish a preferred performance.

Three passes each covered all 38 dictionary entries with this single-consonant alternative. The ranking change retained 7,027 rows and strengths, altered the first result in 16 searches and left all 83 explicit reading selections identical in order and score. Each pass also compared the previous 5,000-query sample (stride 5,279 using the previous eligibility filter) with the new search. All 443,381 existing rows and strengths remained. The 110 additions all belonged to the reviewed spellings. All 443,491 score explanations summed correctly. Separately, the current 5,000-query sample had 4,613 nonempty searches, 3,526 with at least ten results and 153,556 exact rows with zero ending mismatches, duplicates or missing index entries. The sample changed with result eligibility.

Python passed 186 tests three times (6.80, 6.10 and 6.19 seconds, one dependency warning each). Staged Chromium checks passed three times each, with 31 regression and 11 parity and lyric cases on the spelling changes, then ten cases on the final ranking build plus offline controlled reload and apostrophe tests. These suites overlap. Static build 0eafbf848bf0 preserved original lyrics through offline reload. Ambiguous existing spellings remain unchanged. No physical handset or artistic acceptance is implied.

**P41 follow-up.** Workflow 49839699356 on 91c6d85 passed 342 tests and failed the existing guide measurement. The touch event returned before the hashchange handler had exposed the pad. Delaying that handler by 250 ms reproduced a null immediate bounding box, followed by a visible 72 px summary at 320 px width. The test now waits for visibility after the same single tap, retaining the 48 px minimum and all interaction assertions. Three local runs each passed the delayed and ordinary paths plus the final consonant regression. No runtime change.

### 2026-12-16 — P42 · Explicit readings without rewriting a search

At 047e70d, entering ill and manually setting Read as to I'll returned I'll itself first. Well read as we'll returned we'll in sixth place. Still talkin read with a dropped ending returned talkin' second. The engine replaced the phones but excluded only the typed ending. Both the written and performed ending are now considered when excluding self matches. The held-note picker still treats its alternative as a replacement for a guessed spelling.

The static search offers a choice for cant, wont, ill, im, id, well, were, wed, shell, hell, shed, talkin and whats when both readings are available. The bare word remains the default. A choice applies in the context of the other words, so Im still talkin can be read as I'm still talkin' in two taps. Use original reading clears the override. Up to eight tokens the buttons show the phrase. For longer input only the ending gets a shortcut. Manual Read as remains available. The app does not infer grammar or edit lyrics. Cant and can't, like wont and won't, share phones in this index but are distinct spellings. Cambridge's [I'll](https://dictionary.cambridge.org/us/dictionary/english/i-ll) and [we'll](https://dictionary.cambridge.org/us/dictionary/english/we-ll) entries provide independent examples of contraction readings.

Three passes on static build 07cfa5490133 each passed 22 focused Chromium tests. These included a service-worker-controlled 320 × 720 offline reload, a minimum 48 px reading target, switching from bill to style as the first result, restoring bill with one tap, combining two choices without changing the input, all 13 spelling pairs, custom readings, personal lines, held notes, prior dropped consonants, compound boundaries, search filters and back navigation. On each pass, 5,000 default queries using stride 5,279 over eligible words retained all 440,996 rows in identical order with unchanged strengths, types and scores. P41's 73 informal forms still matched their punctuated searches exactly. These checks establish the tested search behavior only. Long-verse choice presentation, occurrence-specific lyric readings, human relevance and physical phone behavior remain open.

### 2026-12-16 — P43 · Individual readings in the offline lyrics pad

At 671aa4e the four lines read / seed / read / red gave AAAB and density 0.33. The scheme could match read to seed while density used the vowel of bed for both occurrences. There was no pad control to distinguish the two performances.

Choose pronunciations now offers a line, word position and dictionary reading, with a stressed vowel example where available, a syllable count and the recorded phones. A choice affects one token only. Selecting the vowel in see for the first read and bed for the second produced AABB and 0.67. The repeated spelling can now represent two separate endings. Choosing the single-syllable fire for the second occurrence in fire fire night changed the cadence and reduced the song count by one. Choosing I'll for ill matched style without editing the original. Switching the vowel for read in read red seed changed two potential internal links to just read / seed. I read / I reed gained or lost its two-syllable link with the selected reading.

On static build 8fbb16c20b66, three Chromium passes each completed 13 reading and ranking checks, 14 additional offline, long-input and navigation checks and 11 parity and pronunciation checks. The occurrence test used 320 × 720 touch emulation, a service-worker-controlled offline reload, a 48 px minimum reading selector, explicit reset, edits and clearing. A separate narrow layout check within the 13 selected the 400th position of a repeated line without page overflow. Two initial fixture expectations were corrected. Fire and style can form a family rhyme, so the test isolated the ending with night. Adding again contributes two syllables. Three static analysis sweeps over all alphabetic dictionary words having multiple readings each selected 16,110 pronunciations in groups of 250 and checked the returned phones and vowel counts against the bundled index. Zero skipped. This checks selection consistency, not independent pronunciation accuracy.

Selected lines and their choices are stored on the device. The exact line text and position must still match. Editing a line or moving it to another position resets the affected choices. Undo does not guarantee restoration of discarded choices. Automatic mode still permits differing readings across metrics. The picker is limited to static pad analysis, not the Python service, search of personal lines or synonym ranking. Neither physical controls nor artistic judgments have been validated on the Galaxy A16.


### 2026-12-16 — P44 · Recover readings with lyric edits

On 02a6739, choosing the long vowel for “read” in “read / red / seed” and moving the first line to the end produced ABA instead of ABB. Analysis discarded the writer’s choice because its line number changed. The static pad now moves unique exact lines on input before the analysis debounce. It retains unchanged positions and drops unmatched choices when movement is ambiguous. Undo and redo preserve the readings belonging to each text snapshot. Later sound changes copy the edited mapping so older snapshots remain intact.

Three local Chromium runs of static build 950878adf30e each passed 13 sound and reading tests, 14 editing, offline and navigation tests and 11 parity and lyrics tests (114 executions). The new test_pad_reading_history_offline at 320 × 720 verified ABB after reordering, reset on changed wording, both history directions, clear and undo, offline reload, ambiguous movement into duplicate lines and different sounds on either side of a text edit. Regression coverage included the 60,000-character boundary, offline WordNet, manual syllable changes, phonetic filters and Python comparison.

Only current choices persist on reload. Text history stays in memory. Undo operates on text edits, not individual dropdown changes. Cut then paste in separate events can lose a choice. Identical lines at the same index remain indistinguishable. No new support for Python analysis or personal-line search. Main 16ffb04 and its separate phone preview inspected read-only. No physical device or release verification.

#### Comparative review for sections 11 and 14

Public descriptions reviewed December 16. These are workflow comparisons, not measured head-to-head quality scores. An undocumented behavior remains unknown.

| Product and source | Useful behavior or reported friction | What to evaluate here |
| --- | --- | --- |
| [RhymeZone help](https://www.rhymezone.com/help/) and [iOS listing and reviews](https://apps.apple.com/us/app/rhymezone/id493493802?platform=ipad) | Separate near matches, homophones and similar sounds. The listing describes offline rhymes. One reviewer wanted the web version’s advanced filtering in the app. | Test the same filters after disconnecting. Do not assume web and installed interfaces are equivalent. |
| [Rhymer](https://www.rhymer.com/) | Distinguishes final vowel matches from full final syllables and gives concrete examples. A writer choosing between them needs to understand stress. | Review whether each label makes sense with an example directly in the picker. |
| [RapPad Blueprint](https://www.rappad.co/blueprints/faq) | Explains pronunciation lookup and recommends careful spelling and punctuation for scoring. | Test ambiguous words in context without requiring lyric edits. P44 shows how a changed reading alters the scheme even with identical spelling. |
| [MasterWriter](https://masterwriter.com/songwriters/) | Advertises separate degrees of closeness and phrase filtering. The overview does not establish how an individual pronunciation is preserved through editing. | Compare phrase results at matched strictness settings. |
| [LyricStudio writing guide](https://blog.lyricstudio.net/2021/02/14/lyricstudio-hidden-tricks/) | Describes suggestions informed by multiple highlighted lines. This older guide does not establish current behavior. | Investigate optional context selection without sending or rewriting the whole draft. |
| [B-Rhymes Android archive and comments](https://www.appbrain.com/app/b-rhymes-dictionary/com.brhymes.android) | A songwriter praised nuanced matches. Two comments separately describe failed searches, one citing a server error. Historical user reports cannot establish cause, incidence or current web availability. | Verify offline lookup, word details and draft recovery after reload. Keep failed searches distinguishable from empty results. |
| [RhymeTime listing](https://apps.apple.com/dz/app/rhymetime-rhyming-dictionary/id1522726897) | Describes frequency ordering and syllable groups with separate pronunciation, meaning and frequency sources. | Compare common-first discovery with sound-first ordering on difficult terms. |

The B-Rhymes homepage could not be inspected directly. Product-wide complaint frequencies, hands-on comparisons, and whether competitors preserve per-occurrence readings across undo remain unverified. Section 11 stays open.


### 2026-12-16 — P45 · Performed endings in personal search

On b876e15, after choosing the long vowel in “I read”, an offline exact search for “red” still listed “I read” alongside “I said”. Personal search resolved the text independently. The static build now validates each choice through the pad’s dictionary lookup before compressing neighboring speech. It scores each occurrence separately and shows the winning line number in details. Identical text still produces one result per search.

Build 694c9f64bd00 passed three local Chromium runs of 14 sound and reading tests, 14 editing, navigation and offline checks and 11 parity and lyric checks (117 executions). The new test_performed_lyric_search_offline exercises the 320 × 720 touch interface with “red” and “seed”, then checks repeated lines, connected speech around chosen sounds, expanded numbers, an apostrophe alternative and invalid choices. Three separate scans each recovered the selected phones for all 16,110 readings of alphabetic multi-pronunciation entries excluding generated g2p records. This checks selection consistency only.

In three offline browser sessions, 12 alternating exact searches each over 2,000 lines alternating “we read” and “I read” with different vowels returned only the expected text. Across 36 calls to SoundSearch.run the median was 21.55 ms and the maximum 50.7 ms. This synthetic test excludes rendering, cold start and physical handset conditions.

**Source review.** The built dictionary lists three readings for refuse, all ending in Z, and only an S ending for house. [Cambridge’s pronunciation guide](https://dictionary.cambridge.org/pronunciation/english/refuse) distinguishes the S ending of the noun from the Z ending of the verb. The local IPA file also gives the stressed-first form of refuse a Z ending. Agreement between local files cannot establish correctness. Investigate the indexed data and source permissions separately under 17.48. No dictionary entries changed here.

These results concern submitted personal searches. Automatic refresh after editing, audio playback of homographs, the Python service and physical A16 testing remain outside this evidence. Main 16ffb04 and the separate phone preview were inspected read-only.


### 2026-12-16 — P46 · Missing pronunciations and slow searches

On 1b1d5c2 the Python perfect sets for house, row and entrance missed browse, cow and dance respectively at limit 5,000. Mouth had only TH, refuse lacked the noun ending S and does lacked the plural of doe. The index builder now appends six original ARPAbet readings before computing all lookup tables. Comparing all eight generated word shards against build 694c9f64bd00 found precisely those six rows changed, with the original phones in order and other fields unchanged. Both builds contained 251,317 entries. Perfect keys increased from 93,418 to 93,420.

**Evidence and attribution.** The bundled CMUdict matched the [upstream file](https://github.com/cmusphinx/cmudict/blob/master/cmudict.dict) byte for byte on December 16 (SHA-256 81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22). Included its [notice and redistribution conditions](https://github.com/cmusphinx/cmudict/blob/master/LICENSE) alongside the source and in the offline static build. The additions use the sounds in housed, mouthed and entranced without the past tense ending, the vowel of cow for an argument, the regular voiced plural of doe and the existing noun refuse with an unvoiced final consonant. Checked contrasts against Cambridge’s [house](https://dictionary.cambridge.org/pronunciation/english/house), [mouth](https://dictionary.cambridge.org/pronunciation/english/mouth), [entrance](https://dictionary.cambridge.org/pronunciation/english/entrance), [row](https://dictionary.cambridge.org/us/pronunciation/english/row) and [refuse](https://dictionary.cambridge.org/pronunciation/english/refuse), plus [does](https://www.epizeuxis.org/word/does.html). [Collins](https://www.collinsdictionary.com/dictionary/english/refuse) also documents the voiced noun variant, so it remains selectable. No publisher audio, entries or definitions imported. These checks do not establish rights for every other dataset.

**Three local passes.** Each passed 200 Python tests (API, engine, related words, acceptance, songwriting and sound-alikes) and 21 Chromium tests on static build cde546639a39. The new 320 × 720 offline test switches house between browse and mouse, exercises individual readings, compares all six sets of perfect, near and slant rows with Python and fetches the notice offline. Other coverage included recent personal lyric changes, edit history, accent and sound filters, rankings, service worker and offline definitions. Pytest reported an external AnyIO deprecation warning each time.

**Performance.** Sampled 3,000 alphabetic dictionary words at frequency ≥3 using Python Random(46), clearing the engine result cache before each pass, limit 100. No self-matches or duplicate words across the three returned tiers. Local Python median / p95 / maximum milliseconds were 2.35 / 9.81 / 990.88, 2.04 / 7.98 / 83.77 and 2.05 / 7.68 / 1014.22. A separate three-pass trace using gc.callbacks measured 770 ms of generation 1 collection during justification and 972 and 1,178 ms of generation 2 collection during straighten and making. These stalls need work. This does not establish the cause of every HTTP outlier or measure Android latency.

Selecting a reading does not infer the intended sense or limit part of speech to that reading. Frequency still belongs to the spelling. Server-side and static data must be rebuilt together. Main 16ffb04 and the separate phone preview inspected read-only. No deployment or physical test.


### 2026-12-16 — P47 · Explain ambiguous readings and protect personal lines

On 7f20168, searching browse and opening house displayed the Z ending as CMUdict. That pronunciation came from P46. The two choices had the same vowel and the picker required interpreting phonetic symbols. A separate simulated voice check showed that Hear word submitted a personal line to the default speech engine even when only a remote English voice and a local French voice were listed. That establishes an unguarded call, not an observed network transfer.

The static build now checks example phrases against the indexed phone sequences and packages the supplemental source map directly from the index builder. Search, the lyrics pad and result details use short examples such as “a brick house” and “house the band”. Phrase hints follow the performed final word, including Read as. Supplemented words display each reading’s source separately. Examples illustrate possible uses without predicting the intended sense or changing the lyrics or ranking.

[MDN on voice locality](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService) distinguishes local and remote services. [MDN on speech input](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisUtterance/text) notes that unsupported markup may be discarded. Personal line playback now rechecks local English voices at each tap and reports unavailability through a status region. Ordinary dictionary words still allow the device default. Playback uses spelling and can differ from the matched phones. Browser voice declarations and actual audio need handset verification.

**Verification.** Static version 4973db268221 passed three runs of 24 local Chromium tests each. These covered personal line playback with simulated voices, offline retry, matching and alternate readings, result details, pad history, filter and ranking regressions, Python parity, offline definitions and service worker reload. One earlier harness run served this candidate while reading the expected worker version from the earlier 4f2319a00197 output. It failed the version assertion. Rebuilding at the expected path produced a byte-identical candidate tree and all eight checks in that group passed three times with the original assertions. The three offline width checks at 320, 360 and 412 CSS pixels each matched all 56 labels and found no document overflow. Isolated builds with a missing example for does, row or house each failed as intended and named the affected word. No physical device, actual audio, screen reader or songwriter ranking validation. Main 16ffb04 and its separate preview inspected read-only. No release.


### 2026-12-17 — P48 · Expanded details and personal results

[Run 49914825487](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/49914825487) on 86ef42b failed test_sound_sheet with a document width of 354 CSS pixels at 320. Reproduced locally at 335. The device-pronunciation notice inherited the no-wrap rule for syllable counts. Applied the same scoped wrapping rule already present in main 337dbdc. Its separate phone script was inspected read-only. No edits to main, the preview or published site.

For an exact seed search, switching the pad’s “I read” to the past tense still left it in My lyric lines. Returning to Rhymes reused obsolete results. The static app now marks personal results stale on text and reading changes, then refreshes the last submitted search on return. An intermediate test found that refreshing brought back one cleared search. Restoring a search now skips recent-history insertion. The new regression covers an unsubmitted draft, an explicit reading change, browser Back after editing, clearing the pad, undo, and empty history offline.

Static build 4ec28ce02c6e passed three local Chromium runs of 19 cases each, counting both phone visit parameters. Coverage included the original failing test, voice status, search filters, ranking, Python parity, history, offline packs, service worker, pad and personal search. Three additional large-text night-mode passes with regret expanded measured document widths of 320, 360, 375, 412, 768 and 1280 at the corresponding viewports. At 320 the notice wrapped within 264 CSS pixels. The simulated missing-voice status also fit at 320, 360 and 412. These measurements do not cover every zoom level, native voice playback, physical A16 gestures or rapid overlapping searches.


### 2026-12-17 — P49 · Personal results after overlapping edits

On fd27dd5 with 120 lines and three expanded results, deleting one line and returning to search displayed the correct rows but kept the deleted text in the saved expanded list. Clearing the pad and leaving directly from it still persisted all three entries. The selection set was copied without checking the new results. A pending search could also finish while the pad was open.

The static app now cancels outstanding personal search and pagination on a pad change, discards the old result elements and removes deleted lines from persisted selections immediately. Restored selections are checked against matching results, including after pronunciation changes. This does not erase intentionally saved favorites or the in-memory undo stack.

Build 969567d16225 passed three runs of 20 local Chromium cases each, counting both phone visit parameters. The new 320 × 740 offline case opens three entries across two pages of results, changes tabs while searches are pending, releases the second response before the first and checks 120 current matches, both surviving expansions and stored selections. It releases a third response after clearing the pad and verifies zero results and zero saved expansions. Regression checks included Back, typed drafts, phone layout, pronunciation selection, score ordering, Python parity, offline reload and recovery at the pad size limit.

A separate 360 × 780 offline probe dispatched 100 input events per run on 2,000 numbered lines, alternating trailing whitespace. All 32 expanded entries survived and clearing removed all 32 each time. Median synchronous event durations were 0.4, 0.6 and 0.8 ms, with p95 of 0.6, 1.1 and 1.4 ms and maximum 9 ms. This excludes deferred analysis, rendering and real keyboard latency. No claim of secure deletion, cross-tab recovery or physical phone verification. Main 337dbdc and its phone script were inspected read-only. No deployment.

### 2026-12-17 — P50 · Informal endings and single-worker latency

At 536b6f5, all 11 pairs in test_informal_verb_readings produced scheme AB and density 0 with explicit final apostrophes. For example, the sound search could derive ridin’ from riding on demand, but the pad stripped the mark and could not confirm the rhyme with hidin’. The reverse lookup lacked the same informal candidates.

Build 8c4b6f3742fc indexes 22 reviewed forms as derived verbs, keeping the base stress and changing only final IH0 NG to IH0 N. This models one nasal alternation described in [the research on variable ING](https://pmc.ncbi.nlm.nih.gov/articles/PMC8117961/). The paper supports the rule, not a dictionary attestation for every spelling or a claim about an individual singer. Existing dictionary entries take precedence. No general suffix rewrite or automatic expansion of bare forms. Three comparisons to the parent index found all 251,317 existing info records unchanged and exactly 22 additions.

Three local runs passed 212 Python cases each across API, engine, related words, acceptance, songwriting and sound-alikes. An initial new test mistakenly changed NG to NN by removing only G and appending N. Corrected the expectation to replace the entire final phone before counting passes. All 11 pairs now give AA and density 2, internal perfect matches and verified exact results in both directions. Three runs of 20 Chromium cases each covered offline search, 22-line analysis parity, a 360 × 800 pad preserving curly punctuation, alternative readings, phone punctuation, filters, sorting, personal results, service worker reload and diagnostics. These are local samples, not a full handset review.

**Latency investigation.** With the new index and original single-worker serve path, the sixth loopback request coincided with a generation-one garbage collection lasting 991, 867 and 868 ms. The worker bypassed the startup freeze already used before forking. The server now freezes startup objects after a successful bind and before either serving path. Request allocations remain collectible. On Python 3.12, three fresh single-worker processes per version each served 220 sequential verified rhyme requests (10 cycles of the 22 forms in sorted base order, limit 5000, new loopback connections, assert nonempty perfect results). Maximum milliseconds went from 998.19, 869.45, 870.46 to 41.60, 41.75, 10.70. Corresponding p95 went from 2.89, 2.78, 2.21 to 6.39, 4.77, 2.99. The large pause disappeared but typical latency did not improve in this shared environment. This excludes startup and does not settle concurrent HTTP latency, standalone Engine users or phone timings. Main 337dbdc and phone preview inspected read-only. No deployment.

### 2026-12-17 — P51 · Missing marks in performed endings

On f526237, removing both apostrophes from P50's 11 pairs made every scheme AB with density zero. The dictionary alias table intentionally excludes derived targets, so even ridin and hidin returned to estimated pronunciations. The new lookup table adds the reviewed derived forms only where the bare word is absent or estimated. The original 73 mappings remain intact. The static lexicon gained 384 uncompressed bytes for 20 additional mappings. Neither lyrics nor dictionary entries are edited.

The two exceptions have separate dictionary readings (CH AE1 S IH0 N and L OW1 V IH0 N). Both spellings occur as names, as shown by [Columbia](https://humanrights.columbia.edu/directory/noah-b-chasin) and [JMU](https://www.jmu.edu/mathstat/people/faculty-emeritus/lovin-louann.shtml), reviewed December 17. These directories establish spellings only. Search and the static pad now offer chasin’ and lovin’ as explicit alternatives. The nine unambiguous pairs produce AA with density 2 automatically. Chasin / racin and lovin / shovin retain AB by default. Choosing the informal reading of lovin yields AA with shovin, preserved offline through reload.

Three local runs each passed 213 Python tests and 21 Chromium cases on static version 11c2032d5392. Tests included exact candidate parity, internal pairs, static and Python analysis of 22 spellings, pad reading selection, offline restoration, filters, ranking, service worker and personal results. Additional offline touch checks at widths 320, 360 and 412 used 48 CSS pixel tall buttons for both exceptions, found the expected partner, reset without editing the query and checked horizontal fit.

In three offline 360 × 800 sessions, each of the 20 bare forms was queried alone and after “keep on”. All 1,336 rows per run matched explicit apostrophe queries in order, wording, classification, strength and score. Neither spelling returned as its own ending. Across 40 warm bare SoundSearch.run calls per session the medians were 2.10, 1.35 and 1.40 ms. Nearest-rank p95 was 5.5, 5.5 and 4.3 ms and maxima were 10.5, 7.7 and 7.2 ms. This excludes initial loading and rendering. Tested in local Chromium, with no physical device measurement. No broad inference about a singer’s pronunciation, proper names outside this set or other missing marks. Main 337dbdc and its separate phone preview inspected read-only. No deployment.

### 2026-12-17 — P52 · Negative contractions in song lines

On fa68ed9 the pad gave ABC for shouldntve / couldntve / wouldntve. Both partial spellings and the fully punctuated words also gave ABC. The index held two estimated entries and lacked the third. Bare input was unknown across all three. The pad’s restoration message separately assumed every mark was absent.

For these three contractions the builder joins the dictionary negative stem to the final two phones of the corresponding positive perfect contraction in the bundled CMUdict. It requires the expected phone endings, preserves any dictionary reading and marks the results derived. The two modeled three-syllable performances retain final /v/ and differ in medial /t/. Reviewed the optional consonants and syllables against [couldn't've](https://en.wiktionary.org/wiki/couldn%27t%27ve), [shouldn't've](https://kaikki.org/dictionary/English/meaning/s/sh/shouldn%27t%27ve.html) and [wouldn't've](https://www.olps.co.za/kiwix/content/wiktionary_en_all_nopic_2024-05/A/wouldn%27t%27ve) on December 17. Those sources describe variation. No entry text or recordings were imported.

Three index comparisons found only the three target records changed or added, bringing the total to 251,340. All 93 previous mappings remain. Nine new mappings cover either omitted mark and both omitted marks. Simulated dictionary and derived conflicts blocked automatic restoration for all nine in three runs. Fully punctuated curly apostrophes do not trigger the restoration message.

Three runs of 220 Python tests and 22 local Chromium cases each on static build f3cf1dc2b61b. Seven spelling patterns gave AAA, nine syllables, density 3 and perfect internal matches. Unknown control words remained unconfirmed. Static checks included 15 word queries, partial restoration messages, selection of the second reading and offline reload at 320 × 740 with the draft unchanged. Regressions covered earlier informal endings, choices, sorting, filters, personal matches, phone punctuation and service worker recovery. The local Python harness reported one plugin deprecation warning per pass.

In each of three warm offline Chromium sessions at 360 × 800, the nine input variants alone and after “I really” matched the fully marked query across all 36 returned rows by wording, class, strength, score and order. No self-ending matches. Median SoundSearch.run times were 1.1, 1.4 and 1.4 ms. Maxima were 9.1, 2.3 and 2.4 ms. These small samples omit loading, rendering and physical handset latency. Other contractions, shorter performances and forms without final /v/ remain open. Main 337dbdc and its phone preview inspected read-only. No deployment.

### 2026-12-17 — P53 · Rock ’n’ roll and leading apostrophes

On 6c33bdf, rocknroll, rock'nroll, rockn'roll, rock-n-roll and rock-'n'-roll each returned zero verified perfect results and scheme AB against soul. The punctuated dictionary entry returned 41 and AA. The pad also lost initial apostrophes, stressing the middle of rock ’n’ roll like the letter N, and incorrectly grouping ’cause with laws.

The five joined spellings now use the existing CMUdict entry when the input has no reliable reading. WordNet lists the noun and [Cambridge](https://dictionary.cambridge.org/dictionary/english/rock-and-roll) also records the spaced spelling, checked December 17. No external entries were copied. Tests protect Rockne, Rockwell, rock-and-roll, standalone N and simulated dictionary and derived collisions for each mapping. The static lexicon grew by 152 uncompressed bytes. Spaced rock ’n’ roll keeps three tokens and an unstressed connector. Bare rock n roll still uses the letter name. Original lyrics stay intact.

Early checks found that hyphens around ’n’ split the query before alias lookup. A wider comparison found that ‘n’ with a left opening quote still disagreed between pad and search. Both parsing paths were corrected. A preliminary offline cache test also compared a separate build directory with site/sw.js, so all final tests used the same rebuilt site and worker.

Build c77e7e6f8282 passed three local runs of 222 Python tests and 23 Chromium cases each. Coverage included full ranked results, curly and straight punctuation, scheme and stress, alternate pronunciation controls, saved searches, service worker recovery, offline pad reload at 320 × 740, scrolling width and Python parity. At widths 320, 360 and 412 an additional 75 comparisons per run across the 15 leading-apostrophe dictionary entries found no differences between the pad and sound search in which lookup spelling they chose. This does not resolve every ambiguous quotation in longer lyrics.

Three offline 360 × 800 sessions each compared the five aliases alone and after “I love” against fully marked queries. All 1,080 rows per session matched in order, word, class, strength and score. Warm SoundSearch.run medians for ten alias searches per session were 1.40, 1.05 and 2.50 ms, maxima 3.2, 2.4 and 17.6 ms. Small samples exclude loading, rendering and physical handset latency. Main 337dbdc and its separate phone script were read only. No deployment.

### 2026-12-17 — P54 · Spoken connectors and first unknown word

At eb1c6dc, rock n roll and rhythm n blues stressed the letter N, while the marked versions used the reduced dictionary connector. The density pass also folded an opening curly quote into an apostrophe before tokenization, so ‘cause and effect’ could use a different first vowel from the pad. The two reviewed phrases now use the existing CMUdict 'n reading for a lowercase connector separated by spaces or tabs on one line. [Cambridge on rock and roll](https://dictionary.cambridge.org/dictionary/english/rock-and-roll) and [rhythm and blues](https://dictionary.cambridge.org/us/dictionary/english/rhythm-and-blues) support that weak connector, reviewed December 17. Capitals, unrelated initials, punctuation between words and hyphenated neighbors remain distinct. A static pad choice restores the letter sound per occurrence, including personal lyric search with another chosen reading. Original words and character offsets are preserved. Straight quotes around multiple words can still be ambiguous with an initial elision.

**Performance investigation.** The 200-line test included roll-call, absent from the index. The first unknown word built the entire suffix table on the browser thread. A first analysis took 282.5, 444.3 and 341.9 ms before the optimization. The new loader groups eligible dictionary IDs by final two letters. On demand it resolves the requested group in source order, preserving frequency tie breaks, then releases those IDs. It does not promote estimated matches to trusted rhymes.

Three paired offline Chromium comparisons at width 360 isolated the first suffix lookup for ll on the same connector implementation before and after this change. Times dropped from 293.8, 265.2 and 266.4 ms to 3.1, 3.2 and 2.7 ms. All six returned “all” as the source word. Approximate page time when the probe started after a completed forget search was 1770, 1437 and 1456 ms before and 1835, 1545 and 1581 ms after. Startup grouping adds work. This small sample cannot establish device startup performance.

**Memory tradeoff.** Three runs per version in Chromium after forced collection measured 78.92 MiB of used JavaScript heap before any suffix lookup on the old implementation and 79.52 MiB on the new one. After one lookup the readings were 82.08 and 79.56 MiB respectively. After querying all 676 letter pairs they were 82.08–82.09 and 82.10 MiB. This measures retained JavaScript heap only.

**Verification.** Static build e868df557a52 passed three runs of 28 Chromium cases each. Each run checked all 128,848 suffix winners twice against Python, including already used and untouched groups. Three runs of 227 Python cases passed. Regressions included quotation boundaries, known and unknown readings, long plans, internal pairs, pronunciation overrides, offline reload, phone layout, ranking and service worker recovery.

At 320, 360 and 412 CSS pixels, a cold analysis request for 200 lines (2,759 characters, 640 syllables, density 0.663) including response decoding took 11.7, 10.2 and 13.1 ms. All fields matched Python. Three warm offline runs of ten paired searches each matched 1,490 rows per run across bare and marked inputs, including words, classes, scores, strengths and order. Median bare search times were 2.20, 1.90 and 1.85 ms, maxima 4.8, 4.2 and 3.1 ms. These probes exclude rendering and physical keyboard latency. Main 337dbdc and the separate phone script were inspected read-only. No deployment.

### P55 · December 17, 2026 · Offline spelling repair within a line

Based on ccc0641. On the previous static build, tapping forget for “I can’t fogret!” replaced the entire search with “forget”. “I remebmer you” had matches but no correction, and “beatiful” used an estimated reading with neither matches nor corrections. The previous fallback scanned the vocabulary and returned at most five choices.

The static search now probes the existing index for verified single insertions, deletions, substitutions and adjacent swaps. It uses the vocabulary's maximum length to bound work. Suggestions are distinct from rhyme rows, ordered by frequency with spelling as a tie breaker, and respect the profanity filter. Extra choices expand in place. Tapping a choice replaces just the matched span of the submitted search. Editing a draft hides stale controls. No automatic lyric edits.

**Three offline Chromium passes** at 320, 360 and 412 CSS pixels on build dacf98b7dece, one per width.

- Each pass recovered the source among the choices for 2,000 synthetic misses. Sample verified lowercase words of length 4–14 in index order at stride 7,919, edit at (17 × index) modulo (length − 1) and cycle the four edits with x for insertion and substitution. Skip dictionary hits, aliases and triple repeats (91 skips). Median search times were 0.4, 0.3 and 0.3 ms, p95 was 0.6 ms each and maxima were 50.1, 44.9 and 69.1 ms. These repeat the same sample and measure inclusion, not whether the first choice matches a writer’s intent.
- An independent exhaustive dictionary comparison matched the entire suggestion set in all three runs for xat, xove, fogret, xorget, beatiful, impossibel, fuk, memroy and wrold. Counts were 15, 7, 1, 1, 1, 1, 4, 1 and 2 respectively.
- For the 11 missing inputs with no rows on the parent (fogret, I can't fogret!, I can't forgte, I still remebmer, xorget, memroy, nitee, foorget, impossibel, yestrday and wrold), median warm SoundSearch.run times fell from 15.5, 15.7 and 16.8 ms to 0.4 ms each. Maxima went from 20.4, 19.6 and 23.7 to 1.0, 2.1 and 0.8 ms. Host measurements exclude rendering and physical keyboard latency.

**Research and review.** [RhymeZone help](https://www.rhymezone.com/help/) documents a separate similar-spellings search. [Datamuse API documentation](https://www.datamuse.com/api/) describes autocomplete with phonetic and semantic fallback. For a writer testing a line offline, a spelling choice should keep the surrounding words and stay separate from ranked rhymes. For a beginner, leaving the original visible and supporting Back makes an unwanted suggestion reversible. No external autocomplete service receives the draft. These are design observations, not a head-to-head result or participant study.

**Limits.** One target per submission, with missing tokens taking priority over estimated ones. Short tokens under three letters, explicit performance overrides, valid-word errors and multi-edit guesses remain outside this correction path. In particular tommorow still misses tomorrow. Real handset, assistive technology and contextual ranking review remain open. Inspected main 337dbdc and its separate phone preview read-only. No deployment.

**Regression evidence.** Three runs of 227 Python tests each passed with an anyio pytest deprecation warning. Three runs of 25 Chromium test functions each passed, including both phone history variants. Each run of test_offline_spelling_in_context exercised five corrections and Back at 320 × 740 offline, checked 48 px targets, expanded additional choices, verified horizontal fit and reloaded an unfinished draft. Other regressions covered ranking, Python parity, suffix winners, clean mode, alternate readings, long lyrics, saved results, service worker recovery and offline diagnostics.

### P56 · December 17, 2026 · Recovering spelling choices within a line

At c4c1ce1 the last unknown could block every useful correction. “fogret zqx”, “fogret zz” and “beatiful zqx” offered none. Both “tommorow” and “succesfull” lacked the intended choice. Search now tries distinct missing spellings from right to left, then estimated readings. It yields between batches of expensive misses. It offers one repair at a time, leaving other tokens in place. The selected replacement follows initial capital and all-capital styling. Repeated misses resolve from the right and Back restores each step.

**Research and design review.** [Peter Norvig’s spelling corrector](https://www.norvig.com/spell-correct.html) describes the size increase when generating two edits. For local phone search this change only moves a doubled letter to another single letter in words of at least five characters. Verified choices follow the existing one-edit group. This matters for a songwriter preserving invented sounds elsewhere on a line and for someone correcting a capitalized hook without retyping it.

**Investigation.** Only offering these choices when one-edit search failed lost 44 of 500 synthetic targets in each of three trials. For example ddable offered doable and hid dabble. That intermediate version also had a 126.6 ms maximum on one concurrent run. The final version retains both groups and tests that order.

**Three passes on static build 9254887d7e78.** Offline Chromium at 320, 360 and 412 CSS pixels, same samples each width.

- Each pass recovered 500/500 sources, 445 first. Take verified lowercase words of length 6–14 containing a double in index order at stride 7919. Move the first doubling to the first other singleton of different spelling, skipping dictionary and alias hits. Median times were 0.4, 0.3 and 0.3 ms, p95 0.8, 0.6 and 0.4 ms, maxima 18.3, 19.9 and 17.3 ms.
- P55’s single-edit sample recovered 2,000/2,000 per pass. All nine exhaustive set comparisons matched each time. Median times for the sample were 0.4, 0.4 and 0.3 ms, p95 0.6 ms each and maxima 40.8, 53.0 and 54.4 ms. Timing covers warm host search without rendering.
- Three runs of ten Chromium test functions on the final build covered five new touch cases at 360 × 780, sequential repairs, two Back actions, P55 repairs, clean mode, long inputs, phone visits, offline reload, drafts and Python parity. Also ran three passes of 21 browser functions on the intermediate build and 227 unchanged Python tests per pass (anyio deprecation warning).

**Open scope.** 55 synthetic sources ranked below another choice. These samples measure inclusion, not real writer intent. Short miss correction, mixed capitalization, arbitrary two-edit errors, contextual selection and latency on long lists of distinct unknowns need more review. No physical device measurement. Main 337dbdc and its phone script inspected read-only. No deployment.

### P57 · December 17, 2026 · First vowel echo search

At eda5e9e, choosing Vowel echoes for the first time required another full walk of the word dictionary. Capture each eligible pronunciation’s last two vowels during the existing stress scan and reuse the resulting word lists across accents. Phrase buckets remain lazy. No new download. The new coverage test independently filters all vowel phones, compares every bucket in order including alternate readings and blocks dictionary iteration during first use and accent switches.

**Measurements.** Fresh local Chromium pages, 360 × 780 CSS pixels, entered offline after forget. In three paired trials the first warmongering echo call took 60.9, 89.0 and 115.1 ms before and 21.8, 14.2 and 18.4 ms after. Switching through Nonrhotic, North, PinPen, Merged, Cluster, Sung, Flap and back took 7.5–66.6 ms before and 5.4–92.4 ms after. The 92.4 ms PinPen outlier warrants further profiling. Timing covers search without rendering. In three separate pairs after forced collection the retained JS heap before using echoes increased from 79.52–79.53 to 80.18 MiB. After first use it was 80.27–80.28 versus 80.28 MiB.

Six further fresh pages per version in alternating pairs returned 534 rows each. Median first echo time fell from 93.9 to 18.6 ms. Median navigation to dictionary readiness measured 2579.3 versus 2502.3 ms, and to first forget result status 2748.2 versus 2678.8 ms. Both exceed two seconds for results on this host. Startup was variable, so these observations cannot establish a startup improvement or handset performance.

**Parity and review.** Three comparisons against the parent each matched all 85,900 rows across the P32 twenty queries and nine settings including default restoration. Compared SHA-256 of ordered JSON groups containing word, raw phones, type, score, strength and regional flag. Three passes of 19 Chromium functions each on static build 29b135e739cb covered the full pair index, accent switching, phrase retrieval, stress shifts, phone layout, spelling repairs, offline reload, service worker diagnostics, sorting and Python parity.

The Poetry Foundation’s [assonance](https://www.poetryfoundation.org/education/glossary/assonance) and [rhyme](https://www.poetryfoundation.org/education/glossary/rhyme) entries distinguish repeated vowel sounds from the stronger ending match. For writers testing a different delivery, the opt-in echo label and stress warning remain important. Echoes require matching final consonants too. Preserving the ordered results does not validate musical preference. Main 337dbdc and its separate phone script were inspected read-only. No deployment.

### P58 · December 18, 2026 · Typing during dictionary startup

On 28ef9a8 the enabled search field could appear before a single uninterrupted dictionary build. Measure responsiveness by starting a 16 ms interval at DOMContentLoaded and recording the largest gap through RHYME_READY, including the last partial interval. The first experiment using only scheduler.yield still produced a median maximum gap of 1,849 ms. [MDN’s scheduler.yield documentation](https://developer.mozilla.org/en-US/docs/Web/API/Scheduler/yield) describes how continuations receive priority. This matters because autocomplete and pad analysis use ordinary timers.

The loader now checks elapsed work every 512 rows and yields after a 12 ms budget, returning through a timer every third pause and on browsers without scheduler.yield. The budget is a scheduling target, not a time guarantee. Decoding reuses split phone arrays and skips splitting on the alternate separator for single readings. No partial dictionary is published.

**Host measurements.** Six fresh Chromium pages per build in alternating pairs at 360 × 780, navigating to forget. Median largest interval gap fell from 1,821.1 to 122.3 ms (candidate range 93.1–191.5). Median dictionary readiness was 2,118.8 versus 2,083.7 ms and first result status 2,243.3 versus 2,211.0 ms. Small differences in total time may reflect noise. The interval measures opportunities to run timers, not touch latency.

In three additional clean sessions, tapping the field and typing forget at 320, 360 and 412 CSS pixels delivered the first input event at 756, 698 and 710 ms from navigation. The harness observed the expected result heading at 2,658, 2,358 and 2,311 ms. Input worked during loading but the results still exceeded two seconds. No device or mobile network claim.

**Verification.** Three paired comparisons hashed all 251,340 ordered word records with syllables, frequency, confidence, parts of speech and every pronunciation in blocks of 5,000, then the five ordered sound indexes, alternate endings and sorted vocabulary. The composite SHA-256 digest agreed across all six pages. Three runs each passed 22 Chromium test functions on eceee4438112. New tests pause startup to replace a pending query and retain a newer draft, and exercise the timer fallback without a scheduler. Regressions included Python parity, echo and suffix coverage, pronunciation filters, long input, offline reload, saved visits, spelling, diagnostics and personal results.

For a writer switching ideas mid-load, the visible results must belong to the last submitted search and leave ongoing edits intact. Further review should isolate JSON parsing, sorting, collection pauses and result painting. Physical keyboard interaction, power and slow-device tests remain open. Main 337dbdc and the separate phone script were inspected read-only. No deployment.

### P59 · December 18, 2026 · Dictionary integrity and startup

On 8345a13 removing one record from words-2.json while keeping valid JSON silently published a 251,339-word dictionary. A writer would have no way to distinguish a missing word from a genuine absence of rhymes. The candidate now rejects this fixture with the shard name and leaves the partial index private.

The build computes SHA-256 over the exact bytes of each of eight word files. Both installation and normal loading use [Fetch request integrity](https://developer.mozilla.org/en-US/docs/Web/API/RequestInit#integrity). A failed load records the shard and retries it once with cache reload. Per-file row counts and total unique vocabulary size are checked too. Legacy manifests without hashes retain count checks only. Integrity checks depend on browser support and matching build metadata. They cover the word files, not all optional data.

**Three offline upgrade trials.** In disposable directories at 320, 360 and 412 CSS pixels, install eceee4438112, replace the files with candidate 8194c64cd811, change one byte of a dictionary shard, and request an update. Each candidate worker became redundant, its cache was absent and the prior build still served forget offline. A local server connection reset occurred during aborted downloads. Three successful update tests separately checked replacement and optional pack migration.

**Startup.** Three instrumented parent loads reached decoded shards at 483, 334 and 353 ms from navigation. Indexing took another 1,443, 1,566 and 1,510 ms, sorting 46, 57 and 38 ms. The loader now indexes 512 rows per synchronous batch, releases consumed rows and retains the cooperative pauses. Six fresh 360 × 780 Chromium pages per version in alternating pairs measured median dictionary readiness at 2,164 versus 1,869 ms and first forget result status at 2,359 versus 2,035 ms. Candidate status ranged from 1,753 to 2,815 ms. Median largest interval gap using P58’s probe was 163 versus 153 ms, with a candidate gap of 339 ms. First status is distinct from actual screen paint. Neither the latency goal nor physical device readiness is established.

**Regression evidence.** Three passes of 24 browser functions each including the isolated successful worker update. New tests abort the first shard request and verify one retry, then independently change a cached spelling without changing size or count, check the offline error, reload online and confirm the repaired word survives another offline reload. Additional coverage included startup drafts, Python parity, complete suffix and echo checks, history, spelling, accents and offline diagnostics. P58’s composite digest of 251,340 dictionary records, ordered sound indexes, alternate endings and sorted words matched in three paired comparisons. Main 337dbdc and the separate phone script inspected read-only. No deployment.

### P60 · December 18, 2026 · Retry a failed dictionary without losing a draft

On 0692281 blocking the dictionary manifest, lexicon or third word file separately left SoundSearch.run rejecting even after network access returned. The loader held one rejected promise for the life of the page. An early lexicon rejection could also precede its handler while indexing continued.

The build embeds word counts and file checksums into the loader, keeping the separate manifest for compatibility. This removes a startup request. Lexicon and theme data now use the same integrity checks as word files for installation and loading. Required files are awaited together before indexing. Concurrent retries share work and intact files are retained until indexing begins. A failed search offers Retry search. The writer can also submit a different search. Automatic restoration reuses the first failure after a probe showed it otherwise issued two extra requests. The new test counts two initial attempts and one successful retry, with one request each for the first shard and lexicon.

**Failure investigation.** The old persistent outage test unexpectedly returned cat rhymes. A worker installed during startup can fulfill the new retry outside [Playwright page routing](https://playwright.dev/python/docs/api/class-page#page-route). That test now blocks workers, still requires a visible error and additionally checks the failing file and retry control. Separate tests keep real worker coverage. [Request cache reload](https://developer.mozilla.org/en-US/docs/Web/API/Request/cache) allows a damaged file to be refreshed after reconnection.

**Three passes on ec7d915649ab.** Each ran 24 Chromium functions including the isolated worker update. Coverage includes rejected lexicon data, shared retries, interrupted files, offline cache repair, startup input, drafts, personal results, history, accents, echoes, suffix winners, ranking, spelling and Python parity. Three paired comparisons matched the P58 composite digest over 251,340 records and indexes.

In three disposable upgrade trials a changed byte in lex.json prevented activation and left 8194c64cd811 usable offline. The local server recorded broken pipes during canceled transfers. In separate 320, 360 and 412 CSS pixel trials, deliberately damage the installed lexicon, open offline, type a new draft, reconnect and tap Retry search. All restored forget and retained the new draft through a subsequent offline reload. No horizontal overflow. Button height was 44.8 CSS pixels. From immediately before reconnect to observed results took 3,379, 2,741 and 3,192 ms respectively with other tests running. This measures recovery, not normal warm search.

**Open scope.** Retaining successful files while waiting for retry costs memory. A failed optional themes download can still leave themes unavailable. Further review should cover long disconnections, other optional datasets, pad-only sessions and low-memory devices. Main 337dbdc and its separate phone script were inspected read-only. No deployment or handset test.

### P61 · December 18, 2026 · Pad and mood recovery

On 7ffcb75, blocking words-2.json at startup left analysis rejecting even after reconnecting and editing the pad. Blocking themes.json instead left only the related-word option even when Themed rhymes was switched on after reconnection. A writer could restore the dictionary from search, but that required leaving the pad.

Retry analysis now starts the shared dictionary recovery directly from the pad and respects the existing edit sequence guard. Typing does not restart the failed download on every edit. Mood downloads can recover on enabling themes or through Retry mood themes. The latter restores the options and the sound engine's membership sets without submitting a search draft. Availability of the optional list does not determine whether the writer can analyze lyrics.

**17.90 evidence.** At 320, 360 and 412 CSS pixels in local touch Chromium, block the lexicon and measure the retained JavaScript heap after network idle, then every minute for five minutes. All three sessions measured 31.05 MiB initially and at every checkpoint, then 78.21 MiB after reconnecting, tapping Retry analysis and recovering scheme AA. With one word file blocked instead, three one-minute trials each measured 27.95 MiB before and after the wait, then 78.22 MiB after successful recovery. These measurements used forced collection as described in [Chrome's memory guidance](https://developer.chrome.com/docs/devtools/memory-problems). They exclude native memory and peak allocation. The sample cannot rule out leaks over longer sessions or predict handset eviction.

**Regression review.** Three passes of 24 Chromium functions on 2825f9a89898 included offline 2,000-line boundary recovery, pronunciation choices, edit history, plan and engine parity, theme filtering at two widths, saved searches and interrupted downloads. The pad retry target measured 43.81 CSS pixels high. After the CSS adjustment, three passes of nine focused functions on a889b5a509e1 verified both retry buttons at least 48 px high, retained plan and text, continued offline analysis, restored mood filtering, no accidental submission of an unfinished query, and pad and search restoration. Separate touch probes confirmed 48 px pad targets and AA recovery at all three widths.

Remaining work includes repeated disruptions, stalled connections, constrained memory and physical keyboard and screen reader testing. No device or release readiness claim. Main 337dbdc and the separate phone script were inspected read-only. No deployment.

### P62 · December 18, 2026 · Recovery from stalled dictionary downloads

At 380788f, holding only themes.json left the dictionary unpublished and the status blank six seconds after DOMContentLoaded at 320, 360 and 412 CSS pixels. Releasing that single request restored all 275 results for “forget” each time. The optional list shared the prerequisite for starting the index.

Index construction now runs alongside the mood request. The mood list gets four seconds and required files get 30 seconds each including the automatic reload. The [abort signal](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort) covers fetch and response consumption. Ordinary early failures still get a second attempt. A deadline expiry goes directly to manual recovery. Required files still need integrity and completeness checks. A late mood list can be requested again from the filter. These deadlines are policy choices. Slow working connections may need a manual retry and background timer throttling can extend the wait.

Local touch Chromium returned 275 results with the mood request still held at all three widths, measured at 4.42, 4.37 and 4.31 seconds from navigation to observation of done. This measures impaired cold startup, outside the two-second target. Three paired offline digest comparisons against the parent agreed on 251,340 records including pronunciations and frequencies, the matching indexes, alternate readings and sorted vocabulary.

Three local passes of 24 browser test functions per pass covered the following.

- Stalled moods followed by successful filter recovery, two consecutive real 30-second stalls of words-2.json followed by same-page recovery, retention of the unsubmitted line, and one fetch each of words-0.json and lex.json. The initial harness left intercepted routes pending after browser cancellation. The final tests release each route after verifying the timeout.
- Two critical Chromium memory pressure notifications per pass, each paired with explicit removal of one cached file (word shard, then lexicon), offline restart, online tap to recover, and another successful offline restart. This simulates loss deterministically. OS-driven eviction and process termination remain open.
- 21 existing functions including Python parity, search during indexing, altered data rejection, service worker repairs, offline packs, touch navigation, mood intersections, pad history and pronunciation selections.

#### Research and review

The [archived B-Rhymes listing](https://b-rhymes-dictionary-ios.soft112.com/) describes offline access in Pro. This qualifies the earlier Android outage observations because editions and platforms differ. [Lyrical's listing](https://apps.apple.com/us/app/lyrical-songwriting-lyrics/id1482021678) advertises suggestions during writing and per-line counts. A useful follow-up is to test whether typing through reconnect changes a draft, cursor or selected reading in comparable editors. These are listing observations only. Hands-on comparisons and independent current availability checks remain open.

Main 337dbdc and its separate phone script inspected read-only. No deployment or physical device verification.

### P63 · December 18, 2026 · Related words, phrases and emotion filters

At ae415aa, holding the association vocabulary left “night” displaying “Finding sounds…” after 6.5 seconds at 320, 360 and 412 CSS pixels. Manually aborting the download brought back 357 rhyme results. In a second test at the same widths, replacing the related-word query file with an equal number of zero bytes produced zero results. Removing the interception and repeating the lookup still returned an empty list because the app kept the damaged vectors in memory.

The build now includes SHA-256 values for 78 association assets, feelings and expressions. [Fetch integrity](https://developer.mozilla.org/en-US/docs/Web/API/RequestInit#integrity) checks bytes before the app uses them. A failed association or emotion request gets a fresh fetch on the next attempt. A five-second per-file deadline includes reading the response. Sequential requests can take longer overall. A missing emotion filter does not return unfiltered results. Related-only failures explain the download problem. Writers can retry partial or failed searches without resubmitting an unfinished line.

Three local Chromium passes of 34 browser functions each included five new tests and 29 regressions. Each pass covered the following.

- Stalled vocabulary and emotion downloads, a failed binary request, same-size corrupted cached vectors, valid JSON with wrong emotions and pronunciations. Verified same-page retry, matching visible related words after another offline restart, intact drafts, a retry target at least 48 CSS pixels high at 320 px, and Grief including “regret” and excluding “jet”.
- Service worker upgrade and offline pack recovery, phrase timeouts and malformed responses, cache loss, failed required downloads, dictionary startup, pad history, mobile navigation, Python parity and filtering.
- Separate comparison at 320, 360 and 412 px using the 16 directive words plus “night” in all three modes. At each width all 51 searches were nonempty and ordered digests of word, strength, type and theme flag matched the parent across 4,631 rows. This checks preservation of existing rankings. Independent relevance judgments remain open.
- Three file checks agreed on 90 unchanged data files totaling 25,671,805 bytes with matching build digests. The embedded manifest grew from 800 to 7,058 bytes. The existing lazy association downloads remain lazy.

Open work includes paced low-bandwidth transfers, physical memory eviction, verifying optional definitions, and checking how retry affects focus and spoken feedback on a handset. The five-second choice can still interrupt a slow transfer. Main 337dbdc and its phone script inspected read-only. No deployment or readiness claim.

### P64 · December 18, 2026 · Dictionary accuracy, offline repair and slower transfers

At e4739d7 a substituted, syntactically valid definition for “regret” appeared with the WordNet attribution and persisted after reopening the row at 320, 360 and 412 CSS pixels. Separately, replacing the R, S and T files in a saved pack with empty JSON objects left the old panel reporting offline success and hiding the save button in all three checks. Checking a filename alone missed the damage.

The loader now checks all 26 WordNet files against the build before displaying senses or offering synonyms. Three independent file comparisons verified all 116 digests against 39,537,392 unchanged bytes. The embedded manifest grew from 7,058 to 9,190 bytes. Pending lookups share a request independently of the three completed files kept in memory. The diagnostics panel distinguishes file presence from verified contents. Saving or explicitly checking verifies cached bodies and downloads only missing or damaged data. Checks use three workers and a 30-second fetch deadline per pack file. The full pack is not scanned on ordinary searches.

Three local Chromium passes of 26 browser test functions each included these checks.

- Offline rejection of an equal-size changed gloss, Enter to retry, focus retained in the definition, draft and expanded result retained, then another offline reload. An early test fixture fetched through the service worker and sometimes put the original response back after injecting damage. The failing snapshot showed the original gloss. Fixture setup now bypasses this competing cache write with no-store.
- One R request across five expanded rows and four initials. Stalled synonym lookup followed by a successful touch retry with original lyric and selected word intact. Both retry controls measured at least 48 CSS pixels high.
- A damaged pack failed verification offline. Reconnecting and retrying fetched only the damaged R file, then displayed the correct sense offline. Other checks covered upgrades, pressure simulation, damaged related data, opt-in external meanings with mocked responses, deep back navigation, songwriting tools, and Python search parity.

#### Paced network experiment

A local server sent 14 pieces over 6.5 seconds for the association vocabulary and the R definitions, and over 1.3 seconds for the query vectors. At three touch widths both parent attempts for “night” related-only failed near five seconds. With the revised retry budget the initial attempt still exposed the failure promptly. The next attempt returned 16 rows in 8.00, 8.27 and 8.21 seconds. Definition retries completed in 6.91, 6.76 and 7.15 seconds. These are wall times under simulated slow transfers. They do not measure warm search speed. The 30-second retry budget applies per failed file, so a second slow file may still need another attempt.

#### Comparison with published results

Compared RhymeZone's published rhyme pages retrieved December 18 with Rhymes only at flexibility zero. Counts use the page header and the local result array. The sites apply different rules for stress, names and compounds, so counts measure breadth under each setting and cannot establish accuracy.

| Query | RhymeZone page count | Local strict count |
| --- | ---: | ---: |
| [forget](https://www.rhymezone.com/r/rhyme.cgi?Word=forget&typeofrhyme=perfect) | 1411 | 96 |
| [orange](https://www.rhymezone.com/r/rhyme.cgi?Word=orange&typeofrhyme=perfect) | 3 | 0 |
| [purple](https://www.rhymezone.com/r/rhyme.cgi?Word=purple&typeofrhyme=perfect) | 21 | 0 |
| [silver](https://www.rhymezone.com/r/rhyme.cgi?Word=silver&typeofrhyme=perfect) | 8 | 1 |
| [month](https://www.rhymezone.com/r/rhyme.cgi?Word=month&typeofrhyme=perfect) | 2 | 0 |

For “forget” the same 11 directive examples were checked for exact case-insensitive membership, excluding the query itself. The published list contained five, all single words. The local strict list contained nine, including all five phrases ending with the same vowel and final T. The difference among single words was “internet”, classified locally as a stress shift (82). “Something I said” ranked as Close (89). All 11 appeared at flexibility 100. Three local passes agreed. This is a small preselected example set. The published pages were indexed snapshots, some up to four weeks old. It remains necessary to review missed rare forms, perceived usefulness, and additional competitors.

Physical focus and screen reader behavior, real cellular conditions, memory limits, and cross-browser storage eviction remain open. Main 337dbdc and its separate phone script were inspected read-only. No deployment.

### P65 · December 18, 2026 · Rare exact endings

At 54cbed9 the 251,340-entry index lacked three documented spellings. Strict purple returned nothing and silver returned only quicksilver. The development build adds two nouns and a verb to the shared index. Short definitions and pronunciation sources are available offline in the expanded result. Rows say Rare. The existing zero fallback for missing frequency measurements applies. No popularity estimate was added.

- [Curple](https://en.wiktionary.org/wiki/curple) has a rhotic reading matching the two syllables of purple from the stressed vowel on. [Merriam-Webster](https://www.merriam-webster.com/dictionary/curple) marks the word Scottish.
- [Empurple](https://www.merriam-webster.com/dictionary/empurple) has an unstressed first syllable followed by the same two-syllable rhyme.
- [Chilver](https://en.wiktionary.org/wiki/chilver) matches silver with a different onset. [Merriam-Webster](https://www.merriam-webster.com/dictionary/chilver) identifies dialect use in England.

Readings were transcribed into the app's rhotic phone set. These regional notes describe vocabulary use. They do not establish uniform pronunciation across regions.

#### Scope of the comparison

Reviewed the P64 RhymeZone lists for [orange](https://www.rhymezone.com/r/rhyme.cgi?Word=orange&typeofrhyme=perfect), [purple](https://www.rhymezone.com/r/rhyme.cgi?Word=purple&typeofrhyme=perfect), [silver](https://www.rhymezone.com/r/rhyme.cgi?Word=silver&typeofrhyme=perfect) and [month](https://www.rhymezone.com/r/rhyme.cgi?Word=month&typeofrhyme=perfect). Of 34 distinct spellings, seven are now indexed, including estimates. A spelling in the index alone does not qualify it for strict results. Many compounds repeat the search term. [Gorringe](https://en.wiktionary.org/wiki/Gorringe) is a surname with a documented British reading that differs from our generated final consonants. [Sporange](https://en.wiktionary.org/wiki/sporange) has competing pronunciations including a humorous variant. [Hirple](https://en.wiktionary.org/wiki/hirple) has different English and Scots entries. These need separate pronunciation and regional review. No strict match was forced for orange or month.

#### Verification

- Three Chromium comparisons at 320, 360 and 412 CSS pixels each returned two strict results for purple and two for silver. Forget retained its 96 strict results and the same nine directive examples. Orange and month remained empty at zero flexibility.
- An initial index diff caught an unintended inferred noun tag on “chilvers”. Keeping the new tags out of general inflection inference fixed it. Three complete comparisons preserved every original serialized word record in order and added only the three reviewed entries. A fresh rebuild reproduced the static files byte for byte.
- Three paired runs covering 17 queries in all three modes retained 4,631 prior results per run with identical membership, strength, type and theme flags after separating new entries. The order check detected changes in positions 11–20 of the retained purple rows in rhyme and combined modes. Adding two perfect matches shifted the existing 20-row phrase grouping window. The other 49 comparisons retained order.
- Three local runs each passed 227 Python and Node-backed cases with a pytest deprecation warning. Three runs of 27 Chromium functions covered search, spelling, navigation, offline recovery, dictionary details, lyric readings and parity. After clarifying regional labels, three further runs of seven functions checked the final build including one-tap definitions, both directions of each match, syllables, parts of speech, frequency filtering and 320 px layout.

Rare vocabulary coverage, actual listener judgments, accent-specific names and the other open review items remain incomplete. Main 337dbdc and its phone script were inspected read-only. No deployment.

### P66 · December 18, 2026 · Adjusted embedded sounds and secondary stress

At 0b6001d the Embedded filter compared a transformed query with the original first vowel before checking pronunciation. At 320, 360 and 412 CSS pixels it missed pencil and penalty for pin under Pin/Pen, lucky for book and bloodhound for good under STRUT → FOOT, and thoughtful for cot under Cot = Caught. Expanded rows also displayed the result's ending even when the matching sounds were in the middle.

The new preliminary check keeps possible source phones for the first two sounds, including consonant substitutions and a possible intervening R. Full scoring still checks the complete adjusted sequence, so context matters. The details show the sounds within the result and distinguish adjustments to the query from changes to the result.

The STRUT → FOOT option previously applied to AH1 but missed AH2. It now preserves both stress levels while leaving reduced AH0 alone. [Research on Northern English](https://pure.manchester.ac.uk/ws/files/126239709/strut_foot_paper_final.pdf) describes speaker variation. This is a selectable sound rule. Individual speakers vary. On the parent, six pairs including book/potluck and good/lifeblood were missing in both directions at default flexibility with the option enabled. An initial fix restored only one direction of look/starstruck. The dictionary already provided the pronunciation but lacked a part of speech. The [documented adjective](https://www.merriam-webster.com/dictionary/starstruck) now has an offline meaning. Three comparisons of 251,343 serialized entries found only the added adjective tag. All six pairs now return at strength 82 in both directions with the adjustment. They stay out of strict results.

#### Verification

- Three local runs each passed 227 Python and Node-backed cases with a pytest deprecation warning, and 25 Chromium functions. Touch tests covered query-only and result-only changes, offline expansion and 320 px width.
- A separate build used a full adjusted phone sequence comparison in place of the new preliminary check. At three widths all 12 embedded probes including the seven adjustments agreed on ordered digests of words, readings, types and scores. This isolates candidate selection. Both paths share the scoring code.
- Three paired runs of 51 ordinary searches across all three modes agreed on 4,637 rows per run comparing word, type, strength and theme flags with starstruck excluded. No ordering differences remained in that set.

#### Timing

Seven word-only Embedded searches per width ran offline in fresh local Chromium pages after dictionary startup, alternating build order between widths. The probes were pin twice under Pin/Pen, book and good under STRUT → FOOT, cot under Cot = Caught, and cat with and without flapping. Median engine time fell from 271 to 81 ms over 21 observations per build. The candidate ranged from 34 to 159 ms with 13 of 21 under 100 ms. The parent ranged from 156 to 596 ms. Rendering, cold startup and physical handset performance are outside this measurement. Embedded search still visits the vocabulary and broad queries remain expensive.

Regional names, further missing word tags, wider accent coverage and listener evaluation remain open. Main 337dbdc and its separate phone script were inspected read-only. No deployment.

### P67 · December 18, 2026 · Embedded search cost and vocabulary audit

Based on e2e022d. Offline PinPen “pin” returned 5,285 words and exceeded 100 ms in all six initial observations at 320, 360 and 412 CSS pixels (101–139 ms). The previous prefix check still visited 251,343 records per target reading. While building the dictionary we now group IDs by each stressed or unstressed vowel token and the following phone, including word-final vowels. Three counts found 366,624 memberships in 1,530 buckets. “pin” with the merger visits 13,343 memberships before deduplication, plain “cat” visits 1,594. Context, stress and eligibility still apply after retrieval. Vowelless queries retain a scan. Embedded scoring skips construction of unused family, assonance and consonance keys.

Three paired Chromium runs, alternating order at the widths above, used a loaded dictionary offline and timed SoundSearch.run in Words / Embedded for pin (PinPen), book (North), cot (Merged), pin again, good (North), cat (plain and Flap). Parent median 84 ms, range 46–154, 13/21 under 100 ms. Candidate median 14 ms, range 5–91, 21/21 under 100 ms. The median post-GC JS heap after these searches grew from 80.24 to 82.07 MiB. With regression suites competing for CPU a separate run reached 372 ms on the candidate, with 18/21 under 100 ms. These measurements exclude startup and display and cannot establish handset latency. Measure first-use cost and broad single-vowel rendering on representative devices.

All three widths matched exhaustive adjusted scans by ordered word, score, type and raw reading for pin, book, cot, odd, bid, cat, singing, cold, good, dad, reader, see, hm, fs, nonrhotic see, northern book and cluster-reduced mind (book repeated). Three comparisons of 17 standard queries in three modes retained all 4,637 rows in order by word, strength, type and theme flag. Each of three local passes also passed 28 browser functions including full bucket membership, startup with and without scheduler, offline search, navigation and parity, plus 227 Python tests with an anyio pytest deprecation warning.

Three vocabulary audits counted 83,654 untagged rows below frequency 4.5 after excluding g2p, case-only and lyric spellings. Across all packaged definition files, zero exact keys and 43 keys with hyphens removed matched these rows. Examples include offline/off-line, ceasefire/cease-fire and coworker/co-worker. The count includes names and uncertain spellings. Removing punctuation alone cannot verify a sense. No tags or eligibility rules changed.

[Rhymer’s sound-position guide](https://rhymer.com/) distinguishes opening sounds through the first vowel from full first syllables. Our Beginning option accepts one opening phone and rewards a second. Alliteration uses the onset. Neither guarantees the full syllable. Review explicit controls and syllable boundaries before offering those categories. Main 337dbdc and the separate phone preview were inspected read-only. No deployment.

### P68 · December 20, 2026 · Multisyllabic line endings and dictionary transfer

At 91d9a2e the Lyrics Pad grouped sounds across several words but discarded every group whose lines ended on the same word. This hid the three matching syllables in “take it back” and “make it back” at 320, 360 and 412 CSS pixels. The new test failed at all three widths with an empty suggestion. The pad now compares the words that contribute to each matched sound sequence. A repeated ending phrase stays excluded even when preceding words differ. Unknown readings still break the sequence and a blank line still ends the stanza. The original lyrics and line scheme are preserved.

Three focused runs each passed nine local Chromium 158 cases using Playwright 1.62.0. Each included all three touch widths, an offline lyric draft with multisyllabic line suggestions, line counts, cadence and repetition, unknown readings, cross-stanza separation, and unchanged pad text. Other cases verified estimated cadence, consistent stanza choices, marked “king-dom” and possible unmarked “cat-nip”, and word label alignment for the loaded “forget” rows with all six requested syllable counts. The internal-phrase test checked Python parity for the quoted, elided and slang verse and checked selected pronunciations offline. Each run emitted one pytest plugin deprecation warning. These are local browser checks on specific fixtures. Handset rendering, listener judgments and wider dialect coverage remain open.

Each focused run also compared the complete ordered inventory of 251,344 browser and Python word records, including every reading. The eight main static dictionary shards total 8,716,763 bytes after the phone codebook in 91d9a2e, versus 11,537,105 bytes in 56b6376. Compressing each shard independently with gzip level 6 gives 2,634,305 bytes versus 2,939,283 bytes, a 10.4% reduction. This measures built files under a consistent compression setting. Actual network transfer and startup latency depend on the host, browser and cache.

The work used the verified development branch. Main and the separate phone preview were left untouched. The unlinked Netlify project was inspected read-only.

### P69 · December 20, 2026 · Closed compound spellings

Reproduced the 43 closed spellings from P67. Twenty-four have the same ordered phones and stress as their hyphenated entries, 14 differ only in stress, one shares some readings after removing stress, and four share no complete phone sequence even after removing stress. Their WordNet senses also vary in suitability. For example, the first “off-line” sense in the bundled data describes a transport route. [Cambridge’s offline entry](https://dictionary.cambridge.org/dictionary/english/offline) documents the separate computing sense.

At 559ec84 the index already contained pronunciations for “ceasefire” and “coworker”. Verified-word mode found “cease-fire” for “fire” and “co-worker” for “worker”. The closed spellings were missing because they lacked noun tags. The development build now includes both as verified nouns and reuses the hyphenated WordNet noun senses with the alternate spelling identified in the result. The build checks the bundled readings before assigning the tags. [Cambridge records ceasefire as a noun](https://dictionary.cambridge.org/dictionary/english/ceasefire), [Collins records cease-fire](https://www.collinsdictionary.com/dictionary/english/cease-fire), and [Cambridge records coworker and co-worker as regional spelling variants](https://dictionary.cambridge.org/dictionary/english/coworker).

Three focused Chromium runs passed nine cases each. The offline browser tests returned both spellings once each at 100/100, confirmed noun filtering and expanded the saved WordNet sense at 320, 360 and 412 CSS pixels. The full index comparison found only two changed noun tags across 251,344 entries. Among 26 definition files, only the C file changed. Eighteen verified Python search probes retained 306 prior rows in order with the same fields and added the two intended results. The 228 non-browser cases passed, and the server stress run met its three thresholds. The local pytest harness emitted one plugin deprecation warning per pass. The remaining 41 candidate spellings need individual contextual review before any changes.

### P70 · December 21, 2026 · Sound explanations and acceptance checks

At 9953e42 the assonance and consonance details both showed “AE T → AE T” for cat/hat. The result panel now names the matching component. Assonance shows the shared ending vowel AE, consonance shows the shared ending consonant T, and cat/cap in Beginning shows the shared K AE. The display uses the adjusted pronunciation selected by the search. The result still shows its classification and strength, and the usual end-rhyme detail shows the two endings. The pronunciation row identifies its syllable breaks as estimates. This change applies to the result explanation and leaves search scoring alone.

Three independent local Chromium 158 runs each passed 15 cases. At 320 CSS pixels the new offline regression checked the explanations above, the 100-point scale, the two displayed syllables of “regret”, and strict matches for debt/bet, knight/night and write/right. WordNet fixtures confirmed parts of speech, synonyms, antonyms, usage examples and the related expression “true cat”. These checks apply where the corresponding dictionary data exists. Speech playback and professional phonetic transcription remain open.

The same runs checked that four anchor results retained their place as flexibility increased, and tested the theme intersection, documented slang, and eight formats for spoken numbers. The layout test covered portrait and landscape with touch, the beige light theme and bordered word rows. The continuity tests checked the submitted term, settings, result expansion and scroll position when navigating between the lyrics pad and results, refreshing offline and reopening in the same browser context. App switching on an actual phone remains open. Each local run reported one pytest plugin deprecation warning.

GitHub Actions run 109 passed 447 tests before reporting two setup failures. The offline repair case remained at “103 files left” after its initial tap. The preview isolation case reached the stable draft again and found an automatic version where the fixture needed a manual save. The test now waits for the first search to settle, requires the pack setup to start, and confirms the stable-site manual save before navigating. The repair and phone-preview checks still exercise touch interactions. Two targeted local reruns passed three cases each after these fixture changes.

### P71 · December 22, 2026 · Protect the draft before clearing it

At `61b110e`, confirming Clear emptied the editor even when the history backup failed. Two offline regressions reproduced the problem with malformed history and a quota error limited to the history key. Clear now waits for confirmation and permits a change only after its draft-history handler accepts the backup. A failed backup preserves the editor, saved text and existing history and shows an explanation next to the pad controls. After storage recovery, the same clear succeeds, and the prior lyrics can be restored from history after offline reload.

Three fresh Chromium 158 runs passed eight cases each in 54.25, 57.19 and 52.88 seconds. The set covered the two clear failures, two equivalent import failures, manual and automatic saves, offline undo and pronunciation choices, and storage isolation in the locally built phone preview. The public branch at `337dbdc` was inspected read-only. Development loads its own draft-history script, and the test verified that the preview uses a different history key and service worker. Clear protection is verified in the static builds. Cross-tab editing and physical storage eviction still need separate checks.

Three Python 3.12.16 runs of `test_ci_annotations_include_locations_and_omit_private_values` passed. Each run deliberately induced two test failures and one setup error in a child process. The outer assertion checked all three file and line annotations, project frames, revision, the 360 × 800 browser context, the local failed resource path, exclusion of a stale browser page and omission of the synthetic private values. This covers the formatted diagnostic annotations and summary for those inputs.

### P72 · December 22, 2026 · Keep recent searches current across open tabs

At `a2cb6be`, an open tab still showed only “forget” after another tab searched for “silver”, “orange” and “silver” again, even though both tabs shared the same stored history. The list now updates on local-storage changes from the other tab. It restores focus to the previously focused item when it survives the update and moves focus to the Recent summary if the item is removed. Both paths preserve the current scroll position.

Three local Chromium 158 passes of eight cases finished in 44.62, 42.96 and 46.46 seconds. A 360 × 800 offline test checked history order and deduplication, cross-tab clearing, focus retention and fallback, empty history after reload, and preservation of the pad and Word bank. The same set verified the legacy server's persistence and reopening behavior across mobile, tablet and desktop widths and stable/preview isolation. This covers sequential shared-history changes. Simultaneous lyric edits and browser or handset storage eviction remain open.

### P73 · December 22, 2026 · Use the actual first word in opening-sound search

At `a2cb6be`, an opening search for “qxzqzq cat” silently used “cat” as its first syllable. The same fixture showed results at 320, 360 and 412 CSS pixels. The four beginning-sound modes now require a usable first word. When an opening search cannot resolve it, the empty state offers spelling correction or Read as. Opening vowel and Alliteration also respect a known first-word boundary. The related-word path can still use associations from the known ending, and the end-rhyme path still finds “hat” at 100 for the same fixture.

Three local Chromium 158 runs passed nine cases each in 50.01, 54.01 and 51.19 seconds. They checked the missing first word offline at all three widths, explicit replacement with “cat night”, the separate “red night” and “reed night” openings for “read night”, the estimated “cattle” boundary, the Pin/Pen control, personal lines, other opening results and combined filter and sort fixtures. Read as is explicit. By default the app still uses a dictionary reading for the earlier words in a phrase. No claim of complete syllabification or smartphone performance follows from these fixtures.

### P75 · December 22, 2026 · Protect the pad from a stale tab

At `82e1250`, opening one draft in two tabs let the older tab overwrite newly saved lyrics on its next edit. Its status reported “Saved”. Each pad now checks the previously saved value before writing or clearing. When the stored draft differs, both the active text and the other saved text are preserved. The conflicted tab can download its text or keep a local version in Draft History, then reopen the saved draft. Retrying after an initial read denial works when storage comes back and an earlier draft is absent. An existing different draft remains protected.

Three fresh Chromium runs passed ten cases each in 59.51, 64.05 and 60.63 seconds. An additional combined run passed ten cases with the final conflict message in 58.96 seconds. Tests covered overlapping edits across two offline tabs, recovery through a saved version, quota failures, initially blocked reads with and without an earlier draft, draft clear and import, undo and preview isolation. The compare and write use separate local-storage operations. A same-instant race across browser processes remains open under 17.17. This work also leaves per-tab search preferences and Word bank conflict behavior for their own cases.

Verified changes were published to the development branch in `a2cb6be`, `24d30cd`, `88d168b` and `82e1250`. P71’s [GitHub workflow](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51013479547) succeeded. The P72 application and test files passed all 452 local Python and Chromium tests in 705.19 seconds on Python 3.12.16 and Chromium 158. The separate local worker suite passed 12 cases. Later development commits have their own CI runs.

### P76 · December 22, 2026 · Creative phrase matches and complete result lists

At `82e1250`, an empty strict phrase search did not offer the vowel-echo shortcut until flexibility reached Creative. An empty end-rhyme search with at least two available vowels now offers the opt-in shortcut at any flexibility. In the tested phrase search, “door hinge” appears as a Vowel echo for “orange”. The query spelling stays intact. Returning to strict end rhymes removes the creative result. The documented performed example provides an external reference for why a writer might choose that mode. [60 Minutes interview](https://www.cbsnews.com/video/eminem-rhymes-the-word-orange-60-minutes-archive/), [captioned interview transcript](https://smartplayer.captionsync.com/play.php?vid=1757089344swccaptioning_aa07eb0ab8922732).

Each of three fresh Chromium 158 runs passed three browser cases in 37.06, 33.06 and 32.52 seconds. At 360 × 800 offline, the common view showed 30 results and Full results exposed all 1,589 word matches for “night” at maximum flexibility. Thirty-nine explicit batches reached the final row. The test compared every displayed word and rank with the engine and recovered the last expanded result and scroll position after reload. The maximum synchronous time for a single append was 3, 3 and 2 ms across runs. These measurements exclude browser paint and actual touch latency. The check covers the static app. The legacy server's own configurable query limits and listener evaluations remain separate.

### P77 · December 22, 2026 · Give stress alternatives a usable context

At `82e1250`, the search and pad offered phone codes for all 16 readings of eight common words without examples for choosing between meanings. Each reading now has a short original context example keyed by its phones. The eight pairs are conduct, content, contest, contract, digest, permit, project and subject. The examples distinguish attested senses and preserve the dictionary order and all pronunciation records. Merriam-Webster lists alternate stress for some uses of “conduct”, “contest”, “contract” and “permit”. The examples provide one context for each reading. [Conduct](https://www.merriam-webster.com/dictionary/conduct), [content](https://www.merriam-webster.com/dictionary/content), [contest](https://www.merriam-webster.com/dictionary/contest), [contract](https://www.merriam-webster.com/dictionary/contract), [digest](https://www.merriam-webster.com/dictionary/digest), [permit](https://www.merriam-webster.com/dictionary/permit), [project](https://www.merriam-webster.com/dictionary/project), [subject](https://www.merriam-webster.com/dictionary/subject).

A local source check matched all 16 phone sequences between CMUdict, the built index and the examples. The eight index frequencies matched the packaged wordfreq values. The expected noun and verb entries were found in the checksummed Princeton WordNet archive, and all eight words were present in the GloVe and ConceptNet Numberbatch association vocabulary. Its metadata names both sources. The association source archives were outside this check. [WordNet](https://wordnet.princeton.edu/), [wordfreq notices](https://github.com/rspeer/wordfreq/blob/master/NOTICE.md), [Stanford GloVe](https://nlp.stanford.edu/projects/glove/), [Numberbatch provenance and license](https://github.com/commonsense/conceptnet-numberbatch#license-and-attribution).

Three Chromium 158 runs passed four cases in 42.01, 45.59 and 44.28 seconds. At 320 CSS pixels offline, both contexts appeared in the search pronunciation menu and in the occurrence-specific pad menu. Selecting the verb reading in a strict search brought back “reject”, and expanding it identified the specific performed query. The existing dictionary, pad and Python parity cases passed. The lyrics were unchanged throughout the pad test.

For 2.1, the approved source documentation distinguishes wordfreq data terms, GloVe’s PDDL and Numberbatch’s CC BY-SA conditions. The current extraction scripts rely on previously downloaded inputs and the repository does not pin the source revisions for every derived phrase, frequency and vector file. Verify those inputs and package the applicable attribution before claiming the vocabulary license audit is complete.

### P78 · December 22, 2026 · Respect reduced motion while scrolling

At `a5fe173`, the shared stylesheet disabled animations and transitions for a reduced-motion preference but still set smooth scrolling in the server-served interface. Three cases reproduced the behavior at 375 × 812, 768 × 1024 and 1,366 × 900. The shared stylesheet now applies immediate scrolling in reduced-motion mode. Three reruns each passed six cases in 8.09, 8.06 and 7.51 seconds. They checked computed scroll and animation styles, keyboard navigation in autocomplete, visible search results, and restoration of the default styles when the preference changed. The static interface already used immediate scrolling. The checks cover browser-emulated preferences and leave real-device interaction for acceptance testing.

### P79 · December 22, 2026 · Draft touch targets and scoring controls

At `d0efe01`, testing with larger text showed 44 CSS pixel heights for pad actions and some draft-history controls. Three fixtures failed at 320, 360 and 412 CSS pixels. The touch layout now gives editor actions, history summaries, Save a version, Restore version and the file picker a minimum of 48 CSS pixels. All eight inspected controls passed width and height checks, the file-picker button had the expected minimum, and each viewport fit without horizontal overflow. The tests also confirmed the draft text through opening, saving and inspecting a version. A complete audit of the remaining results, filter and Line helper controls is still open.

The controlled scoring test compared “hat”, “cap” and “cot” for “cat”. End-rhyme strengths were 100, 73 and 48. Assonance returned 100 and 70 for the first two and excluded “cot”. Consonance returned 100 and 64 for “hat” and “cot” and excluded “cap”. The weak-vowel “can” / “fun” pair contributed 55. “Forget” / “internet” contributed 82 in both directions with different labels. The fixture was corrected after the first run showed that the forward direction uses Stress shift and the reverse direction uses Secondary stress. The scores were already consistent. “Regret” and “debt” both matched “forget” exactly. The shared stress pattern added three points for “regret”, and the cadence filter excluded “debt”. The three-vowel phrase echo “never met” / “better yet” contributed 0.6 additional vowel points. These controlled cases verify the ranking contributions on the tested sounds. Evaluating their artistic weights against writer and listener judgments remains open.

Three runs passed all seven offline Chromium 158 cases in 49.36, 43.31 and 48.04 seconds. They included the existing ranking breakdown, stress-threshold and optional emphasis regressions.

### P80 · December 22, 2026 · Verify browser restart and core network boundaries

Three fresh runs of three Chromium cases passed in 41.70, 39.96 and 40.52 seconds. A 360 × 800 browser process saved a submitted “forget” search, alphabetical sorting, an expanded result at position 46 and scroll position 2,250. After navigating away and closing Chromium, a new process opened the same profile offline at the app root. The test verified all four values and the active service-worker controller. The first harness attempt failed before navigating because it tried to start a second Playwright driver inside an active synchronous fixture. The corrected harness shares the driver and launches separate browser processes. Storage eviction and OS app switching remain handset checks.

Three other runs each passed three cases in 31.71, 31.53 and 34.30 seconds. With the service worker disabled in the network observation case, the browser could use rhyme search, result definitions, Word bank, related words, Line helper and Lyrics Pad when only same-origin files were allowed. The observed requests included the local pronunciation, association and WordNet data. No cross-origin request was recorded during the core workflow. The static bundle has no font or remote manifest dependency in that path. Separate mocked cases verified opt-in Wiktionary and AI features. This check covers dependency and request destinations for the exercised flows. It does not measure production hosting or handset network performance.

### P81 · December 22, 2026 · Server stress and memory follow-up

Three isolated local Python 3.12.16 runs of `python tests/stress.py` at `19a1d0b` passed the existing limits. The same fixed-seed fixture exercised 10,000 cold and 10,000 warm in-process queries, 2,000 cold and 2,000 warm HTTP queries at concurrency 16, and 309 related-word HTTP queries at concurrency 16.

| Measurement | Run 1 | Run 2 | Run 3 | Existing limit |
| --- | ---: | ---: | ---: | ---: |
| Cold engine p95, ms | 9.03 | 9.46 | 10.06 | < 50 |
| Cold HTTP p99, ms | 154.72 | 189.53 | 132.81 | < 200 |
| Warm HTTP p99, ms | 55.76 | 71.96 | 63.03 | — |
| Related HTTP p95, ms | 763.97 | 917.87 | 883.71 | < 2,000 |
| Standalone engine peak RSS, MiB | 662.4 | 662.3 | 662.4 | — |
| Server master and four workers total PSS, MiB | 2,264 | 2,263 | 2,277 | — |

Rechecked the old failed and passed runs on the same `4935592` commit. Cold engine p95 changed from 11.37 to 5.62 ms and cold HTTP p99 changed from 213.94 to 50.11 ms, with server process memory near 2,277 MiB in both attempts. The logs lack per-request phases and scheduling telemetry for the shared runner. The current measurements establish variability and the server’s current memory footprint. The historical cause remains unconfirmed, so 17.6 stays open. Browser memory and device testing remain separate. [Original workflow and rerun](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/49705115155).

### P82 · December 22, 2026 · Spoken pronunciation and standalone collection pauses

At `19a1d0b`, three new browser passes each agreed with all 32 strict expectations based on American English pronunciations from an independent dictionary. The 18 expected hits covered irregular spellings, silent letters, and both readings of two homographs. The 14 expected exclusions covered similarly spelled nonrhymes and explicitly selected homograph readings. “Colonel” and “kernel” match in both directions. “Height” and “weight” stay separate. “Wound” matches “bound” with all readings and loses it when the injury reading is selected. The test checks 100/100 entries in both directions for the symmetric pairs. This is an exact-rhyme sample for documented speech, with sung and rapped delivery still open. [Colonel](https://www.merriam-webster.com/dictionary/colonel), [kernel](https://www.merriam-webster.com/dictionary/kernel), [cough](https://www.merriam-webster.com/dictionary/cough), [bough](https://www.merriam-webster.com/dictionary/bough), [height](https://www.merriam-webster.com/dictionary/height), [weight](https://www.merriam-webster.com/dictionary/weight), [wound](https://www.merriam-webster.com/dictionary/wound), [bound](https://www.merriam-webster.com/dictionary/bound), [read](https://www.merriam-webster.com/dictionary/read), [red](https://www.merriam-webster.com/dictionary/red).

Four offline Chromium 158 tests passed per run in 41.03, 42.93 and 41.53 seconds, including result explanations, the two stress choices and Python/browser parity.

A standalone Python 3.12.16 profile timed the fixed-seed 10,000-query stress sample with `gc.callbacks`, without changing the `(700, 10, 10)` thresholds. Each fresh process saw 13,158 generation-0, 1,196 generation-1 and two generation-2 collections during a lookup. The second and third generation timings were consistent by fixture index. Callback times below measure elapsed time inside those collections, including any host scheduling delays.

| Lookup number | Generation | Run 1 elapsed / collection, ms | Run 2 elapsed / collection, ms | Run 3 elapsed / collection, ms |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 1 | 993.88 / 992.55 | 977.66 / 975.68 | 1,068.96 / 1,067.08 |
| 93 | 2 | 1,135.91 / 1,125.85 | 1,253.92 / 1,241.09 | 1,251.04 / 1,237.56 |
| 9,168 | 2 | 1,250.31 / 1,239.27 | 1,205.06 / 1,190.05 | 1,451.32 / 1,438.69 |

These collections explain the three longest standalone lookups in each run. Some shorter outliers had no timed collection or a substantially smaller collection. The serving process already freezes its startup objects before forking. The shared-runner HTTP variance in 17.6 therefore remains a separate investigation. A standalone representation that reduces the tracked index graph would require a compatibility and memory review before changing the engine.

### P83 · December 22, 2026 · Connection recovery and cold startup

At `1f5044e`, three fresh Chromium 158 runs passed 11 recovery cases each in 141.94, 141.56 and 137.07 seconds. The checks covered timeouts, HTTP errors and malformed phrase data, stalled and disconnected dictionary shards, loss of cached data, repair of a damaged offline copy, and retries for mood, association, definition and synonym data. The tests exercised recovery from the same page and checked the applicable draft, input and cache state. The fixtures simulate interruptions in Chromium. Physical handset behavior remains an acceptance step.

Three separate cold `forget` measurements used gzip, 80 ms latency, a 10 Mbps download limit, Chromium CPU throttling at 4× and service workers blocked. At 320, 360 and 412 CSS pixels the final word shard finished at 2,874, 2,875 and 2,725 ms. The eight word shards transferred 2,634,310 encoded bytes per run. The dictionary became ready at 14,086, 13,487 and 14,580 ms and the first result was observed at 14,687, 14,176 and 15,333 ms. The app remains above the two-second target for a usable search. These are emulated measurements. Browser scheduling and index construction account for most of the observed time after download. The next performance comparison should time that phase with a fixed dictionary and verify output parity and keyboard responsiveness alongside any improvement.

### P84 · December 22, 2026 · Larger touch targets across songwriting tools

The coarse-pointer stylesheet uses 48 CSS pixel minimums for the tested tabs, search form, filters, autocomplete, theme switch, result actions, recent searches, Line helper, Lyrics Pad and draft-history controls. Mobile result columns reserve that width for copy and save. A lyric-analysis row now grows to fit its end-word button, so the row no longer clips the button vertically.

Three Chromium 158 runs each passed seven cases in 42.04, 43.36 and 44.20 seconds. At 320, 360 and 412 CSS pixels, offline checks with Larger text enabled measured the controls and verified that the layout fit the viewport. An earlier 320-pixel run timed out waiting for a saved version after a tap while the pad was still laying out its analysis. The final test waits for the analysis and verifies the save confirmation after one tap. Native input pickers, physical thumb reach and real handset input remain part of the Galaxy A16 acceptance work.

### P85 · December 22, 2026 · Data-source notices and offline document navigation

The development builds provide an in-app data-source notice crediting the source and describing how the app uses each packaged dataset. The notice is included in the stable-format and separate phone-preview build outputs. The service workers now use the app-shell cache entry only for the corresponding app directory and its index page. Other document requests keep their own cache entries. Previously the service worker could display the search page when the writer opened the bundled CMUdict license.

Three Chromium 158 runs passed five cases each in 53.77, 53.39 and 54.05 seconds. Both development formats opened the notice offline at 320 CSS pixels, showed the notice heading and credit, and returned to the saved word. The stable-format build also opened the bundled CMUdict text as a separate document offline. The same runs checked service-worker offline behavior, cache replacement and preview isolation.

Item 2.1 stays open. The build notes and source links support attribution, but this work did not verify the precise extraction revision and redistribution terms of every published phrase, imported vocabulary list and derived dataset. Before expanding those datasets, recover the original source versions and audit their packaged outputs.

### P86 · December 22, 2026 · Reuse ending index entries during browser startup

The browser groups identical encoded pronunciation endings once, including their stress, and reuses the same perfect, family, vowel, consonant and coda index arrays. The transient descriptor map is cleared after construction. The first prototype increased retained heap by about 12.7 MiB. Creating each new index array with its first ID restored the original retained heap profile.

The paired measurements used the original loader at `4a8453b`, a separate build with the new loader, fresh Chromium 158 browser contexts, 4× CPU throttling, a loopback server and service workers disabled. The final word-shard completion provides the transfer marker. Heap is the reported JavaScript heap after forced collection in the test profile.

| Viewport / first search | Dictionary ready before / after | Post-transfer time before / after | Heap before / after |
| --- | ---: | ---: | ---: |
| 320 px / forget | 11,958 / 8,549 ms | 11,718 / 8,417 ms | 81.01 / 81.03 MiB |
| 360 px / orange | 11,389 / 10,608 ms | 11,195 / 10,425 ms | 81.22 / 81.24 MiB |
| 412 px / motion | 14,686 / 11,394 ms | 14,549 / 11,245 ms | 81.07 / 81.07 MiB |

Every pair produced the same complete index digest, including all six search maps, alternate readings, and coda grouping. Three targeted passes yielded six tests each in 42.93, 43.05 and 41.81 seconds, covering parity with Python, the full phone codebook, searches submitted during startup, startup without the modern scheduler, offline spelling suffix winners and the embedded-sound index.

Items 10.4 and 17.73 remain open. Timing stayed above two seconds even on loopback. This optimization reuses pronunciation endings. It leaves the spelling suffix candidate structure intact. The next startup comparison should evaluate a different spelling suffix structure and measure varied endings while typing.

### P87 · December 22, 2026 · Three more verified closed compound spellings

The dictionary now gives “coverup,” “nondiscrimination” and “timeout” their independently attested noun tags. Each matched every phone and stress marker of its bundled hyphenated spelling. The offline definition pack associates each closed spelling with the matching WordNet noun sense and credits its alternate spelling. [Cambridge on coverup](https://dictionary.cambridge.org/dictionary/english/coverup) and [Oxford on cover-up](https://www.oxfordlearnersdictionaries.com/us/definition/english/cover-up_2) support the concealment sense. [Cambridge on non-discrimination](https://dictionary.cambridge.org/dictionary/english/non-discrimination) lists both spellings with the fair-treatment sense. [Cambridge on timeout](https://dictionary.cambridge.org/dictionary/english/timeout) and [time-out](https://dictionary.cambridge.org/us/dictionary/learner-english/time-out) both record the sports sense.

The regression reproduced a missing “coverup” result for “cover-up” on the prior index. After rebuilding, three Chromium 158 runs each passed five cases in 39.49, 40.77 and 41.40 seconds. At 320, 360 and 412 CSS pixels, the browser and Python both returned each tested spelling once as a perfect noun match. The offline build served the reviewed sense and cross-reference. A complete comparison of 251,344 indexed entries found only the three noun-tag changes. The phone inventory, ordering, rarity and rhyme indexes were identical.

Item 17.106 remains open. Five of the original 43 spellings have verified entries through P69 and P87. The local files provide the specific shared senses above. Other attested senses, such as the garment “coverup,” require separate source coverage. “Offline” still needs the computing sense isolated from the bundled transport sense, and closed spellings with different stress need their own pronunciation review.

### P88 · December 22, 2026 · Development rollback rehearsal

Three fresh Chromium 158 runs at 320, 360 and 412 CSS pixels installed the built static release at `31748ba` (cache version `9fec35a99670`), moved to `52371e4` (`b6b15219db71`), and restored the original build on the same local origin. Each transition waited for the controlling service worker and the old cache to be replaced. A loader digest matched the corresponding exact bundle. After rollback, the previous build held every configured file in the saved offline data pack, answered a search for “forget,” opened the WordNet entry for “regret,” retained the edited lyrics and displayed manual versions from both builds.

Use separate detached worktrees for the two revisions. Build their indexes and static bundles with identical configuration, then run `python tools/verify_rollback.py PRIOR_WORKTREE/site CURRENT_WORKTREE/site` with Playwright and Chromium installed. The loopback harness serves the active version without a conditional last-modified response. An earlier attempt got stale service-worker responses because the two local copies shared a one-second file modification timestamp. The final runs served the selected build and used the resulting worker’s version message to verify activation.

The rehearsal verifies development rollback capability. The release checklist still requires a rehearsal for the actual candidate and publication environment when release is authorized.

### P89 · December 22, 2026 · Phase measurements for cold HTTP tail latency

The development Python rhyme endpoint now sends its existing elapsed time and the serving thread’s CPU time in a Server-Timing header. Its JSON response still includes the same elapsed-time field. The stress harness compares those values with time to response headers and time to read the body. It reports the five longest cold requests and preserves the original p99 gate of 200 ms. Related requests now surface an HTTP error directly in the harness.

Three complete stress runs based on `52371e4` met the existing gates. Three API test runs passed 26 cases each in 6.78, 6.67 and 5.46 seconds.

| Run | Cold engine p95 | Cold HTTP p99 | Engine wall / CPU p99 within cold HTTP | Before headers outside engine p99 | After headers p99 | Related p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10.29 ms | 155.91 ms | 118.31 / 40.58 ms | 49.71 ms | 18.28 ms | 601.62 ms |
| 2 | 9.53 ms | 137.91 ms | 109.80 / 33.34 ms | 45.16 ms | 22.68 ms | 628.06 ms |
| 3 | 8.11 ms | 123.67 ms | 95.19 / 33.22 ms | 58.35 ms | 28.68 ms | 807.17 ms |

The slowest request in every run was “pindari.” Total time was 473.77, 437.18 and 353.15 ms. Engine wall time was 415.91, 380.47 and 331.85 ms, while engine thread CPU was 89.92, 79.69 and 110.80 ms. A separate “carver” request in run 2 spent 131.51 ms after headers. The CPU gap indicates time outside the serving thread’s execution during the longest search cases. It does not distinguish host scheduling, interpreter waits or another source of blocking. The older `4935592` GitHub run did not collect these phases, so its precise cause under 17.6 remains open. The next controlled comparison should collect worker scheduling or context-switch evidence and repeat the same request corpus on an isolated runner.

### P90 · December 22, 2026 · Solid cream and brown palette

The development stylesheet uses solid cream surfaces for the shell, suggestions, saved words and loading placeholders. It keeps the lyric pad’s sharply separated rules. The previous decorative background, chip and loading gradients were removed. The server UI contrast test now uses the actual computed background.

Three Chromium 158 runs passed 13 cases each in 41.51, 38.43 and 40.13 seconds. At 360 CSS pixels, the locally built static app and phone preview were audited in both cream and dark appearances across Rhymes, Line helper and Lyrics pad. The test examined rendered text, backgrounds, borders and SVG fills and strokes, including generated elements. It checked manifest icon pixels and excluded only the intentional pad rulings from the gradient check. The bright-yellow audit used HSV hue 43–70 degrees, saturation at least 65% and brightness at least 200/255. The adjacent tests also verified server contrast, loading state and reduced-motion behavior. Full-state contrast, eye fatigue and displayed colors on the physical handset remain separate work.

### P92 · December 22, 2026 · Spelling suffix buckets and typing profile

The static dictionary now assigns two-letter ASCII spelling endings to a fixed table. It still groups only dictionary-backed alphabetic spellings, builds longer suffix winners when a bucket is first needed and releases that bucket after use. Three Chromium 158 runs passed four focused tests each in 40.56, 41.69 and 37.87 seconds. The tests compare every published spelling-suffix winner with Python, cover a search submitted during startup, exercise startup without the modern scheduler and confirm the broader result parity.

Three paired runs used fresh Chromium contexts, loopback, 4× CPU throttling and no service worker. The typing sequence submitted 18 distinct unusual endings after startup and compared all five possible suffix lookups per input between both loaders. Every lookup agreed. Heap below is measured after forced collection.

| Width | Dictionary ready before / after | After transfer before / after | Initial heap before / after | Post-typing heap before / after |
| --- | ---: | ---: | ---: | ---: |
| 320 px | 12,670 / 11,146 ms | 12,177 / 10,984 ms | 81.04 / 81.03 MiB | 82.66 / 82.66 MiB |
| 360 px | 11,845 / 10,320 ms | 11,444 / 10,177 ms | 81.25 / 81.24 MiB | 82.92 / 82.91 MiB |
| 412 px | 10,534 / 9,831 ms | 10,388 / 9,657 ms | 81.08 / 81.07 MiB | 82.74 / 82.73 MiB |

The longest observed keydown times were 168/144, 88/120 and 80/128 ms before/after. Event counts at the sampled threshold were 112/98, 87/87 and 85/85. These paired observations show improved startup with mixed typing tail times. Browser Event Timing rounds durations, and the measurements do not establish a typing-speed improvement. Check 17.73 still requires slower-device confirmation. The two-second gate in 10.4 remains open.

### P93 · December 22, 2026 · Keep static lyric searches out of navigation URLs

The development static search previously wrote a submitted line to the address bar. A forced network reload could send the complete line with the app URL. The static interface now keeps submitted multiword searches in the current tab’s memory and session storage. Browser history receives an opaque visit identifier. Single-word search links are preserved. An existing multiword link still opens, then the app removes the line from the address before the next navigation.

With service workers disabled, the new test reproduced the line in the earlier address and then confirmed that the revised static app omitted it from network reloads. It also restored two searches through Back, Forward and reload, retained navigation after a pad tab change and accepted an existing multiword link. Three Chromium 158 runs passed six focused cases each in 57.35, 64.47 and 57.99 seconds. The other cases covered local-only core tools, offline return to deep results, spelling repairs and opt-in meaning requests. The separate phone-preview source still uses its prior history implementation. Items 7.23 and 17.77 remain open for their broader requirements.

### P94 · December 22, 2026 · Reviewed computing sense for “offline”

The index recognizes the closed spelling “offline” as a verified adjective. It retains the identical bundled phone sequence used by “off-line.” The definition build selects the reviewed computing sense by its WordNet part of speech and gloss. The older hyphenated spelling still retains its original transport and computing senses. [Cambridge documents both spellings in computing use](https://dictionary.cambridge.org/us/dictionary/english/offline).

Three Chromium 158 runs passed five cases each in 41.59, 42.28 and 46.82 seconds. The browser and server found each spelling once for its counterpart with the adjective filter, and the offline definition matched the reviewed computing sense. The earlier five closed-spelling fixtures continued to pass. The full comparison of 251,344 entries found only the added adjective tag. The remaining candidates and an independently credited adverb sense stay open under 17.106.

### P100 · December 23, 2026 · Reviewed senses for “nonnegotiable”

The closed spelling “nonnegotiable” now keeps the exact bundled dictionary reading of “non-negotiable” and is eligible for verified adjective searches. Its offline reference preserves WordNet's financial-product sense and adds the ordinary no-discussion sense documented by [Cambridge](https://dictionary.cambridge.org/us/dictionary/english/non-negotiable) and [Collins](https://www.collinsdictionary.com/us/dictionary/english/non-negotiable). The source-backed sense is kept separate from the bundled WordNet gloss rather than presenting the financial definition as the common meaning.

The static build completed and exposed both adjective senses with the alternate spelling reference. Three focused Python runs verified the identical readings, dictionary confidence, adjective tag, single exact result and generated definition data. The browser fixture was expanded to cover the closed and hyphenated spellings, but the local runner could not download its Chromium binary because the execution network returned HTTP 403 from Playwright's CDN. Browser confirmation remains open; item 17.106 is not complete.

### P95 · December 22, 2026 · Device-local search history in the phone-format build

Both local static build formats now share the same helper for submitted multiword searches. Each build retains its own storage namespace. The phone-format interface restores the last submitted phrase after a reload and walks private entries with Back and Forward without adding the phrase to the URL. Stable and preview caches remain independent.

Three Chromium 158 runs passed six cases each in 83.22, 77.13 and 78.22 seconds. With service workers disabled, both builds passed the forced-network reload, Back, Forward, tab-switch and existing-link regression. The same runs checked the separate preview’s storage and cache isolation, its local source notices and the primary build’s offline spelling repairs. The wider navigation requirement 7.23 and the broader contextual spelling requirement 17.77 remain open.

### P96 · December 22, 2026 · Update the server outline check for solid cream

The combined local run at `d6fe53e` passed 475 Python and Chromium tests and failed four. Three failures were the same legacy server assertion expecting a gradient after P90 switched to solid cream. The fourth failure was the already reopened full-results scroll case. The worker suite passed all 12 tests.

The server outline test now requires the exact existing beige color with no background image. It retains the assertions for visible borders on autocomplete suggestions, selected suggestions, result rows and recent words. Three corrected runs passed 15 cases each in 10.87, 11.17 and 12.70 seconds across the mobile, tablet and desktop fixtures. The full-results scroll and the combined acceptance run remain open work.

### P97 · December 22, 2026 · Search remains reachable deep in a result list

At `e0b31a2`, three Chromium 158 runs passed eight cases each in 46.88, 48.75 and 46.20 seconds. The test enabled Larger text and scrolled beyond 1,000 CSS pixels into results before checking that the search field and submit button remained in the viewport. It measured a minimum 48-pixel height and verified that each center point hit the expected control. A first-tap submission replaced “night” with “forget” while disconnected. All checks ran in both locally built formats at portrait widths of 320, 360 and 412 CSS pixels and at 800 × 360 in landscape. This verifies access to the form while browsing results. The physical keyboard and handset obstruction checks in 7.17 remain open.

### P98 · December 22, 2026 · Common-English vocabulary coverage

Three audits used the official [New General Service List 1.2 data](https://www.newgeneralservicelist.com/new-general-service-list) by Charles Browne, Brent Culligan and Joseph Phillips. The list is published under CC BY-SA 4.0. The audit pins the official stats CSV and uses its 2,809 distinct headwords. At `db07c8d`, every headword produced a known dictionary pronunciation in Python. The browser index agreed with every ordered reading and with each word’s verified-result eligibility. Each run also submitted 49 evenly spaced headwords through the offline browser search route and checked that their pronunciations matched the server dictionary.

Of the headwords, 2,744 qualify as verified result words under today’s lexical filters. The other 65 remain available as dictionary queries. This includes short functional words such as “you,” “the” and “they,” whose parts of speech are absent from the packaged WordNet tags. Whether those terms should surface as rhyme results is separate work under 9.9. Item 12.30 still requires the other vocabulary categories.

Reproduce after building the static site with `python tools/audit_common_words.py NGSL_12_stats.csv` using the [official stats CSV](https://www.newgeneralservicelist.com/s/NGSL_12_stats.csv).

### P99 · December 22, 2026 · Prevent automatic re-anchoring in the static result document

The unchanged full-results regression reproduced the hosted offset failure locally. It captured 107,156 px at the expanded result. During the same document’s final save, Chromium had moved the viewport to 107,083 px. The next page restored that lower persisted value. The primary static stylesheet now disables native scroll anchoring at the document level while the Rhymes tab is active, leaving the app’s explicit restoration in control.

Three runs with only the stylesheet change passed the four original scroll tests in 48.20, 47.09 and 57.03 seconds. The cases include all 1,589 rows, the original exact offset tolerance, a browser-process restart with a saved filter and expanded result, browser Back and tab switching.

A separate deterministic test withheld an expanded result’s definition during reload, leaving a temporarily shorter document near its end. Its strict position assertion still failed after the definition completed. A second application of the saved position alone did not make that case reliable. The existing 7.33 and 7.38 checks remain open while the delayed-layout case and corrected hosted workflow are verified.

### P101 · December 23, 2026 · Restore a position beyond a temporarily shorter list

[P99](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51081281303) and [P100](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51313984099) passed on GitHub. At 48f2b12 the offline night search with 1,589 rows and light expanded lost the intended 109,978 px position. With the cached definition held, Chromium could only scroll to 107,467 px. The app saved that value and stayed there after the limit increased to 109,988 px. A first retry exposed another failure. Between beforeunload and pagehide the document shrank from 110,788 to 110,513 px. The departure save then captured 109,713 px. Tracking every scroll directly in the tab restoration variable also failed the pad return test. The final implementation keeps a separate last visible offset, preserves the destination during clamping and rechecks it when restored detail requests finish. User input cancels that retry.

Chromium 158 with Playwright 1.62 passed 11 focused pytest cases including both visit paths and the three closed-compound widths. Two additional passes ran the same six scroll cases with fresh contexts and browser profiles against that build. Each covered all ranks, Back, pad switching and reopening, process restart with query, sort, expanded row and position, late definition restoration, and manual scrolling away while waiting. The existing 4 and 5 px tolerances remain unchanged. Tests used a local static build. Physical app switching and OS eviction remain open.


### P114 · December 24, 2026 · Recover research and verify offline workflow

The previous cloud workspace did not survive restart; the development ref remained at P110. Reconstructed the eight-product feature-gap register and five qualitative songwriter-workflow needs from previously reviewed public sources. Three structural audits verified the eight named rows and five distinct needs, with references and evaluation direction; this does not establish absence of undocumented paid features. See [the register and workflow evidence](songwriter-release.md).

Seven focused Chromium 158 cases passed in 47.19 seconds against the rebuilt P110-based development assets. Two repeats of those seven plus seven existing regression cases passed (28/28, 205.91 seconds). All three passes covered the new private offline songwriting workflow in both browser formats, including unchanged performer tags, local snapshots, personal-line search, cancel/approve restore, extension-free offline repeat and no lyric-bearing URL or nonlocal requests. The 320/360/412px larger-text touch targets also passed all three runs with per-selector width/height diagnostics and unchanged 48px threshold. Existing cluster adjustment, indexed accent retrieval, one-tap definitions and mixed-visit navigation passed two repeats. The tests do not prove every paid competitor's behavior, physical handset readiness, actual singing/rap audio, nor universally accurate ranking.

Items 11.10, 11.12 and 11.13 are checked. The reimplemented singing and rap controls passed the initial cases plus two repeat passes, but the final widened merger source-bucket check is separately being tested before 3.12 or 3.13 is rechecked. The real English speech provider is unavailable on headless Chromium (empty voice list observed). Personal speech safeguards for the phone preview are under test. Keep 6.3 open.


### P115 · December 24, 2026 · Recover singing and rap pronunciation handling

The Singing match focus compares the last primary-stressed vowel (secondary when no primary), gives 86 for the same nucleus and 70 for the deliberately approximate AY/AW glide onset, never an exact-rhyme label; these scores are heuristic and not empirically calibrated. [Singing diction research](https://openscholar.uga.edu/nanna/record/19435/files/pilkington_jonathan_w_201405_dma.pdf?registerDownload=1&version=1&withMetadata=0#page=71) and [vowel intelligibility study](https://pubmed.ncbi.nlm.nih.gov/16139988/) motivate treating sustained vowels separately. The unadjusted index includes both source vowels for optional mergers and scores the full adjusted candidate. Rap adjustment combines the existing optional final IH0 NG→N and final T/D cluster reduction, keeping the original reading, explicit performed adjustment and default search. [Rap rhyme research](https://doi.org/10.18061/1811/48548) and [flow analysis](https://mtosmt.org/issues/mto.09.15.5/mto.09.15.5.adams.php) motivate performance-aware matching, not a universal accent.

Three passes in fresh 320px Chromium contexts for each development format verified shared and approximate sustained vowels, negative controls, default exact matching, merger, reciprocal cold/goal, best/less, mind/line and gift/if, the performed phrase “bring in,” five no-deletion controls, unmodified dictionary inventory, visible adjustment explanation, offline operation and no horizontal scroll for the tested result. All six cases passed before the independently expanded personal-voice test failed at the preview's 320px width. Items 3.12 and 3.13 are checked for the optional modeled pronunciations; actual vocal performance and broader 1.3/1.4 remain unverified. No audio was generated or played by this fixture.

The voice fixture also passed three primary cases but reproduced 443px document width in the 320px preview after the new no-local-voice notice. The preview CSS inherited nowrap for result small text; allow wrapping as in primary. The corrected wrapping and complete voice/performance fixture passed all 12 cases on the rebuilt static and preview assets (three fresh runs per format and fixture, 103.84 seconds). The voice fixture simulates nonlocal English and local French voices, blocks personal lyric playback, then adds a simulated local English voice and verifies the correct text and locale reach the browser interface. It also verifies readable feedback at 320, 360 and 412 pixels. Actual English voice enumeration returned no voices in headless Chromium, so real device audio (6.3) remains open. On a supported handset, first test the device text-to-speech sample, then the preview's Hear word and Hear line with a nonprivate sample; test offline for a local voice and compare an alternate pronunciation.


### P116 · December 24, 2026 · Nonintrusive ordinary songwriting

Audited dialog calls in both build formats: the native confirmation paths are user-initiated clearing, restoring or replacing saved content. Three fresh 320px contexts in each format passed six tests in 45.44 seconds. Search, filters, opening word details, line-helper sample, editing and snapshot, offline reload, and verification of the saved lyrics opened zero unsolicited dialogs or windows. An intentional clear produced exactly one confirmation and dismissing it preserved the draft. This preserves protection for destructive actions while confirming the tested ordinary workflow stays nonintrusive. Item 7.14 is checked. Actual handset/browser system prompts remain outside the browser fixture.


### P117 · December 24, 2026 · Straight quoted titles and music connectors

The narrowly defined paired quotation heuristic treats a capitalized multiword title such as 'Cause and Effect' like curly quotes; a lowercase opening elision remains as written when ambiguous, and Read as can explicitly select the ordinary word. Original lyrics and tokens remain visible; title punctuation does not fix an otherwise unselected dictionary pronunciation. The reviewed bare lowercase n connector set now includes drum n bass. [Cambridge's pronunciation](https://dictionary.cambridge.org/pronunciation/english/drum-and-bass) records the reduced conjunction in the genre name. Capital N, punctuation, hyphen boundaries, unrelated initials and newline separation retain the letter. The phone preview now recognizes the same reviewed punctuation and connectors in search and pad analysis rather than treating the connector as a letter.

Twenty-one focused cases passed in 151.65 seconds: three repetitions of the two new format-specific tests, existing quote and connector tests, performed personal-line tests, and the two singing/rap format tests. Six expanded tests then passed in both formats across three repetitions, adding the lowercase ambiguous form and explicit performed-reading override. The new fixture compares word-normalization choices and original line text with the Python engine, confirms original draft survives offline reload, tests both current and additional connectors including mixed case, and verifies invalid transformations are not applied. The heuristic is not a general-natural-language inference of intent, and complex nested quotes and additional unreviewed phrases remain eligible for future research. Item 17.74 covers the requested targeted review, not universal punctuation understanding.


### P118 · December 24, 2026 · Readable brown typography during a theme switch

A new two-format 320px browser fixture found the dark-mode Results selector briefly displaying light cream text on the former cream background (computed contrast 1.049:1), because text changed immediately while the background animated. Remove background/color transitions on text-bearing controls, result words, selectable suggestions and tabs; keep border, shadow and transform transitions and the non-text switch animation. Warm brown/cream text and background now change together.

On rebuilt assets, three repetitions of the two-format typography audit and three widths of the existing large-text search/line/draft touch target test passed all 15 cases (85.16 seconds). The typography fixture measures actual computed foreground and opaque background colors on the brand, query, results, status, filters, line helper inputs/status and lyrics editor/analysis in both light and dark mode, including the immediate switch, 320/360/412/768px pad widths and larger text. Each sampled foreground remains a warm brown/cream hue and meets 4.5:1 for text. The touch target gate remains 48px. Item 8.3 is checked for those primary writing surfaces; exhaustive contrast across all states (8.6), zoom behavior and device-native accessibility remain open.


### P119 · December 24, 2026 · Contrast across light and dark interface states

A targeted axe-core 4.11.1 audit found several previously missed states: a focused skip link in dark mode at 1.24:1, newly inserted result text fading through near-background colors (88 violations during theme activation), and line-helper save stars at 1.71:1. The dark near/slant badges also inherited a light background and light text. Keep the skip link's inverted colors, show new content at full opacity immediately (position animation only), use the theme's muted color on save stars, and use dark badge backgrounds in dark mode.

The reproducible [contrast audit](../tools/audit_contrast.py) serves the built site locally, uses synthetic content and checks both development formats across both themes: filters and focused skip link, word details, saved words/bank, collections, enabled theme, autocomplete, unknown input, local diagnostics, line helper and lyric pad with version history. Final runs at widths 320, 360 and 412 each audited 40 states, with zero reported violations and zero unresolved targets. Axe-uncertain glyphs, rank labels, color badges, the ruled-pad gradient stops, and controls beneath the opaque autocomplete were scored with explicit thresholds (3:1 for save icons; 4.5:1 for text). The autocomplete overlap measurements concern underlying exposed colors, not occluded text.

| Width | Audited states | Automated element passes | Additional calculated checks | Minimum additional ratio |
| --- | ---: | ---: | ---: | ---: |
| 320 | 40 | 5,151 | 862 | 6.07:1 |
| 360 | 40 | 5,051 | 830 | 6.07:1 |
| 412 | 40 | 5,242 | 898 | 6.07:1 |

Reproduce after building: `python tools/audit_contrast.py /path/to/axe-core-4.11.1/axe.min.js --width 320`, repeat for 360 and 412. The bundle is test-only, not part of production. Each element count includes repeat appearances, not unique elements. Automated and explicit checks establish the audited UI states, not every hypothetical combination of input and system theme or physical device display.

### P120 · December 24, 2026 · Correct preview reflow at 200% CSS zoom

At 640px viewport with 200% CSS zoom and Larger text, the phone-format lyric toolbar produced 1,279px document width and 639px actual horizontal scrolling. Its action row only wrapped below a physical viewport breakpoint; zoom narrowed available space without triggering that breakpoint. The toolbar now wraps based on available space in all sizes, like the primary format. The test checks both root scroll extent and attempted actual horizontal movement and reports overflowing element identifiers with geometry on failure.

The rebuilt four-fixture combined suite passed 24/24 in 112.19 seconds: three repetitions each of focus-visible skip-link contrast/keyboard activation, full-opacity result and suggestion insertion, primary brown typography including line-helper icons/badge, and 200% CSS zoom reflow across both formats, both themes, filters, autocomplete, details, line helper and lyrics/version history. Items 8.6 and 7.11 are checked for the browser acceptance matrix; native Android pinch-zoom and keyboard behavior, system accessibility and real Galaxy A16 remain separate physical acceptance. P116 full hosted test run [51498568099](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51498568099) independently passed 514 application and 12 worker tests; the P118 hosted run was still active at the time of this checkpoint.


### P121 · December 24, 2026 · Back and Forward across the writing workflow

The word-detail Find rhymes action, line-helper tab and recent-search jump now have a reproducible navigation test across both development formats. The fixture enters a private synthetic line draft, visits the recent word, walks four Back and four Forward steps verifying expected tab and word, retains the same line fields at each step and after offline reload, and confirms history holds only the opaque visit ID. Three repetitions of this two-format fixture together with mixed visits, private-search URL isolation and an offline recent-history test passed 21/21 (172.64 seconds); the new case also passed an initial two-format run. Previous P93/P95 evidence covers legacy direct search links, private phrases, refresh, tabs and browser history. Item 7.23 is checked for the application's navigation paths; native handset navigation and browser restart outside the tested offline reload remain distinct device conditions.


### P122 · December 24, 2026 · Preserve lyric identity and optional suggestions

The primary lyric pad now tracks a real whole-line cut/paste operation within the current tab, only if both edits match the exact browser clipboard payload and actual line boundaries. The cut shifts surviving occurrence IDs, retains the moved choices in memory (not persistent storage or a custom clipboard format), and a matching paste restores choices on the moved occurrences. A copied or otherwise ordinary whole-line insertion shifts existing choices without transferring them to the new copy. Unrelated text edits and explicit pronunciation changes invalidate cut evidence; a pronunciation change after undo clears stale redo. Partial lines and other ambiguous edits still use the conservative existing reset policy.

On the rebuilt assets three repetitions of five cases passed 15/15 (115.70 seconds): real browser Ctrl+X/Ctrl+V between repeated choruses with different chosen readings, duplicate copy and stale-cut negative controls, undo/redo and new branch, existing pad choice history, personal-result refresh and occurrence-specific readings. An initial suite passed four cases (60.40 seconds). Recorded original draft text survived reload. This covers primary occurrence identity, not unidentified native handset clipboard behavior or the separate older preview's absent advanced per-occurrence picker. Item 17.46 is checked. Item 17.49's automatic refresh was verified but selected-reading audio remains unverified on a real voice provider.

The two-format optional-suggestion fixture exercised offline-capable search and word inspection, bank save, line helper, and a synthetic mocked AI endpoint: no request before an explicit AI click, no unsolicited change to the pad or to the line helper during response, explicit insertion adding a new line while preserving the previous draft, and failure fallback leaving the draft untouched. Two initial cases passed (16.52 seconds), then 12 cases across three repetitions (43.58 seconds), including existing mock-worker and opt-in definitions regression. No actual AI generation or paid service was used. Items 5.15 and 5.20 are checked for the tested tools and source review; semantic or emotional quality of suggestions remains open.

The [additional classification review](songwriter-release.md#additional-rhyme-classification-review--december-24-2026) compares five distinctions against the available engine and UI without treating terminology overlaps as new features. Two actionable additions remain for 1.42: strict consonant-frame pararhyme and an explicit four-or-more ending-length filter. Item 1.41 is checked for completed research; 1.42 remains open pending implementation and evidence.
