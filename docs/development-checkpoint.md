# Songwriter acceptance checkpoint

December 23, 2026. Development branch `development/songwriter-acceptance-20261214`. The [master checklist](directive-checklist.md) contains 509 requirements. At P110, 293 are checked and 216 remain. Main was read at `337dbdcb60e9bf35647c104a1053b53c0a4304b2`. No deployment.

## Next action

Dot takeover queue items 1–3 verified. P107 hosted test run 51351860608 passed; P108 run 51352960850 has one failure in the existing 320px touch-size regression. Investigate the failure without reducing the 48px acceptance gate. User requested prioritizing completion of intelligent sound matching, competitor research and dictionary/thesaurus (see [priority queue](dot-priority-queue.md)). Next work: 3.12 singing pronunciation, 3.13 rapped pronunciation; then 11.10, 11.12, 11.13; 6.3 remains device-dependent where a real voice is unavailable. The P56 sample identity remains unresolved for 17.80.

## Independent work

- **17.73.** P92 verified the fixed two-letter spelling buckets in three focused runs and profiled 18 varied typed endings at 320, 360 and 412 CSS pixels. Confirm the mixed typing tail on slower hardware and keep 10.4 open until the two-second gate passes.
- **17.106.** P69, P87, P94 and P100 establish seven of the original 43 closed spellings. “Nonnegotiable” retains the bundled financial sense and adds the sourced no-discussion sense. P101 ran the expanded browser fixture at all three widths. Continue the remaining candidates without transferring unrelated senses.
- **7.23 and 17.77.** P93 and P95 verified that submitted multiword searches stay off navigation URLs in both development formats. The next navigation comparison should exercise mixed word, phrase, personal-line, theme, and pad state changes across Back, Forward and browser restart. The contextual spelling work remains independent.
- **17.6.** P89 added phase data with the existing 200 ms cold p99 gate. The original 2026 run lacked equivalent request and scheduling data. Record scheduler or context-switch evidence during the same fixed workload before attributing its historic variance.
- **2.1.** The current source notices provide packaged credits. Git history and the one-off build scripts do not supply the exact original wordfreq, g2p_en and Wiktionary extraction revisions. Recover the original inputs or rebuild from pinned sources before treating vocabulary rights and expansion as audited.
- **17.56.** Simulated local voice selection is covered. The Linux test environment has no installed English speech service. Actual pronunciation, native voice selection and screen-reader behavior require a supported browser and voice provider.
