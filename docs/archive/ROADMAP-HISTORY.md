# Kodi Reimagined roadmap: history

*Moved out of [ROADMAP.md](../../ROADMAP.md) on 2026-12-21, when Version 1 shipped. Kept unchanged for the record: the old phase plan, rules and dated checkpoints. The "Where we are" table that stood above it (2026-12-18, beta and test builds) is in git history.*

## History (kept for the record)


Live, Accounts and tabs (2026-12-04, branch claude/torbox-debrid, DEC-082): Live page, sports "Live channels", TMDb details, Add a playlist sheet, Tabs switches, six-tab skin bar, TorBox as second debrid with backup retry and Drive downloads are built and rig-checked; the native six-tab bar is built (kodi-glassbar-r10, kodi-ios-portrait-r37) in IPA build 1009 and not yet tried on a phone; Real-Debrid is not built. Nothing is proven on an iPhone. See [progress](../PROGRESS.md) and [source evidence](../SPORTS-SOURCE-EVIDENCE.md). No IPA, release or merge without owner approval.

Reimagined testing candidate (2026-12-02, PR #78): owner deferred the internal skin-ID rename; reuse the supported Fuse ID and pinned r36 executable, keep packaged defaults/dependencies and Umbrella-independent source routing. Native recompilation is no longer a candidate requirement. Owner explicitly dropped the new checklist; retain existing approved sign-in pages and setup reminders. One testing IPA authorized; no main merge. See docs/REIMAGINED-STARTUP-PROGRESS.md and ISSUE-575/576.

Library duplicate-row repair (2026-12-01): ISSUE-573 reproduces an extra preparation worker selected twice by Library status. Worker partition fixed and 124 focused checks pass; PR review and device acceptance pending. No IPA, release or merge.

Drive folder diagnostics (2026-12-01): PR #74 expanded to movie/TV selected-root correlation and scan reconciliation after owner confirmed 105 episodes. See docs/DRIVE-FOLDER-DIAGNOSTICS.md. New logger phone acceptance pending; no new IPA or merge.

AllDebrid extras (2026-12-01): verified one-shot failed-magnet recovery and cached supported-host checks implemented on feature/alldebrid-recovery-hosts; review and live/phone acceptance pending. See docs/ALLDEBRID-EXTRAS.md. PR #62 plan corrected; remote deletion, assumed instant-cache API and streaming quality picker deferred with explicit reasons. No IPA, release or merge.

Direct Google authentication cleanup (2026-12-01): code and host checks complete; see reports/direct-google-validation.json, DEC-077 and ISSUE-569. PR gate pending clarification of an unrelated preserved binary provider match in the requested broad grep. No build, release or merge.

Source resilience planning (2026-11-23): [16-step bundled backup source roadmap](../SOURCE-RESILIENCE-ROADMAP.md). Steps 1–2 available-source inventory and controlled rig baseline complete (2/16 roadmap steps); phone parity/production-engine gaps explicit. Owner can authorize each numbered step. No build, release or merge.

AirPlay TV handoff step1 complete (2026-11-20): [native reproduction](AIRPLAY-TV-HANDOFF-REPRO.md) passes19 observation checks and rejects current behavior in exactly four desired-contract assertions. Step2 (source, 2026-11-20): the master handler now prepares the receiver's converted init and resume window through the converted plan's grid instead of segment0, and the contract is a normal passing gate; native run result pending (see docs/archive/AIRPLAY-TV-HANDOFF-REPRO.md). Native host evidence does not prove receiver playback. No new IPA/merge is authorized by the step1 request.

Current AirPlay follow-up (2026-11-19): PR49 merged with owner approval. Build600 still fails owner seeking tests. [Build600 roadmap](../AIRPLAY-BUILD600-ROADMAP.md) separates slow MKV delivery from repeated empty MP4 audio at a successful video target. Prioritize audio-reader/seek reproduction, then latency; phone acceptance remains open. No new release authorized.

Current phone checkpoint (2026-11-18): build575 shows ESPN cards but no Sports source choices in owner testing; manual Crew eventually plays. Documentation-only next task: [Sports source discovery, game-button and fallback roadmap](../SPORTS-PHONE-SOURCE-ROADMAP.md), branch `codex/sports-phone-source-roadmap`, stacked on PR #43. No new implementation/build/merge authorized by this roadmap request.

Sports testing-build follow-up (2026-11-17): ambiguous native startup stops/timeouts cancel rather than launch another source; definite errors can advance. Timing diagnostics added. Slow-opening Kodi 21.2 fixture did not open another source but took about 21 seconds to unwind; phone behavior and live acceptance remain pending. Owner authorized one testing IPA. Preserve prior releases. See docs/archive/SPORTS-HANDOFF.md.

Current Sports follow-up (2026-11-17): ESPN supplies live and upcoming games; Crew discovery is limited to ESPN-live games and their leagues, with fresh snapshot reuse. Owner reports Crew works, but the latest phone logs show menu navigation and repeated scans, not live video; iPhone acceptance and stop-during-opening behavior remain pending. See docs/archive/SPORTS-HANDOFF.md. No IPA/merge.


Current Sports candidate (2026-11-17): ESPN American schedule + Crew native sources, existing UI. Controlled card-to-Crew-player rig test passes; real live broadcast matching/phone acceptance and host Python3.14 cleanup failure remain pending. See docs/archive/SPORTS-HANDOFF.md and reports/sports-crew-validation.json. No new IPA/merge.

Sports follow-up (2026-11-16): build 563 stream-candidate handoff and repeated snapshot merging repaired in the sports draft; 189 sports tests and synthetic desktop Kodi rig pass. Live-provider and phone acceptance pending; see [progress](../SPORTS-PLAYBACK-PROGRESS.md).

Current repair: sports playback/import/refresh fixes host-validated; PR #44 merged with owner approval. AirPlay r65 and combined testing IPA build 561 are published and artifact-verified; phone acceptance pending. See [sports progress](../SPORTS-PLAYBACK-PROGRESS.md).
Maintenance checkpoint (2026-11-16): downloaded Drive startup and audio-only AirPlay source
repairs ready for draft review. 265 Python tests, 375 native host checks, independent sparse
conversion regression and desktop Kodi 21.2 proxy flows pass. Native pins unchanged; actual
iPhone/TV, 21.3 portrait rig and future approved native integration remain pending. See
[progress](../DRIVE-STARTUP-AIRPLAY-PROGRESS.md). No IPA, release, publication or merge.


Maintenance checkpoint: PR #32 source-provider fallback is ready for draft review; host and desktop Kodi fixture validation recorded in reports/provider-fallback-validation.json. No IPA or merge.

Current maintenance checkpoint (2026-11-14): ISSUE-303 repairs build-473 Umbrella cache admission and cancellation; testing IPA approved, phone result pending. See [progress](../UMBRELLA-473-PROGRESS.md). Historical phase counts below are unchanged.

Sports checkpoint (2026-11-15): Upcoming boards 10–11, the game's page (12–13), and Upcoming's empty/error states
(14–15) are implemented on `codex/sports-upcoming-leagues` and checked in the desktop Kodi rig. iPhone evidence and
real-provider/playback wiring remain pending. See [progress](../PROGRESS.md). Next: owner review;
See Leagues opens the implemented Leagues list (boards 16–17 and 20), also checked in desktop Kodi. Individual
league pages (18–19) remain separately owned; their routes are logged until installed and registered.

Status: BLOCKED. Current phase: Phase 4 — diagnostic launch owner-confirmed; fully bundled IPA approved; Touch-r1 startup failure recorded; Touch-r2 device evidence pending. Phase 3 approved; Phase 5 unauthorized.
Progress: 25/39 task IDs COMPLETE (64.10%); 14 awaiting implementation.

## Rules and session protocol

Only task IDs count toward progress; numbered subtasks do not. States: NOT STARTED, IN PROGRESS, BLOCKED, READY FOR REVIEW, COMPLETE. A checked task requires deliverable, passing validation, recorded evidence, updated docs and no unmet acceptance blocker. Device tasks require actual iPhone evidence. Never erase failures.
Owner approved Phases 1, 2 and 3 following their review gates and now authorizes Phase 4 only. Mandatory phase review gates remain in force. All subsequent phases require separate explicit owner authorization. Then use Inspect → Plan → Implement → Test → Diagnose → Fix → Retest → Document → Commit → Update Roadmap. Log failures in docs/ISSUES.md with root cause, smallest fix, retest and regression protection. Mark unresolved tasks BLOCKED.
Resume: read ROADMAP.md, docs/PROGRESS.md, docs/ISSUES.md and docs/DECISIONS.md; inspect branch/worktree, latest commits and PR #1; verify prerequisites and select the next unfinished unblocked task. At session end update tasks, evidence, blockers, next action, commit and push permitted files, and summarize. Do not infer completion from chat.
Only feature/ios-migration; preserve history and baseline; never merge/release without explicit approval. Source installation and SSD are read-only; all experiments use isolated project/target staging. Private backup archives, keys, tokens and media stay outside GitHub.

## Phase 1 — Security, Backup & Baseline Validation

Exit criteria: All baseline checks pass; recovery procedures are tested/documented and sensitive data protected.
Phase status: COMPLETE — owner reviewed and approved. All task acceptance criteria and dependency gates must pass before exit.

- [x] P1-001 — Review historical backup evidence
  - Status: COMPLETE. Dependencies: owner roadmap approval (historical evidence review exempt).
  - 1. Deliverable and acceptance: Review full and account-state verification reports and record scope and restore-test limitations.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/backup-verification.json; reports/account-state-verification.json.
- [x] P1-002 — Verify current backup integrity and missing data
  - Status: COMPLETE. Dependencies: P1-001.
  - 1. Deliverable and acceptance: Recheck both archives and coverage read-only; identify external media, runtime, keychain and missing configuration boundaries.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase1-validation.json (P1-002).
- [x] P1-003 — Audit publication and credentials
  - Status: COMPLETE. Dependencies: P1-002.
  - 1. Deliverable and acceptance: Scan all published files and reachable Git history, check private archives remain outside Git and record scanner limitations.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase1-validation.json (P1-003).
- [x] P1-004 — Verify source immutability
  - Status: COMPLETE. Dependencies: P1-003.
  - 1. Deliverable and acceptance: Compare original source file hashes and metadata with private manifest; never modify source or SSD media.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase1-validation.json (P1-004).
- [x] P1-005 — Validate baseline and regression checks
  - Status: COMPLETE. Dependencies: P1-004.
  - 1. Deliverable and acceptance: Verify snapshot hashes, references and negative security cases with recorded command results.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase1-validation.json (P1-005).
- [x] P1-006 — Rehearse recovery and rollback
  - Status: COMPLETE. Dependencies: P1-005.
  - 1. Deliverable and acceptance: Document and test extraction into isolated storage, verify restored contents and metadata; never restore over the working Deck.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase1-validation.json (P1-006).

## Phase 2 — Kodi Configuration & iOS Compatibility

Exit criteria: Target configuration passes static checks; all unresolved limitations documented; runtime remains unverified until device testing.
Phase status: COMPLETE — owner accepted static deliverables; runtime compatibility remains unverified. All task acceptance criteria and dependency gates must pass before exit.

- [x] P2-001 — Review existing inventory evidence
  - Status: COMPLETE. Dependencies: historical evidence review only; subsequent implementation depends on P1-006.
  - 1. Deliverable and acceptance: Review all 79 user and 161 bundled manifest records and carry forward incomplete manifests without claiming compatibility.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: inventory/addons.json; docs/compatibility.md.
- [x] P2-002 — Establish target constraints early
  - Status: COMPLETE. Dependencies: P2-001.
  - 1. Deliverable and acceptance: Record owner-confirmed target: iPhone 16 Pro, iOS 27.0.1, non-jailbroken, Kodi absent; unsigned ARM64 IPA. Existing sideloader is owner-managed; its identity is explicitly waived for unsigned preparation. Exact signing/runtime behavior is a Phase 4 validation requirement.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/ios-target.json; docs/ios-foundation.md.
- [x] P2-003 — Classify dependency graph
  - Status: COMPLETE. Dependencies: P2-002.
  - 1. Deliverable and acceptance: Classify every relevant component compatible, incompatible or unverified with current upstream evidence, versions and replacement decisions.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/ios-compatibility.json; reports/ios-static-validation.json.
- [x] P2-004 — Resolve broken components
  - Status: COMPLETE. Dependencies: P2-003.
  - 1. Deliverable and acceptance: Resolve or omit JetExtractors/The Loop; remove Umbrella references only in a separate future target configuration.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: migration/ios/adaptations.json; migration/ios/addon-plan.json; reports/ios-static-validation.json.
- [x] P2-005 — Preserve Arctic Fuse experience
  - Status: COMPLETE. Dependencies: P2-004.
  - 1. Deliverable and acceptance: Map every retained menu, widget, layout, resource and player to its target equivalent; record owner-approved omissions.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: migration/ios/adaptations.json; docs/ios-configuration.md; reports/ios-static-validation.json.
- [x] P2-006 — Adapt paths and touch controls
  - Status: COMPLETE. Dependencies: P2-005.
  - 1. Deliverable and acceptance: Replace placeholders and Linux actions in target files; produce touch navigation test cases without editing source.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: migration/ios/userdata/keymaps/ios-touch.xml; docs/ios-configuration.md; reports/ios-static-validation.json.
- [x] P2-007 — Replace native functionality
  - Status: COMPLETE. Dependencies: P2-006.
  - 1. Deliverable and acceptance: Investigate Elementum, Deck Keeper, delete actions, InputStream and DRM dependencies; document alternatives and unsupported features.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/ios-foundation.md; docs/ios-configuration.md; reports/ios-compatibility.json.
- [x] P2-008 — Preserve private account state
  - Status: COMPLETE. Dependencies: P2-007.
  - 1. Deliverable and acceptance: Define per-add-on private restoration mappings and version compatibility; never publish account values; flag session expiry/device binding.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/ios-configuration.md (private account-state mapping); docs/private-account-transfer.md.
- [x] P2-009 — Build sanitized target configuration
  - Status: COMPLETE. Dependencies: P2-008.
  - 1. Deliverable and acceptance: Produce reproducible sanitized target configuration with manifest, provenance and static missing-file/dependency/reference checks; document IPA-bundling versus post-install import feasibility and constraints for Phase 4. Runtime status remains unverified; IPA assembly/deployment belongs to Phase 4.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: migration/ios/manifest.json; scripts/build_ios_config.py; reports/ios-static-validation.json.

## Phase 3 — Google Drive Media Integration

Exit criteria: Selected integration is implemented and passes available tests; live playback pending until actual iPhone testing.
Phase status: COMPLETE — owner independent review passed and Phase 4 authorized; live playback remains Phase 4 evidence.

- [x] P3-001 — Research maintained integrations
  - Status: COMPLETE. Dependencies: P2-009.
  - 1. Deliverable and acceptance: Compare direct Kodi add-ons and privately hosted bridges using dated upstream maintenance and actual iOS support evidence.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/google-drive.md; reports/google-drive-research.json; migration/google-drive/source-lock.json.
- [x] P3-002 — Select architecture with owner
  - Status: COMPLETE. Dependencies: P3-001.
  - 1. Deliverable and acceptance: Record authentication, hosting, cost, privacy, quotas and iOS compatibility tradeoffs; obtain owner choice before external infrastructure.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/DECISIONS.md (DEC-011); reports/google-drive-research.json.
- [x] P3-003 — Design private OAuth lifecycle
  - Status: COMPLETE. Dependencies: P3-002.
  - 1. Deliverable and acceptance: Specify least privilege, local token storage, refresh, revocation and recovery; keep credentials, folder links and media out of Git.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/google-drive-oauth-design.md; reports/drive-upstream-validation.json (mocked OAuth checks only).
- [x] P3-004 — Implement Drive integration
  - Status: COMPLETE. Dependencies: P3-003.
  - 1. Deliverable and acceptance: Implement selected configuration and reproducible setup without media uploads or credentials in repository.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: migration/ios; reports/drive-addon-packages.json; reports/drive-integration-validation.json; reports/drive-ci-validation.json.
- [x] P3-005 — Test available integration behavior
  - Status: COMPLETE. Dependencies: P3-004.
  - 1. Deliverable and acceptance: Run feasible mocked/host tests for startup, range seeking, subtitles, resume, refresh and failure recovery; explicitly defer live iPhone claims.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/phase3-validation.json; reports/drive-ci-validation.json; reports/drive-provider-validation.json; reports/drive-runtime-mock-validation.json; ISSUE-014/016.
- [x] P3-006 — Document operational recovery
  - Status: COMPLETE. Dependencies: P3-005.
  - 1. Deliverable and acceptance: Record test evidence, token renewal, quota errors, offline/network failures and live-device test plan.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/google-drive-setup.md; docs/google-drive-oauth-design.md; reports/phase3-validation.json; docs/PROGRESS.md.

## Phase 4 — iPhone Deployment & Migration

Exit criteria: Kodi launches on target iPhone, source/skin comparison and simulator feasibility are documented, supported configuration and real-device tests pass, every required screenshot/comparison exists, and visual regressions are fixed or explicitly accepted.
Phase status: BLOCKED — host preparation exists; actual device/visual exit criteria not met. All task acceptance criteria and dependency gates must pass before exit.

- [x] P4-001 — Confirm device and install method
  - Status: COMPLETE. Dependencies: P2-002; P3-006 (target facts must already inform Phase 2).
  - 1. Deliverable and acceptance: Reconfirm iPhone 16 Pro / iOS 27.0.1 / non-jailbroken / Kodi initially absent / unsigned ARM64 IPA. Verify candidate Kodi 21.3 official foundation, owner-managed sideloader, provenance, signing entitlements, renewal/trust and actual device behavior using current evidence; none is certified by Phase 2 static tests.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: reports/owner-device-evidence.json (owner-reported actual diagnostic installation/launch on iPhone 16 Pro/iOS 27.0.1); reports/ios-foundation-inspection.json; reports/ios-foundation-entitlements.json; reports/ipa-reproducibility.json. Scope: diagnostic foundation only; customized skin, playback, touch, screenshots and rollback remain unverified.
- [ ] P4-002 — Prepare safe deployment and rollback
  - Status: BLOCKED. Dependencies: P4-008.
  - 1. Deliverable and acceptance: Prepare a reproducible unsigned Kodi iOS IPA from a trusted compatible foundation, with provenance/checksums and clean target backup. Determine which sanitized Fuse configuration/add-ons can be bundled versus imported after install; exclude credentials, account state and media. Validate ZIP/Payload/application layout, Info.plist, executable architecture, minimum iOS, load dependencies, entitlements/signature state and integrity; document rollback without touching source Deck.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: scripts/build_unsigned_ipa.py; reports/unsigned-ipa-candidate.json. Owner now requires fully bundled IPA with automatic first launch (DEC-022), superseding separate import. Foundation dependency audit and host recovery tests prepared. Fixed public-source artifact passed CI (reports/phase4-import-artifact.json); manual phone export/import is superseded by bundled IPA (DEC-022). Automatic private recovery journal creation and real first launch remain device prerequisites. Host build evidence: reports/customized-ipa-artifact.json. Native Elementum deferred; no replacement primary.
- [ ] P4-003 — Install Kodi and dependencies
  - Status: BLOCKED. Dependencies: P4-002.
  - 1. Deliverable and acceptance: Sign the unsigned IPA using the owner's existing sideloader and install on the actual iPhone; verify required entitlements, signing/renewal limits and compatible add-on versions. No working-IPA claim before successful real-device tests.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.
- [ ] P4-004 — Restore target and private account state
  - Status: BLOCKED. Dependencies: P4-003.
  - 1. Deliverable and acceptance: Apply reviewed target config and selectively transfer compatible account state privately; test recognition before requesting login; exclude Umbrella.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.
- [ ] P4-005 — Test real-device user experience
  - Status: BLOCKED. Dependencies: P4-004; P4-009.
  - 1. Deliverable and acceptance: On the actual non-jailbroken iPhone 16 Pro running iOS 27.0.1, test launch, Arctic Fuse menus/widgets, touch, add-ons, codecs, subtitles, seeking, resume, foreground/background and Drive playback/refresh. Record actual OS/build/signing versions; simulator results never substitute for these real-device tests.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.
- [ ] P4-006 — Resolve device failures and validate rollback
  - Status: BLOCKED. Dependencies: P4-011.
  - 1. Deliverable and acceptance: Log failures, root causes, fixes and retests; test safe target recovery and reproducible installation on device.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.

- [x] P4-007 — Compare real Kodi and Arctic Fuse source code
  - Status: COMPLETE. Dependencies: P4-001.
  - 1. Deliverable and acceptance: Obtain trusted pinned Kodi 21.3 source/build provenance and matching Arctic Fuse 3 source. Compare real code/assets to verified private Steam Deck copies; record file hashes, local modifications, platform-specific startup/path/native-code differences, licenses and migration patches. Do not equate version strings or static settings mapping with code parity. Block on unavailable source/provenance; never alter original installation.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: reports/phase4-source-validation.json; reports/fuse-source-comparison.json; reports/fuse-generation-validation.json; reports/kodi-source-provenance.json; docs/phase4-source-findings.md. Source comparison complete; native port and phone rendering remain separate unfinished tasks.
- [x] P4-008 — Investigate iPhone 16 Pro simulator feasibility
  - Status: COMPLETE. Dependencies: P4-007.
  - 1. Deliverable and acceptance: Determine available Mac/Xcode/runtime access and iPhone 16 Pro simulator profiles. Verify whether an appropriate Kodi simulator-target build exists or can be built from trusted source; an ARM64 iPhoneOS IPA is not proof of simulator compatibility. Record supported/unsupported/infeasible outcome and evidence. Do not purchase hosting or tools without owner approval. A documented infeasibility finding completes the investigation, not simulator/device testing.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: reports/phase4-source-validation.json; docs/phase4-source-findings.md; tagged official Kodi iOS build guide. Investigation concludes infeasible within current authorized resources; no simulator run or profile compatibility claimed.
- [x] P4-009 — Inventory every major screen and visual fixture
  - Status: COMPLETE. Dependencies: P4-008.
  - 1. Deliverable and acceptance: Create a route-by-route capture roster covering startup, every main menu/submenu, every retained widget category, media lists/details/search, add-ons, relevant settings pages, dialogs, authentication error states and playback/OSD/seek/subtitle/resume interfaces. Include portrait/landscape and loading/empty/error states where applicable. Use matching synthetic nonpersonal fixtures; define baseline/target pairing, tolerances and justified differences in docs/visual-validation-plan.md. Do not silently drop unrenderable screens.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: reports/device-capture-roster.json (184 entries); docs/phase4-device-testing.md. 184 requirements preserved across the owner-approved YouTube exclusion and menu slot movement; four capture-ledger regressions pass. Checklist completion only: zero screenshots captured and all device evidence remains pending.
- [ ] P4-010 — Capture baseline and real iPhone screenshots
  - Status: BLOCKED. Dependencies: P4-005; P4-009.
  - 1. Deliverable and acceptance: Capture every roster entry on a safe isolated Steam Deck configuration copy and the actual iPhone 16 Pro/iOS 27.0.1. Original Kodi installation/SSD remain untouched, including avoiding source startup writes. Record app/skin/code hashes, route, fixture, orientation, resolution and timestamp. Keep raw captures private; sanitize account data/media before any sharing. Missing screenshots block completion; simulator captures must be labeled and cannot replace actual-device images.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.
- [ ] P4-011 — Compare screenshots side by side and fix visual regressions
  - Status: BLOCKED. Dependencies: P4-010.
  - 1. Deliverable and acceptance: Produce paired baseline/iPhone screenshot comparisons for every roster entry. Track issue ID, severity, expected aspect-ratio differences, missing controls/widgets, clipped text, color/layout deviations and touch accessibility. Preserve failed captures/diffs, make minimal target-only fixes, recapture and retest affected routes plus regression neighbors; obtain owner decisions for intentional differences. Private images stay outside Git; publish only reviewed sanitized metadata.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: docs/phase4-device-testing.md; reports/device-capture-roster.json. AWAITING DEVICE TESTING: owner supplies actual-device results/screenshots; upstream dependencies not complete.

## Phase 5 — Final Validation, Regression & Release

Exit criteria: Required functional and visual regression tests pass, all screenshot comparisons receive explicit final owner approval, remaining limitations are accepted and owner approves release.
Phase status: NOT STARTED. All task acceptance criteria and dependency gates must pass before exit.

- [ ] P5-001 — Run complete regression matrix
  - Status: NOT STARTED. Dependencies: P4-006.
  - 1. Deliverable and acceptance: Run static and device regressions across configuration, menus/widgets/skins/add-ons and Drive playback/auth recovery with evidence.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: pending.
- [ ] P5-002 — Audit security and source preservation
  - Status: NOT STARTED. Dependencies: P5-001.
  - 1. Deliverable and acceptance: Audit package, Git and reachable history; verify credentials/media exclusions and unchanged original source with private hashes.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: pending.
- [ ] P5-003 — Validate installation and recovery guide
  - Status: NOT STARTED. Dependencies: P5-002.
  - 1. Deliverable and acceptance: Reproduce installation, private account transfer, renewal and rollback on target; record results and exact versions.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: pending.
- [ ] P5-004 — Finalize package and limitations
  - Status: NOT STARTED. Dependencies: P5-003; P5-006.
  - 1. Deliverable and acceptance: Build final reproducible package/checksums and release checklist; document unsupported features and obtain explicit acceptance of remaining limitations.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: pending.
- [ ] P5-005 — Obtain final owner review
  - Status: NOT STARTED. Dependencies: P5-007.
  - 1. Deliverable and acceptance: Present evidence and request explicit merge and release approval; neither is authorized by roadmap approval alone.
  - 2. Validation: record command/device procedure, expected and observed result, artifact/commit and date; diagnose any failure before completion.
  - Evidence: pending.

- [ ] P5-006 — Run complete visual regression matrix
  - Status: NOT STARTED. Dependencies: P5-001.
  - 1. Deliverable and acceptance: Repeat the full approved screenshot roster and side-by-side comparisons against the accepted safe-copy baseline after final fixes. Record before/after artifacts and failing/passing tests; close each visual issue only with retest evidence. Recheck source immutability and private screenshot handling. No unrecorded omissions or simulator-only substitutions.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: pending.
- [ ] P5-007 — Obtain final owner screenshot review
  - Status: NOT STARTED. Dependencies: P5-004.
  - 1. Deliverable and acceptance: Present every major screen/menu/widget/settings/playback comparison through a private or explicitly approved sanitized review channel. Record owner acceptance of screenshots and intentional differences, unresolved rejection items and re-review evidence. Explicit screenshot approval is mandatory before final release approval; absence of a response is not approval.
  - 2. Validation: record exact versions, procedures, observed results, artifact hashes and review evidence; never mark complete with missing evidence.
  - Evidence: pending.

## Roadmap quality audit

Planning audit: five phases, dynamic unique task IDs, explicit acceptance, dependency chains, baseline issues, security, Drive lifecycle, real-device gates, regression and rollback are represented. P2-002 gathers device facts before design; P4-001 reconfirms them. Historical reviews do not certify present archive integrity or real-device compatibility.
Independent reviews passed through Phase 2 static deliverables; owner authorized Phase 3 only. See docs/PROGRESS.md for the mandatory stop gate.

## Mandatory phase review gates

REVIEW-GATE-1: After Phase 1, update roadmap, PROGRESS, ISSUES, validation evidence and PR #1; commit and publish validated work, then STOP and request owner review. Do not begin the next phase without explicit authorization.

REVIEW-GATE-2: After Phase 2, update roadmap, PROGRESS, ISSUES, validation evidence and PR #1; commit and publish validated work, then STOP and request owner review. Do not begin the next phase without explicit authorization.

REVIEW-GATE-3: After Phase 3, update roadmap, PROGRESS, ISSUES, validation evidence and PR #1; commit and publish validated work, then STOP and request owner review. Do not begin the next phase without explicit authorization.

REVIEW-GATE-4: After Phase 4, update roadmap, PROGRESS, ISSUES, validation evidence and PR #1; commit and publish validated work, then STOP and request owner review. Do not begin the next phase without explicit authorization.

REVIEW-GATE-5: After Phase 5, update roadmap, PROGRESS, ISSUES, validation evidence and PR #1; commit and publish validated work, then STOP and request owner review. Do not merge or release without explicit owner authorization.


Phase 2 completion means static deliverables, not certified iPhone functionality. Exact skin-code parity, native binary availability, touch behavior and OS/runtime compatibility remain explicit Phase 4 validation risks. That tradeoff was open during Phase 2. Owner now requires the fully bundled IPA (DEC-022); the automatic bootstrap and IPA are implemented and host-validated in Phase 4. Actual device startup/compatibility remains unverified.

## Owner decision 2026-11-01 — version 1 on main

The owner authorized merging the iOS work into `main` after the r13 review build (build-111) as version 1 (DEC-024). Task IDs and their states above are unchanged: device tasks still need the owner's evidence. The roadmap is to be reworked from version 1 at the owner's request.

## Roku Drive test delivery — 2026-11-09

Owner authorized a new test build. Existing r41 candidate delivered as build 213 from PR #16's feature branch;
main was not merged. Packaging and downloaded-IPA verification passed; see docs/PROGRESS.md and
reports/roku-drive-test-delivery.json. P4-005/P4-006 and task counts are unchanged: actual Drive/Roku startup,
sustained 4K playback and seeking still require owner evidence. The cold prepared-file cache limitation stays open.


## Build-213 Roku failure and repair — 2026-11-09

The owner reports both routes still fail and authorizes repairs and a new test IPA. ISSUE-139 tracks startup lane
waits, shared Drive reads, subtitle deadlines, false success/slow-internet diagnoses and resume ownership. Candidate
validation and delivery continue on PR #16, retaining the Drive workflow. Existing device task states and counts
remain unchanged; actual Roku playback is still an acceptance gate. See docs/PROGRESS.md and docs/ROKU-STREAMING.md.


## Roku repair r42 candidate verified — 2026-11-09

Owner-authorized repair source 0385902 passed native run 42639212562: 3,231 host checks, E2E conversion/resume and
an iPhoneOS framework compile. The r42 framework pin and IPA-CI casting coverage are prepared on PR #16. Test IPA
publication and artifact verification follow; device task states and counts remain unchanged. See PROGRESS and
reports/roku-streaming-repair-native.json for evidence and remaining device checks.


## Roku repair test build 214 delivered — 2026-11-09

The owner-authorized r42 repair is delivered on PR #16 as build 214. Native CI 42639212562 and IPA CI 42641842437
passed, and the downloaded archive/framework/Python code/ARM64 binaries were verified. Receipt:
reports/roku-drive-test-delivery-r42.json. Retained-4K Media Assistant and native AirPlay still need the owner's
actual device tests; task counts and pending device states remain unchanged. Main is unchanged.


## Build 214 owner retest and follow-up — 2026-11-09

The owner reports Media Assistant/captions still fail. ISSUE-140 and reports/roku-build214-retest.json record
reproduced packaging, partial-delivery and caption bugs, host repairs and passing focused tests. Native CI and
new IPA delivery are pending. Actual Roku acceptance remains open; task counts and main are unchanged.


## Touch seeking and download follow-up — 2026-11-09

ISSUE-141: native touch drag/seek ownership and streamed-upload progress/completion repairs implemented.
Compiled handler harness and 47 upload/download tests pass. Native delivery/device acceptance remain pending;
no phase counts or main merge changed.


2026-11-09 owner-approved recommendation follow-up: capability routing/one compatibility retry, bounded adaptive
read-ahead and obsolete-read cancellation, adaptive resumable upload chunks, existing-row transfer phases and
native seek diagnostics are implemented for the next test IPA. See ISSUE-142 and PROGRESS for validation/build
status. Device acceptance and phase counts remain unchanged; no main merge is authorized.


2026-11-09 delivery: owner-approved recommendations and repairs are pushed and included in verified test IPA 216
(run 42698801783), with AirPlay r43 and Kodi r25. Native checks/recovery, packaging and downloaded-asset validation
pass; see reports/streaming-recommendations-delivery.json and ISSUE-142. iPhone/Roku/visual acceptance remains
pending and existing phase counts are unchanged. Main was not merged.


2026-11-10 delivery: owner-approved seek-release and automatic-work repairs are included in verified test IPA 217
(run 42732787090), with Kodi r26 and retained AirPlay r43. Native gesture dispatch 32, scheduler 10, focused suites,
packaging and downloaded-asset validation pass. See ISSUE-143 and reports/seek-queue-repair-delivery.json.
Actual iPhone/Roku acceptance remains pending; existing phase counts are unchanged. Main was not merged.


Compatibility-first preparation checkpoint (2026-11-10, ISSUE-145 / DEC-031): supported inspected video keeps its
original Drive file; no background conversion/re-upload or optional ready-file repack. Umbrella remote file reads
separately reuse the Drive range-cache engine with a service-owned foreground profile. 17 focused suites / 442 tests
and unchanged native host streaming comparison pass (identical first segment, fewer upstream reads). Evidence:
reports/compatibility-filter-review.json and PROGRESS. UI text only; policy checked, device/visual acceptance pending.
No new IPA, native build or main merge. Next: authorized updated-IPA/device retest of compatible queue skip and
Umbrella AirPlay/Media Assistant separately. Existing roadmap phase/task completion counts are unchanged.


Refresh/recommendations checkpoint (2026-11-10, ISSUE-146): owner approves the three additions and file inspection
on Library status Refresh for another build/retest. Adaptive 1–8 MiB preparation HTTP uploads preserve 32 MiB
resume pieces/256 MiB window; independent transport progress reports upload waits; selected Umbrella/AllDebrid
links renew once; unknown files are inspected before readiness/conversion decisions on explicit Refresh. Exact
cached identities survive restart; active native work and transactions stay protected. 24 suites / 545 tests,
project/UI checks and real native host generated-source recovery pass. Evidence: reports/refresh-streaming-checks.json.
Next: package/verify the requested updated test IPA using unchanged verified Kodi r26/AirPlay r43, then owner tests
Refresh (ready count/no new Lanterns conversion), upload status, and Umbrella AirPlay/Media Assistant separately.
Device/visual/provider acceptance and roadmap phase/task counts remain unchanged; no main merge.

Packaging retry checkpoint (ISSUE-146): build 218 / 42755096028 failed before packaging on an obsolete AirPlay
wording assertion. Corrected, 29 routing tests and every subsequent CI test script pass locally; Python 3.11 path
supplied for bytecode tests as CI does. App sources/pins unchanged. Next: new packaging run, artifact verification
and owner delivery; 218 was never delivered. Failed attempt retained in ISSUES and checks report.

ISSUE-146 delivery (2026-11-10): test IPA 219 from 2d658de5ede446f9d8170a5c0185b1e5ee3c3efa published by
successful run 42755715794 and independently downloaded/verified (digest/ZIP, exact r26/r43, 18 sources/Python 3.11
hashes, 154 unsigned/unencrypted ARM64 images). Receipt: reports/refresh-streaming-delivery.json; download linked
at the top of PROGRESS. Source/build/delivery complete; owner retests Refresh/Ready count and Umbrella/Roku,
subtitles/seeking. Build 218's obsolete wording failure stays recorded. Device/visual/provider acceptance and
phase/task counts remain unchanged; no main merge.

ISSUE-147 investigation checkpoint (2026-11-10): owner adds seek-release, subtitles and a continuous-hour AirPlay
stop. Current five-minute build-217 capture shares r26/r43 with 219. Expanded real-slider/info-refresh reproduction
shows pending target display rollback and conditional target overwrite; every logged submission blocks 500 ms.
Selected captions repeatedly time out at the native 1.5 s budget and are returned as empty HTTP-200 WEBVTT. The
actual hour-long stop is absent, so exact stop cause is unresolved; need kodi.old.log/actual stop capture. Report:
reports/seek-subtitle-stop-review.json. Investigation only, no app fix/native build/IPA/merge or device acceptance.
Next: source repair with expanded refresh/event coverage; inspect actual stop evidence when available. Phase/task
counts remain unchanged.

ISSUE-147 old-log follow-up (2026-11-10): supplied old log exactly extends the prior 1,993 lines by 59 lines /
17.764 s of shutdown. It still covers only ~5.4 minutes, build 217, with no continuous-hour failure captured.
Shutdown begins three minutes after the captured AirPlay close. Existing seek/subtitle findings remain; hour-stop
attribution stays unresolved. Capture the next actual stop before restart. Report/progress updated; no app/native
change, build, IPA, main merge or phase/task-count change.


## Current repair checkpoint — 2026-11-10 (ISSUE-148)

Full Library status Refresh now audits actual codec and faster-open layout separately and queues only missing
preparation. Umbrella service cache registration now uses Kodi Home rather than a filesystem Path. See
reports/refresh-layout-cache-checks.json and docs/PROGRESS.md for verification/delivery. No phase/task acceptance
counts changed; device/Roku results and ISSUE-147 remain pending. Main is not merged.

Current checkpoint delivery: verified IPA 221 (source fcae63e, run 42842353113 success); see
reports/refresh-layout-cache-delivery.json. Source/host checks complete; owner iPhone/Roku acceptance pending.
Build 220 was superseded/cancelled before delivery. No main merge or phase/task completion change.

## Source checkpoint: AirPlay startup and opening episode checks — 2026-11-10

ISSUE-149 / ISSUE-150 / DEC-033: shared native startup deadline, parallel audio/video priming at resume position,
reused target init and safe source/cache/timing diagnostics implemented. Newly downloaded TV shows are followed;
existing shows can opt in through Follow new episodes only. Bounded app-opening/foreground checks use real air
dates, selected quality and actual ownership/queue deduplication through the existing Drive download path. Existing
UI controls only; policy checked. Host evidence: reports/airplay-opening-episodes-checks.json and PROGRESS.
Owner holds IPA publication. No native iPhone framework build/release, workflow dispatch, IPA, push or main merge.
Native pins stay r26/r43; next authorized IPA requires rebuilding/verifying/pinning the changed AirPlay component
first. Actual iPhone/Roku, provider/new-release and visual acceptance remain pending. ISSUE-147 remains separate;
no roadmap phase/task acceptance counts change.

## Playback retention verified; owner-approved test IPA packaging next — 2026-11-10

DEC-034 / ISSUE-147/151: seek retention (including fractional baseline), retained subtitle worker/cache, automatic
stop evidence and downloaded-movie Continue from/restart implemented. Native local 3252 checks, 1094 Python tests
and 46 real slider/gesture/info-refresh scenarios pass. Verified Kodi r28 run 42881626230, AirPlay candidate run
42883448916 host/framework/end-to-end success; new immutable pin/publication follows checks receipt. See
reports/playback-retention-checks.json and PROGRESS. Owner approves IPA and prior opening-episode/startup changes
are included. Next publish verified framework, package/independently verify IPA and deliver. No main merge;
actual iPhone/Roku/provider/visual acceptance and existing roadmap task counts stay unchanged.

Playback retention delivery checkpoint (ISSUE-147/151 / DEC-034, 2026-11-10): verified IPA 223 from f6b4098,
run 42887751497 success, Kodi r28 / AirPlay r44. Downloaded digest/ZIP/native/source/bytecode/154 unsigned ARM64
images checked. 1094 Python tests + 46 actual slider cases, native CI 3336 and local 3252 checks plus end-to-end
conversion pass. Receipt reports/playback-retention-delivery.json; source checks/failures retained separately.
Failed 222 was not delivered. Next owner device checks: saved downloaded-movie Continue/Start from beginning,
seek landing, captions and actual AirPlay/Roku; new-episode provider/visual acceptance pending. Historical hour-stop
cause remains unknown; local/exported evidence added. No main merge or roadmap phase/task-count change.

## Source work in progress: season source availability and visible paused queues — 2026-11-11 UTC

DEC-035 / ISSUE-152/153: owner holds IPA publication and requests real desktop rig tests. Genuine pack filtering,
a source-derived exact-quality episode fallback with opening retries, and durable paused/queued transfer visibility
(including Refresh and Queue pagination) are implemented with focused regressions. No native pin change or IPA
workflow dispatch. Desktop Kodi 21.3 rig is compiling in an isolated container using build-223 add-ons; visual/app
flow checks remain pending. ISSUE-154 subtitle Browse freeze is under investigation; Download subtitle/phone
captions work per owner. AirPlay captions and the Media Assistant five-second stall still need matching session
evidence. No phase/task acceptance count changes or main merge. Final validation/evidence checkpoint will follow.

Source handoff requested by owner (2026-11-11 UTC): commit completed ISSUE-152/153 repairs and ISSUE-154 native
HTTP Browse guard to PR #16 on claude/trusting-euler-kgug98; keep IPA held. Real desktop quality/queue-save and
Browse guard evidence plus passing related checks recorded in reports/season-source-queue-checks.json. Unfinished
empty-show UI excluded (ISSUE-155). Remaining TV-session evidence, final UI smoke tests and required new iOS
engine build/pin are listed in docs/archive/REVIEW-HANDOFF-PR16.md. No main merge or phase acceptance-count changes.

## Mockup roadmap — 2026-11-12 (DEC-039, DEC-042, DEC-043)

Approved mockups still to build, in order. Planning only: no code until the owner says start. Each step ends with
host tests, the desktop Kodi rig next to its board (APPLE-UI-POLICY §7, screenshots labelled), an IPA and the owner's
iPhone log; phone behaviour is never assumed from the rig.

Library file manager (docs/design/library-files-mockups.html, round 3, DEC-043). Kodi skin XML from pages.py and the
portrait helpers; data from what the app already records.
- L1 Data model (pure Python, host-tested): one list of downloaded shows and movies from the Drive library listing,
  the phone's completed downloads, debrid_drive jobs (copying), the preparation queue (converting, ready, problem),
  upscale-copies.json (AI copies) and Continue Watching (watched); per show: seasons, episodes, sizes, state counts.
- L2 Board A, TV Shows: the TV Shows / Movies switch, the storage card (Drive used by shows, movies, AI copies; phone),
  search and sort (Recent, Name, Size), show rows with state chips. Replaces the Library tab's current downloaded-
  movies list.
- L3 Board B, one show: art, three numbers, season chips, episode rows with one state line (bars only while
  something runs); the round back, ••• and Select controls (round 3).
- L4 Board C, the episode / movie sheet: steps (on Drive, ready for Kodi and AirPlay, AI copy, subtitles), facts,
  Play, Play on TV or Pause converting, Delete. C3: a problem's cause in one line and Repair as the main action.
- L5 Repair and Find Missing Episodes: Repair looks one episode up again at the season's quality through Build
  Season's lookup (season_sources.request, purpose queue) and adds it; Find Missing Episodes runs the Build Season
  check for the season and adds only what is not there; Repair All Problems repairs each in turn. All in the •••
  menu except the per-row Repair.
- L6 Board D, select and delete: checkboxes, Select All / watched, the bottom bar with count and size, the iOS
  confirmation (Drive files to Drive's Trash for 30 days, phone copies deleted, AI copies optional, Cancel). Built on
  ios_remove (long press › Remove), extended to several items and to AI copies.
- L7 Board E, Movies: three-column poster grid with size and state badge, the same sheet (C).
- L8 Board F, Free Up Space: watched episodes, AI copies, largest movies, phone copies already on Drive; each opens
  board D with its items ticked.

Video and AI Upscale (approved DEC-039 / DEC-042, not built yet).
- V1 Picture button and menu in the video controls (docs/design/video-picture-mockups.html round 4): AI Upscale
  slider (Off, then sizes above the video) and Saturation, per video / show / every video (picture.py rules exist).
- V2 Saturation: a GLES shader change in migration/ios-portrait/kodi-21.3-portrait.patch, Kodi r32 staged, CI build,
  downloaded and verified, pinned by checksum.
- V3 Settings › AI Upscale board C (docs/design/ai-upscale-settings-mockups.html): one show's own page with its
  episodes and Remove the copies (today a size list).

Waiting on owner logs from build-314 before more AI Upscale work: the tiled upscaler test (speed, heat, battery,
size, joins) and the copy speed (three copies at once, 32 MB pieces).

### Fixes from the owner's logs (2026-11-12) — status

| Issue | What | State |
|---|---|---|
| ISSUE-179 | Build Season found every episode, queued none | Fixed; phone: 31/32 queued (build 309) |
| ISSUE-180 | AI Upscale test closed Kodi (4x model made 8K frames) | Guard in build 309; tiled 720p/1080p upscaling in AirPlay r49 (build 314), phone test pending |
| ISSUE-181 | Version menu opened mid-season; lost episode identity | Fixed in build 314; phone log pending |
| ISSUE-182 | AllDebrid → Drive one episode at a time, 8 MB pieces | Build 314: 3 at once, 7.2 MB/s (was 2.8) |
| ISSUE-183 | Build Season downloads named after the torrent hash, no metadata | Fixed after build 314 (title in the request, files moved and renamed); phone proof pending |
| ISSUE-184 | Pieces ramp slowly; per-connection limit ~2.4 MB/s | 4 lanes, 8 MB first pieces; phone proof pending |

Next owner checks on the next IPA: the hash cards become "Naruto Shippūden" with episodes and art; four copy threads;
the AI Upscale test (Settings › AI Upscale › Test on one video): speed, heat, battery, size and whether the tile joins
show.

### Open bugs, not coded yet (owner screenshots after build 314, 2026-11-12) — for the next agent

1. **Activity shows one upload while several copy.** debrid_drive.uploads() returns only state['current']; 'current_also'
   is saved but never read, and lanes 3-4 live only in the local `extra` dict (never saved). activity.current() also
   gives every upload the same key 'drive', so rows collapse into one. Fix: save every lane (e.g. state['current_more']),
   return all of them from uploads(), and key each Activity row by lane or file.
2. **Raw hashes as titles** ("Ee34425D5595F37297Bc8C94Dab…" in Activity and the upload card). The row title is
   display_title(job name), and jobs queued before ISSUE-183 are named after the info-hash. ISSUE-183's retitle()
   renames queued jobs, but every display path should also refuse a hash: use the show (folder) + episode label from
   the file name, never the hash (debrid_drive.is_hash exists).
3. **No metadata/poster anywhere for anime-style names** (Library status "Naruto Shippuuden - 002", Notifications,
   Downloaded TV Shows). drivelibrary.parse keeps " - 002" and "Episode 006 …" in the title and finds no episode, so the
   poster lookup (activity.Posters, transfer_artwork) and the Library grouping miss. Fix: parse absolute-numbered names
   ("Show - 002", "Show Episode 006 Title", "Show 002 [1080p]") into title + episode, with tests; ISSUE-183's
   episode_name() covers new copies only.
4. Check after the fix: Library status "Working on now", Notifications "Running now" and Activity show the show's
   poster and "Naruto Shippūden · S1 E2" for every lane.

## Reliability roadmap — 2026-11-13 (owner logs 94711fae / b3c5d6eb, build 350)

One PR, one IPA at the end (owner: no builds until asked). Phone proof is the owner's next log.

| Step | What | State |
|---|---|---|
| R1 | Network visibility: Wi-Fi / cellular, each pipe's speed, link changes in the minute snapshot | Done (ISSUE-198) |
| R2 | Bandwidth: copies wake on a new connection; waits capped at 5 min; lanes already follow the measured speed | Done (ISSUE-198); a full priority scheduler (playback > next-to-watch preparation > copies > checks) is next if the R1 numbers show copies starving preparation |
| R3 | Failed jobs: network trouble never fails a copy; old ones revived; Download problems page (reason, Retry All, Clear) | Done (ISSUE-198) |
| R4 | Version choice: 10-bit H.264 ranked as needing conversion; Pick Better Versions for queued oversized files | Already in PR #22 (deck_picker converts_for_tv, ISSUE-192) |
| R5 | Conversions carry on after network trouble (wait 15 s–5 min, resume from the mark) | Done (ISSUE-198) |
| R6 | Phone proof of build 350's pages (poster, no Refresh card, Watched episodes, Library status long press, Saturation) | Owner |
| R7 | Keep working when another app takes the audio (owner log a0a4e492: Kodi suspended 581 s): iOS 26 BGContinuedProcessingTask for copies and conversions, with the system progress item; native (a later KodiAirPlay, after r53) + Info.plist BGTaskSchedulerPermittedIdentifiers | Planned (native build, owner approval) |
| R8 | Mobile data: optional compatibility checks wait for Wi-Fi; check timeouts wait instead of failing | Done (ISSUE-199) |
| R9 | Fill fast, high-latency lines (owner: 79.7 Mbps up, 469 ms ping, copies 1.4 MB/s): up to 6 lanes, 4 beside a conversion, 2 on mobile data, lane learning restarts on a new connection | Done (ISSUE-200) |
| R10 | Native copy streams each piece (Drive PUT fed while the AllDebrid read arrives), pieces up to 256 MB | Coded: AirPlay r53 pinned (ISSUE-201) |
| R11 | A finished conversion says it is uploading (share, MB left, time) instead of "Converting 79%"; movie pieces up to 32 MB | Coded (ISSUE-202) |
| R12 | Bell page: a card for every running copy, like the pill and Library status | Coded (ISSUE-203) |
| R13 | No re-copy of a video already finished from another source; problem rows never show a hash | Coded (ISSUE-204) |
| R14 | Download problems page redesign (summary, groups by what you can do, plain reasons, row actions, empty state) | Coded (ISSUE-205; mockup approved) |
| R15 | Lane learning forgets old speeds (6 h) so a faster line gets more copies at once | Coded (ISSUE-206) |
| R16 | Library file manager: grid view on TV Shows too | Coded (ISSUE-207) |
| R17 | Cancel and Cancel All show at once; the library check asks Drive eight at a time | Coded (ISSUE-208) |

Owner conditions to check on the phone: downloads carry on after switching Wi-Fi / cellular, with the screen off
(Kodi stays awake while any copy is unfinished), and after Kodi is closed and opened again (resumes from Drive's
confirmed position). Swiping Kodi away in the app switcher stops work until Kodi is opened (iOS).

## Preparation repair roadmap — 2026-11-13 (owner log a1729c16, build 361) — findings only, not coded

Owner: "i tried to repair Naruto as it says a line cant be converted … the error stopped prepping and then never tried
again and then naruto isnt showing up in download problems even tho it says there are problems". Details: ISSUE-226.

| Step | What needs to be done | Where | State |
|---|---|---|---|
| P1 | **Repair does nothing for a "kept as it is" video.** Repair (episode sheet) and ••• › Repair All Problems send `prepare_downloads.request(…, 'retry')`; `apply_requests` sets `status='waiting'` but leaves `blocked=True`, and every queue filter skips blocked jobs (`next_job`, `waiting`, scheduler `eligible_jobs`). Log: 11:54:25 Repair All, no preparation started, scheduler `queued_jobs 0, reason no_jobs`. Fix: `retry` (and `now`) clear `blocked`, `kept_told`, `repack_failed`, `image_subs_retried`, `hdr_retried`; Repair shows what it did ("Preparing again" / "Can't be prepared: …"). Test: a blocked job retried by request is picked by `next_job`. | prepare_downloads.py `apply_requests` (line ~476) | To do |
| P2 | **The converter cannot keep DVD picture subtitles (VobSub).** `kr_prepare.c` only saves PGS beside the MP4 (`sidecar_sub`: HDMV_PGS only); a kept-language `dvd_subtitle` makes it refuse ("tracks MP4 cannot preserve"). Naruto Shippuuden S1 E9–E16 (640x480) have English only as a DVD subtitle. Options, best first: (a) keep the DVD subtitle inside the MP4 (FFmpeg's mov muxer stores `dvd_subtitle` as `mp4s`; Kodi shows it, AirPlay ignores it) — check Kodi 21 plays it from MP4 and verify passes; (b) write it beside the MP4 as a one-track `.mks`/`.sup`-like file Kodi loads (check which extension Kodi 21 accepts for an external DVD subtitle); (c) OCR to SRT (heavy, not on the phone). Also allow dropping DVD subtitles in languages that are not kept. Needs a native KodiAirPlay release (after r53), test_remux case with a DVD subtitle, owner approval for the native build. | migration/airplay-ios/remux/src/kr_prepare.c (`sidecar_sub`, the refusal at ~line 895), test_remux.c | To do (native) |
| P3 | **A second video track also refuses.** Same check refuses any extra video stream that is not an attached picture. Decide per case: drop a duplicate/low-res second angle with a notice, keep the main one. Needs the probe's track list in the failure line (`video={…}`) to see what the files have. | kr_prepare.c | To do (native) |
| P4 | **Preparation problems are missing from Download problems.** That page lists only AllDebrid → Drive copy problems (`debrid_drive`), while Library status / the show page count preparation problems (`library_files` PROBLEM from failed/blocked jobs). Add a "Preparing for Kodi and AirPlay" group (reason in plain words, Try Again = P1's retry, Keep as it is, Find Another Version) or make the Library status count open the right page. UI change: mockup and owner approval first. | copy_problems.py / copy_problems_page.py, library_files.py | To do (mockup) |
| P5 | **After P2 ships, retry what was kept.** Like `retry_image_subtitles`: when the converter reports it keeps DVD subtitles (a new capability flag), blocked "tracks MP4 cannot preserve" jobs get one automatic new try, so Naruto S1 E9–E16 prepare without the owner pressing anything. | prepare_downloads.py | To do |
| P6 | **Tell the owner plainly.** Until P2, the episode sheet and notice say why (DVD subtitles), that it still plays in Kodi, and offer Find Another Version; Repair must not look like it worked when it can't. | library_manager.py, notice_help.py | To do |

Order: P1 (Python, small) → P4 mockup → P2/P3 native release → P5 → P6 wording follows each.


## Build 442 backend follow-up (2026-11-14)

Authorized scope: Python backend only, stacked on claude/build442-feedback; no merge or IPA.
1. Shared Queue/Notifications index: host implementation and regression fixture (ISSUE-291), device retest pending.
2. Upload measurements/history: host implementation and regression tests (ISSUE-292); device log after startup fix needed.
3. Subtitle matching: backend implemented and tested (ISSUE-293); embedded DVD timing/speech evidence unavailable.
4. Notification/season data: backend helpers and progressive coverage (ISSUE-294), UI binding remains separate.
5. Terminal retry classification and legacy phone failures: backend implemented (ISSUE-295), host validation complete
   before final commit; device retest and the target branch documentation integration remain separate.
## Sports live matching checkpoint (2026-11-17)

ISSUE-368 fixes observed Crew title decorations blocking uniquely matched ESPN live games; rig discovery found three routes for one real live game. ISSUE-369 adds Crew context ownership, cooperative scan exit, navigation restoration and a controlled handoff, tested in the desktop rig. Next: real-stream playback and full source-picker testing, portrait visual review, then an owner-authorized iPhone test. Route discovery alone does not prove video playback.

Step 3 checkpoint (ISSUE-370): Live Now's native dispatch is now staged after modal dismissal; a real tap reached Kodi but attempted to open an unresolved Crew list expression and did not play. Investigate usable child routes, actual playback/fallback, and proper portrait-rig screenshots before any iPhone test build.

## AirPlay source reliability (2026-11-18)

1. **Controlled source reproduction — done:** ISSUE-378 covers delayed/rejected byte ranges and shared cache waits during simulated inspection and playback. The fixture is not an iPhone or video test.
2. **Source reads and buffering — targeted candidate:** refused split ranges reach the existing constrained fallback sooner. ISSUE-378 records mixed controlled results and read-ahead tests; real conversion, playback and iPhone validation remain open.
3. **10-bit H.264 — investigated, device evidence open:** Apple's HLS authoring limit is High Profile or below, while the owner has High 10. Existing native host tests exercise conversion; retain it. ISSUE-379 records why passthrough is not enabled and what a receiver test would need to establish.
4. **Stall recovery — source candidate:** seek the replacement before playing and bound the wait (ISSUE-380). Native framework compilation and real AVPlayer/iPhone validation remain open.
5. **Position and watch history — host candidate:** latest snapshot, rewind, same-file ownership and completion have controlled history tests (ISSUE-377); validate real iPhone, Kodi library and provider-specific resume on device.
6. **Full regression — host and native checks passed:** progress records the full CI run, local 180-command run and Python 3.11 retest, plus unresolved empty-segment reproduction and artifact access. The native candidate is not pinned; an owner-authorized testing IPA and iPhone/Apple TV playback, buffering and resume measurements remain open.

Source resilience step 3 remains open: a sanitized `future` runtime snapshot is now recorded alongside four unmodified module trees, with reproducible transformations and host import checks. Durable provider/native closure and real Kodi 21.3 runtime evidence remain outstanding; see docs/SOURCE-PRESERVATION-STEP3.md and ISSUE-399/401. Steps 4–16 remain unstarted.

Step 3 recovery update: the pinned POV upstream commit and archive became unavailable after the earlier scratch-only retrieval; a prior CI artifact could not be downloaded in this environment. Recover and verify the exact approved source before claiming a durable baseline. See ISSUE-402; the latest review CI failure also remains undiagnosed because its logs returned HTTP 403.

Step 3 follow-up: the owner selected the existing private release's POV/Magneto archives despite their different hashes; old pins remain recorded and provenance/license review is pending. Current 29-input acquisition, local guarded restoration and host staging tests passed. Full licensed closure, Kodi runtime and native rebuild evidence remain open (ISSUE-402).

Provider recovery now has a tested path from 29 SHA256-matched assets in the existing private release through local socket-guarded restoration and clean staging. Retention, rights and corresponding-source review, Kodi runtime, native closure and phone evidence remain separate outstanding matters; see docs/SOURCE-PRESERVATION-STEP3.md.

Step 3 rights review has an archive-by-archive inventory and a staged Segno BSD notice; image provenance, selected POV/Magneto source provenance, third-party notices and corresponding source remain to be resolved (ISSUE-404).

Source step 3 Go graph audit: 179 module versions downloaded into scratch, with 62 selected in readonly ios/arm64 package resolution; selected napping declares GPL v3. Sources and licenses still require review and durable preservation; see ISSUE-405. The cloudscraper MIT notice is now staged, with vendored differences still under review.

Source step 3 rig: rebuilt and ran desktop Kodi 21.3; the controlled Crew adapter passed after adding the missing locked soupsieve dependency. Crew's service opened a local proxy but logged an unresolved buffer-write exception. This mixed-source rig does not prove complete clean lock-only staging, live playback, offline runtime or phone behavior (ISSUE-407).

- 2026-12-02, PR #78: owner reconfirmed the approved first-launch checklist and Allow
  fit (DEC-078). Implemented fresh-only presentation before mutable skin setup,
  early update protection/default and recoverable Sports worker refusal (ISSUE-580).
  Desktop render/host checks documented; candidate CI and iPhone retest remain
  tracked in docs/REIMAGINED-STARTUP-PROGRESS.md. Keep original skin ID/r36; no merge.

## Reliability backlog and P2P downloads — 2026-12-07 (owner: "eventually we will work on p2p downloads after streams work")
- Order: streams first (debrid, then peers as the fallback when AllDebrid/TorBox are down), P2P downloads after. A P2P stream must never become a download (ISSUE-688). When P2P downloads are built they are a separate, explicit action with their own Drive upload path.
- Open reliability items found in the owner's logs, none proven on a phone yet: pause Drive uploads from the tap until the picture moves and never upload on cellular (ISSUE-689); small opening kept on cellular; first-launch setup cost on the iPhone 7 (skin copy/`skin_preferences` ~55 s); a "no AllDebrid key" message; leftover Elementum torrents from builds before 1085 are not cleaned automatically.

## Stream open follow-ups, 2026-12-14 (ISSUE-774, none proven on a phone)
- Targets (owner): a new stream 10 s or under, a re-entry of a played stream (Continue) under 5 s, downloaded titles under 3 s.
- Next: (1) Continue plays the remembered link without the link-speed fit (a 14.7 Mbit/s 4K source on a 1.7 MB/s link): choose the fitting quality or ask; (2) a link played through the cache route is not remembered (`portrait.playing_link` should pass the playing file through `remote_media.original`); (3) the unexplained 7.9 s before "streams ready" on a Continue: needs the `Kodi iOS trace open` lines; (4) phone log after the next build: `stream opening: route=direct ... reason=the first opening block took`, fewer `cache block` lines on the second Continue.
