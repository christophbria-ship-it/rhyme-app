# Final phone and songwriter acceptance (28 outstanding human-dependent requirements)

This plan is a companion to the existing 509-box master list; it adds no new
requirements and does not mark anything passed. Use the exact revision named
for the final phone candidate, not a stale cached build. The owner-private
preview remains distinct from the public site. Cloud Chromium evidence does
not substitute for an actual Galaxy A16, a heard recording, or a writer's
judgment.

## Short first session (not the whole acceptance suite)

On the fixed, explicitly named preview version, search **forget**, save
**regret** if offered, open Lyrics Pad, write a two-line synthetic scratch draft,
switch away and back, and try Copy for Suno without sending anything. Report
only "smooth", "bug: [what happened]", or "preference: [what would feel better]".
The developer records evidence and fixes defects; do not treat that short
session as passing all 16 handset or 12 writer requirements. The optional APK
widget is separate. The installed web-app long-press shortcuts are optional
where Chrome/One UI supports them; do not disable phone security to install
the optional APK.

For the separate latency session on builds containing P413, use **Offline data
& diagnostics → Start timing capture**, close the panel and perform the agreed
searches normally. Reopen the panel, **Stop timing capture → Show local report
→ Copy local report**, then paste the local report if comfortable. It contains
aggregate times, build, viewport and sanitized errors, not query words or lyrics.
The capture ignores restored/superseded or hidden frame samples; it is local to
this tab and reset on starting a new capture. Startup DOM/dictionary timings
and the two-animation-frame opportunity are browser measurements, not direct
hardware display, network accuracy or battery measurements. No data is
uploaded by the report or copy action. Do not use screenshots containing
unrelated notifications or private lyrics.

## A. Sixteen handset-dependent boxes, grouped into nine practical sessions

| Session | Checklist IDs | On the real Galaxy A16 | Evidence / acceptance |
| --- | --- | --- | --- |
| 1. Install and open | 10.14, 10.15 | Open the authorized final preview in Chrome; use the browser's offered Install/Add to Home screen entry, then start using its actual installed icon. | Correct title, icon, launch URL and standalone behavior, or record exactly what Chrome offers. The separate optional native widget is not the PWA-install proof. |
| 2. One-handed search | 7.3, 7.15 | With the normal hand/grip, search “forget”, change the sound-strength control, tap a result, copy it, save it and open saved words. Repeat “night” and “hope”. | Every intended first tap works; no unreachable, hidden, tiny or inadvertently activated controls. Record task duration and any second taps. |
| 3. Real keyboard | 7.17 | Start a new rhyme query, use real keyboard suggestions, open Line helper, then type and edit in Lyrics pad with the Samsung/Gboard keyboard present. | No covered active field, blocked submit, lost focus, unexpected text or required hiding of the keyboard just to proceed. |
| 4. App switching | 7.36, 17.49 | With synthetic content, switch externally from (a) Rhymes, (b) Line helper, (c) an unsubmitted draft search and (d) the Lyrics pad; resume each. Edit a draft ending and return to its personal match list. | Verify all four required states explicitly: submitted search, filters, deep scroll position and expanded results. Draft text/tab also survive; personal matches reflect the new text, not a stale request. Selected pronunciation speech also evaluated in session 5. |
| 5. Heard voice and accessibility | 6.3, 17.56, 17.96 | Select installed voices, compare selectable readings of “read” or “bow”, hear online and offline playback, use native selection and screen-reader feedback; retry an optional definition after a real connectivity interruption. | Record voices offered, whether expected different readings are actually audible, and whether a native screen reader announces pending/error/retry clearly without trapping focus. If required voice/screen-reader support is unavailable, record limitation rather than pass. |
| 6. Real visual preference | 8.1, 8.23 | Use light/dark themes at normal system font/brightness; browse a long list for a normal writing session (at least 10 minutes). | Owner judge readability, fatigue, contrast, spacing and preference; record exact trouble spots and any personal preference. No screenshot-only pass. |
| 7. Battery | 10.6 | Compare matched 20-minute ordinary sessions on the exact candidate and previous build under the same brightness, charge state, network and similar background load. Use Android Battery settings if they provide relevant measures. | Record starting/ending percentages, duration, thermal/warmth observation, and Android app usage if available. Repeat; distinguish rough percentage sampling from reliable consumption measurement. If matched conditions cannot be obtained, keep the requirement open. No deliberate overheating. |
| 8. Real recovery | 17.94 | Save only a synthetic test draft, verify it persists, then switch away during ordinary use; reopen after native suspension/eviction or normal restart. During a separate slow-but-working connection, observe optional resource retrieval and recovery. | Record observed native conditions, duration, actual connection and exact persisted state. Do not force-stop with unsaved work, induce dangerous load, or deliberately destroy browser data. If actual OS eviction cannot be observed, keep it open. Record genuine transfer versus complete disconnection separately. |
| 9. Whole-device acceptance | 16.13, 16.14 | Repeat normal songwriting from a blank test draft through Rhymes, Line helper, word bank and Suno-format copy; exercise offline reopen and report every unexpected behavior. | Exact build, all subtests and owner feedback captured; reproduce and fix defects, then re-test the same failed steps on the newer exact candidate. Owner sign-off is not inferred. |

Session 5 includes the selected-reading portion of 17.49 and the native spoken
feedback portion of 17.96; automated integrity and sequential-transfer tests
already supply separate evidence but do not waive these human steps. Keep
failed and unavailable items separate; real native latency and scroll gates
7.5/7.19/10.3/10.4/10.5 remain technical and also require final representative
hardware evidence. No browser stopwatch establishes display-level sub-100ms
response. Use device-supported instrumentation where possible, record exactly
what was measured and keep the threshold unmodified.

## B. Twelve writer/listening judgments, grouped by task

| Task | Checklist IDs | Evidence |
| --- | --- | --- |
| Independent writing task and comparison | 0.5, 0.6 | Same prompts, same device, recorded times to first *useful* word, task success and preference against ordinary workflow and existing relevant competitors. Alternate order; avoid assuming a feature count proves a competitive advantage. |
| Actual performed vowels and cadence | 1.3, 1.4, 17.5, 17.23, 17.35 | A writer records or uses owner-authorized original spoken/sung/rapped examples, annotates audible vowels/stress/cadence before seeing the engine ranking, then judges agreement and useful alternatives; distinguish actual pronunciation from orthographic expectations. |
| Slider intelligibility | 4.20 | With unfamiliar examples, choose which pair sounds closer at multiple slider positions; report any perceived abrupt or misleading transition. |
| Authored AI alternatives | 5.16, 5.17, 5.19 | Use a synthetic original verse or a private draft only when the owner explicitly chooses cloud AI. Compare original intended meaning, emotion and individual voice to alternatives; record failures, keep original untouched, decide whether suggestions are worth inserting. A mocked response or preserved tokens do not establish artistic quality. Do not generate paid material automatically. |
| Reading selection | 17.52 | Compare “does” (verb/noun), “row” (argument/line), and other deliberately ambiguous readings in a real writing task. Record what reading the writer intended, what was selected, and how useful both sets of matches were. |

## Evidence to collect

Record the displayed version/revision, date/time (local and offset), A16
Android/Chrome versions if available, installed vs browser route, network
conditions, task IDs, pass/fail/not-tested, specific observed result and
reproduction steps. Use synthetic drafts and redacted screenshots; no private
lyrics, credentials, unrelated app usage or screenshots of personal
notifications are required. Never equate a preference with a software defect
without recording what the user wants changed. A single owner's result does
not establish broad representative songwriter or competitive claims; remaining
independent evidence should be listed explicitly.

The remaining 21 final deliver/report/aggregate requirements and the one
production authorization are separate. Do not change main or the public build
until the user expressly authorizes that release.
