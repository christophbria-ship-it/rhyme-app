# P178 — measured search relevance

The [frozen probes](relevance-audit-cases.json) contain 24 common, irregular, ambiguous and difficult songwriter queries. Sixteen use strict end-rhyme score 100; eight use the broader 55–100 range. Each has selected positive and negative examples, not an exhaustive synonym or pronunciation judgment. Ranked positive coverage, reciprocal rank, judgments in the first ten rows and actual top-ten length use identical rules across the primary and isolated phone development formats. Raw CMUdict provides a separately computed strict stressed-tail check; no app ranking or similarity function supplies those labels. It is also a source of the shipped index, not a blind independent user study.

## Final measurement

| Measure | Primary | Phone preview |
|---|---:|---:|
| Queries with results | 24/24 | 24/24 |
| Labeled positive examples anywhere | 88/88 | 88/88 |
| Labeled positive examples in top ten | 63/88 | 60/88 |
| Queries with at least one labeled positive in top ten | 23/24 | 23/24 |
| Labeled negative hits in top ten | 0 | 0 |
| Mean reciprocal rank of first labeled positive | 0.734028 | 0.734343 |
| Labeled top-ten slots / actual slots | 63/232 | 60/232 |
| Strict top-ten slots matching raw CMU stressed tail | 145 | 142 |
| Strict top-ten raw CMU divergences | 1 | 1 |
| Strict top-ten not judged by raw CMU | 6 | 9 |

Do not interpret the unlabeled slots as incorrect or calculate overall precision from them. Top-ten positive coverage and mean reciprocal rank are measured on the explicitly selected examples only. The full ranking evidence contains candidate strength/type/score for the top ten, sample ranks even outside the top ten, and reference divergences. The counts do not establish every word's meaning, every accent or a universal songwriter preference.

## Adverse results and independent adjudication

- **Banjo:** none of its three selected close matches reached the top ten. Tango and mango were ranks 12/14 in the primary and 11/13 in the preview; fandango was 142/136. The leading rows were permitted secondary-stress suggestions. All later negative-label hits are retained: banjos, bongo, rhythms, reps, steps, pickups. Those reflect the broader range and our manual preference, not a strict false-rhyme finding. Relevance ordering and broader acceptance remain open.
- **Bough → row:** both formats show one raw source disagreement. The retained CMUdict has only R OW1 for row; the app has the documented R AW1 reading for an argument. [Cambridge's pronunciation](https://dictionary.cambridge.org/pronunciation/english/row) independently confirms US /raʊ/. Keep the raw discordance visible rather than changing the reference corpus or claiming a false exact rhyme.
- The first label validation rejected unfrozen as a strict positive for frozen because the retained CMUdict final unstressed vowels differ. It was removed from the judged set before inspecting rankings, not counted as a negative. After initial capture, colonel → eternal appeared at rank 6 in both formats as a labeled negative, but check against raw CMUdict showed the same ER N AH L tail. [Colonel](https://dictionary.cambridge.org/us/pronunciation/english/colonel) and [eternal](https://dictionary.cambridge.org/pronunciation/english/eternal) supply independent dictionary confirmation. The initial fixture had misclassified this word; the final label is positive. The [original results](relevance-audit-p178-original.json) retain the adverse rank, 87/87 original positives and one top-ten negative per format. No search code or ranking was changed. The label validator now rejects strict negative examples that share a raw reference tail.

Three runs of the original corrected-preflight fixture produced identical results. After the explicitly documented adjudication, three further complete measurements had byte-identical results. Full reproducible [final results](relevance-audit-p178.json), [case definitions](relevance-audit-cases.json), [audit runner](../tools/audit_result_relevance.py) and [grading tests](../tests/test_relevance_audit.py) are retained. 12 final repeated grading tests and 281 full non-browser tests passed. This closes a measurement requirement, not the overall result-quality, testing, publishing or physical device requirements.
