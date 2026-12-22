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

- **17.73.** The dense two-letter spelling-bucket prototype passed the exhaustive suffix-winner regression and three other focused checks once. Finish the before/after profile at 320, 360 and 412 CSS pixels with 18 varied typed endings, compare complete results and retained heap, and repeat the focused checks on the selected implementation. Keep 10.4 open until the two-second gate passes.
- **17.106.** P69 and P87 establish five of the original 43 closed spellings. Review “offline” next. The bundled “off-line” transport sense must stay separate from the computing sense. Verify the documented closed spelling, exact bundled reading and part-of-speech eligibility in both engines.
- **7.23 and 17.77.** The back/forward audit identified that a submitted phrase is placed in the static app’s `?w=` parameter. A hard reload can send that URL back to the host. The regression reproduces that behavior with service workers disabled. In development, test a device-local history entry for submitted multiword searches. Preserve existing links and repeat navigation through both static build formats before considering the fix verified.
- **17.6.** P89 added phase data with the existing 200 ms cold p99 gate. The original 2026 run lacked equivalent request and scheduling data. Record scheduler or context-switch evidence during the same fixed workload before attributing its historic variance.
- **2.1.** The current source notices provide packaged credits. Git history and the one-off build scripts do not supply the exact original wordfreq, g2p_en and Wiktionary extraction revisions. Recover the original inputs or rebuild from pinned sources before treating vocabulary rights and expansion as audited.
- **17.56.** Simulated local voice selection is covered. The Linux test environment has no installed English speech service. Actual pronunciation, native voice selection and screen-reader behavior require a supported browser and voice provider.

Worktrees named `rhyme-scroll-recovery`, `rhyme-spelling-suffix` and `rhyme-private-search` hold the optional local experiments if the workspace is available. The development history and acceptance evidence above are sufficient to resume even if scratch worktrees are removed.
