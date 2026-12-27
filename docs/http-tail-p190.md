# P190 — cold HTTP p99 investigation and smaller rhyme-suffix CPU path

Parent P189. Fixed existing seed-42 workload (corpus SHA-256 ba3fc17b4d15ea39637854898d70739cce0effea452e20636d82eac6224a0f6e), 2,000 cold HTTP requests at 16 concurrent clients on the shared nine-CPU execution environment. Opt-in benchmark-only thread context-switch counts in a separate header, alongside the existing engine wall and CPU Server-Timing header. Default production server behavior has no new context-switch header. The 200 ms p99 gate is unchanged.

Three paired parent observations compared 4 versus 8 server processes. The four-worker candidate then ran the same corpus three times after eliminating redundant stress stripping of the query and stopping candidate suffix comparisons immediately at a mismatch. An independent cProfile run on 16 tail words (ten iterations) found matched_syllables 1.213 s of 4.345 s total instrumented execution. Entire 2,000 direct response digests compare equal, including ranking and quantities. Local direct p99 fell 18.1269 to 15.9475 ms; worst standalone query still exceeded 1 second. These observations are host-relative, not a claim of consistent improvement.

| Version | Trial | Workers | HTTP p99 ms | Engine wall p99 | Thread CPU p99 | Top-20 median voluntary / involuntary switches | Throughput req/s | Gate |
|---|---:|---:|---:|---:|---:|---|---:|---|
| Parent | 1 | 4 | 238.463 | 187.07 | 57.10 | 56.5 / 14 | 359 | FAIL |
| Parent | 1 | 8 | 179.842 | 142.37 | 62.64 | 32.5 / 17 | 459 | pass |
| Parent | 2 | 8 | 399.035 | 355.04 | 149.65 | 74 / 43.5 | 294 | FAIL |
| Parent | 2 | 4 | 165.875 | 122.56 | 41.67 | 30.5 / 7 | 457 | pass |
| Parent | 3 | 4 | 150.438 | 110.70 | 36.66 | 31.5 / 9.5 | 473 | pass |
| Parent | 3 | 8 | 173.349 | 145.58 | 54.49 | 31.5 / 12.5 | 534 | pass |
| Candidate | 1 | 4 | 203.213 | 167.52 | 54.07 | 47.5 / 14 | 414 | FAIL |
| Candidate | 2 | 4 | 110.844 | 67.26 | 28.33 | 21.5 / 6.5 | 542 | pass |
| Candidate | 3 | 4 | 120.102 | 71.18 | 30.72 | 26.5 / 5 | 509 | pass |

Current slowest requests show significant non-executing thread time and many context switches. In the eight-worker failing trial, a slow “de” request took 1,173 ms, wall engine 1,154.33 ms, thread CPU 369.50 ms, 155 voluntary and 60 involuntary switches. That establishes scheduling/wait contribution, not which portion is the interpreter lock versus OS scheduling or other waits. The old 4935592 run lacks these telemetry fields; exact historical cause remains unverified. Eight workers use about 2,310 MiB PSS versus 1,493 MiB at four in the cold-only workload and failed once badly, so retain four workers rather than indiscriminately increase parallelism.

**Full stress gates remain unmet.** The complete unmodified engine cold/warm, HTTP cold/warm and related suite (three attempts after the optimization) measured cold HTTP p99 234.78, 238.11 and 390.17 ms, all failing the unchanged 200 ms gate; engine p95 9.06/9.03/8.72, related p95 1173.40/1188.79/1889.71 ms passed their existing gates. This is not acceptance. Leave 17.6 open; pursue a dedicated runner or bounded serving-concurrency experiment with further root-cause telemetry before declaring stable under load.

[Raw-summary evidence, top-20 timings and complete full-stress logs](http-tail-p190.json). The reproduction scripts retain full per-request and engine response digests in JSON; summary records SHA-256 of each complete observation. No main change or public deployment.
