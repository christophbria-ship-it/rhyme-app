# Songwriter acceptance checkpoint

December 22, 2026. Development branch `development/songwriter-acceptance-20261214`. The [master checklist](directive-checklist.md) still contains 509 requirements. At P91, 281 are checked and 228 remain. The production branch was verified at `337dbdcb60e9bf35647c104a1053b53c0a4304b2`. This work used detached local builds and development commits only.

## Next action

Reproduce the two hosted scroll failures against the development tree, beginning with the two named regressions in [tests/test_static.py](../tests/test_static.py).

```sh
python build_index.py
python -m pytest -q tests/test_static.py -k 'full_results_can_reach_every_rank_offline or offline_return_after_browser_restart_restores_saved_search'
```

In the hosted failures the saved word and expanded row had already restored. The final pixel-offset assertion timed out. Capture the saved and observed offsets before and after the first animation frame and asynchronous WordNet detail rendering. Pause the restored definition request in a local regression to isolate its effect on layout. Verify both exact-position assertions after the correction, run the related Back and tab-restoration tests three times, and verify the corrected development workflow before rechecking 7.33 or 7.38. Keep the existing result-count and scroll tolerances. The raw workflow summaries and logs are attached to the GitHub runs. [Run 124](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51072119549) · [Run 125](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51073549040) · [Run 126](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51073690858).

## Independent work

- **17.73.** P92 verified the fixed two-letter spelling buckets in three focused runs and profiled 18 varied typed endings at 320, 360 and 412 CSS pixels. Confirm the mixed typing tail on slower hardware and keep 10.4 open until the two-second gate passes.
- **17.106.** P69, P87 and P94 establish six of the original 43 closed spellings. The closed “offline” adjective now has the computing sense. Next review “nonnegotiable” by comparing the WordNet transfer sense with the common no-discussion sense before adding a tag or definition.
- **7.23 and 17.77.** P93 and P95 verified that submitted multiword searches stay off navigation URLs in both development formats. The next navigation comparison should exercise mixed word, phrase, personal-line, theme, and pad state changes across Back, Forward and browser restart. The contextual spelling work remains independent.
- **17.6.** P89 added phase data with the existing 200 ms cold p99 gate. The original 2026 run lacked equivalent request and scheduling data. Record scheduler or context-switch evidence during the same fixed workload before attributing its historic variance.
- **2.1.** The current source notices provide packaged credits. Git history and the one-off build scripts do not supply the exact original wordfreq, g2p_en and Wiktionary extraction revisions. Recover the original inputs or rebuild from pinned sources before treating vocabulary rights and expansion as audited.
- **17.56.** Simulated local voice selection is covered. The Linux test environment has no installed English speech service. Actual pronunciation, native voice selection and screen-reader behavior require a supported browser and voice provider.

Worktrees named `rhyme-scroll-recovery`, `rhyme-spelling-suffix` and `rhyme-private-search` hold the optional local experiments if the workspace is available. The development history and acceptance evidence above are sufficient to resume even if scratch worktrees are removed.
