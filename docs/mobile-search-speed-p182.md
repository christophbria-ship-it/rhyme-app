# P182 — search-speed measurement on synthetic representative profiles

Chromium 158.0.8127.0 on a Linux x86-64 cloud host. Three fresh contexts per format and per profile, sequentially, no concurrently running CPU-intensive tests. Desktop baseline: 1366×900, DPR 1, 1× CPU; midrange mobile proxy: 412×892, DPR 2, touch/mobile, 2× CPU; affordable/budget mobile proxy: 360×800, DPR 2, touch/mobile, 4× CPU. CPU throttles are relative to this host, **not calibrated hardware emulators**. Actual Galaxy A16 testing remains required.

Dictionary and service-worker control were ready before switching offline. Each context submitted the same 12 typical and four edge queries using the actual form. Timing is from submission to final result status and initial result DOM, excluding keyboard entry, cold downloads and initial dictionary build. A pair of animation frames gives a paint-opportunity proxy, not physical display latency. No network throttling was applied because the measured lookups were offline.

## Typical nonempty search outcomes (36 per profile and format)

| Profile | Format | Median ms | p95 ms | Worst ms | At/over 100 ms | Frame-proxy p95 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Desktop baseline | Primary | 31.40 | 67.30 | 87.60 | 0/36 | 79.70 |
| Desktop baseline | Preview | 20.55 | 35.30 | 36.70 | 0/36 | 42.20 |
| Midrange proxy | Primary | 39.05 | 94.40 | 162.50 | 1/36 | 107.70 |
| Midrange proxy | Preview | 63.95 | 154.50 | 179.20 | 6/36 | 169.70 |
| Budget proxy | Primary | 109.40 | 406.50 | 728.50 | 24/36 | 420.40 |
| Budget proxy | Preview | 100.25 | 195.80 | 234.60 | 18/36 | 216.20 |

**288/288 completed lookup outcomes**, including 18 expected empty spelling-probe results for fogret, with zero errors/timeouts. There were 216 nonempty typical cases and 49 at or above 100 ms; 42 of 72 budget-proxy typical cases exceeded or equaled that mark. Primary budget tickets ran 728.5, 71.0 and 406.5 ms; fields 77.5, 332.7 and 110.2 ms. The cause of those tails is not established from wall-clock timing. Preview budget tickets remained 67.6, 63.4 and 64.4 ms. No averages or favorable sample subset erase the adverse results.

This closes the **measurement** requirement 12.32. The actual 100 ms typical-search gate (10.3), two-second startup gate (10.4), overall performance/usability, device-specific behavior, and optimization requirements stay open. The three trials are independent timed observations, not byte-identical data or an A16 performance guarantee.

Reproduce using [runner](../tools/audit_mobile_search_speed.py), [raw observations](mobile-search-speed-p182.json), and [measurement math tests](../tests/test_mobile_speed_audit.py). Six repeated unit cases and 287 full non-browser cases passed.
