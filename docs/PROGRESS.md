# Persistent progress

## Windows hosted repair and catalogue integration

Source fixes for Sootio, 111477 scheduling and 4KHDHub deadline handling are now
combined with the prepared catalogue/Chrome/Drive work on `chat/provider-check`.
Sootio's reviewed new address validates a real file through the actual app modules
on Windows Python 3.8.10 (one file, 3.31 s; both range forms checked). The old
address resets the connection here. 4KHDHub's actual file host answered 206 then
403; 111477 returned candidates but its tested file host answered 429. Those
server refusals remain, with bounded fallback/cooldown behavior rather than retries.
See `docs/HOSTED-WINDOWS-REPAIR-REVIEW.md`. Final combined offline verification
passes all 661 tests on Python 3.8.10. No commit, push, package dispatch,
installation or playback claim.
Full source check now has 64 unchanged findings after correcting one fake URL
test fixture; changed-file checks are clean. The owner exception is still pending.

## Private Windows automatic catalogue handoff candidate

Implemented on `chat/provider-check`: installed-Chrome extension/native host,
in-app setup and bounded scan, persistent deduplicated shared catalogue, scanner
availability checks, per-device Google Drive union sync and existing-dialog UI.
See `docs/AUTOMATIC-CATALOGUE-HANDOFF.md` for limits and evidence. Final offline
Python 3.8 runner passes all 423 tests, including the unknown-peer and cross-app
Drive fixes. Browser DOM 27, worker 7, setup 4, initializer 55, package 9 and
installer 8 tests pass. Live UIndex in Chrome currently fails with
ERR_QUIC_PROTOCOL_ERROR. Real handoff, cloud sync, playback and mobile acceptance
remain pending. Commit/build awaits an owner exception for the existing full-
project checker findings; changed-file source scan has no findings.

The owner's earlier exports have also been imported into the installed portable
profile's new catalogue: 9,857 unique hashes retained for the upgraded scanner.
This is local metadata preparation, not proof the old installed app reads it.

## Provider checks and approved UIndex expansion, 2026-12-28

Private branch `chat/provider-check` starts at the owner's exact `512c7bfc`
baseline. Normal checks now separate reach, raw reader proof, self lookup and
known-title coverage within four requests / twenty seconds, with cancellable
two-second waits. Existing saved fields and streaming/download switches remain.
Tokyo description magnets, Kick origins and official TorrentDownload RSS are
fixed. Reviewed redirects are retained as origin-only evidence. Owner approved
UIndex as provider 33: public lists, local title matching, hash deduplication,
category/year/all-time browsing, and on-demand Featured catalogue pagination.
UIndex search/detail requests remain refused, including with VPN off and ordinary
browser headers. No challenge bypass, credential transfer or full-index claim.

Python 3.8 offline regressions and browse-flow mocks are run before dispatch;
the Windows package probe now opens the UIndex menu in native Kodi. Visual
inspection and owner playback acceptance remain separate from host test results.
See `docs/PROVIDER-CHECK-REVIEW-2026-12-28.md` for evidence, setup instructions,
site decisions and limits. Owner authorized the private Windows build on this
branch; beta/main are unchanged. Desktop Google credentials remain absent.

## Windows package repair and private release request, 2026-12-28

Owner authorized a new private Windows release from
`feature/v1.4-balla-native-providers`, without a merge or public publication.
Audited retired provider references beyond the `e280cc1` helper fix: removed
the two companion context add-ons from the Windows lock and upgrade program
folders, shared the exclusion list with base-plan acquisition, and corrected
the obsolete exclusion test. Kept add-on validation remains strict, including
a missing-YouTube regression. Host checks pass (54 native/installer/payload/
updater, 29 exclusion/path/sign-in, 9 package tests). The manual package run
will establish native startup, page and install/uninstall results. Google
desktop credentials are absent, so desktop Drive sign-in is unconfigured.
See the packaging follow-up in `docs/ISSUES.md` for quota and runtime limits.
The full project scanner retains the 65 known baseline findings; none concern
the changed files. Changed-file scanning, Python 3.8 grammar, whitespace and
UI-guidance checks pass. No whole-project clean-scan claim is made.

Native run 52224525177 passed the Windows probe on `953b247`; only Actions
artifact quota blocked delivery. The owner-approved private release now has
an explicit manual workflow input and direct release-asset publisher, avoiding
Actions artifact storage. Publication is restricted to the private builds repo,
requires matching successful probe evidence, and verifies the uploaded draft
before publishing. Five publisher tests pass. The next run will validate this
delivery path; no app/runtime code changed after the passing native probe.

## Balla provider integration — Windows 1.4 private test build

Base `b3ce542`, branch `feature/v1.4-balla-native-providers`. The owner requested
review first, then targeted integration, removal of the three Windows fallback
add-ons, and a private test build. The initial unchanged-code review found an
unhandled Sources control and delayed cancellation. Local additions now register
ten first-party clients (32 main providers), retain DMM registry-only, connect
site/address search and verified replacement routes, and retire Prism/POV/Otaku
from Windows packaging, search/resolve and self-update. Existing page layouts,
server waits, hosted automatic checks, HTTP/2 and the confirmed-VPN gate remain.

Host checks include native dispatch/cache proof, address routing, packaging and
updater retirement, provider pages, existing adapters, health, history, queues
and pipeline tests. A late worker exposed that a closed torrent-gate session
could still permit requests; the session now refuses them. The 35-test gate suite
passes after that fix. The ten new native integration tests and 22 updater tests
pass. Python 3.8 grammar, whitespace and UI-guidance checks pass. Three Windows
provider-packaging test errors also reproduce with the baseline module; the
whole-project scanner has existing findings. No full-suite clean-run claim.

The owner's finished Home focus/control-900 and provider_autocheck patch is now
applied, including both test additions. The pasted patch required line-ending
normalization only; its code was not rewritten. Home has the owner's Kodi test
evidence; automatic checking still needs live acceptance. Its ten tests and the
282-test Windows UI suite pass. The native integration suite now has 12 passing
tests, including malformed-route handling and a slow-response deadline. The
owner authorized a private branch push and test artifact, without a main merge
or release. The standalone pack runner now captures gate loss before its owned
session closes, preserving both results and late-worker refusal.

The owner additionally requested address discovery during the existing manual
health checks. `provider_checks.py` now coordinates Check, Check all and Repair:
health first, then bounded discovery for transport/parser/address failures, then
one recheck when a verified replacement was applied. Empty results, accounts,
refusals, disabled providers and server waits do not cause address changes.
The existing page queue keeps its pause and Stop action. Cancellation does not
replace the previous check result. Eight coordinator tests pass. Redacted
`Kodi provider check:` phase lines support the owner's post-button log review.
The supplied automatic-check patch remains unchanged by this addition.

The existing Sources card now shows provider-reported names and a partial named
count separately from matching-result counts. Its browser includes reported
names without documented addresses as such, rather than inventing a domain.
Two UI-property regressions cover named versus unknown lists. The final board
suite passes 29 tests and the gate suite 35. The hosted-first gate test now
permits its existing silent VPN look to race the hosted result, while still
asserting zero torrent requests, peer starts or cards. No production VPN check
was loosened. Full native visual acceptance remains the owner's build test.
Native visuals, live provider availability, playback and upgrade acceptance await
the eventual owner-tested build. New clients default off pending that testing.

## Android phone app, 2026-12-27 (branch claude/focused-ride-x70jgj)

Test build 5 (private) runs on the owner's Android 12 phone. Later work has passed in the rig only: run 51711202929, all 11 jobs, Android 11, 12, 14 and 16. Everything done, open and not approved: [ANDROID-HANDOFF.md](ANDROID-HANDOFF.md).

## Android foundation and rig, 2026-12-23 (branch claude/focused-ride-x70jgj, from claude/quirky-gates-ej8dnk; emulator rig only, nothing on a phone, no customized APK)

Plan: [ANDROID-ROADMAP.md](ANDROID-ROADMAP.md). Rig guide: [ANDROID-RIG.md](ANDROID-RIG.md). Decision: DEC-AND-001 (iPhone portrait pages, base Version 1.1 `0f9c46fe`).
**Failures and fixes:** run 51463825100: the emulator did not start; fixed by setting `ANDROID_AVD_HOME`. Run 51465350351: Kodi started on all three emulators, then `adb push` into Kodi's data folder was refused (Android 11 and 14); the rig now copies as root below the storage layer. Run 51466376635: all three jobs passed, but the probe's library-load test found no library to copy and never ran; the probe was changed in `a5a8eeb` and rerun. Run 51467127695: a copied library loads on both portrait jobs and HTTPS worked on Android 11 portrait this time (Android 14 reached GitHub's API but was rate-limited, 403); the landscape job failed at first start (first read as a lost start command; that was wrong). Run 51468162770: portrait Android 11 passed, and the copied library is proven mapped there; landscape crashed because the turn to landscape restarted Kodi's unpacking screen and Kodi opened before its files were there (landscape job removed, the app is portrait); on Android 14 the probe left no trace, cause unknown, so it now saves after every check and Kodi's debug log is on. Run 51469338083: both portrait jobs green, everything checked passes on Android 11 and 14; the Android 14 failure did not repeat and is unexplained.
**Result (run 51466376635):** official Kodi 21.3 starts on Android 11 and 14; the portrait copy gets an upright full-screen window (1080 x 2195 and 1080 x 2204); 382 of 382 shared 1.1 modules import; Android refuses to run a program Kodi wrote itself. **Pages (run 51472991379):** the 1.1 app's own set-up finished on Android 11 and 13 of 13 pages opened with live content (rig pictures, not a phone). Android 14 failed in set-up because the unpacked skin folder had changed; fixed in `f3e2065`. In run 51474661336 set-up completed on Android 14 (142 s), then Kodi froze while stopping its version-check add-on, before any page; that add-on is now left out. Run 51476101445 (`d737323`): 13 of 13 pages, Android's Back key and a browser link on both Android 11 and Android 14. Run 51478295096 dragged a finger over five pages on Android 11: Settings, Sports and the episode list scroll; Home and Live do not when the drag starts on a poster or channel, and the top of the show page cannot be reached. The iPhone's Kodi has its own touch scrolling that official Android Kodi lacks; see ANDROID-ROADMAP A1. Before that, run 51470831812 failed on both: Android 14 restarted Kodi's unpacking screen, Android 11 refused a file label (errno 13). Details: ANDROID-RIG.md, Findings. Owner order (DEC-AND-002): debrid, Live TV and Sports first; P2P is separate, later development. Next: roadmap A1.

## Component releases move to their own repository, 2026-12-19 (branch components/move-to-own-repo; owner request; nothing built)

For launch, this repository's Releases page should list only the app builds. The build components (kodi-airplay-*, kodi-glassbar-*, kodi-ios-portrait-*, elementum-engine-*) move to `onlykappa/kodi-reimagined-components`. The four component workflows publish and look up there (`COMPONENTS_TOKEN` secret, `COMPONENTS_REPO` variable optional); `ios_portrait.py`, `fetch_elementum_inputs.py` and `source_elementum_offline.py` download from there. `move-components.yml` (manual) copies the 30 remaining component releases with their tags, titles, notes and files, checks every file by sha256, and with `mode=delete` removes this repository's copies only where the copy matches. The `*-sources-1` releases and the app builds stay here. Before this, the prune workflow removed 116 unused releases (153 to 37). Host tests for portrait, glass bar, AirPlay, Elementum and the source mirror pass; `check_project.py` reports the same findings as main (unfetched LFS archives). Order: components repository public, token secret, merge, `copy`, one IPA build, then `delete`.

## Providers end-state mockup, 2026-12-06 (mockup only)

`docs/design/providers-final-mockups.html` (evidence class: mockup): two tabs, Streaming & downloads (22 providers, one list) and Sports (16), a provider page for each, and the in-between page (only the streaming switch) for the build where Umbrella is gone and Elementum is not. Owner's order of work: Umbrella first (to see whether our providers find sources), then Elementum with our own download-to-Drive. Nothing built; needs the rig render before it is final.

## Providers by kind: mockup, 2026-12-06 (branch claude/own-tv-movies; mockup only, nothing built)

`docs/design/providers-sources-mockups.html` (evidence class: mockup, browser-rendered, no overflow or cut-off text): Settings > Providers with tabs Movies & TV (22 providers), Sports (16) and Downloads, plus the alternative where Downloads share the Movies & TV list (two tabs, a Streaming and a Downloads switch on each provider). Streaming and downloading do not share a source today: streaming uses `independent_sites` (22), Download stays Elementum's own 84-definition list (3 answered in the 2026-12-06 sandbox check). Statuses and counts are sample data. Waiting for the owner's choice between the two layouts; the real page needs the desktop rig render. Also added this day: 22 movie and TV adapters (Torrentz2 unconfirmed live).

## Own pipeline review and test — 2026-12-06 (branch claude/own-tv-movies; host tests, desktop rig with fixtures, one live search; nothing on a phone)

Review of 44c23d88 by a second agent. **Nine bugs found and fixed** (ISSUE-634): a blind service made another's "not cached" final; hash-less rows called uncached; empty cache asks; a raising search or any exception left the plugin handle unanswered; an untaggable play item lost the link; a blank notice on cancel; a false "choose-source opened" log; the Continue Watching entry lost when the watch add-on's profile folder did not exist. `scripts/test_own_pipeline_edges.py` (18 tests; the folder test fails on the old code). Host: `test_own_pipeline` 28 OK, the other eight suites in the brief OK, `check_project.py` passed with 0 findings in this checkout (the 376 findings are unfetched Git LFS archives and `__pycache__`; they depend on the checkout).
**Rig (desktop Kodi 21.3, fixtures):** one full run gave cached, preparing, failure, no_service, plugin_url pass and resume and episode_pack fail. Both failed on the original commit too (no watch add-on profile folder in this rig profile), and pass after the fix (rerun of those two: 2 of 2). A single 7-of-7 run on the final code was not made: Kodi segfaulted twice in a Python thread (ISSUE-636 reproduced). Screenshots looked at: cached ("cached row, 1080p"), episode_pack ("file 015 of a 24 file pack"), resume (clock 1:13). Not captured: the Preparing box on screen, the failure notice and choose-source sheet.
**Live search (one movie, one episode, this sandbox; counts only; not a phone result):** movie 78 rows from 6 of 10 sites asked; episode 16 rows from 3; two sites refused, one empty on both.
Phone steps are at the end of ISSUE-634's report in the review message.

## Own pipeline Phase 4 (parity tables) — 2026-12-05 (branch claude/own-tv-movies, docs only)

[TV-MOVIES-PARITY.md](TV-MOVIES-PARITY.md): the Loop, Crew, Umbrella and Elementum against our own pipeline (sources, quality, speed, subtitles, resume, next episode, settings read), each cell marked host / rig / code / needs the phone. Verdict: not green, so no removal is proposed. Biggest gaps: no hosters, AllDebrid rows unchecked, ranking ignores connection speed and the owner's quality choice, no real peer-swarm test, nothing run on a phone. Next: the phone test list in that file. All four phases are written and pushed; nothing built into an IPA, no PR, nothing removed.

## Own pipeline Phase 3 (TV and anime) — 2026-12-05 (branch claude/own-tv-movies; host tests + desktop rig with fixtures, nothing on a phone)

Episodes through the own route: `request_from_params` for episodes (TMDb enrich, JP shows searched as anime, `absolute_base` for packs numbered straight through), `integrated_stream` passes that offset to the file picker, single-episode torrents rank before packs when the service must fetch, Continue Watching and Next Episode keep own plays on the own route (player `own`, DEC-093), failure opens the choose-source sheet. `ios.own.json` now has `play_episode`. Host: `scripts/test_own_pipeline.py` (28). Rig (`scripts/rig_own_movie.py`, fixtures): 7 of 7 pass, including `episode_pack` (file 015 chosen from a 24-file pack, Continue entry saved as `own`) and `failure` (the sheet is asked for). Known gaps: ISSUE-637 (absolute-range pack names rejected), binge auto-play, Trakt/watched state, a real peer swarm, the phone. Next: Phase 4 parity tables (Loop, Crew, Umbrella, Elementum); nothing removed.

## Own movie pipeline, Phase 2 rig results — 2026-12-05 (branch claude/own-tv-movies; desktop Kodi rig with fixtures, not a phone)

Built on Phase 1: the "preparing" state for uncached torrents (progress box, up to 120 s), the no-account path (VPN notice, then the existing gated peer stream; the hand-off was tested with a stub, not a real swarm), the saved Continue Watching position as the start offset, and the entry route in the watch plugin (DEC-092). Host tests: `scripts/test_own_pipeline.py` (21). Real Kodi 21.3 on the rig, `scripts/rig_own_movie.py`, fixtures only: cached, preparing, failure, no_service, resume and plugin_url all pass (plugin_url had no network, so it ends in a clean "none" with one log line per site). Found on the way: ISSUE-635 (a pluginsource on the bootstrap add-on took over its script). Open: ISSUE-636 (one unexplained Kodi segfault on the rig). Not done: TV, season packs, anime, next episode (Phase 3), the parity tables (Phase 4), the backup sheet on failure, Trakt/watched checks, whether Continue Watching can replay an own-play entry. Nothing on a phone, no IPA, no PR, nothing removed.

## Own movie pipeline, Phase 1 — 2026-12-05 (branch claude/own-tv-movies, host tests only, not on a phone)

Owner agreed the gap list (DEC-091): hosters deferred, peer streaming without a debrid account wanted (VPN notification), Phase 1 = logging + entry point + own player file for movies and cached torrents. Built: `own_pipeline.py` (find, check, rank, resolve), `own_play.py` + `own_play_entry.py` (plugin entry, `setResolvedUrl`), a `pluginsource` extension in the bootstrap `addon.xml`, `players/ios.own.json` (movies only, opt-in), `scripts/test_own_pipeline.py` (18 pass). Not built: TV, season packs, anime, the "preparing" state, peer streaming, the backup sheet on failure, resume/Trakt checks. The owner's log 8e39e398 (build 1042) shows the Sports own scrapers and the AllDebrid check working; it has no movie play, so movie sources are still not seen on the phone. Nothing is removed. No PR, merge or IPA.

## Own TV and movie pipeline, Phase 0 map — 2026-12-05 (branch claude/own-tv-movies, docs only)

Read-only map written to [TV-MOVIES-PIPELINE.md](TV-MOVIES-PIPELINE.md): current flow, target flow and a ten-item gap list. Finding: the Crew and the Loop are not TMDb Helper players (only the Umbrella and Elementum player files ship); the Loop's movie/TV scrapers are not on the phone. Nothing built, nothing removed, nothing proven on the phone. Waiting for the owner to agree the gap list before Phase 1.

## Live, Accounts, tabs, TorBox backup — 2026-12-04 (branch claude/torbox-debrid, nothing on a phone yet)

Built and rig-checked on the desktop Kodi rig (not on an iPhone): Accounts (Streaming, Your sources, Storage & History), the Live page (rows, chips, See all, channel
sheet, favourites, can't-load), sports channels under Library > Sports > "Live channels", TMDb details on cards and the sheet, the Add a playlist bottom sheet, Settings >
Customisation > Tabs (Movies, Live and TV switch on and off; Home, Library and Search are fixed; Live only with a playlist), a six-tab skin bar, Library > Live, the
debrid backup retry (AllDebrid then TorBox) and TorBox downloads to Drive (host tests only). Built on macOS CI (2026-12-05: kodi-glassbar-r10, kodi-ios-portrait-r37, pinned; IPA build 1009 from 9151041d) but not yet tried on a phone: the native glass bar for six tabs (framework r10 source,
Kodi patch, glassbar.py): it needs the macOS CI build, then a new framework tag and sha256 in `migration/glassbar-ios/source-lock.json`, then the phones.
Not built: Real-Debrid (owner skipped it), tab reordering (not needed), the Loop/Crew source port (see docs/SPORTS-SOURCE-EVIDENCE.md). Test to run on the phones: add the
iptv-org noram link and play a channel; sign in to TorBox and play a title; Settings > Tabs; the Accounts page on the iPhone 7. No IPA, release or merge.

## Sheets v2 — 2026-12-04 (branch claude/torbox-debrid, rig only)

Owner: the manage-service, channel, Add a playlist and Add a service boxes were "bad and ugly". New look from the approved mockup `docs/design/sheets-v2-mockups.html`:
the choice sheet (`choice_sheet.py`, so every picker too) is a floating 1C1C1E sheet with a grab bar, an optional header tile (`tile_tint`/`tile_glyph`/`tile_art`) and status chip
(`chip`, kind good/live), the rows in one rounded 2C2C2E grouped card (row `pos` first/mid/last/only), one white main capsule (`primary`), red rows (`danger`), no chevron on
actions that open no page (`plain`), a green tick or white "Add" pill (`status` ok/add) and Cancel/Done as blue text inside the sheet. Add a playlist: the three fields are one card with hairlines.
Used by: TorBox and AllDebrid manage sheets, the Live channel sheet, Add a service. Rendered on the desktop Kodi rig (watch, quality, sort pickers too); host tests pass. Not on a phone.

## Settings > How it works, rebased onto main — 2026-11-30

PR #29 merged to main without this page (it was pushed afterwards), so it was carried onto a fresh branch from main (renumbered DEC-075 images and DEC-076 K1-K4; the Settings row id is 9176 because main uses 9175 for Notifications). Sports exists on main now, so its row opens real steps with an honest "live playback still being tested" line instead of "Coming later". test_profiles_favourites has one failure that also fails on plain main (Favourites manager route). Owner approved boards K1-K4 (DEC-071). Settings gets a How it works row (second group, with Favourites and Check for updates). It opens
the Settings category page (IOSSection.xml) with seven rows; Watching, Downloading, Preparing, Watching on a TV, New episodes and
Favourites open a numbered-steps page (new IOSHowSteps.xml, text wraps), Watching with a With Umbrella / Without switch; Sports is
"Coming later" and does nothing. Words: resources/lib/how_it_works_rows.py, kept true to docs/HOW-IT-WORKS.md. 11 new host tests
(words fit, clicks, XML, routing) and the settings, pages, favourites and bell suites pass. Row second lines are shorter than in the
mockup so each fits one line. Not seen in Kodi or on the phone; rig check: open Settings, How it works, each row, flip the switch.
No IPA, release or merge.

## TV handoff step1 reproduction candidate — 2026-11-20

Step1 complete: native run44664113987 on5ccd958 passed19 observation checks. Prepared and long-GOP MP4 fixtures both reproduce copied target ready / converted target cold, followed by obsolete converted0; desired contract fails exactly four named assertions and no others. Long-GOP fixture confirms different copy/conversion grids. Details and step2 regression gate transition: [TV handoff reproduction](archive/AIRPLAY-TV-HANDOFF-REPRO.md). This is native HTTP/cache/converter evidence, not AVPlayer/TV or full-suite validation. No runtime fix or release.

Added real native HTTP/cache/converter host reproduction for copy→MFi converted handoff at20s in prepared and long-GOP MP4 fixtures, including different copy/conversion segment grids. Read-only test observers are excluded from shipped frameworks. Focused CI must pass observation checks and demonstrate exactly four expected RED desired-contract failures (cold converted target and obsolete segment0, two fixtures). Execution pending. No runtime behavior/release changes; actual iPhone/TV remains untested.

## New phone log is build608/r67 — 2026-11-20

Reviewed four native AirPlay starts; see [build608 findings](AIRPLAY-BUILD608-FINDINGS.md). Exact installed build/source lock is608/main/f50f1a6/r67, not diagnostic602/r68; no r68 packet-window/request-correlation lines.1080p first handoff has no direct TV HTTP requests; retry and4K reach TV but deliver no successful TV video media. Copied video/audio prime precedes late receiver-selected converted rendition, and resumed conversion starts obsolete0 before target184/16. High10 MKV remains in preparation until aborted67.5s. No empty-audio-window reproduction here; later HTTP500/canceled records follow shutdown. Prioritize actual TV rendition/resume-window readiness and duplicate-lane contention, retaining source/receiver uncertainty. No runtime code or release changed.

## While awaiting IPA602 phone logs — 2026-11-20

Result: focused native run44648845367 on cfa3a1c passed84 audio-replay checks. Both indexed/fragmented finite-duration MP4s produced nonempty media fragments identical between reused/fresh readers for0,9,132,171,178,1,178,178,9,0. First full run44647499269 failed24 checks because the fragmented test fixture had zero-duration init metadata (corrected), plus a separate pre-existing retry-evidence assertion: lower transport/cache recovery made both lanes succeed after35s without the app retry. That full-suite failure remains recorded; the focused pass is not a full regression pass. No runtime fix or new release. Next compare IPA602 packet/window/reader traces to these controlled results, then target original media timing and concurrent lane ordering.

Added ISSUE-392 controlled audio-reader replay matrix: indexed/fragmented MP4, the observed long-seek windows plus backwards/repeated windows, reused versus independently opened reader media-fragment comparison over HTTP. Native CI execution pending. No playback implementation, released framework or IPA602 baseline changed. Actual receiver concurrency and original media remain separate gaps.

## r68 diagnostic publication / IPA602 — 2026-11-20

Completion: import workflow44642982544 passed and published IPA602 from2896dfdabdcf543c68f792d2fa0dbf9d2ef33717. Downloaded589,160,451-byte IPA passes ZIP CRC, embedded build/source/r68 identity and exact framework binary hash verification. IPA SHA2564f9843f181b3683ef66fb2a8f195009e5bb46cb098a8d30db9bc49ac83769fa1. Phone test: AirPlay downloaded and streamed titles separately, short seek then>10minute seek, export kodi.log promptly on failure. Diagnostics are shipped; phone root cause and fix remain unproven.

Native candidate9e65561 passed full host, end-to-end and iPhone framework workflow44640470233. Inspection44642746618 verified IOS14.0/SDK26.2, required exports, archive afd7ef59f739d80aad0db793f3601907cf271af03d8179f550a8b36abe05d6c1 and binary4656acbb04c1702798d0ac9b254220613fb8c7b65ec4a4e5d109e1c8b84ea883. Published exact r68 via44642895770; local release download matches archive hash. Owner-authorized IPA602 workflow44642982544 builds source2896dfd with r68 pinned; completion and packaged binary verification pending. This diagnostic release does not establish a fix for the owner's seek failures. PR50 stays draft.

## Diagnostic framework validation — 2026-11-19

Native run44639179231 compiled the iPhone framework but passed3810/3811 host checks. The earlier three request-history retention failures are resolved. The remaining retry-evidence assertion reads only8192 bytes from the expanded bounded log and can miss later retry lines. Its drain buffer now matches the full-history test (1MiB); the assertion remains unchanged. Retest is required before framework publication and the owner-authorized diagnostic IPA. This does not fix or prove the phone's seek failure.

## Build600 phone seek failures / new follow-up — 2026-11-19

Owner authorized PR49 merge; merged as2629184. New phone log confirms build600/r67 and contains two MKV openings then MP4. Likely streamed MKV attempts show31.6–41.6s priming and slow converted video delivery. MP4 long-target video178 succeeds, but audio178 repeatedly returns empty with2scanned packets and no new source I/O; nativeHTTP500 then buffering/failure. Source provenance and the reported>10minute stream-seek command need confirmation; not every server-successful segment proves receiver playback. Start with reproducible MP4 audio-window/reader reuse failure, then MKV source/conversion waits. See [new roadmap](AIRPLAY-BUILD600-ROADMAP.md). No new runtime fix or IPA.

## AirPlay seek retry test IPA600 — 2026-11-19

Owner authorized repair and testing IPA. Resolved PR49 documentation conflict by preserving both histories and renumbering AirPlay to ISSUE-391; merged main8e707e5 into the feature branch, without changing tested native source2fde082. Candidate44612304285 passed native host tests and iPhone compilation; inspection44617321795 verified archive d7bb7cc432771bf4aa54244670e1396369df65e4bf03d75555f17f460d48f552, iPhoneOS platform and45-export parity. Published exact r67 via44617373885 and pinned it. Build600 from684d54b57208cfdff637f6a7ae39da3f0c0a322e passed full import workflow44617491985. Downloaded589,157,845-byte IPA: SHA256abe3a0eab7d028757317d6146acc149408f8ea10aee96c6a7b1d903dc59b016c; ZIP CRC, embedded build identity, selected Python sources and exact r67 binary c874d74a315f42a067bd02e6e50439baf269fb87429780c203d971f088571cbd pass. PR49 remains open/unmerged to main. Phone test: same failing source, AirPlay, seek forward about10minutes then backward, sustain playback and export log. This bounded retry is controlled-host-proven, not universal source/receiver acceptance.

## Owner-authorized diagnostic IPA588 published — 2026-11-18

Build588 from24ba0c4ebfa9b7c4b4b3ba6ea7e740a5df94c674 passed workflow44420277871 and published. Downloaded588,979,457-byte IPA: SHA2567c63b2231ab9bff0b19e9349fbe864e15e4ca22537eea1a5ccd5003f3c7a7794; ZIP CRC and build identity passed; exact AirPlay/source/history Python files matched source; packaged r66 binary SHA2569e6bc5dc4e0b2c6dd1100285cd8f660bae91d7aee92f6429a77568391e3dbc8d matched verified candidate. Framework publication44420093836 initially hit integration release-creation403; owner-authorized repository access created the empty release, then rerun uploaded/verified immutable archive. Device acceptance, empty audio and pause intent remain open. Sports loading review/mockup is isolated in draftPR47 and absent from this IPA. Test when home: open/seek/sustain/pause during recovery/close/reopen Continue Watching and export log. PR46 unmerged.

## Latest-source native artifact verified — 2026-11-18

Step2 (compile/inspect latest source) completed: native run44399079914 passed host tests and iPhone framework compilation for4b72d9c35da51b51bae6127ec1979607dcdffa51. Its AirPlay source tree is unchanged on the current branch. Independent inspection run44403574416 passed ZIP integrity, native callback tests, hashes/platform/required exports and retained its report via check-run API. Archive SHA256bab8cbcf6549eff5c1c57e18327a08aaa696b6c82d1d4445895d560184ed16e8; binary SHA2569e6bc5dc4e0b2c6dd1100285cd8f660bae91d7aee92f6429a77568391e3dbc8d. LC_BUILD_VERSION: IOS, minimum14.0, SDK26.2. All45 public symbol names exactly match the previously inspected candidate (no missing/added exports); explicit preparation/probe/stream serving/HDR/subtitle/background checks passed. No framework publication or pin update; r65 remains pinned. This completes artifact verification, not pause-intent implementation or device acceptance.

## Native host CI dependency-install repair — 2026-11-18

Run44379604495 failed twice at dependency installation: regional Ubuntu mirror downloads were slow and the three-attempt command budget exceeded the12-minute step cap. Candidate4b72d9c uses the standard signed Ubuntu HTTPS archive, excludes recommended packages and bounds two update/install attempts within15minutes. In run44399079914 the dependency-install step passed and the host FFmpeg build started. Native host tests/conversion results remain pending; installation success is not a test pass. No runtime code, framework pin or publication changed.

## AirPlay steps 3–6 host checkpoint — 2026-11-18

All181 registered local import check/test commands passed; platform-specific skips are not native execution. Separately reran22 history cases and2 production source-cache HTTP fixture tests successfully. The range fixture again showed mixed timing (concurrency-limited case improved, repeated fallback-refusal case did not), without real playback claims. No new substantiated cause for ISSUE-375; exact original-source packet/timestamp/selected-audio evidence is required to reproduce the repeated empty segments. Native host retry44379604495 failed again during FFmpeg fixture dependency installation before executing tests, while the iPhone framework job passed. New [test-build readiness document](AIRPLAY-TEST-BUILD-READINESS.md) records evidence, remaining native/pause/source gates, required final-source compile/inspection/publication/pin sequence and concise future phone tests. No framework pin, IPA, release or merge changed.

## Step 2 validation clarification — 2026-11-18

Run44384291944 passed the controlled native callback test from789a3e3. Host run44379604495 failed during FFmpeg fixture dependency installation, before host tests executed; it is not an observed recovery assertion failure. Failed-job retry requested. User-pause intent remains unresolved; transition tracing is preparation for establishing the missing command-origin evidence, not an intent implementation. Step2 remains incomplete. No device result or publication.

## Pause/recovery tracing preparation — 2026-11-18

Added bounded state-change diagnostics (generation/rate/time-control/item status) and recovery-completion ownership/state diagnostics without URLs. Sampling is every0.5s and may miss short transitions; logs cannot alone establish the origin of a pause. Controlled callback harness explicitly retains the known active-session pause ambiguity instead of claiming pause intent is solved. Eight source-wiring cases and shell syntax pass. Previous run44379604495 framework compilation succeeded but host-tests failed; this remains unresolved and must not be presented as full validation. New framework publication/IPA remains unauthorized. Future device acceptance requires usual receiver and pause during recovery; no test required while owner is away.

## Step 2 native callback evidence — 2026-11-18

Run44380509148 passed the new macOS Foundation harness, compiling the actual production seek-completion body and executing five controlled cases: owned success plays once/clears deadline; changed generation, changed item, inactive playback (including timeout/close), and interrupted seek do not play. This is native callback execution against a controlled object, not AVPlayer readiness or receiver simulation. Run44379604495 successfully compiled the compatibility-recovery sourcef4c8e44 for iPhone; its host suite was still running at this checkpoint. Pause intent remains a concrete evidence gap: the current integration observes rate/status but has no independent user-command signal while recovery itself pauses the item. Correctness for AVKit controls/receiver remote pause cannot be established by a fake object's rate. Need actual command/transition tracing on an Apple runtime and eventual receiver test before claiming it is solved. No subclass/swizzle or guessed rate heuristic introduced. No publication/pin/IPA.

## Step 2 compatibility recovery follow-up — 2026-11-18

Found another premature-play path in compatibility conversion replacement. Candidate now pauses before replacement and uses the shared readiness/owned-seek/deadline path before playing, with initial-seek suppression. Eight stall source-wiring checks and shell syntax pass; these do not execute AVPlayer. This source differs from the previously inspected95bb0d2 artifact and needs new native compilation/inspection before publication. User-pause intent and actual receiver behavior remain unproven; step2 is not complete.

## AirPlay step 2 review — 2026-11-18

Reviewed ready/seek/deadline and cancellation/replacement wiring; timeout deactivates playback so late completion is rejected. Seven stall wiring tests and22 local-history tests pass; these are not AVPlayer execution. Concrete remaining gap: user-pause intent is not separately tracked from recovery's programmatic pause, and owned successful completion calls play. A rate check alone cannot resolve that ambiguity. Actual AVPlayer readiness/seek/pause tests require an Apple runtime; Linux fixtures cannot prove external-receiver behavior. No runtime change or publication. Step2 remains incomplete pending meaningful native behavioral tests and pause-intent design.

## AirPlay step 1 candidate inspection complete — 2026-11-18

Import CI44360201249 passed for86b6eb9. Workspace artifact/log downloads remained forbidden; verification-only run44378712092 downloaded the original candidate from run44343640378 on a GitHub macOS runner and saved its verified report as a check-run summary accessible through GitHub API. Original source95bb0d23fd5cb53c3b450e8a839c0b2fab3c611e; framework archive SHA25643ed7f35b5333670852f6beaaa84531982eb266f77a4fec23285c91edbb4569c; binary SHA2565d07a3671bf3eb67652d288368bd6034742b59e0156421af29c78b065c624a7d. ZIP integrity passed. Mach-O build platform IOS, minimum14.0, SDK26.2. Native preparation/probe/streamed preparation/verification/HDR/subtitle/start-at/serving/background exports verified with nm. This establishes artifact identity/platform/exports, not AVPlayer recovery behavior. No framework publication or pin change; r65 remains pinned. Ready for step2 controlled stall-recovery review/testing.

## Sports source selection follow-up — 2026-11-18

Owner approved investigating Crew's shared segment proxy and tracking reliable source outcomes. Build 575 phone log reports 28 proxy-not-running failures across seven streamer names; exact cause and the successful provider remain unknown. Roadmap now prioritizes inspecting the service's bundled manifest, lifecycle and startup, then ranking candidates using confirmed video outcomes without storing private stream data or treating cancellation as failure. No implementation or IPA in this update.

## Sports discovery candidate — 2026-11-18

Step 1 candidate rotates serial Crew discovery by folder and publishes category matches incrementally, avoiding a complete first-league traversal before starting the next. Existing session and playback cancellation checks remain in each traversal. A single slow folder can still delay other categories; phone behavior is unverified. Focused Crew and Jet tests pass. No IPA or merge.

## Build 575 phone result and fresh roadmap — 2026-11-18

Owner reports ESPN cards but no source choices in Sports; manual Crew browsing eventually played a game after several failed sources. Phone log confirms build575, ESPN18live/51upcoming in1.62s, NHL36 matched streams after53.37s, and NBA/NCAAB/FullLiveSites zero visited folders. Live Now visits ended before the first scan completed; Sports closed immediately before skipped-category summaries. Session cancellation/serial category starvation needs reproduction, not a speculative code change. Manual media opened with H.264/AAC later; exact successful provider is not established. All existing code is pushed through30722ac; only an obsolete build568 documentation stash is retained privately. Owner requests roadmap only: [fresh-agent roadmap](SPORTS-PHONE-SOURCE-ROADMAP.md). No implementation, IPA or merge in this follow-up.

## Owner-authorized testing IPA 575 — 2026-11-18

Published build 575 from `63b4434013d947e6e45973b4f17908331329e4a4` after successful full import-review workflow 44220815857. Downloaded the 588,958,897-byte IPA and verified ZIP CRC, embedded build/commit identity, and six exact Sports UI/native routing source files. SHA256: `bb0927b28faabd51753b1b8f493e5a2304ed9900094b873239bfc98d9c463d18`. Release: https://github.com/onlykappa/Kodi-Ios/releases/tag/build-575. PR #43 remains draft and unmerged. Phone acceptance pending: open Library > Sports > Live Now, tap a live game's Crew source, select any native feed, and export kodi.log including `Kodi iOS Sports:` events. Test another source if the first fails and cancel an opening to check it does not restart unexpectedly. Real automatic best-pick/cancellation/fallback coverage remains incomplete; one real Sports-selected broadcast played in the desktop rig.

## Step 3 resumed from 8806189 — 2026-11-18 (real UI playback proven; validation ongoing)

Remote PR head verified before work; stale local build-568 documentation preserved in a stash. Missing documented rig recreated in a separate preserved profile/container using Kodi 21.2/Python3.13. Forced portrait skin canvas 1080×2090 at 603×1167, with portrait/Font.xml confirmed. Rig-only Home isolation and managed CA trust repair; Crew authorization and source code unchanged. The iPhone remains Kodi21.3/Python3.11 with native rotation/bar; those are not reproduced by this Linux renderer.

Root cause established: Crew create_list clears its entire regex table at every league root. A multi-league scan therefore invalidates earlier saved routes; all three saved choices for one game had missing cache keys. Refreshing Crew's ordinary parent menus restored them and native Crew played 1080p H.264/AAC. Candidate fix stores each route's native menu ancestry and ESPN match, refreshes that chain immediately before playback, and uses only the fresh returned route. Native queues now stage one refreshed candidate at a time; preparing all at once would repeat the invalidation. Unknown/cancelled preparation aborts conservatively.

Real acceptance checkpoint: actual Live Now NHL-filter/source control selected the ESPN-live Buffalo–Philadelphia game; its rebuilt Crew feed opened real 1080p H.264/AAC, speed1, with time advancing through 49s. This follows the actual app controls, not a media fixture or injected game. A second actual Sports route, Ottawa–Winnipeg, reached Crew's normal two-feed picker but its selected feed did not begin video in this run; source availability is not claimed. Portrait Sports/Live Now screenshots captured privately. iPhone cancellation, confirmed-error fallback and playback remain unproven. No IPA, merge or iPhone acceptance claim.

## Sports opening cancellation and testing build — 2026-11-17

Kodi reports failed opens and user stops with the same pre-AV Stop callback. Ambiguous stops, timeouts and unclassified empty queues now cancel, avoiding an alternate after a user stop; explicit errors can still advance. The tradeoff is that some true failed opens require manual retry. A slow HTTP fixture in desktop Kodi 21.2 opened no second source after Stop, but took about 21 seconds to unwind. ESPN and Crew timing logs use aggregate counts and no source URLs. The owner authorized one testing IPA; build and phone acceptance pending. Prior test releases are preserved.

## Sports: ESPN live-first Crew discovery — 2026-11-17

Owner requests ESPN for live and upcoming games, with Crew scanned only when ESPN marks games live. Crew discovery now skips entirely with no live games and limits league traversal to live games; normal page entry reuses fresh results, with explicit refresh retained and a 45-second cache. A real ESPN check returned 75 upcoming, zero live and zero Crew calls. The owner reports Crew works; build 568 logs show repeated scans and menu taps, not video playback. Existing stop-before-AV ambiguity, actual live matching, iPhone smoothness and long-scan schedule staleness remain open. No IPA built.


## Crew provider + American ESPN schedule — 2026-11-17 (candidate validated; phone acceptance pending)

Owner chooses The Crew instead of The Loop. ESPN controls event ids, teams, live/upcoming status, scores and clock; Crew supplies uniquely matched native playback routes. Defaults: NFL/NBA/WNBA/MLB/NHL/NCAAF/NCAAB/MLS, including Canadian teams within those leagues. Filters, Formula 1 and boxing are deferred. Broad Crew category browsing was prototyped and removed after clarification; existing Live/Upcoming/Leagues/game pages remain the interface.

Candidate implemented: selected schedule publishes before source scanning, source-free games remain visible, exact Crew routes/query parameters survive serialization, independent native choices remain distinct, Crew-only real provider never discovers Loop/direct Jet/independent sources. Discovery is serial, bounded and yields to requested/active playback. An active listing has a bounded wait before playback. ESPN aliases are used only for unique paired-team matches; wrong league/date and ambiguous matches are rejected.

Validation: 179 workflow commands passed, then all 23 affected Sports suites reran successfully; latest Crew regression suite has 23 passing cases. check_project passes. Desktop rig loaded 75 U.S. games (none live) in 1.25s. Controlled Upcoming card → game → Crew source → actual Crew sports player → Kodi VideoPlayer passed, speed 1 and time 0 → 0.602 → 1.604s. Uses an owned local video, not a broadcast. Real source matching/availability during a live U.S. event and iPhone acceptance remain unproven. No new IPA or merge.

Failure retained: broad scans exit this desktop Kodi in Python 3.14 interpreter cleanup (GDB: PyThreadState_Swap / CPythonInvoker::onExecutionDone); reducing concurrency did not establish a fix. Phone uses Python 3.11, so applicability is unknown. Final UI check isolated unrelated rig background addons/Home; Crew sources were unchanged. Initial private fixture omitted content=addons and selected movie scraping; corrected fixture passed. Evidence: reports/sports-crew-validation.json; ISSUE-367; DEC-062.

## Owner-authorized native Loop test IPA — 2026-11-17

Preparing one new test build from claude/sports-jet so the owner can open The Loop directly and export a phone log. Startup applies the same recognized-source proxy repair without opening menus; legacy discovery is off and normal Sports catalog remains on demand. Controlled HTTP-error fallback is verified; actual automatic-picker dialog waiting remains unresolved. No merge. Build source and release will be recorded after checks.

## Sports automatic routing candidate — 2026-11-17

Play best available, native failure skipping, AV-start cleanup, request ownership and playlist timer default are implemented. All 178 workflow commands passed plus final affected retests. Controlled native routing skipped a failed route and played video; actual seven-source Loop queue from a game card currently stalls. This is an unresolved candidate, not a live-provider/device fix. Continuing diagnosis; no IPA. [Current checkpoint](archive/SPORTS-HANDOFF.md).

## Sports native Loop cards checkpoint — 2026-11-17

Native Loop catalog discovery now feeds schedule-matched cards; real rig found 43 eligible provider routes and 61 upcoming games. Exact routes dispatch via normal Loop without direct bootstrap Jet import. Failed initial Upcoming loads retry automatically, and distinct native source choices remain selectable when quality is unknown. All 177 workflow commands, affected final reruns and project/UI checks pass. A tapped provider returned HTTP 403; this checkpoint does not claim every provider plays. See [sports progress](SPORTS-PLAYBACK-PROGRESS.md). No IPA generated; continuing rig investigation.

## Sports playback and opening rig follow-up — 2026-11-16

Build 563: an incomplete source scan repeatedly delayed Leagues/Upcoming; an already available snapshot is now reused and identical merges cached briefly. The playback adapter tries remaining nested candidates and the scraper’s own resolver after resolution failure, and hands Kodi the resolved address, including resolver and extractor headers. All 14 sports suites (189 tests) pass. Desktop Kodi 21.3 displayed both pages with a 300-game synthetic partial snapshot and played a local video after a mocked first resolver failed; four provider calls took 0.281 s versus 0.939 s for four uncached merges. This is synthetic rig evidence; real providers and iPhone behavior need testing. Details and retained failures: [sports progress](SPORTS-PLAYBACK-PROGRESS.md) and [validation](../reports/sports-563-rig-validation.json).

## Build 561 published and verified — 2026-11-16

PR #44 merged as 9b276e7. Testing [build 561](https://github.com/onlykappa/Kodi-Ios/releases/tag/build-561), source a16a3ef, includes the sports playback/resolver/refresh repairs and the merged Drive/AirPlay fixes in newly compiled **AirPlay r65**. PR #43 remains open for testing. Final import CI run 43913240719 passed all tests, bundle apply/restore smoke checks and IPA validation. Downloaded the 588,860,520-byte IPA: release SHA **d60999a057fbb21ca6397fda1b2bf17aca3daa9945c282fe99eb0be928a815cb**, full ZIP CRC, eight exact repaired source files, exact r65 binary and exact unsigned r33 executable all pass. Glass bar r6 preserved.

The raw r33 executable has an embedded signature; the first private verifier incorrectly compared the unsigned IPA against that signed digest. After verifying the original pinned r33 archive/binary and applying the existing packer's unsign operation, the packaged executable matches byte for byte (one signature command removed). This was a verifier assumption, not an app change. No extra IPA was built. Optional first-frame renderer logging from #44 remains deferred with the r33 executable; the functional Drive and AirPlay fixes ship. Phone acceptance remains pending: Sports play/scroll, completed Drive movie/show cold and warm opens, AirPlay picture/audio/captions and forward/back seek.

Evidence: [sports validation](../reports/sports-playback-validation.json). Native compile 43911296606 / host evidence 43907784636; immutable r65 publisher 43912960249. Local/CI validation includes 170 Python suites (2,483 tests with targeted final retests), five real Foundation tests, native conversion/seek/cancel/caption checks, six matching converted A/V segments, 768 frames and exact copied picture packets. Desktop portrait scrolling/live-provider behavior was not established; no phone performance or universal provider availability claim.

## Sports playback repair and combined build — 2026-11-16

Owner build 557 log confirms an asynchronous Jet play request returned True and Live Now passed it to Player.play; ResolveURL was installed but absent from the script import path; failed extractor resolution could pass a webpage to Kodi. Load ResolveURL's declared dependency graph, accept only actual playback strings at the page boundary, and reject unresolved links. Forced refresh now joins an active collection, with a process-wide file lock preventing simultaneous interpreter scans. Keep existing results during refresh and avoid rewriting unchanged page properties. Provider outages in the log remain upstream failures; these changes cannot guarantee their availability or phone frame rate.

All 14 sports suites pass (179 tests). Seven focused regression cases cover dependency loading, the asynchronous acknowledgement, refresh joining and failed/successful link resolution. Existing mock window failures exposed the need to cache previous properties within each page; corrected and all suites rerun. Owner also approved review/merge of PR #44 and one combined testing IPA. PR #44 merged as 9b276e7 after its 265 Python tests and project check passed. Next: integrate newer sports/subtitle source with main, run native candidate CI, verify/pin its framework, then package and verify the IPA. Actual iPhone playback/scrolling/AirPlay checks remain pending.

## Build 544 log (owner, 2026-11-16): sports discovery skipped, AirPlay slow starts, banner bar — 2026-11-16

Sports showed "Can't load" as expected (no adapter yet) and the discovery walk did not run: build 538's empty result blocked it for 12 hours (ISSUE-352, fixed:
retry after 10 minutes). AirPlay played everything. Starts took 5.5 s (Naruto, on the phone), 10.5 s (Phony 1080p), 25.5 s and 28.5 s (4K HEVC from Drive):
the cost is the keyframe scan of a prepared file with no saved scan (12-14 s, saved after the first cast) plus cold Drive reads of the first segments (7-9 s).
The banner's bar now moves the whole time (ISSUE-353). Not done: scanning the existing prepared library in the background (needs a native AirPlay change
and a new framework tag) and faster first-segment reads from Drive (native). Phone results pending.

## Sports: ChatGPT's Upcoming, game page and Leagues merged with the stack; league page added — 2026-11-16

Branch `claude/sports-full` = the sports stack + The Loop/Crew bundling (DEC-058) + ChatGPT's pages (`codex/sports-upcoming-leagues`). Conflicts were only
list unions (PAGES, portrait loads/files, workflow, docs). Review: the pages follow the contract and the sample provider; all sports suites pass;
Upcoming and Leagues were rendered in the desktop Kodi rig (sample data) and match boards 10 and 16. A league's page (`sports_league.py`) opens Live Now
on the league's chip when it has a live game, else Upcoming on it (both pages already filter). Phone results pending.

## Sports: Loop family and The Crew bundled; PR #32 merged; build 538 checked — 2026-11-15

Build 538 (commit 4961d11, pre-release) showed on the phone that The Loop add-ons were not installed (`Unable to find plugin`, ISSUE-350 notes the
10-minute build limit that also hit it; now 25 minutes). PR #32 (movie/TV backup providers) was merged by the owner's instruction after review. It
contained a syntax error in `service.py` (ISSUE-351, PR #42 fixes it, not merged). DEC-058: The Loop family and The Crew are the sports providers; the
Loop packages are pinned in the provider source lock (fetched as Kodi, owner allowed). Host checks only. The Loop's tree could not be read in the
desktop rig because the sandbox network does not reach its servers; `KODI_RIG_NETWORK=1 kodi_rig.py start` keeps the proxy for such checks. Phone
results pending: next IPA build (owner's OK needed) will log The Loop's and The Crew's menus for the adapter.

## Sports: merging and The Loop discovery — 2026-11-15

`sports_merge.py` combines several add-ons' answers into the contract's games (DEC-055: one game, one line per distinct stream with "Also on …",
Best / Also good). `sports_loop.py` is The Loop's provider, step 1: it has no adapter yet (its code is not in this project and its listings are not
guessed), so every page shows its can't-load state, and it lists the Loop add-ons' menu folders once every 12 hours (folders only, bounded) into
`sports-discovery.json` and `kodi.log` for the adapter to be written from. Status and next step: [design/sports-loop-integration.md](design/sports-loop-integration.md).

## Sports page 2 coded: Live Now — 2026-11-15

`Library › Sports › Live Now` opens `IOSSportsLive.xml` (`sports_live_page.py`, filled by `sports_live.py`), approved boards 6-9 (option B): league chips,
then one card per live game (closest to its end first) with the league label, the clock, both teams and scores, and the game's sources under it
(best first, "Also on …", Best / Also good), a tap on a source plays it at once; nothing-live and can't-load pages. Checked in the **desktop Kodi rig**
against the boards (the list, the NBA chip, a tap on a source, nothing live, can't load); not yet on the iPhone. Capacity: 12 cards and 4 sources
a card (the rest is behind the chips and a "N more games not shown" line); chips wrap to up to three rows. `sports_provider.play` hands a real source's
`play` path to Kodi's player; the sample provider only logs.

## Sports page 1 coded: Library › Sports and the landing page — 2026-11-15

`Library › Sports` (between TV Shows and Favourites) opens `IOSSports.xml` (`sports_page.py`, filled by `sports.py`): back, refresh, "Sports" with
"Updated just now", the Live Now / Upcoming / Leagues tiles and the Finished today row, plus the updating, nothing-live and can't-load states, as
approved board 2 of [sports-approved-pages.html](design/sports-approved-pages.html). Checked in the **desktop Kodi rig** against the board (live,
nothing live, can't load, the Library row, a tile tap and refresh); not yet on the iPhone. The tiles open Live Now, Upcoming and Leagues only once
those pages exist (an unknown RunScript name would run the recovery script, so the tile says it is coming). Sample data is opt-in
(`KODI_IOS_SPORTS=sample` in the rig); with no setting the page says it can't load until The Loop's provider lands.

## Sports › Leagues: boards 16–17 and 20 — 2026-11-15

Implemented the Leagues list, scrolled view and unavailable-provider state. `order_leagues` and `league_detail`
supply ordering and wording; live fragments are red, empty leagues say Nothing coming up, and long names wrap.
The sample therefore places live UCL before EPL, following the contract rather than the static mockup order.
See Leagues now opens this page with the same provider/clock. League rows log their destination and call the
separately owned league route only when its file and route registration both exist. Boards 18–19 remain separate.

Evidence: approved HTML rendered in Chromium and compared with desktop Kodi 21.3 at 603 × 1167. Checked top and
scrolled list, complete UEFA name and an extended long-name fixture, the error layout, repeated failure and retry
recovery and Upcoming → See Leagues → Back navigation. The final Motorsport row clears the fixed fallback tab bar. Screenshots remain outside Git. No iPhone,
native-bar, real-provider or playback result is claimed. Reused existing fonts, badge textures and state art.
Twelve new cases in `scripts/test_sports_leagues.py` are listed in import-review; the Upcoming state test now
checks its live Leagues callback. All 139 listed scripts pass against the combined PR/base tree; project and UI guidance checks pass before commit.

## Sports › Upcoming: empty and error states, boards 14–15 — 2026-11-15

Built the approved calendar empty state with Updated just now, No games coming up, Nothing is scheduled yet and
See Leagues; the warning state has Not updated, Can’t load games right now, the approved two-line explanation and
Try again. Empty results hide all chips and stale rows. Errors survive timer redraws and retries; a successful
refresh restores the list, and cached data remains visible when a refresh fails (ISSUE-335). See Leagues currently
logs the pending route; the Leagues page and its navigation are the next separate piece of work.

The 20 pt state headline uses the existing Inter Bold asset at 54 units: the adjacent existing sizes are 17 and
22 pt. Runtime-generated outline calendar/warning masks reproduce the approved symbols; Fuse's available versions
are filled. Body and buttons reuse the existing fonts, surfaces and primary-pill helper. No artwork is committed.
The rig pass corrected translucent circle scaling and explicit description-line spacing (ISSUE-336).

Evidence: Chromium mockups compared with desktop Kodi 21.3 at 603 × 1167. Checked both layouts; the error screen
using the updated base's normal, unavailable provider door (no implicit sample data); a 31-second timer advance;
repeated failed retry; successful retry with an explicitly injected test provider; empty → refresh → six games;
Back; visible button focus; and the pending See Leagues log. Screenshots stay outside Git. The rig uses the fallback
tab bar; iPhone, native-bar and real-provider/playback results remain unverified.

Validation: thirteen cases in `scripts/test_sports_upcoming_states.py`, listed in import-review, plus the existing
Upcoming/game suites. All 138 listed scripts pass against the current combined PR/base tree; the affected suites
also pass after the final visual adjustments. Project and UI guidance checks pass in both checkouts.

## Sports: updated provider snapshot contract — 2026-11-15

The base branch advanced after the local checks: sample data is now opt-in, and Sample hands out independent
copies. GitHub caught one test fixture that had assumed mutable provider records (ISSUE-334). The fixture now
supplies the next snapshot explicitly. All 137 listed scripts pass against the PR's combined tree with the
updated base, and the feature checkout's game-page tests pass. The UI continues to use the same public provider
door. GitHub's review check passed after the fixture correction. No sample fallback is added to the application.

## Sports › A game's page: boards 12–13 implemented — 2026-11-15

Upcoming rows now open `IOSSportsGame.xml` with the same game, provider and clock. The card shows the league code,
start status, time/day and both teams. Crests use the provider's runtime image, with code-in-circle fallbacks for
the sample's empty crests. Sources are ranked Best, Also good, then the remaining provider order; tapping any part
of a source row calls `sports_provider.play` with the original source and opaque play value. Board 13 keeps the
same card and shows the approved no-sources message. Fetching and refresh run behind the cached card; errors go
to the log with plain recovery wording on screen when no game is available. Back keeps the Upcoming league filter
and focus (ISSUE-331); long source descriptions grow their rows (ISSUE-332), and two-digit start hours fit in full
between the crests (ISSUE-333).

Evidence: compared the approved HTML in Chromium with both actual windows in desktop Kodi 21.3 at 603 × 1167,
using sample data and a fixed sample clock. Checked board 12, board 13, refresh, both sample source taps through
the play door, Upcoming → NBA game → Back, and long team/source wrapping. Borussia Mönchengladbach, Brighton &
Hove Albion, Golden State Warriors and the long source fixture display completely. The game's board uses UCL,
not the full league name; UEFA Champions League belongs to the later Leagues page. No new artwork is committed.
The rig isolates Sports windows from background add-on services and uses the Kodi fallback tab bar. Screenshots
remain outside Git; this is not iPhone, native-bar, live-provider, real-crest or actual-stream playback evidence.
The sample play door only logs, as specified in the brief. Boards 14–15 and the Leagues pages remain pending.

Validation: thirteen new cases in `scripts/test_sports_game.py` (listed in import-review), two new shared-rule cases
in `test_sports_model.py`, and a returning-window check in `test_sports_upcoming.py`. All 137 listed scripts and the
project/UI guidance checks pass before commit. The preceding board-11 commit also passed all 136 scripts then listed.

## Sports › Upcoming: board 11 scrolled view — 2026-11-15

Verified the remaining day groups in desktop Kodi 21.3 against approved board 11. The list now leaves enough room
below the final day to reach the board's scrolled position (ISSUE-330). Tomorrow's two games and the last day's
Manchester City / Brighton & Hove Albion row remain complete and clear of the fixed fallback tab bar. The header
and the owner's six wrapped league chips scroll with the list. Checked wheel scrolling and the list's Last Page
action using the same fixed sample clock as board 10. Screenshots remain outside Git; iPhone scrolling is pending.
The shared Upcoming fixture and XML checks in `test_sports_upcoming.py` still cover all six games and three days.
The game's page follows in its own commit.

## Sports › Upcoming: board 10 implemented — 2026-11-15

`RunScript(service.kodi.ios.bootstrap,sports_upcoming)` opens the Upcoming list with the shared Sports provider and
model helpers: day groups, start times, countdowns, sources, league filters and background refresh. The owner's
clarification keeps `league_codes` order (All, EPL, LIGA, NBA, NFL, NHL for the sample), wrapping onto a second row.
Rows grow for long team names. Game taps currently log the stable game ID; the game's page is the next separate
commit after the owner's board-10 review. See Leagues is also a temporary logged action until that page is built.

Evidence: compared the approved HTML in Chromium with the actual window in a desktop Kodi 21.3 rig at 603 × 1167,
using the provider's sample data and a fixed sample clock. Checked the six wrapped chips, NBA filtering, refresh,
game-row tap logging, Back, and full wrapping of Borussia Mönchengladbach, Brighton & Hove Albion and Golden State
Warriors. Upcoming displays the contract's short league code (UCL), rather than the full UEFA Champions League
name. The header, cards, spacing and text follow board 10; the extra chip row is the owner's approved difference.
Screenshots remain outside Git. The rig uses Kodi's fallback tab bar and has no iPhone safe-area/status-bar proof.
No iPhone result is claimed. Board 11's scrolled view and boards 14–15's empty/error layouts remain for review;
their initial state projections are covered by tests, not a visual approval. No real sports add-on was called.

Validation: `scripts/test_sports_upcoming.py` covers seven projection, XML and asynchronous-controller cases and is
listed in import-review. Project and UI guidance checks pass; all 136 listed scripts pass after correcting the
stop-aware timer regression recorded in ISSUE-329 and rerunning its affected checks.

## Sports: every page approved; the work is split (DEC-057) — 2026-11-15

The owner approved Leagues option A, live-first order and the empty league page: all pages of the section are approved
([docs/design/sports-approved-pages.html](design/sports-approved-pages.html)). Claude wrote the data contract (`sports_model.py`,
`sports_provider.py`, `scripts/test_sports_model.py`) and codes The Loop provider, the landing, Live Now and a league's page; ChatGPT codes
Upcoming, a game's page and Leagues from [design/sports-chatgpt-brief.md](design/sports-chatgpt-brief.md), and Claude reviews and fixes
them. Each page is checked in the desktop Kodi rig, then on the iPhone.

## Sports › Upcoming: option A approved — 2026-11-15

The owner chose option A (a compact list by day, soonest first) and that a tap opens the game's page (DEC-056). The approved boards are
in [docs/design/sports-approved-pages.html](design/sports-approved-pages.html); the options are in
[sports-upcoming-mockups.html](design/sports-upcoming-mockups.html). Mockups only; no app code.

## Sports › Live Now: option B approved — 2026-11-15

The owner chose option B ("I like B"): one card per live game with its sources under it, the game closest to its end first,
a tap on a source plays it at once; all four add-ons feed it and duplicate streams are merged (DEC-055). The approved boards are
in [docs/design/sports-approved-pages.html](design/sports-approved-pages.html); the options are in
[sports-live-now-mockups.html](design/sports-live-now-mockups.html). Mockups only; no app code. Next: Upcoming, then Leagues.

## Sports: landing page approved (option A) — 2026-11-15

The owner approved option A (tiles) and its can't-load state after viewing the mockups on the iPhone ("these are money").
Recorded as DEC-054 and in [docs/design/sports-approved-pages.html](design/sports-approved-pages.html), which gains one
page per round (next: Live Now, Upcoming, Leagues, a league, a game). Still mockups only; no app code. PR #33 holds the
round-1 options.
Owner: all sports add-ons will feed Sports eventually; ChatGPT codes the foundation. What the landing page needs from it:
[design/sports-landing-data.md](design/sports-landing-data.md).

## Sports: landing page mockups, round 1 — 2026-11-15

Mockups only, nothing built: [docs/design/sports-landing-mockups.html](design/sports-landing-mockups.html) (evidence class:
mockup). Library gets a **Sports** row between TV Shows and Favourites; it opens a landing page with three tags (Live Now,
Upcoming, Leagues). Three options for the landing page (A tiles, B grouped rows, C previews), the states of A (nothing
live, updating, can't load) and a map of every page the section needs. The owner's pick and four questions (finished-today
row, which add-ons feed it, tag order) come before the tag pages are designed. Separate PR from #31.

## Build 528: AirPlay r62 + Play on TV banner, speech subtitle check, Roku banner — 2026-11-15

[Testing IPA 528](https://github.com/onlykappa/Kodi-Ios/releases/download/build-528/Kodi-iOS-Customized-Touch-r10.ipa)
(commit 4b98b12, PR #31 unmerged; IPA sha256 07f2c97d…0a5b). AirPlay r62 (ISSUE-343 TV subtitles in sync and single,
ISSUE-346 keyframe scan saved while preparing, ISSUE-347 on-device speech check; host tests green; the framework in
the IPA is byte-identical to the pinned r62), ISSUE-341, 342, 344, 345, 348, 349. All workflow Python suites passed;
banner, problem sheet and Roku banner checked in the desktop Kodi rig. Phone results pending.

## Build 513: AirPlay r61 + subtitle, Umbrella, Favourites and show-page fixes — 2026-11-15

[Testing IPA 513](https://github.com/onlykappa/Kodi-Ios/releases/download/build-513/Kodi-iOS-Customized-Touch-r10.ipa)
(commit e9634c2, PR #31 unmerged; IPA sha256 7993d7b0…5f01). AirPlay r61 (ISSUE-335, 336, 337; host tests green),
ISSUE-333, 334, 338, 339, 340. 136 Python suites passed; season row and Favourites picker checked in the desktop
Kodi rig. Phone results pending. Next steps and rules: [archive/HANDOFF-PR31.md](archive/HANDOFF-PR31.md).

## Subtitles drawer + hold menu coded, not pushed — 2026-11-16

Branch `claude/subtitles-drawer` (local only, owner asked not to push yet). `pages.track_menu` draws the subtitles drawer (own list 9312, Timing 9405/9406,
hold menu 9601/9602, removal question 9611/9612); `tracks.py` runs Find another (searches the held track's language) and Remove; `track_menu.py` has the
rows and wording. Tests: `test_subtitle_hold.py` (15, real controller on a fake Kodi), `test_track_menu.py`. Rendered in the desktop Kodi rig at 2340x1080
(tracks, hold, remove question, More, results): evidence class desktop Kodi rig, not device. The rig has no player, so the flows were not run against real
playback. Release names in results are shortened to fit two lines (DEC-050).
## Drive startup and audio-only AirPlay — source fixes, device retest pending (2026-11-16)

Build 554/r64 identified from the supplied log; latest published IPA at inspection was 557.
Completed Drive playback queued its first decoded picture 4.168 s after Play; the old 3.2-s
log measured streams ready. Removed optional index cache admission from the player response.
AirPlay delivered audio, but no completed converted video; long storage windows also drove
conversion, and unrelated copied-read I/O produced the Drive diagnosis. Converted picture/audio
now share a separate six-second grid, preserving copied video and selected captions.
265 Python tests, 375 native host checks, new native sparse-window regression and desktop
Kodi 21.2 fixture flows pass; iPhone/TV and Kodi 21.3 portrait acceptance remain pending.
Native pins unchanged; no IPA/release/merge. See [progress](DRIVE-STARTUP-AIRPLAY-PROGRESS.md)
and `reports/drive-startup-airplay-validation.json`. PR #42's startup syntax prerequisite is
included separately; unrelated sports/subtitle branches remain untouched.


## PR #32 — movie/TV fallback providers — ready for draft review

Existing provider stays first; Jacktook, POV/Magneto, mapped Otaku, The Crew and Prism supply backups through the existing picker. 431 Python3.11 tests and17/17 realKodi desktop fixture scenarios pass. See [implementation](PROVIDER-FALLBACK.md), [progress](PROVIDER-FALLBACK-PROGRESS.md) and reports/provider-fallback-validation.json. Live accounts/iPhone/AirPlay remain unverified; noIPA or merge.

## Build 502: one IPA with everything from the build-486 feedback — 2026-11-15

[Testing IPA 502](https://github.com/onlykappa/Kodi-Ios/releases/download/build-502/Kodi-iOS-Customized-Touch-r10.ipa)
(commit e9d93ac, PR #28 unmerged; IPA sha256 6df332e1…8498). Kodi r33 (ISSUE-316 smooth long pages; executable
091eb4a4…1435 checked at build) and AirPlay r58 (ISSUE-326; framework zip 1bff47f3…fc331, segment and empty-cue code
present in the IPA's binary). Also: Favourites manager (ISSUE-325), Continue Watching per show (ISSUE-330), Next
Episode (ISSUE-331), shorter Settings › Library (ISSUE-329), quiet Drive proxy hang-ups (ISSUE-327), Continue Watching
entry fix (ISSUE-328). Publishing needed a workaround (ISSUE-332). 134 Python suites and the AirPlay host tests passed;
the Library page was checked in the desktop Kodi rig. Phone results pending.

## Umbrella build 473 never-opening repair — 2026-11-14

ISSUE-303 fix published as `2f447c7` in PR #28. [Testing IPA 475](https://github.com/onlykappa/Kodi-Ios/releases/download/build-475/Kodi-iOS-Customized-Touch-r10.ipa) is ready: 125 focused host tests plus the full Python 3.11 CI suite pass. Download digest, ZIP integrity, packaged source and framework pins verified. Cache admission requires complete opening probes within a shared five-second budget; failed probes cancel and preserve direct playback. Phone retest pending; PR remains unmerged. Full evidence: [UMBRELLA-473-PROGRESS.md](UMBRELLA-473-PROGRESS.md).

## Favourites import + anticipated-episodes bell — coded, host-tested — 2026-11-14

Owner approved the mockups (DEC-053) and asked for the code. Draft PR #29. Library gets a Favourites row; Favourites has Import a List
(paste or text file; names only, "(3)" = watch count, "//" splits; TMDb matching with duplicates / questions / not-found report), sort
by list/year/name/list name/date added, rank and 3× badges, Continue Watching for a stopped movie. The show page has a bare bell (top
right, only with an upcoming episode) opening Alert me / Add to downloads switches per show; the season Download sheet is two rows;
alerts work with automatic downloads off. 53 new host tests pass (import, flow, bell); test_episode_watch updated for the removed
"Follow new episodes" row; existing portrait/pages/settings/choice-sheet suites pass. test_build193_pages has one error that also fails
on the base commit (Monitor.abortRequested in a landscape AirPlay test), unrelated. **Not seen in Kodi or on the phone:** see
[docs/FAVOURITES-IMPORT-BELL-RIG.md](FAVOURITES-IMPORT-BELL-RIG.md) for the rig checklist and known differences from the mockups. No IPA,
release or merge.

## PR #19 — 1A.3 fragment-index cache — 2026-11-12

Owner narrowed the remaining work to one item at a time, starting with 1A.3. The Drive proxy now saves only
validated mfra bytes in the private profile, bounded to 2 MiB per index / 8 MiB total / 64 entries. HEAD/front
opens check live Drive ID, checksum, size, version and modification time; changed identity invalidates old data.
The existing player tail read populates the cache; subsequent index ranges use local bytes, also after restart.
Metadata failure, corrupt cache or full/read-only storage leaves normal streaming available. Diagnostics log
safe byte counts without file IDs or credentials. 55 focused tests pass (22 new); project check passes.
Source repair only: phone timings pending; no IPA, native release/pin or merge. Movies/TV preloading retained
per owner choice. Other open speed/reliability items remain in PERFORMANCE-COVERAGE.md.

## PR #19 review fixes committed separately — 2026-11-12

Owner requested source fixes and individual commits, then chose Media Assistant to preserve 4K when a Roku
AirPlay receiver needs H.264. Work is on claude/performance-roadmap (PR #19), with [skip ci] source pushes.
- 8baacad: ISSUE-171 real rejected-token renewal, concurrent reuse and existing backoff preserved.
- f048abb: ISSUE-172 bounded Drive HEAD probes; ignored Range cannot load the movie into memory.
- dd5c996: ISSUE-173 bounded season source discovery and active HTTP cancellation; strict-quality retries retained.
- ISSUE-174: matched-Roku Media Assistant fallback with native copy-only serving, no silent picture downgrade,
  resume-position handoff, cancellation and phone recovery. Compiled host recommendations: 41 checks, 0 failures.
  Focused Python suites total 297 passing cases. Project/UI guidance/shell checks pass.
Current native pins remain Kodi r30 / AirPlay r46. The fourth repair is capability gated until a new framework
with kodi_airplay_serve_copy is built, verified and pinned. Kodi r31's existing staged improvements also await
verified binary delivery. No native/IPA workflow, release or main merge performed. Device/TV and visual acceptance,
AirPlay captions and continuous-hour playback remain unproven. See ISSUE-171–174 and PERFORMANCE-PROGRESS.md.

## Verified test IPA 229 delivered — 2026-11-11

[Download IPA 229](https://github.com/onlykappa/Kodi-Ios/releases/download/build-229/Kodi-iOS-Customized-Touch-r10.ipa).
Source c26971ec2d3f3b0562dd862d29ec025ee6d53127; run 43035125470. IPA sha256
ad62361857711bdafcbd47e8c726a1d708f420838455ff0ee70912b4a01bbf9a matches the release digest; ZIP integrity passes;
build.json 229 / c26971e. AirPlay r46 (candidate run 42965789430, host suite green; framework in the IPA equals the
release), Kodi r30 (equals the release after signature removal), glassbar r6. Adds ISSUE-165: MKV audio seeks by the
video index, Wi-Fi checked for 5 s, season menus restyled (board 3, rig-checked). 105 local suites pass.
Builds 227/228 were pull-request runs (cancelled / failed test fake) and are not deliveries. Device results pending.

## Verified test IPA 226 delivered — 2026-11-11

[Download IPA 226](https://github.com/onlykappa/Kodi-Ios/releases/download/build-226/Kodi-iOS-Customized-Touch-r10.ipa).
Source 78041117ce833deb5874c7b20c2c403d3fd3b526; run 42957128306. IPA sha256
9f04487dd19e86e69734d7e45c5d9b6e23ae3b47f4de45e44d48d34e0b481943 matches the release digest; ZIP integrity passes;
build.json 226 / 7804111. Kodi r30 (run 42953009766; IPA executable equals the r30 release after signature removal),
AirPlay r45 (run 42955579547; framework binary in the IPA equals the release; exports health and startup_budget),
glassbar r6. Contains ISSUE-160 settings redesign, 161 AirPlay exports, 162 native keyboard, 163 AirPlay start speed,
164 upload lanes/pieces. Build 225 was a pull-request run on the old pins and is not the delivery.
Device results pending; nothing here is proven on the phone.

## Verified test IPA 224 delivered — 2026-11-11

[Download IPA 224](https://github.com/onlykappa/Kodi-Ios/releases/download/build-224/Kodi-iOS-Customized-Touch-r10.ipa).
Source f410a83b91ad587459bdc72eadee687f1dec9cec; run 42944518367. IPA sha256
df2f152c457e8ea528e6cc80cfc8d507dba5fc2c89cd4288b3ca49f9723c54bc matches the release digest; build.json 224 / f410a83;
Kodi r29 (executable sha256 070b0baf…, re-checked after download), AirPlay r44, glassbar r6.
Fixes ISSUE-158 (uploads left paused after AirPlay's Pause and retry: lifted after AirPlay, old pauses lifted once,
"Downloads are paused" card with Resume) and ISSUE-159 (Kodi r29 Browse for subtitle guard). Includes d058ca2 (season
packs, quality coverage, visible paused queue), the Subtitles / Audio menus with Download and apply (Podnapisi; not
yet tried against the real site) and the settings label / footer fixes. The Settings redesign is not in it.
Device acceptance pending; no owner account or media accessed.

## Source handoff to PR #16; IPA held — 2026-11-11 UTC

Owner requests committing completed work now and leaving unfinished work out for another agent. Branch:
`claude/trusting-euler-kgug98`. Included: source-derived full-season quality selection, exact-quality pending opening
retries, real queue receipts, visible paused/pre-transfer jobs, local queue rereads on Refresh, explicit resume/keep
queued choices, stable job identity, Queue paging controls and deduplication, and the native subtitle Browse HTTP
start-path guard. Existing UI helpers/tokens reused; UI policy/HIG followed. No IPA/workflow dispatch or main merge.

Real desktop Kodi 21.3 checks: unavailable 4K hidden; 1080p queues two of three episodes; selecting 4K from mixed
sources queues only its available episode and retains the others in 4K. Five paused jobs appear despite an idle
published model. Browse freeze reproduced with a 25-second HTTP folder; compiled guard opens the browser without
requesting that parent. Full native patch applies to pinned upstream. Related Python/controller/XML checks and 46
actual C++ seek scenarios pass; receipt: reports/season-source-queue-checks.json. Native iOS pins remain r28/r44;
next IPA requires a rebuilt/verified Kodi executable to include the Browse guard. Phone/provider/Roku acceptance
and final paging/action smoke tests remain pending.

Left out: unfinished Phony empty-show UI. The downloaded grid lists folders, so a poster does not prove completed
episodes; source queue/status repairs are included, but the separate empty-page redesign was excluded. A local WIP
patch is saved outside Git. AirPlay captions and the five-second Media Assistant/Umbrella stall need matching TV
session logs; no repair claimed. See docs/archive/REVIEW-HANDOFF-PR16.md for included/remaining work and test limitations.


## In progress: season quality availability and missing paused queues — 2026-11-11 UTC

Owner holds the IPA (DEC-035). ISSUE-152: real packs only, otherwise inspect aired episode sources and offer actual
available qualities with coverage; exact chosen quality, real queue receipts and explicit pending opening retries.
ISSUE-153: logs prove a saved new movie job while uploads remained paused; missing pre-transfer rows, omitted Drive
queue rows, hidden Queue access and its three-row limit repaired. Refresh rereads durable jobs/pause state locally;
published native progress/reorder freshness is preserved. Existing dialogs/rows/tokens only, UI policy/HIG read.
Focused picker/redirect/save/retry/controller tests pass; expanded tests and desktop Kodi 21.3 rig checks running.
No new IPA, native build dispatch, pin update or main merge. Native r28/r44 remain delivered in IPA 223.

Owner corrects subtitle report: Download subtitle and phone captions work. Browse opens FileBrowser.xml then Kodi
stops handling taps while background diagnostics continue (ISSUE-154). Remote initial-directory enumeration is a
candidate, not a proven stack-level root cause. Reported Media Assistant five-second stall and AirPlay captions
need matching TV-session evidence; requested the post-test log and subtitle-enable timing. Do not mark them fixed.
Private logs and rig images remain outside Git; initial verification/setup failures retained in ISSUES.

## Verified test IPA 223 delivered — 2026-11-10

[Download IPA 223](https://github.com/onlykappa/Kodi-Ios/releases/download/build-223/Kodi-iOS-Customized-Touch-r10.ipa).
Owner-approved source f6b40982b97c8d67976e748e98381cfe7fd03759; successful run 42887751497. Includes all three
playback recommendations, downloaded-movie Continue from/Start from beginning, and the earlier startup/automatic
new-episode source checkpoint. Kodi r28 and AirPlay r44 are rebuilt, verified and pinned; this includes the native
repairs, rather than repackaging old r26/r43 binaries. Failed 222 stopped at an old test pin and was never delivered.

Seek target survives unrelated pointer events/progress polling until observed landing or a bounded timeout,
including fractional baseline cases. Subtitle work is retained/cached on an independent reader; unfinished/failed
cues are retryable rather than blank successful captions. Safe native/player/source/receiver snapshots retain
unexpected/early ends and stalls locally and in log export. Downloaded movies reuse shared history/bookmarks,
offer Continue from or Start from beginning, record uncached media without inventing provider IDs, preserve
provider choices, protect opening/handoff progress and save actual TV time. Existing saved progress is reused;
progress that old versions never recorded cannot be reconstructed. Existing Kodi controls/select menu only.

Final IPA CI passes 62 Python suites / 1094 tests and 46 actual slider/gesture/info-refresh scenarios. Native CI
passes 3336 checks plus end-to-end conversion; full local native suite passes 3252 checks with the documented
host font. Downloaded IPA is 620,552,475 bytes; SHA256
03a48d7e72560de5e03f1d0690e7d44fb210584fd78b1c374c3358930666366a. ZIP/asset digest, exact independently verified
r28/r44 binaries after signature removal, new native exports, 22 source helpers, 21 matching Python 3.11 hashes and
154 unsigned/unencrypted ARM64 images verified. Native artifact/release/upstream/source/patch provenance recorded.
Receipts: reports/playback-retention-delivery.json and reports/playback-retention-checks.json. PR #16 updated;
main remains unchanged. No owner media/account accessed. UI policy/HIG followed; actual iPhone/Roku/provider/new-
episode and visual acceptance remain pending. Historical continuous-hour stop cause remains unknown; this update
adds retained stop evidence. Install as an update, then test saved library resume/restart, seek landing, captions
and AirPlay on the receiver. Existing roadmap acceptance counts remain unchanged.

## Code ready, IPA held: AirPlay startup and followed episodes — 2026-11-10

Owner requests the AirPlay repair/diagnostics and automatic downloads for newly aired episodes, checking on app
opening rather than continuously; explicitly holds IPA publication. ISSUE-149 / ISSUE-150 / DEC-033 record scope.
AirPlay source now uses a shared 100-second native startup deadline measured from reservation, with a 5-second
controller grace advertised by a new optional native API. Legacy frameworks retain their 60-second controller
behavior. Initial video/audio priming runs in parallel at the actual resume segment, reuses that segment's init,
and no longer speculatively produces segment zero. Logs separate source codec/profile/depth, audio open/seek/scan,
HTTP/cache timings, cancellation/deadline evidence and background pause state without source URLs or credentials.

Confirmed TV downloads enroll their canonical show ID and chosen source preferences. A bounded opening/foreground
pass reads fresh show/season dates, skips future/undated/special/old episodes, checks existing Drive/phone files and
queue jobs, and uses the existing Elementum → AllDebrid → Drive route for new episodes. Failed sources retry on
later eligible openings; cancellations are respected. Request IDs prevent stale/background choices from becoming
manual dialogs or a different episode. Queue writes serialize deduplication and distinguish seasons of one pack.
Library settings has an automatic-download switch; the existing season menu offers Follow new episodes only for
already downloaded shows. The Apple UI policy and routed project/HIG guidance were followed; existing controls
only. No available desktop Kodi binary was found; visual/device acceptance remains pending.

Host verification: 32 Python suites / 742 tests and 211 native checks pass; project/UI/diff checks pass.
Evidence and retained test failures/retests: reports/airplay-opening-episodes-checks.json. Native streaming,
startup, cancellation and seeking checks pass against generated media; calendar/provider selection and actual
queue integration are exercised with synthetic dependencies. No owner account/media accessed. No native iPhone
framework, IPA, workflow dispatch, release, push or main merge is part of this checkpoint. Pins remain verified
Kodi r26/AirPlay r43. Before an eventual IPA, rebuild/verify/pin the changed AirPlay framework so these native
repairs are actually included. Real iPhone/Roku/provider and future-episode acceptance remain pending. ISSUE-147
seek intent/captions/continuous-hour failure remains separate and unrepaired; roadmap acceptance counts unchanged.

## Verified test IPA 221 delivered — 2026-11-10

[Download IPA 221](https://github.com/onlykappa/Kodi-Ios/releases/download/build-221/Kodi-iOS-Customized-Touch-r10.ipa).
Source fcae63e0f3dc83a8fb537cbea4d863e3ebfc5b29; successful run 42842353113. Supersedes cancelled build 220
(no delivery) after the final active-file/transaction audit-request guard. Refresh now re-inspects every eligible
file for compatibility and faster opening, including cached/prepared files, and queues only missing work.
Supported picture stays at source quality; faster-open preparation copies it. Already fast files stay unchanged.
Umbrella's actual service cache registers on Kodi Home instead of the filesystem Path. See ISSUE-148 / DEC-032.

66 host suites / 1,174 unit tests plus 32 existing slider scenarios pass; all CI stages, including bundle
reapplication/restore, pinned native acquisition, IPA validation and publication, pass. Downloaded IPA is
620,497,669 bytes, SHA256 701e8147920a6c504890c0331b7e5e37cde26a8890925518946254166d4f7838.
ZIP integrity, all 19 relevant source helpers and matching Python 3.11 source hashes, exact verified r26/r43 native
binaries after signature removal and 154 unsigned/unencrypted ARM64 images verified. No native pin change.
Receipts: reports/refresh-layout-cache-delivery.json and reports/refresh-layout-cache-checks.json.

Install as an update, open Library status and press Refresh; allow the full audit to finish. Already fast files
should remain ready; compatible files missing layout work should queue faster opening, without video re-encoding.
Test Umbrella AirPlay and Media Assistant on the actual receiver. UI policy followed; existing fact/status slots
only, with device/visual acceptance pending. No owner account/media accessed. ISSUE-147 seek/subtitle/hour-stop
issues remain separate and unrepaired. Main and roadmap task acceptance counts unchanged.

## Full Refresh audit and Umbrella cache startup repair — 2026-11-10

Owner build-219 log confirms compatible files skip conversion, but faster-open work was also suppressed.
Explicit Refresh now repeats native track inspection and bounded MP4 layout reads for every eligible listed file,
including cached/prepared files. It distinguishes a copy-safe picture from a front-indexed progressive MP4 or a
fragmented MP4 with a completed, valid random-access index. Known v1 fragment layouts still need the v2 repack.
Already fast files stay unchanged; a missing container/index step queues faster opening with the picture copied.
Unsupported picture keeps the conversion path. No complete local movie download is needed for this inspection.
Exact source identity is checked again after inspection. Active native work defers full checks, including when it is the only library file; transaction recovery also
retains the explicit audit request until it can read the resulting file. Newer requests,
owner-kept choices, commit recovery, staging/resume checkpoints and retry delays remain protected.

The same log reports PosixPath.setProperty in media_source_bridge at startup. Both recorded Umbrella attempts
have source_cache=false; one aborts and another exceeds its 45-second pre-TV opening deadline. Registering the
broker through xbmcgui.Window(10000) fixes that concrete wiring defect. Shutdown removes only its own property
and closes its source; a registration failure closes the already-started server. The integration regression
executes the real service setup with a Path home, opens/range-reads its selected source, then checks shutdown.
It fails against the previous service and passes with the repair. This does not establish a Wi-Fi fault or prove
that every provider/receiver combination now plays. Native seek/subtitle/hour-stop ISSUE-147 remains separate.

UI policy/skill followed; existing fact slots distinguish faster opening from picture compatibility, with no
layout/style changes. Actual iPhone/Roku/provider and visual acceptance remain pending. No native pin changes;
no owner Drive/media account access. Host verification and delivery status: reports/refresh-layout-cache-checks.json.
Main and roadmap task counts remain unchanged.

## Supplied old log matches the same short session — 2026-11-10

The new kodi.old.log contains the exact 1,993 lines already reviewed plus 59 shutdown lines (17.764 s). It spans
21:38:48.457–21:44:14.627, still build 217. Kodi starts orderly shutdown at 21:44:10, three minutes after the
captured AirPlay player closed; that shutdown does not explain the earlier playback failure. The added tail has
no crash trace and ends during teardown, not a proven final exit. Continuous-hour playback/stop remains absent.
Seek/subtitle defects remain confirmed; the hour-stop cause remains unknown. See ISSUE-147/report follow-up.
Next occurrence: export before closing/restarting Kodi. Review only; no app changes, new build or main merge.

## New seek/subtitle/AirPlay-stop log reviewed — 2026-11-10

Owner asks to investigate seek release, missing captions and continuous AirPlay stopping after about an hour.
The five-minute log identifies build 217, sharing native r26/r43 with 219. Eight seek releases each block 500 ms;
video after-flush markers reach 7.561 s. Expanded actual-slider/info-refresh host reproduction shows normal 50%
release immediately redraws old 3% while a seek is pending; an intervening mouse event can also make it submit 3%.
The log lacks target/landing/event detail, so exact device-path attribution remains unproven. Earlier 32 r26 cases
omitted those refresh/interleaving paths; no prior device acceptance is retroactively claimed.

Captions are selected, but 32 native subtitle-read failures and 31 successful HTTP responses containing empty
8-byte WEBVTT match the native 1.5-second caption deadline. Failure is masked as a blank successful caption. The
short AirPlay session also shows slow reads/CoreMedia errors, but the owner's continuous-hour stop is not present
in this capture; need kodi.old.log or a capture of that stop. See ISSUE-147 and reports/seek-subtitle-stop-review.json.
Investigation only: no app/native source change, new build, account/media access, or merge. Source repair/device
acceptance remain open; existing build 219 should not be presented as fixing these newly reviewed native defects.

## Build 219: Refresh inspection and streaming recommendations delivered — 2026-11-10

[Download test IPA 219](https://github.com/onlykappa/Kodi-Ios/releases/download/build-219/Kodi-iOS-Customized-Touch-r10.ipa).
Run 42755715794 passed all test, bundle reapplication/restore, native acquisition, IPA build/validation and publication
stages from 2d658de5ede446f9d8170a5c0185b1e5ee3c3efa. Includes compatibility-first originals, explicit Refresh
inspection, adaptive preparation uploads, independent upload/wait progress, and one selected Umbrella/AllDebrid
link renewal. Existing verified Kodi r26 / AirPlay r43 and seek/scheduler repairs are retained.

Downloaded 620,487,865-byte IPA matches release SHA256
a9b36d4ef3c8bcdc66a422ffa8e4c30cb83637125f8d893387e7a3dd47af224b, passes ZIP integrity, and embeds exact
verified native binaries after signature removal. All 18 relevant source helpers and their Python 3.11 source hashes
match; 154 ARM64 images are unsigned/unencrypted. Receipt: reports/refresh-streaming-delivery.json. Source checks:
24 focused suites / 545 tests plus 38 remaining packaging test scripts and all CI gates. Failed build 218 is retained
in ISSUE-146; it produced no IPA. Main and roadmap phase/task counts are unchanged.

Install as an update, open Library status and press Refresh. Allow track inspection to finish; compatible Lanterns
should stay Ready without conversion/upload. Unknown probes defer while an active conversion uses the same native
instance. Test Umbrella AirPlay and Roku Media Assistant separately with captions and seeking. UI policy read,
existing layout/style retained; actual iPhone/Roku/provider and visual acceptance remain pending. No owner media or
Drive account was accessed during these host tests.

## Upload, progress, expired-link recovery and Refresh inspection — 2026-11-10

Packaging checkpoint: build 218 / run 42755096028 stopped before IPA creation on an obsolete AirPlay wording
assertion. Corrected it; all 29 remux/routing tests and all subsequent packaging test scripts pass locally. The
customized-IPA test also passes with the installed Python 3.11 environment configured as in CI. Details and the
failed run are preserved in ISSUE-146/report. No app source/pin change was needed. A new packaging run follows.

Owner authorizes all three recommendations in the build and asks Library status Refresh to read files so a ready
Lanterns episode is not converted again. HTTP preparation uploads now start at 1 MiB, adapt to 1–8 MiB aligned
pieces, and retain the existing 32 MiB producer/resume pieces plus 256 MiB checkpoint window. Every acknowledged
HTTP piece refreshes confirmed-byte/speed evidence. A full failed upload queue cannot hang finalization.

Independent heartbeat carries upload bytes, speed and request age while native progress callbacks are blocked.
Existing UI slots say Checking compatibility, Uploading to Google Drive or Waiting for Drive as appropriate;
explicit pauses and verification stages remain authoritative. No layout/style changes; UI policy read.

Refresh requests native track inspection of unknown streamed files before conversion is queued. Exact unchanged
Drive identities reuse saved compatibility after restart; changed files are inspected again. Prepared originals
stay ready, unknown/failed inspections are never labeled ready, and owner-kept/committing files are protected.
Beside an active conversion, metadata/cached decisions update immediately and native inspection waits for idle;
newer/manual requests survive automatic checks and an older scan finishing.

Umbrella/AllDebrid remembers only the selected unlock link in RAM. The existing foreground cache renews that same
file once on HTTP 401/403/404/410 with the existing account; no new scrape/torrent/download. Concurrent readers
share one renewal, provider headers persist, and changed filename/size/range totals are refused. The guarded hook
was compiled and executed against current public upstream code; unknown versions stay untouched.

Validation: 24 focused suites / 545 tests pass, including refresh/compatibility 21, transfer efficiency 9, selected
link recovery 13, cloud transactions 26 and existing resume/scheduler/casting/status tests. Project scanner and UI
guidance pass. Unchanged real native host bridge yields the same first video-segment hash in all modes: direct
8 requests / 1.255 s; cache 3 / 0.378 s; simulated expired link 4 / 0.511 s with exactly one API renewal. Generated
fixture and mocked unlock API/local HTTP only; no owner media/account access. Host timing is not a Roku/device pass.
Evidence: reports/refresh-streaming-checks.json; failures and fixes: ISSUE-146. Verified Kodi r26/AirPlay r43 pins
are reused. Updated test IPA packaging follows for the owner's requested retest; no main merge. Visual and actual
iPhone/Roku/AllDebrid acceptance remain pending. Previous build 217 does not contain these latest changes.

## Compatibility-first preparation and separate Umbrella cache repair — 2026-11-10

Owner asks to avoid unnecessary conversion, keeping the working Elementum/Drive workflow, and identifies
Umbrella AirPlay as a separate bug. Native inspection now skips background conversion/upload for copy-safe
H.264/HEVC, keeping the original Drive file and exact-source local readiness. Container/audio adaptation remains
on demand during playback. Already prepared files no longer get optional automatic repacks. Unknown/unsupported
video retains preparation, original protection, resumable commit recovery and owner-kept choices.

The latest Umbrella log fails at the 45-second source-opening deadline, with 43.045 seconds in index inspection,
before TV handoff. Remote MKV/AVI/WebM now reuse Drive's byte-range engine through a service-owned foreground
cache (2 MiB blocks, 32 MiB retained cache, no background throttle, original provider headers, no Drive OAuth).
Successful AirPlay/Media Assistant handoff retains it after the UI interpreter exits; failed/cancelled startup closes
it. Existing loopback Drive/Elementum, MP4 and HLS paths retain their routes. This is a repair candidate, not proof
of device/provider/receiver success. Native host test with a generated MKV and 150 ms request delay produced an
identical 467,251-byte first video segment: direct 7 requests / 1.080 s; cache 3 requests / 0.335 s. Counts/timing can
vary with concurrent read-ahead. No owner's media URL or account was accessed.

Validation: 17 focused suites / 442 tests, UI guidance and project checks pass. Test failures and the newly caught
cache lifetime bug are preserved in ISSUE-145. Report: reports/compatibility-filter-review.json. Existing status
wording now says Checking compatibility and Ready to stream; UI policy read, layout/style unchanged. Visual and
iPhone/Roku acceptance remain pending; desktop rig binary is absent and was not rebuilt. No new native binaries,
IPA publication or main merge in this source change. Next: owner device retest using an authorized updated IPA;
verify existing compatible queue drains without Drive uploads, then test Umbrella AirPlay/Media Assistant separately.

## Build 217 conversion stall review — 2026-11-10

New device log confirms automatic recovery of the saved conversion pause and pending starts. Conversion runs
and advances to 7.519% (displayed as 8%), while 32 MiB Drive uploads take 121–146 s at 0.22–0.26 MiB/s. A
successful acknowledgement occurs eighteen seconds before the log ends. This is slow ongoing work with long
backpressure stalls; no permanent app freeze is established. The separate conversion uploader still uses fixed
32 MiB pieces, and its upload waits do not independently update the progress/speed UI. See ISSUE-144. Review
only; no new code/build. Seek and Roku acceptance remain pending.

## Build 217: seek release and automatic-work repairs delivered — 2026-11-10

[Download test IPA 217](https://github.com/onlykappa/Kodi-Ios/releases/download/build-217/Kodi-iOS-Customized-Touch-r10.ipa).
Packaging run 42732787090 passed from 16daca2621ad1272a84991e4fcb9b5c4cd051c30. Includes verified Kodi r26
(native run 42705743785) and unchanged AirPlay r43. Gesture release commits the displayed percentage; Start now
resumes valid queued conversions and recovers requests left pending by older builds before the pause skip.
Eligible work starts automatically after five seconds at startup and is polled every twenty seconds while idle.
Explicit pauses and retry delays retain their effect. New logs distinguish pause, retry, account and lock gates.
The old device log did not establish which saved gate was active, so no retrospective pause-state claim is made.

Validation: 32 compiled real gesture/slider scenarios, 10 actual-service-loop scheduler scenarios, existing focused
Python suites, the native ARM64 build, actual native fetch contract, and all IPA workflow stages pass. Downloaded
IPA: 620,457,135 bytes, SHA256 206a63b5e1496130e0dd19e7bb20ef6c9a3f654f469e38979a5dcb122de78749.
Checksum, ZIP integrity, exact r26 executable/r43 framework after signature removal, current helpers, four changed
modules' Python 3.11 source hashes, and 154 unsigned/unencrypted ARM64 images verified. Receipt:
[reports/seek-queue-repair-delivery.json](../reports/seek-queue-repair-delivery.json).

Install as an update and keep Kodi open at the menus for twenty seconds; check queued work starts, drag and release
at several positions, and try Start now on a queued conversion. Drive setup and layouts are preserved; the UI policy
was read. Actual iPhone touch, automatic-work behavior and Roku playback/captions remain pending device retest.
Main and roadmap phase counts are unchanged. ISSUE-143 preserves the prior device failure and harness failure.

## Seek release and automatic-work repairs authorized — 2026-11-09

Owner requests fixes plus a new IPA and automatic background work while idle. Native r26 retains the dragged
percentage on release; 32 compiled real gesture/slider scenarios pass, while r25 fails the same regression.
Native r26 build/publication passed in run 42705743785, including the 32 scenarios against the actual native
tree. Release binary/artifact, archive and patch hashes and the real fetch contract verified. Scheduler fixes and
diagnostics pass 10 tests, and portrait 50/glass-bar 28 regressions pass. Verified IPA 217 is delivered above.
Start now resumes the conversion channel and recovers old pending requests before pause gating. Eligible idle
work is checked automatically after 5 s at startup and at most 20 s between idle passes; explicit pauses and
retry backoff remain respected (ISSUE-143).

## Build 216 owner retest: seek/queue failures reviewed — 2026-11-09

Owner confirms smoother dragging but releasing seeks to the start. Exact pinned Kodi event packing exposes a
regression in the new release handler: velocity is interpreted as slider position; reproduced 50% → 0%.
The log/screenshot show seven waiting conversions, zero active, rather than evidence of a hung encoder.
Start now also has a reproduced conditional bug: a persistent conversion pause prevents request consumption and
is not cleared by the action. The device pause flag is absent from this log, so the exact queue blocker is still
unconfirmed. See ISSUE-143. Findings review only; no behavior edits or new IPA. Device acceptance remains open.

## Build 216: recommendations and repairs delivered — 2026-11-09

[Download test IPA 216](https://github.com/onlykappa/Kodi-Ios/releases/download/build-216/Kodi-iOS-Customized-Touch-r10.ipa).
Packaged from fd6ef1cdc7ca26397d1cfea0c0486bb270490417 by successful run 42698801783. Includes verified AirPlay
r43 (3,319 host checks, zero failures, E2E recovery and ARM64 compile) and Kodi r25 (touch drag/seek diagnostics).
The downloaded 620,454,027-byte IPA matches asset SHA256 df65bccbbc3d22ca09d65b17309f58014911f810ce9818406ecdb2ce96c1ef93,
passes ZIP integrity, and embeds the exact verified framework/executable after signature removal. Current helper
sources, Python 3.11 bytecode, diagnostics and 154 unsigned/unencrypted ARM64 images verified.
Receipt: [reports/streaming-recommendations-delivery.json](../reports/streaming-recommendations-delivery.json).

Install as an update, keep the existing Drive setup, and test Media Assistant first with captions enabled in Kodi
and Roku. Check five minutes of playback, forward/backward seeks, then native AirPlay separately. Compatible
4K HEVC stays copied; Roku H.264/compatibility conversion can use 1080p SDR. Actual fluidity, captions, sound and
visual/device acceptance remain pending. The UI policy was read and existing controls/layouts reused. The local
software reference was slower than real time, retained in its report; it does not measure iPhone hardware speed.
Main and device phase counts are unchanged. Build 215 stopped on an incorrectly typed digest pin; the corrected
binary pin passed the actual fetch contract before this successful build. ISSUE-142 preserves all failures.

## Owner-approved recommendations: implementation and IPA — 2026-11-09

All five recommendations are implemented: explicit receiver capability routing and one compatibility retry,
bounded adaptive prefetch with cancellation of obsolete copied reads, aligned 1–8 MiB upload chunks, explicit
read/upload/playback-hold stages, and native seek timing diagnostics. The r25 executable passed native build/publication in run
42692028826 and its release binary equals the CI artifact. Focused native checks passed (37 recommendation checks and 103 Roku regressions), along with
62 casting, 24 direct-transfer, 23 upload, 27 status, 29 remux-contract, 41 calibration and 50 portrait checks.
The UI guidance and project scans pass. Existing layouts and controls are reused; starting the existing desktop
rig confirms no Kodi binary is installed, so visual/device review remains pending. No desktop rebuild was started.
ISSUE-142 retains both native fixture failures and their diagnoses. Corrected native run 42695837108 passed
3,319 checks, zero failures, end-to-end conversion/recovery and the iPhoneOS framework compile. The candidate is
pinned as r43 alongside verified Kodi r25. Verified test IPA 216 is delivered above. Main is unchanged.

## Public 4K movie check — 2026-11-09

At the owner's request, downloaded Blender's public Big Buck Bunny 2160p movie and used this branch's native
streaming code against a 2 MiB/s HTTP source. Startup and five out-of-order seek requests passed; all retained
3840×2160, keyframe starts and monotonic decode timestamps. Four unique samples also decoded their first frame.
Cold fetches took 3.4–19.4 s; repeated segment zero took 5 ms. Receipt: reports/public-movie-seek-check.json.
The first test attempt used a stopped HTTP stand-in; restarting it and rerunning passed. GitHub release/artifact
inspection found rig scripts and iOS builds, no prebuilt Linux rig. No desktop Kodi rebuild was started, following
the owner's preference. These are host pipeline checks, not GUI, iPhone touch or Roku decoding acceptance.
The native AirPlay candidate framework compiled; its full host CI is still in dependency installation.

## Touch seeking and download progress repairs — 2026-11-09

ISSUE-141 records the new log review, native touch-slider fix and streamed-upload repairs. A compiled 100-move
gesture sequence now commits one seek on release; 47 download/upload tests passed. Streamed Drive copies use
8 MiB checkpoints, preserve read-ahead/resume, and commit success before playback throttling. These changes need
a new native build and actual iPhone test; no device pass is claimed. The Roku/caption candidate is source
`99fa9bd`; native CI 42685265901 is running, with the framework compile passed at this checkpoint.

## Build 214 owner retest: concrete Roku/caption repairs — 2026-11-09

The owner reports build 214 still fails on Media Assistant and has no captions; Apple TV works. ISSUE-140 records
four reproduced sender bugs and their repairs. Coalesced storage fragments now expose internal keyframes to the
Roku streaming plan without changing Drive files or 4K picture; partial segment writes report progress; captions
seek/read only their track; and the TV server receives Kodi's actual caption selection. Optional safe Roku ECP
feedback records receiver state/model and distinguishes buffering/error from delivered bytes.

Before: 46 regression checks, four failures. After: 102 checks, zero failed, including decoding all 768 video frames
exactly once, caption forward/backward seeks, partial delivery and corrupt-header rejection. Local streaming (141),
startup (13) and Python (142) checks also passed. Native CI and a new IPA follow. This is a repair candidate,
not a real Roku playback pass. See [receipt](../reports/roku-build214-retest.json) and ISSUE-140. Main and device
roadmap counts are unchanged.

An additional signed-CTS/B-frame fixture exposed a FFmpeg MOV timestamp sign error, per-fragment presentation
offset resets and average-frame-rate decode drift. The patch keeps signed offsets signed, uses TFDT for actual
decode time while MFRA locates fragments, and uses one presentation offset plus the nominal frame rate. All 768
frames in that fixture now decode once, too. The FFmpeg patch and relink notice ship with the framework.

## Roku/Drive build 214 delivered — 2026-11-09

[Download test build 214](https://github.com/onlykappa/Kodi-Ios/releases/download/build-214/Kodi-iOS-Customized-Touch-r10.ipa).
The owner authorized repairs and a test build, preserving the current Drive workflow.
[IPA run 42641842437](https://github.com/onlykappa/Kodi-Ios/actions/runs/42641842437) passed all app/casting,
assembly and packaging gates from `f523dfca7fc9525436024e0b6efeaf9214b64bf5`. It embeds verified r42 source
`03859028e2fb5abda6888101ba5f8a3cf7a0ab8b`; native run 42639212562 passed 3,231 checks, E2E conversion/resume
and the iPhoneOS compile. The saved-file playback check used 39 requests (budget 60).

Downloaded IPA: 620,439,230 bytes, SHA256 `7decfff5fa03b593844e940d02f7e5e7a3ba4e4d28814ddaf7dc220cba44ad46`.
Asset digest, ZIP integrity, build/commit identity, exact r42 framework equality after signature removal, current
controller/helper sources, Python 3.11 bytecode and 154 unsigned/unencrypted ARM64 images verified.
Receipt: [reports/roku-drive-test-delivery-r42.json](../reports/roku-drive-test-delivery-r42.json).

Install as an update and reopen Kodi. Test the same two Drive movies, Media Assistant first for retained compatible
4K, then native AirPlay; check startup, sound, several minutes of playback and forward/backward seeks. AirPlay's
compatibility conversion can use 1080p SDR. Older prepared movies keep truthful longer random-access windows,
which can need more initial buffering. See [ROKU-STREAMING.md](ROKU-STREAMING.md) for the local-network/Drive
explanation and recommendations.

Device acceptance remains open. The local non-assembly software HDR cancellation timing limitation remains in the
native receipt/ISSUE-139; accelerated native CI passed its timing check. No live Drive account/media was accessed,
no main merge occurred, and device task counts are unchanged.

## Verified r42 Roku/Drive candidate — 2026-11-09

Final source `03859028e2fb5abda6888101ba5f8a3cf7a0ab8b` passed
[native CI 42639212562](https://github.com/onlykappa/Kodi-Ios/actions/runs/42639212562):
3,231 host checks, zero failures, E2E conversion/resume checks, and the iPhoneOS ARM64 framework compile.
Sequential Kodi-style playback used 39 upstream requests (budget 60), retaining the efficient saved-file layout.
The archive for r42 is SHA256 `1f7432be8794997c17b821bb6521fa8aa55349dd0cd5f2c54d56e6b0f5cf661b`.
Native receipt: [reports/roku-streaming-repair-native.json](../reports/roku-streaming-repair-native.json).

Fixes include shared requested-byte reads, independent init delivery, initial media buffering, truthful
random-access windows for long-GOP prepared movies, bounded subtitles, resume ownership and video-delivery
readiness. The error card no longer labels queue waits or canceled requests as slow internet. Existing Drive
movies remain the source; compatible 4K is copied by Media Assistant. Newly converted video has frequent keyframes;
the saved-file fragments remain coalesced/interleaved for Kodi efficiency.

Focused Python checks: 100 casting/UI and 48 conversion checks pass; project and UI guidance checks pass.
The new casting regressions now run in IPA CI. The local non-assembly Linux reference exceeded the software HDR
cancellation timing budget; tracing isolated the wait to color conversion, while SDR cancellation passed 20/20
and the accelerated native CI passed its timing check. Actual iPhone HDR/cancellation behavior remains pending.
The existing card layout is reused; this workspace cannot start the desktop Kodi rig because its binary is absent.

Publishing the verified framework and packaging the test IPA are next. Device picture, sound, sustained playback,
HDR and seeks still require owner testing. Main is unchanged. See [ROKU-STREAMING.md](ROKU-STREAMING.md).

## Build-213 Roku repair — 2026-11-09

The owner's new log confirms r41 failed for two movies over both Media Assistant and AirPlay. The owner explicitly
requests repairs and a test build, retaining the current Drive workflow. ISSUE-139 records the log evidence and
root causes; ISSUE-138 is now marked failed on the owner's device rather than merely pending.

Implemented shared cached Drive reads, independent fast init delivery, first-segment buffering before receiver
launch, a whole-request subtitle deadline, video-delivery readiness, prepared-range progress counters, resume
ownership and factual timeout wording. Media Assistant retains compatible 4K; native compatibility conversion may
use 1080p SDR. Recommendations and acceptance steps: [ROKU-STREAMING.md](ROKU-STREAMING.md).

Focused validation: 39 source/init checks, 13 startup/early-header/subtitle checks and 117 focused streaming checks pass; 100 Python casting/UI
checks and the project/UI guidance checks pass. The first candidate (4ad5b34, run 42558496051) passed 3,207 native checks, E2E conversion and iPhoneOS compilation;
its local suite passed 3,114 checks. A later long-GOP fixture exposed repeated/mislabelled copy windows. The final
repair uses the prepared file's complete random-access index, retains older long windows at source resolution,
and gives newly converted video frequent keyframes. The coalesced saved-file layout remains for efficient Kodi reads. Targeted streaming checks now pass 141 checks;
full validation of this additional source change is in progress. The desktop rig cannot start in this workspace because its Kodi binary is absent; existing card layout
is reused, with device visual review pending. Native publication, IPA packaging and device acceptance are not yet
complete. Work stays on PR #16's feature branch; main is unchanged.

## Roku from Drive: test build 213 — 2026-11-09

Owner explicitly requested a test build in the current session. Packaged the existing r41 candidate from
`551f32c876df6bbabce4148a96ff3f00d6076dcd` on PR #16's feature branch; no main merge or new streaming-source change.
[Download build 213](https://github.com/onlykappa/Kodi-Ios/releases/download/build-213/Kodi-iOS-Customized-Touch-r10.ipa).
[IPA workflow 42550189064](https://github.com/onlykappa/Kodi-Ios/actions/runs/42550189064) passed all stages.
The r41 native candidate run 42547843379 passed 3,177 host checks, the end-to-end conversion checks and the iPhoneOS
framework compile. Local project checks and 127 focused Python tests passed.

Downloaded IPA: 620,433,205 bytes, SHA256 `fabcb829d99c2f737f7206ecd697b6e3193d79266e1ebad3b8a5a63721175945`,
equal to the GitHub asset digest. ZIP integrity, build/commit identity, embedded framework equality with the verified
r41 release after signature removal, Roku segmented route, Python 3.11 bytecode and 154 unsigned, unencrypted ARM64
images verified. Receipt: [reports/roku-drive-test-delivery.json](../reports/roku-drive-test-delivery.json).

Next: install as an update and play the same 4K movie from the existing Drive library using Media Assistant first,
then AirPlay; check startup, sustained playback and forward/backward seeking. Media Assistant copies compatible
4K video; the AirPlay compatibility fallback converts video and can reduce resolution. Cold prepared-file cache
misses still fill a complete block; r41 changes the Roku route and warms the as-is path, not demand-first reads.
Device/Drive/Roku acceptance remains pending; no live account or media was accessed. Main is unchanged.

## One-file source-resolution preparation — 2026-11-05

Owner reports build-151 stops on a long AirPlay seek and requests startup scanning plus a third preparation step after Drive upload. Owner explicitly rejected a separate AirPlay copy and requires the selected resolution: **4K stays 4K; 1080p stays 1080p; preserve compatible HDR**. Implemented on `feature/preconvert-downloads`, draft PR #10; main has not been merged.

The new private log establishes current r12 diagnostics and a 20.812-second target lane wait, with 17.712 seconds of source I/O in an older foreground segment. Preparation now updates the same Drive file ID with a validated, indexed MP4. Compatible H.264/HEVC video packets are copied unchanged; audio/text are prepared for MP4. Notifications shows progress and queue status; work is resumable, pauses during playback and uses one temporary working set. Changed Drive source versions and verification failures stop replacement. Unpreservable bitmap tracks/HDR conversions retain the existing file rather than discard tracks or downgrade quality.

Prepared playback uses independent authenticated-by-path HTTP byte ranges on the phone's Wi-Fi address, without live conversion, subtitle burn, prefetch lanes or automatic 1080p fallback. Source resolution/HDR are checked again before replacement. Full details: [one-file preparation](DOWNLOAD-PREPARATION.md); evidence: reports/download-preparation-validation.json.

Final candidate source `c7a5e1250a5ad53854674dc453dcbf368de53c5a`, clean native CI [42099308207](https://github.com/onlykappa/Kodi-Ios/actions/runs/42099308207): **1,579 checks, zero failures; iPhoneOS ARM64 framework compile passed**. AirPlay r13 published via [42100250341](https://github.com/onlykappa/Kodi-Ios/actions/runs/42100250341); downloaded archive matches the verified candidate SHA256 `e5e45d2ea2c08208127fba5ad9d9bcde0da0f0a7f16db994c869cd233ca7dce2`. **[Download build-152](https://github.com/onlykappa/Kodi-Ios/releases/download/build-152/Kodi-iOS-Customized-Touch-r10.ipa)** from `cf2ef5d`; [IPA run 42100422540](https://github.com/onlykappa/Kodi-Ios/actions/runs/42100422540) passed. Downloaded IPA SHA256 `3b5a50c338277aca77256b0926ca62fe47892b2aa8e3b8047394319becd634b2` matches GitHub asset digest (619,464,663 bytes). ZIP integrity, r23 executable, r13 AirPlay/r5 GlassBar binary equality after signature removal, all 154 unsigned ARM64 images, tested preparation Python/3.11 bytecode, default-on startup worker and notification progress are verified. Next: install as an update, let preparation finish in Notifications > Downloads, then retest the long seek. Physical iPhone/Drive/Roku acceptance remains pending; no owner media was accessed or converted by this executor.

## Apple UI guidance integration (PR #11) — 2026-11-05

Owner asked to permanently integrate Apple UI design resources before the activity pill work continues, after build-152 showed overlapping text in Notifications (logged as ISSUE-101, to be fixed on PR #10). Branch `design/apple-ui-guidance`, draft PR #11; no merge or release. Added: root [AGENTS.md](../AGENTS.md) and [CLAUDE.md](../CLAUDE.md) (neither existed), canonical [Apple UI policy](design/APPLE-UI-POLICY.md), [resource provenance and update procedure](design/apple-ui-resources.md) with a SHA-256 lock, vendored `apple-hig` and `apple-liquid-glass` skills under `.agents/skills/` (Codex discovery) with pointers in `.claude/skills/` (Claude Code discovery), a project `kodi-ios-ui` skill, and `scripts/check_ui_guidance.py`. `check_project.py` now allows those paths and vendored licence files. Decision: DEC-026. Checks: check_ui_guidance passes (186 vendored files hash-verified; negative tests detect modified/missing/extra files, broken links, unknown routing topics, renamed helpers and bad skill names); check_project passes (565 files); test_checks, test_portrait, test_pages, test_settings_page, test_notices, test_glassbar, test_native_ui, test_ios_navigation and check_ios pass. Pre-existing: `check_roadmap.py` fails on main with "Stale progress" (unchanged here). No UI was changed, so no rendering was needed; the policy itself was not visually verified on device. The owner then supplied two desktop Kodi rig renders of PR #9's pill and sheet (not device; build-151 lacks the pill). They are recorded as the reference look in policy §4, and the review findings are in ISSUE-102 (empty progress ring, small touch areas and glyphs, two blues; the native bar is untested in the rig). Next: fix ISSUE-101 on PR #10 under the new policy, then rebase/restyle PR #9's activity pill against it.

## Latest delivery and supplied AirPlay log — 2026-11-05

Owner requested completion of the fresh r23 test IPA and reports scrolling is fine. r23 native run 42078285510 passed compile and publication. Downloaded release binary equals the native CI artifact byte-for-byte; executable SHA256 `9fa9ad78f8613bf4ce4b369eb19e46bfe5a99bc934f568d16dd0953c946fb7fd`, patch SHA256 `054c3ff6ea11ebcdc3f95cf422627193335ceb34d4d770247da83b002c5f25cf`, and pinned upstream commit all verified. Pin updated on main at `463bbae440d4302bf68cbe7a84197f6fe8be9084`, triggering the test IPA workflow. AirPlay r12 and GlassBar r5 retained. First IPA attempt (run 42090224927 / build 150) stopped before packaging: test_glassbar still hardcoded r22/r21. Updated the regression to require verified r23 and previous r22 binary hashes (25 tests pass), committed at d95295e, and dispatched a fresh IPA run. Redundant native rebuild 42090224839 cancelled because r23 was already built/verified. **Delivery complete: [build-151](https://github.com/onlykappa/Kodi-Ios/releases/tag/build-151)** from d95295e, [CI run 42090634251](https://github.com/onlykappa/Kodi-Ios/actions/runs/42090634251) passed. Downloaded IPA: 619,424,613 bytes; SHA256 `da6b7bf89a0f41869e754c378a9bdc378c4b333b9b968263f7c0c6f009963549`, matching GitHub asset digest. ZIP integrity passes; executable equals verified r23 after signature removal; AirPlay r12 and GlassBar r5 equal their pinned releases after signature removal; all 154 native images are unsigned, unencrypted ARM64; required add-ons and Python bytecode present. Local suites: portrait 44, glassbar 25, AirPlay static/routing 27, foundation 11, native show scrolling 7 and parent navigation 1 pass, plus project/iOS static checks. See reports/ipa-test-delivery.json. Next: install as an update and retest AirPlay seeking; no new-device success claimed. Older handoffs below retain history and may describe superseded pins/build restrictions.

AirPlay screenshot and supplied private kodi.log agree: HTTP 500 on `/cvideo/seg8.m4s`, `video conversion: cancelled`, followed by player stopped. The completed movie was uploaded to Drive before playback; playback then opens through plugin.googledrive and its local HTTP proxy, so the capture does not establish direct phone-file playback. Source is 4K HEVC/10-bit; the Roku receives H.264 1080p from VideoToolbox conversion. Typical six-second segments take 3.581–5.914 seconds; a later segment takes 6.834 seconds. This is conversion/scheduling pressure, not evidence of an incomplete torrent.

The captured AirPlay binary logs the older conversion-message format without the source-I/O/preroll and queue/production diagnostics present in current source and the downloaded, checksum-verified r12 binary. This strongly indicates an older framework; the log does not record a framework hash/version, so the exact installed release is not proven. Current r12 contains the background-only cancellation/ownership fix and retires cancelled decoder/source state. Do not claim current r12 reproduces or fully fixes this phone failure without a new-build retest. Raw log, Drive IDs, proxy URLs and account state remain private. No speculative new AirPlay source patch was made for this review.

## Current handoff — 2026-11-05

Owner now explicitly authorizes **merging PR #8 and publishing a test IPA** ("merge pr 8 so we can start fresh and push me ipa for testing"). This supersedes the no-merge/no-IPA restriction for this delivery. Build the staged show-scroll/parent-row changes as **kodi-ios-portrait-r23**, verify the released executable and patch provenance, then update the executable pin before packaging the IPA. Merge with `[skip ci]` to avoid an intermediate IPA containing old r22, trigger the native build first, and trigger the IPA only after r23 is verified/pinned. Keep current AirPlay r12 and GlassBar r5. Merge/build/publication in progress; no device acceptance claimed.

PR #8 is merged at **2a8bb1cb16dfa0984f7a1b3d974e20857c0f6d3c**; its message contains `[skip ci]`, and the merged tree includes the r23 build tag with the executable pin still safely at r22. Native build is triggered separately by the focused native workflow update; the IPA workflow is not triggered by that workflow file. After r23 succeeds, download/check its binary and patch provenance, pin its verified hash on main, then the normal IPA workflow packages it. No new bug PR or branch deletion yet.

Latest continuation: owner supplied screenshots of Claude's unfinished downloaded-show/scrolling fixes. Synced PR #8 from `46367aab6fb3fe3943ee202b1801ca0b002b14be`, preserving all intervening changes and published r22 executable/r12 AirPlay pins. Downloaded seasons pages now have cached full-show metadata, exact completed-copy Play/Continue with progress/history, no Download action or fake refresh episode, and human page titles. Shared show-page layout and a narrowly scoped native header/episode gesture handoff provide whole-page scrolling in source; parent-row suppression prevents blank season/episode slots. **362 tests across 24 suites pass**, including host-compiled native methods, and the full patch applies to 30 pinned source files with semantic changes limited to five intended GUI files. See [current screenshot handoff](BUG-4-PROGRESS.md) and reports/downloaded-show-validation.json. **Native changes remain staged: the pinned r22 binary does not include the new scrolling code.** A separately authorized executable build/release/pin and phone test are still required. No new IPA, release or merge in this continuation; no new device success claimed. Earlier handoffs below describe previous commits, not this screenshot follow-up.

Current focus: owner bug **4 / ISSUE-094**, downloaded Library discovery and Settings › Library phone-file scan. See [live bug-4 progress](BUG-4-PROGRESS.md). Root navigation, completed phone/seeding discovery, loose Drive episodes, manual refresh, visible-page updates, checksum-verified upload/duplicate cleanup and Settings/search integration are implemented and pass **258 tests in 15 suites** plus project/iOS static and diff checks; evidence is in reports/library-downloads-validation.json. Delivery stays in draft PR #8 using `[skip ci]`. The owner explicitly requested parallel agents; scanner, Settings and regression/review work are split between three agents. No IPA, release, main merge, live account upload or phone deletion has been performed. Device Library/scan acceptance remains pending.

Latest AirPlay / owner bug **3 / ISSUE-093** source pass is verified in [clean CI run 41946561571](https://github.com/onlykappa/Kodi-Ios/actions/runs/41946561571): **1,385 native host checks, zero failures; iPhoneOS arm64 framework build passed**, with required symbols present and no source availability warnings. Also 35 Python/static tests and independent libplacebo pixel comparison pass. Tested source commit: `b148d23f819b5e427c294ed5a075aafbabf858f6`; CI differs only by a validation marker.

Changes: protect connected foreground requests while canceling speculative work; bound HTTP ranges/retry deadlines and interrupt canceled background waits; retire canceled decoder/source before foreground reuse; stop subtitle preroll on target video time instead of the next caption; recover long cues and preserve VobSub language; add profile-5 RPU reshaping/matrices/PQ mapping, HDR and format compatibility. Exact clean-CI reproduction exposed FFmpeg 8.1.1 misreading RPU trailing zero padding; the shipped LGPL patch fixes it with CRC validation retained. Previous failures are preserved in reports/airplay-coverage-validation.json and docs/AIRPLAY.md.

**Remaining acceptance:** actual iPhone/Drive/Roku forward/backward seek, picture/color/audio synchronization and sustained 4K throughput. No IPA was built, no framework release published, and PR #8 remains draft/unmerged. The owner previously prohibited an IPA; device testing requires that restriction to be lifted. Published framework pin stays r11. A future authorized test IPA must use a new verified framework release/pin; the candidate is not silently substituted for r11.

Owner-requested planning estimate: **about 90% overall; source readiness 4/10 before → 9/10 now**. These are subjective estimates, not measured phone performance. Automated/source verification is complete for this pass; do not label device acceptance or universal every-file support 100%.

Previous focused owner bug **2 / ISSUE-092**: Search category tiles ignored the selected Movies/Shows filter and always discovered TV. Source fix routes Movies to movie discovery and maps TV genre IDs to movie IDs (including Sci-Fi/Fantasy OR, Action/Adventure OR and War); Shows retains TV discovery. TV-only Reality/Kids are hidden under Movies. All retains its existing TV-category behavior. Working typed search and its filter controller are unchanged. Search tile-artwork refresh now yields off-page, while typing, playing video, showing dialogs or downloading/uploading, using existing activity state and cached artwork. This reduces avoidable contention but does not establish the cause or resolution of all download-related search lag. 143 affected host tests/10 suites pass; pinned Helper translation preserves 22 supported routes. Evidence: reports/search-categories-validation.json. Phone category results and lag remain pending; no IPA or merge. Continue one bug at a time in draft PR #8.

Previous focused owner bug **1 / ISSUE-091** (owner confirms completed copy in Google Drive / Library): Continue Watching must check completed downloads before selecting a provider, and Umbrella-origin titles must return to Umbrella. Source fix in draft PR #8 checks phone/seeding/Drive copies first, fixes the actual TMDb Helper metadata object, preserves saved provider/version, and stops failed lookups/retries or unavailable-provider substitution. Watch add-on version 1.4.2. 140 affected host tests/12 suites and three actual pinned-resolver contract checks pass; phone/Drive playback and resume position remain pending. No IPA or merge. See reports/continue-watching-validation.json and docs/BUGFIXES.md. Continue Watching device acceptance remains pending; Search and AirPlay follow-up work is described above.

Latest steering: owner also reports the bottom menu bar takes at least five seconds to appear. ISSUE-090 now starts a lightweight native UI worker before heavy setup imports and provider work; first show request precedes the first polling wait. Five host regressions pass; phone visibility timing remains unverified. Shared tab actions and one controller owner are retained.

Latest work on draft PR #8: owner selected warnings, then slow **opening Kodi until posters appear**. ISSUE-085 repairs empty generated widget unload includes; ISSUE-086 stages an iOS audio INIT acknowledgement; ISSUE-087 corrects expected schema-deferral diagnostics. ISSUE-089 (real startup audio underrun) remains open. ISSUE-088 skips redundant unchanged navigation scans (host median 0.266 s → 0.0175 s for two calls) and adds bounded startup/feed/cache timings. 361 tests in 25 host suites pass; full native patch applies to pinned Kodi source. Native r22 is staged only; executable_release still r21. No iOS SDK build, IPA, phone performance result or merge. See docs/BUGFIXES.md, docs/PERFORMANCE.md and reports/startup-followup-validation.json.

Next: retain one draft PR, get complete startup evidence through visible posters and diagnose the remaining delay/underrun. The original six-second startup log had no custom service/cache entries or first-poster timing; the newer bug-3 playback capture is recorded separately above. 0.1–0.2 s historical measurements were preloaded tab switches. Do not claim cold launch restored to that value. Keep using [skip ci] and do not build an IPA until requested.

The owner explicitly requested merging PR #7 into main without making an IPA, then opening one new draft PR for bugs handled one at a time. PR #7 is merged at `4a78efdeecbc6f9c47018682fbb60ff1829a8a95` (merge message contains `[skip ci]`). The existing build-141 was built from PR #7 head `c0d2746d76ff362bd18a9d1de30784ee375afa85` and includes KodiAirPlay r11. This supersedes the older unmerged/build-124/127 status below.

Build 142 (PR 8, commit b0d154f): unsigned IPA `Kodi-iOS-Customized-Touch-r10.ipa`, https://github.com/onlykappa/Kodi-Ios/releases/tag/build-142. Includes Drive-only downloads, strict torrent filter, Choose source/player fix, splash removal with native tab bar (r22 + KodiGlassBar r5), AirPlay r12 and the then-current Drive authentication integration. Device test PENDING owner evidence.

Native pins (PR 8, 2026-11-05): Kodi executable r22 (native tab bar owner), KodiGlassBar r5 and KodiAirPlay r12 are published and pinned; each sha256 was checked against the downloaded release. The Kodi release call returned HTTP 403 three times although the token had contents: write, so publishing now runs as a separate short job after the macOS build. None of the three is device-verified yet.

Drive authentication now uses direct Google PKCE only; saved grants without direct-client ownership must sign in again. See docs/DRIVE-WITHOUT-SERVER.md.

Follow-up branch: `fix/build-141-followup`, targeting main in a new draft PR. See [bug-fix handoff and log observations](BUGFIXES.md). A private owner log covers only 5.795 seconds of startup: four explicit warning entries, no error/fatal entries, no playback/AirPlay activity. The initial handoff below predates the warning/startup work described above; continue diagnosing and verifying in that same PR. No new IPA or follow-up merge until requested; use `[skip ci]` while the no-build instruction applies. Raw logs and private state stay outside GitHub. Host checks do not establish device success.

## Earlier progress (historical)

Status: IN PROGRESS — owner device testing of iPhone builds
Current phase: Phase 4 — portrait UI (r11), Elementum, Drive, Play on TV, video controls, notification center; owner tests each IPA on an iPhone 16 Pro
Last updated UTC: 2026-11-02T17:10Z
main (2026-11-02 17:10Z, owner: merge the new UI to main, no IPA unless required, everything merged before the audit): main = this branch, fast-forward, no force, commit message with [skip ci] so no build ran. It holds the r20 fixes (PR #5), UI round 2 (PR #6 feature/fuse-pages + design/settings-mockups) and Search (ISSUE-082, restored). No IPA has been built from it yet. Next: the owner's audit prompt (full audit, remove overlapping old code, hard simulation, before/after score; Elementum show download still broken). Performance pass (2026-11-02 23:00Z): draft PR #7, build-127 (f145ea1) for the owner's test, docs/PERFORMANCE.md; not merged. Latest installable IPA: build-124 (draft PR #5, commit 37331e3: Kodi app r20, KodiGlassBar r2, KodiAirPlay r4; ISSUE-076..081; Search held back), https://github.com/onlykappa/Kodi-Ios/releases/tag/build-124 — sent to the owner for the r20 test; main untouched until the owner says to merge. Before: build-122 (commit a9cfd45, Kodi app r19: taps anywhere on the landscape video reach Kodi — play/pause, forward 10, CC, AirPlay), https://github.com/onlykappa/Kodi-Ios/releases/tag/build-122 — sent to the owner for the button test. Earlier: build-120 (r18).
Branches: main (= feature/ios-migration since DEC-024; PR #1 merged), feature/ios-migration, claude/ios-migration-continue-3jjuif (this session, same commits), hold/ios-next (older mirror at f42dc07), feature/settings-notifications (draft PR #3: plan only).

## AirPlay MKV remuxer (2026-11-03, branch feature/airplay-mkv-remux)

BUILT ON HOST; device test pending (ISSUE-083). Remuxer + AAC audio bridge + HLS server in migration/airplay-ios/remux,
574 host checks pass on Linux; KodiAirPlay r5 links it (macOS CI job, not yet run). Not merged, no release, no PR.
Next: owner says whether to run CI on the branch and publish kodi-airplay-r5 for a test IPA.

Activity pill (branch feature/activity-pill, PR not merged, owner: no IPA): Kodi's background progress box (DialogExtendedProgressBar) is drawn invisible in portrait and 1080i; the service reads it (heading/text buttons 30/31, bar 32), rewrites each job (activity.py) and publishes Activity.*; the pill is the modeless Custom_1187 dialog; every portrait page carries its tap area (Kodi sends taps only to the active window); Activity sheet IOSActivity.xml; switches in the setup add-on's Activity category (Settings › Activity). Rig-checked in Kodi 21.2 with a stand-in Elementum engine.

## Where things stand (2026-11-01, night)

Working on the owner's phone (owner-confirmed):
- Portrait-only menus (Apple TV-style mockup A), fullscreen video turns landscape and back.
- Elementum in-process engine with Burst; Umbrella with CocoScrapers/AllDebrid; Google Drive sign-in (self-hosted worker, drive.file).
- Download with Elementum (season page button, long press › Download); "Choose a version" (Deck picker) for Elementum and Umbrella.

Owner-reported failures (build-104/106, 2026-11-01 night), see ISSUES:
- ISSUE-064 video: Fuse seek bar flashes at video start; taps register only on the left of the screen; controls do not respond, laggy. Seek bar and layout fixed on host; taps: UIKit window/root view left at the portrait width drops touches right of 46% — fixed in Kodi app r13 (from code reading).
- ISSUE-065 Arctic Fuse splash at start; slow start. Fixed on host.
- ISSUE-066 request: Continue Watching reuses the player and version picked first; long press › Choose source. Built on host.

Built, awaiting owner retest (none of this is device-verified):
- Startup skin-reload loop fixed (build-94); setup crash fixed (build-88).
- Touch scrolling momentum / drag routing (r5, r6); screen-size self-heal (r6).
- Landscape video fills the screen (r7); hubs scroll past the tab bar, Home/Movies/TV one preloaded window (d4bf39c).
- No skin reload on rotation; dialogs reload from the matching folder, fonts rescaled (r8).
- Notification center (47cf832); every pop-up goes to the bell, never shown (ISSUE-063, r10, build-106).

This session (2026-11-01, 20:40–22:20Z):
- Found PROGRESS.md behind the git log (stopped at 18:35Z); confirmed no branch newer than feature/ios-migration f42dc07.
- Pinned r8 (first with the zip digest by mistake: IPA runs 102/103 failed at 'Portrait executable digest mismatch'; scripts/ios_portrait.py hashes the Kodi binary inside the zip — use the hash in the release body). build-104 published.
- ISSUE-063 (bell only): Python ingest + Kodi r9, then r10 (never shows, creates the folder on a first start). r10 pinned; build-106 published.
- ISSUE-064/065/066 implemented on host; Kodi patch changed for r12 (tap logging, reload on layout width). Host tests: all 27 runnable scripts pass (test_drive_runtime needs the CI source cache).

Open / next (exact next step first):
1. DONE 22:11Z: build-107 (4be37f6: Kodi r10 + ISSUE-064/065/066 Python) published and sent to the owner.
2. DONE 23:22Z: r13 published by run 41357516449 (from 22e4349; Kodi 8574ab39…af23 from the release body) and pinned; build_tag left at r13 so no duplicate executable is published. r12 was never published (its queued run was replaced). Next: confirm the IPA run on the pin commit publishes, send the owner the link (full review build), then merge to main as the owner approved (record the decision).
2b. DONE 23:30Z: build-111 published and sent; merged to main as the owner approved (DEC-024): `git push origin e8a5bf4:main` (fast-forward from 644ce22, no force); GitHub marked PR #1 merged. IMPORTANT: every workflow triggers only on pull_request events (PR #1), so pushes no longer build anything until the workflows get push/workflow_dispatch triggers on main or a new PR is opened — first item of the cleanup.
3. Owner reviews everything at once on that build: video start (no Fuse bar), tapping anywhere on the video, controls, startup (no splash, time to Home), Continue Watching resume (no questions) and long press › Choose source, the new Settings / Accounts pages. If taps still fail, send kodi.old.log (the "Tap at …" lines).
4. Settings pages rework (owner-approved mockups, docs/design/settings-mockups.html), coded in another session on design/settings-mockups and MERGED here at the owner's request (22:35Z) for the next build: portrait Settings home + Customisation (settings_page.py), Accounts page (accounts.py, accounts_page.py) with sign-in state for Elementum, Umbrella, Google Drive, Trakt and TMDb Helper; Kodi's category pages (SettingsCategory) and add-on settings (DialogAddonSettings) in the same style. Rig-checked there in desktop Kodi 21.2 at 603x1167 (two rig bugs fixed); not device-verified. Roku: no Play on Roku receiver on this TV; AirPlay path only plays MP4/HLS. Round 2 (feature/fuse-pages, PR #6, merged 2026-11-02 at the owner's request): iOS alert/progress (DialogConfirm), text viewer, settings dialog, Add-ons, Event Log, System Info, File Manager, Umbrella's getting-ready window (umbrella_ready.py), Play on TV sheet (1080i/IOSPlayOnTV.xml; ISSUE-079 AirPlay routing kept in its send step). Checked in the Kodi 21.2 rig there; not device-verified. Not yet: Skin Settings, Hubs & Widgets (1115), add-on info, profiles, keyboard and the other shared dialogs.

Owner review of build-111/112 (23:40Z): video plays; play/pause and ±10 s still do not respond; controls laggy; one show crashed. r13 tap log disproved the window-size theory (all sizes correct, taps arrive in VideoOSD on the buttons) — see ISSUE-064. r14 (pushed): tap log no longer takes Kodi's GUI lock on the main thread (deadlock/crash candidate); builds run on pushes to main. Crash reports received: the video-start crash is a GL context race in the rotation code (ISSUE-067), fixed in Kodi app r15 — published 00:53Z and pinned (Kodi 50cab24b…fde1). Owner debug log: the OSD buttons do work; ±10 s failed on a raw 72 GB Blu-ray .m2ts from debrid (unseekable over HTTP); see ISSUE-064 follow-up. Log review fixes: ISSUE-068 (Elementum RPC after background), 069 (Umbrella double list), 070 (start-up errors), 071 (scripts by add-on id), 072 (custom windows parsed twice, Kodi app r16 building). Next: send the IPA built on the pin commit; r18 published 03:00Z (Kodi a30e92e4…3480, from 226755f: custom windows parsed once + click logging + full-screen GUI during video, ISSUE-074) and pinned; r16/r17 not pinned (Kodi hash from the release BODY), then ask for the button test (ISSUE-064); Library now lists Google Drive › Kodi Downloads with Kodi's library (ISSUE-073, ships in the next IPA); owner is testing Elementum download → Drive upload → play from Drive; owner: revoke the Trakt token exposed in the public paste, send a screenshot of the video controls, test with a normal .mkv source.

Owner log 03:45Z (pasted in chat; uploader failed, log too big): made by a build before r16, not build-120. The controls did respond (two taps on the drawn back-10 each sought −10 s; the third top-left tap stopped the video). New ISSUE-075: on the Elementum stream audio stalls 9 s after start and for seconds after each seek (large audio sync error, renderer timeouts) — the likely "lag". Exact next step: owner installs build-120 (https://github.com/onlykappa/Kodi-Ios/releases/tag/build-120), turns debug logging off, repeats the button test with an Elementum title and with a debrid/Drive file, sends kodi.log as a file (Files › On My iPhone › Kodi).

Root cause of the dead video buttons (07:00Z, ISSUE-064 follow-up 4): in landscape no tap right of the portrait width (1206 px) reaches Kodi — play/pause, forward 10, CC, AirPlay are all right of it; back and back-10 are left of it. Desktop Kodi simulation with Fuse + our controls: every button drives the player. Fix: Kodi app r19 (hit-test redirect + tap rescue from sendEvent:), published 07:12Z from 747ed40 and pinned (Kodi feb4a645…f7a4). Exact next step: when r19 is published, pin its Kodi hash from the release BODY in source-lock.json executable_release, push (fast-forward) to the three branches, DONE 07:18Z: build-122 published from the pin commit a9cfd45 and sent; owner: play/pause, CC, AirPlay, Continue Watching, then kodi.log as a file.

Owner report on build-122 (15:20Z, screenshot of Movies): tab-bar taps sometimes open Continue Watching behind it (ISSUE-076); downloads/uploads stop in the background (ISSUE-077); scrolling can be better (ISSUE-078); AirPlay connects but 0:00–0:00, no picture or sound (ISSUE-079). The owner's screenshot shows the debug overlay: debug logging is on, which itself slows scrolling. All four built in 3e851b5 (working branch only): Glass bar r2, KodiAirPlay r3 (sha256 null until published), Kodi app r20 (build_tag). Builds dispatched on the working branch 15:50Z (glassbar-ios, airplay-ios, kodi-ios-portrait). 16:30Z: owner added ISSUE-080 (download: no quality page, wants Download only / Download and watch) and ISSUE-081 (Kodi half drawn after AirPlay); both built; KodiAirPlay r4 staged, Kodi r20 build restarted with the ISSUE-081 change. Owner asked for a DRAFT PR for these bugs and to hold main until they test r20: test from the PR's build-N, merge only after their go-ahead. 16:20Z: owner added ISSUE-082 (Search like the Apple TV app); built and rig-rendered. All pinned on this branch: KodiGlassBar r3 (863dd6ef…), KodiAirPlay r4 (93739a92…), Kodi app r20 (47b98c8e…, from 6e52968, Kodi hash from the release body and checked in the zip). All tests pass. Draft PR opened from this branch to main; its import-review run publishes the test build-N. main untouched until the owner has tested r20 and says to merge. Earlier plan (done): when each release exists, pin glassbar-ios and airplay-ios sha256 from their release notes and executable_release r20 with the Kodi hash from the release BODY; run the tests (test_glassbar needs the bar pinned); push the pins to this branch and open the draft PR (claude/ios-migration-continue-3jjuif → main); its import-review run publishes build-N; send it with the test: tab bar near misses, download with Kodi in the background, vertical scroll on Home and the hero, Play on TV › AirPlay with an MKV (mirroring steps) — debug logging off.

Blockers: device verification needs the owner (review of build-111). Merge to main authorized and done (DEC-024); release and Phase 5 still need the owner's go-ahead.

Next after the owner's review: repository cleanup (version names such as 1.0 / Beta instead of rN, plainly named workflows and component releases, README, stale branches deleted only after the owner confirms the list) and a roadmap rework from version 1.

Verification method: unit tests (scripts/test_*.py), desktop Kodi 21.3 rig at the phone's portrait (603x1167) and landscape (19.5:9) shapes (not available in this session: the new layouts are not rig-rendered), IPA download checks (zip integrity, Kodi binary equal to the pinned executable apart from the code signature), owner device tests. Nothing is called device-verified without the owner's evidence.

## Resume instructions

Read ROADMAP.md, this file, ISSUES.md and DECISIONS.md. Check branch/worktree and latest commits, inspect PR #1 and approval evidence. Recompute completed task IDs. Phase 1 passed owner review and Phase 2 is explicitly authorized. Phase 2 review passed and Phase 3 authorized. P3-001 through P3-006 are complete for their documented host/static scope. Architecture and capped CI approvals are recorded in DEC-011/012. Phase 3 has now passed independent review and the owner authorized Phase 4. Follow dependency order and never mark device tests passed without owner evidence. Owner waives sideloader identity for unsigned preparation. Verify prerequisites rather than trusting prior messages. Follow the roadmap workflow and record failures, evidence, decisions and end-of-session state. Keep source and SSD read-only and private data outside Git.

## Stop gate

Phase 4 BLOCKED: no device or full migration completion claimed. Available host candidate/evidence submitted for owner review. Continue authorized independent Phase 4 preparation; customized-device evidence remains required. No Phase 5, merge or release authorized.

Publication uses the GitHub connector because this shell has no authenticated GitHub CLI/network path. Local and remote commit IDs can differ for identical trees; preserve both histories. Verify remote branch SHA and tree before publication; never force-push or reset history. Resolve latest published SHA from PR #1 and record it in the next session.

Deployment objective: unsigned Kodi iOS IPA based on trusted compatible upstream build, with only compatible sanitized customizations. Phase 2 investigates bundling/import feasibility; Phase 4 assembles, validates and signs/installs with owner sideloader. Account state, secrets and media remain external. Static structure checks cannot prove sideloader/device compatibility.

Proposed alternate test executor: docs/proposed-drive-test-workflow.md. Published and executed with owner approval; CI run 40940315803 passed. Owner has now approved publishing the exact capped workflow. Actual job logs have been inspected; no iPhone success is implied.

## Owner-requested pause — 2026-10-30T14:02:35.605625+00:00

PAUSED at owner explicit request. Stop implementation/publication until resumed. Latest repair code is pushed: local 8363797 / remote 91ed4dd79d5637f57f2ae03fadc6cee4171fca06. GitHub Actions run 41068166024 continues independently as explained to owner; final artifact/result/checksum NOT YET retrieved or claimed. https://github.com/onlykappa/Kodi-Ios/actions/runs/41068166024 . On resume inspect that run/jobs/logs/artifacts, diagnose failures if any, verify the revised Touch-r1 IPA, and record/publish final evidence and link. Host tests: 165/20 suites (new live-setting readback regression passed). Original IPA retained; prior device failure remains unresolved until owner retest. No further feature development, Phase 5 or merge. This pause note is local/uncommitted to avoid starting another build.

## Resume after owner pause — 2026-10-30T14:24:00.732908+00:00

Owner explicitly resumed. Inspected run 41068166024: SUCCESS; revised artifact 12983492116 uploaded and not expired. Actual IPA checksum recorded in reports/ios-touch-r1-artifact.json. Prior pause above is historical and no longer active. Stop at Phase 4 device-test boundary after publishing evidence; do not infer the prior navigation failure is fixed on the phone.

## Test delivery build tracker

PR #8 merged at `2a8bb1cb16dfa0984f7a1b3d974e20857c0f6d3c`. Native r23 source: `d13ec87c3db61a1667de0023450a8acc1f4d033b`; [native run 42078285510](https://github.com/onlykappa/Kodi-Ios/actions/runs/42078285510) queued/running. The pin intentionally remains r22 until the native output is verified; no intermediate IPA job was started. Resume by inspecting this run and reports/ipa-test-delivery.json, verify/pin r23, then build and verify the test IPA. Owner authorizes this delivery; device results still pending.

## Mockup roadmap opened — 2026-11-12

PR #21 merged (build-314: Kodi r31, AirPlay r50). The owner approved the Library file manager mockup (DEC-043, round 3
buttons) and asked for the work to be planned before coding: ROADMAP.md "Mockup roadmap" (L1-L8 Library, V1-V3
Picture menu, Saturation, AI Upscale show page). No code yet; the owner says when to start. Owner logs from
build-314 (Build Season, copy speed, AI Upscale tiles) are awaited.

## Integration checkpoint — 2026-11-16

Combined source 38dad1e is pushed on PR #43. Native candidate run 43907784636 tests and builds that source, including r64 subtitle changes and PR #44's separate six-second converted timeline. No IPA has been built yet. The ordinary import CI caught a portrait patch digest mismatch: PR #44 adds an optional first-frame logging marker, but the approved r33 executable was built without that marker. The testing branch now retains the exact r33 patch and pin together; the marker remains in main for a future Kodi executable build. This does not remove the Drive admission or native AirPlay playback fixes; first-picture timing remains explicitly unmeasured. test_smooth_pages passes after restoring that consistency.

Native candidate pending; after it passes, verify the archive, publish/pin r65, run the full IPA workflow once. A redundant old-tag AirPlay build was canceled; the candidate build remains running. New playback regressions are now added to import CI. Desktop Kodi 21.3 rig initially crashed while starting many third-party Python services; services were isolated in the private rig, not in shipped code. Rig playback/scroll validation remains in progress and is not a phone result.

Follow-up evidence: combined-source loopback index benchmark cold median 0.4022 → 0.2019 s, warm 0.00110 → 0.00110 s (five trials, synthetic 200-ms metadata; not device measurements). Sports regressions include actual process-lock contention and release after collection failure. The Loop installer exits when its installed dependencies are present; this change does not reinstall JetExtractors or overwrite the owner's whitelist patch. Desktop rig startup recovered after isolating private third-party services, but a skin reload closed the sports window and subsequent skeleton/first-run dialogs prevented a useful scrolling measurement. No desktop frame-rate or live-provider playback claim. Full import-suite rerun continues; stale local provider fixtures were replaced with the current lock's verified archives.

Full local import/packaging validation: 170 suites, 2482 tests run; every suite passes. Native host job 133441177291 in candidate run 43907784636 passes. Apple framework compilation remains queued. Evidence: reports/sports-playback-validation.json.

Native infrastructure failure retained: candidate run 43907784636 passed host tests but GitHub canceled its unassigned macos-15 ARM64 compile after 15 minutes: "The job was not acquired by Runner of type hosted even after multiple attempts"; annotations report ARM64 capacity constraints. Retry compilation on the documented macos-15-intel image (Xcode 26 available). A manual reuse_host_run option verifies the earlier host job succeeded and the entire migration/airplay-ios Git tree is identical before allowing the compile; default PR runs still execute the full host suite. This reuses evidence, not an older binary.

Native compile checkpoint: candidate **43911296606** succeeds on Intel, including five real Foundation transport fault tests. Xcode 26.3 / iPhoneOS SDK 26.2 produced r65 archive SHA **05ef394f931b321dda54e0c8378e6420c912d4cf525602bb70529d8c864acf7a**, read from its successful compiler log. The workspace cannot download the Actions artifact's Azure URL (Forbidden); the existing verified-candidate publisher will validate SHA/ZIP/exports inside GitHub before immutable publication. Local public-release download and binary/CRC inspection are required before the IPA workflow. r65 pin prepared; publication and IPA pending.

Ready-to-package checkpoint: **AirPlay r65 published** by verified-candidate run **43912960249**. The public 4,083,768-byte ZIP was downloaded locally: SHA **05ef394f…acf7a**, ZIP CRC, thin arm64 Mach-O, required exported API and six-second converted-timeline/shared-wait markers pass. Binary SHA **7b2f4692aa8fc56a711156180d69908fc911461f5af23ae89ad6f3971888053c** retained for IPA comparison. Owner-approved manual import-review/IPA build is next, with r33 Kodi and r6 bar pins preserved. PR #44 is merged; PR #43 remains open. Actual phone playback/scrolling/AirPlay results pending.

AirPlay position follow-up (ISSUE-377): build 578's stalled recovery produced an unready, empty player at zero before close, so the existing handoff could not return Kodi to the last TV position. A guarded candidate retains the last usable TV sample through that specific state and seeks only the same Kodi file on the same ended native generation. Controlled regression tests pass; phone behavior and watch-history persistence need device validation. Startup latency and buffering remain under investigation; no new IPA is authorized by this change.

AirPlay step 1 (ISSUE-378): a registered loopback HTTP fixture now reproduces rejected ranges, retries, slow inspection and two waiting media readers through the production cache. The fixture intentionally disables speculative prefetch and does not play video; its timings are controlled baselines rather than phone measurements. Step 2 is to investigate and test a source-read repair against these cases and production read-ahead.

AirPlay step 2 source candidate (ISSUE-378): a refused parallel range now reaches the existing constrained single-connection fallback without three attempts per split piece. Controlled tests include a concurrency-limited source, a source that refuses the fallback too, and production read-ahead with healthy fast/slow and rejected-range sources. The concurrency-limited case improved in one run; the fallback-refusal case did not. Relevant suites and project check pass; two optional slowdown-suite text checks already disagree with committed service code. This is a narrow cache change, not proof of reliable video startup or iPhone buffering performance.

AirPlay step 3 investigation (ISSUE-379): Apple's HLS authoring specification limits H.264 to High Profile or below while allowing HEVC Main 10; the owner's source is H.264 High 10. Existing native host tests from successful job 133441177291 exercised synthetic High 10 conversion and HEVC copying, with native source matching this branch. They are not receiver tests. Retain automatic conversion; no safe receiver-specific direct playback or fallback is proven, and no new IPA was requested. Exact Apple TV behavior remains open.

AirPlay step 4 candidate (ISSUE-380): stall recovery previously played a replacement item before seeking to the saved stall position; the owner's log subsequently shows an earlier media segment requested. The source now waits for an owned successful seek before play, blocks repeated recoveries while waiting and bounds that wait. Source-wiring checks and shell syntax pass; actual AVPlayer behavior and native compilation remain unverified. The pinned r65 framework and existing IPA do not contain this change.

AirPlay step 5 candidate (ISSUE-377): the latest trustworthy final player snapshot is saved before same-file handoff; a confirmed rewind to zero is preserved, and a different Kodi file cannot inherit the old AirPlay position. The independent native-close log path now checks the original file fingerprint. Real local-history tests cover final position, completion and replacement alongside controlled rewind/stall tests. iPhone, Kodi library and provider-specific resume remain unverified. Step 4's GitHub host job passed, but the framework runner was not acquired and the failed job was retried; check run 44343640378 for status. No IPA is authorized.

AirPlay step 6 validation: native run 44343640378 succeeded on retry, including host tests and iPhone framework compilation for `95bb0d2`; this did not publish or pin a framework. Import CI on `369bab3` exposed a real step-2 fallback regression after prolonged range refusal. ISSUE-378 records the bounded retry repair and local retests; the full workflow is being rerun. Existing AirPlay IPA and r65 binary do not contain the native stall-recovery change. Device tests and a separately authorized testing build remain open.

AirPlay step 6 results: import CI run 44358013453 passed on `3bb8bf5`. A separate local run of all 180 then-registered workflow test commands passed 179 initially; `test_customized_ipa.py` failed because the host lacked CPython 3.11, then passed all 14 cases with a task-local CPython 3.11.18. All 26 separately run slowdown tests pass and are now registered in CI. The native host tests and candidate compile passed, but GitHub's temporary artifact download returned Forbidden, so independent binary inspection remains open. Synthetic long-fragment host audio generated 27 segments without failure; deliberately injected EOF produced an empty segment that recovered on retry. This does not reproduce the owner's original audio issue or establish iPhone playback, buffering, stall recovery or resume. No framework release, new IPA or merge is authorized.


## 2026-11-23 — Bundled backup source resilience roadmap

Owner requests a fresh documentation-only draft PR, keeping development in this
repository. Added docs/SOURCE-RESILIENCE-ROADMAP.md: 16 stable numbered steps from
actual dependency inventory through licensed source preservation, independent
search/resolution, existing picker/engine integration, Sports, outage/rig tests and
separately authorized phone acceptance. Initial observations were checked against
main cf42c63; existing fallback adapters still depend on installed upstream code
and some remote backends. No new endpoint inventory, live playback or independence
claim. No runtime changes, IPA, publication or merge. Implementation 0/16; next is
owner-authorized step 1.


## 2026-11-23 — Source resilience step 1 available-source audit

Added docs/SOURCE-DEPENDENCY-INVENTORY.md and reports/source-dependency-inventory.json.
Six pinned archives downloaded and SHA256-verified, seven manifest import lists
recorded, safe static hostname index generated, primary search/resolve/transport
paths traced. Burst has 84 local definitions; Coco torrent directory has 27 Python
files (not a working-provider count). Crew fetches runtime modules and falls back
to cached code; cold installs still depend on remote availability. Elementum's
actual client/engine LICENSE text is MIT despite client manifest wording.
Umbrella scratch source is partial; exact phone versions and dynamic runtime
closure remain unverified. Step 1 available-source scope complete; steps 2–16
unstarted. No runtime modifications or rig/playback/device claim.


## 2026-11-23 — Source resilience step 2 controlled desktop baseline

Fresh separate profile runs real Kodi 21.3 / Python 3.14.10, Arctic Fuse active.
13 fixture scenarios pass after a rig-only missing-artwork dependency repair;
initial 7/8 adapter batch preserved. Generated local video selected in the real
picker starts VideoPlayer, time advances >2 seconds and stop succeeds; final media
handoff is harness-controlled, not production provider/engine proof. See
docs/SOURCE-RIG-BASELINE.md, reports/source-rig-baseline.json and ISSUE-398.
Old private profiles preserved. Services disabled, null audio, no live results,
no iPhone/native-engine or portrait visual claim. Step 3 next; no IPA/merge.

## 2026-11-23 — Source resilience step 3 partial offline staging

Reconstructed all 29 provider inputs and separately verified Elementum client, Burst and CocoScrapers against the existing locks. A local-only `provider_addons.run` exercise blocked Python socket connects and reverified/restored 29 provider inputs; actual clean preparer tests passed 27 cases against them. Current Crew's manifest retains the locked artwork dependency, but the unavailable 21.3 rig prevented a fresh runtime import check. Archive licensing, third-party artwork, the unlicensed Otaku mapping, native engine/source closure and durable owner-controlled backup remain unresolved. Step 3 is blocked rather than complete; details and the storage decision are in docs/SOURCE-PRESERVATION-STEP3.md. No source archives, private profile, release or IPA committed.

Step 3 follow-up: the owner accepts keeping the usable backup in the app/on device. Recovered the existing pinned Elementum framework and verified its hash, all five Git module tree hashes, four extras and pinned AirPlay framework; `source_elementum_offline.py` exercised the existing fetcher's local staging with Python socket connects blocked. This is scratch-only and does not rebuild or run the engine. Durable licensed inputs, archive-scanning policy, native build closure and real Kodi runtime remain blockers. See docs/SOURCE-PRESERVATION-STEP3.md.

Step 3 durable subset: four unmodified dependency source trees with included license texts are preserved through repository Git LFS and exact tree/hash regression checks. The scanner rejected the original `future` archive's upstream test keys; it is excluded. This makes part of the baseline durable, but full dependency/license closure remains incomplete. See migration/source-baseline/README.md; no app build, runtime change or release.

Step 3 native audit: fixed the engine build's live Go checksum lookup with an official fixed pin (ISSUE-400). Inspected pinned engine module and license declarations: 82 dependency version lines remain to audit/preserve; SWIG and libtorrent retain separate notice obligations. Confirmed `future` findings are public test keys/doctest examples, still excluded. Full rig/native recovery is blocked by roughly 161 MB free disk and no local iPhoneOS SDK. Four-tree restore and related tests pass; no complete baseline, native rebuild or device success claim.

2026-11-24 step 3 follow-up: reconstructed the pinned future tree and produced a reproducible sanitized runtime snapshot with retained MIT notice, documented removed test PEMs and doctest examples, a distinct Git tree hash and isolated host import checks. The local Elementum restorer recognizes the transformed tree separately. Prior scratch and Kodi 21.3 rig remain absent; the new workspace has 7.4 GB free. Provider rights, complete durable closure, real Kodi runtime and native build remain open; see docs/SOURCE-PRESERVATION-STEP3.md. No iPhone result or step completion claimed.

2026-11-24 recovery check: the pinned POV download now returns HTTP 404 and GitHub reports its pinned repository commit unavailable. An earlier private CI review artifact exists but its download returned HTTP 403 here; whether it contains the exact archive is unknown. PR head 7ea552d's engine CI passed and review CI failed in the test step; logs returned HTTP 403, leaving the CI failure unexplained. See ISSUE-402. The 29/29 retrieval documented earlier was historical, not a current durable backup. The Kodi rig setup requires system packages and this environment has no sudo; no rig rebuild was attempted. Native iOS builds require macOS/Xcode.

2026-11-24 owner-selected recovery: identified the existing private provider-sources-1 release. Its POV and Magneto files do not match the earlier upstream SHA256 values; at the owner's direction the lock now uses the retrieved private-release hashes and preserves the original pins, with provenance and license review outstanding. Authenticated release retrieval and current 29-input acquisition succeeded; offline local restoration verified 29 and staging/primary adapter tests passed 28/15. This is not Kodi runtime or iPhone evidence. See ISSUE-402 and docs/SOURCE-PRESERVATION-STEP3.md.

CI diagnosis: logs for 9101164 show the future snapshot import test used runner Python 3.14, whose removed `uu` module breaks the upstream legacy email backport. The test now uses the workflow's provisioned Python 3.11 via `KODI_IOS_PYTHON311` (local fallback: current interpreter). The 3.14 incompatibility remains recorded as ISSUE-403; a new CI result is required.

Private release restoration follow-up: independently downloaded all 29 current locked provider assets from the existing private release, matched each by SHA256, and restored them through the local-only Python socket-guarded path. Real clean staging tests passed 28; primary adapter tests passed 15. Added a digest-based release-directory restore command with missing/duplicate rejection. The retained release copies improve recovery evidence but do not resolve provider/artwork/data rights, corresponding-source completeness, Kodi runtime or native closure. See docs/SOURCE-PRESERVATION-STEP3.md.

CI run 45470298700 at faa3e96 passed the corrected future test but review later failed in the unrelated sports-upcoming test on Python 3.14 (`urllib.response` attribute missing during import); root cause not diagnosed. The review job is still failed, not a full CI pass.

Provider rights work: inventoried metadata, notice filenames and image counts across the 28 current archives and inspected representative third-party headers. Preserved a separately pinned upstream Segno BSD notice for Jacktook's differing vendored Segno files. POV/Magneto origin, artwork rights, other embedded third-party terms and corresponding source remain open; see docs/SOURCE-PROVIDER-RIGHTS-REVIEW.md and ISSUE-404. The review is not a blanket license clearance.

2026-11-25 step 3: preserved the upstream cloudscraper 1.2.60 MIT notice after comparing its vendored files (10 exact, 10 differing, two absent at upstream paths); complete provenance remains open. Retrieved 179 Go module versions into isolated scratch and verified the cache; original-lock readonly ios/arm64 package listing used 62 external versions. A selected dependency, napping, declares GPL v3 without a separate license-like file. This is not a durable native mirror or a native build; see ISSUE-405 and the Go module inventory. CI for 50282fa passed both review and engine; prior native workflow may publish if its release tag is absent and was not manually triggered.

Kodi 21.3 reconstruction attempt: Debian bookworm x11 dependency trial omitted unavailable `libdisplay-info-dev`; installation worked, but the source clone failed container TLS certificate verification. A local-image retry with the host CA mounted exhausted disk while Docker duplicated the container filesystem, before source checkout. Only newly created Docker resources were removed; no profile was used. The rig and Crew runtime/service checks remain open (ISSUE-406).

2026-11-25 provider provenance: selected Magneto's 54 decompressed files exactly match a later public upstream 6.11.01 package despite differing ZIP hashes. The later upstream POV is version 6.11.04 and differs from the selected 6.11.03. This narrows provenance but does not prove the missing original commits, individual image rights or complete corresponding source; see the provider rights review.

2026-11-25 rig retry: cleared only orphaned Docker filesystem copies from our failed attempt, set up the environment CA in a new bookworm container, checked out Kodi 21.3 and recovered its SHA-512-pinned FFmpeg source after a local-mirror omission caused the first build to fail. The rig script now retrieves that source. The documented default release build-275 is absent; an existing build-621 supplied only packaged add-ons and Fuse into a fresh isolated profile. The compile and real runtime/service checks are still in progress; see ISSUE-406.

Kodi rig result: rebuilt and launched real desktop Kodi 21.3 with a fresh profile and verified current Crew plugin/module/artwork. The first controlled Crew adapter case failed because soupsieve was absent; after staging and enabling the locked 2.4.1 package, it passed twice, including after a restart. Crew's service started a local proxy and accepted TCP, but also logged a buffer-write exception both times; proxy functionality and the exception remain open. Other dependencies came from existing build-621, not full lock-only staging. No phone, real-stream, or offline-runtime claim. See ISSUE-407.

AirPlay TV handoff step 2 (ISSUE-393, 2026-11-20): `receiver_prepare()` prepares the third-party receiver's converted init and resume-position unit (video, and converted audio with a converted plan) through the converted plan's own grid when its master request arrives; the obsolete converted-segment-0 queue is removed (a zero start still gets segment 0); an init request now schedules after the resume segment. The step1 expected-red wrapper is a normal regression gate (`--receiver-handoff`, also in the full native run). Python AirPlay suites pass locally; the native gate has not yet run. Host evidence only: no AVPlayer, TV or phone result, no framework, IPA or merge.

AirPlay build611 seek/empty-segment log (ISSUE-393, 2026-11-20): the seek-restart cause is a stall reload at the player's stale clock; the server now keeps the receiver's latest jump and the reload resumes there with EXT-X-START (`kr_remux_recent_seek_target`, `kr_remux_set_resume`). The "empty segment" stop (stream 2 window after a jump, two packets, no I/O) gets one fresh audio reader with both attempts logged; its root cause is unproven. Native test `test_seek_target_and_empty_window` added; not yet run. Host evidence only.

AirPlay r69 candidate (ISSUE-393, 2026-11-20): native full run 44672682972 on 82bebbb passed host (3966+ checks incl. receiver handoff, seek target and empty-window tests), end-to-end and iPhone framework jobs; inspection 44674563427 verified IOS 14.0/SDK 26.2 and required exports. Archive SHA256 abcc6bc16c32c3fc3bb3644002ae42245ce38cd1e38ea6852641ee7d98e2b5e8, binary SHA256 6efa3c5e0338cee0d07e512e55cc0b780eabc4e99caed67c1932230abd65c785. Owner authorized publication of r69 and one combined testing IPA with the Sports fixes; PR50 stays draft and nothing is merged to main. Host evidence only; the phone/TV result is not established.

AirPlay r69 published and combined testing IPA (2026-11-20, owner-authorized): release kodi-airplay-r69 (publish run 44675687847 after a first run, 44675178398, was refused HTTP 403 creating the tag on a commit with workflow changes; the ISSUE-332 default-branch fallback and an asset re-verify were added). Asset sha256 abcc6bc16c32c3fc3bb3644002ae42245ce38cd1e38ea6852641ee7d98e2b5e8 matches the pin. Combined IPA: import run 44676131375 (build 612, branch claude/airplay-sports-combined at 2bbd629 = AirPlay branch + main + claude/sports-redesign), IPA sha256 0c9d4359cbe6fd3d713369905f5c19a210399850554bd1e451974b21a89603bb, release https://github.com/onlykappa/Kodi-Ios/releases/tag/build-612. PR50 stays draft; nothing was merged to main. Phone/TV results are not yet established.

AirPlay build612 log (ISSUE-393, 2026-11-20): the Apple TV picked audio track 2 while priming and background work were on track 1 and the one shared audio lane was kept busy for 11 s, so the TV timed out and the stall recovery gave up. Fixed in source (lane-wide audio demand, no speculative audio before the receiver asks, queued windows of other tracks dropped); native test added. A slow phone-to-TV transfer (about 2 Mbit/s that moment) is a separate, unfixed network factor. Owner asked for an IPA: a new framework (r70) and combined IPA follow the same verified pipeline. Host evidence only.

AirPlay r70 candidate (ISSUE-393, 2026-11-20): full native run 44680224991 on 3b62563 passed host (incl. test_audio_lane_follows_the_receiver), end-to-end and iPhone framework jobs; inspection 44681936855 verified IOS 14.0/SDK 26.2 and required exports. Archive SHA256 9a7edb041dca82f17133c4d2a53636be8d33455d80d435bc643830cc0dd74892, binary SHA256 e421f0b5067151ca2702bd7f941348be77a7cfc42fa5a1d5272e295a9d2ba883. Owner asked for an IPA after the build612 Apple TV log; r70 publication and a combined IPA follow. PR50 stays draft; nothing merged to main. Host evidence only.

AirPlay r70 published and combined IPA (2026-11-20, owner asked for the IPA after the build612 Apple TV log): release kodi-airplay-r70 (publish run after the ISSUE-332 default-branch fallback), asset sha256 9a7edb041dca82f17133c4d2a53636be8d33455d80d435bc643830cc0dd74892 matches the pin. Combined IPA: import run 44682492288 (build 613, branch claude/airplay-sports-combined at 6996d38), IPA sha256 2692dea73e376bb4fe205f91a7833a69e1e8815bbfc88becd67290fae16426eb, release https://github.com/onlykappa/Kodi-Ios/releases/tag/build-613. Owner's next log (build612, r69, downloaded show) showed 64 audio requests waiting over 2 s (worst 10.4 s) from the shared audio lane (fixed in r70), Drive-bound reads (75-150 range requests a minute, about 0.5 s each) as the remaining buffering factor, and the r69 seek-target resume working ("resuming at 498.5 s, the seek the viewer made"). No subtitle taps are in that log, so the subtitle report is not yet diagnosed (Download and apply needs a SubDL/OpenSubtitles key). PR50 draft; nothing merged to main. Host evidence only.

AirPlay read-ahead (ISSUE-393, 2026-11-20, owner approved after the build612 downloaded-show log): video windows made ahead 3 -> 5 and the lead 12-18 s -> 24-30 s (audio 12 -> 18 s); corrects the earlier "slow Wi-Fi" reading (cached windows reached the TV at a median 36.5 Mbit/s). Native test test_video_lead_is_long_enough added; a framework (r71) and combined IPA follow the verified pipeline. Host evidence only.

AirPlay r71 candidate (ISSUE-393, 2026-11-20): full native run 44762248382 on bdc7185 passed host, end-to-end and iPhone framework jobs; inspection 44765342540 verified IOS 14.0/SDK 26.2 and required exports. Archive SHA256 71fdd0feacaf09d4338566436cd57beda0b3090f340df6c35f1d25bef6173e64, binary SHA256 9450dea08a99068be733bb7dad6e71d91654be1336c50ece09d6acf023958bd7. Owner approved the read-ahead change and the retry-test wording and asked for the IPA; r71 publication and a combined IPA (with the Sports today's-games fix, ISSUE-399) follow. PR50 stays draft; nothing merged to main. Host evidence only.

Sports game rows (owner request 2026-11-20, approved mockup `docs/design/sports-list-rows.html`, plain league tag): the hub's Up next (now four games) and Upcoming (and so the league pages) use one new row: each team's real ESPN logo with its short name and record under it, the league code over the start time between them; an event with no second side (golf, F1) gets a title form. Row height 228 units (85 pt), type sizes are the policy's three (time 15 pt, name 13 pt, record and tag 11 pt). Crests are fetched once at 96 px through ESPN's image resizer (`sports_logos.small`, kept in addon_data like the league logos). New `sports_rows.py`; tests `test_sports_landing.py` and `test_sports_upcoming.py` updated. Evidence: unit tests pass; desktop Kodi rig screenshots of the hub and Upcoming with live ESPN data match the mockup (class: desktop Kodi rig; not on the phone). Home page then reworked to the owner-approved `docs/design/sports-home-tiles.html` (2026-11-20): Live now 100 pt, Upcoming and Leagues slim 56 pt buttons directly under it (title, one detail line such as "157 games", chevron), Up next lists today's games still to come (up to 12; owner: scrolling the home page is fine, and only today's games), one grey line "No more games today" when none are left, the league tag and time centred between the teams (the first four rows and both buttons fit above the tab bar; drawn to the real 1080 x 2090 unit canvas). The slim tiles' textures are drawn at their own size so the corners are round. The Upcoming button no longer says "· N more today". Not verified in the rig: the grey (nothing live) card in the new size. Phone check pending.

Library playback fixes from the build 615 log (owner, 2026-11-20; branch claude/library-playback-fixes, no IPA yet): ISSUE-400 season row on a downloaded show's season page (rig-checked with a fake show), ISSUE-401 Subtitles menu shows one row per language with English CC, no UND and no broken tracks, ISSUE-402 Drive proxy memory block cache and 24 MB read-ahead plus a per-request range log. Host tests pass; nothing is proven on the phone. Open: why the subtitle tracks show nothing (needs a log with CC on during dialogue), and whether to keep played video on the phone's disk for instant seeks.

Playback cache (owner decision 2026-11-20): `drive_cache.py`, wired in `service.py` and `drive_proxy.start(cache_dir, wifi_ok)`; see ISSUE-402. Not in an IPA yet.

Subtitle fix (ISSUE-406, branch claude/library-playback-fixes, no IPA yet): Download and apply now applies at once and verifies by speech in the background; added stream and file-track diagnostics for the unexplained "CC on, nothing shown" case.

Sports source checking and ranking (owner 2026-11-20, ISSUE-407/408, branch claude/library-playback-fixes, no IPA yet): a tapped source now joins a queue of the game's other sources, is verified by what is really playing, falls through to the next when dead or frozen, and sources are ordered by what worked before (`sports_stream_health.py`). Also no more empty `&stamp=` / empty TMDb id folder requests.

Build 617 log fixes (owner 2026-11-20, ISSUE-409/410, branch claude/library-playback-fixes, no IPA yet): a downloaded subtitle stays on when the menu reopens and is offered for English (embedded empty tracks are hidden); the playback cache follows several stretches of the file so seeking back and forth stops thrashing. ISSUE-411 (screen turning on exit) needs a native Kodi build: proposal recorded, not applied.

Scroll smoothness (owner 2026-11-20, ISSUE-412, branch claude/library-playback-fixes, no IPA yet): Upcoming opens a 30-row window unless the list is longer, Leagues has 36 slots instead of 80, and a scroll probe logs the frame rate per window while touched. Favourites as a native grid is the next step once the phone numbers are in.

Umbrella open speed (owner 2026-11-20, ISSUE-413, branch claude/library-playback-fixes): the version page lists sources that opened fast on this phone first and remembers which never opened; the stream-opening log says whether the origin answered. Home staying loaded behind a video was checked and left alone.

Build 618 log fixes (ISSUE-414, branch claude/library-playback-fixes, no IPA yet): subtitle search for Drive episodes, shared Sports sources so a live game opens with them, ESPN answer kept on the phone so Sports pages open at once, no white line, no spinner over the opening card, Continue resumes an Umbrella episode from its last link. Seeking and the scroll probe: findings recorded.

Build 622 flicks and captions (ISSUE-424/425, branch claude/library-playback-fixes, no IPA, no native build yet): the flick cause is found by reading Kodi 21.3: the window under a modal Python page overwrites the page's "scroll with inertia" answer to `GUI_MSG_GESTURE_NOTIFY`; native patch r35 keeps an accepted answer (written, applies to pristine 21.3, host-tested as text only; the r35 build and a phone test are pending, and the IPA still carries r34). Captions: no cause yet; the log now gives each embedded track's fragment span next to the picture's, to separate empty tracks from wrongly timed ones from a drawing problem. Host tests only; nothing is proven on the phone.

- 2026-11-21: AirPlay r72 pinned (cue-length fix for converted copies, ISSUE-424): candidate run 44946538854 on 4ac58a0, inspection 44948056178, archive sha256 68dd3735…49d2a9. Host evidence only; it reaches the phone in the next IPA and only for newly prepared copies.

- 2026-11-21 (build 639 log 9f7b4ab2): ISSUE-432 (Continue/Umbrella opening: capture yields, link check no longer fails on a slow server, decline reasons logged), ISSUE-433 (Next Episode 502 from the abort hold), ISSUE-434 (subtitle search for Umbrella episodes knows the show/season/episode). Host tests only; not built. Live-game "error before second source" needs the log of that run (not in 9f7b4ab2, which starts after it).

- 2026-11-21 (build 639 log fd1d028c): ISSUE-435 (Umbrella cache wait skipped on a slow server, speech check retries, caption repair after r72) and ISSUE-436 (Sports sources searched from 30 s after launch, a game page warms its Crew folder so a tap lists nothing, timing lines for Crew's hand-over). Host tests only; not built.

- 2026-11-21 (build 646 logs aec66fce, d8f39741): ISSUE-438 (slow-server memory per family and on disk, bigger kept opening, busy link is not a dead link, a tap joins the warm Crew listing, background Crew listings yield to a moving screen, SubDL zips with another season number). Host tests only; not built.

- 2026-11-21: Live Now line merged into the Sports build line (8580eac); ISSUE-439: instant loading circle on a Continue tap, automatic subtitles when none is usable, Umbrella subtitle key from Continue Watching, fewer refused debrid ranges. Host tests only; not built.

- 2026-11-21: ISSUE-440/441: a live game's page keeps looking by itself; Crew walks answer for 3 minutes, visit productive folders and each game's last folder first; any recent Umbrella title reopens from its link. Host tests only; not built.

- 2026-11-21 (build 653 logs 5ee55982, d63069c3): ISSUE-442: background source look at 25 s and only while the screen is idle, failed Sports sources retried and no longer taken for a cancel, debrid links read serially through the cache, Continue's subtitle search knows its show. Host tests only; not built.

- 2026-11-26 (PR #56, branch codex/source-resilience-roadmap): source-resilience steps 3 to 14 and 17 to 20 built with host tests (contract, first-party searches of ten sites, fresh resolution, backup playback, picker policy, Sports matching, health, packaging from preserved inputs, own AllDebrid sign-in, direct peer-to-peer route, peer rules, metadata outages), the step 13 matrix (25 scenarios) and the step 14 desktop-rig run (real Kodi opened guarded file/HLS, an internet HLS stream and a loopback torrent stand-in with the clock advancing). ISSUE-488 to ISSUE-495. Not done: the phone, real AllDebrid, real swarms, the iOS Elementum engine, any on-screen control for the new routes, an IPA. See docs/archive/SOURCE-RESILIENCE-HANDOFF.md.

- 2026-11-26 (branch claude/quirky-goodall-7dgyfu): add-on page redesign, mockup step only. `docs/design/addon-info-mockups.html` proposes one portrait page for every add-on (replacing Arctic Fuse's `DialogAddonInfo` on the phone): hero, one primary capsule (Open/Install/Update), grouped rows for Enabled, Versions, Dependencies, Changelog, About and full description, and a Versions sheet. Mockup evidence only; nothing implemented, no rig render, no device check. Awaiting owner approval of the mockup. Also seen in the supplied log: `GetDirectory - Error getting addons://search/` when the My add-ons "Search" pill is used (not yet investigated).
- 2026-11-26 (same branch, build 766 log a23034c0): install-from-repository mockups added (frames 6 to 8 of `addon-info-mockups.html`): repository list, the dependency prompt, install progress. The log does not name the white "OK" box: the skin file is logged only on first load and no click is recorded in it. Its timing fits Kodi's pre-install dependency prompt (tap Install 14:20:43, box until 14:20:51, then tzdata, pytz, jetextractors, loopguide and the-loop install). Which Kodi window it is must be confirmed in the rig before restyling. Mockup evidence only.
- 2026-11-26 (same branch, build 766 log 4ae7ed10): `docs/design/addon-pages-mockups.html` adds the surrounding add-on pages: Add-ons front page, My add-ons (with a scroll index), Available updates, Install from repository, Install from zip file, Search, Event log. Mockup evidence only. Logs also show `addons://search/` failing to load after a search is entered (separate bug, not yet investigated) and the search prompt being the iOS keyboard window.
- 2026-11-26 (same branch): zip-install mockup revised (owner: lead with the iPhone Files app, drop Home folder and network sources). Open decision: Kodi reads only its own sandbox (Documents/Kodi, Inbox, Kodi Downloads), so a "Files" row that reaches iPhone Downloads / iCloud Drive needs a native document picker (UIKit) that does not exist yet; "Shared with Kodi" (Inbox) and "Kodi folder" work without it.
- 2026-11-26 (branch claude/quirky-goodall-7dgyfu, PR #58, no IPA yet): add-on pages built in the portrait skin from the owner-approved mockups (ISSUE-504). `addon_info_page.py` (one portrait `DialogAddonInfo.xml` pressing Kodi's own buttons), Add-ons front page without pills, tall add-on rows (two-line names, Install / Update / Installed from Kodi's item properties), Event Log rows, zip file browser page (Home folder shown as Kodi folder), Changelog row (`addon_changelog.py`) and the Dependencies sheet's icon no longer on top of the text. Evidence: desktop Kodi rig renders (build-766 add-ons, Kodi 21.3) of the front page, My add-ons, repository list and Video add-ons (real Kodi repository data), the add-on page top and scrolled, Changelog, Dependencies, Versions alert, Event Log and the zip browser; test_pages, test_portrait, test_settings_page, test_native_ui, test_glassbar, test_notices pass. rig_smoke: 1 of 19 passed, the other 18 fail on `Unknown addon id 'plugin.video.umbrella'` from the bootstrap's own pages (Umbrella is not in the build-766 IPA the rig takes its add-ons from), not from this work; it is not a regression signal here. NOT done: native Files picker, The Loop's own notice window, Search (the `addons://search/` load error), Install / Update flows and an add-on with an update waiting, anything on the iPhone.
- 2026-11-27 (same branch, PR #58): The Loop's own notice window restyled as a portrait sheet (`loop_notice.py`, service thread every 20 s, `scripts/test_loop_notice.py`; rig render with a short and a long text; the real pinned 8.4 file replaced and re-checked as unchanged). Add-ons Search page: title, icon and a hint behind the keyboard; Kodi's "addons://search/ failed" log line explained (a cancelled or empty search). Add-on rows now wrap long names with a textbox (a label in a list row cuts the name with "..."; found in the rig on a search result "Media sources - JetProxy"). Still host and rig evidence only; nothing on the iPhone; native Files picker not built.
- 2026-11-27 (same branch, PR #58): add-on Search now follows the native search field like Settings search (`addon_search.py`, `resources/lib/addon_search.py`, `test_addon_search.py`): a Search field on the add-ons pages, Kodi's own Search row hidden, no Kodi keyboard when the native field exists. Rig evidence uses a stand-in that types into the same Window(Home) properties; the real native field and keyboard need the phone.
- 2026-11-27 (same branch, PR #58): mockups for the rest of installing, awaiting owner approval before any code: `docs/design/addon-install-mockups.html` (pick a zip file, confirm, unknown sources, install progress, Downloading list, done, failed, The Crew's own window). Mockup evidence only. The iPhone Files picker (native, untestable on Linux) is part of frame 1 and would arrive marked untested.
- 2026-11-28 (same branch, PR #58, no IPA yet): install pages built from the approved board (ISSUE-505): the blank "OK" sheet fixed (Kodi's dependency prompt can be confirmed), install progress on the add-on page, zip route (`addon_zip.py`, `zip_install.py`, our own front-page buttons), The Crew's version window (`crew_notice.py`), and the iPhone Files picker in `build-glassbar.sh` r7, which is untested ObjC. Rig-rendered where possible; Kodi's real install box and the picker are not verified.


## 2026-12-01 — Direct Google authentication cleanup

Repository-only removal of the retired authentication deployment, helper, patcher,
settings and tests. PKCE/loopback consent, app-file scope, owned-token refresh, the
existing sign-in screen and its bounded wake marker remain. Packaged third-party
auth files and obsolete endpoint configuration are replaced/removed with exact
pinned-file hash guards; unexpected upstream content fails the build. Unknown grants
set the existing account-specific sign-in-again state without a network request.
DEC-075 and ISSUE-568 record the decision and Library marker repair.

Validation: all 298 distinct registered workflow commands pass after two retests;
six duplicate entries also pass. Portrait took 369.25 seconds. The matrix DNS fixture
needs .invalid in NO_PROXY for this host's HTTP proxy; tripwire unchanged. Setup
source assertions now read the moved direct-only build helper. Project/UI checks,
Drive config/research checks and real-pinned-source fake-Google flow pass. Existing
LFS archives were hydrated and isolated Python 3.11.18 installed for bytecode tests;
no dependency, archive or image changes. Details: reports/direct-google-validation.json.

Remaining gate: the literal requested broad grep matches one pre-existing preserved
Crew provider ZIP containing an unrelated guide endpoint. Text source is clear.
Archive unchanged per provider scope; owner clarification requested before opening
the PR. No real Google or iPhone validation, IPA publication, release, merge,
infrastructure, secret or variable changes.


## 2026-12-02 — Reimagined startup and Umbrella independence, PR #78

Owner authorized one testing IPA, then narrowed scope: no new checklist. Removed
that uncommitted UI/controller/state and its wiring; keep Claude's existing sign-in
pages, setup card and reminders. Existing watch-choice/source picker now route
without Umbrella to AllDebrid or confirmed P2P. Manual direct downloads reach
Elementum; quiet/automatic work does not. Recovery preserves the current skin and
archives only setup journals/backups, not account/queue data. Added independent
TMDb Helper Trakt presentation using the existing sheet design and pinned-source
guards. Actual desktop Kodi 21.2 fixture renders verify the chooser (simulated
Elementum availability, absent Umbrella, synthetic signed-out state) and TMDb sheet
(synthetic code, no OAuth account call). Not native/iPhone or live-peer evidence.
Native cache reset fixed; ARM runner unavailability required documented Intel
runner. Run 46775066853 is building; existing native pin remains unchanged pending
artifact verification. Broad host results and active gates are in
REIMAGINED-STARTUP-PROGRESS.md. No main merge.

## 2026-12-02 — Owner reconfirms first-run checklist; fresh-profile and Sports repairs

PR #78 now includes the explicitly reconfirmed existing checklist, with Allow
inset and footer anchored for short/tall portrait canvases (DEC-078, ISSUE-580).
Fresh launch presents it before mutating/generating the skin. Saved receipts and
completed-upgrade detection prevent repeat prompts; existing account flows and
Settings/Home reminders remain. Optional Trakt no longer prompts automatically.
Fresh packaged update policy now matches the intended later housekeeping policy;
early per-add-on protection and a coalesced watchdog replace notification Timers.
Sports workers prioritize Crew and recover from thread-start refusal without
stuck refresh flags or losing cached sources. No internal ID or native pin change.

Actual build885 comparison and owner build912 log remain the evidence baseline.
Desktop Kodi21.2 render confirms checklist text fit (including Allow); synthetic
host tests cover routing, launch receipt, skip, burst coalescing and worker failure.
Automatic iOS presentation, sign-in, reduced startup time and Sports playback still
need device verification. Final test/build status: REIMAGINED-STARTUP-PROGRESS.md.

## 2026-12-01 — Duplicate Library status preparation row (ISSUE-573)

Owner build-885 screenshot/log: summary one conversion, page two identical rows.
Reproduced the page selecting an extra lane as both main and lane row. Partition
worker roles once; preserve same-title distinct jobs and numeric lane zero. Six
slim-status, 59 library-status, 42 work-state and 17 library-page tests pass (124
checks); project and UI-guidance checks pass. No layout changes; desktop rig absent,
new phone verification pending. No IPA, release or merge. Next: review PR and, if
separately authorized, test an IPA with only an extra preparation worker active.

## 2026-12-01 — Missing-TV fresh parent-list diagnostic (ISSUE-572)

Build 883 still finds no TV root after the owner's rename/restart. The scanner's
folder lookup already makes fresh GETs; it does not use Drive.folder's upload cache.
Added an opt-in, missing-TV-only parent listing probe with fixed name-free count
categories, explicit incomplete/error states and bounded sampling. Actual background
scan logging is covered by a regression test. No file operations, discovery behavior
change or permission diagnosis; no UI changes. Phone result pending an authorized
build. No IPA publication, release or merge.


## 2026-12-01 — Expanded movie/TV folder and scan diagnostics

Owner confirmed 105 episodes after moving files into the newer folder. Both sections
use fresh exact-name/parent lookup, not cached upload IDs. Expanded PR #74 diagnostic
callback to healthy scans, anonymous selected/candidate root correlation, movie naming
variants, empty/revisited folders, scan duration, file-ID deltas/media selection and
metadata/readiness counts. Details and uncertainty in DRIVE-FOLDER-DIAGNOSTICS.md.
No discovery behavior, scopes, files, UI or queue execution changes. New diagnostic
phone validation pending; no further IPA, release or merge authorized. Removed the
previous build-ipa label before pushing to prevent an unintended second publication.
Validation: 208 tests pass across drive_folder_probe (16), library_scan (36),
prepare_downloads (62), library_refresh (17), log_hygiene (8), diagnostics (16),
drive_library (23) and listing_cache (30). Project/UI-guidance and diff checks pass.
Full CI suite not rerun locally; no live Google calls or new phone validation.

## 2026-12-01 — AllDebrid verified recovery and supported-host checking

Owner authorized work following PR #62 review. Implemented bounded failed-magnet
restart in the fetch poller with account/hash/ID/status checks, durable shared attempt
markers, concurrent enqueue preservation and reset stall timers. Integrated worker
checks cached public host/stream/redirector domains at unlock, with metadata-failure
fallback and unchanged source health. No remote deletion: exclusive ownership not
established. Corrected PR #62 roadmap; cache batch API and streaming picker remain
unverified/deferred. See ALLDEBRID-EXTRAS.md and ISSUE-574. No IPA, release or merge.
Validation: 208 tests pass: alldebrid_extras 18, debrid_drive 72, alldebrid_busy 5,
terminal_copy_errors 27, debrid_account 17, umbrella_recovery 23, download_e2e 8,
source_health 19, debrid_ready 11, debrid_token 8. Project/UI-guidance/diff checks pass.
Recovery reservation is atomic under the queue file lock; a second stale worker is
covered. Existing fixture ResourceWarnings remain. Full CI suite not run locally;
no live AllDebrid account or iPhone validation. Next: review implementation PR and
owner-approved live failure/hoster testing; no IPA publication requested.
## 2026-12-05: Sports streams page mockups (for approval)

`docs/design/sports-streams-mockups.html` (mockup, browser rendering, not Kodi): redesign of the Sports game page streams list with Mb/s, watching count, per-source loading status, quality chip and Play. Based on the owner's screenshot; the page itself was not found in the repo. No code yet; waiting for owner approval.

## 2026-12-05: Sports streams section built (host and desktop-rig evidence only)

Built the approved `docs/design/sports-streams-mockups.html` on the Sports game page. Rows lead with the picture (small HD from 720p), then "6.1 Mb/s · 214 watching"; speed bars only where a speed was measured; no source names, no add-on names. Ranking (`sports_source_rank`): state, then picture tier, then watchers, then speed. The big button is a non-pressable "Finding a good stream" until a stream measured at 2 Mb/s or more is ready, then Play, which plays at once; after 20 s with nothing that fast it becomes "Play anyway" with an orange note. The round button on a row plays that stream at once (the old tap-a-row sheet is no longer opened from a row). Three rows show, "Show N more" expands, and a long expanded list scrolls inside a 4-row window. Crew and Loop streams cannot be measured: they show only their claimed picture and watchers, no bars. Row play buttons changed from a thin outline to a soft filled disc after the owner called them cheap.
Evidence: `test_sports_source_view.py` rewritten (13 tests), `test_sports_game.py` updated (46 tests), all sports tests pass. Desktop-rig screenshots of the finding, ready and long-list states were viewed (rig, not phone). Not verified: touch scrolling of the nested list, the slow/empty states in the rig, the phone. No IPA, no PR.

## 2026-12-05: Test build with only our scrapers (Sports)

`sports_provider.CREW_AND_LOOP = False`: Sports no longer asks the Crew or the Loop for a game's sources; `HybridProvider.use_crew = False` ends the search when our scrapers do. Crew/Loop code is kept for now (DEC-090). Tests: `test_sports_hybrid.py` (2 new), sports tests pass on the host. Rig re-check of the "open failures" found a harness fault (SCRAPERS.md).

## 2026-12-05: GolyGoals feed scraper (StreamEast)

`own_strm.py` (feed decoder, pure Python AES-GCM) and extractor `GolyGoals` in `own_sources.py`; see SCRAPERS.md. Host tests pass (`test_own_strm.py` 7, sports and own tests). Sandbox network only; rig playback and the phone are not done.

## 2026-12-05: Own sources can be played (ISSUE-625)

Build 1041's log showed our scrapers finding streams but every tap failing: `sports_jet.play_one` had no branch for our own sources and fell through to the refused JetExtractors. Added it (direct, or through `own_proxy`, held while it plays) with `test_sports_own_play.py`. Host tests only; the layout complaint (blank gap, unchecked rows showing little) is not fixed or explained yet. No PR or merge.

## 2026-12-05: Pick traces and the backup size unit (ISSUE-624)

Fixed the backup sheet showing bytes as GB (`provider_fallback.size_gb`) and added `pick_trace.py`: one "Kodi iOS pick:" log line per pick and per backup attempt (provider, quality, GB, debrid, cached state, seconds, outcome; no links, hashes, tokens or ids). The reason the picked AllDebrid row did not play is NOT known; the next owner run with the new build will show it. `claude/torbox-debrid` changed the backup resolve and the key sharing into Umbrella, not Umbrella's own resolver; whether it caused this is unproven. Host tests only (`test_pick_trace.py` and the picker, fallback and search tests); not rendered in the rig; nothing proven on the iPhone. No IPA.

## 2026-12-05: Settings > Providers (real data), first version

New row **Providers** in Settings (between Media and Library) opens `providers_page.py`, built on the existing `IOSSkinList.xml` list page (the one Skin Settings uses), so no new skin XML. Data is `resources/lib/own_providers.py`:

- **The list** is `own_sources.EXTRACTORS` (16 scrapers today), so it cannot drift from what the Sports search asks.
- **Check all / Check this provider** run the scraper's own `events()` and `streams()` through the phone's fetch and store the result in `addon_data/service.kodi.ios.bootstrap/own-providers.json`: games listed, on now, how many of up to two tried gave a playlist that really answered, seconds to the first one, the site's HTTP number when it refused. Manual only; nothing runs on its own. A listing that gives no start times is tried and says so; a listing with nothing on now is "Listing works", never "Working".
- **The switch is real:** `own_sources.find()` skips a scraper that is off (log line `off: <keys>`), so turning one off changes what the next search asks.
- Fixed on the way: `OnDemand` and `GolyGoals` shared the key `h` (ISSUE-627).

**Proven (desktop Kodi rig, 2026-12-05):** the page renders, Check all ran 16 real checks against the live sites (6 working, 6 listed only because nothing was on, 4 gave no stream), the provider page renders with its real numbers. Host tests: `test_own_providers.py` (11), `test_providers_page.py` (7), `test_settings_page.py`, `test_own_strm.py`.
**Not proven:** the phone. The rig is not the iPhone (no touch, SF font, safe areas) and its network is not the phone's, so results there can differ from the phone's.
**Differs from the approved mockup (`docs/design/providers-mockups.html`):** a plain list, no status capsules, no Streaming/Downloads tabs, no Add provider, no totals tiles, no check-finished sheet, no per-row progress bar. The Downloads tab and Add provider need a reader per site and were not built. Rig screenshots are not in Git. `test_settings_sections.py` fails on the base branch too (it expects a PVR section the app removed).

## 2026-12-05: Providers page, capsules and mockup layout (second version)

Replaced the plain list with two dedicated windows built from the approved mockup (`IOSProviders.xml`, `IOSProvider.xml` in `settings_page.py`): the totals card (providers, working, need a look, not checked), Check all (white) and Stop checking (while a run is on, with the "Checking n of N" card and a bar), a BUILT IN section, rows with a lettered tile, the name, what the site was seen to cover (or what the check found), and a coloured status (green Working, orange No stream or Blocked, grey Listing works or Not checked or Off), and the provider page with the tile, status, Covers, LAST CHECK rows, the Use switch and Check. Every value is the stored result of a real check (`own_providers.py`); nothing is sample.
**Reviewed against the mockup (desktop rig, not the phone):** matches boards 2, 5 and 6 in layout. **Differences, on purpose:** no Streaming/Downloads tabs and no Add provider (each needs a reader per site; mockup open question 3 is unanswered), "not checked" counts listing-only sites too (nothing was tried for them), tiles are the name's initials in a colour from the site's key, and "Covers" is what the site's own listing named at the last check, so it is empty before one. The check-finished sheet (board 7) is not built: results appear on the rows as each finishes. Hosts tests: `test_providers_page.py` (12), `test_own_providers.py`, `test_settings_page.py`. The rig needs `kodi_rig.py generate` after a new window file is added.

## 2026-12-06: The Loop and the Crew cut (DEC-094)

Add-ons retired once at start-up, hooks and modules deleted, Sports own-sources only, `docs/DEPENDENCIES.md` written (Umbrella gaps listed). Full suite: only the ten earlier failures remain (`test_portrait` needs about 220 s, over the loop's 120 s limit). `check_project` passes. Not proven on the phone; no build.

## 2026-12-06: Providers page coded: Streaming & downloads and Sports tabs

`stream_providers.py` (the 22 real adapters in three groups, manual check with one well-known title, a streaming switch that `independent_sites.search_all` honours), `providers_page.py` (tab state, group headings, 28 slots, per-provider page "Use for streaming"), `settings_page.py` (segmented tabs 9101/9102, heading rows, switch label from a property). Tests: `scripts/test_stream_providers.py` (11) and `test_providers_page.py`.
**Reviewed on the desktop Kodi rig, not the phone:** both tabs and a provider page render; a live check of Torrentio from the rig gave 26 sources in 0.2 s (rig network, not the phone's). **Differences from the approved mockup, on purpose:** no "Add provider" row and no "Use for downloads" switch (both need the download engine that replaces Elementum, a later step); Check all runs the open tab only. Rig screenshots stay out of Git.

## 2026-12-06: Umbrella gaps 1 to 3 coded (DEC-095)

Stream row = own sources; AllDebrid cache check (`AllDebrid.cached`, magnet/instant); ranking with connection limit, speed memory and a Choose-a-version sheet (`own_play.version_rows`). Tests: `test_own_pipeline` (43), `test_watch_dialog` (17). Not proven on the phone; no build; the AllDebrid endpoint is unverified on a live account.

## 2026-12-06: Build 1047 phone log and the stream quality picker mockup

Owner's log (build 1047, two shows): our own route played both, `find` answered from several sites (eztv, limetorrents, meteor, torrentio, zilean on one; apibay, knaben, torrentio on the other), play took 3.9 s and 5.1 s. **Findings:** the AllDebrid cache check failed (`check service=debrid outcome=error:Problem`, every row `unknown`): `magnet/instant` is refused for this account/API, as the public docs implied, so rows are tried in the automatic order and the call wastes about half a second; the connection limit was 4 Mbit/s (a guess length of 45 min), so the best match was a 0.9 GB 1080p; several sites answered late (`pending`) or were refused (kick4ss, torrentdownload). The owner noted it never asked which quality. Mockup only, no code: `docs/design/stream-quality-mockups.html` (second version after the owner found the first "hideous" and did not want sources shown: a plain quality sheet after Stream, Best match first, qualities only; Settings > Streaming setting and its choices). Awaiting approval.
**Mockup v3 (same day, owner chose the Elementum season card look, "no Build Season"):** `docs/design/stream-quality-mockups.html` now shows big quality cards with a Play button (no sources), the 4K may-buffer sentence, Settings > Streaming with Auto select and "Keep my quality for a season", and the next-episode banner. Awaiting approval; no code.
**Mockup v4:** no Play button, one tap on a quality plays it (tapped card shows a spinner); same file. Awaiting approval; no code.
**Mockup v5:** tags fixed (one size and position on every card, pills beside the quality name, equal card heights, shorter lines); spinner restored. Awaiting approval; no code.
**Mockup v6:** quality names smaller (26 to 21 pt), cards 58 pt. Awaiting approval; no code.
**Mockup v7:** movie boards added (every quality found, only some found, Auto select banner). Awaiting approval; no code.

## 2026-12-06: Stream quality picker coded (DEC-096)

`stream_quality.py` (cards, props, switches, season memory, banner, the sheet window), `IOSStreamQuality.xml` (`pages.stream_quality_sheet`), `own_pipeline.run` takes a quality from `choose` and tries that quality's sources first (`Result.quality/wanted`), `own_play.make_chooser` (Auto select, kept season quality, sheet), Settings > Customisation > Streaming, the version-source sheet and `OwnPick` removed. `Refusals` stops the AllDebrid `magnet/instant` ask for 6 hours after a refusal. Tests: `test_stream_quality.py` (new, in `import-review.yml`), `test_own_pipeline.py` (46). Desktop Kodi rig renders checked (sheet, tapped state, settings page); screenshots stay out of Git. Not proven on the phone; no build started.

## 2026-12-06: Auto-play next episode coded (DEC-097)

`binge.py`, `next_episode.play_after`, the service hook and the Streaming settings row. `test_binge.py` (9 tests, in `import-review.yml`). Not proven on the phone; no build started.

## 2026-12-06: Umbrella rows and settings removed

Service start-up no longer sets Umbrella's notices, CocoScrapers default or streaming-only flag, and no longer copies debrid keys into it (`setup_state`). Watching guide: Stream / Download switch, no Umbrella wording; sign-in texts cleaned. `test_how_it_works` updated. Known, not from this change: `test_conversion_speed.test_read_ahead_while_a_video_plays` fails on the branch before and after (it matches a line of `drive_proxy.py` that changed); not fixed here.

## 2026-12-06: Up Next and Still watching mockups

`docs/design/up-next-mockups.html` (Up Next card with 5 s countdown, the starting state, Still watching after 3 in a row, the settings row). Awaiting owner approval; no card code. Auto-play stops after 3 episodes in a row with a notice meanwhile.

## 2026-12-06: Continue Watching artwork for own-route titles (ISSUE-640)

Cards for titles streamed through the own route had no poster: the route recorded no artwork. It now fetches it from TMDb by id (cached), keeps it across plays, and Continue heals cards already saved without art (3 lookups per listing). Host tests pass; not proven on the phone.

## 2026-12-06: build 1051 phone log read; quality sheet poster fix and three new mockups

Log: AllDebrid check works (cached=10/12), own-route art recorded, retired add-ons removed, no play through Umbrella (its services still start). Sheet poster fixed (ISSUE-641). `docs/design/stream-quality-sheet-v2-mockups.html`: compact list, tiles, best first; awaiting the owner's pick. No sheet code change beyond the poster.

Owner picked direction C (best first) and asked for the show's picture across the top so the page fills the screen. Mocked as C3 (episode), C4 (after a tap) and C5 (film) in `docs/design/stream-quality-sheet-v2-mockups.html`; awaiting approval, no sheet code yet. Open for the code: the picture is the show's fanart (already saved with the Continue art), so a window with a top image and the content below, not a bottom sheet.

Quality sheet mockups, round 3: owner asked for more modern; boards E (refined: taller picture, Play with a mark, three quality tiles, round close) and F (minimal: Play plus plain labels, no sizes, badges or footer) added to the v2 mockup file. Speed display was considered and dropped (owner: "no i dont like that"). Awaiting a pick; no sheet code yet.

## 2026-12-06: quality page coded as mockup C3 (DEC-099)

`pages.stream_quality_sheet` is now a full-screen page (fanart, logo, meta line, big Play, OTHER QUALITIES list, Cancel and back). `stream_quality.arrange` puts the Best match quality in slot 1 (Play) and the rest in order; `props` carries fanart, clearlogo and meta; `own_play.page_art` fetches them (TMDb by id, cached; the movie lookup now keeps rating and genres). The "Always pick for me" switch is gone from the page. Tests: `test_stream_quality` (22). Desktop Kodi rig: the sample page and the tapped state render as the mockup (stand-in picture); screenshots not in Git. Not proven on the phone.

## 2026-12-06: Umbrella removed from the phone (DEC-100)

Added Umbrella and its repositories to the retired list, gated on the debrid keys being saved in the app first. Removed the `without_umbrella` build flag, the service hooks and `umbrella_trace`. Tests updated (`test_retired_addons`, `test_speed_fixes`, `test_service_start_order`, `test_bundle_syntax`, `test_pages`). Left in place: the Umbrella helper modules that live code still imports, and the Sports Crew/Loop route modules (needs a Sports rig pass). Not proven on the phone.

## 2026-12-06: Up Next and Still watching coded, Kick4ss and TorrentDownload off by default (DEC-101)

`up_next.py`, two landscape windows, `Binge.tick`, a service thread; `test_binge.py` now 18 tests. `stream_providers.DEFAULT_OFF`. Host tests pass; not seen on the rig or the phone.

## 2026-12-06: quality picker is the compact 2x2 card (DEC-102)

`stream_quality.arrange/props` fixed order and "Opening %s…", `pages.stream_quality_sheet` rewritten, tests (23) and rig cases added (`stream_quality_4k/720/sd`; no MAY BUFFER pill). Desktop rig only; phone not proven.

## 2026-12-06: quality card opens at once; Up Next card with a picture (ISSUE-645)

The card opens first and fills in; the poster is saved as a file; a second tap is held back; Up Next/Still watching pills fixed and the Up Next card shows the show's picture. Tests pass; rig looked at; not proven on the phone.

## 2026-12-06: Kick4ss tries six domains; Apibay is shown as Pirate Bay (ISSUE-646)

`Kick.mirrors` and `_one` fallback; Providers label. Tests pass; the phone has not tried it. Kick4ss stays off by default until the phone's Check shows an answer.

## 2026-12-06: audit and plan for own downloads and the removals (no code changed)

Wrote `docs/REMOVAL-AUDIT.md` and `docs/OWN-DOWNLOADS-PLAN.md`, DEC-103 (proposed). Findings from the build-1062 IPA and the repo: Umbrella (24.7 MB, 1,980 files) and `script.module.jetextractors` are still bundled
(Umbrella is deleted at first start); The Crew and The Loop add-ons are not in the IPA, their Sports routes only run if the add-on folder exists; `provider_fallback_hooks`/`umbrella_picker` still serve Download and the peer
offer; the `gifted-tesla` branch edits the same Sports files; Elementum is about 56 MB of the IPA. Desktop rig setup started in the background. Docs only; no build, no merge.

## 2026-12-06: Umbrella dropped from the IPA build (owner-approved step 3; no build dispatched)

Removed `plugin.video.umbrella` from `migration/provider-fallback/source-lock.json` (and `sports_roots`), `hook_umbrella` and its call from `build_customized_ipa.py`, `test_umbrella_bundled`. New `test_umbrella_not_bundled`
(lock, no hook, start code reads no Umbrella path, startup modules import without it). Expected: about -24.7 MB and no first-start delete. `retired_addons` still cleans old phones; the preserved-archive set
(`migration/umbrella`, `addon-preserve`) is untouched for now. Host tests pass; rig smoke NOT run (rig setup could not download ffmpeg through this container's network); not proven on the phone.

## 2026-12-06: AllDebrid-down wait (DEC-103 order a) and TorBox audit (order c)

`debrid_drive.step` turns a service that does not answer into "Waiting for AllDebrid/TorBox" with automatic retry that never counts toward giving up (`test_debrid_drive.ServiceDown`, 74 tests pass). `docs/TORBOX-AUDIT.md`: TorBox support exists
(client, sign-in, failover, cache check, queue ids) but has gaps (no mid-job handover, no season-pack test, no magnet cleanup). Host tests only; not proven on the phone. DEC-103 wording sent to the owner in chat; not yet committed.

## 2026-12-06: own downloads, back end and card wording (DEC-103 order b; default off)

New `own_download.py` (Kodi-free core + phone glue): find -> check -> rank (own_pipeline) -> the same quality card (verb "download": "Tap a quality to download", "Adding 1080p to Drive…", "Adding…" in the tapped box) -> `debrid_drive.queue`. Movie, episode and whole season (the card is
asked once with the season's totals; each episode gets that quality or the best it has; one notification for the season). Download only, no "download and watch" question; Auto select skips the card. No service / nothing found / any error returns False and Elementum's route runs as before.
Hooked into `download.py` (`own_route`, season branch) behind the skin setting `Stream.OwnDownloads` (Settings > Streaming > "Download with the app itself", default off). `elementum_cloud` is untouched (deviation from plan step 1: the shared function was not extracted; the new path calls
`debrid_drive.queue` itself and the old route is deleted later, so there is no regression risk now). Tests: `test_own_download.py` (29), `test_stream_quality.py` (38). Host tests and desktop Kodi rig only; not proven on the phone; no build dispatched.

## 2026-12-06: rig smoke with and without Umbrella

Desktop Kodi rig (build-1062 add-ons, this checkout's skin and bootstrap): full smoke 32 of 32 with Umbrella present; after deleting Umbrella's add-on folders and its data from the rig, 32 of 32 again, including the Download card checks. A first no-Umbrella attempt
failed 0 of 32 only because the rig had two Kodi processes (rig error, not the app). The Elementum engine thread traceback in the rig log is the known rig noise. Not proven on the phone: the rig does not show a real first start from a fresh IPA without Umbrella.

## 2026-12-06: TorBox gaps (host tests only)

Downloads now try the service that reported the torrent as cached first (`Pooled.prefer_service`, `queue(prefer=)`). After a download from the app's own route is on Drive, the magnet the job itself added is deleted from AllDebrid or TorBox
(`sweep_magnets`); it is kept when it was already in the account, when its age is unknown, or when another unfinished job shares the pack. A failed delete is retried later. `scripts/test_torbox_downloads.py` (12 tests) covers this.
Not proven on the phone or against the live APIs: the creation-time field names (AllDebrid `uploadDate`, TorBox `created_at`) come from documentation, not a live reply. The "Use first" / backup setting is not built; its mockup awaits the owner.

## 2026-12-06: pill switches for AllDebrid and TorBox (Accounts page)

Owner-approved mockup `docs/design/debrid-choice-mockups.html` (boards 1-6). With both services signed in each row has a pill switch: one on greys the other out, both off means peer-to-peer streams (downloads need a service until peer downloads exist).
One service signed in: no pill, "In use". Nothing signed in: "Streams use peers. Downloads need a service." The choice is one word in `debrid_use.json` in the app's profile (`debrid_choice.py`); `debrid_pick.services()` returns only the chosen service,
so streams, the cached check and new downloads follow it, and there is no automatic backup. A download already fetching keeps its own service (`Pooled(allowed=...)` limits only new adds). The app's own download route now also passes the
cached service and the delete-after-upload flag to the queue. Tests: `test_debrid_choice.py` (9), `test_own_download.py` (30), `test_settings_page.py` updated for the new notes.
Desktop Kodi rig (not the phone): all six Accounts states drawn, and taps on the pills changed the saved choice as designed (a greyed pill does nothing; AllDebrid off then TorBox on). Not proven on the phone or with real AllDebrid and TorBox accounts.

## 2026-12-06: stream-open stall, Continue guard, range-failure recovery (ISSUE-647)

The 24 s open on debrid links could not be reproduced here (no key, debrid.it not reachable), so its cause is unproven. Changes made and tested on the host: the Continue guard no longer cuts an open whose demuxer is running (ceiling 50 s) and keeps the resume point across the stop;
`stream_recovery.py` holds the one-reopen / fresh-link / message rules, wired to Kodi's play events in `service.py` (remote links only). No stall fix was made: AllDebrid refuses add/unlock from this container (NO_SERVER), so the cause stays not found. Not proven on the phone. Next phone log: "open timing ... open X s" should fall well under 24 s, no "remembered link did not open" on a normal Continue, and `resume=` should keep its value.

## 2026-12-06: CocoScrapers removed from the build (owner: "no longer needed")

CocoScrapers was Umbrella's scraper pack; Umbrella is gone from the build and our own search has its own site readers, so nothing calls it. Removed from `migration/elementum-ios/source-lock.json` (the module and its repository), the dead `umbrella_defaults` / `umbrella_notices_seen` code and their tests deleted, and the two add-on ids added to `retired_addons.LEFTOVERS` so a phone that already has them loses them on its next start.
Everything else from jurialmunkey stays (Arctic Fuse 3, Skin Variables, TMDb Helper, script.module.jurialmunkey, Texture Maker, his repository entry). ResolveURL stays for Sports. Host tests only; first appears in the next build (not in build 1069).

## 2026-12-06: "No sources found" stays on the card (ISSUE-647)

No more hop back to Stream/Download after an empty search; Kick4ss logs which domain answered what. Tests pass; rig looked at; not proven on the phone. The TMDb Helper hand-over (about 2 s per step) is the remaining delay and is not changed.

## 2026-12-08: Live page redesign coded and looked at in the desktop Kodi rig (DEC-105)

`live_view.py` (data), `live_page.py` (text tabs, For you, Local, Sports, category grid), `live_edit_page.py` + `live_edit.py` (Edit: Quick picks, Categories, All channels, search). Rig defects found and fixed: auto-height textboxes in list items drew no text (now fixed-height boxes with a one-line/two-line variant); `condition` on `itemlayout` is ignored by this Kodi (Local headers now use one layout with per-part visibility). Evidence class: desktop Kodi rig only (layout and text fit on a 704-channel test playlist); nothing seen on the iPhone. Not built: fallback to another source when a channel won't open; freeze frame from the live stream (spike not done, guide programme art is used). Tests: live_view, live_page, live_tv, portrait pass.

## 2026-12-08: Live redesign gaps closed (DEC-105), desktop Kodi rig

Every card, row and the channel sheet now show the guide's metadata as text: show (with year), when it is on, picture size (`meta2`), next. A very long name (74 characters) is shown whole in smaller type over three lines. `clean_name` strips bracketed and trailing quality/language tags. Sports grid row gap and the empty filter row removed. Channels that do not open now try the channel's other sources (`watch`, 15 s each) before "isn't working"; unit-tested with fakes, never run against a real stream. Local matching: market names and call signs for 16 big markets, and sports/series/film channels are never "local news"; `scripts/measure_local_match.py` gives 29/29 found and 1 wrong match on a 41-name sample **that I wrote alongside the alias table, so it is not an independent accuracy**. Rig (desktop Kodi rig only): For you, Local, Sports, News grid, More sheet, channel sheet, Edit (Quick picks, All channels with 3,005 channels), empty/error/no-playlist states, all seen. Not seen: Local with no area set, the Edit search results. Freeze frame from the live stream: not built (needs the spike on a phone); guide programme art is used when the guide has one. Nothing seen on the iPhone.

## 2026-12-08: Live "Show what's on" stills built and proven in the desktop Kodi rig (DEC-105); last Live gaps closed

**Spike finding (rig):** Kodi's own `image://video@<http url>/` thumbnail does **not** work for http streams (HLS or plain mp4): Kodi sends a HEAD request and never reads the stream. So the page downloads one piece of the stream itself (`live_still.py`: lowest-bandwidth variant, second-to-last HLS segment or the first 1.5 MB, one file in `live_stills/`, at most 60 files, 10-minute life, 2 at a time, only for the cards on the current tab's first screen, at most 12) and Kodi makes the thumbnail from that LOCAL file (`image://video@<path>/`), which the rig showed working with an HLS test stream (a real decoded frame on the card). Off by default: Edit › Categories › "Show what's on" (says it uses data). The logo is drawn under the still, so a stream that cannot be read keeps its logo. Old stills are removed from Kodi's texture cache when the page opens after 10 minutes. **Not proven on the iPhone:** that iOS Kodi decodes the same local file, real provider streams (tokens, encrypted HLS, DASH, RTMP are skipped or fail quietly), data per picture, how the thumbnail cache behaves when the file is replaced.
Also: name spacing now measured with `notifications_skin.lines_in` (no more blank line before the show); the metadata line is one property so a card with no guide has no blank first line; Local "no channels found" card no longer touches its button. Rig looked at: Local with no area set, Edit search with results and with none.

## 2026-12-08: stills follow the page, not the focus (DEC-105)

The first version fetched stills only for the first screen and on tab change, so a touch scroll showed logos. A touch scroll does not move Kodi's focus, so the page cannot know what is on screen. Now `watch_stills` runs while the page is open and fetches down the current tab in page order (visible lists only, at most 24 per tab, two at a time, each stream once per 10 minutes) and puts each picture onto its card in place, so nothing is redrawn and the scroll position stays. Each picture is the first 700 KB of one segment (Range request); the rig decoded such cut-off pieces. Worst case about 17 MB per tab visit; only with "Show what's on" on. Rig (desktop Kodi rig): For you and News tab filled with frames without any focus or redraw. Not proven on the iPhone.

## 2026-12-08: P2P fixes, Live redesign merged, build prepared (owner approved the build: "build it")

Branch `claude/new-session-4tnirp` now holds: P2P order/patience/speed, seeder/peer numbers on the quality card (ISSUE-734, 736), the no-connect wait raised to 30 s (ISSUE-739), the local-engine mime-lookup change (ISSUE-738), `origin/main` merged (ISSUE-740), and the Live page redesign from `claude/adoring-bohr-6c99l1` (commit 6e2d34a, decision renumbered DEC-104 because DEC-103 is own downloads). One merge fix: the Live stills loop in `live.py` used `waitForAbort`, which `test_speed_fixes` forbids; it now uses `page_wait.idle`.
Checks: `check_project` passes; `check_ui_guidance` passes; no images in the diff; the build copies the whole add-on folder, so `live_still.py` and `live_edit*` are packed. Full suite: 10 suites fail identically before and after the merge (test_build193_pages, conversion_speed, drive_runtime, header_buttons, library_tools, repack_label, checks, search_updates, source_offline_restore, transfers); the one new failure (speed_fixes) is fixed.
Not proven on the phone: all of it. Live: layout, stills (whether iOS decodes the downloaded piece, data use), other-sources fallback, Local accuracy, speed in big playlists. P2P: signed-out peer finding over the VPN, the iPhone 7 freeze, DHT counts.

## 2026-12-09: free Live TV providers, Spokane stations, stream health (DEC-104)

Added `live_providers.py`, `live_health.py`, parallel provider reading, health-ordered fallbacks in `watch()` with a station-address refresh, Spokane market aliases, Quick Picks aliases for free network-owned channels, `scripts/verify_stream.py` and `scripts/test_live_providers.py`. Snapshot of all providers: 2,538 channels read, 1,700 after merging (838 duplicates removed), 0.08 s to build from the cache, about 10 MB extra memory. Container decode sample (8 random channels per provider): Pluto 8, Plex 7, Samsung 7 (1 DRM), Roku 8, Tubi 5, Xumo 8, ABC News 4, CBS News 2, PBS 4, local 6, Stirr 7. Named channels and the 3 Spokane stations: 15 of 15 decoded. Not tested on a phone, not rig-tested on the Local tab with real data, IPA not built.

## 2026-12-09: signed-out peer downloads in Library status (ISSUE-742)

Added `peer_download.py`, Library status "finding peers" row, cancel, failure dialog, peer-count fix in `engine_progress`/`peer_card`, mockup. Host tests only; not built; needs the owner's phone evidence.

## Windows checkpoint — 2026-12-09

Created dedicated draft PR #102. Verified official Kodi 21.3 x64 bytes against
upstream SHA-256 and pinned metadata. Implemented shared Windows/POSIX profile
locking across four backend modules; added real multiprocess tests and Windows/Linux
CI. Linux fixtures: locking 4, preparation 62, debrid 75, episodes 37, upload pieces 2
passing. Project scanner passes after LFS hydration. No Windows Kodi runtime,
installer, portable package, rig screenshots or parity/performance claim. See
WINDOWS-ROADMAP.md and WINDOWS-PORT-AUDIT.md for next work and native dependency gaps.


### Windows CI follow-up — 2026-12-09

Runs 48392580931 / 48392819089 / 48393107439 provide actual Windows Python
runner evidence, not Windows Kodi runtime evidence. Windows passes four lock
checks, 62 preparation fixtures and (after explicit UTF-8 source reads) all 75
debrid fixtures. Linux matrix passes. Windows episode suite fails three of 37
checks: fixture dialogs show the unsigned-account path instead of queuing.
Root cause found in debrid_token._write and torbox_token._write: unconditional
os.fchmod is unavailable on Windows; service discovery catches the resulting
exception and treats the account as unavailable. This also affects real account
persistence. Secure Windows token persistence/ACL semantics remain BLOCKED and
must be implemented and tested before account parity or packaging acceptance.
Do not bypass file permissions to make fixtures green. Diagnostic assertions now
include only synthetic fixture dialog calls. No account data was used.

Windows upload-piece step was skipped after episode failure; its two Linux
fixtures pass. Installer/portable ZIP and full Windows build remain unavailable.
Next work: Windows private token-file adapter and regression, then native
preparation/Elementum adapters and production profile assembly. Complete existing
Windows regression workflow before broadening to packaging. No merge or release.


### Windows account persistence resolved — 2026-12-09

Supersedes the account persistence blocker above. Shared private_file now writes
POSIX 0600 files or Windows files with a protected DACL granting only the current
user SID full control. Permissions are set before secret bytes are written, and
atomic replacement retains them. Failures preserve the previous file and clean up.

[CI run 48394455619](https://github.com/onlykappa/Kodi-Ios/actions/runs/48394455619)
passed on Windows and Linux at f46f5a25: private-file 4, process-lock 4,
preparation 62, debrid 75, episode-watch 37 and upload-piece 2 (184 checks per OS).
Windows independently inspected ACL protection, principal, rights and lack of
inherited ACEs after both initial write and replacement. All three prior episode
failures are resolved. Linux project scanner passes. Additional Linux account
suites: debrid-token 13, TorBox 39, debrid-account 20, account-switch 3 passing.
Only synthetic credentials were used. This is Windows Python runner evidence;
interactive sign-in in Kodi, Google Drive account storage, application packaging,
native playback and owner device acceptance remain pending.


### Shared-backend regression gate complete — 2026-12-09

[Run 48397532973](https://github.com/onlykappa/Kodi-Ios/actions/runs/48397532973)
passes on Windows and Linux at 83d4316d: all 16 existing suites, 319 checks per OS,
638 total fixture checks, plus Linux project scanner. Earlier Linux cache leakage
from run 48397218136 is fixed by fixture cache isolation; all assertions retained.
The Windows account, download, upload, Drive ownership and episode regression gate
is now green. Suite inventory and execution instructions: [WINDOWS-REGRESSION.md](WINDOWS-REGRESSION.md).
This completes the current shared-backend fixture gate, not Windows application
acceptance or the entire Windows roadmap. Native Kodi startup/UI, actual sign-ins,
provider playback, native preparation and Elementum, installer/portable testing,
performance and owner PC acceptance remain pending.


### Native Windows investigation — 2026-12-09

Actual native Kodi 21.3 launches on a disposable Windows runner and answers
JSON-RPC. Embedded Python 3.8.15 loads SSL, SQLite, ctypes and sockets. Automatic
application setup fails: iOS platform guard, missing generated seed and no enabled
Windows initializer. Upstream Windows Elementum executable loads and identifies
libtorrent, but the direct-launch probe cannot fetch configuration without its
Python add-on callback/service. Engine HTTP and integrated Elementum acceptance
remain unproven; this is not a Windows binary incompatibility finding. Runner
also has no DirectSound audio endpoint (DSERR_NODRIVER).

Evidence and diagnostic failure history: [WINDOWS-NATIVE-RUNTIME.md](WINDOWS-NATIVE-RUNTIME.md),
run 48399694932. Native acceptance remains red; both 319-check fixture jobs pass.
Owner requires Windows-only launcher/initialization adapters from this point;
new work is confined to Windows paths and its existing dedicated PR, consuming
shared code unchanged. No iOS source changes during native investigation.
Next: stage complete native upstream Elementum add-on dependencies/callback,
implement Windows-only initializer/profile seed, retest actual startup, then use
a Windows PC with audio for playback acceptance. No merge or release.


### Desktop interaction rig — 2026-12-09

Six bounded native input/mode checks pass in Linux Kodi 21.3 with the packaged
Fuse landscape file browser: right-click context menu (Windows-only keymap),
left-click dismissal, keyboard focus, mouse-wheel movement, native 1280x720 windowed
and 1920x1080 fullscreen. Reproducer: scripts/windows_desktop_rig.py. Evidence:
reports/windows-desktop-rig.json and docs/WINDOWS-DESKTOP-RIG.md. Actual screenshots
stay outside Git and were inspected. No iOS source changed.

Full desktop acceptance stays OPEN: custom Library Status fails in landscape with
"XML File for Window is missing" because its generated XML lives in the portrait
resolution folder. Needs a Windows-only layout adapter. First-run/generation and
window-ID/mode-check setup failures and diagnoses are retained in the evidence doc.
No Windows, DPI, playback or full application UI parity is claimed by these captures.


### Windows Home visual iteration — 2026-12-09

Applied the application's visual system to a Windows-only Home generator using
shared helpers unchanged: hero artwork, title metadata, white Play/dark Info
capsules, Continue Watching progress cards, Popular Movies posters and a compact
top tab capsule. Real Linux Kodi 21.3 captures inspected at 1080p and 720p, with
explicit fixture metadata and runtime TMDb artwork outside Git. Arrow navigation
scrolls into the poster row. This is a Home visual candidate, not Windows parity.

New Windows staging tests: 3 pass. Original portrait XML-generation smoke: 1 pass.
Existing pages 37, settings 25, notices 23, glassbar 31 and native UI 7 pass (127
focused UI checks total). UI guidance check passes. Full legacy portrait suite
was interrupted by the wrapper's 120s limit; do not claim it passed. First-render
legacy-header overlap was traced to Fuse's auto-visible overlay and corrected
only in the Windows skin copy; rerender confirmed one header. Fixture backdrop
bindings also corrected. Details: docs/WINDOWS-HOME-UI.md; DEC-WIN-001.

Shared/iOS source files unchanged. Remaining pages, live content integration,
long-label/localization/DPI acceptance, and actual Windows rendering remain open.

Windows Home final CI: run 48412731219 passes 322 checks on each OS plus Linux
scanner. Real 720p rig empty-data render also verified: hero count 0, Play/Info
controls invisible, browse prompt shown; fixture data restored. Native Windows
Home rendering is still pending, and the full legacy portrait suite is not claimed.

Windows item 1: added Windows-only startup staging/service and isolated portable
launcher, with four passing host regressions. Native initializer smoke is now a
separate Windows CI gate; full application payload assembly is still outstanding.
See WINDOWS-NATIVE-RUNTIME.md. Latest prior-head import-review48413116242 passed
all67 portrait tests, superseding the earlier local timeout limitation.

Windows initializer native run48425114865/e9962193 passed automatic first start,
interrupted-state restart and synthetic-data preservation in real Windows Kodi21.3.
Both326-check host matrix jobs and Linux scanner passed. Fixture payload only;
complete application payload/background-service integration still open.

## Windows real payload and background services — 2026-12-09

Implemented pinned-source payload assembly and Windows-only service supervision on
PR102. Native run48429200837/47bb6558 passes real Windows Kodi21.3 fresh/restart,
7 healthy workers, Elementum JSON API200 and clean exits0. Both334-check host matrix
jobs and initializer smoke pass. Source payload has65 add-ons; native/core plus
Windows service bring the registered closure to72. Full import-review remains
running at this checkpoint. Owner accounts, playback/audio and remaining UI are
not accepted by this signed-out startup test. See WINDOWS-PAYLOAD.md and
WINDOWS-NATIVE-RUNTIME.md. No merge, installable artifact or release.

Windows roadmap reconciled with latest CI: full import-review48430316882 passes;
native startup/initializer and Linux checks pass in48430316840, but Windows season
upload concurrency fixture observes4 folders instead of3. Root cause unresolved;
this is now first in the ordered Windows backlog. Historical passing results are
retained, not used to hide the newer failure. See WINDOWS-ROADMAP.md.

Windows backlog item 1 (season-upload folder regression): root cause found and
fixed in code, Windows CI result pending. Windows refuses to replace a state file
that a reader has open, so a lane's save failed and its episode was retried, making
a fourth folder (reproduced on Linux by simulating the refused replace). `file_lock.replace`
now waits out the reader on Windows only; used by debrid_drive, driveupload,
prepare_downloads and episode_watch. New tests pass (file lock 7, debrid drive 76,
all 20 workflow suites on Linux). About 75 other `os.replace` calls remain unchanged
(ISSUE-WIN-1). Not claimed fixed until the Windows job passes.


Windows item 1 ticked off (2026-12-10): Windows CI (Python runner) passed ISSUE-WIN-1 fix at 24021c08 (run 48456460127: profile-locks windows+linux, native startup, initializer). Leftover raw `os.replace` decided in DEC-WIN-002: convert as reached, ratchet test and real-reader test added (fixture / Windows CI; not proven on the owner's PC).


Windows item 2 (2026-12-10), decisions and adapters: preparation/conversion, AirPlay and notifications-when-closed are declared unsupported in this version (DEC-WIN-003) with a published capability table; a Windows `app_state` adapter fixes a real bug (ISSUE-WIN-2: the episode-watch worker would never run); browser, free-space and path boundaries tested. New `test_windows_capabilities.py` (15 checks) is in the Windows workflow. Fixture only until the Windows CI run passes; nothing proven on the owner's PC.
## 2026-12-10: Continue no longer shares a slow debrid link with the background capture (ISSUE-759)

`resume_cache.capture` now lets go of its first two reads when a title is asked for, `own_play`'s entrance sets `KodiIOS.OpenWanted`, and the open record says `via=own`. Host tests only; not proven on the phone. Cause of the log's 9.0 s: the capture kept reading the same 0.36 MB/s link for 16 s after the tap.

## 2026-12-10: Live rows centred on their pictures; a log line for missing logos (ISSUE-760)

Rows on the Live page centre their text on the picture (a name alone is centred; a name with its line under it moves down together). Logos still missing on the phone: cause not shown; the next log will say how many cards have a logo address. Rig-checked, not proven on the phone.

## 2026-12-10: Live one-tap play, long-press menu, local logos (ISSUE-761)

A tap on a Live channel plays at once; a long press adds or removes it from Your channels or hides it. Your channels tiles get a mini logo. Logos are saved as local files and KREM, KXLY and KHQ have checked addresses. Verified on host and desktop Kodi rig only; not proven on the phone.

## 2026-12-10: Live channels open from one quality, not the whole menu (ISSUE-762)

Owner log 032f4d3b showed two Pluto channels at 13 s inside Kodi's open. The rig reproduced it (8.1 s from the master playlist, 1.2 s from one variant). Live now reads the master and plays one quality (3.5 Mbps or less), with the whole menu as the first fallback. Rig: KREM tap to stream 4.1 s before, 1.5 s after. Not proven on the phone.

## 2026-12-10: Play on TV ring card shows from the tap (ISSUE-763)

Owner log 29dc0855: the approved card appeared 0.5 s before the TV played. It now opens at the tap and steps aside only for Apple's list. Host-tested; not proven on the phone. `check_project` size cap for docs/ISSUES.md raised to 1_600_000.
## 2026-12-10: season builder tag says BEST FIT (owner request)

The season quality sheet's green tag read RECOMMENDED; it now reads BEST FIT, as on the stream quality picker (`season_sheet.quality_props` property `q.N.rec`, four test lines). Wording only; the sentence under the rows is unchanged. Host test (`test_season_sheet.py`) only; not built; needs the owner's phone check.

## 2026-12-10: season sheets: Cancel and Done sit on visible pills (iOS source)
Cancel (9721, 9731) and the season menu's Done (9761) now draw a dark glass pill (96 and 72 high, centred in their old slots, so Cancel no longer touches the button above) with the app's one blue text, so there is a visible place to press. Host tests only (`test_season_sheet.py`, `check_project.py`); not built, not seen on the phone.

- ISSUE-764: Play on TV stall lines now say how the source reader behaved (last read, status, errors, IDLE). PR #103 (Season builder BEST FIT wording, glass pill buttons) merged into `claude/continue-open-speed`; not merged on GitHub. Not proven on the phone.

## 2026-12-14: stream open speed and the quality sheet (ISSUE-774, PR #115, merge 09a1a18)
Owner log 2026-12-14 (Black Clover Continue 14.4 s and 14.3 s, Punisher 11.8 s) and two phone screenshots. Merged to main: the get-it page and its held copy are static; Stream goes straight to the quality sheet, which stays with the chosen tile turning ("Opening") until the picture, also for Best match and a kept quality (`own_play.make_chooser`, `busy_hold.sheet_holds`, `pages.busy_dialog`); the cache hand-over remembers the first opening block's time per server family and goes direct at once when it was 1.8-4.0 s (`remote_media`); the blocks Kodi really read during its opening are kept for the next Continue (`resume_cache.observe`); `link_warm` says why a warm-up failed. Host tests pass (`test_stream_open_speed` and the related suites); check_project 21 invalid-preserved (baseline). Not device-proven: all of it. Phone test script: `docs/design/IOS-STREAM-OPEN-TEST.md`. Analysis: `docs/design/IOS-SPEED-PATH.md`, `WINDOWS-TO-IOS-SHARING.md`, `STREAM-OPEN-LOG-1214.md` (on branch claude/ios-speed-path, not merged). Open follow-ups: Continue plays the remembered link without the link-speed fit; a link played through the cache route is not remembered (`portrait.playing_link`). No IPA was released by this agent; the release needs the owner's approval.

- 2026-12-10: Windows branch merged with `claude/continue-open-speed` (phone Live tabs, logos, Play on TV card, ISSUE-764 logging, PR 103). Windows Live uses the shared tab list; 3.8 guards added (ISSUE-WIN-20). Windows CI not yet run on the merge.


## Windows scrolling and show opening · 2026-12-17

Partial repairs and new failures recorded in WINDOWS-SCROLLING-PROGRESS.md. 255 focused checks pass; all-page 60 fps and large-show acceptance remain open. No commit, push, merge or release.


## Hosted file sources, first cut · 2026-12-24

Branch `feature/hosted-sources` from `windows-235`: `hosted_sources.py`, a hook in `own_play.py`, host tests (33 passed at the last run on 2026-12-24; one test and three small code fixes were added after it and have not been run yet). Automatic when no streaming service is signed in, no setting (2026-12-25); the P2P switch comes with the P2P update, off by default. Live read of the real module: 10 of 10 titles gave a 206 answer to a 1-byte Range request. Nothing played in Kodi yet, no phone evidence. No commit, push, merge or release.


### 2026-12-26: 111477 private Windows integration candidate

Prepared on feature/111477-v1.3-48a9884 against 48a9884; endpoint/filter, per-endpoint P2P policy and focused regressions added. Baseline transport/restart flow retained. See docs/INTEGRATION-111477-WINDOWS-1.3.md. 102 Stremio, 87 hosted/transport, 20 free-HTTP and four Python 3.8 tests complete; optional skips recorded. Private build requested by owner; owner delegated proceeding with a private test while recording the 60 unchanged baseline findings; build preparation proceeds under that scoped exception.

### 2026-12-26: build 1308 episode failure follow-up

Reviewed the owner's log against exact commit 9558485: 111477 was reached but its first candidate failed the response verifier; the one-candidate cap prevented rescue by another listed file. The owner requested a pushed test fix. Permit two sequential primary candidates, stop on the first success, retain gates/cooldowns/deadline and add fixed-label response diagnostics without private data. Windows focused checks pass: 111 Stremio (one optional skip), 87 hosted/transport, 20 free-HTTP, eight package and seven installer tests. See HOSTED-1308-SECOND-CANDIDATE and docs/INTEGRATION-111477-WINDOWS-1.3.md. Private build only; runtime acceptance remains pending.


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
