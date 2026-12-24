# P193: contextual noun and verb pronunciation review

Scope: a bounded, explicit review of the P46 six readings and 14 additional common lexical records whose parts of speech or stress suggest a possible missing reading. The dictionary evidence, pronunciation choices, and context are stored in `data/contextual-readings.json` and `data/reading-examples.json`. We do not infer a new pronunciation merely because a word has both noun and verb tags, or assume a particular sense from a single stress marker.

## Decisions

| Word | Reviewed change or retained distinction |
| --- | --- |
| house | Existing final S noun / Z verb; [Cambridge](https://dictionary.cambridge.org/pronunciation/english/house). |
| refuse | Existing final Z verb, initial-stressed S noun, and American voiced Z noun variant; [Collins](https://www.collinsdictionary.com/dictionary/english/refuse) explicitly includes both noun endings. Label usual versus voiced variant. |
| mouth | Existing final TH noun / DH verb; [Cambridge](https://dictionary.cambridge.org/pronunciation/english/mouth). |
| entrance | Existing initial-stressed noun / final-stressed verb; [Cambridge](https://dictionary.cambridge.org/pronunciation/english/entrance). |
| row | Existing OW rowing / AW argument; [Cambridge](https://dictionary.cambridge.org/us/pronunciation/english/row). |
| does | Existing do-verb readings and regular voiced plural of doe; [AHD doe](https://ahdictionary.com/word/search.html?q=doe) attests the plural. |
| affect | Existing final-stressed verb; add AE-first-stressed noun (emotional expression), not a synonym for effect; [AHD](https://www.ahdictionary.com/word/search.html?q=affect). |
| consort | Add initial-stressed noun; preserve final-stressed verb; [AHD](https://www.ahdictionary.com/word/search.html?q=consort). |
| export | Add final-stressed verb; initial stress remains available for noun and also attested verb; [AHD](https://www.ahdictionary.com/word/search.html?q=export). |
| overlap | Add final-stressed verb; [AHD](https://www.ahdictionary.com/word/search.html?q=overlap). |
| replay | Add initial-stressed noun; [AHD](https://www.ahdictionary.com/word/search.html?q=replay). |
| reprint | Add initial-stressed noun; [Collins American English](https://www.collinsdictionary.com/us/dictionary/english/reprint) also lists this stress as a possible verb. |
| rerun | Add a clearly initial-stressed noun and final-stressed verb; keep bundled dual-primary-stress reading separately rather than changing its saved index. [AHD](https://www.ahdictionary.com/word/search.html?q=rerun). |
| grease | Add optionally voiced verb ending; S remains both noun and verb, not all speakers use Z. [AHD grease](https://www.ahdictionary.com/word/search.html?q=grease), [AHD regional note](https://www.ahdictionary.com/word/search.html?q=greasy). |
| discourse | Add final-stressed verb; [AHD](https://www.ahdictionary.com/word/search.html?q=discourse). |
| interchange | Add initial-stressed noun; preserve the two bundled final-stressed verb realizations; [AHD](https://www.ahdictionary.com/word/search.html?q=interchange). |
| mouse | Add optional voiced verb ending; S remains noun and verb. [AHD](https://www.ahdictionary.com/word/search.html?q=mouse). Mouse can now match browse when performed as voiced verb, so use grouse as the unvoiced negative control. |
| contact | No invented stress shift: same reading for noun/verb; [AHD](https://www.ahdictionary.com/word/search.html?q=contact). |
| dispute | Same stress for noun/verb; [AHD](https://www.ahdictionary.com/word/search.html?q=dispute). |
| interview | Same reading for noun/verb; [AHD](https://www.ahdictionary.com/word/search.html?q=interview). |

Other possible candidates considered: blouse has AHD S/Z alternants not confined to noun/verb, and louse has a verb in AHD without a separately voiced pronunciation. They remain as separate general vocabulary coverage issues, not invented noun/verb sound shifts. This review is not an exhaustive English homograph inventory.

## Source rights and limits

The packaged CMUdict source SHA-256 is `81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22`, identical to the P46 verified upstream copy. Its licensed notice SHA-256 is `bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a`. Before this change the primary build kept the notice but phone preview did not package it; both now ship the exact notice, linked and cached offline. The added phone sequences are individual factual transcriptions and context examples are original, not copied definitions/audio or a reproduced dictionary. Source links are explicit. The separate full vocabulary rights/reproducibility audit 2.1 remains open.

## Data and ranking

The complete before/after index comparison found 251,429 identical ordered spellings, only 11 changed word records, 12 appended readings, no moved originals, unchanged POS/frequency/other fields, and 93,472→93,476 perfect keys. Both browser search implementations use the same inventory; the phone build additionally exposes the existing context examples and tracks the final token's start for phrase pronunciation selection. Reading source details distinguish supplements from CMUdict, and an unreviewed ordinary word such as constructor must not inherit any source from the object prototype. No claim of automatic semantic disambiguation or audio listening.
