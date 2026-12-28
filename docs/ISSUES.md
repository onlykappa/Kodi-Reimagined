# Issues

*Reset on 2026-12-21, when Version 1 shipped. Only open issues are listed here. Every older entry, fixed or not, is kept unchanged in the archive: [part 1](archive/ISSUES-HISTORY-1.md), [part 2](archive/ISSUES-HISTORY-2.md), [Windows branch entries](archive/ISSUES-HISTORY-WINDOWS.md).*

Add new issues at the bottom: what happened, the build, how to reproduce it, the cause once known, the fix and how it was retested. Move an issue to **Fixed since Version 1** once it's fixed and checked on a device. Don't delete it.

Entries written on the Windows line for Versions 1.1 to 1.3 are in [ISSUES-HISTORY-1.3](archive/ISSUES-HISTORY-1.3.md).

## Open

### Provider health conflated coverage, availability and parsing (2026-12-28)

Original checks treated exhausted historical test titles as broken sites. Tokyo
RSS hashes in escaped descriptions were missed; kick4ss.com was an expired
domain; TorrentDownload RSS had an appended script. Raw reader proof, separate
self lookup, honest-empty detection and bounded coverage checks address these
causes. Captured reader regression tests fail four assertions on original
512c7bfc and pass on the new code. Refusals remain refusals; unreachable endpoints
and unverified parsers are not claimed fixed. Native acceptance remains pending.

During validation, importing old suites together contaminated global gate fakes;
the offline runner now isolates suites in separate interpreters with sockets
blocked. Python 3.8 HTTPError empty-header behavior required a defensive retry
lookup. UIndex import-order testing exposed a circular import, fixed by deferring
parser helper imports. Browse mocks found missing category menu labels; corrected.
Windows text rewrites introduced mojibake in modified lines; restored UTF-8 and
retested existing wording. A worker budget initially rechecked thread-local
debrid state instead of its owned Session; it now uses that Session's permission,
and the VPN/debrid regression suite passes. Finally, verdict detail text hid a
server-requested wait; waiting instructions now take precedence, with regression
coverage. None of these intermediate failures is treated as successful evidence.

The full project scanner retains the existing baseline findings; compare the
sanitized baseline and current reports rather than claiming a clean whole repo.

### Provider-pack build follow-up: retired add-on packaging helpers

Private run 52211064810 failed before packaging because `addon_own_paths.run`
still unconditionally patched the removed Prism add-on. `addon_signins.run` had
the same stale assumption. Both helpers now skip only absent retired add-ons,
while retaining validation for present copies and kept add-ons. Regression
checks pass: path helpers 5, sign-in helpers 21, Windows payload 12. The run's
evidence upload also hit account artifact quota; this is a separate failure.
The owner delegated further storage cleanup to Claude. Hold the next build
until that cleanup is complete; storage accounting may lag.

Follow-up, 2026-12-28: the owner requested another manual Windows package run
and authorized a release in this private repository only, without a merge.
The lock still shipped `context.prism` and `context.otaku`; both are now omitted
with their retired source add-ons. The base-plan acquisition uses the same
exclusion list. Upgrade cleanup names both bundled context folders and retains
the existing user-profile/dependency protection. Other add-ons remain packed.
The obsolete Windows exclusion test now reflects the native-provider pack.
The package workflow runs exclusion, own-path and sign-in regressions; a new
missing-YouTube test confirms that kept add-on validation remains mandatory.
Host validation: 54 native-provider/installer/payload/updater tests, 29
exclusion/path/sign-in tests, and 9 package tests pass. Native packaging and
artifact upload must still pass before publishing the private installer.
No desktop Google client variable or secret is configured in this private repo;
the current build cannot offer desktop Google Drive sign-in. Values were not
read or recorded. The repo lists zero Actions artifacts after the earlier
cleanup, but account quota accounting can lag independently of code correctness.

Run 52224525177, commit `953b247`, passed the native Windows package probe:
startup, eight page opens without Python errors, installer checks and retained
profile on uninstall. Its evidence upload then failed with artifact storage
quota, skipping installer/portable uploads. No code failure is claimed from
that upload failure (the probe records Kodi's process exit as 1).
The owner has authorized a private release. A new manual-only `private_release`
input publishes directly to release assets in `onlykappa/kodi-reimagined-builds`
after the probe passes. The publisher checks repository privacy, commit,
installer size/digest and uploaded draft assets before publishing a prerelease.
Five host tests cover wrong/public repositories, failed probes, changed bytes,
existing tags, missing uploads and the successful draft-to-published sequence. The ordinary
artifact-only path remains the default. Private release delivery needs its
next live workflow run; it does not wait for Actions quota accounting.

### Provider integration checks on final 1.4 (local fixes; device acceptance pending)

At base `b3ce542`, Sources control 9620 had no detail-page handler, and the main
search checked cancellation after its wait loop without forwarding it to queued
workers. The integration handles the Sources action and checks cancellation both
before dispatch and before subsequent requests. Increasing provider concurrency
also exposed late workers using a closed torrent-gate session: `close()` stopped
the watcher, but `ok()` did not refuse new requests. Closed sessions now refuse
before any VPN refresh or network call. A regression asserts zero late requests;
the complete 35-test gate suite passes after this fix.

Intermediate checks found a registry-row formatting error after removing its
old add-on route, stale 22/11 count assertions, historical updater fixtures that
assumed retired production feeds, and an anime cache-proof fixture missing its
explicit expected identity. These are corrected and retested. The native suite
passes ten tests, updater suite 22 and provider-board suite 27. Historical
compatibility helpers are tested with explicit stand-ins, without reactivating
retired Windows add-ons. Actual app/upgrade acceptance is pending.

`test_provider_addons.py` has three Windows errors that reproduce using the exact
baseline production module; they are retained separately from new failures.
Project-scan findings also remain baseline work. The owner's subsequent Home
focus and automatic-check patch has now been applied without code changes, and
its tests pass. A standalone pack-runner regression caused by checking an already
closed gate is corrected: gate-loss state is captured before closure. The
15-test pack suite passes after retest. A private test build is authorized;
native provider playback and upgrade acceptance remain pending.

### Windows

| ID | Issue | Next step |
| --- | --- | --- |
| WIN-156 | Escape on a title page opened from Search goes to Home instead of back to Search. | Fix the Back path from Search. |
| WIN-157 | Slow first screens: start about 45 s, first search about 15 s, cast about 10 s, Library Movies about 8 s. | Speed pass. |
| WIN-158 | The very first start after a fresh install sometimes closes (about 2 of 11 first starts, `_ssl`). Opening it again works. | An untested start-up stagger exists. Test it, then commit. |
| WIN-159 | P2P: first picture can take over a minute. A full buffer should count as a pending handoff, and stopping after an Elementum `socket.timeout` is not safe yet. | Fix the handoff and the stop path, then a VPN-bound live run. |
| WIN-160 | If an older build is still running in the background (window gone), a new version hands over to it and quits. | Close the old instance, or take over from it, when a newer version starts. |
| WIN-161 | The power menu's Restart doesn't reopen Kodi. The Windows key acts as Back (on Home it opens "Exit Kodi"). | Fix both. |
| WIN-162 | Library > Movies header reads "Kodi iOS Watch Options", and a running download is missing from that list. | Fix the header and the list. |
| WIN-163 | Settings search results spill past the panel. | Clip the results to the panel. |
| WIN-164 | Trackpad scrolling is jumpy: the wheel is mapped to Up/Down, so every trackpad event moves a whole row. | Choose a fix and test on a real trackpad. |
| WIN-165 | Windows Firewall asks again in every new build folder. | A one-time firewall rule needs an administrator prompt and the owner's yes. |
| WIN-166 | On a 3:2 screen, the keyboard and the Audio and Subtitle sheets are not yet confirmed to sit correctly in a fresh install. | Check on Version 1. |
| WIN-167 | The Live page doesn't match the approved round-4 mockup yet. | Build round 4. |
| WIN-168 | AirPlay (experimental): not yet tested with a movie downloaded to the PC, or with several streams in a row. | Test both. |

### iPhone

| ID | Issue | Next step |
| --- | --- | --- |
| IOS-1 | AirPlay: an HEVC 10-bit HDR film fails (the phone player reports -19601). The failure card now shows. | Make an H.264 SDR copy for HDR films and offer "Find another version" on failure. |
| IOS-2 | Stream opening and Continue: the fix is merged but not retested on a phone. | Run the 5-step phone check; measure first and second opens. |
| IOS-3 | Continue: remembered links don't use the speed-fit choice, and the proxy URL is saved instead of the source URL after cache playback. | Fix both. |
| IOS-4 | Own downloads to Drive: not retested on a phone. | Test movie, episode, season, cancel and restart. |

### Both

| ID | Issue | Next step |
| --- | --- | --- |
| BOTH-1 | AllDebrid refuses VPN addresses until the VPN is allowed in the AllDebrid account. | Explained in the app. Nothing to fix in the app. |
| BOTH-2 | A show with one huge TMDb season (for example C.I.D., 1,547 episodes) finds no sources by episode code. | Also search by plain episode number. |
| BOTH-3 | Host tests: 68 known failing files, including `test_windows_airplay` (3 tests), `test_own_cache_route` and `test_own_sources` (timing). `check_project` reports 54 known issues. | Clean up: iPhone tests, then Windows, then shared files. |
| BOTH-4 | `main` doesn't have the Version 1 code yet: Windows is on `feature/windows-feel`, iPhone on `claude/airplay-sports-1219`. | iPhone review of shared files, then merge both, with the owner's yes. |

## Fixed since Version 1

*None yet.*
