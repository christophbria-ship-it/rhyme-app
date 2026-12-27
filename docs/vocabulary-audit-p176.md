# Vocabulary coverage audit (P176)

Measured the current development dictionary's frozen category probes (see [sample manifest](vocabulary-audit-samples.json)) and the actual shipped definition records in both offline builds. This is a coverage measurement, not an exhaustive census of regional English, and does not establish source rights or pronunciation accuracy for every indexed spelling.

| Category | Sample size | Known readings | Verified result eligible | Has shipped meaning | WordNet synonym data |
|---|---:|---:|---:|---:|---:|
| 2.2 Common English | 1000 | 986 | 897 | 914 | 861 |
| 2.3 Uncommon English | 14 | 14 | 14 | 14 | 5 |
| 2.4 Slang | 14 | 14 | 14 | 14 | 1 |
| 2.5 Street terminology | 16 | 16 | 16 | 16 | 6 |
| 2.6 Profanity | 73 | 73 | 73 | 71 | 59 |
| 2.7 Explicit language | 92 | 92 | 92 | 92 | 74 |
| 2.8 Regional expressions | 17 | 17 | 17 | 17 | 1 |
| 2.9 Contractions | 87 | 87 | 87 | 87 | 0 |
| 2.10 Informal pronunciations | 22 | 22 | 22 | 0 | 0 |
| 2.11 Historical | 13 | 13 | 13 | 13 | 6 |
| 2.12 Archaic | 15 | 15 | 15 | 15 | 3 |
| 2.13 Scientific | 18 | 18 | 18 | 18 | 4 |
| 2.14 Medical | 17 | 17 | 17 | 17 | 6 |
| 2.15 Technical | 17 | 17 | 17 | 17 | 2 |
| 2.16 Proper names | 17 | 17 | 17 | 17 | 9 |
| 2.17 Geographical names | 17 | 17 | 17 | 17 | 12 |
| 2.18 Abbreviations | 12 | 12 | 12 | 12 | 3 |
| 2.19 Acronyms and initialisms | 13 | 13 | 13 | 13 | 9 |
| 2.20 Compound words | 17 | 17 | 17 | 17 | 3 |
| 2.21 Hyphenated words | 22 | 22 | 22 | 22 | 11 |
| 2.22 Numbers pronounced aloud | 10 | 10 | — | — | — |
| 2.23 Recognizable vocal expressions | 32 | 32 | 32 | 32 | 0 |
| 2.24 Common spoken phonetic variations | 27 | 27 | 27 | 27 | 0 |
| 2.25 American English sound inventory | 39 | 39 | — | — | — |
| 2.26 British English | 18 | 18 | 18 | 18 | 15 |
| 2.27 Scottish English | 16 | 16 | 16 | 16 | 4 |
| 2.28 Irish English | 17 | 17 | 17 | 17 | 2 |
| 2.29 Australian English | 19 | 19 | 19 | 19 | 2 |
| 2.30 Canadian English | 18 | 18 | 18 | 18 | 6 |
| 2.31 New Zealand English | 19 | 19 | 19 | 19 | 5 |
| 2.32 Yorkshire English | 16 | 16 | 16 | 16 | 3 |
| 2.33 Other English | 15 | 15 | 15 | 15 | 4 |

## Whole verified dictionary
- 251,429 indexed spellings; 58,645 verified-result words (49,183 dictionary, 9,462 derived). 104,279 estimated pronunciations are not verified results. 4,701 verified words have alternatives. All 39 CMU phonemes are represented.
- 56,850/58,645 verified words have a shipped definition, linked base-form sense, reviewed gloss or contraction expansion. **1,795 lack that evidence**. 43,963 have a WordNet synonym and 6,003 an antonym; not every concept has one. No fabricated meanings or thesaurus coverage.
- 26 WordNet shards are byte-identical between development formats. 1,684 distinct normalized lexical probes agree with Python in both offline browser indexes (no discrepancies). These are membership/readings/eligibility and packaged-data measurements, not an assertion that every word detail has been visually inspected.

## Adverse findings and scope

- Common-English historical P98 independent NGSL 1.2 probe passed 2,809/2,809 dictionary queries; 2,744 were result-eligible at that time. The new fixed top-1,000 retained frequency-list probe is a different denominator, with 986 known and 897 eligible. The 14 nonknown entries are preserved in the machine-readable data rather than excluded; most are corpus fragments and are not automatically promoted into the verified dictionary.
- Two reviewed profanity samples and 22 reviewed informal verb reductions lack packaged meaning/base-form evidence under this audit. This is a measured gap, not a license to invent definitions.
- **Numeric regression in the isolated phone preview:** all ten number analyses succeed in Python and primary browser, but all ten return no spoken words in the preview. Reopen 2.22 rather than claim both formats support them. Restore verified spoken numbers before rechecking it; the current 12.30 item measures and discloses this failure.
- Wider vocabulary licensing audit (2.1), full result discoverability (9.9), definition gaps, subjective perception and device accessibility remain separate requirements. All source sample lists are fixed, not retrospectively narrowed to remove missing forms.

Full results: [machine-readable current measurement](vocabulary-audit-p176.json). Repeat with the locally built static site: `python tools/audit_vocabulary_categories.py`. The audit deliberately returns nonzero on a discrepant browser format. Its adverse initial exit status is recorded, not suppressed.
