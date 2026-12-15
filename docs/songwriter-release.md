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

## Release and recovery

The main-branch workflow verifies tests before rebuilding Pages. Confirm the release by comparing the deployed service worker version and scripts against a fresh production build. Revert the release commits in reverse order to restore the previous UI without changing the app ID or clearing user storage. The previous production revision is 90f601bf47d2b256411bccbc715fdf39a2b900bc.
