# P187 — cold startup, eager echo index, and accent switches

Parent P186. Primary static format only (the isolated phone preview does not expose the independent Vowel echoes focus). Chromium 158, fresh loopback context per trial, 4× CPU slowdown at 320, 360, 412 CSS pixels, no network throttling. `tools/audit_echo_startup.py` creates a temporary copy with eager echo indexing replaced by an equivalent lazy first access. It does not edit the production source or deploy. Trial order alternates at 360 pixels. Input time measures a verified real Playwright fill of the search field; readiness observes the actual dictionary promise, result time observes the first matching status, frame time proxies first painted results by two animation frames. Heap is retained JS heap after forced GC, not total process RAM. The first two setup attempts had an observer timeout; no timing from those incomplete attempts is included.

| Width | Version | Input ms | Dictionary ready ms | First result frame ms | Before echoes bytes | After probes bytes | First echo ms |
|---:|---|---:|---:|---:|---:|---:|---:|
| 320 | eager | 2953 | 11990 | 12710 | 86655280 | 86863592 | 61.2 |
| 320 | lazy | 2025 | 9092 | 9847 | 86011920 | 86891448 | 761.4 |
| 360 | eager | 1875 | 9562 | 10092 | 86655388 | 86862396 | 67.0 |
| 360 | lazy | 1792 | 8892 | 9533 | 86011228 | 86892544 | 644.4 |
| 412 | eager | 1837 | 7222 | 7718 | 86655496 | 87087600 | 60.5 |
| 412 | lazy | 2269 | 12880 | 13660 | 85958284 | 86850432 | 1309.9 |

Three paired 13-query sequences (39 comparisons) had identical result counts and ordered row digests. Every query had nonempty results; each variant returned 525 initial rows for warmongering. The eager median initial retained heap was 86,655,388 bytes versus 86,011,228 lazy (0.64 MB added). After the probes, median eager and lazy differed by approximately 28 KB. Eager first-echo median 61.2 ms versus 761.4 ms on the lazy experiment: a much smaller first-use stall in return for the modest up-front heap. Keep the current eager design. Input was usable well before results in every trial (median eager 1,875 vs 10,092 ms to first results frame). Dictionary and first-result timings are variable, so this comparison cannot establish a reliable startup improvement. The two-second result/startup target is not met across these proxy observations. The PinPen switch timing retained adverse cases: eager warmongering switch 39.3–74.5 ms, ending word query 90.2–135.6 ms, first ending phrase query 33–74.8 ms, repeated phrase 6.9–10.7 ms; lazy corresponding ranges 48.2–186.7, 112.8–262.1, 26.3–37.5, 4.8–6.5 ms. These are analyzer/search times without rendering, not physical A16 measurements. Further cold-load phase isolation and physical device verification remain open.

[Full raw measurements](echo-startup-p187.json)
