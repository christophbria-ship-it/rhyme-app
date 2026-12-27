# P189 — embedded index startup and single-vowel contention

Parent P188. Chromium 158, three fresh paired primary static contexts (320/360/412 CSS pixels) with 4× CPU slowdown, loopback/no network throttling. The isolated lazy comparison removes embedded buckets from startup and constructs equivalent buckets on first access. Production source is unmodified. The first direct “pin” PinPen embedded search is timed before the UI queries, with forced-GC JS heaps before and after. The UI independently submits “see” and “go” via the actual search form, measures status and a two-frame render proxy, and records the first visible page. A controlled competing worker runs an 18 ms busy loop every 36 ms for half the UI probes; this is a synthetic contention test, not calibrated device load. Alternating order at 360 reduces order bias, not all host variation.

| Width | Eager ready ms | Lazy ready ms | Eager before heap bytes | Lazy before heap bytes | Eager first lookup ms | Lazy first lookup ms |
|---:|---:|---:|---:|---:|---:|---:|
| 320 | 10734 | 8425 | 86619772 | 84670416 | 327.8 | 1347.1 |
| 360 | 9087 | 8718 | 86619732 | 84670160 | 400.5 | 1827.7 |
| 412 | 8908 | 8542 | 86621480 | 84670668 | 362.8 | 1556.5 |

Eager median initial retained heap is 86,619,772 bytes, lazy 84,670,416 (+1.95 MB). After the first lookup, medians 86,643,412 versus 86,633,528 differ by about 10 KB. Eager first embedded median 362.8 ms vs 1,556.5 ms lazy, about 4.3× faster. The isolated lazy startup was shorter in all three paired observations, but adds a long first-use stall; retain the eager index for interactive use. Startup measurements vary and this is not physical hardware evidence. All six first searches returned the same 5,310 rows, identical ordered digest.

| Variant | Worker | See median / max ms | Go median / max ms |
|---|---|---:|---:|
| Eager | None | 1216 / 1424.2 | 728.1 / 896 |
| Eager | Competing | 1525.1 / 2015.7 | 1007.7 / 1099.9 |
| Lazy | None | 1199.9 / 1546.8 | 679.7 / 847.5 |
| Lazy | Competing | 1238.8 / 1477.3 | 778.7 / 856.3 |

36 UI probes all completed: see 15,671 results, go 7,449 results; 32 visible initial rows, no horizontal overflow. All paired exact ordered visible rows and status text matched. The eager two-frame overhead median was approximately 19–26 ms after completion, meaning most delay is before the first result page is painted. The broad single-vowel matching/ranking path still needs optimization, and the 100 ms target isn't achieved. No claim of native A16 latency.

[Raw complete results](embedded-startup-p189.json)

The initial expanded-list touch fixture attempted to tap the moving “Show more” sentinel and was intercepted by the auto-appended rows. The corrected fixture approaches the sentinel and verifies the automatic append, retained prefix order, no duplicates and no horizontal overflow, matching the actual scrolling behavior.
