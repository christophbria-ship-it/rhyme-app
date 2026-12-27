# Songwriter search verification

The published Pages build uses the static browser search. Run the Python index and static builds from the repository root. Serve the resulting site on localhost and paste the contents of [the benchmark](../tools/benchmark-sounds.js) into DevTools. It reads the local index only. The original measurements ran in headless Chromium 131 on Linux, with separate loops for speed and exact-ending checks. The repeatable script yields to the UI every 25 speed samples.

## Local measurements

| Check | Outcome |
|---|---|
| Default lookup after warmup, 2,500 dictionary terms | 2.2 ms median, 8.9 ms p95, 42.2 ms maximum |
| Terms with at least one default result | 2,289 of 2,500 |
| Terms with at least one exact result | 1,631 of 2,500 |
| Strict results checked independently against the suffix from the last primary stressed vowel | 82,988 matching suffixes, zero disagreements, zero duplicate strings per query |
| Search and initial layout for the 16 requested words | 2–26 ms after warmup |
| Cold navigation to first results, local HTTP | About 1.7 seconds |
| Browser-reported JavaScript heap sample after warm lookup loop | About 199 MB |
| Viewport widths, enlarged type with dark theme and filters open | No horizontal overflow at 320, 360, 375, 412, 768 and 1,280 pixels |
| Automated axe WCAG A and AA checks on results and expanded dark settings | No reported violations in the two snapshots |
| Offline phrase search after service worker activation | 272 results for “never met” |
| WordNet definitions shipped as on-demand files | 55,140 entries and 109,137 senses |

These are development measurements. Browser timing omits network delay for cached data. The suffix check uses the same underlying pronunciations. It checks mechanical consistency, not listener judgments or accent accuracy. Nonempty results measure coverage, not relevance. Physical Galaxy A16 performance, assistive technology, battery use and production mobile data costs were not measured.

## Throttled phone simulation

A separate Chromium run used a 384 × 832 touch viewport with a device scale factor of 2, fourfold CPU throttling, gzip, 80 ms latency and 10 Mbps download. On the same setup, single-pass index construction and smaller display batches reduced time to first results from 16.64 to 10.06 seconds. The DOM was ready at 0.34 seconds. The simulated device had a warm median search and layout time of 60.5 ms over the 16 requested words. Three exceeded 100 ms, with the slowest at 111 ms. These are single-run observations, not a phone hardware benchmark.

A separate 3,491-result search for “night” at maximum flexibility loaded 992 rows using continuous scroll. Reload restored the original 62,984-pixel scroll offset and sequential numbering. Clipboard, collection save and reload, and undo passed.

## Comparison notes

The reference list for “forget” consists of the five single words and six phrases supplied in the brief. After lowercasing whole entries, the default search included all eleven. The published [Rhymer end-rhyme list](https://www.rhymer.com/forget.html) showed four of these and the [RhymeZone rhyme page](https://www.rhymezone.com/r/rhyme.cgi?Word=forget&org1=syl&org2=l&org3=n&typeofrhyme=perfect) showed five. This checks only visible reference matches on those pages. The default here includes close matches, while those lists emphasize exact rhymes. The six phrases were explicitly included in this build. This is a regression fixture, not a blind quality comparison.

Rhymer groups by syllable and offers multiple sound positions. RhymeZone separates near rhymes, meanings and phrases. [App Store feedback](https://apps.apple.com/us/app/rhymezone/id493493802?platform=iphone&see-all=reviews) includes concerns about scrolling and text density. The new view keeps syllables beside each word, allows a shorter list and offers larger type. [RapPad](https://www.rappad.co/blueprints/67643) gives line-by-line syllable analysis. The cadence view adds stress and repeated words alongside the existing scheme. [MasterWriter](https://masterwriter.com/songwriters/help/) combines writing and reference tools. [LyricStudio](https://lyricstudio.net/) advertises genre and topic suggestions. This app uses limited vocabulary weights and documented synonyms, with no automatic edits. [B-Rhymes](https://www.appbrain.com/app/com.brhymes.android) is a near-rhyme reference. Its actual search page could not be checked. No claim of superiority or comprehensive competitor testing is supported.

## Competitor review · December 22, 2026

This review covers the public browser tools and the features documented by each publisher. Restricted features were reviewed through public help or archived listings. The result comparison below uses the two public search tools that exposed exact-mode result lists for every test word.

| Product | Strength for songwriters | Observed limitation or access constraint | Sources |
| --- | --- | --- | --- |
| RhymeZone | The advanced word and phrase search combines rhyme quality, popularity and meter. The regular search separates exact rhymes, near rhymes and associations. | The first view groups numerous candidates by syllable. An iOS reviewer described switching back to the website for the closeness-ranked list. The web and installed interfaces need separate acceptance checks. | [Advanced web search](https://www.rhymezone.com/adv?typeofrhyme=adv), [help](https://www.rhymezone.com/help/), [iOS reviews](https://apps.apple.com/us/app/rhymezone/id493493802?platform=ipad&see-all=reviews) |
| Rhymer | Six clearly demonstrated sound positions distinguish a whole starting or ending syllable from a vowel and its adjacent sounds. | The reviewed public `forget` page groups single words by syllable. None of the six brief-supplied `forget` phrases appeared there. | [Sound-position guide](https://www.rhymer.com/), [forget results](https://www.rhymer.com/forget.html) |
| RapPad | Blueprint documents rhyme length and density and highlights the syllables taking part in a match. The editor also supports instrumental or recording playback. | RapPad recommends conventional spelling and line punctuation for Blueprint scoring. The saved-rap workflow involves an account. A separate on-demand Blueprint is advertised. | [Blueprint guide](https://www.rappad.co/blueprints/faq), [editor features](https://www.rappad.co/) |
| MasterWriter | Close and broad matches, rhyme-by-syllable, a phrase dictionary, word families, lyric versions and audio in one workspace. | The publisher says its web app requires connectivity and tools and dictionaries become unavailable when the subscription expires. | [Songwriting features](https://masterwriter.com/songwriters/), [FAQ](https://masterwriter.com/songwriters/faqs/), [help](https://masterwriter.com/songwriters/help/) |
| LyricStudio | A rhyming target can constrain suggested lines. The writing guide describes using a selected part of the draft as context, with separate rhyme and thesaurus tools. | The publisher describes variable generator output. Durable offline analysis remains unverified from the published materials. | [Feature overview](https://lyricstudio.net/?via=marco), [selection guide](https://blog.lyricstudio.net/2021/02/14/lyricstudio-hidden-tricks/), [professional writing tips](https://blog.lyricstudio.net/2021/02/15/get-the-most-from-lyricstudio-5-tips-from-pro-musicians/) |
| B-Rhymes | The archived publisher listing describes a lookup for regular and slant matches. A user specifically praised the range of usable sounds for music. | AppBrain records removal from Google Play in October 2024. Two archived reviewers report searches failing to load. The live homepage and sample result page could not be retrieved on December 22. | [Archived Android listing and comments](https://www.appbrain.com/app/b-rhymes-dictionary/com.brhymes.android) |
| Songcraft | Integrated chords, recordings, live co-writing, rhyme coloring and syllable counts. Voice memos let a songwriter retain a melody with the lyric. | The published free tier allows five songs. The documentation places version history in Pro. | [Songcraft feature and plan overview](https://songcraft.io/), [recording workflow](https://songcraft.io/resources/recordings-and-voice-memos) |
| RhymeBrain | A developer can look up both IPA and ARPABET, with flags for generated readings. | The API describes generated pronunciation as potentially inaccurate. API examples establish lookup capabilities while leaving mobile editing and offline workflow unmeasured. | [RhymeBrain API](https://rhymebrain.com/api.html) |

Separate RhymeZone reviewers on Android and on the web reported ads occupying substantial screen space. Another iOS review described missing the website’s ordering control. The archived B-Rhymes reports independently describe search failure. These self-selected reviews establish recurring reports in those products. The rate, root cause and prevalence across products are unknown. [Google Play reviews](https://play.google.com/store/apps/details?gl=US&hl=en&id=com.rhymezone.rzapp), [web reviews](https://www.trustpilot.com/review/rhymezone.com), [iOS review mirror](https://appshunter.io/ios/app/rhymezone/id493493802/reviews), [B-Rhymes comments](https://www.appbrain.com/app/b-rhymes-dictionary/com.brhymes.android).

### Exact-word retrieval on six shared inputs

Use the public **Rhymes** list grouped by syllable in RhymeZone and **End rhymes** in Rhymer. In the development build, use **Rhymes only**, **Words**, **End rhyme**, and set flexibility to **Exact**. Check whether the full spelling of each named reference appears anywhere in the result, ignoring case. The development test calls `SoundSearch.run(word, {kind: "Words", range: 0})`. Count a hit only if its strength is 100. Each site can group and sort its list independently. No extra filters were applied to the competitors.

| Input | Reference words | Development hits and distinct rows | Rhymer hits and listed rows | RhymeZone hits and reported results | Public result pages |
| --- | --- | --- | --- | --- | --- |
| cat | bat, hat, gnat | 3/3 · 29 | 3/3 · 77 | 3/3 · 279 | [Rhymer](https://www.rhymer.com/cat.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=cat&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |
| night | light, flight, knight | 3/3 · 61 | 3/3 · 256 | 3/3 · 793 | [Rhymer](https://www.rhymer.com/night.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=night&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |
| forget | regret, upset, silhouette | 3/3 · 66 | 3/3 · 120 | 3/3 · 348 | [Rhymer](https://www.rhymer.com/forget.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=forget&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |
| love | glove, above, shove | 3/3 · 6 | 3/3 · 12 | 3/3 · 94 | [Rhymer](https://www.rhymer.com/love.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=love&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |
| time | rhyme, chime, climb | 3/3 · 18 | 3/3 · 52 | 3/3 · 121 | [Rhymer](https://www.rhymer.com/time.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=time&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |
| sound | bound, ground, around | 3/3 · 37 | 3/3 · 89 | 3/3 · 225 | [Rhymer](https://www.rhymer.com/sound.html), [RhymeZone](https://www.rhymezone.com/r/rhyme.cgi?Word=sound&org1=syl&org2=l&org3=n&typeofrhyme=perfect) |

All three products returned 18 of 18 reference words. Development counts and strengths repeated identically in three fresh Chromium 158 pages using the static build based on `24d30cd`. Rhymer entries were checked against the linked result pages. RhymeZone includes plain-text entries where it stops linking individual terms. Reading the full `forget` list confirmed that “silhouette” appears there. Some retrieved reference pages were cached snapshots. The total counts reflect each product’s inclusion rules. The reference pairs are familiar fixtures. Independent relevance judgments remain open. The separate near-rhyme probe included “dutiful” for “beautiful” at 84 and “porridge” for “orange” at 87. “Door hinge” was absent at the default setting. This probe was outside the exact-word score.

Equivalent result lists still require access to the other named products. An independent listener panel and a fixed near-rhyme and phrase rubric remain necessary before comparing relevance, vocal delivery or creative ranking. The evidence so far supports testing easy access to a shorter list, visible sound distinctions, draft recovery and offline operation. These are distinct product behaviors to verify directly.

## Feature-gap register by product · December 23, 2026

The scope is public documentation and the observed free web paths above, not an exhaustive audit of subscription software. “Not established” is a research gap, not proof of absence.

| Product | Confirmed gap or constraint | Additional behavior not established | Evaluation direction and source |
| --- | --- | --- | --- |
| RhymeZone | Exact list groups results by syllable; near and related results use separate search modes. | One-tap all-sense offline result inspection. | Compare access steps on small screens, not raw result count. [Help](https://www.rhymezone.com/help/) |
| Rhymer | The sampled forget list did not contain the six brief-supplied phrases. | Personal lyric-line search and draft recovery. | Compare the same reference phrases in equivalent modes. [Forget results](https://www.rhymer.com/forget.html) |
| RapPad | Blueprint guidance asks writers to use conventional spelling and line punctuation. | Explicit reversible performed-reading overrides that preserve written words. | Test dictionary and opt-in reductions on the same lyric. [Blueprint FAQ](https://www.rappad.co/blueprints/faq) |
| MasterWriter | Web availability requires internet; tools and dictionaries are unavailable after subscription expiry. | Offline, account-free version recovery. | Test private draft, search and restores with network disconnected. [FAQ](https://masterwriter.com/songwriters/faqs/) |
| LyricStudio | Suggestions may vary; selection guidance uses part of the draft as context. | Deterministic offline phonetic results with independent semantic gate. | Prove no automatic edits and no semantic-only leaks. [Selection guide](https://blog.lyricstudio.net/2021/02/14/lyricstudio-hidden-tricks/) |
| B-Rhymes | Archived listing and anecdotal search failure reports; current live tool was not retrieved. | Current offline and accessibility capabilities. | Do not attribute current defects without a live equivalent workflow. [Archived listing](https://www.appbrain.com/app/b-rhymes-dictionary/com.brhymes.android) |
| Songcraft | Public free plan limits songs to five; version history is documented as a Pro feature. | Local offline version recovery and explicit performed-reading search. | Test the same draft, snapshots and lookup without subscriptions. [Feature/plan overview](https://songcraft.io/) |
| RhymeBrain | API warns generated readings may be inaccurate. | A complete mobile editor or local personal draft workflow. | Distinguish verified dictionary readings from estimates. [API](https://rhymebrain.com/api.html) |

No claim of universal superiority follows from these public gaps; current paid experiences, listener assessment and handset performance remain outside this comparison.

### Evaluated alternatives

The P109 one-tap result expansion exposes 21 documented senses of “hot” together instead of leaving 20 collapsed after opening the first. P110 blocks every semantic-only result in rhyme-only mode across its 390 filter combinations. Neither metric claims comparable artistic relevance. The P114 320px private offline workflow was executed in both browser formats in three fresh contexts: enter and save the same tagged draft, run a private personal-line rhyme search, reopen offline, revise one line, decline a restore (keep the revision), approve a restore (recover the exact original), reload and verify no nonlocal request or lyric-bearing URL. This confirms device-local independent lookup and version recovery on the tested browsers. The public MasterWriter FAQ and Songcraft free-plan limits above are the documented constraints this workflow addresses, not a head-to-head evaluation of paid subscriptions. Actual Galaxy A16 performance and real voice playback remain unverified.

## Overlooked songwriter workflows · December 23, 2026

Qualitative evidence from experienced writers and educators identifies needs that vocabulary count alone does not establish. Convert each into a reproducible acceptance probe, not a claim that the feature is complete.

| Need | Evidence and rationale | Acceptance direction |
| --- | --- | --- |
| Meaning first, rhyme second | [Stephen Sondheim interview](https://www.knau.org/2020-03-20/fresh-air-celebrates-broadway-legend-stephen-sondheim) describes selecting words by scanning dictionary lists and serving the thought. [Berklee lyric-writing guidance](https://online.berklee.edu/takenote/how-to-write-song-lyrics/) warns against forcing a rhyme. | Preserve the draft, surface alternatives with explicit definitions, allow optional exclusions and check whether the intended meaning survives revisions. |
| Rhyme strength as an expressive choice | [Pat Pattison on prosody](https://online.berklee.edu/takenote/prosody-in-music-and-songwriting/) relates rhyme choices to stability and emotion. | Offer clear distinctions among exact, close and vowel-only matches; independent listener ratings of emotional fit remain open. |
| Sung sound rather than page spelling | [Jonathan Meiburg interview](https://www.songwritersonprocess.com/blog/2011/04/13/jonathan-meiburg-shearwater) discusses vowel and consonant placement in singing. [Nicole Atkins interview](https://www.songwritersonprocess.com/blog/2011/03/02/nicole-atkins) describes placeholder sounds before words. | Test explicit sustained-vowel and performed-reading searches. Do not present a dictionary estimate as actual sung delivery. Preserve placeholders and punctuation. |
| Iteration without losing alternatives | [Carl Newman interview](https://www.songwritersonprocess.com/blog/2015/2/5/carl-newman) discusses alternate verses and revisions around performance; [Alicia Witt interview](https://www.songwritingmagazine.co.uk/interviews/alicia-witt) describes fitting phrases to melodies. | Verify saved versions and restoration of exact original text offline; assess meter and word-count changes line by line rather than automatically replacing lyrics. |
| Performer-dependent cadence | [Kyle Adams, rap flow analysis](https://mtosmt.org/issues/mto.09.15.5/mto.09.15.5.adams.php) examines interactions between rhythm, rhyme and performance. | Use standalone performer tags, alternate lines, and test spoken variants without treating tags as lyric lines or changing the original. Audio interpretation and listener validation remain distinct requirements. |

These are researched workflow opportunities, not a representative survey or a completed implementation. A tag-aware five-line alternating-rhyme exercise can compare a fifth ending matching either preceding pair, an incorrect ending, and a one-line word-count mismatch. Use synthetic text for the fixture, preserve the actual source verbatim, and distinguish failures from writer-selected exceptions.

## Additional rhyme-classification review · December 24, 2026

A useful classification must add a selectable sound distinction rather than another name for an existing result. The [University of Toronto RPO rhyme glossary](https://rpo.library.utoronto.ca/glossary/rhyme), [Collins pararhyme definition](https://www.collinsdictionary.com/dictionary/english/pararhyme), [Cambridge University Press linguistics-of-verse chapter](https://doi.org/10.1017/9781108554152.003), [Cambridge English literary terms](https://www.english.cam.ac.uk/classroom/terms.htm), and [Komaniecki's peer-reviewed collaborative-flow analysis](https://www.mtosmt.org/issues/mto.17.23.4/mto.17.23.4.komaniecki.php) support these distinctions. Definitions differ across traditions; this application should explain its operational rule rather than promise a universally agreed label.

| Distinction | App coverage and decision |
| --- | --- |
| Pararhyme / double consonance | Shared consonants surrounding differing vowels. Current half-rhyme and consonance search compare endings; neither guarantees that the opening consonants also match. Useful separate explicit focus; implement conservative equal consonant frame and different vowel sounds, without labeling it perfect. |
| Four-or-more syllable endings | Long rhymes are attested in verse; engine already measures them but the explicit ending-length picker stops at triple. Add an explicit four-plus filter, preserving the existing exact and shorter selections. |
| Rich/identical sound or whole-utterance homophony | Existing Identical classification compares full phonetic readings; compound, mosaic and cross-word classification expose matching across boundaries. The literary sense of rich rhyme can require distinct meanings and cannot be established by identical phones alone. Retain existing behavior; no misleading new semantic guarantee. Repeated identical words remain recognizable in lyric analysis. |
| Eye rhyme | Spelling correspondence without phonetic correspondence does not meet the sound-only promise. Do not add as a rhyme result class. Spelling suggestions remain separate. |
| Broken or wrenched rhyme, nested/internal groups and performed rhythmic linking | Broken, internal, compound and explicit performed readings already exist. Listener-perceived timing and emphasis can link or separate technically similar sounds; don't infer audio from printed text or add a redundant or fabricated exact category. These remain relevant to the open real-performance and lyric-structure checks. |

The two distinct additions above are the bounded next implementation targets, not a claim that every poetic tradition or performance style has been exhaustively classified.

## Release and recovery

The main-branch workflow verifies tests before rebuilding Pages. Confirm the release by comparing the deployed service worker version and scripts against a fresh production build. Revert the release commits in reverse order to restore the previous UI without changing the app ID or clearing user storage. The previous production revision is 90f601bf47d2b256411bccbc715fdf39a2b900bc.
