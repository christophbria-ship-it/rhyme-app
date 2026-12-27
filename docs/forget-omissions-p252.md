# P252 review of five historical comparison queries (17.99, partial)

P64 compared five RhymeZone result-page counts to local strict results. The exact historical list is not available. The indexed [forget result page](https://www.rhymezone.com/r/rhyme.cgi?Word=forget&typeofrhyme=perfect) still reported 1,411 results when reviewed, but a source snapshot returned an incomplete listing; no claim is made of 1,411 individually reviewed items. P196 already reviewed all 34 currently visible rare-query candidates for orange, purple, silver and month. This checkpoint addresses a further 17 selected forget candidates. The [current measured ledger](forget-omissions-p252.json) records both formats, strict and broad decisions, explicit name selection, and reverse queries.

## Reviewed missing words

Eight existing estimated entries had authoritative pronunciation evidence. Four already had plausible estimates, four had incorrect or incomplete sound sequences. Promoted only the eight documented readings, with independently paraphrased senses and per-entry links in data/reviewed-words.json. The seven legitimate strict endings are briquette, coquette, cuvette, galette, raclette, soubrette and noisette. The eighth, beignet, ends in a different vowel and is deliberately **not** a forget rhyme. Its two reviewed North American readings correct the erroneous generated final T.

- [Briquette](https://dictionary.cambridge.org/us/dictionary/english/briquette) and [galette](https://dictionary.cambridge.org/us/pronunciation/english/galette): documented US /ɛt/ ending.
- [Cuvette](https://www.merriam-webster.com/dictionary/cuvette), [coquette](https://www.merriam-webster.com/dictionary/coquette), [raclette](https://www.merriam-webster.com/dictionary/raclette), [soubrette](https://www.merriam-webster.com/dictionary/soubrette), [noisette](https://www.merriam-webster.com/dictionary/noisette): documented ending and stress; secondary Collins/Cambridge entries corroborate several forms.
- [Beignet](https://www.merriam-webster.com/dictionary/beignet): actual final vowel /eɪ/; no T. [Cambridge pronunciation](https://dictionary.cambridge.org/us/pronunciation/english/beignet) corroborates the final vowel.

The two unreviewed personal names Annette and Babette already have known raw pronunciations and return forget in a reverse search, but remain absent from forward results even with current name opt-in because neither is classified in the current case-only table. Do not silently mark them verified or claim the name toggle is comprehensive. The four ordinary multi-word combinations reviewed have verified independent token readings and reverse match potential, but are absent from the forward phrase bank. Further phrase-source and name review is queued separately. Internet, asset and sunset retain nonexact stress-shift labels; the source spelling alone does not establish a stressed perfect ending.

## Measured output

| Query | P64 historical local | P251 local baseline | P252 |
|---|---:|---:|---:|
| forget | 96 | 98 | 105 |
| orange | 0 | 1 | 1 |
| purple | 0 | 5 | 5 |
| silver | 1 | 2 | 2 |
| month | 0 | 0 | 0 |

Current counts are identical across both formats. Index record diff confirms exactly eight modified spellings, no overall additions/removals, and no unrelated record change. Across 42 actual paired search cases (seven queries, three flexibility levels, two formats), 30 retained identical membership. Twelve added exactly the seven reviewed perfect matches; no removed existing candidate or modified retained strength/type/matched syllables. Existing order changed in ten affected groupings; no claim of unchanged order. All seven exact matches work in both directions, while beignet does not appear in forget broad search. Native speech/retry acceptance and complete historical-source coverage remain unverified. Existing P246 slow-file tests already measured serial transfers, not human spoken feedback.
