# Remaining acceptance gates after P423–P427 (December 26 UTC)

The original 509 checklist rows are unchanged: 445 verified, 64 open. The
classification in P414 remains 14 technical, 16 handset, 12 writer/listening,
21 final aggregate/delivery and 1 release authorization. No broad item was
checked solely because a narrower subtest passed.

The owner asked the assistant to finish independently verifiable work while
they use Suno. Do not ask for more handset tests during that session.

## New verified evidence

- Exact P422 hosted run 51875505164: 532 core, 827 offline browser, 94 server
  browser and 16 Worker tests (1,469 total), plus stress pass.
- P423 private v11 provides an explicit safe update page. The exact old P199
  and v10 app formats converged to the new build in four migration contexts
  with draft, word bank, theme and offline search preserved; an earlier
  root attempt had not finished at 120 seconds and was not counted as a pass.
  The private app is owner-only and main/public unchanged. Exact P423 hosted
  full run was pending at publication.
- Actual A16 v10 isolated phone version `8458d9420d65`: the reported theme
  label is visibly complete in both Rhymes and Line Helper. The device report
  was online, controlled, 411 × 805 CSS viewport, DOM ready 822 ms and
  dictionary ready 4515 ms, zero recorded errors, no warm search samples.
  This is a single startup observation, not a pass of the two-second
  full-usable-interface gate.
- P425 source-attested nine additional names from official Census/SSA
  sources. All 251,515 records preserved; nine existing POS-only updates,
  exact 128 line and 64 rhyme cases for each browser format, 64 default
  Python/browser line results exact, three strict opt-in additions in
  the historical forget comparison reconstructed by an exact inverse.
  534 core and six focused browser tests passed; the full hosted run remains
  separate.
- P426 tested a distinct offscreen row visibility strategy at 360px/4× CPU.
  Baseline both formats mounted all 1,646 ordered results, with down-frame
  p95 135.3/164.8 ms for primary/phone, no backward jumps. Candidate produced
  no complete primary measurement within 130 seconds and was rejected,
  rather than ship a speculative change. No candidate CSS was retained.
- P427 adds stable diagnostic codes and bounded descriptions, source
  location and operating conditions while preserving privacy.

## Exact next evidence required, not work to repeat

| Checklist IDs | Remaining evidence |
|---|---|
| 2.1 | Original Wiktionary snapshot and exact category/content licensing provenance still missing; do not equate candidate metadata or a new attribution with that snapshot. No unsupported licensing claim. |
| 7.5, 10.3, 10.4 | Representative A16 warm/cold/search-to-render timing; existing lab variants rejected where frame tails worsened. The actual 4515 ms dictionary-ready observation is not a two-second pass. |
| 7.19, 10.5 | Native long-list scrolling and precise state restoration. Rejected whole-grid or offscreen-row containment must not be repeated without distinct evidence. |
| 9.3, 9.9, 17.99 | Continue only positively evidenced vocabulary defects; verified names remain opt-in, ambiguous lexical forms are not suppressed. No generic completeness or spoken-feedback claim. |
| 12.39, 14.9, 14.17 | Fix actual reproducible failures and verify exact candidate. The reported dropdown and update-path defect received specific correction, and P427 improves fault descriptions. Broad acceptance remains open. |
| 16.9 | Final walkthrough of all independent technical acceptance gates before the complete native session; no premature readiness claim. |
| 17.14 | Physical accent-switch timing and perceived usefulness for sung/rap delivery; a laboratory proxy is not the perception test. |

No live public release is authorized. Keep private preview version pinning
separate from ongoing development. Do not delete or mark requirements to
make the completion percentage look better.

P428 update: the separate read-only historical revision-content audit retrieved
all 3,103 pre-cutoff candidates and identified English sections in every one.
Twenty-four duplicate sample retrievals matched content hashes exactly.
The new source notice links the factual evidence and aggregate name-frequency
sources. This closes the independent candidate-content retrieval step, not
the original extraction or licensing question in 2.1.
