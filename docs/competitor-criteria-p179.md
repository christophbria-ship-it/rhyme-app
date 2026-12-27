# Common competitor evaluation criteria — P179, December 24, 2026

The eight previously identified competitors all receive the **same six queries and 18 fixed exact-reference spellings** from the December 22 P74 comparison. Use case-folded complete spellings in the actual result list, not substring mentions or navigation links. Independently report whether each sample is present in the returned list (including mixed results if that is the only free path) and present in the product's own **explicit exact** category. Do not count a mixed response as a native exact result. Unknown or unavailable gets an unmeasured value, not a miss or a zero score. The two development formats use Words, Rhymes only, End rhyme, range 0 and strength 100.

| Product | Listed sample hits / tested | Native exact hits / tested | Access and mode |
| --- | ---: | ---: | --- |
| Development primary | 18/18 | 18/18 | Offline exact, six fresh searches per run |
| Isolated phone preview | 18/18 | 18/18 | Same options and inputs |
| RhymeZone | 18/18 | 18/18 | Indexed exact-mode pages; direct request HTTP 403 |
| Rhymer | 18/18 | 18/18 | Public End rhymes, direct HTTP 200 |
| RapPad | 16/18 | Unmeasured | Public mixed result list, direct HTTP 200; no equivalent exact filter retrieved |
| RhymeBrain | 12/18 | 0/18 in observed responses | Public API HTTP 200, documented scoring rule |
| MasterWriter | Unmeasured | Unmeasured | Login/licensed dictionaries; no anonymous result list observed |
| LyricStudio | Unmeasured | Unmeasured | Documented editor lookup; no anonymous equivalent list observed |
| B-Rhymes | Unmeasured | Unmeasured | Home and cat result path HTTP 503 |
| Songcraft | Unmeasured | Unmeasured | Documented signed-in editor; no anonymous equivalent result list observed |

### Adverse results and sources

- RapPad's [cat](https://www.rappad.co/rhymes-with?word=cat) list did not contain the full spelling gnat, and its [night](https://www.rappad.co/rhymes-with?word=night) list did not contain knight. Its output combines strict and approximate matches; the mixed list cannot prove an exact-mode deficiency.
- [RhymeBrain's API reference](https://rhymebrain.com/api.html) defines native perfect rhymes as score 300 or greater. Six successful default-English queries returned maximum scores of 228 or 192; none reached 300. The three samples each for cat, night, forget and sound appeared with score 192, while all six love/time samples were absent from the returned result lists. A separate confirmation request using explicit lang=en for cat, love and time returned HTTP 502 for all three, providing no independent result. This describes the actual responses from this retrieval; it is not a claim that the service does not support exact rhymes.
- Direct RhymeZone fetches returned HTTP 403; the web index supplied cached snapshots of all six exact-result pages, individually checked including silhouette in the longer forget list. Publisher-reported totals are recorded separately from distinct parsed membership. The previous result count 279 for cat, for example, includes the publisher's broader vocabulary and phrases. It cannot measure greater accuracy or artistic usefulness.
- [MasterWriter FAQ](https://masterwriter.com/songwriters/faqs/) documents login, subscription access and internet requirement; the [LyricStudio guide](https://blog.lyricstudio.net/2022/10/07/how-to-never-run-out-of-lyric-ideas/) describes the editor's rhyme options but does not supply an anonymous result list for the fixed inputs; [Songcraft mobile guide](https://songcraft.io/resources/write-songs-on-your-phone) documents signing into the editor. No purchase, trial signup, account creation or authentication was attempted. Neither absence nor low quality is inferred from unknown access.

All four available external result sources and the primary/preview use the same fixed reference words. Public response evidence stores source URL, mode, observed count, selected word membership and SHA-256 for direct snapshots; no external result lists are imported into the application. The common rubric is applied to **all eight**, including the four unmeasured competitors. The evidence does not claim that all eight had comparable actual test results; those missing measurements remain an explicit limitation. No comparative winner, speed claim, listener preference, or total-list accuracy claim follows from the sample.

The first audit exposed a zero-division in grading an empty broad-mode cohort; fixed to report an unmeasured reciprocal rank. Three complete repeats against the same external response observations and fresh offline primary/preview searches produced byte-identical [audit evidence](competitor-criteria-p179.json). This was not three new external HTTP retrieval sessions. Math, whole-word parsing, unknown handling, mode equivalence and empty-group behavior: 24 repeated tests passed. 285 non-browser tests passed. No production changes or deployment.
