# Kodi Reimagined roadmap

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

1. **Bring `main` up to Version 1.** Review the shared files the Windows work changed on an iPhone, then merge `feature/windows-feel`, and merge the iPhone Version 1 work from `claude/airplay-sports-1219`. Owner approval for each merge.
2. **Known Windows issues** (below), starting with Escape from Search and the slow first screens.
3. **P2P on iPhone.**
4. **New sign-in screens** that show P2P and "no account needed" on Windows.
5. **Platforms coming next:** Android, Fire TV, Apple TV, Google TV and Miracast (in development or coming soon).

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
