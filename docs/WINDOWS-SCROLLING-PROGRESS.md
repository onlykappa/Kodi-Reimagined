# Windows scrolling investigation · 2026-12-17

Status: partial repairs applied to Kodi Test Build; consistent 60 fps is NOT achieved or accepted.

Source: feature/windows-scrolling, base 3ecd4f26. Changes are uncommitted. No push, merge or release.

Changes retained:
- Windows show page: keep the episode provider container visible while guarding stale rows inside its layouts. The old whole-container title guard could prevent the replacement list loading. Real run: list 60 now fills on the seasons page without show_watch redirecting to a separate season page. A warm repeat showed the episode in the first post-click capture (~2 s). Final run: cached episodes served at tap +1.9 s, watcher confirmed list 60 filled by its next 10 s sample. This is not a claim of instant cold opens for all shows.
- Cache refresh: stale hits queue refresh instead of recursively launching the same provider while the foreground listing finishes. Service consumes one pending refresh after 10 seconds idle on Home. Host regression checks cover the foreground queue and idle gate. Large-show retest remains open: Doraemon stalled after its four cached seasons were served in 40 ms before this change; this cause is still a hypothesis pending the same-case retest.
- Home/Movies/TV: independent scrollbars (9900/9901/9902) prevent hidden hubs sharing the visible hub's range. All three dragged successfully on the real build. Wheel remains focus-based; blanket wheel acceptance is open.
- Focus warming: unchanged focus is warmed once instead of repeatedly reopening the TTL marker every dwell interval.
- Project checker: normalize reported paths to POSIX separators so Windows does not bypass the existing reviewed-file exclusions. Eight existing HTML allowlist failures remain; do not weaken the checks merely to commit.

Measured evidence (short PresentMon drag samples, not sustained benchmark):
- Movies drag, 14:42:20.841 input: seven subsequent presents, median 45.23 ms, max 109.85 ms. GPU busy roughly 3–4 ms; application frame interval/CPU-side time is the dominant delay. This does not isolate the exact CPU function or prove CPU execution rather than waiting between presents.
- TV drag, 14:42:38.904 input: fourteen subsequent presents, median 16.64 ms, max 87.67 ms.
- Earlier episode drag: median ~16.9 ms. Idle-to-first-present gaps are excluded from these small sample summaries; old whole-window FPS is misleading because Kodi stops presenting when static.
- Raw captures and XML/code backups: C:/Users/Balla/Documents/Codex/2026-12-17/h/work (active-scroll.csv, pages-after.csv, bars-fixed.csv). PresentMon's date-time hours differ from the host clock; correlate minute/second and recorded input marks. Do not treat these captures as a statistically adequate 60 fps acceptance test.

Validation: 255 focused tests pass (test_windows_ui, test_windows_showwatch, test_windows_showwarm, test_windows_showcache_direct); check_ui_guidance passes; git diff --check passes. check_project remains blocked by eight pre-existing HTML file-type exclusions. No commit until the project gate is reconciled. Tests are host evidence, not iPhone acceptance.

Still open: sustained active-scroll profiling across all pages; Movies ~100 ms frames; cold and large show opening; short-season blank scrolling space (3000px fixed list); clipped row pointer hit-testing; wheel behavior; Search, Downloads, league/game and live-game acceptance. A runtime list-height prototype was removed after its live retest was unreliable; it is not shipped in the source changes.

Environment recovery: owner's deleted Kodi-Ios-pc was recovered from Recycle Bin with authorization; it holds the common Git metadata for the linked branches. A stale Elementum daemon from the earlier leagues scratch test held port 18220 and caused repeated failed launches in the open Kodi; that stale process was stopped. Kodi Test Build is open again. Runtime backups are in work. Test overlay code hashes were updated for changed files, with verification retained; the remaining package integrity failure was traced to 15 earlier sports overlay files, outside this pass. Those prior files were not restamped or altered here.

Next: reconcile the test overlay receipt, rerun the exact large-show case with refresh deferred, capture continuous warm Movies scrolling with CPU stacks (not only PresentMon), then resolve CPU-side rendering/texture stalls before claiming 60 fps. Preserve live sports tests as deferred.
