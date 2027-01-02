# Decision register

## DEC-HOST-WINDOWS-REPAIR: Windows first, then catalogue integration

Owner deferred UIndex live testing while the site is down and asked to repair
111477, 4KHDHub and Sootio on Windows before moving forward. Use the existing
private branch and preserve the prepared catalogue changes. Refresh only reviewed
Sootio service origins; manifest identity is not playback proof. Bound Windows
native stages and prioritize 111477 within fallback while preserving mobile order,
account/P2P gates, source switches and cooldowns. Remote 403/429 responses are
not repaired by bypassing them. Native mobile and actual packaged playback remain
future acceptance. See `HOSTED-WINDOWS-REPAIR-REVIEW.md` for live/offline evidence.

## DEC-CATALOGUE-001: Private Windows handoff and existing Drive sync

Owner requested automatic Chrome-to-Kodi transfer, shared mobile/iOS catalogue,
import/export UI and a new private Windows build, choosing the existing Google
Drive integration. Work stays on private `chat/provider-check`; no other branch,
public release or merge. Windows first; native mobile evidence remains pending.
Use installed Chrome, optional explicit permissions and a small current-user
native connector using existing Python. Store/share metadata only, deduplicate
by hash, retain provenance, and recheck current availability through existing
gated scanner paths. Opt-in per-device Drive snapshots avoid shared-file races.
Detailed limits, tests and unverified behavior: `AUTOMATIC-CATALOGUE-HANDOFF.md`.

## DEC-001 — Accepted owner constraints

Retain Arctic Fuse 3 experience where feasible; exclude Umbrella from future target; keep original Deck/SSD read-only; preserve saved account state privately. Alternative of publishing raw backups rejected because they contain credentials. Evidence: README.md and docs/private-account-transfer.md. Roadmap approval does not approve merge or release.

## DEC-002 — Pending target decision

Owner must provide iPhone model, iOS version, jailbreak status, signing computer/access and acceptable renewal constraints. Compare supported installation methods with current primary sources before selection. Required before P2-003; reconfirm in P4-001.

## DEC-003 — Pending scope choices

Owner must prioritize retained menus/widgets/add-ons, acceptable native-feature replacements, account-login fallback, and private library/watch-state migration versus rebuild. Preserve Fuse by default; any omissions require explicit acceptance. No source cleanup is planned.

## DEC-004 — Pending Drive architecture

Compare maintained direct Kodi integration with a private streaming bridge for iOS support, OAuth, quotas, hosting cost and availability. No selection yet; owner approval required before external infrastructure or spending. Media stays in existing 5 TB Drive.

## DEC-005 — Planning and release gates

Five sequential phases with early device fact gathering; static validation cannot certify runtime support. Alternative of implementing immediately rejected by explicit owner instruction. Status: READY FOR REVIEW. Separate independent review then explicit owner roadmap approval required; final merge/release approval remains separate.

## DEC-006 — Phase 1 authorization and phase review gates

Owner approved Phase 1 starting P1-002, conditional on dynamic progress and regression tests. Implemented mandatory STOP/review gates after every phase. Phase 2 is not authorized.

## DEC-007 — Phase 1 approved; Phase 2 authorized

Owner reviewed Phase 1 and authorized P2-002 through P2-009 in dependency order. Preserve Arctic Fuse 3, exclude Umbrella only from future target, retain private state outside Git. P2-002 requires owner target facts; requested without asking for secrets. No Phase 3/merge/release authorization.

## DEC-008 — Unsigned IPA deployment

Owner has an existing sideloader capable of signing/installing unsigned IPAs. Final artifact is an unsigned Kodi iOS IPA using a trusted compatible foundation. Investigate safe bundle integration versus post-install import; do not assume user-writable profile placement inside the application bundle. Preserve Arctic Fuse where compatible. Keep credentials/account state/media external. Phase 4 validates structure, architectures, deployment target, dependencies, entitlements/signature handling, checksums, owner sideloader signing and actual iPhone behavior. Tool name/version and device facts still required; no successful-runtime claim from static checks.

## DEC-009 — Confirmed target and owner decisions

iPhone 16 Pro, iOS 27.0.1, non-jailbroken, Kodi absent. Final artifact unsigned ARM64 Kodi IPA. Owner manages signing with existing iPhone sideloader and waives its identity for unsigned preparation. Owner explicitly approves deferral of broken sports integration. Prefer matching stable official 21.3 DEB-to-IPA foundation; precise OS compatibility unverified. Separate sanitized import is the preferred initial engineering approach pending owner review of bundling tradeoff; investigate proven bootstrap during Phase 4. Evidence: reports/ios-target.json and docs/ios-foundation.md.

## DEC-010 — Phase 2 accepted; Phase 3 and visual-roadmap expansion

Owner approved Phase 2 static work and authorized Phase 3 only. Added seven unstarted tasks for real source/skin-code comparison, simulator feasibility, exhaustive screen roster/captures, side-by-side fixes/retests, final visual regressions and explicit owner screenshot-review gate. Real iPhone 16 Pro/iOS 27.0.1 evidence remains mandatory. Drive architecture requires owner selection before implementation or hosting/spending; no architecture selected.

## DEC-011 — Approved direct Drive integration

Owner explicitly chose direct Kodi add-on with maintainer OAuth relay (no separate media host). Prefer pinned plugin.googledrive 1.6.8/common 1.5.11 and current HTTPS drive.signinserver.com relay, with read-only Drive scope. No self-hosting, paid service, cloud billing or source-Deck server is approved. Relay trust includes token exchange/refresh; exact deployed-service behavior and iOS runtime remain unverified. See docs/google-drive.md and docs/google-drive-oauth-design.md. Required stream tests are blocked by sandbox socket denial, so integration/Phase 3 completion is not authorized by this choice alone.

## DEC-012 — Capped Actions executor approved

Owner approved the proposed isolated GitHub Actions job to resolve the local socket-test blocker. Job timeout five minutes, pinned public upstream source only, no repository checkout, Google account, personal media or secrets; no requested token permissions (GitHub exposes implicit metadata read). Does not authorize Phase 4 or media hosting. Publish the prepared workflow, inspect actual run/logs, and preserve the failed local preflight. Approval does not establish a passing test result.

## DEC-013 — Phase 3 evidence and mandatory stop

The approved run 40940315803 passed all 42 unchanged pinned common-module tests, resolving ISSUE-014 for host validation. Keep the original local EPERM report and nonfatal cleanup warnings. Phase 3 packages/configuration, 12 provider tests, nine source-backed refresh/resume mocks and recovery instructions are complete. No personal Google account or media was accessed. Phase 3 completion is limited to available host/static evidence: real iPhone authorization, playback, library persistence, source/skin parity, entitlements and IPA signing remain Phase 4. STOP at REVIEW-GATE-3; no Phase 4 work, merge or release authorized.

## DEC-014 — Phase 3 approved; Phase 4 authorized

Owner accepted independent Phase 3 review and authorized Phase 4 only. Owner supplies actual iPhone testing/screenshots later. No actual-device result may be inferred from host inspection. A capped five-minute Actions acquisition/static-inspection job is within the authorized foundation investigation; it fetches the official 21.3 HTTPS DEB, runs no package scripts or target executable, requests repository contents read only, uses SHA-pinned GitHub-owned actions and stores only public binary metadata as a short-lived private artifact. No media, secrets, account state or source Deck files enter the runner. No Phase 5, merge or release. P4-001 currently contains an actual-device behavior acceptance clause that also appears in P4-003/P4-005; retain that requirement and do not check it off prematurely.

## DEC-015 — Diagnostic unsigned candidate and separate runtime proof

Static acquisition found original native signatures. Deterministic candidate builder removes active LC_CODE_SIGNATURE commands, zeros corresponding original regions without changing file lengths, preserves executable modes/symlinks, and verifies all 151 recognized thin ARM64 images and bundled required dylib paths. This is a diagnostic foundation candidate only, not a fully migrated or certified signer-compatible IPA; 150 signatures removed. The owner must sign all native images and supply actual launch/OS evidence. No custom bootstrap/native executable is injected. Owner choice for separate first-run import versus automatic initialization is pending, so full migration packaging remains BLOCKED. Preserve original two generated Fuse files privately until target handling and visual retests are established. Simulator is locally infeasible and tagged Kodi build guide says unsupported; no screenshots are fabricated. P4-001 acceptance still includes actual behavior, so dependent tasks remain unchecked/blocked despite prepared host investigations. No requirement waived or phase gate passed.

## DEC-016 — Owner-reported diagnostic install/launch and import approval

Recorded 2026-10-29T23:31:52.469988+00:00. Owner explicitly confirms successful diagnostic Kodi 21.3 ARM64 installation/launch on iPhone 16 Pro/iOS 27.0.1 and approves separate sanitized first-run configuration/add-on import. Prior reviewer recommendation alone was not treated as approval. Evidence: reports/owner-device-evidence.json. Basic operation is an observation, not a complete runtime test suite. No migrated skin, dependencies, playback, screenshots or rollback success inferred.

## DEC-017 — Elementum primary and navigation priorities

Owner explicitly selects Elementum, without substitution. Native iOS engine and remote-client alternatives must be investigated. No external hosting or Deck always-on service approved. Single tap should expose available watch options, Elementum first when usable; long press opens ordinary Kodi context actions. Preserve metadata/artwork/episode navigation; Google Drive is separate, not automatic per-title mapping. Umbrella remains deferred with existing target exclusions. Remote host choice is pending and no engine is provisioned.

## DEC-018 — Owner requires phone-local Elementum engine

Owner answered the remote-host question by requesting the engine on the phone. This is not approval for a remote host, cloud service or Deck daemon. Investigate a real native iOS port, dependencies and in-process Kodi integration. The existing IPA has no Elementum engine. Native build tools/Apple SDK are unavailable locally; the concrete capped Mac compilation-probe proposal is docs/elementum-ios-port.md. No engine success or build-executor approval inferred. Continue independent safe import preparation while this prerequisite is blocked.

## DEC-019 — One capped macOS engine build probe approved

Owner explicitly approved one GitHub Actions macOS probe with an eight-minute maximum, consuming Actions allowance. Workflow is edited-event/temporary-marker gated, same-repository PR #1 only, contents-read token, SHA-pinned checkout, no secrets/media/signing keys. Remove marker immediately after triggering once. Actual source compilation failure is valid blocker evidence, not engine success; no automatic retry, build-server provisioning or playback hosting approved.

DEC-019 result: one actual Mac job executed (40975489124) and failed at missing Go before compilation; the two earlier event runs were skipped. Marker is removed. Another Mac attempt requires owner approval after explicit toolchain setup. Native functionality remains unverified.

## DEC-020 — YouTube fully excluded from iOS target

Owner explicitly authorizes removing YouTube and YouTube Fusion. Remove their target roots, shortcuts/widgets, saved view overrides and now-unneeded dependency closure; retain baseline, source Deck and private backups. Unpublished copied Fusion code/UI assets and their proposed PNG exception were discarded before publication; no image allowlist is introduced. Original 184 capture records remain, with owner-approved absence expectations for affected target routes. No Elementum replacement or Umbrella activation follows from this instruction.

## DEC-021 — Defer the native Elementum engine during Phase 4 preparation

Owner explicitly says to skip the engine for now and finish Phase 4. Keep the phone-local requirement open; no remote fallback, alternative primary or working-engine claim. Preserve the diagnostic IPA; prepare separate sanitized Fuse/Drive import for testing. Engine compilation/playback remain deferred and unverified. Phase 5 remains unauthorized.

## DEC-022 — Owner replaces manual import with fully bundled IPA

Owner explicitly authorizes implementation/build/test/debug of Kodi-iOS-Customized.ipa with automatic setup, no ZIP import/file copying/profile transfer. This supersedes DEC-016's separate-import deployment choice. Reuse the validated cc5d7eb7... configuration contents; package addons as optional system addons in Kodi's real addon-manifest.xml (normal discovery/registration), plus an optional startup service. Optional system addons are initially enabled by tagged CAddonDatabase::SyncInstalled; existing disabled state is changed only by documented JSON-RPC after private recovery journal is created. Seed userdata once through a packaged service, use live Settings APIs rather than replacing live guisettings.xml, preserve unknown/private add-on settings, and retain private rollback copies. No native binary/entitlement injection, Apple SDK/Mac job or Elementum engine is needed for this resource-only approach. Existing diagnostic IPA remains fallback. Host build/source evidence does not prove actual iPhone startup, signing, UI, Drive or recovery. Phase 4 only; no merge/release.

## DEC-023 — iOS Fuse usability and repair before features

Owner confirms device failure and prioritizes Arctic Fuse usability, not a skin substitute. Add permanent native skin controls and widget-independent Settings/recovery access; preserve appearance/content layouts except the intentional iOS navigation strip and safe initial focus. Keep all original widget definitions, clearly distinguish empty local library from unverified provider failures, and retain 184 screenshot requirements. Targeted repair must run on already initialized phones without deleting profiles or requiring manual imports; failed recovered setup may retry once on changed seed with history preserved. Bootstrap is a required packaged component, while other approved addons stay optional. Publish a separately named Touch-r1 IPA artifact and preserve prior build. Real-device touch success remains unverified until owner retests. No Phase 5, merge or Elementum work.

## DEC-024 — Owner merges the iOS work to main as version 1 (2026-11-01)

The owner explicitly authorized merging the iOS work into `main` once the r13 build was out ("we can merge our work to main once R13 is pushed … r13 is basically version 1 out of the beta"). The review build is build-111 (commit 03e22c6, Kodi executable r13). `main` (644ce22, project init) is an ancestor of `feature/ios-migration`, so the merge is a fast-forward through PR #1; no history is rewritten and no force-push is used. This supersedes the "no merge" stop gate for this merge only. It does not mark any device test as passed: the owner's review of build-111 is still pending and device results are recorded only with the owner's evidence. Next, at the owner's request: repository cleanup (version names instead of rN, plainly named workflows and component releases, README, stale branches removed only after the owner confirms the list) and a roadmap rework from version 1.

- 2026-11-05 (PR 8): Drive OAuth sign-in moves from the public relay `drive.signinserver.com` to the owner's own sign-in worker, so refresh tokens no longer pass through a third-party server. Older docs that name the public relay describe the earlier design.

## DEC-025 — Merge PR #8 and publish a fresh test IPA

Owner explicitly requests: "merge pr 8 so we can start fresh and push me ipa for testing". This authorizes merging the completed draft and the native build/release/pin plus IPA delivery needed to test all changes, superseding the prior no-merge/no-IPA restriction for this delivery. The new show-scroll/parent-row patch is not in r22: build unique r23, verify binary/release/provenance, then pin r23 and publish the test IPA. Avoid a misleading intermediate IPA from the old native pin by skipping merge-triggered CI and starting the native build first. Preserve AirPlay r12/GlassBar r5 and owner data; no branch deletion or device-success claim is implied.

## DEC-028 — Duplicates: the extra copy is deleted; check before downloading

Owner (2026-11-05), on "Lanterns" and "Lanterns (2026)" each holding S1 E1: "it should be deleted", and yes to a duplicate check before Elementum downloads. The extra copy is removed only after the kept copy is confirmed on Drive. Drive copies go to Drive's Trash (restorable for 30 days), never a permanent delete. Phone copies are removed under the existing "remove phone copies after upload" setting. Copies with different named years are never treated as duplicates. Details: ISSUE-103. No merge or release implied.

## DEC-026 — Permanent Apple UI guidance for agents (PR #11)

Owner asked (2026-11-05) to permanently integrate Apple UI design resources so every agent consults them for UI work, and to evaluate nine named candidate repositories rather than install them all. Selected and vendored unchanged at pinned commits: `apple-hig` (justinwetch/HIGAgentSkills 2206ff9…, MIT; source-reviewed HIG distillation) and `apple-liquid-glass` (DanielJamesTronca/apple-liquid-glass-skill 324b668…, MIT; native UIKit glass only). skin.apptv (Apache-2.0, 695b739…) is a pinned Kodi technique reference, not vendored. Deferred: both SwiftUI skills (no SwiftUI here) and MobileBuildMCP (macOS/Xcode/Node tooling). Rejected: apple-design-skill (redundant, unreviewed synthesis, web focus), swiftui-microinteractions (SwiftUI-only), skin.tvOS-X (2016, CC BY-SA). Canonical policy: docs/design/APPLE-UI-POLICY.md, referenced from new root AGENTS.md and CLAUDE.md; provenance and update procedure: docs/design/apple-ui-resources.md; integrity check: scripts/check_ui_guidance.py. The UI architecture is unchanged (Kodi skin XML plus the native KodiGlassBar); Kodi-drawn translucency is not Liquid Glass. No UI redesign, merge or release is implied. The owner then supplied two desktop Kodi rig renders of the unmerged PR #9 activity pill and sheet (not device; build-151 lacks the pill); they are recorded in the policy (§4) as the reference look, and their defects are in ISSUE-102. The images themselves are not committed because they contain film artwork.

## DEC-027 — Activity design approved: rings, two blues, Close

Owner reviewed the round-4 mockups (2026-11-05: "this looks great. I like ur sheet … Lock it in") and approved:
- progress rings around the app tile in both the pill and the sheet (replacing the sheet's bars and the pill's corner badge);
- blue by role: `0A84FF` for fills, `4FA8FF` for blue text;
- Close (✕) for status-only sheets.

Recorded in docs/design/APPLE-UI-POLICY.md §4.3 and §4.7. The owner declined a test build of PR #10's Notifications fix for now ("not yet pr 10 is different then ui stuff"). Next: implement the approved design on PR #9. No merge or release implied.

## DEC-029 — Build 194: the approved boards are the measured specification (2026-11-08)

Owner, after build 193 on the iPhone: "this looks nothing like the mocs i approved", with a fix prompt naming the
approved boards in `docs/design/library-status-mockups-r1.html` as the specification ("look EXACTLY like the
owner-approved mockups"). Decisions taken in this pass, each citing that approved mockup:
- New generated textures at the boards' radii (`status_ui.textures`, never committed): `r27.png` (10 pt tiles and
  segmented controls), `r21.png` (selected segment), `pill21/16/11.png` (8 pt summary bar, 6 pt card bars, 4 pt step
  bars), `poster27/21/16.png` (rounded posters 64 × 96, 52 × 78 and 40 × 60 pt), `pill_134.png` (50 pt Play/Pause
  capsules, boards 3 and 9). Cards use the existing 16 pt `row_*` textures.
- Board 5 drops the "•••" buttons on the running cards (owner: "remove •••"). Long press on a card still opens
  Pause / Cancel, and the on-screen alternative the policy (§ gestures) requires is the job's row in Library status,
  whose sheet carries Pause and Cancel; the Notifications page links there ("Library status").
- While AirPlay or a video slows a job (still moving), its ring and bars keep the job's colour as boards 2 and 5 show;
  grey stays for paused, stale and the slowed bell (board 6).
- Multi-line text (board 2's sign-in sentence, board 3's sentence, board 7's note) is a Kodi textbox
  (`status_ui.paragraph`); every one-line run stays a label with scroll off and "…".
No build, release or merge implied; device review pending (ISSUE-119).

## DEC-030 — Play on TV becomes one card over the video (owner-approved mockups, 2026-11-08)

Owner, on Kodi's generic "Connecting to the TV…" progress box and "Your TV couldn't reach this iPhone" OK alert:
"can we get a moc up of a better pages for this? these are uglyy". Six boards were made
(https://claude.ai/artifact/6rg8jopnvJRVKRUotRgNZM); the owner approved all ("i approve all mocs").
- One landscape card (`resources/lib/airplay_flow.py`, `1080i/IOSAirPlayFlow.xml`) from Play on TV until the TV plays:
  three steps (open the movie, choose your TV, connect and play), a bar, and Cancel. Problems stay on the same card with
  plain words and buttons that act: Try again, Pause uploads and try again (the owner's own Pause), Open Settings
  (KodiAirPlay r34+), Keep watching here / Cancel. A slow open is never described as a network or permission problem.
- Kodi's own progress box and alert remain only as a fallback when the card cannot load.
- Board 4 (the phone as a remote while the TV plays: pause, ±10 s, Play on iPhone, Stop) needs native pause/seek in
  KodiAirPlay; it is not built yet.
- Surfaces: the solid 16 pt card texture (`row_only.png`, SURFACE2), not the translucent sheet texture (policy §2: text
  cards ≥ ~90 % opaque). Desktop Kodi rig renders checked; device review pending.


## DEC-031 — Keep compatible original video; prepare only when needed (2026-11-10)

Owner: "only converts formats that are needed" and "the airplay is a separate bug, it works for elementum drive
downloads so just apply the same logic". Use actual native video codec/copy safety inspection before background
preparation. Copy-safe H.264/HEVC originals stay on Drive without conversion/re-upload; playback can adapt their
container/audio on demand. Unknown/unsupported video keeps the existing preparation path. Disable optional
automatic repacks of already ready files. Readiness is tied to the inspected Drive version/checksum/size/ID;
transaction recovery and owner-kept choices remain protected. This does not declare MKV universally receiver-native,
remove runtime subtitle/audio handling, or accept the separate Umbrella/Roku bug as fixed on a device.


## DEC-032 — Audit compatibility and faster opening separately on every Refresh (2026-11-10)

Owner: “anytime i press the refresh button i want it to read my entire library and check if faster open has been
done and conversion is good, and if one of then is missing something it will fix it”. This revises DEC-031's
disabling of faster-open background repacks: keep compatible picture quality, but restore a missing fast-open
container/index step. Every explicit Refresh reopens all eligible library files, including cached/prepared ones;
automatic scans can reuse exact identity results. Inspect native tracks plus bounded byte ranges; never infer
compatibility/layout from extension alone. Front-indexed MP4 and valid completed prepared layouts skip rewrites.
Protect owner-kept originals, transaction recovery, current conversion and checkpoints/backoff. A layout audit
requires access to the Drive bytes (internet if those bytes are cloud-only); it does not download a full local copy.
Existing UI fact slots report faster opening independently; no layout or native framework change.

## DEC-033 — Repair AirPlay startup and follow newly aired episodes; hold IPA (2026-11-10)

Owner asks to code the reviewed AirPlay fix/log upgrades and add automatic downloads for anticipated episodes,
preferably checking on app opening, then explicitly says “don't push ipa yet.” This authorizes source changes and
host validation; no IPA/native release, publication, push or main merge in this checkpoint. AirPlay receives a
shared bounded startup deadline and parallel target priming, with safe diagnostic measurements. Codec safety
predicates remain enforced; no unsupported picture is silently declared compatible. Existing native pins remain
unchanged until a later authorized rebuild/verification/pin step, which must precede an IPA containing this repair.

Confirmed TV downloads follow their canonical show identity and selected source preferences. Check fresh actual
air dates on launch/foreground, with a cooldown and work caps, rather than continuously scraping. Use the existing
Elementum → AllDebrid → Google Drive flow, verifying actual ownership/inflight jobs before searching. Failed
sources retry later; cancellation is respected. Existing downloaded shows have an explicit Follow new episodes
only season-menu action; Library settings can turn automatic downloading off. Reuse established Kodi controls
under the Apple UI policy; device/visual/provider acceptance stays pending. ISSUE-147 remains separate.

## DEC-034 — Build and deliver seek/subtitle/stop diagnostics, including downloaded movie resume (2026-11-10)

Owner approves the three recommendations: seek-position retention, retained/cached subtitle loading and automatic
unexpected AirPlay stop evidence, and requests “push the ipa please.” This supersedes DEC-033's IPA hold for this
update and authorizes the required native builds, artifact verification/pins, source push and test IPA publication.
Owner then adds Continue from for downloaded-library movies; include it with retention. Preserve restart choice,
existing Drive setup and source-quality policy. No main merge is requested. Device acceptance remains pending.

Native Kodi r27 candidate: retain dragged/pending target across progress refresh and unrelated pointer events;
queue progress actions outside the touch callback, log target/observed landing and bound stale-target display.
Expanded real slider/gesture/info-refresh harness passes 45 scenarios. Verified r26 executable remains pinned
until the new candidate passes native compilation/artifact provenance checks. UI policy/routed HIG guidance read;
behavior repair only, existing playback controls. AirPlay and downloaded resume repairs follow in this delivery.

## DEC-035 — Full-season quality comes from verified sources; hold the IPA (2026-11-11 UTC)

Owner requests Full season to offer genuine season packs, otherwise select a quality and download episodes one
by one. The quality menu must read actual available sources: never offer 4K if there are no usable 4K results.
Owner explicitly chooses skip and retry the same quality later rather than automatic quality downgrades, asks
for desktop rig testing, and holds IPA publication. This supersedes DEC-034's publication authorization for new
work. No IPA dispatch/publication, main merge or native pin change is authorized by this checkpoint.

Use existing Kodi selection/progress dialogs and status rows, following APPLE-UI-POLICY and routed HIG guidance.
Only aired, dated episodes are considered. Existing copies and accepted transfers are excluded. Source scans do
not select/download media; only an actual saved queue receipt counts as queued. Persist explicit missing episodes
separately from the future-release date floor; retry on opening/foreground with the same strict quality and
ownership checks. Preserve cancellation and existing followed-show behavior. A paused upload queue remains paused
unless the owner explicitly picks the option to resume uploads. Refresh must also read the saved transfer queue,
without waiting for the next service snapshot or doing network work on the page's UI thread.

Later reports add invisible Maze Runner downloads, a blocking subtitle file browser, Media Assistant stalling after
about five seconds, and missing AirPlay captions. Owner corrects the initial subtitle report: Download subtitle
and phone captions work; only Browse freezes. These reports require their own evidence. Do not describe the
unobserved AirPlay/caption causes as fixed or infer Wi-Fi failure from the queue pause.

## DEC-036 — Progress is a bar everywhere; the ring stays only on the Home bell (2026-11-11)

Owner reviewed the Fuse-windows mockups (PR #20, board 06): "I like the bar … the ring is a little hard to look at
… I'd like the bar for everything, it seems more trackable than the ring. Only ring can be around the Bell icon on
the home." This supersedes the "rings" part of DEC-027 (progress rings around the app tile in the pill and the
sheet). The blue-by-role and Close (✕) parts of DEC-027 stand.

- Progress is a thin bar in the activity pill, the activity sheet rows, the opening card, Umbrella's "getting ready to play" page and
  the buffering capsule; with no percentage a short segment slides along it. No spinners for work whose progress can
  be shown.
- The only ring is around the bell icon on Home.
- Recorded in docs/design/APPLE-UI-POLICY.md §4.3 and §4.7 and drawn in docs/design/fuse-windows-mockups.html.
  PR #9's activity code, `portrait.ring()` and the round-4 mockup still draw rings; they change when the activity
  skin is next touched. No build, merge or release implied.

## PR #19 review decision — preserve 4K on Roku (2026-11-12)

Owner selected "Keep 4K via Media Assistant" for a Roku AirPlay receiver that requires H.264. Prefer the confirmed
Roku's Media Assistant route for copy-safe HEVC instead of a new H.264 derivative or a silent picture downgrade.
Verify the actual receiver, 4K support and installed channel. Preserve playback position, cancellation, phone
recovery and source ownership. A strict copy-only native API must fail rather than re-encode. Unknown evidence
keeps the existing route. Source fixes and separate commits are authorized; no native release/IPA is requested.

## PR #19 scope and preloading — 2026-11-12

Owner keeps Movies/TV preloading for instant tab switching; do not implement deferred first-tab loading (1D.3).
Owner now requests remaining items one at a time, starting with 1A.3 only. Commit/push the source repair for
review; no IPA, native release/pin update or main merge is requested.

## DEC-037 — The white loading circle is back for plain waits (2026-11-12)

Owner, build 280 (Kodi iOS Watch Options showed the "Working…" card with Cancel): "I miss my white loading circle
instead of working/cancel". Kodi's busy dialog shows the white spinning circle for any wait, with no card and no
Cancel (Back still leaves). The opening card (boards 04/05) stays only while a video opens, where its stages and
Cancel help. This narrows DEC-036 for the busy dialog; progress elsewhere stays a bar.

## DEC-038 — Merge PR #19 with the mockup PRs; carry the rest into a fresh PR (2026-11-12)

Owner: "merge all pending prs so we can start fresh today", then chose "Merge now, fresh PR". PR #19 (with the mockup
PRs #17, #18 and #20 merged into it) goes to main. Carried into the next PR, from main: phone checks (season queue,
Continue Watching timing, AirPlay captions, Remove); the Kodi r31 and AirPlay r47 native builds and pins (coded, not
built); boards 11 (options sheet) and 13 (slow-start pill) and the buffering capsule; the log-lag review and faster
season scanning. No native release or pin change is part of this merge.

## DEC-039 — Picture: AI Upscale through prepared copies, Saturation only (2026-11-12)

Owner approved the Picture mockups (docs/design/video-picture-mockups.html, round 4): a Picture button in the video
controls with **AI Upscale** (one slider: Off, then only the sizes above the video among 720p, 1080p, 1440p, 2K and
4K UHD; none for a 4K video) and **Saturation** as the only picture slider; per show / movie / all videos; Settings ›
Picture with the default and the shows that have their own. AI Upscale must work on AirPlay: the upscaled copy is
**prepared in the background** like a conversion, only for 720p and 1080p downloads (4K sources are downloaded as
4K), with Apple's VTSuperResolutionScaler (iOS 26+) in the KodiAirPlay converter. Start with a measurement build that
upscales one episode (time, heat, size on Drive). Another agent codes it.

## DEC-040 — AI Upscale engine: Apple's super resolution in KodiAirPlay; no "AI" fallback that is not AI (2026-11-12)

Research for DEC-039, before any code (sources: Apple's VideoToolbox documentation and the iOS 26.0 SDK headers
`VTFrameProcessor_SuperResolutionScaler.h` / `VTFrameProcessor_LowLatencySuperResolutionScaler.h`; Apple's WWDC25
session 300 and its sample code "Enhancing your app with machine learning-based video effects" (MIT-style licence,
read, not copied); MetalFX documentation; Anime4K and its Metal port).

| Option | Quality | Speed / cost | Licence | Fit here |
|---|---|---|---|---|
| **VTSuperResolutionScaler** (VTFrameProcessor, iOS 26+) | ML model; the **video** model uses the previous frame and previous output (temporal, fewer flickers); an **image** model per frame | Apple Neural Engine/GPU; not measured on this phone yet | System framework, no licence to carry | Fits the converter: CVPixelBuffer in/out like the existing VTPixelTransferSession path. Limits on iOS: video model input **at most 1440×1080**, image model at most 1920×1080; integer factors (`supportedScaleFactors`); the model may need a **download** (`configurationModelStatus`, `downloadConfigurationModel`) |
| VTLowLatencySuperResolutionScaler (iOS 26+) | lighter ML model made for video calls (sharper edges, fewer coding artefacts) | made for real time, low power | System | Takes fractional factors (Apple's sample: 1.5, 2, 4) and runtime `maximumDimensions`; a fallback when the main model does not take the size |
| MetalFX spatial scaler (`MTLFXSpatialScaler`) | spatial, not ML; built for rendered game frames | very fast | System | Not designed for compressed video; quality close to a good resize. Not chosen |
| Anime4K (bloc97, MIT) / Anime4KMetal (Apache-2.0) | strong on line art (anime such as Naruto); weak on live action | fast GPU shaders | MIT / Apache-2.0, compatible with the framework's LGPL | Would need a GLSL→Metal port inside our converter and a per-show "anime" choice. Kept as a candidate if the measurement shows Apple's model is too slow or soft on anime; not built now |
| Lanczos resize (libswscale `SWS_LANCZOS`) | classic resize, no new detail | CPU, slow at 4K | LGPL (already linked) | Not AI. A TV's own scaler does as well, so a Lanczos copy would cost 2.5× Drive space for nothing visible |

Decision:
1. The engine is Apple's **VTSuperResolutionScaler** inside KodiAirPlay's preparation converter (r48,
   `remux/src/kr_upscale.m`): decode (VideoToolbox, or software for 10-bit H.264) → super resolution → fit to the exact
   target size on the GPU (VTPixelTransferSession) → HEVC with VideoToolbox; audio and subtitles go through the existing
   preparation path unchanged (copied when they are already AAC / mov_text, which every prepared download is).
2. Automatic order: video model (temporal) when the source fits it (720p, 1440×1080), else the image model (1920×1080
   sources on iOS), else the low-latency model. The measurement build logs which one ran and can force each.
3. `isSupported` and the model status are checked at run time; the model is downloaded by an explicit step (Settings or
   the measurement), never in the middle of a conversion. When no AI engine takes the source, the person sees **"Not
   available on this iPhone"**: there is no silent fallback. The converter has a Lanczos engine, named "Lanczos resize
   (not AI)" everywhere, for host tests and the measurement's comparison only; it is never offered as AI Upscale.
4. HDR sources are not upscaled (the models take SDR pictures; 720p/1080p HDR downloads are rare). 4K sources never.
5. Sizes are boxes (720p 1280×720, 1080p 1920×1080, 1440p 2560×1440, 4K UHD 3840×2160) and the picture is fitted
   inside with square pixels. **No "2K" step**: the round-4 slider had one between 1440p and 4K UHD, but no standard
   size sits there; owner, 2026-11-12: "we can skip 2K".
6. Bit rate: HEVC at about 4 Mbit/s per 1080p of area (16 Mbit/s at 4K UHD): about 2.9 GB for a 24-minute episode.
   The measurement build reports the real size; the rate is a parameter.
7. One AI engine at a time: an upscale conversion uses one lane (each lane holds its own engine and 4K buffers), and
   the upscale step runs in the preparation queue's thread, after ordinary preparation work.

## DEC-041 — Build Season quality sheet round 3 approved; AI Upscale stays on prepared copies for now (2026-11-12)

Owner approved board B3 of docs/design/season-pack-mockups.html ("it looks good"): 4K, 1080p and 720p only (480p
removed); a quick check of three episodes first so a quality nobody has is greyed and cannot be chosen; one row marked
RECOMMENDED and picked: the highest quality that exists unless it is over about 3 GB an episode or 40 GB a season,
then the next one down; season size and size per episode on each row. To be coded next.
Owner asked why an Umbrella stream (Dragon Ball) has no AI Upscale: by DEC-039 the upscaler works on prepared copies of
downloads (which also reach AirPlay); live upscaling of streams on the phone screen is a separate option, to decide
after the measurement log.

## DEC-042 — Owner approved every open mockup (2026-11-12)

Owner: "I approve all mocs". Approved: docs/design/ai-upscale-settings-mockups.html (Settings › AI Upscale: row under
Library, status card, new-download settings, making now, every show and movie with chips, one show with its own size,
movie off, not-available and model-download states), docs/design/season-pack-mockups.html board B3 (DEC-041), and
docs/design/video-picture-mockups.html round 4 (DEC-039). Work continues in a fresh agent session (handoff in
docs/PERFORMANCE-PROGRESS.md).

## DEC-043 — Library file manager mockup approved; buttons cleaned (2026-11-12)

Owner, on docs/design/library-files-mockups.html round 2: "clean up the buttons otherwise i approve! … open pr and
begin implementing the moc roadmap … no need to code yet". Round 3 makes the controls over the show art one set: a
round back button, a round ••• and a Select capsule, same 32 pt height, same dark translucent fill, one line.
Approved scope: boards A (TV Shows list with storage card and state chips), B (one show: episodes, Repair only on a
problem episode, the ••• menu with Find Missing Episodes and Repair All Problems), C (episode/movie sheet: steps,
facts, Play, Delete; Repair as the main action for a problem), D (select and delete with the iOS confirmation; Drive
files to Drive's Trash), E (Movies poster grid), F (Free Up Space). The work is planned in ROADMAP.md "Mockup
roadmap"; coding starts when the owner says so.

## DEC-044 — AI Upscale page, Download problems Clear and Library status lanes mockups approved (2026-11-13)

Owner, on docs/design/ai-upscale-library-mockups.html: "i approve those moc ups!". Approved scope: board A (AI Upscale
page: Making now card first with pause/resume and a plain reason when waiting, Up next with Edit, one row per show,
settings and the iPhone's AI status below, Cancel All Upscaling), board B (the copy's status sheet with stages, Pause
and Cancel Copy behind an alert; Up next › Edit with remove and reorder), board C (Clear on the "Cancelled by you"
heading in Download problems' All view, behind the existing alert), board D (Library status "Working on now · N": the
main card plus a compact row per extra preparation lane). Cancel and Remove never touch the original video; Clear only
empties the list. Owner: no IPA until these are built.

## DEC-045 — Queue page and Favourites mockups approved (2026-11-13)

Owner, on docs/design/queue-favourites-mockups.html: "i approve E and F". Approved scope: board E (Queue: one scrolling
list with posters, "Downloading to Google Drive" then "Preparing for Kodi and AirPlay", running rows with their bar,
waiting rows saying why, Edit with – / ≡ remove and reorder, "Cancel All Downloads to Drive" as a red action at the
bottom) and board F (Favourites: one large title, the empty state, the Library's poster grid with All / Movies / Shows).
The notification details mockup (G–H) is not yet approved.

## DEC-046 — Notification details mockup approved, on condition that text fits (2026-11-13)

Owner, on docs/design/notification-detail-mockups.html: "ensure text fits and its not just ... otherwise i approve and you
can code it all in". Approved scope: boards G (a problem with a fix: plain "What happened", "nothing was lost" when true,
the fixes as one primary capsule and rows, Technical details behind a link with a facts table and short log lines, Copy
Details / Share Log; a Fix button on problem rows in the Notifications list) and H (good news in one line with no log;
a vague problem with plain words, Run Setup Again / Share the log / Restart Kodi; a warning that fixes itself). Condition:
titles and lines wrap to a second line instead of ending in "…" (the list rows and the sheet).

## DEC-047 — Library status without Ready, the show page, its ••• menu and Select approved (2026-11-14)

Owner, on docs/design/library-show-mockups.html: "for board a, we can remove the ready and a2. We have a section for it
elsewhere so it can be removed entirely otherwise i approve and it looks good". Approved scope: board A1 without its Ready
card and tiles (Library status lists only what needs the owner, what is working and what is up next; ready videos are listed
in Library › Movies / TV Shows), no A2; board B (episode stills and titles, one state line, a round outlined Repair, titles
that wrap, the row changing at once after Repair); board C (the ••• menu drawn by the show page, which becomes a dialog,
with Delete asking first); board D (Select with stills, names, checks, a count and a toolbar: Better Version, Prepare Again,
Delete with confirmation). No IPA until the owner has tested build 384 and sent its log; the work is committed without
being pushed until then.

## DEC-048 — Refresh checks only what is new, changed or not ready (2026-11-14)

Owner: "we should try and maybe speed up the refresh like if its already good to go then no need to re read it? make a
smarter refresh system please". This replaces the earlier rule that every Refresh re-reads every file. Library status
Refresh lists Drive and opens only new, changed or not-ready videos (ISSUE-247); holding Refresh offers Check Every Video,
which reads every file after asking.

## DEC-049 — Ask once per season when the chosen quality does not exist (2026-11-14)

The owner approved docs/design/quality-choice-mockups.html ("Yes"), boards A–D:

- **A:** one notice per season, not one per episode.
- **B:** a choice sheet: "Use the Best · <quality>", "Choose Another Version", "Keep Looking for <quality>", "Always Use the
  Best for This Show", Cancel.
- **C:** the season's versions with the real picture size a copy found.
- **D:** the show page's season card "Waiting for your choice" with Choose.

The first refusal or fallback in a season asks instead of downloading; the answer is kept per season, or per show with
"Always". Until it ships, the best real version is taken automatically (ISSUE-264).

## DEC-050 — No text is ever cut off (2026-11-14)

The owner, on the rig renders of the DEC-049 sheets ("Naruto.Shippuden.S02E33.480p.NF.W… · 2…", "Always Use the Best for T…",
a "640×4" chip): "ensure there is no … texts can't be cut off, maybe put that in the policy for mockups". APPLE-UI-POLICY §4.2
and §7 now say:

- No "…", clipped chips or overflowing text, in pages and in mockups.
- Say it shorter first, wrap second, and move the rest to the detail screen third.
- The rig render checks the longest real text.

The choice sheet gained wrapped row forms (title up to three lines, detail up to two). Existing pages that still truncate
are fixed when next touched.

## DEC-051 — Unified status approved: slim rows with a progress circle, and the copy sheet like the conversion sheet (2026-11-14)

The owner approved docs/design/unified-status-mockups.html: "actually wait I like the redesign, all mocks are approved now".

- **Board A, round 2:** Library status lists every job (download, getting ready, converting, AI Upscale) as one slim row of
  a grouped list, about 44 pt. Each row has a 34 pt progress circle with the percentage, the title with the episode first,
  one status line (step · speed · time left, or why it waits, in orange), and a small speed line. Up next is a grouped list
  with numbered circles. The four-number summary stays.
- **Board B:** a copy's sheet matches the conversion sheet, with the steps, a large progress circle beside the speed, the
  speed graph with its peak, Average / Done / Started, and Pause / Cancel.
- This replaces DEC-036 for the working rows and the detail sheet: a circle there, bars elsewhere (summary, steps).
- Colours: blue downloading, purple getting ready or converting, green AI Upscale, orange for why something waits.
- DEC-050 applies: no text cut off.

## DEC-052 — One Library index for every screen, with seven additions (2026-11-14)

Owner, on docs/investigations/library-one-source.md (PR #27): "it should show what's actually ready, so 84/87 and 49/53;
one index is amazing, then if I delete something or stop something one place it stops it everywhere", and "yeah" to all
seven recommendations. Approved: Library status shows the whole library ("84 of 87 ready") and each show its own total
("Naruto Shippuuden · 49 of 53 ready"), both from one index. Additions:
1. Every action (Delete, Stop, Retry, Don't Show Again, Clear) goes through the index and shows on every screen at once.
2. Screens redraw as soon as the index changes (a change counter), not on their own timers.
3. A self-check every few minutes (Drive vs copies vs preparation): safe fixes made, the rest logged.
4. One health line on every Library screen when Google Drive cannot be reached ("showing what was there at …").
5. The minute log line carries the same numbers the screens show.
6. Season chips show their progress ("Season 2 · 18 of 21 ready · 3 copying").
7. A 10-second Undo after Delete (files sit in Drive's Trash for 30 days).
UI parts (4, 6, 7 and the per-show total) get mockups for approval before they are coded.

## DEC-053 — Favourites list import and the anticipated-episodes bell approved and coded (2026-11-14)

Owner, on docs/design/favourites-import-bell-mockups.html (boards G–J, draft PR #29), after rounds of edits to the bell and
the import boards: "you can code it" and "build also the favorite import". Approved scope: (G) the season Download sheet keeps
Full season and Choose episodes only; a bell on the show page, top right opposite Back, shown only when the show has an
episode still to come, bare icon (thick white outline with a black edge; solid white when on); its sheet has two switches,
Alert me and Add to downloads automatically, kept per show, so a stream-only show can still alert. (H–J) Favourites is a third
Library row; Import a List reads pasted text or a text file, takes only the names (numbers, ticks, emoji, "(STARTED)" and
names in capitals are skipped, a bare "(3)" is a watch count shown as 3×, "//" splits a line), matches them through TMDb
(TMDb Helper's API key), keeps list order as rank, and ends with a report of duplicates, questions and names not found;
sort by list order, year, name, list or date added; a movie stopped part-way offers Continue Watching. Alerts do not depend on
the Library automatic-download setting. No IPA, release or merge; device behaviour is pending the owner's phone.

## DEC-054 — Sports: Library › Sports opens a landing page of three tiles (2026-11-15)

The owner, after looking at the round-1 mockups on the iPhone (`docs/design/sports-landing-mockups.html`, PR #33): "these are
money". Approved: **option A**, the tiles, and its can't-load state. Recorded in `docs/design/sports-approved-pages.html`,
which grows one approved page at a time and is what the code is built from.

- Library gets a **Sports** row between TV Shows and Favourites (the existing Library list, `portrait.LIBRARY`).
- The Sports landing page has a back button, a refresh button (top right), the title, "Updated …" and three tiles: **Live
  Now** (the big one, with the number of live games), **Upcoming** and **Leagues** (side by side), then one slim
  **Finished today** row. The tiles follow the Search category tiles.
- Nothing live: Live Now goes grey and says when the next game starts; it still opens. Updating: the same shape, small lines
  say so. Can't load: plain words and one "Try again" button; details go to the log.
- Owner (2026-11-15): every sports add-on will feed Sports eventually (The Loop, Loop Guide, Loop TV, the Loop Sports Hub and
  the others); the foundation (add-on access and the data behind the page) is coded by ChatGPT, not in the UI rounds. What
  the approved screens need from it is in [sports-landing-data.md](design/sports-landing-data.md).
- Not decided yet: the pages inside each tag (Live Now, Upcoming, Leagues, a league, a game) and the tag order (as drawn:
  Live Now, Upcoming, Leagues). Each page is mocked up and approved before it is coded.

## DEC-055 — Sports › Live Now: option B, all four add-ons, duplicates merged, closest to the end first, a tap plays (2026-11-15)

The owner, on the round-2 mockups (PR #35): "I like B. Yes order games from ending first at top, and yes have it open right away."
And on the add-ons: "we will use all 4, more sources the better, and if there is a duplicate make it show the best one or have
it show me different options if there are more than one it recommends". Approved boards are in
`docs/design/sports-approved-pages.html`.

- **Layout (option B):** one card per live game: league label, the two teams with their scores, the clock, then the game's
  sources under it, best first, each with a play button. League chips (All, NFL, NBA, UCL, NHL) filter the list.
- **Order:** the game **closest to its end** is first (the share of the game left, worked out per sport; a game whose end
  cannot be told goes last).
- **A tap on a source plays it at once** (no "How would you like to watch" sheet; Play on TV stays in the player as today).
- **Add-ons:** The Loop, Loop Guide, Loop TV and the Loop Sports Hub all feed the page (the foundation, coded by ChatGPT, may
  add others, DEC-054). Combining:
  1. A game that several add-ons list is **one game**, matched by league, teams and start time.
  2. The **same stream** (same picture size and language) from several add-ons is shown **once**, on the line of the one
     chosen as best, with the others named under it ("Also on Loop TV").
  3. **Different choices** (another size or language) stay as separate lines, the best one first.
  4. The clearest picture is tagged **Best**; a second source worth recommending is tagged **Also good**; the rest carry no tag.
  5. The page shows whatever the add-ons that answered found; one slow or failing add-on never blanks it.
- Options A (one row per game, sources on its own page) and C (one row per source) were not chosen.
- The **nothing-live** page ("No games live right now", the next game's time, a "See Upcoming" button) was approved too (owner: "looks great").

Rule detail for the foundation: [design/sports-live-data.md](design/sports-live-data.md).

## DEC-056 — Sports › Upcoming: option A, a tap opens the game's page; a league is a filter (2026-11-15)

The owner, on the round-3 mockups (PR #36): "I pick A and yeah have it open its page". Approved boards are in
`docs/design/sports-approved-pages.html`.

- **Upcoming (option A):** a compact list by day (Today, Tomorrow, then the date), soonest first. Each row: the start time (and "in 45
  min" when it is within the hour), who plays whom, the league label and how many sources are ready ("2 sources", "No sources yet").
  The same league chips as Live Now filter it. A game that has started moves to Live Now by itself. Times are in the phone's time zone.
- **A tap on a game opens its page:** the teams, the start time where a score would be, "Starts in 45 min", and the sources found so far,
  best first, which play at once (the same source lines as Live Now); or "No sources yet. Check back closer to the start."
- **Leagues (owner, same day):** "leagues is just a good way to look at only those games". A league page is the approved Live Now cards and
  the approved Upcoming list filtered to one league; no new game layouts are drawn for it. Only the list of leagues is new (PR for round 4).

Rule detail for the foundation: [design/sports-upcoming-data.md](design/sports-upcoming-data.md).

## DEC-057 — Sports: every page approved; Claude codes it, The Loop first, one page at a time (2026-11-15)

The owner, on the round-4 mockups (PR #37): "I like A! and yeah live first, and I approve the nothing playing screen, so that's all
pages". And on who builds it: "ChatGPT won't be doing the foundation, it's actually super easy if we start with only The Loop; Chat is
implementing more backup providers as we speak, and we will implement them later once this is set up with The Loop and the other
providers that are already pre-installed and working. Would you like to start coding the pages and testing implementation? Maybe start
with one page at a time."

- **Leagues (option A):** a section per sport; each league has its label, name and how many games are live and when the next one is.
  Sports with something live first, then the rest in a fixed order; inside a sport the leagues with something live first. A tap opens a
  league page: the approved Live Now cards and the approved Upcoming list, filtered to that league. A league with no games says so (WNBA board).
- **All pages are approved** and in `docs/design/sports-approved-pages.html`: Library row, Sports landing, Live Now, Upcoming, a game's
  page, Leagues, a league page, and the nothing / can't-load states.
- **Who builds it (supersedes the ChatGPT notes in DEC-054, DEC-055 and DEC-056):** the owner's follow-up: "give me a prompt to have ChatGPT code its
  own set of pages, and you review and fix it once done". The foundation is The Loop first, then the other pre-installed, working providers; the
  backup providers the owner's ChatGPT is writing come afterwards. The combining rules of DEC-055 stay, so a provider is added without changing a page.
  - **Claude:** the data contract (`sports_model.py`, `sports_provider.py`, tested), The Loop provider, the Library › Sports row, the Sports landing,
    Live Now, a league's page, wiring a tap on a source to playback, and the review of ChatGPT's pages.
  - **ChatGPT:** Upcoming, a game's page and Leagues, built against the contract and its sample data, following
    [design/sports-chatgpt-brief.md](design/sports-chatgpt-brief.md); one page per commit on its own branch, then a draft PR that Claude reviews and fixes.
  - Each page is checked in the desktop Kodi rig against its approved board, then on the owner's iPhone.

## DEC-058: The Loop family and The Crew are the sports providers; both are bundled in the app (2026-11-15)

- **Finding:** build 538's discovery log showed the Loop add-ons were not installed in the iPhone app (`Unable to find plugin`), so the
  Sports page had no data. They had been `excluded_or_deferred` in the add-on plan.
- **Owner decisions:** bundle The Loop family (The Loop, Loop Guide, Loop TV, with their dependencies); the main sports providers are
  **The Crew** (it has a sports section, "Bluehat") and **The Loop**; the other backup providers (PR #32, merged) are movie/TV only and
  appear as extra sources where they carry a game. The owner allowed fetching the Loop repository as Kodi does, because its host answers only
  Kodi's own client.
- **How:** pinned in `migration/provider-fallback/source-lock.json` (new `sports_roots`) and staged by `provider_addons.py` like the PR #32
  providers: SHA-256 per package, no native code, background services removed, no account state. `script.module.pycryptodome` (native) and
  `plugin.video.dailymotion_com` (not offered by the repository) are dropped from the Loop manifests; Loop TV streams that need AES may not play.
  The Loop's own code is obfuscated by its author and is shipped unchanged.
- **Not yet done:** the Loop's data is read by the discovery walk (`sports_loop.py`, now also The Crew's sports menu) from the owner's next phone log;
  the real adapter and the phone check come after that.

## DEC-059: Subtitles menu is a full-height right drawer; hold a track to find another or remove it (2026-11-16)

- **Owner:** liked option C of `docs/design/subtitles-menu-mockups.html`, then asked for: "if I hold down a subtitle like English or Spanish I can
  remove/delete it or find new ones if the one found is bad". Mockup: `docs/design/subtitles-manage-mockups.html` (owner: "BEAUTIFUL").
- **Design:** the drawer shows Download and apply, "On this video" with up to five tracks (the list scrolls), and one row "Timing and more" (Timing,
  Find another, Add from a file, Remove, Use for all videos, keys). Holding a track opens Find another <language> and, for a subtitle this menu downloaded or
  added from a file, Remove from this video (asks first). A track inside the video file cannot be removed. The same actions are on the More page.
- **Remove** hides the track in the menu, turns it off if it was on, and deletes the file the menu downloaded; the player keeps its own copy of the track
  list until the video ends. Audio and Playback speed keep their dropdown.

## DEC-060: Sports games come from ESPN's public scoreboard feed; add-ons are only for streams (2026-11-16)

- **Why:** the discovery logs (builds 544-548) showed that none of the Loop add-ons gives games on the phone: The Loop fails or blocks for 22 minutes, Loop TV's server answers 404,
  Loop Guide lists five buttons, and walking The Crew ended the app. The owner agreed to the recommended route: "make sports work".
- **What:** `sports_espn.EspnProvider` (sports_provider's real provider) reads `site.api.espn.com/apis/site/v2/sports/<sport>/<league>/scoreboard` for 14 leagues (NFL, college
  football, NBA, WNBA, college basketball, NHL, MLB, Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Champions League, MLS): the plain scoreboard and tomorrow's date (a date range
  answers HTTP 400), gzip, merged by event id; one league failing never fails the rest. Live games show score, clock and how much is left; upcoming games the start time.
- **Not official:** the feed is the one ESPN's own site uses; it has no key and no promise. If it changes, the pages say "Can't load" and the log says why (`Kodi iOS Sports: no league answered (...)`).
- **Streams:** every game says "No sources yet" until an add-on can supply a stream for it (the merge rules of DEC-055 stay). The Crew and The Loop are not called (`sports_loop.WALK = False`).


## DEC-061: Sports games and streams come from JetExtractors; ESPN stays dormant (2026-11-16)

The owner chose The Loop family's source add-on over ESPN. `sports_jet.py` is the provider; JetExtractors is called only through its own public classes and `get_extractors()`, so any check it makes on callers is
respected, not bypassed. Supersedes DEC-060 for the phone; ESPN is kept behind `KODI_IOS_SPORTS=espn`.


### DEC-061 implementation follow-up — normal Loop routes (2026-11-17)

Following the owner's request to use the working Deck path across providers, the app reads The Loop's normal Kodi plugin listings and plays their exact plugin routes. Loop runs as its own add-on; bootstrap does not import protected JetExtractors on this path, impersonate another caller, or alter authorization. Public schedule data validates unique paired-team matches and current live/upcoming state; it supplies no stream. This currently limits matched coverage to the supported 14 schedule leagues; unmatched/ambiguous events and standalone channels are omitted, rather than guessed live. Independent source fallback remains separate. Unknown-quality native routes stay separate choices because their asynchronous failure cannot safely be treated as synchronous success/fallback.


### Owner-authorized direct-addon diagnostic IPA — 2026-11-17

Owner: “send me a ipa with the fresh stuff and any fixes uve done and ill open the loop as a addon without the ui then send log.” This authorizes one fresh test IPA/prerelease from claude/sports-jet, with the current fixes and startup preparation of the recognized shared proxy files. It does not authorize merging PR #43. Keep authorization checks and configuration intact; do not claim the unresolved automatic-picker dialog issue is fixed. Legacy discovery is disabled in favor of on-demand catalog loading.


## DEC-062: American ESPN schedule with The Crew playback (2026-11-17)

Owner reports The Crew works on the phone and explicitly replaces Loop as the Sports source provider; Loop is deferred. ESPN is the catalog authority, rather than constructing the event list from scraper answers. Default scope is NFL, NBA, WNBA, MLB, NHL, college football, men's college basketball and MLS, including Canadian teams in those leagues. Future filter customization, Formula 1 and boxing are deferred by the owner. No overseas leagues, unscheduled channels or ambiguous team guesses enter the default catalog.

Retain ESPN event ids, start times, state, scores and clock even when a source is missing. Add only uniquely matched Crew native routes, preserving their entire query and Crew's own resolver/player/inputstream handling. Do not import protected JetExtractors, impersonate callers or alter authorization. Existing Loop/independent modules remain for compatibility but the real Sports collector is Crew-only. No new IPA, release or merge is authorized by this integration/testing request.

## DEC-063: ESPN live and upcoming, Crew discovery only for live games (2026-11-17)

Owner confirms ESPN supplies both live and upcoming games; search Crew for sources only after ESPN marks a game live. Keep the American league scope and unique matching of DEC-062, preserve upcoming games even without sources, and do not claim a live broadcast has played from menu-only logs. Reuse a fresh schedule across navigation; explicit refresh forces a check. Crew's native menus do not expose a direct game lookup, so scan relevant live leagues and the shared live-sites route. No IPA or merge authorized.

## DEC-064: Preserve Crew's supported Kodi service (2026-11-18)

The owner requested investigation and repair of Crew's missing segment proxy using its supported behavior. This is a narrow exception to DEC-058's general removal of new add-on services: retain Crew's pinned upstream `service.py` declaration and launcher. For a reused Crew add-on, restore the declaration only when the exact pinned version and launcher bytes match; otherwise fail packaging instead of changing an unknown installation. The upstream service also runs Crew background workers and can fetch its proxy module from Crew's remote source; this is upstream behavior and is not proof of phone compatibility. Other provider services remain disabled by the existing policy. In the isolated Kodi rig, Kodi started the genuine declared service and its local proxy accepted connections. No IPA or merge is authorized.

## DEC-065: ESPN for every Sports list, time and score; Crew only for a game's sources (owner, 2026-11-20)

- **Owner:** "pull only what's needed from the Crew to watch the games and shows, not the UI … Crew is only used for sources, like Movies and TV use it for backup sources. It speeds things up; the lists overlapped our loader."
- **Decision:** the phone's Sports provider is `sports_hybrid.HybridProvider`: ESPN supplies the games, leagues (including UFC, F1 and golf), start times, live scores and clocks. Crew's collector (`sports_jet_run`) is started only when a game's page asks for its sources (`sports_provider.crew_sources`), never by a list. Sources found for a game stay for the session; none found is "None yet".
- **Supersedes:** DEC-061 (the real provider is JetExtractors) and DEC-063 (Crew discovery for live games). `KODI_IOS_SPORTS=espn` runs the same ESPN provider without Crew.
- **Consequence:** list rows show "No sources yet" until a game is opened; a reminder finds sources on its own schedule (sports_reminders, every 10 minutes for games within 3 hours).

## DEC-066: Unlicensed preserved archives stay private; PR #56 may be merged once CI is green (owner, 2026-11-26)

- **Owner:** "sure do the 4 backups update pr and merge it if this is good".
- **Decision:** the four preserved archives without a stated license (plugin.video.jetproxy, repository.umbrella, crew-remote-modules, script.module.go; see docs/SOURCE-PRESERVED-ARCHIVES-RIGHTS.md) stay in this private repository only. They are never published in a public release or a shared IPA. A public release of the app is a separate decision.
- **Merge:** the owner authorized merging PR #56 into `main` if the workflow run and checks are green. No release is published by the merge; the IPA from the manual workflow run is a prerelease test build.

## DEC-067: The Loop's sources are shown with The Crew's (owner, 2026-11-29)

- **Owner:** "yeah we need the loop in case the crew doesn't work, we will deep dive the fix if it doesn't work", then "can we at least have the loop show up again under sources? more sources the better".
- **Decision:** DEC-065 stays for games, times and scores. For a game's sources, The Crew and The Loop are asked at the same time (`sports_hybrid` `extra_sources`): Crew's sources first, The Loop's added when they arrive (its providers from `sports_loop_routes`, best first, six at most, two at a time, 45 s). Sources the service's prefetch already found get The Loop's added once per game. A failing Loop never hides Crew's and the other way round. No background Loop walking. `KODI_IOS_SPORTS_LOOP=off` keeps Crew only. Earlier Loop attempts failed or blocked (22 minutes, HTTP 403); whether it works on the phone is unknown until a log shows `sources for ... (extra)` failures or Loop lines in the list.

## DEC-068: Setup items live in Settings, Home stays as it is (owner, 2026-11-29)

- **Owner:** "home needs to go to home with settings refresh and everything just like normal and the settings tab could have a red for required items and yellow for sign in needed again ... we are literally adding that and moving the rest of the settings up as the required items are done"; then, of the done state, "have it auto hide in 5 seconds and have a small text that says that"; "thats beautiful, yessir please build all pages".
- **Decision:** a "Finish setting up" card under Master user in Settings (`settings_page.setup_card`, mockup `docs/design/setup-items-in-settings-mockups.html`): AllDebrid and Google Drive REQUIRED (red), Trakt and Notifications OPTIONAL (grey), a service that needs the person again SIGN IN NEEDED (yellow). A finished item shows DONE for 5 seconds with a small line saying so, then leaves and the rest of Settings moves up; with nothing to do there is no card. Home keeps refresh, bell and gear; the gear gets a red dot while something is required or yellow. State is `setup_items.py` / `setup_state.py` (window properties `KodiIOS.Setup*`).
- **Sign-in pages (mockup `sign-in-pages-mockups.html`, owner: "those were so pretty"):** Drive's and Trakt's own dialogs are replaced by one app-style sheet (`signin_dialogs.py`, skin files `IOSSignInDrive.xml` / `IOSSignInTrakt.xml`): tile, "Sign in to <name>", YOUR CODE big, time left, Open link (main button), Remind me later, Cancel. Kodi does not pick a skin file named like the add-on's own window (rig, 2026-11-29), so Drive's `QRDialogProgress.create` is pointed at the new file by a build-time patch (falls back to the plain dialog if it cannot open) and Trakt's one `traktapi.py` line is changed at run time (`trakt_patch.py`, exact version 3.9.0 only). Home banner "needs you to sign in" with Sign in / Not now (hides for a day): `setup_banner.py`.
- **Not verified:** the phone; Drive's patched dialog code (build-time, checked only against the rig's unpatched source); Trakt's real device-code flow (the rig has no network); Open link on the phone (framework r9).

## DEC-069: Sign-in links from the app work behind iCloud Private Relay (owner, 2026-11-29)

- **Owner:** "do whats needed to fix private relay so it doesnt need to be turned off and people can sign in! I approve whats needed use your best recommended path".
- **Cause (read from the pinned server, commit 5923ee4):** the sign-in server starts a sign-in only for a browser whose network address (IPv4, or IPv6 /64) is one the Kodi device registered. Safari behind Private Relay arrives from another address.
- **Decision:** the link the Open link button opens carries `?k=` SHA-256(pin password + ":" + pin), a proof only the app can make. The owner's server (patched at deploy, `scripts/patch_signin_server.py`; each change must match exactly once and the server's own tests must pass) accepts a browser with a correct proof whatever its address and adds that address to the code's networks. A hand-typed code, or a link without the proof, is checked as before. The proof is a one-way hash: it cannot be used to poll for tokens (that needs the password). The QR code on the dialog keeps the plain address.
- **Cost:** the same-network check no longer applies to links opened by the app. Anyone shown the full link (not the QR code) can start that one sign-in; the tokens still go only to the Kodi device that made the code, and the code lives 3 minutes.

## DEC-070: Game pages check their sources and keep the 3 best measured (owner, 2026-11-29)

- **Owner:** "it should check them all in the background when i open a sports page showing a loader bar ... maybe have it find 3 of the best ... ensure it saves progress ... for the sports source checker do 0 of x" (mockup `docs/design/source-check-mockups.html`).
- **What it does** (`sports_source_check.py`, `sports_source_probe.py`): sources are checked best-known first until 3 work. Scraper, independent and FawaNews sources give their stream address without playing. Crew and Loop sources only open in Kodi's player, so they are test-played windowed one at a time and stopped as soon as the real stream address is known (a local-proxy stream is watched ~9 s with the same clock check a real play uses). The playlist gives picture size, frame rate and bitrate; the first ~4 s of video are downloaded and timed (Working = arrives at least as fast as it plays, Slow = at least half as fast, else Not working); two measurements at a time; each request times out at 6 s. Results are written to `sports-source-checks.json` after each one, so leaving and coming back carries on; Working/Slow results stand 10 minutes, a dead one is tried once more after 5 minutes and rests 30 minutes after two. Two sources behind one address are measured once.
- **Guards:** only for a live or soon-to-start game, with nothing playing, off cellular, and while the setting "Check game sources in the background" is on (default). Tapping Play or leaving the page stops it; a test-play never stops a stream it did not start.
- **Cost / risk:** a test-play can briefly take the iPhone's audio from another app; the Home property `KodiIOS.SourceCheck` marks a check in progress. Not measured on a phone yet.
- **Not built:** the mockup's tap-a-source sheet with "Check again".

## DEC-071: Google Drive sign-in without the Cloudflare worker (owner, 2026-11-30)
- **Owner:** "ok build the no-server drive sign in" (after the feasibility note in docs/DRIVE-WITHOUT-SERVER.md; reason: easier to share, no worker to keep running).
- **Decision:** the phone signs in to Google itself with a Google "desktop app" client (PKCE, return to a one-time page on 127.0.0.1) and refreshes tokens from Google (`google_direct.py`). The worker stays as the path for builds without a client and as an automatic fallback.
- **Cost:** the client secret is inside the published IPA (Google does not treat a desktop client's secret as confidential); it is supplied as a repository secret, never committed. The add-on's pinned code is patched in more places (see the doc), so a pin update must re-check them.
- **Not verified:** everything above is host-tested only; Google and the phone have not seen it.

## DEC-072: Google Drive account pages and the downloads account (owner, 2026-11-30)
- **Owner:** approved docs/design/drive-accounts-mockups.html ("bang i approve"): the Accounts page's Google Drive row opens the account list; the list, one account's page, Remove account and Save downloads to are the app's own pages; Shared with me and Starred are removed for good (with the app-files sign-in they are always empty).
- **Decision:** one account is the downloads account (`drive_target.py`, saved on this phone): uploads, the AllDebrid copies, the Library and the stream proxy all take it as "the first account"; with none saved it is the first account, as before. Switching drops the saved Library lists (they are rebuilt) and the upload folder cache is keyed by account. Remove account only removes it from this phone; it does not delete anything in Drive and does not end Google's access for other devices.
- **Not verified on the phone:** everything here is host-tested and rendered in the desktop rig only.

## DEC-073: Storage card says used of total (owner, 2026-11-30)
- Approved mockup `docs/design/drive-storage-mockups.html`: Library > TV Shows / Movies shows "185 MB of 15 GB", a bar (blue = Kodi, grey = everything else in the account), "Kodi X · Other files Y" and the free space with the account's name; under 2 GB free the line turns orange and says to switch account in Settings. Google's storage answer is asked in the background (`drive_storage.py`, at most every 10 minutes) and kept per account; with no answer the card keeps its old wording. Tapping the card still opens Free Up Space (the mockup first said account choice; the existing tap was kept).

## DEC-074: The README shows approved design mockups as pictures (owner, 2026-11-30; entered as DEC-070 on main, renumbered at the merge because DEC-070 was already the game pages)
- The README is now a short front page (features, install, status, contributors); the old migration write-up moved unchanged to docs/PROJECT-HISTORY.md.
- Its pictures are the owner-approved HTML mockups rendered to PNG (docs/images/: home, customisation, library, sports, notifications, settings; the first-run checklist and the Google Drive and AllDebrid sign-in pages, added 2026-11-30). They are mockups, not device or rig screenshots, and show no real artwork. The README says so under the table.
- `scripts/check_project.py` still refuses every other image: only those exact paths are allowed (`README_IMAGES`). Rig screenshots still never go into Git.
- Open for the owner: the Sports picture shows real team names and crests, and two pictures use real movie titles without artwork; swap for made-up names if preferred.

## DEC-075 — Documentation images allowed in docs/images/ (2026-11-30)

Owner: "i change the rules! i want images to be uploaded". Images (.png, .jpg, .jpeg, .webp, at most 1.5 MB each) are now allowed
in docs/images/ only, so the README and docs can show what the app does: rendered diagrams and mock screens. Unchanged: no film
artwork, posters, logos, Apple fonts or Apple marks; mock screens use placeholder colour; screenshots from the owner's phone,
accounts, Drive IDs or logs stay out of Git unless the owner supplies one on purpose; video, audio and every other binary type
remain forbidden. Each image is labelled by evidence class (mockup, desktop rig or device) in the page that uses it.
scripts/check_project.py enforces the folder, the suffixes and the size.

## DEC-076 — Settings > How it works page approved (2026-11-30)

Owner, on docs/design/how-it-works-mockups.html: "i approve k1-4". Approved scope: boards K1 (the page: Watching, Downloading,
Preparing, Watching on a TV, New episodes, Favourites, and Sports greyed "Coming later"), K2 and K3 (Watching, with a With
Umbrella / Without switch that flips the numbered steps), K4 (Downloading: five numbered steps). Text and code-drawn icons only;
wording follows docs/HOW-IT-WORKS.md and must stay true to the code. Sports stays "Coming later" until it exists. No IPA, release
or merge; device behaviour is pending the owner's phone.



## DEC-077: Direct Google authentication only; remove the sign-in worker (2026-12-01)

Owner requests repository-only removal of the Cloudflare sign-in worker and every
server fallback so the repository can move without that infrastructure. Delete the
deployment workflow, patcher, helper, settings and their tests; retain the direct
Google PKCE/one-time 127.0.0.1 page, drive.file scope, build-supplied Desktop client,
token exchange and owned-token refresh. Missing build configuration gives one short
message, never an alternate authentication route. The bounded wake marker remains
solely to keep the local callback reachable while Safari is open.

A saved account whose refresh token has no fingerprint in google-direct.json cannot
refresh: mark the existing account-specific signed-out state and ask for sign-in
again through Settings > Accounts. Do not send it to a server, revoke it or delete
media. Its cached access token may work until refresh; the new app-file grant can
have narrower visibility. Old ISSUES/DECISIONS entries and historical build reports
remain historical evidence, not current architecture. Public DNS-over-HTTPS, speed
probe and provider references to Cloudflare remain unrelated and unchanged.

Repository change only: no Cloudflare resource, secret or variable was changed. No
merge, IPA or release authorized. Host tests do not prove real Google/iPhone behavior.

## DEC-078: Approved first-launch checklist (owner, 2026-12-02)

Owner explicitly reconfirmed board 1 of docs/design/first-run-setup-mockups.html
with the supplied picture: "beautiful! this is the page", asking that Allow fit.
This supersedes the earlier removal of the additional checklist from PR #78's
scope. Use that existing design and the existing Google Drive, AllDebrid and Trakt
sign-in flows; notifications ask through the existing native permission API only
after tapping Allow. Reuse portrait/status_ui typography, cards, icons and buttons.
Give the trailing action its own inset column; bottom-anchor the footer for both
1080x1920 and 1080x2090 canvases. No internal skin-ID/native-engine change.

Show it once before mutable skin initialization on a new profile. A separate
welcome.json receipt preserves shown/skip choices; a previously COMPLETE profile
without that receipt is an upgrade and bypasses it. Existing Settings/Home setup
reminders remain the way to finish later. Optional Trakt authentication waits for
an explicit tap; its own credentials and OAuth client remain independent.

Desktop Kodi rendering and synthetic host checks are not iPhone first-launch or
live authentication evidence. Owner device retest remains required.

## DEC-079: Set up Kodi page, sign-in sheets and AllDebrid subscription states (owner, 2026-12-03)

Owner approved docs/design/set-up-kodi-simple-mockups.html, set-up-kodi-sign-in-mockups.html and set-up-kodi-subscription-mockups.html. This replaces the
board-1 layout of DEC-078 (same flow, same sign-in actions). Everything on the page is optional: Google Drive (downloads go to the phone's Files without it) and
AllDebrid (torrents work without it, with a P2P VPN) lose their REQUIRED status, in the page, the Settings card and the README. No tags; the subtitle is
"Sign in to what you want."; one short detail line per row; a two-line no-AllDebrid note; a white button and "Skip for now".

AllDebrid without a subscription: after sign-in the app asks AllDebrid about the account (user.isPremium, a field the AllDebrid API v4 documents; if the answer
lacks it nothing is assumed). A free or ended account gets the "Subscription needed" sheet (Open AllDebrid, Use a VPN instead, Not now), a "Subscribe ›" action on
the row and Settings card, and, at the next app start, the Home banner. The upgrade link is https://alldebrid.com/offer/ (AllDebrid's own page; the app promises
nothing about trials). Owner confirmed it works: signed out it asks to log in first, then shows the plans; signed in with a subscription it says so. Not verified on a phone; whether the torrent fallback takes over by itself after a subscription ends is still to be confirmed from a log.

## DEC-080: The Loop family and Umbrella are packed in the app (owner, 2026-12-04)

Owner: "we need umbrella to be installed upon install"; all add-ons packed in the IPA, the first open only enables, configures and builds caches. The 14 The Loop
add-ons (`source-lock.json` of provider-fallback, `install: app`, `sports_roots`) and Umbrella 6.8.02 ride inside the app and are listed in the system add-on
manifest as optional, so Kodi enables them at discovery with no "Disabled add-ons" prompt. The app's hooks into Umbrella (Deck source page, backup providers, link
recovery, unlock cache) are applied while building (`hook_umbrella`), because the app folder is read-only on the phone; its "External Providers" notice is shipped as
already seen. The Loop's database origin is stamped before it is enabled. The fallback install from `repository.loop` stays for builds without it (ISSUE-601).

**Open, owner's call before any IPA ships them:** the locks mark the rights to redistribute The Loop and Umbrella as not reviewed. Packing them puts their code in the
IPA itself (Umbrella carries GPL-3.0 text; The Loop states none in the lock). Nothing is built or released until the owner approves. Not verified on a phone.

## DEC-081: TorBox is the second debrid service, signed in like AllDebrid (owner, 2026-12-04)

Owner: "add torbox as the second debrid ... coded just like alldebrid, so people have a choice to sign up with torbox for streaming or alldebrid for a premium
streaming experience"; if one does not work the app recommends the other. Debrid services are the only live dependencies besides direct links; Elementum is not a
substitute (it needs live peers, downloads before it plays, uses the phone's storage and shows the phone's IP).

Built: `torbox.py` (client over TorBox's documented API), `torbox_token.py` (key store, the app's own sign-in outranks Umbrella's `torboxtoken`),
`torbox_account.py` (device-code sign-in, typed errors, health under `torbox`), `torbox_signin_ui.py` + `torbox_signin_page.py` (the app's choice sheet, same
steps as AllDebrid: code, Open link, Cancel; "Subscription needed" for the free plan), a TorBox row in Accounts, `debrid_advice.py` (Home banner suggesting the
other service when one is refused, unpaid or not answering and the other is not signed in). A key signed in through the app is also given to Umbrella
(`torboxtoken`, `torbox.enable`), so its source list asks TorBox; signing out removes it only if it is the key the app put there.

Not yet built (each needs the owner): the prettier sign-in sheet and the TorBox row on the Set up page (mockup first); automatic retry of a failed stream on the
other service; downloads to Drive through TorBox. Not verified with a real TorBox account or on a phone: sign-in start and polling were run against the real API
(no account), everything after the code is entered runs only against a fake.

DEC-081 addendum (2026-12-04): the app's own AllDebrid sign-in is now also handed to Umbrella (`alldebridtoken`, `alldebrid.enable`), closing the gap ISSUE-488 left; a phone signed in before this gets its key synced once. A streaming-service choice sheet (`debrid_choose_page`) lets people pick AllDebrid or TorBox. The first-run checklist (one "Streaming service" row), the Settings card and the banner words are drawn in docs/design/streaming-service-mockups.html and wait for the owner's approval; they are not built.

DEC-081 addendum 2 (owner review of the mockup, 2026-12-04): sheets fit their content (no empty grey); the choice sheet and Accounts use tile icons from the app's own icon set (cloud-arrow-down for AllDebrid, box for TorBox; real brand logos are not used: they are trademarks and the repository refuses image files, so owner-supplied logos would need a DECISIONS entry and a check_project allowance); the TorBox code is one line; the "suggested" tag is gone and the app says plainly "AllDebrid is down right now" / "AllDebrid needs you to sign in again" / "AllDebrid has no active subscription" with "Sign in to TorBox to keep streaming." (and the same the other way round).

## DEC-082: Live TV from the owner's own playlist, drawn by the app, not by Kodi's PVR (owner direction 2026-12-04; design only, nothing built)

- **Owner direction:** a person adds a playlist (Accounts › Your sources). Sports channels in it go to a Live TV row under Library › Sports, and that row is
  hidden when the playlist has none. Everything else live gets a Live tab (label "Live") that is switched on in a new Settings › Tabs page and sits between
  Movies and TV; six tabs. Movies and episodes on a channel get their details from TMDb through TMDb Helper. Mockups: docs/design/live-tv-mockups.html.
- **Rig test (desktop Kodi rig, 2026-12-04, iptv-org noram.m3u, a public playlist of free channels):** the playlist has 2,882 channels in 12+ groups (111 Sports,
  173 News, 136 Movies, 150 Series), 88 % https. Kodi's own player opened and played HLS streams from it (720p and 1080p CMAF, video clock advancing). A dead
  channel (refused connection) opened nothing and Kodi showed no message, so the app must say "this channel is not working" itself; about 4 in 10 sampled
  channels were dead. Its XMLTV guide is 4.7 MB (38 MB unpacked), covers about 400 of the playlist's channels, and parses in 0.6 s on a desktop: on a phone it
  must be read as a stream and only now and next kept.
- **Kodi's IPTV Simple Client (`pvr.iptvsimple`) is not in the IPA** (the add-ons in build-275 include no PVR client), and the earlier idea of using it is
  dropped. The app reads the M3U and the guide itself (Python, in the bootstrap add-on) and plays a channel with the normal player, which the test above shows works.
- **Not proven:** the same playback on the iPhone (rig is desktop; no audio sink in the sandbox), the six-tab native bar (the KodiGlassBar framework is prebuilt
  for five pages and needs a new build), and TMDb matches on real guide titles.

DEC-080 / DEC-082 addendum (owner, 2026-12-04): **Loop and Umbrella are included in the IPA** (the rights question in DEC-080 is answered yes). The app uses
Umbrella only as the dependency that resolves streams, so the Umbrella-only Real-Debrid/Premiumize sign-in page goes (the app's own sign-in pages replace it).
**Real-Debrid is the third debrid service** (design drawn, not built). The Live tab and its page are named "Live", not "Live TV"; sports channels stay out of the
Live tab because Library > Sports has them (its row is called "Live channels" in the mockup so it is not confused with Live Now). The owner asked for the IPTV
client in the IPA; the app instead reads the playlist itself (rig-proven), and the client stays out unless the owner asks for it again with the signing risk in view.

DEC-082 build status (2026-12-04, desktop Kodi rig only, nothing on an iPhone): **built and rig-checked** - Accounts (Streaming, Your sources, Storage & History), the
Live page (rows, chips, See all, channel sheet, favourites, can't-load), sports channels under Library > Sports > "Live channels", TMDb details (year, rating,
plot, via TMDb Helper) on cards and the channel sheet, the Settings tab switches (Settings > Customisation > Tabs & Rows, Library always on, Live listed only with
a playlist), and a six-tab skin bar (Live between Movies and TV; it closes up around switched-off tabs). **Not built / not proven:** the *native* glass bar still
holds five tabs (its framework and the Kodi patch must be rebuilt on macOS CI and tried on the phones), so on a phone with the native bar Live is reached from
Library > Live; drag-to-reorder tabs; the add-playlist sheet with three fields (it asks name, link and guide one after another with the iPhone keyboard);
Real-Debrid; the single sources module (Loop/Crew inventory). Rig checks never prove iPhone behaviour.

DEC-082 update (2026-12-04, later): the tab rules are Home first, Library then Search last (always on), and only Movies, Live and TV switch on and off (owner). Tab
reordering is not built: a static skin cannot reorder at runtime. The settings page is titled "Tabs". The Add a playlist sheet is the approved board 4 (a dedicated window,
playlist_sheet.py). Debrid backup (debrid_pick.py): signed-in services are tried AllDebrid first, then TorBox; a service that is offline, timed out, refused or that rejects the
account hands new streams and new downloads to the other, a "no" about the item does not; TorBox also feeds the Drive download queue (`tb:` ids). The native glass bar takes a
tab layout (framework r10 source, `kodi_glassbar_set_tabs`, Kodi patch table) and keeps five tabs with an older framework or executable; none of it is compiled or tried.
Sports source evidence is recorded in docs/SPORTS-SOURCE-EVIDENCE.md.

## DEC-088: Own our scrapers: vendor the MIT-licensed JetExtractors code (owner, 2026-12-05)

- **Owner:** "Literally take everything from the jetextractors so we can upgrade it ourselves … I don't want to depend on someone else for anything other than a debrid service and the physical source itself … ensure rig testing is done so eventually we can remove the jet extractors add-on."
- **Decision:** the readable, MIT-licensed JetExtractors v3.3.35 code (licence kept in `migration/own-extractors/LICENSE.md`) is imported into `migration/own-extractors/ownextractors/` and maintained by us. This reverses the DEC-062 line "do not import protected JetExtractors" for that code only.
- **Replaced, not copied:** the upstream remote configuration, caller whitelist/ban check, version gate, endpoints and scraper updater are encrypted, layered exec blobs that fetch their rules from a third-party service. They are not decoded, copied or run. `extractor.get_extractors()` is our own (local `domains.json` overrides, local `own_config.json`); nothing is fetched or executed from a remote service. The 11 scrapers and 3 helpers that are also encrypted are listed in `NOT-IMPORTED.md`; we write those ourselves where wanted.
- **Not authorized:** no IPA, merge or release. Not wired into Sports or any page yet. Live-site behaviour and rig testing come next; offline checks (`scripts/test_own_extractors.py`) prove only that the code loads and registers.
- **Still open:** Loop-check option A/B, the Sports page mockup approval, which scrapers to keep.

## DEC-089: Only our own scrapers feed Sports; The Crew and The Loop are to be removed (owner, 2026-12-05)

- **Owner:** "i want it to be only our scrapers" (after seeing three sources of streams in one list), earlier: "once rig testing and live games work in your rig we will remove the crew and the loop for good (first a test with it just disabled then we can go for full removal), but we first need it to be working".
- **Decision:** the target is our scrapers alone. Order: (1) a test with The Crew and The Loop switched off (a switch, not a deletion), (2) full removal after that test works. The game page is redesigned for one source of streams (mockup `docs/design/sports-game-streams-mockups.html`, awaiting approval): picture-size badges, automatic checking of every stream, no Crew/Loop wording.
- **Evidence behind it:** `docs/SCRAPERS.md`, "Number comparison". Our scrapers found sources for 9 of 10 live games (53 sources, 2-12 s per game); the owner's phone logs show The Crew's walk taking 20 s for 5 streams and The Loop taking about 3 minutes, freezing the app (ISSUE-622).
- **Not authorized:** no IPA, merge, release or removal yet. The comparison is not a same-run side by side.

## DEC-090: Test IPA with only our own scrapers feeding Sports (2026-12-05)

Owner: "lets fix the open failures then push a ipa out with the loop and crew off (not removed) so we can test your scrapers", then "we dont need a switch for it we will test this and if it works we will remove the crew and loop and everything entirely since ours is way better". This authorizes one test IPA built from `claude/own-scrapers` (workflow dispatch, prerelease) in which Sports asks only our own scrapers: `sports_provider.CREW_AND_LOOP = False` (a code constant, not a user switch; it supersedes the switch idea in DEC-089). The Crew and Loop code stays in the tree until the owner judges the test; deleting it is a later decision. Movies and TV still use Crew. It does not authorize merging #82, closing other PRs, or a release.

Owner, 2026-12-05, later the same day: our scrapers must also cover TV and movies before the Crew can be removed ("that was going to be a future development but we cant remove them until thats done"). So DEC-090 removes nothing yet: Sports uses only our scrapers in the test build, and deleting the Crew (and the Loop, which Sports uses) waits for TV and movie scrapers that are at least as good. Open: scope and order of that work (not started, not designed).

## DEC-091: Own TV and movie pipeline: scope of Phase 1 and the open questions answered (owner, 2026-12-05)

Context: [TV-MOVIES-PIPELINE.md](TV-MOVIES-PIPELINE.md). The owner agreed the gap list and answered the three questions.

- Hoster scrapers ported from the Crew and the Loop (gap G2): the owner left it to the agent. Recommendation, taken: **deferred**. Phase 1 and 2 are torrent/magnet only (Torrentio-style and `independent_sites`); hosters are decided once a phone log shows what the torrent family misses. The Crew's source is not in Git, so a port would be from an extracted copy.
- Own torrent streaming without a debrid account: **yes**. With no AllDebrid or TorBox signed in the app shows a notification that a VPN is needed (the existing torrent prompt and gate stay in front of any peer stream). Phase 1 shows the notification only; the peer stream itself (the bundled Elementum engine through `provider_fallback_hooks.direct`) is a Phase 2 piece.
- Phase 1 = logging + one entry point + our own TMDb Helper player file, for **movies** and **cached torrents**. TV, season packs, anime, the "preparing" state for uncached torrents and removal of anything are later phases. Nothing is removed.

## DEC-092: The own-play route lives in the watch plugin, not in the bootstrap add-on (2026-12-05)

The brief named `plugin://service.kodi.ios.bootstrap/?action=play...`. That needs a `xbmc.python.pluginsource` extension in the bootstrap `addon.xml`. On the desktop rig that extension made Kodi send `Addons.ExecuteAddon` for the bootstrap id to the new entry file instead of `default.py` (every `RunScript(service.kodi.ios.bootstrap, ...)` page button uses that add-on's script), so the rig could no longer run anything. The route is therefore `plugin://plugin.video.kodi.ios.watch/?action=own_play&type=movie&...` (already a plugin; one new branch in its `default.py`), handled by the bootstrap's `resources/lib/own_play.py`. `ios.own.json` points at it. `scripts/test_own_pipeline.py` fails if the bootstrap manifest ever gains a pluginsource. Peer streaming with no account: VPN notice first, then the existing gated stream (owner, 2026-12-05).

## DEC-093: Own plays are remembered as player `own`; failure opens the choose-source sheet (2026-12-05)

Continue Watching saves an own play with player `own`; `ios_continue.play_url` and `next_episode.plan` send such an entry back to `plugin://plugin.video.kodi.ios.watch/?action=own_play&...` (Next Episode crosses to the next season using TMDb's season sizes). Every other player value behaves as before. This adds no row to the Download / Stream / Local chooser (that would be UI work and needs the owner's design); "Own sources" is picked in TMDb Helper's own player list. When no source is found or none starts, the person gets a short notice and the existing choose-source sheet (the `ios_choose=1` play link) opens for the title, so the person is never left on a black screen. Japanese shows (TMDb origin country JP) are searched as `anime`, and the count of episodes before the season is passed to the file picker so a pack numbered straight through gives the right file.

## DEC-094: The Loop and the Crew are cut (2026-12-06)

Owner, 2026-12-06: cut both if everything they did has been remade. Dependency check in `docs/DEPENDENCIES.md`. The Loop had nothing left to remake (sports off since DEC-090, Live TV is DEC-082). The Crew's sports are our 16 providers and its movie and TV torrent scrapers are our 22. **Not remade, accepted:** its 17 hoster scrapers (DEC-091).

Done: both add-ons are switched off once at start-up (`retired_addons.py`, marker file), not uninstalled; their start-up hooks, notice hiding, DNS override, source walk, remote-module cache, packages and tests are removed; `HybridProvider` uses own sources only. Kept on purpose: `script.module.jetextractors` (Sports code imports its link model) and the Sports play engine under its old module name `sports_loop_router`. **Tier 2, open:** inert Crew/Loop route and proxy modules (`sports_crew_routes`, `sports_loop_routes`, `sports_loop_proxy_compat`) need a Sports rig pass before deletion. Host tests only; not proven on the phone.

## DEC-095: Stream means our own sources; AllDebrid cache check and an own version sheet (2026-12-06)

Owner, 2026-12-06: do gaps 1 to 3 of `docs/DEPENDENCIES.md`, AllDebrid is the main service, and keep the automatic ranking. Done: (1) the chooser's Stream row plays through `ios.own.json` (Umbrella remains only if that file is missing); (2) `AllDebrid.cached` asks `magnet/instant` in one batch, as Umbrella does, so AllDebrid rows are marked cached or not; (3) the automatic ranking keeps its order and adds the connection limit (`connection_speed.allowed`), files that never opened last and the source-speed memory (read and written), and Choose source + Stream opens a version sheet. No quality setting was added: choosing by hand does that job. **Open:** `magnet/instant` is unverified on a live account (the public docs list no such endpoint); the title's length is a typical one (110 min film, 45 min episode) until the player passes it. Host tests only; not proven on the phone.

## DEC-094 addendum (2026-12-06, owner: "we can uninstall them and no need to have them installed at IPA install time")

The Loop and Crew add-ons are now **removed** once at start-up (`retired_addons.remove_once`: switched off, folder in the add-ons directory and saved data deleted, Kodi asked to rescan), not only switched off, together with their helper add-ons and repository (`repository.loop`, `script.loop.sportshub`, the Crew's helpers). The IPA already carries none of them (removed from `migration/provider-fallback/source-lock.json` in DEC-094; `migration/loop-addons/source-lock.json` is only the list the repo-only backup archives in `migration/addon-preserve/` were made from and installs nothing). `script.module.jetextractors`, Umbrella and Elementum are never touched. Backup archives of the Loop add-ons stay in the repository until the owner says to delete them. Host tests only; not proven on the phone. Build 47601179640 (started before this change) only switches them off.

## DEC-096: One-tap stream quality picker replaces the version list (2026-12-06, owner: "i approve")

Owner approved `docs/design/stream-quality-mockups.html` (v7). After Stream, with **Auto select quality** off (the default), a bottom sheet in the season-card look offers four qualities (4K, 1080p, 720p, SD). One tap plays: the app picks the best source at that quality (the existing ranking: cached first, lighter first when the connection is short), tries the next source at the same quality if one fails, and only drops to another quality when none work (the banner then says so). A quality nothing was found for stays in place, greyed. BEST FIT marks what Best match would play, MAY BUFFER a quality too heavy for the measured connection. No source, site or release name is shown anywhere; the old version-source sheet (`choose_version`, `KodiIOS.OwnPick`) is removed.
- Settings > Customisation > **Streaming** (skin settings `Stream.AutoQuality`, `Stream.NoSeasonKeep` inverted): *Auto select quality* (on = no sheet, Best match plays, banner "Playing in 1080p"); *Keep my quality for a season* (on by default: later episodes of a season match the earlier tap with the banner "Playing in 1080p, like the last episode"; a new season asks again; if that quality is missing Best match plays). Movies are never remembered. The sheet's *Always pick for me* switch flips Auto select.
- The mockup put these rows on a top-level Settings > Streaming page next to Providers; they sit under Customisation for now (the same page mechanism as Video Controls), the move is one row.
- The title's real length is not known, so a film's sub line shows Movie and the year only (no "2 h 50 min") until a runtime is passed in.
- Also: a service that refused the cache check (AllDebrid answered `error:Problem` for `magnet/instant` in the build 1047 log) is not asked again for 6 hours (`own_pipeline.Refusals`, `check-refused.json`); its rows stay `unchecked`, and another service's "not cached" no longer stands for it.
- Evidence: host tests (`test_stream_quality.py`, `test_own_pipeline.py`) and the desktop Kodi rig (`rig_smoke.py stream_quality_sheet stream_quality_busy`). **Not proven on the phone.** No build was started.

## DEC-097: The next episode starts by itself when an episode ends (2026-12-06, owner: "add the next episode feature and auto play")

The Next Episode button already existed (it stays on the own route and crosses seasons, DEC-093). Auto-play is the same work started by Kodi's natural-end signal: `binge.py` keeps the episode seen at `Player.OnAVStart` and, on `Player.OnStop` with `end: true`, calls `next_episode.play_after` (downloaded copy, own route or TMDb Helper, as the button does). A stop by the person, a film, a playlist with items left, the last aired episode, and a repeat within 20 s start nothing. Switch: Settings > Customisation > Streaming > "Auto-play next episode", on by default (`Stream.NoAutoNext` inverted). The own route's quality question follows the season memory (DEC-096), so a season plays on without a sheet. **No countdown card yet** (a new card is UI work and needs a mockup); the person sees the existing "Next Episode S02, E04" notice and the loading circle. Open: a limit on how many episodes play in a row without a touch. Host tests only (`test_binge.py`); not proven on the phone. No build started.

DEC-097 addendum (2026-12-06, owner: "make a 3 episode cap before it asks to continue"): after 3 episodes in a row without a touch (`binge.IN_A_ROW`) auto-play stops and the person is asked "Still watching?"; a start the person made resets the count. Until the owner approves the Up Next and Still watching cards (mockups in `docs/design/up-next-mockups.html`), the ask is the notice "Still watching? Tap Next Episode to keep going". Owner also approved a test IPA of everything else in the meantime; the hand-off from Kodi's end signal to the next play is only proven on the phone.

## DEC-098: Our own sources reopen from the remembered link, like Umbrella did (2026-12-06, owner: "fix the alldebrid cache")

The owner's question (is the AllDebrid cache for resuming episodes, a saved link for a while?) found a gap: the 72 h remembered-link reopen (`fast_stream`, DEC of build 618/620) only worked for titles whose saved player was `umbrella`, and the progress tracker only stored a stream link for them. Own-route plays are saved as `own`, so every Continue ran a full search again. Now: `ios_continue.update` keeps the playing link for `own` too, `fast_stream` accepts `own`, and the watch plugin's `own_play` route tries `fast_stream` first (not when the person chose a source). Same rules as before: link younger than 72 h, a place to resume or a start from the beginning, not finished (92 %), the link still answers; otherwise the normal own pipeline runs, and the continue guard plays the normal way if the link does not open. The AllDebrid `magnet/instant` refusal (ISSUE-639) is a different thing and is handled separately (not asked again for 6 hours). Host tests: `test_fast_stream.py`. Not proven on the phone.

DEC-097 second addendum (2026-12-06, owner: "at the end is the best option", "pops up landscape ... ensure it bodes well with play, pause and the seek bar"): the Up Next card is a landscape corner card shown over the last 5 seconds of an episode (needs the video's length), a slim one-row card above the seek bar while the controls are up, Still watching centred and paused. Mockup `docs/design/up-next-mockups.html` v2, awaiting approval; no card code yet.

## DEC-099: The quality picker is a full-screen picture page, best first (2026-12-06, owner: "thats nice" on mockup C3, "id prefer this")

Supersedes the look of DEC-096 (the behaviour is unchanged: one tap plays a quality, the app picks the best source for it, Cancel stops). After build 1051 on the phone the owner found the bottom sheet heavy and its poster square blank, and asked for a new mock, then for a picture across the top so it fills the screen. Chosen: mockup C3 of `docs/design/stream-quality-sheet-v2-mockups.html`. The title's fanart fills the top and fades into the page with its logo (its name when there is none), a line of rating, year and genres, and the episode line; one big white **Play** button for the quality Best match would play (BEST FIT or MAY BUFFER, size), the other qualities as a short list under OTHER QUALITIES; Cancel and a back arrow. "Always pick for me" left the page (it stays as Auto select quality in Settings > Streaming; the page says so in one line). Speed was considered and dropped. Not proven on the phone: the picture, the fade and the layout were checked in the desktop Kodi rig only.

## DEC-100: Umbrella is deleted from the phone, keys saved first (2026-12-06, owner: "lets get umbrella gone", "we could delete it i dont care to bloat the app")

The own pipeline (DEC-095 onward) now plays everything, and the phone log on build 1051 showed AllDebrid cache checks, quality picking and playback all working without Umbrella. Umbrella is therefore retired for good.

- `retired_addons.remove_once` (marker `retired_addons.removed2`) deletes `plugin.video.umbrella`, its two repositories, its saved data and its TMDb Helper player entries at the next launch. Crew and Loop were already in that list (the log showed "removed 6").
- It runs only after the AllDebrid and TorBox keys are saved in the app's own profile (`service._keys_saved`, which passes `safe=` to `remove_once`). Until then it logs "waiting" and tries again at the next launch. This stops the removal from taking the only copy of the owner's keys with it.
- The `without_umbrella` build switch, the CocoScrapers/Umbrella hooks in `service.py`, the early player install and `umbrella_trace` are removed.
- Not removed: `umbrella_recovery`, `umbrella_picker`, `provider_fallback_hooks`, `umbrella_ready` and `pages.umbrella_ready`. Live code (`remote_media`, `link_warm`, `continue_guard`, `season_sources`, `download.py`, `own_play`) still uses them, so taking them out is a separate refactor with its own tests.
- Not proven on the phone: the removal itself. Check the log for `retired add-ons: removed N (... umbrella ...)` after the next install.

## DEC-101: Up Next and Still watching cards coded; Kick4ss and TorrentDownload start off (2026-12-06, owner: "oh i approve number 2, Do 3 aswell")

The owner approved the v2 mockups (`docs/design/up-next-mockups.html`). `up_next.py`, `pages.up_next_card` / `still_watching_card` (landscape windows `IOSUpNext.xml`, `IOSStillWatching.xml`, marked so the navigation patch leaves them alone) and `binge.Binge.tick` (called once a second by a service thread) draw them:

- Up Next shows over the last 5 seconds of an episode as a corner card, or a slim row above the seek bar while the video controls are up. Play Now starts the next episode at once. Cancel (or Back) means no next episode for this one. A pause or a seek back hides it.
- After 3 episodes in a row the centred Still watching card replaces it at the end. Keep Watching plays the next one and the count starts again; Stop leaves it.
- Not in this change: the "Episodes in a row" setting row (2, 3, 5 or never ask). It stays 3.
- Not proven on the phone, and not seen on the desktop rig: the cards were only checked by host tests (the XML builds, the countdown logic).

Providers: `stream_providers.DEFAULT_OFF` = Kick4ss and TorrentDownload (refused or too slow in the build 1047 log). The owner's own switch on Settings > Providers wins either way. The Providers page already has a per-site Check.

## DEC-102: The quality picker is a compact 2x2 card over the page (2026-12-06, owner: "could we make this the quality picker instead?", mockup `docs/design/quality-picker-v2-mockups.html` boards G, J, K)

Supersedes the full-screen picture page of DEC-099 (behaviour of DEC-096 unchanged: one tap plays a quality, the app picks the best source for it, Cancel stops). A dimmed card pops up over the page: "Tap a quality to play", "Best fit is highlighted", four boxes in fixed places (4K, 1080p / 720p, SD; `stream_quality.arrange` now sorts by quality, the best fit is marked by its green outline and BEST FIT pill, not by its place), a full-width Cancel and the footer "Always pick for me · Settings › Streaming". Nothing found: the box stays, dim, "Not found". After a tap: the box shows a spinner and "Opening…", the sub line says "Opening 1080p…", the others dim, Cancel turns red, the footer goes. **MAY BUFFER is gone** from the picker (owner: "remember this is mock up we dont need a may buffer"); the ranking already keeps a too-heavy quality from leading. The "slow connection" sub lines of the mockup are not used: no measurement says so. `props()` still accepts art and meta and ignores them.
Checked on the desktop Kodi rig (pick, busy, best fit in each of the four boxes, 4K not found), not on the phone.

DEC-102 addendum (2026-12-06, owner: "depending on speed we may not need a loader circle", "a thicker blue circle"): the loader is a thick blue arc on a faint ring and only appears if opening takes longer than 1.5 s (`LOADER_DELAY` in `pages.stream_quality_sheet`); until then the name stays centred, after it the name slides over to make room. Desktop rig only; the 1.5 s timing is not proven on the phone.

**Addendum (2026-12-06, owner: "after I pick streaming it should instantly pop up the quality page"; ISSUE-645):** the card opens before the search, greyed, with "Finding sources…" and "Searching…" in the four boxes, and fills in place; the Up Next card shows the show's picture. No new look beyond the approved boards; the Searching state reuses the greyed box style.

## DEC-103: Own downloads replace Elementum's downloading; Umbrella, The Crew and The Loop are removed (2026-12-06)

- **Owner's request:** a download system of our own for Google Drive so the app no longer needs Elementum to download; "eventually remove Elementum"; Umbrella, The Crew and The Loop gone so the app stays fast.
- **Decision:** this supersedes DEC-017, DEC-018 and DEC-021 (Elementum primary, phone-local engine). Downloads now go through the app's own path: own search, AllDebrid or TorBox chosen by the Accounts pill switches, then Drive.
- **Elementum stays until the owner has tested the new path.** The Elementum add-on, its screens and Burst are removed only after the owner has tested the new download path on the phone.
- **The peer engine is kept.** Elementum's engine stays for peer-to-peer streaming, and peer downloads will be built on it later. Until then, with both pills off, streams use peers and downloads need a service. Replacing or trimming the engine's wrapper is a separate later decision.
- **Umbrella:** dropped from the IPA build, proven by a host test and the desktop rig. The Crew and The Loop outside Sports go next. Their Sports route modules wait until `claude/gifted-tesla-2t10ow` is merged.
- **Evidence and plan:** `docs/REMOVAL-AUDIT.md`, `docs/OWN-DOWNLOADS-PLAN.md`, `docs/TORBOX-AUDIT.md`, `docs/PHONE-TEST-OWN-DOWNLOADS.md`. Not proven on the phone.

## DEC-105: Live page redesign: text tabs, Local, Sports, a channel chooser (owner, 2026-12-08)

- **Owner:** approved `docs/design/live-page-redesign-mockups.html` ("i approve the mockups") and chose the **text tabs with the white line under them** ("i like the tabs with the white line"), not pills and not the tile variant.
- **What it is:** the Live page has tabs For you · Local · Sports · News · More; a two-across card grid (no sideways rows, no half-visible cards); Continue watching, Your channels, Local news, Sports on now and a block per category on For you; a progress bar only when the guide knows the show;
  and **Edit**, a channel chooser: search over every channel, Quick picks (ABC, CBS, NBC, Fox, PBS, The CW; CNN, Fox News and the other news networks; Discovery, Animal Planet and the other documentary channels; the sports networks; Kids; movie channels), a switch per category, "hide channels that don't work", and an A–Z list with a tick on each channel.
- **Reverses DEC-082 on one point:** sports channels in the playlist show again on the Live tab (a Sports tab). Library › Sports › "Live channels" stays.
- **Local news** uses one setting, "Your area", typed on the phone, and matches whole words in channel names and groups. Playlists carry no location, so this is a guess: how often it is right is not measured.
- **Which channels show:** until the person chooses on Edit, a playlist of 250 channels or fewer shows everything; a bigger one shows the main channels, the local ones and the favourites. A choice is saved and kept.
- **Duplicates** (the same channel in several qualities) merge into the best source ("best of N sources"). Falling back to the other sources when one does not open is **not built**.
- **Channel pictures:** the guide's picture of what is on, else the logo centred on a neutral tile, else initials: never a flat coloured box. A frame grabbed from the live stream is **not built**; it needs a spike (can a still be made from a live HLS stream on the phone without playing it?).
- **Not decided / not proven:** the native glass bar still has five tabs (Live is reached from Library there, DEC-082); the tile variant was dropped; everything above was rendered only in the desktop Kodi rig, not on an iPhone.

## DEC-104: Built-in free Live TV providers, station pages and stream health (owner request, 2026-12-09)

- **What:** `live_providers.py` is the catalog. On by default, read in parallel, merged with the person's own playlists (theirs rank first): Pluto TV, Plex Live TV, Samsung TV Plus, Roku Channel, Tubi (BuddyChewChew/app-m3u-generator playlists, guide from i.mjh.nz) and Xumo, ABC News, CBS News, PBS, local stations, Stirr (iptv-org per-service lists, Unlicense). Plus **station websites** for Spokane (KREM, KXLY, KHQ): the page is read for its live address (kept 6 h, last good address, then a verified seed). They fill the existing Local tab for area "Spokane"; there is no new tab and no UI change.
- **Health:** `live_health.py` records each address's play result; `merge` puts the healthy source first and keeps the rest as fallbacks; `watch()` tries them, and refreshes a rotated station address once before giving up. A dead address is retried after a day.
- **Not used, and why:** iptv-org's general `us.m3u` (pay-TV re-streams: CNN, ESPN, HBO ... without permission); Local Now (shut down); Sling Freestream (DRM); LG Channels (no public list; needs a server); Zeam (no source); TV-Everywhere (cable login); KAYU (no stream), KSPS (partner player), SWX (single games). Nothing circumvents login, DRM or region limits; geo-blocked entries are dropped.
- **Honest labelling:** ABC, CBS, NBC, Fox, CNN, ESPN, Discovery, HBO ... as their own channels are not freely available outside their apps, so those Quick Picks stay empty. What is free appears under its own name (ABC News Live, CBS News 24/7, NBC News Now, BBC News, NFL Channel, CBS Sports HQ, PBS Kids) and is grouped in the same Quick Pick as an alternative, never renamed. The KREM/KXLY/KHQ streams are local news streams, not the full network broadcast.
- **Dependency risk:** the BuddyChewChew lists resolve through the third-party redirector jmp2.uk (fresh URL on each play). If it goes away, those five providers stop until another source is found.
- **Evidence:** streams were decoded (picture and sound) with ffmpeg from the cloud container only (`scripts/verify_stream.py`). That is not proof on the iPhone.

## DEC-106: Peer downloads when signed out are built (2026-12-09)

Supersedes the "later" in DEC-103: with no debrid service signed in, Download starts a peer download through the engine (`peer_download.wanted()`), shown in Library status. Signed-in behaviour is unchanged. Season downloads signed out still use the old route.

## DEC-WIN-001: Separate landscape Home adapter (2026-12-09)

Owner asked to apply the current app UI to Windows, preserving iOS sources. Start
with an independently generated Windows Home on the existing Fuse skin/backend.
Reuse the approved palette, Inter fonts, glyphs, capsule/image/texture helpers and
shared tab/content contracts. Desktop uses a fixed top navigation capsule and a
scrolling landscape hero/rows canvas; it does not stretch the phone layout. Stage
only into an outside-checkout skin copy. Explicit metadata fixtures are for rig
review only. No remaining page adaptation, native Windows visual acceptance,
merge or release is implied. See docs/WINDOWS-HOME-UI.md.

## DEC-WIN-002: Raw os.replace in shared code moves to file_lock.replace as each file is reached (2026-12-10)

Windows refuses `os.replace` onto a file a reader has open (ISSUE-WIN-1). 76 raw calls remain in 60 shared files. Options: (a) route each through `file_lock.replace`; (b) one Windows-only wrapper installed at start-up by `service.kodi.windows.bootstrap`. Chosen: (a). Kodi runs every plugin invocation and service in its own Python interpreter with its own `os` module, so a patch installed in the service process does not reach page scripts, which are the readers. (a) behaves the same on POSIX (one `os.replace` call), so iOS is unchanged when a file is converted. This is reasoning about Kodi's embedded Python, not yet observed on native Windows. Enforcement: `scripts/windows_replace_baseline.json` and `RawReplaceRatchet` fail if a raw call is added or a converted file is not lowered in the baseline; `RealReader` holds a real open handle during `replace` (meaningful on the Windows runner). Files are converted when their Windows page or worker is exercised, starting with the ones in item 3 and 4 flows. No iOS behaviour is claimed changed.

## DEC-WIN-003: Windows platform capabilities (2026-12-10)

Supported behaviour and explicit limitations, kept in one table (`migration/windows/service.kodi.windows.bootstrap/capabilities.py`, written to the profile as `capabilities.json` at start). Details and evidence: docs/WINDOWS-PORT-AUDIT.md "Capability decisions".

- **Preparation / conversion: unsupported in this version.** The iOS converter is a native C API (`kodi_airplay_prepare` and about 15 more calls with progress, resume, HDR, upscale). A Windows equivalent means choosing an ffmpeg build, verifying its checksum and licence, and re-creating that behaviour. That is a separate piece of work needing the owner's licence and size decision; no converter is bundled and the Windows service runs no preparation worker. Not a claim that unprepared files play or upload correctly on Windows.
- **AirPlay: unsupported, no built-in replacement.** Kodi for Windows has no AirPlay sender. Screen mirroring through Windows (Win+K, Miracast) works outside the app and is untested.
- **Notifications with the app closed: unsupported.** In-app notices only. A scheduled-toast component is out of scope for version 1.
- **Foreground state: supported by adapter.** The shared `app_state` reads UIKit and answers "background" without it, which would stop the episode-watch worker's passes on Windows. `migration/windows/app_state.py` replaces it in the Windows package only. iOS source unchanged.
- **Browser sign-in: supported** (`os.startfile`, http/https only). **Free space: supported** (OS disk usage). **Paths: limited**: spaces, non-ASCII, UNC-style prefixes and case-insensitive names are tested in the Python adapters; paths over 260 characters are not supported until long-path mode is verified on a real PC.

## DEC-WIN-004: Owner decisions of 2026-12-10 (answers to four open questions)

- **Bundle ffmpeg: yes.** The Windows package may ship an ffmpeg build so preparation/conversion can be supported. This reverses the "unsupported" part of DEC-WIN-003 only once the build is chosen: its source, licence (LGPL build, no GPL/nonfree components) and checksum must be recorded here and the converter must pass its own tests before the capability changes from `unsupported`. Until then DEC-WIN-003 stands.
- **Notifications while Kodi is closed: yes.** Wanted. Needs a small background component (scheduled toast) that is separate from Kodi; design and installer impact to be written up before building. Capability stays `unsupported` until it exists and is tested.
- **Strip the red-italic formatting on unreleased titles: no.** Leave the shared title styling as it is.
- **Merge and release stay with the owner**, separately, as before. Nothing here authorises either.

## DEC-WIN-005: Playing on TV page, round 2 approved (2026-12-13)

- **Owner approved** `docs/design/windows-airplay-now-v2-mockups.html`, boards A to F (relayed by the advisor session). It replaces board 5 of `windows-airplay-mockups.html` for the Now page only; the card (search, choose, PIN, connect, errors) stays as approved.
- The bar can be dragged and clicked (Kodi's own slider control over a track and a progress fill); time played on the left, "-time left" on the right, both from the TV's position. With no length yet the bar slides and dragging is off (board F).
- One round pause button drawn from a real circle texture (`pill_128.png` at its own size), plain "10" arrows with a soft round highlight only on focus.
- Watch on this PC and Stop show their busy face ("Moving to this PC" / "Stopping" with a sliding mini bar) at once, before any call to the TV; Stop closes when the TV confirms or after 3 s; Watch on this PC resumes the PC player at the TV's position while the TV is told to stop in parallel.
- Keys: Space pause or play, Left and Right 10 s (on the round button; on the bar the slider steps 10 s itself), Esc stops and goes back. The hint line shows them.
- Implementation: `migration/windows/ui/playontv.py`, `playontv_ui.py`, helper `seek` command. Issue: WIN-142. Not proven on the PC.

## DEC-WIN-006: Windows sports opening card approved (2026-12-14)

- **Owner approved** `docs/design/windows-sports-opening-mockups.html`, boards A to D (relayed by the advisor session): the phone's portrait opening card is replaced on Windows by one centred card 1040 wide on 1920 x 1080, everything inside it, the game page dimmed behind with no team glow; LIVE with its dot; long team names wrap to two lines; "Source 2 of 4" only after a source failed; when every source failed, Look again and Back to the game, both back to the game page.
- **Owner rule: team logos only, never a circle or a box round them**; a missing logo shows the team's short code as plain text.
- Implementation: `migration/windows/ui/sportsopening.py` (registered in `scripts/windows_apply_ui.py` after the wide pages). The phone card is unchanged. Issue: WIN-145. Not proven on the PC.

## DEC-HOST-001: Hosted file sources before the peer offer, first site 4KHDHub (owner, 2026-12-24)

- **Owner asked:** press a film with no debrid service signed in, and the app scans free file sites **before** offering P2P. P2P keeps its own upgrades; this is a standalone feature. No accounts, "seamless". If nothing is found, the usual P2P or debrid offer follows unchanged.
- **Built (first cut, branch `feature/hosted-sources`, cut from `windows-235`, not merged):** `migration/bundled-bootstrap/resources/lib/hosted_sources.py` (search, title match, row walk, gate decode, button page, 1-byte Range check, rest after a challenge page) and a small hook in `own_play.py` (`start_hosted`, `hosted_play`): the scan starts beside the torrent search only when no streaming service is signed in, and a verified file replaces a no-service / no-sources result with a normal play result. Tests: `scripts/test_hosted_sources.py`.
- **Automatic, no setting (owner, 2026-12-25):** it runs by itself when no streaming service is signed in, before the P2P offer. No Settings switch; the Settings switch added earlier (commit 3411648b) was removed. The P2P switch comes with the P2P update, off by default. For testing only it can be turned off with `KODIIOS_HOSTED=0` (or `off` / `false` / `no`) or a file `hosted_sources.off` in the Kodi profile folder.
- **Rules kept:** no account, no token, no cookie; a Cloudflare challenge page is **not** worked around (the site rests 15 minutes, nothing is solved); only public https addresses are contacted; no address or token in any log line; no torrent traffic and the Elementum engine is never started by this path; a hosted file that fails to play is **not** turned into a P2P start by itself.
- **Not used:** 2Peckle, FebBox and PenguPlay (they need a login or a shared token).
- **Evidence (host and desktop-PC network only, 2026-12-24):** the 4KHDHub chain answered without a challenge page; 10 of 10 test titles (5 films, 5 first episodes) gave a file that answers a 1-byte Range request with 206 in 2 to 10 s, on `workers.dev` and `cloudflarestorage.com` hosts. **Not proven:** real playback or seeking, link lifetime or IP binding, a phone's network, titles outside this list. The owner's iPhone evidence is still needed before any phone claim.
- **Rights:** the site lists release-group copies with no licence. Same posture as the other providers (`SOURCE-PROVIDER-RIGHTS-REVIEW.md`): the app reads public pages only; the legal call is the owner's. Page shapes and the gate's hiding scheme were read from Sootio (Apache-2.0) and checked live; no code is copied.
## DEC-107: Both Version 1 apps live on `main` (owner, 2026-12-22)

- Owner: "can u do that so main is on version 1?" `main` now carries iPhone Version 1 (`claude/airplay-sports-1219` @ 04196b34, build-1373) and Windows Version 1 (`feature/windows-feel` @ 5dd65265, windows-201).
- This replaces the 2026-12-09 rule "Further Windows work must not edit iOS sources". Windows behaviour in the shared add-on stays behind `os.name == 'nt'`; a shared fix that is not gated changes the phone too and needs a phone test before a release.
- New feature branches start from `main`. Release tags keep the `windows-N` and `build-N` format for the in-app updaters.
- Hand-merged: `default.py` (both page lists), `own_play.py` (iPhone's failed-AirPlay quality rule), `sports_sources_prefetch.py` (iPhone's first-look rule inside the Windows lock and priority), `check_project.py` (both allowlists), two test files (Windows tests for the stored-quality race and direct-only route), `windows-release.yml` (main's copy, which made windows-201). ROADMAP and ISSUES keep main's Version 1 text; the Windows roadmap is kept in `docs/archive/ROADMAP-HISTORY-WINDOWS.md` and its issues in `docs/archive/ISSUES-HISTORY-WINDOWS.md`. PROGRESS keeps both sides.

## DEC-AND-001: Android uses the iPhone portrait pages; the base is Version 1.1 (owner, 2026-12-23)

- **Owner:** "Use the existing iOS pages (portrait) on Android. Do not remake pages." and "Base it on Version 1.1: release windows-223, commit 0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b (branch feature/v1.1-debrid-ui)."
- **What it means:** the Android app shows the same generated portrait skin (`portrait.py`, `pages.py`) as the iPhone. There are no Android page designs, mockups or a second skin. Where the iPhone uses something Apple-only, Android uses the Kodi-drawn version that the pages already have: the skin's own floating tab bar instead of the native glass bar, and Kodi's own dialogs instead of native notifications.
- **Platform boundary:** Android gets its own start-up adapter, as Windows has (`migration/windows`, Windows owner direction of 2026-12-09). Android-only code lives in `migration/android` and `scripts/android_*.py`. A shared change that Android needs (for example a skin condition that today reads only `System.Platform.IOS`) is a separate, reviewed change, checked on the iPhone before it ships.
- **Base:** `migration/android/foundation.json` pins the 1.1 commit and the official Kodi 21.3 APKs. Version 1.1 is not merged into `main`; the rig checks out the pinned commit by itself.
- **Not decided:** the package name and signing key of a real Android app, whether landscape video needs native Kodi changes, and how P2P runs on Android. See [ANDROID-ROADMAP.md](ANDROID-ROADMAP.md).

## DEC-AND-002: Android gets debrid, Live TV and Sports first; P2P is separate, later development (owner, 2026-12-23)

- **Owner:** "p2p can be a different development and it can be in development id rather have normal debrid and live tv and sports working first before p2p".
- **What it means:** P2P is not part of the first Android milestone (ANDROID-ROADMAP A4) and does not block a test APK. Until it is built, the Android app labels P2P "in development" and does not start peer streams or downloads, including the signed-out fallback of DEC-106.

## DEC-AND-003: No on-screen back arrows on Android (owner, 2026-12-23)

**Superseded by DEC-AND-010 (2026-12-24).**

- **Owner:** "back buttons can be removed on the pages and stuff like that due to android having a back button".
- **What it means:** the iPhone pages stay as they are (DEC-AND-001), minus the back arrow at the top left, because Android's own Back does that job. The iPhone and Windows apps keep theirs.
- **Order:** an arrow goes only after Android's Back is shown to do the same thing on that page. Until then the arrow stays, so nobody is stuck.
- **"Stuff like that":** other controls that only go back (for example the X on a Library item) are listed with screenshots for the owner once the pages run on the Android rig. Buttons that do something, such as Cancel on a download or while a stream opens, stay.

## DEC-AND-004: Android runs our own build of Kodi 21.3 with the iPhone's touch scrolling (owner, 2026-12-24)

- **Asked:** "Want me to start building our own Android Kodi with the iPhone scrolling code?" **Owner:** "yes".
- **Why:** rig run 51478295096 showed that official Android Kodi does not scroll Home or Live when a drag starts on a poster or channel, and cannot reach the top of the show page. The pages stay as they are (DEC-AND-001).
- **What it means:** `migration/android/kodi` builds only Kodi's core library from the same pinned source as the iPhone, with the iPhone's own patch less its Apple-only files. Everything else stays the official APK. The iPhone's patch, pages and build are not changed.
- **It also brings** the patch's other shared changes: Kodi's pop-ups go to the app's bell, the seek bar follows the finger, faster opening of network video, saturation in the Picture menu.
- **Limits:** test builds only, as Actions artifacts. Nothing is released (AGENTS.md).

## DEC-AND-005: On Android every video plays sideways, and the pages draw no back arrow (owner, 2026-12-24)

- **Owner:** "we also need to ensure all videos play horizontally:)) and back buttons can be removed from ui pages since there already is one on and".
- **Video:** the screen turns when a video starts and turns back when it ends, on its own, as on the iPhone. Our own Kodi library asks Android for it (`migration/android/kodi/patch_source.py`); the official one cannot. Either side of the phone may be up.
- **Arrows (superseded by DEC-AND-010):** gone from every page (this carries out DEC-AND-003). Read in the 1.1 source: every page answers the Back key with what its arrow does. The Android rig presses Back on 10 main pages and 21 behind them.
- **The player keeps its arrow** for now: it is a player control, not a page's.
- **Back during a video** stops it, as the player's arrow does. Before, it left the picture and the video played on behind Home (rig run 51481708471).

## DEC-AND-006: On Android, pages move up into the place the back arrow left (owner, 2026-12-24)

**Superseded by DEC-AND-010 (2026-12-24).**

- **Asked:** some pages have an empty strip at the top where the arrow was: move them up, or leave them? **Owner:** "uh jusy fill it yes move pages up:)".
- **Moved:** the 21 pages where only the arrow stood in that row (list and distances: `UP` in `migration/android/bootstrap/android_top.py`). The large title goes to the arrow's height, the same as the Library tab's title; the rest follows by the same amount. Nothing else on the pages changes.
- **Not moved:** pages with a button or a title in that row (Live, Sports, Accounts, Notifications...), as said to the owner. Favourites has its Edit button there once it holds something, so only the empty page moves.
- **The name beside the arrow** (where it led, on the settings categories and the Favourites manager) goes with the arrow.
- iPhone and Windows are unchanged. If a page is rebuilt differently, the Android build stops and names it.

## DEC-AND-007: The black strip at the top stays on Android, as on the iPhone (owner, 2026-12-24)

- **Asked:** the pages start below the camera and leave a black strip. A, artwork up to the edge; or B, Android's clock and battery in the strip, "like the iPhone". **Owner:** first "B just ensure it fits properly", then, with a screenshot of the iPhone: "wait iphone has black strip so keep black strip ig lol it doesnt show battery and clock".
- **The option was described wrongly:** the iPhone app hides the clock and battery; its strip is plain black. Nothing was built.

## DEC-AND-008: Play on TV on Android instead of AirPlay (owner, 2026-12-24)

- **Owner, first:** "we will need to do airplay for for android:) should be easier with how open source andriod is". After hearing what each reaches: "yeah lets do that! Andiod users wont use apple tv lol or they would use ios version so yeah lets do play on tv instead so basically airplay haha".
- **Decision:** the shared Play on TV (Roku, Chromecast / Google TV, DLNA smart TVs) is part of beta 1. AirPlay is dropped from the plan for now; it can come back if people with an Apple TV ask. Apple TV is not supported until then.
- Debrid, Live TV and sports still come first (DEC-AND-002).

## DEC-AND-009: Android test builds are private (owner, 2026-12-24)

- **Owner:** offered a temporary download on the public repository: "No, Id want it to be a private build would that be doable for a beta?" Offered a private repository for the builds: "Yeah sure thats a great idea".
- **Decision:** test apps are made in and downloaded from the private repository `onlykappa/kodi-reimagined-builds`, never as an artifact or release of the public one. The code stays here. The signing key is a secret of the private repository, never in Git.
- Making an app still needs the owner's go-ahead (AGENTS.md).

## DEC-AND-010: The pages' back arrows return on Android (owner, 2026-12-24)

- **Owner, after using Test build 5 on a phone:** "we do need back buttons back it seems as thr on screen one doesnt stay up all the time so bring those back".
- **Why:** while the app fills the screen, Android's own Back button is hidden until it is swiped in.
- **What it means:** every page draws the arrow it has on the iPhone, in the same place, and the pages stand where the iPhone's do. This replaces DEC-AND-003, the arrows part of DEC-AND-005, and DEC-AND-006. Android's own Back keeps working beside the arrows.
- **Kept from before:** the settings pages open on their arrow, so their title is not scrolled off (`AT_TOP` in `android_top.py`).

## DEC-AND-011: Two fingers fill the screen with a video on Android (owner, 2026-12-24)

- **Asked (AND-14):** A, pinch like YouTube: spread two fingers to fill the screen, pinch to go back, the app remembers it, no new button; or B, every video fills the screen by itself, which cuts about a sixth off a normal video. Shown with a labelled emulator picture of both states. **Owner:** "A!".
- **What it means:** spreading two fingers over a playing video uses Kodi's own zoom (no stretching; what does not fit is cut off), pinching shows the whole video again. It works with the controls on the screen too. The last choice counts for every video and live channel, also after the app was closed. A new install starts with the whole video.
- **Exception to the UI policy (4.5, every gesture has an on-screen alternative):** there is none for this one, because the chosen option has no new button. Nothing is lost without it: the whole video always shows.
- **Stays black:** the strip on the camera's side (DEC-AND-007).
- Android only. In Kodi itself: `InputManager.cpp` and `ApplicationPlayerCallback.cpp` in `migration/android/kodi/patch_source.py`.

## DEC-AND-012: Android 1.5 takes the shared app from its own branch (owner, 2026-12-28)

Android joins the iPhone 1.5 line and no longer copies a pinned Version 1.1 app (supersedes the base part of DEC-AND-001).
Android changes still go into a copy only, by `scripts/android_payload.py`. The pinned Android Kodi library still holds the
1.1 engine patch until it is built again, which needs the owner's yes.

## DEC-AND-013: No P2P on the phones, so Android has no P2P code of its own (owner, 2026-12-27)

- **Owner:** "P2P will stay out of mobile but hosted files MUST make it in."
- The shared 1.5 code shuts P2P on everything that is not Windows, Android included. The Android swaps that asked for a sign-in
  instead of P2P are gone (supersedes DEC-AND-002): they would also have stopped hosted files for somebody who is not signed in.
- `scripts/test_android_copy.py` runs the Android copy as a phone with every way to the network trapped.

## DEC-AND-014: Android installs its own update (owner, 2026-12-28)

- Board v1.5/mobile-09, screens A to D, approved by the owner. Only an `.apk` of a release is offered; it goes to Download/Kodi Updates and must match its sha256.
- The official app cannot install a file, so our library has the built-in `ReimaginedInstall` (`android_install.py`, Android's PackageInstaller from C++)
  and the app one more permission, REQUEST_INSTALL_PACKAGES. It takes only this app's own package from Download/Kodi Updates, after the person's press.
- Without UPDATE_PACKAGES_WITHOUT_USER_ACTION (not added) Android asks each time, so screen D follows C.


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
