# P188 — cold startup phase isolation and responsive preview indexing

Parent P187; Chromium 158. Three widths at 4× CPU slowdown, fresh contexts, local loopback, no network throttling. Temporary copies instrument file fetch/headers/JSON completion, completion of required shards, index build, sort, dictionary readiness, observed first input and result frame (two animation frames after the done status). PerformanceObserver records main-thread long tasks; resource and paint timings retained in raw files. The benchmark waits for the application search controls to initialize, fills and submits “forget,” and verifies nonempty results. Earlier automated input probes racing the URL-driven startup search sometimes failed or duplicated the query; the final protocol uses a blank URL and explicit submission rather than treating those runs as valid measurements.

| Width | Format | Input ms before → after | Shard phase ms | Index phase ms | Sort ms | First result frame ms | Longest task ms |
|---:|---|---:|---:|---:|---:|---:|---:|
| 320 | Primary | 4197 → 3230 | 3010 → 1733 | 9898 → 8299 | 327 → 337 | 14180 → 11971 | 1112 → 1008 |
| 320 | Preview | 12986 → 2110 | 2736 → 1170 | 9140 → 8370 | 242 → 254 | 13754 → 10802 | 9500 → 600 |
| 360 | Primary | 3368 → 2169 | 2055 → 1314 | 8769 → 6959 | 237 → 262 | 12284 → 9621 | 832 → 944 |
| 360 | Preview | 13269 → 2061 | 1505 → 1193 | 11047 → 7893 | 254 → 253 | 14108 → 10823 | 11344 → 521 |
| 412 | Primary | 3076 → 1903 | 1744 → 1274 | 7888 → 7057 | 284 → 165 | 11228 → 9190 | 980 → 614 |
| 412 | Preview | 9584 → 1922 | 1142 → 1211 | 7675 → 8675 | 236 → 202 | 10193 → 11630 | 7942 → 535 |

All twelve complete runs rendered 32 initial visible result rows. The largest preview task overlapped the entire synchronous index phase, 7.9–11.3 seconds. P188 changes the preview builder to release consumed rows and cooperatively yield between batches bounded by 512 rows and the same 12 ms budget as the primary. Partial dictionary is not exposed. Median preview verified input observation 12,986 → 2,061 ms (~84% shorter). Median longest preview task 9,500 → 535 ms (~94% shorter), but pauses >100 ms remain (8, 8, 10 per completed preview run). Primary timings varied substantially despite unchanged product source; first result speed is noisy and the 412 preview result was slower (10,193 → 11,630 ms). Sorting costs 165–337 ms; index construction remains the dominant phase. The two-second result target is not met; neither a responsive input nor a proxy test constitutes physical Galaxy A16 acceptance.

[Before raw trace](startup-phases-p188-before.json) · [After raw trace](startup-phases-p188-after.json)
