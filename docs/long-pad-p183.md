# P183 — 2,000-line mobile pad profile and preview repair

Three fresh offline contexts per format, before and after, using Chromium 158 at 360 × 800 CSS px, DPR 2, touch/mobile and host-relative 4× CPU throttling. Real input/plan events through the analysis debounce to the stats DOM mutation; two-animation-frame paint proxy; actual Tab/Shift+Tab focus traversal. The lyrics are synthetic. Not physical A16 timing or IME measurement.

Before the repair, the primary 2,000-line median was 576.2 ms and the preview 4,186.3 ms. The preview walked every previous line when comparing suffixes and rescanned earlier plan lines, unlike the indexed/grouped primary implementation. It also rejected 60,000 characters and left one obsolete line's derived analysis displayed after rejection. Both formats retained the raw text. Preserve the [original evidence](long-pad-p183-before.json).

Port the primary sound-suffix grouping and linear rhyme-plan conflict indexing to the isolated preview. Match the primary explicit 60,000-character/2,000-line analysis boundary, compute density over the full bounded input, invalidate pending analysis during debounce, and clear obsolete derived output on rejection without changing pad text.

| Scenario | Primary before → after median ms | Preview before → after median ms |
| --- | ---: | ---: |
| 2,000-line input | 576.2 → 600.3 | 4,186.3 → 572.3 |
| Edit middle of lyric | 510.2 → 500.1 | 4,111.7 → 538.4 |
| Invalid plan Z | 637.6 → 523.3 | 3,908.2 → 602.5 |
| Invalid plan A1 | 471.8 → 529.0 | 3,863.8 → 702.7 |
| Invalid plan IJ | 601.9 → 533.3 | 3,881.0 → 490.7 |
| Valid ABAB | 678.3 → 601.4 | 3,698.6 → 590.9 |
| Free plan | 518.2 → 571.5 | 3,568.3 → 627.8 |
| 9,999 uninterrupted characters | 334.1 → 306.4 | 2,733.1 → 2,844.4 |
| 60,000 characters/2,000 lines | 1,284.2 → 1,093.8 | rejected → 1,009.7 |
| 60,001 characters (expected rejection) | 328.5 → 356.6 | 210.8 → 376.0 |
| Return to 2,000 lines | 432.7 → 359.1 | 3,405.7 → 383.0 |

Observed median preview latency for the 2,000-line initial input fell by approximately **86%** in this synthetic profile, from 4.19 s to 0.57 s. Not all scenarios improved. The preview's first long unknown token still took a median 2.84 s; do not attribute the entire delay to one source without further instrumentation. The measurements are sequential, not exact reproducibility of runtime.

All 66 final scenarios retained the full typed and saved source text, zero horizontal document overflow, all 18 invalid plan inputs reported the warning, all six valid plans showed ABAB, all six keyboard sequences navigated plan → pad → plan → pad without alteration, and all six 60,000-character inputs rendered 2,000 analysis rows. All six expected over-limit errors cleared the stale result nodes, and recovery rendered all 2,000 lines. [Final raw measurements](long-pad-p183-after.json) retain each timing, including frame proxies and adverse observations.

Final regression suite: 39 repeated Chromium cases covering boundaries, error cleanup, both-format broken-rhyme and plan/density comparisons, numeric analysis, combinations and cadence; six repeated measurement-unit cases; 289 full non-browser cases. The measurement requirement is checked; actual handset stress, native keyboard and battery/performance goals remain open.
