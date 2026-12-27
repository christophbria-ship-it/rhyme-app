# P289 reproducible raw pronunciation generation

Follow-up to [P288 source-data verification](source-provenance-p288.md) and [P251 licensing/provenance audit](source-provenance-p251.md).

The committed historical preparation script combined selected word forms with the first matching CMUdict pronunciation and rule-derived suffixes, then directly called the G2P model's released prediction method for other spellings. The original installation, model and dependencies were not recorded. The reconstruction below uses independently verified public releases to prove a matching generation pipeline, not to assert a unique original environment.

| Material | Matching source |
|---|---|
| Selected spellings and frequency source | [wordfreq 3.1.1 package and data](https://pypi.org/project/wordfreq/3.1.1/), exact English-large member and wheel hashes from P288 |
| First pronunciation/base source | [Official pinned CMUdict revision](https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690), exact source bytes verified in P288 |
| Released G2P inference | [g2p_en 2.1.0](https://pypi.org/project/g2p-en/2.1.0/) wheel, verified SHA-256 against [official PyPI metadata](https://pypi.org/pypi/g2p-en/2.1.0/json); exact released checkpoint20.npz hash and matching installed code members |
| Initialization corpora | [Official NLTK data index](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/index.xml), matching published SHA-256 checksums of cmudict and averaged_perceptron_tagger ZIPs. The actual direct predict path uses the neural weights; those corpora are for initialization, not evidence of linguistic correctness. |

The deterministic historical `derive` function was independently exercised on every stored extra word before model generation: all 20,876 originally marked derived rows exactly matched, and no G2P-marked row unexpectedly met that rule-based derivation condition. A 1,024-word evenly spaced estimate sample matched the released model exactly, and the model returned an empty sequence for nwc. The full generation from the inferred 135,948-candidate source prefix then reproduced the entire 135,947-row `data/extra_words.tsv` byte for byte: 20,876 rule-derived, 115,071 model estimates, and one omitted empty prediction (nwc). It preserved ordering, confidence labels, phones, separators and newline bytes, with no changed or missing stored row. This explains the omission under the matching pipeline; the original execution log is absent. All three independent full runs matched exactly; the second and third also verified the installed bytes of nine wordfreq release members and five g2p_en release members, and their ledgers are identical. See the [machine-verifiable ledger](pronunciation-provenance-p289.json).

The verified wheel includes Apache License 2.0 text (SHA-256 `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1`; [official upstream license](https://github.com/Kyubyong/g2p/blob/master/LICENSE.txt)). The upstream software, model and corpora are not distributed in the app. The source page describes the matching release and explicitly distinguishes estimates from verified readings. This reproduction demonstrates generation provenance, **not** that a model-generated pronunciation is a legitimate word or accurate rhyme. The existing candidate eligibility policy and source-reviewed overrides remain unchanged.

## Reproduce

Install the two SHA-verified wheels and their dependencies in an isolated audit environment. Provide the independently verified NLTK files in an isolated data directory and run:

`tools/audit_pronunciation_provenance.py --wordfreq-wheel PATH_TO_WHEEL --g2p-wheel PATH_TO_WHEEL --nltk-data PATH_TO_NLTK_DATA --output REPORT.json`

The tool reuses the original pure rule function, not the original script's import-time writing/generation behavior; it calls the released model directly to recreate every raw row in memory and only writes an evidence report. No data file, product dependency or app model is changed. It checks source/model hashes, installed release member bytes, exact raw output bytes, omissions and mismatches. P251/P288's residual association, phrase-source and broader data-licensing concerns remain open.

Follow-up [P290](association-provenance-p290.md) reproduces all 78 historical association files and 14,555 ConceptNet-tagged raw phrases using verified matching archive inputs, preserving the sole subsequent P262 metadata correction. Original historical installation versions and the independent Wiktionary/generated phrase inputs remain unresolved.
