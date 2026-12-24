# Hosted acceptance evidence: P124–P173

Snapshot: 2026-12-24 09:18:55 UTC. Source: the actual push-triggered GitHub Actions Tests workflow on the retained development commits. These are workflow outcomes, not a cross-product score or a substitute for the 509 requirements.

| Scope | Count |
|---|---:|
| All named checkpoints in this cohort | 50 |
| Completed successfully | 29 |
| Completed unsuccessfully | 17 |
| Incomplete at observation | 4 |

This fixed cohort is every named first-parent P124–P173 checkpoint, including failures and unfinished runs. The [machine-readable ledger](hosted-acceptance-ledger-p124-p173.json) links all fifty results and their exact commits. Earlier experiments and adverse evidence remain in [acceptance.md](acceptance.md); this is not a claim to re-audit all pre-P124 logs or all competitor metrics.

## Scoring and evidence rules

- Preserve the denominator of every specified scenario and all 509 requirements. Never discard an adverse case, switch test inputs after seeing outcomes without disclosing why, or count an incomplete workflow or a timed-out workflow as a pass.
- Test case passes, full workflow success, feature verification and physical-handset acceptance are distinct. Record each using its actual scope. Reopen a checked requirement if evidence invalidates it; publish the correction and retest without lowering its threshold.
- Use the same inputs, modes, acceptance criteria and measurements for meaningful comparisons; mark a missing external feature, untested subjective criterion or unavailable provider as unknown rather than assigning a convenient score. No claim of superiority or 100% completion from this cohort.
- Do not mistake successful subsequent runs for a change to the historical adverse outcome. Snapshot status remains immutable; later evidence can be linked in a new record.

## Every adverse workflow in the cohort

| Checkpoint / original run | Reported application test totals | Failure(s) | Subsequent repair evidence |
|---|---|---|---|
| [P124](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51504190768) | 2 failed, 538 passed in 786.14s (0:13:06) | test_delayed_offline_definition_at_end_of_results[restore], test_reflow_at_200_percent_css_zoom[] | P125/P126; P126 hosted green |
| [P125](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51504841025) | 542 passed in 807.10s (0:13:27) | Test step timed out | P129 split bounded CI stages; P129 hosted green |
| [P127](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51507011648) | 1 failed, 549 passed in 823.16s (0:13:43) | test_private_offline_songwriter_workflow_without_subscription[] | P132 fixed history disclosure/focus; P132 hosted green |
| [P138](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51517730616) | 1 failed, 577 passed in 902.55s (0:15:02) | test_search_and_line_touch_targets_with_larger_text[320] | P141 corrected coordinate measurement fixture; later hosted green |
| [P144](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51524000709) | 3 failed, 597 passed in 913.85s (0:15:13) | test_best_match_ending_diversity, test_reviewed_explicit_vocabulary_and_neutral_terms_offline[], test_reviewed_explicit_vocabulary_and_neutral_terms_offline[phone/] | P147 restored abbreviation rank and neutral-term fixture; P153 hosted green |
| [P145](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51525252523) | 3 failed, 600 passed in 1009.22s (0:16:49) | test_best_match_ending_diversity, test_reviewed_explicit_vocabulary_and_neutral_terms_offline[], test_reviewed_explicit_vocabulary_and_neutral_terms_offline[phone/] | P147 restored abbreviation rank and neutral-term fixture; P153 hosted green |
| [P146](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51526573547) | 3 failed, 603 passed in 1136.45s (0:18:56) | test_best_match_ending_diversity, test_reviewed_explicit_vocabulary_and_neutral_terms_offline[], test_reviewed_explicit_vocabulary_and_neutral_terms_offline[phone/] | P147 restored abbreviation rank and neutral-term fixture; P153 hosted green |
| [P147](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51527757196) | 2 failed, 609 passed in 960.84s (0:16:00) | test_written_abbreviations_and_reading_labels[], test_written_abbreviations_and_reading_labels[phone/] | P150 narrowed abbreviation detail fixture; P153 hosted green |
| [P148](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51528974353) | 3 failed, 611 passed in 909.65s (0:15:09) | test_mood_and_unusual_phones, test_written_abbreviations_and_reading_labels[], test_written_abbreviations_and_reading_labels[phone/] | P150 abbreviation locator and P151 explicit vowelless reading; P153 hosted green |
| [P149](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51530511212) | 4 failed, 613 passed in 970.29s (0:16:10) | test_mood_and_unusual_phones, test_phone_contraction_lookup, test_written_abbreviations_and_reading_labels[], test_written_abbreviations_and_reading_labels[phone/] | P150/P151 plus P153 contraction selector; P153 hosted green |
| [P150](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51531233178) | 2 failed, 618 passed in 930.25s (0:15:30) | test_mood_and_unusual_phones, test_phone_contraction_lookup | P151/P153 corrected older reading/contraction fixture expectations; P153 hosted green |
| [P151](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51531980680) | 1 failed, 622 passed in 926.36s (0:15:26) | test_phone_contraction_lookup | P153 exact contraction selector; P153 hosted green |
| [P152](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51532799572) | 1 failed, 625 passed in 967.94s (0:16:07) | test_phone_contraction_lookup | P153 exact contraction selector; P153 hosted green |
| [P154](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51534677483) | 1 failed, 631 passed in 1001.97s (0:16:41) | test_offline_suffix_winners | P158 bounded Latin-1 suffix buckets; P158 hosted green |
| [P155](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51535462898) | 1 failed, 634 passed in 1019.97s (0:16:59) | test_offline_suffix_winners | P158 bounded Latin-1 suffix buckets; P158 hosted green |
| [P156](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51536375320) | 1 failed, 637 passed in 1139.23s (0:18:59) | test_offline_suffix_winners | P158 bounded Latin-1 suffix buckets; P158 hosted green |
| [P157](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51537291009) | 1 failed, 640 passed in 874.96s (0:14:34) | test_offline_suffix_winners | P158 bounded Latin-1 suffix buckets; P158 hosted green |

## Still incomplete at snapshot

[P170](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51551438589), [P171](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51553005029), [P172](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51553403819), [P173](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51553820357). No conclusion is assigned to any of them.

**Separate local adverse measurement.** P170's related HTTP p95 was 1,157.90 ms (limit 2,000), but ordinary cold HTTP p99 was 240.58 ms (limit 200); the full local stress test failed. The 17.6 investigation remains open. Its data are retained in acceptance.md even though other hosted runs passed. No relaxation of the gate.

Reproduce the ledger validation: `python tools/audit_hosted_ledger.py --ref HEAD`. The validator rejects a missing checkpoint, mismatched commit, duplicate run link, premature success conclusion, or an adverse result without supporting failure evidence. It checks the stored snapshot against the retained Git history, not the continually changing live workflow state.
