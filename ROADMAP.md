# Kodi Reimagined roadmap

Windows hosted repair candidate is now combined locally with catalogue work:
Sootio current-origin recovery and live file validation, bounded 4KHDHub failure
handling and earlier 111477 fallback. Server refusals remain; packaged playback
is not proven. UIndex live acceptance is deferred by the owner. Commit/private
build still needs the source-check baseline exception. See
`docs/HOSTED-WINDOWS-REPAIR-REVIEW.md`.

Automatic catalogue handoff candidate: Chrome native jobs, deduplicated saved
metadata, scanner recovery, existing Google Drive sync and in-app controls are
implemented on private `chat/provider-check`. Offline checks pass; live Chrome
currently cannot load UIndex (ERR_QUIC_PROTOCOL_ERROR). Final private build awaits
the pre-commit baseline-check exception; native mobile and live cloud acceptance
remain pending. See `docs/AUTOMATIC-CATALOGUE-HANDOFF.md`.

Provider-check work (2026-12-28): private `chat/provider-check` from `512c7bfc`;
bounded reader/search/coverage stages, targeted reader repairs, and owner-approved
UIndex public-list expansion. Private Windows build authorized; native results
and playback acceptance remain pending. See the provider-check review report.

Windows 1.4 provider-pack repair (2026-12-28): remaining companion context
add-ons excluded and upgrade cleanup covered; focused host checks pass.
Owner authorized a private-repo release after the Windows package run passes,
without merging. Native package/upload and owner acceptance remain pending;
desktop Drive sign-in is unconfigured in the private repo. See docs/PROGRESS.md.
Native run 52224525177 passed; Actions quota blocked uploads. The next run uses
the owner's explicitly requested private-release path, with verified draft
assets, while leaving ordinary package runs artifact-only by default.

*Updated 2026-12-21: **Version 1 is out** on iPhone and Windows. Day-to-day detail: [docs/PROGRESS.md](docs/PROGRESS.md), [docs/ISSUES.md](docs/ISSUES.md), [docs/DECISIONS.md](docs/DECISIONS.md). The old phase plan and dated checkpoints moved to [docs/archive/ROADMAP-HISTORY.md](docs/archive/ROADMAP-HISTORY.md).*

## Where we are: Version 1 (2026-12-21)

| | iPhone | Windows |
| --- | --- | --- |
| **Release** | [Version 1](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/build-1373) (`build-1373`), unsigned IPA | [Version 1](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-201) (`windows-201`), installer |
| **Built from** | `claude/airplay-sports-1219` (04196b34) | `feature/windows-feel` (5dd65265) |
| **Works without an account** | Live TV, Sports | Everything: Live TV, Sports, and P2P streaming and downloading |
| **Uses your own account** | Streaming and downloading: AllDebrid or TorBox | Optional: AllDebrid or TorBox for faster streams |
| **AirPlay** | Yes | Yes |
| **P2P** | In development | Yes (built-in Elementum, only over a VPN) |

The `windows-N` and `build-N` tags stay because the apps' updaters read them. Release titles say "Version 1".

## What's in Version 1

- **Easy setup.** A short checklist; skip anything you don't need. Windows works with no account at all.
- **Streaming.** Pick a title, pick a quality (or let one tap choose). Debrid on both; P2P on Windows.
- **Downloads and Library.** Save movies and seasons; Library shows what's ready, what's downloading and what's next.
- **Live Sports and Live TV.** Free on both, plus your own IPTV playlists.
- **AirPlay.** Send the player to your TV and control it from the phone or the PC.
- **P2P on Windows.** Stream and download from peers with the bundled Elementum engine. It starts only while a VPN carries the traffic and is bound to the VPN connection.
- **Made for each screen.** Portrait touch app with a native Liquid Glass tab bar on iPhone. Mouse, keyboard and touch on Windows, on 16:9, 16:10 and 3:2 screens.

## Next, in order

1. **Version 1.1: Debrid services.** One "Debrid services" entry with AllDebrid, TorBox, and new Real-Debrid and Premiumize; then a refreshed Add-ons section in Settings. `main` now carries both Version 1 apps (merged 2026-12-22), so new work branches from `main`.
2. **Known Windows issues** (below), starting with Escape from Search and the slow first screens.
3. **P2P on iPhone.**
4. **New sign-in screens** that show P2P and "no account needed" on Windows.
5. **Android** (started 2026-12-23): the iPhone portrait pages on Android, from Version 1.1. Private test apps run on the owner's phone; nothing is released. Review handoff: [docs/ANDROID-HANDOFF.md](docs/ANDROID-HANDOFF.md). Plan: [docs/ANDROID-ROADMAP.md](docs/ANDROID-ROADMAP.md).
6. **Platforms coming next:** Fire TV, Apple TV, Google TV and Miracast (in development or coming soon).

## Known issues

- **Windows:** Escape on a title page opened from Search goes to Home instead of back to Search (WIN-156).
- **Windows:** some screens are slow the first time: start about 45 s, first search about 15 s, first P2P picture can take over a minute (WIN-157).
- **Windows:** the very first start after install occasionally closes; opening it again works.
- **Windows:** the power menu's Restart does not reopen Kodi; the Windows key acts as Back.
- **Both:** AllDebrid refuses VPN addresses until the VPN is allowed in your AllDebrid account.
- **Both:** a show with one huge TMDb season (for example C.I.D.) may find no sources by episode code.

Report anything else as described in the [README](README.md#reporting-a-bug).

## Notes from Versions 1.1 to 1.3

Added on the Windows line while main rewrote this file; kept unchanged.

Windows PR102: real pinned payload and Windows background service startup now
validated in native Kodi21.3 (run48429200837), including fresh/restart and Elementum
HTTP. Remaining Windows edition acceptance: docs/WINDOWS-ROADMAP.md.


Windows scrolling 2026-12-17: partial source/test-overlay repairs; see docs/WINDOWS-SCROLLING-PROGRESS.md. Consistent 60 fps and cold/large-show opens remain IN PROGRESS.


### Private Windows 111477 candidate (2026-12-26)

Integration and host regression checks prepared against 48a9884, with 111477 allowed in hosted-first when P2P is on. Owner delegated the private-build decision after disclosure of the 60 unchanged baseline project-check findings; proceeding with those recorded. Windows acceptance remains pending. See docs/INTEGRATION-111477-WINDOWS-1.3.md.

Build 1308 follow-up: owner's episode log exposed a rejected first HTTP response and no second-candidate recovery. The owner requested a fix to test. Two sequential primary candidates and fixed-label response diagnostics are prepared on the same private feature branch; focused Windows regressions pass. See HOSTED-1308-SECOND-CANDIDATE. Next: package the private test, then owner playback acceptance. No official release or merge.


### Final Windows hosted/catalogue integration review

Private branch `chat/provider-check`, base `bc91fe8`. All thirteen owner-approved HTTP sources
are explicitly configured; ten new child rows reuse existing Hosted details/checks/switches.
Fourteen Hosted rows, 63 overall providers. Sootio domain repair, bounded file probes,
source fairness/provenance/dedup and isolated cooldowns are integrated with the prepared
Chrome/catalogue/Drive code. Parallel profile updates use short cross-process transactions.
789 offline tests pass on Python 3.8, including Stop, gates and persistent waits.
Windows package/installer/private-release/retained-addon checks pass 51 tests.
Live Pixeldrain file verified; Archive verified earlier but a later sampled file timed out.
111477 resolves to its documented relay but still timed out at twenty seconds; no playback claim.
Empty sampled responses are not proof of broken sites. Details and all thirteen outcomes:
`docs/HOSTED-WINDOWS-REPAIR-REVIEW.md`. UIndex live test is deferred by owner; real Drive sync,
new-package Kodi playback and native mobile acceptance remain untested.
Full project scan: 64 unchanged findings; changed/new files: zero findings.
Owner explicitly approved proceeding with the private test build while recording these
64 unchanged findings. This scoped exception does not suppress scan results.
Only chat/provider-check may be pushed; private Windows release only, no merge or IPA.


### Private Windows build 21: corrupt SQLite initialization handle

Run 52655111986, commit 2f9d134, failed the offline regression step before packaging.
The corrupt-catalogue test reached its expected harmless search-history fallback,
but Windows cleanup failed with WinError 32: browser_catalog.connect opened SQLite
and schema initialization raised before the connection was returned to its caller.
The caller could not close the unreturned handle; collection timing differed on CI.
Fix: connect closes its own connection if either table or index initialization fails,
then rethrows the original error. The ordinary caller still owns successful handles.
No damaged data is deleted, no test cleanup error is ignored and no test is skipped.
A deterministic regression retains a mock connection and fails on both schema failure
positions before the fix; it passes after. The original real corrupt-file test remains.
Retest: all 38 catalogue tests pass on Python 3.8 and 3.12. Full-run and private rerun
results are recorded in the delivery; CI uses Python 3.11. No installer was published
by build 21. The owner-approved exception for 64 unchanged project-scan findings remains
scoped to this private test build. Only chat/provider-check is pushed.


### Saved links and hosted sources: 1.5 backend handoff

Owner requested backend-only work on the existing review/chat-1.5 checkout,
preserving 39857438 and its Windows-probe repair. No skin XML, board layouts
or artwork changed. Contract: docs/BACKEND-SAVED-LINKS-HOSTED-1.5.md.
Saved links now expose two migrated Drive/automatic choices, independent
one-off saves, pending/running Stop, one state snapshot, retained success
and import facts, and import/export results. Legacy request timestamps are
handled during migration rather than replayed after an opted-out upgrade.
The legacy single-control action stays compatible; future boards use the
two-field configuration API. Chrome tools remain callable but hidden from
this feature. Local SQLite recording, private per-device Drive snapshots,
scopes, file access and storage locations are retained.
Hosted APIs retain fourteen rows and individual switches, add effective
state, last-check facts, bounded rest seconds, canonical address and three
repair outcomes. Resting rows count not checked; only the ten child sites
count as sources. Untrusted manifests/redirects retain address memory and
record cooldowns; Stop keeps prior results. No fabricated check progress.
Backend direct-list refresh and weekly candidate review are opt-in jobs;
they use existing network gates, Stop, bounds and metadata-only storage.
Reported/declared labels enter a review queue, never automatically granting
network trust or installing readers. Ordinary UIndex reads no longer force
a configured Chrome bridge. New wording is in all six language files.
Early verification caught a declaration-reader gate audit gap and worker
wiring indentation; both were corrected and have regression coverage.
Final review caught the old-request replay edge case, stale success-time
loss, and misleading timeout/account reasons; targeted tests cover them.
The package probe retains real root-log reads and thirty-second menu
waits, now also allowing thirty seconds to close a slow modal and refusing
to open another page after a failed close. No runtime errors are skipped.
Full offline, language, package and source reports are outside Git. Real
Google Drive saving, hosted playback, native package acceptance and native
mobile remain unproven. No phone work was performed.
The standing owner-approved 64 unchanged source-scan findings remain
recorded for the private Windows test only; no scanner rules are suppressed.
The local origin is public and is not a push/release target. Only the
previously authorized private chat/provider-check branch may receive this
backend build. No public push, main/beta update, merge or IPA is authorized.
