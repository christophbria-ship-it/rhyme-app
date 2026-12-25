# P288 reproducible dictionary and frequency provenance

This is an evidence update to the [P251 source audit](source-provenance-p251.md), not a declaration that every mixed dataset has been legally cleared. Source and license matches identify reproducible upstream bytes, not necessarily the exact historical installation/download sequence.

## Recovered source-data evidence

| Stored material | Independently verified matching source | Result |
|---|---|---|
| CMUdict | [Official repository revision 74790861](https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690), also [dictionary path revision 0f8072f8](https://github.com/cmusphinx/cmudict/blob/0f8072f814306c5ee4fbf992ed853601b12c01f9/cmudict.dict) | Both official dictionary snapshots are byte-identical to the committed dictionary; the pinned official LICENSE is byte-identical to the local notice. |
| Frequency data | [wordfreq 3.1.1 release](https://pypi.org/project/wordfreq/3.1.1/), [official package digest](https://pypi.org/pypi/wordfreq/3.1.1/json), and the verified wheel's English large list | Every one of the 235,851 rows, including spelling, numeric value, order, separators and newline bytes, reproduced exactly from CMUdict and the stored selected extra spellings. |
| Extra-word selection | Same wordfreq data, existing documented spelling filter and original CMUdict membership | All 135,947 stored selected spellings appear in the same order as the filtered 135,948-item source prefix, excluding exactly one omitted candidate, nwc. The inferred selection target is 262,000 (126,052 CMUdict keys plus 135,948 prefix entries); this does not prove the original process configuration or why that candidate was omitted. |

The [machine-verifiable ledger](source-provenance-p288.json) identifies exact official wheel, English frequency-data, local source, reproduced output, upstream notice, package license and packaged-notice SHA-256 values; no frequency value, spelling or pronunciation changed. The local CMUdict Git blob exactly matches the official pinned blob. The original wordfreq installation and package dependency versions are still historically unrecorded; version 3.1.1 is a verified matching, reproducible release. This audit does not reproduce neural pronunciation generation, provenance of individual historical estimates, or prove a unique source version.

## Attribution and distribution

The official [wordfreq repository](https://github.com/rspeer/wordfreq) and [pinned author notice](https://github.com/rspeer/wordfreq/blob/912caf64b657478d1dff1138efdc078947d54bb1/NOTICE.md) identify Robyn Speer and the applicable data terms, distinct from the Apache-licensed Python code. The [CC BY-SA 4.0 legal code](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) explains attribution, indication of modifications and share-alike for adapted licensed material. The app packages [a local wordfreq-derived data notice](../data/WORDFREQ-NOTICE.txt) with the original pinned author notice and the verified wheel's code-license notice (for reference; upstream Python software is not bundled). It identifies the reproduction source, describes the selection, rounding and encoding modifications, and applies the upstream data terms to the wordfreq-derived portions without labeling the whole application or independently licensed datasets as wordfreq data. The source page links the verified CMU revision and provides the new notice offline.

These source-attribution improvements do not determine the copyright status of individual phonetic facts or settle obligations for all combined datasets. P251's remaining concerns include the original G2P generation dependencies/model, GloVe/ConceptNet source bytes and derivative distribution, Wiktionary per-entry historical revisions, generated phrases and the unused legacy files. Keep 2.1 open pending broader validated expansion and source/distribution review.

## Reproduction

Verify the wheel hash against the PyPI JSON before installing it in an isolated environment, then run `tools/audit_wordfreq_provenance.py --wheel PATH_TO_VERIFIED_WHEEL --cmudict-upstream PATH_TO_OFFICIAL_CLONE --output REPORT.json`. The tool performs no network access or source mutations; the optional clone must contain the pinned verification commits. Three independent final runs produced an identical full ledger. The normal application's build/test environment does not need wordfreq or any new runtime dependency. Permanent tests pin the verified local input bytes and exact packaged notice segments; the actual offline source notice is exercised in both interfaces.

## Follow-up P289

[Full pronunciation reconstruction](pronunciation-provenance-p289.md) matches all raw stored extra-word pronunciations and inferred selection order using a verified matching release. The original historical environment remains uniquely unrecorded; neural inference provenance is now reproducible, not a guarantee of linguistic accuracy. Association and phrase-source concerns remain open.

Follow-up [P290](association-provenance-p290.md) reproduces all 78 historical association files and 14,555 ConceptNet-tagged raw phrases using verified matching archive inputs, preserving the sole subsequent P262 metadata correction. Original historical installation versions and the independent Wiktionary/generated phrase inputs remain unresolved.
