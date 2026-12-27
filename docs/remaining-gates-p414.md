# Current remaining requirements and measured dependencies (P414)

Exact audited product checkpoint: P413 e513b95cc3bab9e521aaf293bca581dac3384253. **445/509 verified, 64 open.** The [64-row machine-readable disposition](remaining-gates-p414.json) preserves the original checklist IDs and primary dependencies: 14 technical, 16 handset, 12 writer/listening (28 human total), 21 final aggregates/delivery, one release authorization. No checkbox changed.

## Current performance evidence

Fresh 360px Chromium, 4× host-relative CPU, offline after dictionary ready for warm tests; cold tests use loopback without network throttling. These are not physical hardware or mobile-network results. All 96 warm searches completed with no errors/timeouts; the deliberately unknown query was empty as expected.

| Metric | Primary | Compact |
| --- | ---: | ---: |
| Typical warm queries | 36 | 36 |
| Submit-to-result median | 48.2 ms | 103.0 ms |
| Submit-to-result p95 | 107.2 ms | 144.7 ms |
| At/over 100 ms | 2 | 20 |
| Two-frame opportunity p95 | 190.9 ms | 171.2 ms |
| Cold verified input, three contexts | 922.4–1180.8 ms | 1599.6–1902 ms |
| Cold first-result two-frame opportunity | 8051.6–9877 ms | 7605.7–9118.7 ms |
| 1,646-row continuous-scroll down p95, two runs | 93.4–121.5 ms | 98.2–115.8 ms |

Each cold context rendered all 32 first-batch rows without page errors. All four continuous-scroll runs mounted all 1,646 ordered results with sticky controls and no horizontal overflow. Downward maxima 383.9–464.5 ms; upward maxima 79.2–536.7 ms. Keep the 100 ms, two-second representative mobile startup, and smooth scrolling requirements open. The input-only timing cannot establish that the full dictionary is usable within two seconds.

[Warm raw samples](current-warm-p414.json) · [Cold samples](current-cold-p414.json) · [Scroll samples](current-scroll-p414.json) · [Current phase profile](current-profile-p414.json).

Two independent instrumented profile runs attribute 706.63/628.517 ms compact visible JS self-samples per 16-query trial to capturePosition, versus 55.466/32.542 ms primary. Compact engine median 25.65/21.95 ms; UI-residual median 78.3/65.35 ms. This is diagnostic attribution, not an exact layout duration. P284 deferred, P307 selective and P407 pre-render compact variants preserved the relevant state but worsened visible frame tails; do not repeat them or weaken the metric. The native timing capture is intended to collect realistic evidence before another device-specific tuning cycle.

## Source and release state

P406 reached a historical candidate for every 3,103 later Wiktionary reference. The original scrape and actual source text/category membership remain unrecovered; the accessible historical message search did not yield original source evidence. Current metadata and source notices do not establish complete clearance. P411 explicit verified-only filter preserves default recall and gives writers a choice; an unclassified record is not proof of invalidity.

P408 exact hosted [run 51843865806](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51843865806) passed 501 core, 815 offline browser, 94 server browser and 16 Worker tests (1,426 total) plus stress. P409, P411 and P413 exact hosted runs remain pending at snapshot; owner-private P395 v6 is separate and protected. No main/public change. The [native acceptance plan](native-acceptance-plan-p401.md) gives a short first session, optional timing capture and the full mapped acceptance tasks. No physical device or writer judgment was simulated.
