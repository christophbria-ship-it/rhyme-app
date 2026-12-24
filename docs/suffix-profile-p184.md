# P184 — suffix initialization and retained heap

Parent P183, Chromium 158.0.8127.0. Reproducible via `python tools/audit_suffix_profiles.py` after building the site, with Playwright installed. Six fresh loopback contexts per version, at 320/360/412 CSS pixels and Chromium CPU throttling 4×, no network throttling. This is a host-relative slower-device proxy, not a measured physical A16. Timings include the offline analyzer request and JSON decode. Ready time observes the dictionary promise from navigation; heap is retained JS heap after forced collection, not total browser process RAM.

The preview built every 2–6-letter suffix winner on its first unknown token; the primary build grouped eligible dictionary IDs by the final two letters at startup and resolved only a queried bucket. P184 applies the primary approach to the preview, releasing IDs once their winners are cached. Source order, eligible spelling rules and strict frequency tie resolution are unchanged.

| Format | Width | Ready before → after (ms) | Initial heap before → after (bytes) | Heap after probes before → after (bytes) | First unknown before → after (ms) | Later max before → after (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Primary | 320 | 10714 → 10226 | 86545336 → 86546464 | 87246376 → 87248732 | 13.5 → 13.1 | 75 → 83.9 |
| Preview | 320 | 9385 → 8283 | 83059460 → 83669472 | 86510080 → 84361212 | 2408.3 → 9.8 | 2.1 → 67.4 |
| Primary | 360 | 9934 → 7038 | 86549252 → 86546568 | 87250376 → 87247608 | 12.6 → 15.1 | 195.6 → 72.6 |
| Preview | 360 | 10263 → 9441 | 83058532 → 83670144 | 86508104 → 84363104 | 2193.6 → 35.2 | 2.3 → 121.1 |
| Primary | 412 | 8575 → 11537 | 86546800 → 86548116 | 87249068 → 87249132 | 9.8 → 16.4 | 75.1 → 119.3 |
| Preview | 412 | 9353 → 9865 | 83059616 → 83670264 | 86510200 → 84361644 | 2514.1 → 10.7 | 2.6 → 74.4 |

Each of six paired rows has 32 probes (192 per version), including a 9,999-character unbroken token, varied ASCII/accented endings, similar and repeated endings, and nonexistent endings. Every response was 200. All 192 pairs have identical token, known flag and suffix-winner map; no change to recognized sounds. The preview median first miss fell 2408.3 → 10.7 ms (~99.6%); median initial heap grew 0.61 MB, but after 32 probes retained heap fell 2.15 MB. Preview ready median 9385 → 9441 ms; run-to-run variation also affects the unchanged primary. This does not establish a startup speed gain or the two-second gate. The lazy bucket work moves some cost to later unusual endings (worst 121.1 ms; p95 107.5 ms at width 360), instead of one multi-second initial freeze. Full reports preserve every measurement including slower observations.

[Before raw report](suffix-profile-p184-before.json) · [After raw report](suffix-profile-p184-after.json)

The subsequent expanded cross-format regression also found a separate preview density discrepancy: “rock n roll-call / zzqxnight / light / rhythm n blues” had the same analysis lines as Python but density 0 rather than 0.143. Preview density had ignored the performed connector normalization. Its explicit selected-reading density similarly always used the first dictionary reading. Both paths now honor the performed connector and selected reading, respectively. The performance measurements above isolate the suffix change, before this small parity repair. An initial synthetic keyboard probe had an intermittent focus failure on entering the pad; the repeat comparison uses incremental editor input events with the full draft verified and persisted. Native keyboard behavior still requires handset testing.
