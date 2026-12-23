# Dot takeover queue — December 23, 2026

Starting point P106: 290/509 checked, 219 open. Preserve all existing IDs and evidence. One requirement at a time: reproduce, implement or verify, run focused tests three times and relevant regressions, record evidence and commit. If a requirement depends on physical device testing, external access or a subjective panel, record the blocker, leave it open and move to an independent requirement. No main edits, public deployment, paid services, duplicate runs or schedules. The order below is an effort estimate, not a promise that a box is easy.

Prerequisite: investigate P106 hosted failure in `test_offline_cache_loss_reconnect` (500 passed, 1 failed). Do not count a regression repair as a new box. Keep broader OS-eviction gates open.

| Queue number | Master ID | Scope |
|---:|---|---|
| 1 | 0.1 | ✅ P108 — verified app name across development surfaces |
| 2 | 6.15 | ✅ P109 — verified word details in one tap |
| 3 | 6.19 | Prevent thematic leakage across rhyme-only filters |
| 4 | 17.74 | Straight quotes and additional spoken connectors |
| 5 | 7.14 | No intrusive pop-ups |
| 6 | 8.3 | Readable brown typography |
| 7 | 8.6 | Contrast across interface states |
| 8 | 7.11 | No horizontal scroll at zoomed sizes |
| 9 | 7.17 | Keyboard obstruction |
| 10 | 7.23 | Back and Forward navigation |
| 11 | 17.49 | Personal results refresh after lyric changes |
| 12 | 17.46 | Repeated chorus identity through cut/paste |

After this queue, rank the remaining unchecked items from `directive-checklist.md` using independently verifiable vocabulary, pronunciation, spelling, editing, relatedness and accessibility test gaps first, then performance, coverage and broad release gates. Preserve all blocked items; the physical Galaxy A16 acceptance stays last. Never check off a requirement merely because a similar feature exists.
