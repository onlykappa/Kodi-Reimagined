# Issue register, history part 1

*Archived from docs/ISSUES.md on 2026-12-21, when Version 1 shipped. Nothing was removed or changed. Current issues: [docs/ISSUES.md](../ISSUES.md).*

# Issue register

No existing failure is erased; preserve failed attempts and append evidence on resolution.

## ISSUE-001

Severity: HIGH. Component: JetExtractors/The Loop.
Reproduction: Read inventory/addons.json: required manifest empty.
Root cause: Zero-byte manifest.
Proposed fix: Resolve or omit in target.
Fix status: NOT STARTED; linked task P2-004.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P2-004 before closing.

## ISSUE-002

Severity: MEDIUM. Component: Umbrella references.
Reproduction: Read reports/references.json and player definitions.
Root cause: Historical baseline retains excluded integration.
Proposed fix: Remove only from future iOS target.
Fix status: NOT STARTED; linked task P2-004.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P2-004 before closing.

## ISSUE-003

Severity: HIGH. Component: Native dependencies.
Reproduction: Review docs/compatibility.md.
Root cause: Desktop executables and subprocess assumptions.
Proposed fix: Research iOS alternatives.
Fix status: NOT STARTED; linked task P2-007.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P2-007 before closing.

## ISSUE-004

Severity: HIGH. Component: Device and signing.
Reproduction: No device facts or device test evidence recorded.
Root cause: Target unknown.
Proposed fix: Obtain owner facts and verify install method.
Fix status: NOT STARTED; linked task P2-002.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P2-002 before closing.

## ISSUE-005

Severity: MEDIUM. Component: Recovery coverage.
Reproduction: Review docs/inspection.md.
Root cause: Archive verified historically; no isolated restore/metadata rehearsal.
Proposed fix: Test isolated restoration; document external exclusions.
Fix status: NOT STARTED; linked task P1-006.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P1-006 before closing.

## ISSUE-006

Severity: HIGH. Component: Saved account reuse.
Reproduction: Review private account transfer limitations.
Root cause: Expired/device-bound sessions and external keychains may prevent reuse.
Proposed fix: Test selective private state reuse; do not promise universal login preservation.
Fix status: NOT STARTED; linked task P4-004.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P4-004 before closing.

## ISSUE-007

Severity: MEDIUM. Component: Scanner coverage.
Reproduction: Read docs/sanitization.md.
Root cause: Custom scanner, no external engine; patterns cannot prove absence.
Proposed fix: Review coverage and document residual risks.
Fix status: NOT STARTED; linked task P1-003.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P1-003 before closing.

## ISSUE-008

Severity: MEDIUM. Component: Target paths and Drive.
Reproduction: Read source placeholders and docs/google-drive.md.
Root cause: Target configuration and Drive implementation absent.
Proposed fix: Adapt paths and select evidenced Drive integration.
Fix status: NOT STARTED; linked task P3-001.
Verification evidence: historical baseline documents cited above; fix not verified.
Regression prevention: add targeted checks/retest evidence under P3-001 before closing.


## ISSUE-009 — Roadmap counts hardcoded

Severity: HIGH. Component: planning validator. Reproduction: add a task or complete P1-002 in the former validator; hardcoded total/completion IDs reject valid updates. Root cause: fixture constants used as live validation. Fix status: COMPLETE. Fix: derive totals, percentages and completion from task IDs and checked/status pairs; verify tracker consistency and phase gates. Evidence: scripts/test_roadmap.py (four tests), reports/roadmap-validation.json. Regression prevention: status-change, added-task, inconsistent-status and stale-tracker tests.

Failed attempt retained: initial dynamic parser used a greedy title expression under DOTALL and falsely rejected valid statuses. Root cause: title consumed task body. Fixed to a single-line title; all four regression tests pass.

## ISSUE-010 — Recovery verifier metadata filename

Severity: LOW. Component: local verification harness. Reproduction: first invocation requested backup-verification.json in private archive folder. Root cause: published report name differs from private verification.json. Fix status: COMPLETE; corrected lookup and reran both archive checks successfully (reports/phase1-validation.json). Regression prevention: checksum lookup is explicit in the documented procedure. No archive or source data changed.

ISSUE-005 update: COMPLETE for isolated recovery. All 22,463 files restored and matched; modes, ownership, mtime and symlink checks pass. Source has zero extended attributes/ACL xattrs, confirmed equal in recovery. Nonempty ACL/xattr restoration is not exercised by this source. Evidence: reports/phase1-validation.json and scripts/verify_recovery.py.
ISSUE-007 update: current audit passed; custom scanner limitations remain documented as residual risk, not proof of universal secret absence. No external engine was installed.

ISSUE-004 update: BLOCKED at P2-002. Repository search found no supplied model, exact iOS, jailbreak status, existing Kodi installation or signing access. Requested owner facts; do not infer platform support or bypass dependencies. Verification: read docs/DECISIONS.md and PROGRESS.md; no target-specific configuration created. Resume after owner response and current upstream verification.

ISSUE-004 clarification: owner has an IPA signing/installing sideloader, so acquiring a signing method is no longer the blocker. Exact phone/iOS/jailbreak facts and sideloader identity/version remain required. P2-002 stays BLOCKED pending those facts; no unsupported compatibility assumptions.

## Phase 2 issue updates

ISSUE-004: COMPLETE for target-constraint discovery only. iPhone 16 Pro / iOS 27.0.1 / non-jailbroken / Kodi absent; owner-managed IPA sideloader identity waived by owner. Actual signing/OS behavior unverified (Phase 4).
ISSUE-001: DEFERRED with owner approval for the future target; not repaired upstream. The Loop/JetExtractors remain in baseline/private backup; absent from active target dependency closure.
ISSUE-002: COMPLETE for active target removal. Umbrella definitions/preferences removed only from generated userdata. Exclusion metadata and immutable baseline remain. Regression: excluded-backend negative test.
ISSUE-003: existing native payloads are excluded from target; alternative local-library browsing is explicit, remote Elementum/server mode is not implemented. iOS PIL/InputStream availability remains UNVERIFIED.
ISSUE-008: target paths converted to portable declared empty profile media folders; media access and Drive integration remain Phase 3/4 tasks. No source SSD access or modification.

## ISSUE-011 — Sanitized setting identifier is not loadable

Severity: MEDIUM. Component: target generator. Reproduction: initial target static check rejected REDACTED_OPAQUE_VALUE in skin preference identifier. Root cause: conservative baseline sanitization redacted an opaque identifier; blindly copying it cannot reconstruct a valid preference. Fix status: COMPLETE for safe target generation. Omit unknown/redacted setting from target only and record the adaptation; preserve original privately. Validation: target path/reference checks and six iOS regression tests pass after rebuild. Regression prevention: checker rejects every unresolved redaction and reproducibility test rebuilds from baseline. UI effect of omitted preference remains unverified.

## ISSUE-012 — Fuse touch and local skin-code parity

Severity: HIGH. Component: user experience. Reproduction/evidence: upstream touchscreen feature request dated October 2026; no actual iPhone tests performed. Root cause: full control-level touch behavior and differences between customized installed skin code and an upstream skin are unverified. Fix status: UNRESOLVED device-validation risk. Proposed fix: verify all retained slots/custom windows against installed target code, adapt controls if needed and test gestures on iPhone before claiming parity. Static gesture mapping exists but is not a proven control-layout fix. Regression prevention: Phase 4 per-control navigation tests; no switch to another skin or silent feature loss.

## ISSUE-013 — Exact OS and IPA initialization remain unverified

Severity: HIGH. Component: deployment. Evidence: official release is ARM64 21.3 DEB; exact iOS 27.0.1 support not confirmed in consulted primary sources. Profile/data paths are separate from application resources. Fix status: UNRESOLVED until Phase 4 binary/entitlement/signing/install tests. Preferred separate sanitized import needs owner review against the fully preconfigured IPA objective. No first-run bootstrap is implemented. Regression prevention: prohibit runtime-ready claims from static results.

Retrieval failures retained: guessed raw Kodi source URLs returned cache misses; tagged contents API succeeded. GitHub connector rejected tag/discussion listing endpoints; this limited source-parity investigation. No version support inferred from failed requests.

## ISSUE-014 — Host streaming tests denied local sockets

Severity: HIGH. Component: Phase 3 upstream test executor. Fix status: BLOCKED. Reproduction: from the private pinned common-module cache, run `python3 -B -m unittest discover -s tests -v`; 42 tests run, 34 pass, eight stream tests error creating AF_INET sockets with PermissionError/EPERM. Root cause: executor socket restriction, before assertions; not a verified add-on defect. Proposed fix: run unchanged hash-verified suite in an authorized environment allowing loopback sockets. No sandbox bypass or source patch attempted. Evidence: reports/drive-upstream-validation.json. Regression prevention: retain all eight tests and full failure history; successful host results and real-device tests remain separate prerequisites. P3-004 is BLOCKED; P3-005/P3-006 incomplete.

## ISSUE-015 — Text-only connector cannot fetch binary add-on assets

Severity: MEDIUM. Component: upstream acquisition/package completeness. Status: OPEN. Reproduction: fetching a pinned icon blob through GitHub connector returns HTTP 400, UTF-8 text only. Root cause: tool capability limitation. All 97 file identities are recorded; 74 text files were fetched/hash-verified. No missing asset is replaced with invented bytes and no complete distributable ZIP is claimed. Proposed fix: use a permitted binary-capable acquisition path during package preparation and verify pinned hashes before claiming a complete package. Regression prevention: keep download-completeness distinct from source-lock metadata and host tests.

Research retrieval failures retained: guessed Kodi WebDAV wiki URLs were inaccessible. Bridge compatibility is reported as unverified; rclone protocol documentation is not treated as proof of exact iOS behavior. The selected add-on is not classified abandoned based on the stale Kodi catalogue; pinned upstream October 2026 updates are recorded separately.

ISSUE-015 update: COMPLETE for acquisition capability. The generic fetch rejected binary data, but the dedicated file-fetch tool supports explicit base64. Used that supported capability to fetch the remaining 23 files; all 97 pinned upstream files match hashes and sizes. Evidence: reports/drive-source-acquisition.json. First failed attempt retained above. No distributable ZIP or installed/runtime-ready add-on is implied.

ISSUE-014 update: RESOLVED for Phase 3 required host tests by the owner-approved capped Actions job. Run 40940315803 passed all 42 tests at the original source pin, including all eight previously blocked cases. The local socket restriction and failed report remain historical facts; no test was skipped or source changed. Evidence: reports/drive-ci-validation.json and linked job logs.

## ISSUE-016 — Nonfatal upstream cleanup warnings

Severity: MEDIUM (runtime impact unverified). Component: upstream test harness/lifecycle. Status: OPEN, non-blocking to the passing Phase 3 host suite. Evidence: successful CI logs include ResourceWarning for an unclosed stale-connection socket and ignored Source destructor AttributeError from a partially initialized mocked fixture. Tests exit successfully; warnings are retained, not called fixed. Proposed follow-up: inspect lifecycle/resource behavior during real-source comparison and repeated playback/seek/exit on iPhone in Phase 4; fix/retest minimal target or upstream code if reproduced. No upstream source patch or warning suppression was introduced.

Phase 3 closure update: ISSUE-008 is COMPLETE for portable static paths and credential-free Drive configuration only (reports/drive-integration-validation.json); actual media access remains Phase 4. ISSUE-015 also has two complete reproducible upstream-only ZIPs verified outside Git (reports/drive-addon-packages.json). ISSUE-001 remains owner-deferred; ISSUE-003 native availability and ISSUE-012/013 runtime/deployment risks remain unresolved. ISSUE-016 remains open; no warning suppression or unsupported runtime claim. See reports/phase3-validation.json for regression evidence.

## ISSUE-017 — Publication transport truncation

Severity: LOW. Component: local-to-connector content transport. Status: COMPLETE. Reproduction: reading the entire 178,684-character publication JSON through one shell result yielded truncated text and JSON parsing failed before a GitHub mutation. Root cause: shell tool output cap. Fix: transfer bounded 12,000-character chunks, reconstruct and parse the entire payload, then require remote-created tree equality with the local commit tree before updating the branch using an expected-SHA lease. Verification: published integration commit d6ba8c508a9f5981a2ef85bd19f56a045dc9aee2 has tree d53e676a29e47ae1a24fa3c962106816f432befe, equal to local 4a3f04a. Regression prevention: use bounded transport and exact tree comparison for subsequent publications; no force push or history rewrite.

## ISSUE-018 — Local official binary acquisition unavailable

Severity: HIGH. Component: Phase 4 foundation acquisition. Status: IN PROGRESS. Reproduction: HTTPS curl HEAD to the official 21.3 ARM64 DEB exits 6, could not resolve mirrors.kodi.tv. Root cause: local executor DNS/network unavailable. Fix attempted: capped GitHub Actions HTTPS acquisition and static inspection, no sandbox changes. Validation pending actual run. No binary download, checksum or IPA success claimed. Regression prevention: record run outcome and real bytes before completing acquisition.

## ISSUE-019 — Phase 4 prerequisite includes future device behavior

Severity: MEDIUM. Component: roadmap sequencing. Status: OPEN. P4-001 requires actual device behavior before P4-007/008/002 preparation can complete, while installation and runtime proof are explicitly P4-003/005. Owner now assigns device testing to themselves when ready. Preserve the runtime requirement; record host prerequisites separately and do not silently mark P4-001 complete. Dependency/scope reconciliation must be explicit before advancing beyond this prerequisite.

Phase 4 source lookup attempts retained: skin tags collection was rejected by the GitHub connector; exact tag 3.4.8 returned 404. Kodi 21.3-Omega resolves to a3a448d26b8d560a65655dab2cd122994dc4e146. Neither a version label nor a failed tag lookup establishes installed skin/code parity.

ISSUE-018 update: acquisition RESOLVED via run 40951457120 (official HTTPS DEB, static ARM64 inspection). Local DNS remains unavailable. Diagnostic unsigned candidate built successfully in run 40952213893; it does not resolve migration completeness or iOS runtime compatibility. New parser tests cover malformed commands, encryption/platform distinction and signature bounds; unsigned ZIP tests preserve payload, executable mode and symlinks.

## ISSUE-020 — Real generated Fuse source differs from upstream

Severity: HIGH for unverified visual parity. Component: Arctic Fuse 3 view generation. Status: OPEN. Reproduction: compare pinned v3.4.8 tree with isolated verified recovery using scripts/compare_skin_source.py. Evidence: 3,336 exact matches, one changed generated view include and one extra generated skinvariables include (reports/fuse-source-comparison.json). Root cause: installed generated state versus upstream rebuild templates; exact device effect not tested. Proposed fix: preserve both private originals, validate target helper regeneration/retention and compare actual screens before acceptance. No source file changed or silently omitted. Regression prevention: full blob comparison plus owner screen/functional retests.

## ISSUE-021 — Full migration IPA and first-run import not established

Severity: HIGH. Component: deployment. Status: BLOCKED awaiting owner deployment choice and device evidence. Reproduction: diagnostic candidate report declares configuration_bundled=false/addons_added=false. Root cause: source separates app resources and writable profile; a safe automated importer, complete iOS dependency closure and signer compatibility are unproven. Prepared 33-file target and Drive ZIPs remain separate; no functionality is deleted. Proposed fix: owner selects separate first-run import or requires a proven automatic bootstrap; then complete dependency/skin import and actual-device tests. Candidate must not be called the final migrated IPA. Evidence: docs/phase4-source-findings.md, docs/phase4-device-testing.md, reports/unsigned-ipa-candidate.json. Regression prevention: task completion requires real evidence and no bundled-config claims from a foundation-only ZIP.

CI observations retained: pull_request path filters inspect the cumulative PR diff, so later publications also rerun the unchanged capped Drive job. This was previously assumed to be per-commit; no unchanged-source rerun is evidence of new functionality. GitHub warns pinned v4 actions use deprecated Node 20 and runner forces Node 24; observed runs pass. Keep timeout/permissions and inspect failures rather than suppressing warnings.

ISSUE-013 Phase 4 signing evidence: original official DEB main signature carries jailbreak/private entitlements (reports/ios-foundation-entitlements.json). They are not a valid ordinary sideloading entitlement template. Candidate active signatures/entitlement regions are removed; permitted provisioning and actual acceptance remain unverified. Two independent CI builds yielded identical full IPA SHA-256 (reports/ipa-reproducibility.json). No device result inferred.

## ISSUE-022 — Capture generator could overwrite future failure evidence

Severity: MEDIUM. Component: persistent visual tracking. Status: COMPLETE. Reproduction: former roster generator recreated every row with empty evidence on rerun. Root cause: generated checklist did not merge existing review records. Fix: retain status/evidence for unchanged routes, preserve previous versions when a route changes, and keep removed routes pending owner exclusion review. Evidence: scripts/test_visual_roster.py (three regressions); current roster retains all 184 entries and no actual captures are claimed. Regression prevention: same-route failure, changed-route history and removed-route retention tests.

## ISSUE-023 — Enforce isolated IPA staging before writes

Severity: MEDIUM. Component: packaging safety. Status: COMPLETE. Static audit found the builder checked output freshness/outside-repository placement but did not explicitly reject an output nested inside its input app. Fix: validate distinct non-overlapping resolved input/output paths and reject existing output before any writes. Actual hosted paths were already isolated; no source mutation or damaged build occurred. Evidence: scripts/test_unsigned_ipa.py now has seven passing tests, including input-descendant and existing-output rejection. Regression prevention: both staging tests remain mandatory.

## ISSUE-024 — Missing preserved Fuse view-layout input

Severity: HIGH. Component: sanitized layout export. Status: IN PROGRESS. Existing export omitted script.skinvariables/skin.arctic.fuse.3-viewtypes.json even though a generated skin include reflected it. Recovered the input from the verified private backup and validated every content/view pair against real 3.4.8 skin rules; only known noncredential locations are allowed. Evidence: reports/fuse-layout-input-recovery.json. No original source altered. Target generator integration/regeneration and device parity still need tests; do not claim resolved prematurely.

## ISSUE-025 — Phone-local Elementum engine has no upstream iOS artifact

Severity: HIGH. Component: primary playback/native build. Status: BLOCKED. Current release assets/source target tables omit iOS. Stable source shared C entry points exist, but libtorrent/OpenSSL iOS builds, Kodi bridge, signing and lifecycle have not been proven. Local environment has no Go/C++/Xcode SDK tools. Evidence: docs/elementum-ios-port.md and migration/elementum-ios/source-lock.json. Proposed next step: approved capped Mac source compilation probe, then actual dependency/bridge work and owner-device tests. No remote alternative selected; no fake/stub engine created.

## ISSUE-026 — Elementum stable remote-auth debug log exposes values

Severity: HIGH. Component: optional remote client, not selected. Status: OPEN. Pinned v0.1.114 monitor.py logs remote_login/remote_password when configured. No owner values were supplied or used. Remote use would require a source-pinned redaction patch, safe transport/callback review and owner host approval. Native primary path remains separate. Regression prevention: assert no auth-value logging in any future enabled client package.

Additional source lookup failures retained: repository.jurialmunkey root addon.xml returned 404; actual configured omega/zips directories were found through installed public repository metadata. A guessed skinvariables-click filename did not exist; navigation investigation moved to real helper listitem/player code. No behavior inferred from missing files.

ISSUE-024 correction: initial missing-input diagnosis was incorrect. The 76-choice viewtypes JSON already exists in the immutable sanitized snapshot and target. A direct semantic comparison proves the duplicate new validation input was identical; the duplicate is removed, without altering the snapshot. Real helper generation reproduces all 68 baseline expressions (reports/fuse-generation-validation.json). This resolves the data-preservation concern statically; first-run shortcut regeneration and visual equivalence still require device tests. Keep the original misdiagnosis above rather than erasing it.

## ISSUE-027 — First two native workflow events skipped

Severity: LOW. Component: one-shot trigger. Status: COMPLETE for activation. Initial marker add/remove edits produced skipped runs 40975216092/40975216341 and no Mac compilation. Cause: condition was not met; immediate marker removal may have raced evaluation (not proven from skip logs). Keeping the marker until the job was accepted produced exactly one actual Mac job, run 40975489124, then the marker was removed. No skipped event is called a compilation attempt or success. No marker remains armed.

## ISSUE-028 — Approved Mac probe lacks Go

Severity: HIGH. Component: native engine build executor. Status: BLOCKED. Run 40975489124/job 123802357346 reached the actual macOS runner, then exited 2 at the explicit missing-go guard before source checkout/engine compilation. Root cause: proposal assumed an existing Go installation; the runner does not supply one on PATH. Smallest proposed fix: SHA-pinned Go setup with an explicit version, then another capped probe only after owner approval. No native iOS engine was built, no test was suppressed and no automatic second Mac attempt is authorized.

## ISSUE-029 — Reviewed GUI asset exception initially incomplete

Severity: LOW. Component: repository scanner. Status: COMPLETE after retest. Initial clean-baseline regression failed because the exact-hash PNG exception ran after the generic extension check. Fix: exempt only manifest-listed source GUI paths from that extension gate, then enforce exact path/name/hash and private-value checks. Reachable-history scanning permits only those same reviewed image hashes; other binaries/images remain rejected. Evidence: scanner clean-baseline and GUI-tamper regressions; nine actual icon/mask/gradient/placeholder assets were visually reviewed, with no screenshots or personal media. No scan failure was bypassed or file pushed before the fix passed.

ISSUE-029 disposition update: the reviewed-GUI exception passed its clean/tamper regressions, but owner subsequently removed YouTube/Fusion from target scope. The unpublished custom copies and scanner/image exceptions are discarded; the standard binary/image exclusions remain. No private or GUI image was pushed.

## ISSUE-030 — Private staging guard rejected shared temp root

Severity: MEDIUM. Component: offline importer. Status: COMPLETE after retest. Initial 16 fixture tests errored in setup because the guard rejected any ancestor Git metadata; this managed session has /tmp/.git. Fix: ignore only shared system temp/home workspace Git metadata while still rejecting nested project repositories and all known original Kodi/backup paths. Added a nested-project rejection regression; no original profile was mutated by failed tests. Evidence: scripts/test_import_profile.py.

## ISSUE-031 — Generic unittest discovery cannot run two existing command-line suites

Severity: LOW. Component: validation invocation. Status: COMPLETE for invocation fix. Running unittest discovery produced SystemExit errors because test_checks.py invokes unittest at import time and test_drive_runtime.py requires --source-cache. No product failure inferred. Fix: invoke each existing suite as its supported script and pass the verified private Drive source cache explicitly. All 16 suites then pass (117 tests before capture regression addition). Retain failed command in the session evidence. Regression prevention: documented per-script runner; do not use generic discovery for this repository without refactoring those entry points.

ISSUE-028 disposition: owner defers native engine work; missing-Go failure retained in reports/elementum-ios-probe.json. No retry and no compiled engine.

ISSUE-031 test extension: the new non-iOS entrypoint guard regression initially raised NameError because its fixture lacked ROOT. Defined the test root and reran successfully; this was a fixture setup failure, not a Kodi/device test.

## ISSUE-032 — Public source ZIP root assumption stops import build

Severity: MEDIUM. Component: public-source packaging. Status: IN PROGRESS pending actual CI retest. Run 40980673919 passed its host tests/acquisition but failed clean_addon with Unexpected archive root; no complete import artifact produced. Exact offending source was not included in the first traceback, so its layout remains unconfirmed. Fix preparation: locate exactly one manifest matching the pinned ID/version, normalize its archive root, drop only recognized __MACOSX/.DS_Store packaging metadata, reject unknown sibling content, and record source-specific failure metadata. Added versioned-root/metadata and unexpected-sibling regressions. Do not claim the observed failure fixed before hosted retest.

ISSUE-032 test setup note: the successful-normalization fixture initially omitted the required source URL receipt field; added that public fixture field and reran all six builder tests. No source validation was disabled.

ISSUE-032 hosted retest: run 40980888449 passed the earlier root handling, then stopped at script.trakt 3.9.0 with duplicate/case-colliding source ZIP members. New source-only normalization permits duplicate aliases only when decompressed bytes are identical; different content still fails. Final/import ZIP validation remains strict and rejects all duplicate/case aliases. Added strict-import and differing-content regressions, and preserve precise validation errors instead of wrapping them as a generic corrupt ZIP. No complete artifact or phone success claimed.

ISSUE-032 exact diagnosis: run 40981093445 identifies differing script.trakt/resources/language/resource.language.es_mx/strings.po and es_MX/strings.po aliases. Kodi's official Language_support guide requires lowercase language folders (https://kodi.wiki/view/Language_support). Add a Trakt-only translation normalization: keep the existing lowercase variant; rename uppercase-only folders without changing their bytes; record discarded source hashes/provenance. Source-code collisions still block, and final bundle/import duplicate checks stay strict. Added three regression tests for ordering, unique-language preservation and code-collision refusal. Hosted retest pending.

ISSUE-032 next hosted retest: run 40981317944 passed Trakt normalization, then Drive acquisition raised KeyError for .gitattributes. Confirmed both pinned upstream .gitattributes explicitly export-ignore repository metadata/tests; GitHub source archives correctly omit those files. Fix: skip excluded metadata/tests before lookup, verify every retained runtime blob against the source lock, report actual verified payload counts rather than claiming omitted metadata verified. Two new regressions cover allowed metadata absence and required-runtime absence rejection. No missing runtime file is skipped.

## ISSUE-033 — Importer merged add-on setting definitions as private settings

Severity: HIGH. Component: offline apply. Status: FIXED in code; full-bundle hosted retest pending. Static end-to-end audit found the settings.xml suffix check also matched addons/<id>/resources/settings.xml. A new regression reproduced corruption: nested category definitions became an empty settings root. Fix: merge only userdata/addon_data/*/settings.xml and userdata/guisettings.xml; copy add-on source definitions byte-for-byte. All 19 importer regressions pass after the fix. The first successful acquisition artifact from run 40981565041 is superseded and must not be used for import; no owner/device import occurred. Add complete-bundle apply/repeat/restore smoke validation before the replacement artifact is offered.

ISSUE-032 resolution: COMPLETE for host/source packaging. Run 40981957027 completed acquisition, exact-version/dependency/ZIP validation, full apply/repeat/restore and artifact upload. All original failures above remain. Source normalization receipts are in the artifact; no runtime success inferred.

ISSUE-033 resolution: COMPLETE for host importer fix. Run 40981957027 verifies all 7324 actual add-on source files byte-for-byte after apply, repeated apply has zero writes, and clean restore matches all original synthetic-profile hashes. Replacement artifact 12945112472 uses the fixed importer. Actual iPhone import/rollback remains BLOCKED separately.

ISSUE-021 update: separate import is owner-approved and complete host-reviewed kit now exists; actual target profile access, private clean export, installation/enable and runtime acceptance remain BLOCKED. ISSUE-020's two generated Fuse differences are resolved statically by preserved view input and rebuilding stale shortcut output; actual phone generation/visual parity still requires evidence. Retained Trailer controls may depend on the owner-excluded YouTube add-on; those trailers are unsupported in this kit and must not trigger an unreviewed installation.

## ISSUE-034 — Single-IPA bootstrap runtime not yet device verified

Severity: HIGH. Component: automatic first launch. Status: BLOCKED on actual iPhone acceptance; host implementation/build complete. Owner supersedes manual import. Implement optional packaged system service and full addon-manifest registration based on Kodi 21.3 tagged source; journal/backup configuration, preserve private unknown settings, activate via JSON-RPC, set skin via live API, repeat without overwrites, provide recovery script. Test missing/corrupt seeds, missing addon registration, partial writes, API failures, symlinks, clean recovery and immutable input app. Device execution, signing, rendering and Drive remain pending; do not infer runtime success from produced IPA. Source lookup for ServiceAddonManager.cpp returned missing; actual implementation is xbmc/addons/Service.cpp, reviewed directly.

## ISSUE-035 — Skin API acceptance is not proof of confirmed skin loading

Severity: HIGH. Component: bootstrap completion. Status: FIXED in implementation; device verification pending. Kodi's tagged ApplicationSkinHandling.cpp/h shows Settings.SetSettingValue queues ReloadSkin(confirm), whose normal ten-second confirmation can revert the skin. Initial host implementation marked completion immediately on API acceptance, so the first built IPA is superseded. Fix: runtime waits for actual xbmc.getSkinDir() == skin.arctic.fuse.3 and no active Yes/No dialog before completing, with timeout/recovery on refusal/load failure/abort. Add rejection regression. Do not automate or accept consent dialogs on the owner's behalf. The standard Kodi Keep Skin confirmation may require one tap on first launch; no manual import/file transfer is involved. SettingsOperations.cpp confirms live SetValue does not itself call Save; persistence through real background/restart remains an explicit device test, not inferred from host fixtures.

## ISSUE-036 — Mutable skin generators cannot target the signed app bundle

Severity: HIGH. Component: Fuse/skinvariables startup. Status: BLOCKED on device testing; replacement IPA build/host validation complete. Actual viewtypes.make_xmlfile delegates to jurialmunkey.futils.write_skinfile and generates includes in the selected skin directory. Signed app resources are not a safe writable target. Fix: package original sources, automatically stage both skins into special://home/addons on first launch, verify copied tree hashes, invoke Kodi UpdateLocalAddons and verify loaded addon paths before activation. Tagged AddonManager.cpp scans home last and replaces equal-version system entries; no version spoofing or database writes needed. Existing same-version writable skins are preserved rather than overwritten; conflicts stop for review. Runtime-generated files stay in the sandbox. Recovery restores configuration/Estuary while retaining the inactive skin installation as a package cache; no live skin-code deletion. No manual owner file copy/import. Earlier IPA candidates superseded.

ISSUE-034/035/036 final host resolution: run 41058684326 (source 0b169c6622031d4ca4ccdbbff6f4ef8d3523223a) built and uploaded the replacement full IPA. 149 tests/19 suites pass; source/seed bytes, dependency closure, ZIP integrity and all 151 ARM64 images validate. Mutable skin staging, Kodi rescan/path checks, loaded-skin confirmation/timeout and recovery are implemented/tested on host. These issues are COMPLETE for host deliverables and AWAITING DEVICE TESTING for actual iPhone behavior; no runtime compatibility, persistence or recovery evidence invented. Earlier bundled IPA candidates remain superseded.

## ISSUE-037 — Verified owner-reported Fuse navigation/setup failure

Severity: CRITICAL for iPhone usability. Status: IN PROGRESS; revised host-tested IPA pending. Evidence: reports/owner-fuse-navigation-failure.json, screenshot hash only (raw image kept private). Owner reports customized app launches, manually selected Fuse in Interface, no Keep Skin prompt, no menu even with two-finger-right swipe, and only No Results screen. This is failed skin validation, not successful navigation/playback. No phone journal/network trace is available.

Source-confirmed defect: Kodi 21.3 system/settings/darwin_ios.xml marks input.enablemouse invisible; SettingsOperations.cpp rejects invisible settings in GetSettingValue. Old bootstrap treated that API rejection as fatal and rolled back before skin activation. A new regression reproduces exactly Unknown GUI setting: input.enablemouse. Another regression proves a prior recovered FAILED marker prevented retry. Those failures are retained here. This strongly explains the manual selection/rollback path but is not asserted as the exclusive phone failure without its journal.

Structural contributors: old Home depends on generated hub controls/default focus 300/400, snapshot disables Home submenu and permits first-widget focus, and no permanent widget-independent settings/recovery strip existed. Local in-progress playlists and videodb routes are retained while personal media DB is intentionally absent; empty local widgets are expected without a populated library, but the image alone cannot diagnose authentication/network/helper errors. Screenshot On Deck labels do not by themselves prove the original shortcut generation completed.

Fixes: remove/skip the iOS-hidden preference; preserve failed journal in private history and retry once only for a changed seed revision; keep bootstrap as a required packaged system service so repair runs even if an earlier optional service is disabled; apply backed-up, idempotent navigation upgrades to existing writable skins even with COMPLETE markers. Inline large percent-width controls (Back/Home/Browse/Settings/Drive/Recovery) in 32 major non-dialog windows; keep dialogs/fullscreen playback unchanged. Focus safe Settings on hub entry, enable submenu, prevent first-empty-widget focus. Add native static navigation/recovery menu, source-backed rebuild actions, private metadata diagnostics, stock hit-tested long press, pan, two-finger navigation/back/page gestures and three-finger Settings. Sync saved preferences to loaded skin through supported setters/readback so old live settings do not overwrite the seed on reload. Pinned Settings.SetSkinSettingValue returns assigned values (including false/string), so verify readback rather than requiring literal True. Standard builtin fallback registers unknown skin settings; no direct database changes. No permanent Estuary substitution.

Validation: reports/ios-navigation-tests.json, reports/ios-navigation-audit.json; complete verified-copy XML patch audit (32 windows, second pass zero changes), corruption/collision/empty-state/focus/geometry/upgrade/live-setting regressions. Before fixes, hidden-mouse and recovered-marker regressions failed; after fixes they pass. Physical touch, alignment, helper generation and recovery remain AWAITING DEVICE TESTING after rebuild.

Simulator: no local xcodebuild/xcrun, no configured remote Mac simulator/runtime; tagged Kodi 21.3 README.iOS.md explicitly says simulator builds unsupported by that recipe. Historical capped Mac engine probe is not simulator infrastructure. No simulator build/run or screenshots claimed and no new Mac job launched.

## ISSUE-038 — Broad navigation patch included filename-defined dialogs

Severity: HIGH if shipped. Status: COMPLETE on host; no broad candidate IPA was published. Initial static audit found 76 windows matched by root type alone, including DialogKeyboard, Pointer and OSD files because Kodi identifies many dialogs by filename without type=dialog. Fix: explicit major-window/hub allowlist; preserve dialogs, pointer, playback/OSD, calibration, screensavers and script windows. Added untyped dialog/pointer/OSD regression cases. Final XML audit reports the reduced count and second-pass zero changes. Earlier 76-window candidate is discarded, not counted as UI success.

ISSUE-037 portability audit: canonicalize trusted Kodi VFS profile/home roots before checking child symlinks, and require profile within app home. Platform-level path aliases must not be mistaken for an owner skin symlink; child/file symlink rejection remains. No actual iPhone root path is available or inferred from the screenshot.

ISSUE-037 live-setting source audit correction: pinned Skin.cpp GetSkinSetting uses m_settings populated during LoadSettings, while TranslateString/TranslateBool can create entries only in runtime string/bool indexes. Therefore a newly created builtin setting is not reliably visible in JSON-RPC's lookup index before reload. Repair readback now uses native Skin.String/Skin.HasSetting for the running skin (registered API values still accepted), with standard builtins for unknown entries and Reset for empty strings. Added a regression with a deliberately stale JSON index, false booleans and comma-containing strings. Earlier unpublished Touch-r1 candidate is superseded; no device validation claimed.

ISSUE-037 Touch-r1 host/build result: run 41068166024 SUCCESS; artifact 12983492116 contains the revised IPA with SHA-256 9c72b195494924fddfa67f24627546ea59f64efe0f04b373647d907e9034db84. Source is 91ed4dd79d5637f57f2ae03fadc6cee4171fca06. 165 host tests/20 suites pass; 32 major-window patches, 31 seeds, dependency/source/ZIP/native checks pass. Status: BLOCKED on physical iPhone retest. The prior verified device failure is not marked fixed; no phone result, simulator or screenshot was fabricated. Prior IPA retained as rollback.

## ISSUE-039 — GitHub branch-reference API failed while publishing final evidence

Severity: LOW. Component: publication connector. Status: COMPLETE via supported fallback. Two update_ref calls returned internal GitHub GraphQL errors at 2026-10-30T14:24 UTC; read-back confirmed the branch remained unchanged. Root cause is external/unknown, not presumed permission denial. Preserved the local evidence commit. Published the same reviewed files sequentially through the GitHub contents API, retaining both histories and avoiding force-push. Artifact/code publication had already succeeded; no build failure or lost owner work. Verify final remote/local trees before claiming success.

## ISSUE-040 — Device log: Fuse reload/reversion and helper startup failure

Severity: CRITICAL. Status: OPEN; diagnosis recorded, no new fix/device success claimed. Owner-provided 783-line launch log is kept private; sanitized timeline/hash in reports/owner-touch-r1-launch-log.json. At 07:41:47 Fuse loads from writable skin copy, generated shortcut include is missing and Home widget includes are invalid. Fuse reloads at 07:41:48.023, then Estuary loads at .185. At .316/.326 queued skinvariables actions cannot parse splash/build-template JSON through special://skin. Bootstrap reports only RuntimeError at 07:42:07, without message/traceback. Skin-switch/confirmation/reload racing is consistent with this ordering; exact exception cause and on-phone JSON contents remain unverified. Do not treat JSONDecodeError alone as proof that bundled JSON is malformed. Next diagnosis/fix must serialize skin activation and helper generation, prevent early relative-path reads against the wrong skin, and improve sanitized bootstrap exception evidence. Fresh settings/default creation and Bonjour errors are separate observations, not proven root causes.

ISSUE-040 repair candidate (Touch-r2): guard Fuse Home/hub helper onloads and reload alarms during activation; preserve Kodi's owner-controlled Keep Skin dialog. Explicitly run real pinned skinvariables view generation then shortcut generation with supported no_reload=true; require newly written, valid required includes before one final reload and completion. Wrong-skin changes, cancellation, malformed inputs, stale/partial outputs and bounded timeouts fail visibly. Existing completed profiles receive one backed-up navigation repair per revision without resetting their preferences. Sanitized failure evidence now records stage, exception class and basename/line/function frames without exception messages, locals or account paths. Exact prior failure remains a race hypothesis, not proven on-device. Status: IN PROGRESS pending host/build and physical retest.

Validation invocation failure: the aggregate runner initially invoked test_drive_runtime.py without its required --source-cache argument. This was a test invocation error, not playback failure. Reran with the isolated pinned public Drive source cache: all 9 tests PASS. Future aggregate invocation supplies that argument. Raw owner log stays outside GitHub.

ISSUE-040 Touch-r2 result: host regression suite 174/21 PASS; build run 41078491846/job 124140996253 SUCCESS; artifact 12987708727 uploaded, source ea4d224bb3e5b762379b27df66031a4202da13b5. Inner IPA SHA-256 d67b59e286206c5a1b7abaee07d11720de87e2967c28182754c4da3594b7006e. Archive/source/dependency/seed/native checks pass. Status: BLOCKED ON OWNER IPHONE RETEST, not resolved on-device. Prior failure and all 184 capture requirements retained.

## ISSUE-041 — Touch-r2 phone review: inert tabs, forced focus, covering bar, Drive hang

Severity: CRITICAL for iPhone usability. Status: FIXED ON HOST (Touch-r3); awaiting iPhone retest.

Root causes, verified against pinned Arctic Fuse 3.4.8 and Kodi 21.3 source:
- Header tabs/search/gear are drawn in modeless dialog 1182; Kodi's HandleAction only routes input to modal dialogs and the active window, so taps on them were never delivered. Fuse switches hubs through off-screen button 300 (left/right only).
- r2 forced `defaultcontrol always=98104` and `SetFocus(98104)` on every hub, so the bar's Settings button stole focus from Fuse.
- r2's fixed bar covered widget rows; Browse and Recovery opened the same menu.
- Fuse clears `HomeSwitcher.IsVisible` when a widget gains focus, hiding the header with no touch way back.
- `script.module.clouddrive.common` calls `urlopen` with no timeout, so a stalled sign-in connection stays on "Connecting with server" indefinitely.

Fixes (navigation revision r3): transparent tap targets in each hub window mirroring the header geometry (tabs, search, right-side hub icons, gear); disabled spacers so they cannot take touches; bar and forced focus removed from existing installs; header kept visible on iOS only; Google Drive and the navigation/recovery menu added to the gear menu (and the mislabelled "Quit" entry that opened Settings relabelled); phone-loadable widgets ordered before library-only ones and untouched library spotlights pointed at TMDb, once per revision with backups; Drive request timeout patched at IPA build time. Library/Trakt widgets remain empty until media or Trakt sign-in exist. Safe-area borders come from Kodi core, not this project.

## ISSUE-042 — Touch-r3 phone review: no Back, dimmed un-tappable Home, Drive TLS failure

Severity: CRITICAL. Status: FIXED ON HOST (Touch-r4); awaiting iPhone retest.
- No way out of Drive/Settings/library windows without a remote Back. Fix: visible Back and Home buttons (98300) in every major non-hub window on iOS.
- Scrolling up on Home dimmed the screen and blocked taps: Fuse's Up/Left/Info actions open submenu 1181 or bumper 1180, modal dialogs that swallow input. Fix: those `ActivateWindow(1180/1181)` actions are disabled on iOS in Includes_Home/Hubs/Actions/Search.
- Hero showed "No Results": empty Trakt rows sat first. Fix: rows needing a Trakt sign-in now follow open TMDb rows.
- Drive sign-in failed with `[SSL] unknown error (_ssl.c:1006)` while TMDb Helper (certifi CA bundle) works. Fix: the packaged Cloud Drive Common module uses certifi's CA bundle for sign-in, API and streaming connections, and depends on script.module.certifi. Not yet verified on device; if it still fails, the next step is a Kodi debug log.
- Remaining black/purple bars are Kodi's iPhone safe-area insets (XBMCController guiInsets); reduce them with Settings → System → Display → Video calibration.

## ISSUE-043 — Touch-r4 phone review: purple bars, no vertical swipe, header lost on poster focus, Drive TLS

Severity: HIGH. Status: FIXED ON HOST (Touch-r5); awaiting iPhone retest.
- Purple/brown bars: Fuse's Background_Blur_Quadrants draws a 200% image anchored top-right, and rows spill past 1080; Kodi does not clip to the safe-area canvas. Fix: a black frame (98400) outside the 1920x1080 canvas, last in every window/dialog, iOS only. Window-level animations in Fuse are fades only, so the frame never sweeps over content.
- Vertical swipes did nothing over posters: every horizontal row returns PAN_HORIZONTAL to GESTURE_NOTIFY and grabs the whole gesture, so grouplist 602 never scrolls. Fix: one-finger swipe up/down maps to Down/Up (row-by-row, using Fuse's smooth grouplist scroll).
- Header vanished and art zoomed when a poster was focused: rows generated on the device from shortcuts/generator/data/parts/*.xmltemplate clear HomeSwitcher.IsVisible, and Background_Main_Zoomer zooms fanart to 150%. Fix: templates patched like the includes; zoom disabled on iOS.
- Drive still failed with `[SSL] unknown error` using certifi. Fix: requests step through certifi, TLS 1.2 only, then Kodi's own curl transport, keeping the first that works. Added "Google Drive network diagnostics" to the iPhone menu (versions, DNS families and per-transport results for the sign-in server, Google API and TMDb; no bodies or account data) to pin down the root cause if it persists.

## ISSUE-044 — Touch-r5: black block over the right of every screen; Back/Home misplaced; no swipe after tapping a tab

Severity: CRITICAL (Settings unreachable). Status: FIXED ON HOST (Touch-r6), verified by rendering the patched skin in desktop Kodi 20 under Xvfb at the iPhone's 2.17:1 aspect with iOS conditions forced on.
- Root cause: Kodi keeps pixels square, so on a 2.17:1 screen the 1080-high skin canvas is ~2350 units wide, not 1920. The frame's right piece at a fixed left=1920 covered the right ~18% (clock, gear, menus). Reproduced in the rig, then confirmed fixed: every frame piece is now anchored outside an edge with left/right/top/bottom=-1000.
- Back/Home used a fixed left=1380 and overlapped the clock; now anchored bottom-right (right 60, bottom 24), clicked in the rig and returns to the previous window.
- After a tapped tab kept focus, Down (one-finger swipe up) did nothing; header tap targets now use Fuse's Hub_Action_Down. Verified in the rig that Down moves into the rows and the header stays.
- Rig limits: no touch gestures, iOS safe areas, TMDb network or Drive; those still need the phone.

## ISSUE-045 — Owner requests: calibration reset, in-app updates

Status: IMPLEMENTED ON HOST (Touch-r7); awaiting iPhone retest.
- Screen calibration: Kodi has no overscan API. On first start after the update, if guisettings.xml records a non-default overscan, the bootstrap opens Kodi's calibration window, triggers Kodi's own reset (its Yes/No confirmation) and leaves the window so Kodi saves it. Runs once; also available as "Reset screen calibration" in the iPhone menu. The default (reset) calibration is correct for iPhone: Kodi already keeps the GUI inside the safe areas.
- Updates: each IPA records its CI run number (build.json). "Check for updates" (gear menu, iPhone menu, add-on settings) reads this repository's build-N prereleases through Kodi's curl, downloads the newer .ipa into Documents/Kodi Updates (visible in the Files app) for the sideloader to install, and a quiet check runs at startup (toggle in settings). While the repository is private, a read-only GitHub token must be entered in the bootstrap add-on settings.
- Local rig limits: Kodi 20 from Ubuntu segfaults inside Python 3.12 (PyObject_GC_UnTrack) for Python add-ons, so these Python flows are unit-tested only; XML/layout checks in the rig remain valid.

## ISSUE-046 — Owner decision: Deck-style player choice

Status: IMPLEMENTED ON HOST (Touch-r8). Owner wants tapping to behave like the Deck: a movie or episode asks "How would you like to watch?" listing players (Elementum, Umbrella once ported); a TV show opens its seasons. The chooser now lists Elementum (unavailable until a native engine exists), Umbrella (offered automatically when the add-on and a TMDb Helper Umbrella player are installed; otherwise "coming soon"), local files and Google Drive. TV shows no longer detour through a watch-options folder; old plugin:// links still work. Because the watch-options add-on is part of the import bundle, the IPA step now pins to the bundle SHA-256 reported by the same CI run (built from pinned, hash-checked sources) instead of a hardcoded value.

## ISSUE-047 — Umbrella installed by the owner should appear in the player choice

Status: IMPLEMENTED ON HOST (Touch-r9). Umbrella stays unbundled (inventory exclusion unchanged). The bootstrap now carries the Deck's TMDb Helper Umbrella player (template URLs only, no account data) and copies it into addon_data/plugin.video.themoviedb.helper/players/ at startup only when plugin.video.umbrella is installed, never over an existing owner file. The chooser then lists "Umbrella" as a working option.

## ISSUE-048 — r9: scrolling in menus, Drive "unable to retrieve a pin", Drive title search

Status: FIXED ON HOST (Touch-r9); rig-verified where noted.
- Scrolling: the global one-finger swipe→Up/Down sent an extra focus move after a native flick; at a list's top this pushed focus out of the list, so later swipes went elsewhere. Row swipes now apply only to Home, the hub windows (11101–11109), Search and the video info page; every other list uses native drag scrolling.
- Drive sign-in: root cause found in the Kodi 21.3 rig with a local stand-in for the sign-in server. Kodi sent the POST correctly and the server replied, but xbmcvfs.File.readBytes() returns nothing when a response has no Content-Length (Kodi clamps the read to GetLength()==0). The fallback now copies the response to a temp file (xbmcvfs.copy reads to EOF) and reports a real error when the request fails. Same fix in the updater's release check and the network diagnostic. Verified in the rig: PIN JSON, 202 polling, IP, unreachable-host error, and the updater reading this repository's releases.
- Watch menu: "Search Google Drive for <title>" opens Drive's search on the first signed-in drive with the title filled in (packaged Drive module patched to accept a query and no drive id); "Browse Google Drive" remains.
- Home stutter: not changed without measurements; TMDb hosts are blocked in the build environment.

## ISSUE-049 — Rows unreachable while the spotlight's big info is shown
Status: FIXED ON HOST (navigation r9); rig-verified.
- With the spotlight's Play / More Information row focused, Fuse fills the screen with the hero info and pushes the poster rows to the bottom edge. A slow drag over the info text reaches no list, so only a quick flick moved focus. Hub windows now carry a transparent touch area over the hero info, shown only while the spotlight has focus; any touch there moves focus to the rows (Fuse's own Hub_Action_Widgets), which slide back up and scroll natively. Verified in the Kodi 21.3 rig: focus moved from Play to the first row and nothing opened.

## ISSUE-050 — Elementum on iPhone (r10)
Status: BUILT AND BUNDLED ON HOST; DEVICE TEST PENDING.
- iOS apps cannot start a second program, so the pinned Elementum engine (cdab7e2, libtorrent RC_1_1 760f948) is built on macOS CI as `elementum.framework` (arm64, iOS 14+, only system libraries) by `migration/elementum-ios/build-ios-engine.sh`, published once per engine tag and pinned by sha256 in `migration/elementum-ios/source-lock.json`.
- The IPA build adds the pinned Elementum 0.1.114 client, Elementum Burst 0.0.99 (the Deck's search providers; pure Python) and kodi-six/future (official repo-scripts, git-tree-verified), puts the framework in `Kodi.app/Frameworks`, and patches the add-on's existing library mode: on iOS it loads the framework in-process with ctypes, keeps its profile and log in Elementum's add-on data, and skips the ELF/PE platform probes (removed from the bundle).
- First start sets Elementum's download folder to `Documents/Elementum Downloads` (visible in the Files app) unless one is already set. The watch menu offers Elementum through TMDb Helper's `ios.elementum.json` player, installed once Elementum is present.
- Untested on a device: Go runtime start-up inside Kodi, Kodi's JSON-RPC on 9090, sideloader re-signing of the nested framework, and which Burst providers answer from the phone's network.

## ISSUE-051 — Search field opened a hub instead of the keyboard
Status: FIXED ON HOST (navigation r10); rig-verified.
- On the Search screen Fuse draws its text field where the hub tabs are, and the touch header's invisible tab targets sat over it, so a tap on the field switched hubs (rig: it opened Movies). The tab and search targets now hide on Search; a tap reaches Fuse's edit control, which opens Kodi's text input (on iPhone, the native keyboard; with a hardware keyboard attached, Kodi's dialog accepts typing). Search also gets the Back/Home pair, since its tab row is no longer tappable.

## ISSUE-052 — Elementum engine thread never started on iPhone
Status: FIXED ON HOST; device test pending.
- Debug log from the phone (build-40): Elementum's service started its JSON-RPC thread, but its engine thread is created only when the platform can fork, and the iOS patch (correctly) reports that it cannot, so no engine ever ran and every Elementum request got no answer from 127.0.0.1:65220. The service now also starts the engine thread on iOS, where it loads the framework in-process.

## ISSUE-054 — Engine stops itself inside Kodi ("Parent shut down")
Status: FIXED IN ENGINE BUILD r2; device test pending.
- build-42's safety net captured the engine log: the engine started (libtorrent session, HTTP server on 65220, TMDB key check), then logged "Parent shut down, shutting down too...". It watches for its parent process to become pid 1; inside Kodi on iOS the parent of the process is launchd (pid 1), so the watch fired immediately, and the shutdown inside the host process ended Kodi. The iOS engine build now skips the parent watch in shared-library mode (`migration/elementum-ios/build-ios-engine.sh`), published as framework tag `elementum-engine-cdab7e2-r2`.
- The same log showed Elementum's download folder still pointing at a previous install's data container (iOS moves it on reinstall). The setup add-on now follows a folder it set earlier to the current path, leaving an owner-chosen folder alone.

## ISSUE-055 — Umbrella "no providers"; Drive sign-in error 1010 on a workers.dev server
Status: FIXED ON HOST (not yet released); device test pending.
- Umbrella finds sources through an external scraper module. The Deck used CocoScrapers 1.0.45 (and had ResolveURL 5.1.212); neither was on the phone. Both are now pinned by sha256 to their publishers' repositories. ResolveURL ships inside the app. Umbrella imports its scraper module only from `special://home/addons`, so CocoScrapers ships in the setup add-on's payload and is copied into the writable add-ons folder at first start (never over an existing copy), enabled, and Umbrella is pointed at it unless the owner already chose a module. Debrid accounts still need signing in on the phone.
- A self-hosted sign-in server on a free `*.workers.dev` address answered the add-on with Cloudflare error 1010: the Browser Integrity Check can't be turned off there, and it rejects the add-on's non-browser user agent (the /ip probe sent none). The sign-in requests now send a browser-style user agent that still names the add-on, Kodi and Python versions. If 1010 persists, the fallback is a custom domain on Cloudflare with the check turned off (the sign-in server's SETUP.md).
- Also from the Deck, pinned to their publishers: repository.jurialmunkey 3.4 and repository.cocoscrapers 1.0.0 (updates), plugin.program.autocompletion 2.1.2 + script.module.autocompletion 2.1.1 (search suggestions) and script.module.inputstreamhelper 0.8.6, the last three from Kodi's official repo-plugins/repo-scripts trees (git-tree-verified). YouTube stays out at the owner's request.

## ISSUE-056 — AirPlay button
Status: BUILT ON HOST; device test pending.
- Kodi's skin cannot draw Apple's AirPlay control, so `migration/airplay-ios/build-airplay.sh` builds KodiAirPlay.framework (an AVRoutePickerView, the same "AirPlay & Bluetooth devices" sheet as Control Center) on macOS CI, published once per tag and pinned in `migration/airplay-ios/source-lock.json`. The setup add-on loads it with ctypes and shows the button in the top-right corner while video or music plays full screen (setting: Playback › Show the AirPlay button); the iPhone recovery menu has "AirPlay & Bluetooth devices" to open the sheet any time.
- The route picker sends audio to AirPlay speakers and TVs. Kodi draws video with OpenGL, not AVPlayer, so video on a TV goes through Screen Mirroring (Control Center), where Kodi shows full-screen on the TV.
- Changed at the owner's request (audio + video, phone free, Roku as the main TV): the video controls get a top-right **Play on TV** button. It finds a Roku on the phone's Wi-Fi (asking each address of the /24 on port 8060, since iOS blocks multicast discovery for sideloaded apps), remembers it, and sends the playing link to Roku's built-in "Play on Roku" receiver through the External Control Protocol. The Roku then streams straight from the internet (MKV included), and Kodi on the phone stops. A link served by Elementum on the phone is rewritten to the phone's Wi-Fi address and needs Kodi kept open. Apple's AirPlay button stays available for audio (gear menu; optional button during playback, off by default).

## ISSUE-057 — Drive sign-in still 403 (Cloudflare 1010) on the owner's workers.dev server
Status: FIXED ON HOST; verified against the owner's server up to the Google step.
- Tested from the build environment against the owner's sign-in server: only requests with Python's default "Python-urllib" user agent get 403 / error 1010; the add-on's own user agent passes. The sign-in screen's first request (`GET /ip`, in ui/signin.py and ui/addon.py) is sent with no headers, so it carried the default agent and failed before a code was ever requested. The packaged Drive module now gives every request a user agent when none is set. With it, the full sequence answers correctly from the owner's server: /ip 200, POST /pin 200 (code issued), /ip probe 200, code poll 202 (waiting for the browser).

## ISSUE-058 — Play on TV for any TV on the Wi-Fi
Status: BUILT ON HOST; device test pending.
- The video controls' Play on TV button now finds Rokus (ECP, port 8060), Chromecast / Google TV (name from port 8008, Cast protocol on 8009 with the Default Media Receiver) and DLNA/UPnP smart TVs (unicast M-SEARCH to each address, AVTransport Stop / SetAVTransportURI / Play with DIDL-Lite metadata), all probed together, and lists them with Apple TV / AirPlay. Roku, smart TVs and Chromecast stream the link themselves (phone free; Elementum links use the phone's Wi-Fi address). AirPlay opens Apple's player with external playback and the AirPlay sheet (KodiAirPlay.framework r2, `kodi_airplay_play`): real AirPlay video with audio for MP4/MOV/HLS; MKV is flagged as likely to fail there.
- Verified on host: protocol units (DLNA description and SOAP, SSDP parsing, Cast message encoding and a simulated Chromecast LOAD exchange) and a DLNA run over HTTP against a local stand-in renderer.
- Downloads (owner: Umbrella streams only; Elementum should ask): Elementum writes what plays to files and asks afterwards (keep downloading? / delete the files?); kept videos are moved into Documents/Kodi Downloads/Movies or TV Shows, deleted ones leave nothing. Umbrella is set back to streaming only where an earlier test build had pointed it at those folders.

## ISSUE-059 — Kept Elementum videos go to Google Drive
Status: BUILT ON HOST; needs the drive.file sign-in (deploy workflow) and a device test.
- The owner wants kept downloads in Google Drive, not on the phone. The Drive sign-in only had drive.readonly, so `.github/workflows/signin-server.yml` redeploys the owner's sign-in Worker (pinned cguZZman/signin-server, run from GitHub on the phone) asking for drive.readonly plus drive.file, which reaches only files this app creates. Credentials come from repository secrets; the Google client secret stays on the Worker.
- `driveupload.py` (setup add-on, background thread, idle only, never during video playback) uploads finished videos from Kodi Downloads/Movies and TV Shows to Google Drive › Kodi Downloads › Movies / TV Shows › <show> with Drive's resumable protocol (16 MiB pieces; an interrupted upload resumes from Drive's confirmed offset, also after a restart), using the Google Drive add-on's tokens, refreshed through the owner's sign-in server. The phone copy is removed only when Drive reports the same size (setting). Verified on host against a stand-in Drive server: folder reuse, apostrophes in names, an upload interrupted by server errors and resumed byte-exact, phone copies and empty folders removed, partial and non-video files left alone.

## ISSUE-060 — Elementum showed its plain link list instead of the Deck's "Choose a version" page
Status: PORTED ON HOST; rig-verified; held for the UI update (not pushed to the build branch).
- On the Deck, Elementum's `rpc.py` `Dialog_Select_Large` hands the link list to `deck_picker.py`: a quality choice (only qualities present, or "Show all"), then the five best different links in that quality on `DeckSourceSelect.xml` with the title's poster, background, year/runtime and plot. Those files existed only on the Deck; the owner sent the Deck Keeper snapshot. They are now in `migration/deck-picker/` unchanged, installed into the bundled Elementum with the same `rpc.py` edit; the two full-screen background layers reach the right edge on the phone's wider canvas. The watch menu leaves the title's details on the Home window, as the Deck's Sources chooser did.
- Verified: the picker parses the 9 streams the phone listed (owner's screenshot) and offers "1080p Full HD — 8 versions" / "720p HD"; its top-5 choice maps back to Elementum's original index; cancel and "Show all" fall back to Elementum's own dialog. Rendered in the Kodi 21.3 rig at the phone's proportions.
## ISSUE-060 — r11: portrait mode (owner design "layout A")

Status: IMPLEMENTED ON HOST; rig-verified layout; native build in CI; awaiting iPhone test. Details: docs/portrait/README.md.
- Kodi 21.3 iOS cannot rotate by configuration: `XBMCController` returns a landscape-only mask, `WinSystemIOS` caches the first screen size forever, and nothing resizes the GL framebuffer or safe-area insets. Patching only the mask would leave a clipped landscape picture with misplaced taps. Fix: `migration/ios-portrait/kodi-21.3-portrait.patch` (rotation handler that resizes the framebuffer, resets the cached size, rebuilds RES_DESKTOP and insets on Kodi's thread; fullscreen video stays landscape), built on macOS by `.github/workflows/kodi-ios-portrait.yml`. Only the main executable is swapped in, after checking it loads the same libraries as the official one.
- Found in the rig: a grouplist passes taps only to children that are fully on screen (`CGUIControlGroupList::IsControlOnScreen`), so a poster row partly under the tab bar ignored taps. The same patch lets partly visible rows take taps inside the list's own area.
- Skin: Kodi picks the closest `<res>` folder, but loads includes/fonts once per skin load, so the bootstrap reloads the skin after a rotation settles. Fuse gets a generated `portrait` folder (1080x2090 = square pixels in the 16 Pro's portrait safe area): Home/TV/Movies/Downloads hubs (hero card, Fuse widget rows, bottom tab bar), show page (season chips + episodes), info page, centred select dialog (watch chooser) and More menu; every other window is the landscape window shrunk into the middle (taps verified).
- Rig bug fixed before shipping: a loop variable overwrote the window name, giving every shrunk dialog a full black background (black screens behind notifications).
- Owner change: Google Drive rows removed from "How would you like to watch?" (Elementum will play Drive sources itself).
- Limits: rig has no touch gestures, safe areas or rotation; rotation and the native build need the phone.
- r3 (owner review, "Netflix and Apple Home had a baby"): Apple TV app look (large titles, full-bleed hero, frosted floating tab bar
  Home · Movies · TV · Library · Search, no Drive tab), Library (Movies / TV Shows → poster grid), Search (field + category tiles),
  iOS-style long-press menu (title card + icon rows), Continue Watching first on Home (movies and episodes mixed), TV (episodes)
  and Movies (movies). Kodi's library rarely knows phone playback (TMDb Helper/Elementum), so the watch chooser records what it
  starts and the bootstrap service saves progress; `plugin.video.kodi.ios.watch/?action=continue` lists it with library
  in-progress items. Kodi does not pass Home's focused item to the context menu, so the service publishes it as Portrait.Item.*.
  Rig findings fixed: page lists end above the tab bar (focused rows could hide under it), 4-px gradient textures stretched badly,
  `String.IsEqual` cannot compare two infolabels, `colordiffuse="00000000"` means "untinted".
- r4 (owner request): real Liquid Glass tab bar. The web/SwiftUI "liquid glass" projects cannot run in Kodi's OpenGL skin,
  which can neither blur nor refract what lies behind a control. `migration/glassbar-ios` builds KodiGlassBar.framework, a
  native bar using Apple's UIGlassEffect (iOS 26; frosted material before), with a glass lens that follows the finger and
  springs to the chosen tab. The bootstrap loads it like the AirPlay button, shows it on the five tab pages in portrait when no
  dialog is open, marks the page and runs tapped tabs; the skin hides its own bar meanwhile. Not testable in the Linux rig.

## ISSUE-061 — r11 portrait merged with the Deck picker
Status: MERGED ON HOST; device test pending.
- `feature/ios-portrait` (layout A: rotation-aware Kodi executable `kodi-ios-portrait-r1`, Liquid Glass tab bar `kodi-glassbar-r1`, portrait Fuse windows, Continue Watching) is merged with the Deck "Choose a version" page and the drive.file sign-in deploy. The watch chooser keeps both sides: Continue Watching records the title it starts, and an Elementum choice leaves the title's details for the Deck page. Both pinned portrait downloads were fetched and verified on host before the build.

## ISSUE-062 — Portrait: Kodi drew a squashed landscape picture when started upright (build-74)
Status: FIXED IN PATCH; executable rebuild (kodi-ios-portrait-r2) pending, then pin.
- Phone log: the screen mode was 1206x2622 but Kodi started at 2622x1206 and never logged a rotation. Kodi creates its GL view once in loadView from the landscape frame it starts with, and the view does not autoresize; the patch only re-read the size in viewWillTransitionToSize, which iOS does not call when the app simply launches in portrait. The patch now also handles viewDidLayoutSubviews: whenever the GL view's size differs from the controller view's, it resizes the view and framebuffer and rebuilds Kodi's desktop resolution (same path as a rotation). The IPA keeps the r1 executable until r2 is built and pinned.

## ISSUE-063 — Pop-ups covered the portrait screen and were lost; owner wants them in the bell
Status: BUILT; Kodi app r10 compiled and pinned (r9 superseded, not pinned); IPA with r10 pending; device test pending.
- Owner screenshots (build-101): "Update available" and "TMDbHelper: Trakt authorized" pop-ups drawn as the landscape notification shrunk into portrait, cut off at the right and covering the Info button. Owner wants every notification kept in the bell under General, so failures at startup can be seen later, and chose "bell only, no pop-ups".
- Root cause: Kodi has no Python hook for other add-ons' toasts (`CGUIDialogKaiToast::AddToQueue` is internal), so the bell only knew the app's own messages.
- Fix: Kodi app r9 (`kodi-21.3-portrait.patch`, GUIDialogKaiToast.cpp) appends each pop-up as a JSON line (time, type, image, caption, description) to `addon_data/service.kodi.ios.bootstrap/toasts.jsonl` and does not show it. Owner follow-up ("never show up at start, straight to the notification area"): r10 creates that folder itself on a first start instead of showing the pop-up, and the `toasts.popups` switch is gone; a pop-up is shown only if it cannot be written at all, so nothing is lost silently. r9 (already building) has the earlier behaviour and is not pinned. The bootstrap service (`notices.ingest`, every 3 s, also during playback) renames the file before reading it and adds each entry to the bell: warnings and errors under Problems, the rest under General (new filter chip). Pop-ups from before the service starts are taken at its first pass.
- The app's own pop-ups that already wrote a bell message (update available, season downloads, Playing on TV) were removed.
- Regression protection: scripts/test_notices.py (ingest of good, broken and empty lines; types; resume of an interrupted take; General/Problems filters). The C++ change is compiled only by the macOS workflow; it is not proven until r9 builds and the owner sees pop-ups in the bell.

## ISSUE-064 — Video: Fuse's seek bar flashed up, taps only worked on the left, controls laggy (owner, build-104/106)
Status: FIXED ON HOST; tap fix in Kodi app r13 (published and pinned 23:22Z); tap root cause from code reading, not device-confirmed; device test pending.
- Owner report with screenshot: the old (Fuse) seek bar shows for a second when a video opens ("Seeking +00:09", clock and °F top right); tapping the video only registers on the left side of the screen; the play/pause controls don't respond and are laggy and glitchy.
- Seek bar root cause: Fuse's DialogSeekBar is visible on `Player.Caching | Player.HasPerformedSeek(2) | Player.Paused…`, so it appears at every start (buffering, the resume jump). Fix: `player_osd.seekbar_window()` replaces it in 1080i, in the controls' look, shown only while the owner seeks (`Player.Seeking | Forwarding | Rewinding | SeekNumeric`) and never with the controls open; keeps Kodi's progress control 401.
- Layout risk found while reading Kodi: `CGUIDialogSeekBar` is `LOAD_ON_GUI_INIT`, i.e. loaded upright, where 1080i falls back to Fuse's 16:9 res (1920 wide); the r8 reload only compared folder names (`strMode` is "1080i" for both the 1920 and the 2340 layouts). A window kept at 1920 but drawn from 2340 coordinates puts everything right of 1920 off-screen. Fixes: the controls (player controls r3) and the seek bar are pinned to the left edge / centre (`centerleft 50%`) / right edge instead of fixed 2340 coordinates; Kodi app r12 also reloads a dialog when the wanted layout's width or height differs, not only its folder.
- Taps, likely root cause (owner asked to investigate, not yet device-confirmed): Kodi's touch path passes view pixels straight through with no clamping, so the limit must be UIKit's: a touch reaches a view only inside the bounds of every view above it. Kodi makes its UIWindow with a fixed frame (`initWithFrame:[screen bounds]`, autoresizing off). If the window or the controller's root view stays at the portrait size (402 pt wide) in landscape (874 pt) while the GL view is stretched to full size (r7), the picture fills the screen but only touches left of 402/874 = 46% are delivered: the video centre (play/pause at 50%) and the top-right buttons are just outside, the back button inside. Same 46% as the earlier "left 46% drawn" state.
- Fix in Kodi app r13: the window (KodiTouchWindow) and root view (KodiTouchRootView) accept every point of the screen and of their visible subviews whatever their own size, so touches always reach the GL view; the half-second size check also compares the root view's size. r12 (built from the previous commit) only has the tap logging: the first 12 taps after every change of screen shape with tap position, scene/window/view/GL-view sizes, scale, Kodi's size and the active window. r13 keeps the logging, so a failure there still shows its cause in kodi.old.log.
- Lag: during fullscreen video the bootstrap no longer runs the focused-item publisher (up to 10 GUI-locked infolabel calls every 0.5 s) and polls the tab bar every 0.5 s instead of 20 times a second. Elementum streaming itself also uses the CPU; not measured.
- Regression protection: test_portrait (seek bar conditions, single control 401, no fixed x beyond 1920 in the controls or seek bar).

## ISSUE-065 — Arctic Fuse splash at startup; slow start
Status: FIXED ON HOST; device test pending.
- The "KODI Arctic Fuse 3 — Reticulating Splines…" box over Home is Fuse's startup dialog (Custom_1198_Dialog_Startup.xml), shrunk into portrait, visible up to 59 s (SplashTimeOut). The portrait folder now has an invisible window 1198 (`<visible>false</visible>`), so Fuse can still keep its startup properties there.
- Start work removed: (1) the portrait refresh rebuilt every portrait window (≈300 Fuse files parsed, textures drawn in Python) at every start; it now runs only when an input changed (fingerprint of this code, Fuse's 1080i files except the two written here, addon.xml, the widget lists; stored in addon_data/service.kodi.ios.bootstrap/portrait-inputs.json). (2) Fuse's `Startup.EnableHubPreloading` (opened each hub window in turn) is reset and `Startup.DisableWaitForLoad` set (its splash script re-ran every 0.5 s for up to a minute while widgets loaded).
- Not measured on the phone; widget loading (TMDb Helper, add-on requests) remains the main cost.
- Regression protection: test_portrait (splash window, unchanged-refresh skipped, own 1080i writes are not inputs, a Fuse file change is).

## ISSUE-066 — Continue Watching asks for the player and version again
Status: BUILT ON HOST; device test pending.
- Owner request: resuming from Continue Watching should reuse the provider and quality picked the first time; a long press should allow picking again.
- Continue Watching links carry `ios_continue=1`; TMDb Helper passes unknown parameters on (its Player takes **kwargs) and the watch menu, running inside its resolver, reads it from sys.argv. The store (continue.json) keeps per title the player (elementum / umbrella / local) and the version picked on the "Choose a version" page (release name, quality, size; written by deck_picker.remember for the title just started, ≤15 min old and matching title). A Continue Watching tap skips "How would you like to watch?" and the version page finds the same release name (quality as tie-break) and plays it; if it is gone, the normal page shows. A normal tap anywhere else always asks.
- Long press › Choose source (context item on phone entries) forgets the saved pick and plays the item as a tap does, so the new pick is remembered.
- Not covered: Elementum's own list (≤5 links or "Show all") — the choice there is not seen, so the next resume asks again.
- Regression protection: test_watch_dialog (reuse, normal play still asks, no saved pick asks), test_watch_continue (kept while the same player, dropped on another, forget, context action), test_deck_picker (same version without asking, stale/missing falls back, remember only for the title just started).
- Owner retest of build-111/112 (2026-11-01 ~23:40Z, Logfile Uploader paste, kept outside Git): video plays, but play/pause and back/forward 10 still do not respond, the controls are laggy, and one later show crashed. The r13 tap log DISPROVES the window-size theory: in landscape scene, window, root view and GL view are all 874 x 402 pt and Kodi 2622 x 1206; taps arrive at the touched pixel, in VideoOSD (12901), one exactly on the back-10 button's area (877 x 523 px), and a top-left tap stopped the video. So the remaining cause is after the tap reaches Kodi (button action not taking effect, or the GUI thread too slow to show it); not yet known. The log also shows two "OutputPicture - timeout waiting for buffer" warnings (render loop stalling; hardware decoding was in use: CVBREF render method). The uploaded log is the session after the crash, so the crash itself is not in it.
- r14 (native): the tap log no longer asks the window manager for the active window from UIKit's main thread (that took Kodi's graphics-context lock, which the render thread holds while it may wait on the main thread: a freeze that iOS kills, a likely candidate for the crash). Builds now run on pushes to main as well as pull requests (PR #1 is merged).
- Evidence needed next: the crash (iOS Settings › Privacy & Security › Analytics & Improvements › Analytics Data › newest "Kodi…" report, or kodi.old.log uploaded right after the crash), and a debug log (Settings › System › Logging › debug logging on) of: play, open controls, tap play/pause, wait 3 s, tap forward 10, stop.

## ISSUE-067 — Crash when a video starts (owner, build-111/112)
Status: FIXED IN PATCH (Kodi app r15, building); device test pending.
- Evidence: the owner's iOS crash reports (kept outside Git). Kodi-2026-11-01-154021.ips and -154056.ips: EXC_BAD_ACCESS (SIGSEGV) on XBMC_Run (Kodi's render thread) inside the GL driver: `glDrawArrays` from `CLinuxRendererGLES::DrawBlackBars` ← `CGUIWindowFullScreen::Render`, faulting in `GLDContextRec::beginRenderPass` (`getTextureResource` / `addResource` on a null resource): the bound framebuffer's attachment was no longer valid. -154737.ips is not a playback crash: SIGKILL while the app was being closed (main thread in `-[IOSEAGLView stopAnimation]`, XBMC_Run in `CApplication::Stop` waiting in `CPythonInvoker::stop` for a service add-on to stop), i.e. a slow exit.
- Root cause (from the code): since r11 every rotation called `[m_glView setScreen:… withFrameBufferResize:YES]` on UIKit's main thread. `resizeFrameBuffer` compares the framebuffer size in pixels with the view size in points, so it always asks for a resize, and `layoutSubviews` then deleted and recreated the framebuffer on the main thread, making Kodi's EAGL context current there while the render thread was drawing with it. Two threads using one GL context: the next draw crashes in the driver. Video start is a rotation, hence "crashes when I play a video", not every time.
- Fix (r15): `-[IOSEAGLView recreateFramebuffer]` rebuilds the framebuffer on the calling thread; `ApplyRotatedScreen`, which already runs on Kodi's application thread (the render thread), calls it first; the main thread only sets frames and the content scale (`withFrameBufferResize:NO`).
- Not addressed yet: the slow exit (a Python service add-on not stopping when Kodi closes).

## ISSUE-064 follow-up — owner debug log (2026-11-01 16:00 local, build-111/112, kept outside Git)
- The OSD buttons work: the tap on back-10 (891 x 551 px) was followed at once by `demuxer seek to: -4382.77`. The seek failed because the stream was a raw Blu-ray `00030.m2ts` of about 72 GB from a debrid host: no index, so the file cache jumped to byte 4 and then to the end of the file ("seek failed or hit end of stream"), with "stream stalled" / caching meanwhile. Neither control tap was on play/pause (both at 891 px = back-10; play/pause is the centre, about 1311 px). Open: a screenshot of the controls to confirm the drawn positions match; raw .m2ts / BDMV sources are a poor fit for phone streaming. Both owner logs played the same file: ffmpeg reports HEVC Main 10, 3840x2160 HDR (bt2020/smpte2084), 63 Mbps, raw UHD Blu-ray .m2ts — the stalls, the frozen controls while Kodi waits on the stream and the failed seeks all follow from it. Owner (02:20Z): "all the buttons don't work, it really lags out". Fix: deck_picker.too_heavy (disc copies: m2ts / BDMV / ISO / complete Blu-ray; or > 40 GB) lists them after the versions a phone streams well, labelled MAY STUTTER (still offered). A Continue Watching pick already saved for such a file is reused until long press › Choose source. Device test with a normal source pending.

## ISSUE-068 — Elementum stopped answering after the app was in the background
Status: FIXED IN BUILD SCRIPT; device test pending.
- Log: `JSONRPC Server: Accept of new connection failed: 9` (Kodi, recovers by itself) and an Elementum traceback `server_thread … accept() … OSError: [Errno 9] Bad file descriptor` at the same moment: iOS closed the listening sockets while the app was suspended; Elementum's RPC thread died, so its dialogs (including Choose a version) could not open again until Kodi restarted.
- Fix: scripts/build_customized_ipa.py patches elementum/rpc.py `server_thread` to make a new server and serve again until Kodi exits (checked against the pinned 0.1.114 client: all Elementum patches apply and compile).

## ISSUE-069 — Umbrella showed its own source list after the Choose a version page
Status: FIXED ON HOST; device test pending.
- Debug log: after the Deck page closed, `EXCEPTION: Window id does not exist`, then Umbrella's own source window opened and the owner picked a second time. The r1 hook called `self.clearProperties()` on Umbrella's never-shown window; the exception fell through to `self.doModal()`.
- Fix: hook r2 returns the Deck choice without touching Umbrella's window; phones with the r1 hook get it replaced in place at the next start. Test: test_deck_picker (r1 → r2 upgrade, Umbrella window never shown).

## ISSUE-070 — Errors logged at every start (missing folders, network discovery)
Status: FIXED ON HOST (once per phone); device test pending.
- `GetDirectory - Error getting special://profile/media/local_media_root_04/` (a Deck source and home row pointing at a folder that does not exist here), TMDb Helper's missing `reconfigured_players`, Elementum `lsd_error_alert` / `portmap_error_alert: no router found` / NAT mapping time-outs, and Kodi `CZeroconfDarwin … -72008` (Bonjour publishing refused by iOS).
- Fix: `bootstrap.phone_housekeeping`, once per phone (marker): creates the media folders named in sources.xml and TMDb Helper's players folder, turns Elementum's UPnP / NAT-PMP / LSD off and Kodi's zeroconf off. A setting the owner turns back on stays on. Test: test_updates_calibration.
- Left as is (upstream, harmless): Fuse's AddonBrowser uses an undefined include `Settings_InfoText` ("unsupported control type 7"); `skinvariables-…-standard-onunload` includes missing for hubs without generated widget rows; "startup.xml taints init process"; "Could not parse type Setting.Details.SettingList"; Umbrella's player monitor asking the time after a stop.

## ISSUE-071 — "Script invoked without an addon" when opening the bell, Accounts, Play on TV, speed
Status: FIXED ON HOST; device test pending.
- The phone's buttons ran their scripts by file path, so Kodi could not tell the add-on and put every installed add-on's modules on the Python path first (slower to open). The setup add-on's script entry is now default.py, a dispatcher: `RunScript(service.kodi.ios.bootstrap,<page>[,args])`; without a page it is still recovery. The generated skin files use it; menu entries already saved by navigation keep the old (working) form. Test: test_portrait (every RunScript names a page default.py knows, and the page exists).

## ISSUE-072 — Custom windows parsed twice at every start
Status: FIXED IN PATCH (Kodi app r16, building); device test pending.
- ~40 × `No id specified or id already in use for custom window in Custom_*.xml`: LoadCustomWindows reads the portrait folder then 1080i and parsed every 1080i copy in full before refusing it. r16 skips a file name already loaded from an earlier folder before reading it (same windows result, no second parse).
- Owner (02:30Z): the file itself plays fine; the buttons are what does not work well. Kodi app r17 logs every tap on a window as "Click at X x Y in <window> (<W> x <H> layout): control <id> (handled/not handled)" — the skin coordinates after Kodi's transform, the layout the window was loaded with (1920 vs 2340 wide) and the control that took the tap. Next: owner test on the r17 build (open the controls, tap play/pause three times two seconds apart, tap forward 10 once, close) + Logfile Uploader link + a screenshot with the controls up.

## ISSUE-073 — Library showed nothing; downloads only reachable through the gear menu's Google Drive browser
Status: BUILT ON HOST; device test pending.
- Owner (2026-11-02, screenshot of an empty Library › Movies): kept downloads live in Google Drive (uploaded by driveupload.py, the phone copy removed), so they "need to be linked to Library, not gear → Drive". Library › Movies / TV Shows listed only Kodi's own (empty) video library.
- Fix: Library opens `plugin://plugin.video.kodi.ios.watch/?action=library&type=movie|tv` (ios_library.py): Kodi's library items plus Google Drive › Kodi Downloads › Movies (video files, release subfolders included, samples left out) and › TV Shows (one folder per show → its episodes in SxxEyy order). Titles, years and SxxEyy come from the release names; posters, backgrounds and plots from TMDb (TMDb Helper's API key read from its add-on at run time; cached in addon_data). Playing goes through the Google Drive add-on (`plugin://plugin.googledrive/?action=play&…&item_id=<file>`), which streams from Drive. Listings are cached 5 minutes; a finished upload clears the cache. drivelibrary.py (bootstrap lib) holds the Drive / naming / art logic; test: scripts/test_drive_library.py (names, paging, folders, art cache and retry, rows).
- Needs the Google Drive add-on signed in (as for the uploads). Not yet seen on a device.

## ISSUE-074 — Video controls drawn in a narrower box than the video; the separate bar still appears
Status: FIXED (Python now; Kodi app r18 building); device test pending.
- Owner screenshots (02:55Z, landscape video): the controls' shade, bar and top-right buttons stop about 7% short of each side and the separate seek bar (ours since r3) still pops up, its times cut off; "it doesn't match up right". Cause: Kodi maps the GUI into the iOS safe area (`insets: {0, 62, 21, 62}` pt in landscape → 186 px each side of 2622; CGraphicContext::GetGUIScaling) while the picture fills the screen. The logged taps do land on the drawn buttons (891 x 551 px = the drawn back-10).
- Fix: Kodi app r18 sets no GUI insets during landscape video (and clears them when the safe area is zero; upstream returned and kept the old ones), so the controls cover the same screen as the picture. Player controls r4: 150-unit margins clear of the rounded corners and the Dynamic Island; the seek bar window never shows (kept for Kodi's progress control 401).
- Still open: whether the buttons then act reliably — r17/r18 log every tap's skin coordinates, layout size and control.

## ISSUE-064 follow-up 2 — owner log pasted in chat (2026-11-02 03:45Z, kept outside Git)
- The Logfile Uploader failed ("unable to retrieve the paste url", the debug log is too big for paste.kodi.tv); the owner pasted the log into chat. It contains a Trakt bearer token (TMDb Helper scrobble error) — not copied anywhere.
- Built before r16: the 40 "id already in use" custom-window errors are still there and no "Click at" line (r17) appears, so the phone was not on build-120 (published 03:39Z, six minutes before this session).
- What the taps did (Elementum, Scary Movie, 1080p HEVC mkv): tap 1 opened the controls; taps at 912 x 552 and 857 x 572 px each ran Seek(-10) (30 s → 20 s → 10 s; Elementum's "Watched" agrees) — with the r15 safe-area mapping the drawn back-10 spans about 792–1023 px, so both taps hit the button under the finger. Three taps top-left: the first two fell just outside the back button's hit box (too low, then too far left, with the 186 px inset), the third stopped the video. The buttons respond; what feels like lag is ISSUE-075.
- Next: the same test on build-120 (r18: no insets during video, every tap logged with its control).

## ISSUE-075 — Elementum stream: audio stops for seconds after start and after each seek (owner log, 03:45Z)
Status: OPEN; needs the build-120 log to confirm.
- 2 s after the video started (right after the rotation to landscape) `CVideoPlayerAudio::Process - stream stalled`; no audio for 9 s until `audio stream stalled, triggering re-sync` (VideoPlayer flushed and re-seeked). Elementum also asked Kodi to seek to 0 three times at start (`OnPlay. Triggering Seek to 0`).
- After the two back-10 seeks: `ActiveAE - large audio sync error: 8018` for 3 s, then `CDVDAudio::AddPacketsRenderer - timeout adding data to renderer` ×3; closing the video waited 2.2 s for the audio thread, so the next tap went through to Home and opened another title.
- Torrent had 4 peer connections (`Con: 0/350 + 4/1200`); the audio sink was reopened from 44.1 kHz float to 48 kHz 16-bit only at the re-sync. Candidates: torrent pieces not arriving (starved demuxer), the audio sink not reconfiguring when playback starts during rotation. Next: compare with a debrid (Umbrella) mkv and a downloaded file from Library (Drive) on build-120.

## ISSUE-064 follow-up 3 — desktop simulation of the controls (2026-11-02 04:10Z)
- Owner (04:00Z): the stream is fine; pause, AirPlay, subtitles and Continue Watching do not work — "the buttons must not be linked to the player". ISSUE-075 (stream) is the owner's call against; kept only as log evidence.
- Simulated in a real Kodi (Debian Kodi 20.5 — the phone runs 21.3 — under Xvfb at 2340 x 1080) with Arctic Fuse 3 (current main, dependencies stripped), our generated 1080i VideoOSD.xml / DialogSeekBar.xml, the ios-touch keymap, the bootstrap add-on (service off) and a 5-minute test mkv with an .srt, played from a file and over HTTP. Taps sent as left clicks (what a touch tap becomes through the keymap):
  - tap on the video → Fullscreen OSD (12901);
  - play/pause → Player speed 1 → 0 (paused), tap again → 1;
  - CC → Subtitle OSD settings (10159), subtitle drawn;
  - Continue Watching → Skin.HasSetting(ios_osd_continue) true, path set, row shown ("Nothing in progress yet": watch add-on not installed in the rig);
  - AirPlay → "Kodi iOS Play on TV: opened", "Looking for TVs on this Wi-Fi..." progress dialog, then "No TV answered" (no network in the rig).
- So the controls' XML drives the player in Kodi; what fails on the phone is in the iOS app or its input. The 03:45Z phone log has no tap on play/pause (two taps on back-10, which sought, then the back button). Next: build-120 log with the "Click at" lines for a pause tap, CC, AirPlay, Continue Watching.
- AirPlay opens our network search first (several seconds), not Apple's AirPlay sheet; offer the owner the iPhone's own AirPlay picker instead.

## ISSUE-064 follow-up 4 — taps right of the portrait width never reach Kodi (root cause of the dead buttons)
Status: FIXED IN PATCH (Kodi app r19, building 06:56Z, run 41403074559); device test pending.
- All three owner logs (15:43, 16:00, 19:45 local): every landscape tap logged by the tap recognizer is left of 912 px of 2622 — under the portrait width (402 pt = 1206 px). Portrait taps span the full width. The owner certainly tapped play/pause (centre, 1311 px), forward 10 and the top-right CC / AirPlay buttons: none of those taps was logged, so they never reached Kodi. Back (≈300 px) and back-10 (≈900 px) are inside the reachable part — exactly the two that worked.
- The r12/r13 fix (window and root view accept every point) was not enough: the logged sizes of window, root view and GL view are all landscape, so the view or UIKit path still at the portrait size is not identified.
- r19 does not depend on finding it: KodiTouchWindow.hitTest returns the GL view (which has Kodi's gesture recognizers) whenever nothing below the window claims a point on the screen; and a UIApplication.sendEvent: hook hands a short single tap that reached no Kodi view (no view, a bare window or the root view) to Kodi as a tap, as the tap recognizer would. Real views under the finger (Liquid Glass tab bar, AirPlay button, keyboard) still get their touches. The first 12 taps after each screen-shape change are logged as "Touch at X x Y pt went to <view> … Kodi has it / handed to Kodi / left to that view", with the Kodi window's frame — the next log shows which path a tap took.
- Desktop simulation (follow-up 3) had already shown the buttons themselves drive the player.

## ISSUE-076 — Tapping the tab bar sometimes opened the Continue Watching item behind it (owner, build-122)
Status: FIXED IN FRAMEWORK SOURCE (KodiGlassBar r2, building); device test pending.
- The native glass bar took touches only on its 62 pt capsule. Kodi draws the hub rows behind and around it: 14 pt each side, the home-indicator area below (about 38 pt), and the Continue Watching posters just above. A tap that missed the capsule by a little went to Kodi and opened the item under it.
- Fix: KodiGlassBar.pointInside claims the whole strip from 12 pt above the capsule to the bottom edge, edge to edge, like iOS's tab bar; the tab follows the finger's x (end tabs clamped). Not claimed while the bar is hidden or faded out (dialogs, landscape).

## ISSUE-077 — Downloads and Drive uploads stopped whenever Kodi left the screen (owner request)
Status: BUILT (Python + KodiAirPlay r3, building); device test pending.
- iOS suspends an app seconds after it leaves the screen; Kodi only stays running while it plays sound (Info.plist already has the audio background mode). The Elementum engine and the Drive uploader run inside Kodi, so they stopped.
- Fix: background.py tells KodiAirPlay.framework (kodi_background_keep) every 5 s whether an Elementum download is running, a Drive upload is in progress, or kept videos wait for Drive. While that holds and Kodi is in the background, the framework plays silence on a loop with MixWithOthers (other apps' sound carries on), restarts it after a call, and restores the audio session when Kodi returns or the work ends. Not used while Kodi plays music. Setting: Google Drive › "Keep downloading and uploading while Kodi is in the background" (on). Swiping Kodi away still ends everything (iOS rule).

## ISSUE-078 — Vertical scrolling on Home/Movies/TV moved one row per swipe and jumped mid-flick (owner: "scrolling can be optimized")
Status: FIXED IN PATCH (Kodi app r20, building) + keymap; device test pending.
- The keymap from ISSUE-043 still mapped one-finger swipes up/down to Down/Up on Home, Library and Search. Since r5/r6 a vertical drag over a row already scrolls the page list, so every flick did both: the page glided, then jumped to the next focused row. A drag starting on the hero did not scroll at all (its list sits in a plain group; the handoff only looked at the direct parent).
- The direction was decided from the first pan step (a few pixels, noisy).
- Fix: r20 sends the finger's whole movement so far with the start of a drag (UIKit waits about 10 pt). A list (or a group list) leaves a drag across its own direction to the nearest group list above it that scrolls the other way, through plain groups. Row swipes removed on Home (all three hubs), Library and Search; kept on Fuse's other hubs and the info page.

## ISSUE-079 — AirPlay connected but showed 0:00–0:00, no picture or sound (owner, build-122)
Status: BUILT (Python + KodiAirPlay r3); device test pending.
- Play on TV › AirPlay stopped Kodi and handed the stream to Apple's player (AVPlayer, external playback). Apple's player opens MP4/MOV/HLS only; Elementum streams are nearly always MKV, so it never loaded (0:00–0:00), and Kodi's playback was already gone. It also needs the phone's Wi-Fi address to answer (not verified for Elementum's engine).
- Fix: an MKV (or any non-Apple) stream gets Screen Mirroring steps and Kodi keeps playing. iOS mirroring carries Kodi's picture and sound to the TV, whatever the format; apps cannot start mirroring themselves. For MP4/HLS, Kodi pauses and Apple's player tries for up to 25 s (r3 kodi_airplay_state): on success Kodi stops; on failure the player closes, Kodi resumes, and the mirroring steps are shown.
- Possible later improvement: while mirroring, move Kodi's output to the TV at its own resolution (Kodi's external-screen mode; videoscreen.monitor) for a sharper picture.

## ISSUE-080 — Download › episodes: no quality page, no "watch" option; it just closed (owner, build-122)
Status: BUILT (Python); device test pending.
- Elementum's download action does show its version list (ListDialogLarge → the Deck "Choose a version" page) unless it skips it, and its defaults skip it in three cases: a version picked earlier for the title is reused (use_cache_selection); a torrent on the phone that already holds the episode is reused silently (smart_episode_choose, e.g. a season pack streamed before); its "use that one?" question answers Yes by itself after 5 s (autoyes_enabled). Pinned engine cdab7e2 api/shows.go ShowEpisodeLinks, api/torrents.go InTorrentsMap.
- Fix: once per phone (housekeeping 'elementum_always_ask'), use_cache_selection, smart_episode_choose, autoyes_enabled and silent_stream_start go off, so Elementum always shows its version page and waits for an answer. Set once, not around each download: every Elementum settings change reconfigures its engine. Continue Watching keeps its own saved pick (ISSUE-066).
- New choice after the episodes (or movie, or full season): "Download only" / "Download and watch". Watching starts the download first (quality and version pages), then plays from that same torrent once Elementum adds it (movie: /play?resume=<torrent>; episode: the episode page with silent=1). With several episodes every version is chosen first, then the first episode plays, so no page opens over the video.

## ISSUE-081 — After AirPlay, Kodi drew only the left 46% of the screen and no text (owner screenshots, build-122)
Status: FIXED IN SOURCE (KodiAirPlay r4 + Kodi app r20); device test pending.
- 46% = portrait width ÷ landscape width (402/874 pt), and text was gone while pictures still drew full width: Kodi was left half-switched between landscape and portrait. Apple's player (Play on TV › AirPlay) was presented full screen and allows landscape; iOS turned the phone and took Kodi's view off the screen, so Kodi never saw the turn back (no viewWillTransitionToSize; its size check found the window, root and GL view sizes in step).
- Fix: KodiAirPlay r4 shows Apple's player inside a holder that keeps Kodi's current orientation, presented over Kodi (Kodi's view stays), with a close button; when it closes it calls XBMCController applyRotatedScreen (twice, 0.8 s apart). Kodi r20: whenever Kodi comes back on screen after a full-screen presentation (viewWillDisappear → viewDidAppear), it rebuilds its framebuffer, resolution, fonts and layout. That also covers other full-screen sheets.

## ISSUE-082 — Search: field at the top, results as you type (owner request with Apple TV app screenshot)
Status: BUILT (KodiGlassBar r3 + Python + portrait layout); rig-rendered; native field compile-checked only, device test pending.
- Held back for a while (37331e3) so it ships with the UI round 2; restored with that merge (KodiGlassBar r3 pinned again).
- Before: the Search field opened TMDb Helper's search, which showed Kodi's keyboard page ("Enter Search Query" on black).
- Now (Apple TV app style): a native iOS search field in a dark band at the top (magnifier, clear button, round X), typed with iOS's own keyboard. searchbar.py reads it twenty times a second and, once typing pauses for 0.45 s (at once on the Search key), points the page's poster grid (3 a row) at TMDb Helper's multi search; X clears it and lowers the keyboard; dragging the results lowers the keyboard. The category tiles show while the field is empty. A phone without the r3 framework keeps the old field.
- Rig check (desktop Kodi 20.5, Fuse 3.4.8 at 603x1167, the phone's portrait safe area; native field not drawn there): old layout unchanged; native mode puts the categories under the band; "scary movie" lists 12 TMDb results in the grid ("No results"/"Searching…" states included); tapping a result runs TMDb Helper's play (the player chooser), as the Home rows do. Kodi 20.5 in the rig crashed once in Python teardown of Fuse's skinvariables script (rig-only, Python 3.12).

## ISSUE-083 — AirPlay could not play MKV (and AVI, WebM, MPEG-TS): only Screen Mirroring steps (owner brief)
Status: BUILT ON HOST; device test pending. Branch feature/airplay-mkv-remux (not merged, no release, no PR).
- Before: Play on TV › AirPlay handed the link to Apple's player, which opens MP4/MOV/HLS only; MKV showed Screen Mirroring steps.
- Now (KodiAirPlay r5): kodi_airplay_play() keeps MP4/MOV/HLS direct. MKV/AVI/WebM/TS, and links without an extension whose bytes are not MP4 (Drive), go through a remuxer on the phone: GMPlayer's C core (MIT) on a remux-only LGPL FFmpeg 8.1.1 cuts the file into fragmented-MP4 HLS segments on demand (video never re-encoded); DTS, TrueHD, FLAC, Opus and Vorbis are re-encoded to AAC (stereo or 5.1); text subtitles (SRT/ASS) become WebVTT renditions (picture subtitles such as PGS are not offered). The Apple TV fetches the segments itself, so the server listens on the phone's Wi-Fi address on a port the system picks, with a random 128-bit token in every path (404 without it). It reads the source with Range requests (Elementum 127.0.0.1:65220, Drive links).
- Failures never hang silently: the framework sets state -1 with a reason (kodi_airplay_message) that Kodi shows with Screen Mirroring steps; a converted stream that fails or stalls 20 s while the remuxer reports an error shows an "AirPlay stopped" alert. The server, its sockets and source connections stop when Apple's player closes, on a new play and on kodi_airplay_close. A video Apple cannot decode (VP9, AV1 in WebM) or audio that cannot be converted gives a message instead of silent playback.
- Host tests (migration/airplay-ios/remux/tests, CI airplay-remux.yml): 574 checks on generated H.264, HEVC HDR10, AAC, AC-3, DTS, TrueHD, SRT, ASS and MPEG-TS files, from files and over HTTP with Range: playlists, segment boundaries, audio timeline without gaps, seeks, token, errors, shutdown; scripts/test_airplay_remux.py for Kodi's routing.
- Not verified: AVPlayer/Apple TV accepting the stream, lock screen and background behaviour, the iOS build itself (macOS CI job added, not run yet from here), timings on real files, 7.1 sources (down-mixed to 5.1), Dolby Vision (profile 5 will not show correct colours on SDR fallback).
- Phone tests needed: MKV H.264+AAC; HEVC HDR; DTS audio; TrueHD; subtitles on and off; seek; pause/resume; lock the phone; Elementum stream; Drive file; AirPlay to Apple TV; AirPlay to a speaker.

## ISSUE-084 — Build 133–136 feedback: AirPlay without picture, slow start, downloads (owner)
Status: FIXED IN SOURCE (build 137); device test pending.
- AirPlay (build-136 log): Python stopped Kodi's video 7 ms after Apple's player reported "playing"; the app rotated to portrait under Apple's player (cut-off controls) and the TV (TCL Roku TV, "MFi_AirPlay_Device") hung up on video and audio, AirPlay off 4 s later. Kodi now stays paused. KodiAirPlay r8: third-party receivers get an H.264 picture (VideoToolbox) from the first request; early-dropout fallback restart; segment cache, prefetch and parallel audio/video; Apple's player follows the screen orientation.
- Start: the preloader is back (every hub row loads when Home opens); the tab bar starts before the bootstrap's 2 s wait; TMDb Helper keeps its Python interpreter between lists (reuselanguageinvoker), so only the first list pays the 2–3 s start.
- Full-season download: Elementum's redirects after the version page are followed over HTTP (they were dropped with RunPlugin). Downloaded titles play from Kodi Downloads when opened from Home.
- Reverted after build 134: the listing cache (Home showed no rows) and the collapsing show-page header (jumped instead of scrolling).


## ISSUE-085 — Empty generated widget unload include is rejected by Kodi
Status: FIXED ON HOST; device test pending.
- Owner startup log (2026-11-04, line 331) reports `skinvariables-homewidgets-standard-onunload` unavailable.
- Pinned Fuse 3.4.8 template `widgets_standard_include.xmltemplate` emits a named include even when no combined widget needs cleanup. Kodi 21.3 `CGUIIncludes::LoadIncludes` registers a named include only if it has a child; an empty generated include is ignored, then Home's reference warns.
- Fix in navigation.py: normalize existing empty `skinvariables-*-standard-onunload` definitions to an empty `<definition />`, and wrap the template's future cleanup actions in `<definition>`. Real cleanup actions, unrelated includes and widget definitions are preserved. Normal backed-up navigation upgrade applies to existing profiles; no profile reset.
- Three new navigation regressions cover empty/nonempty output, future generation, idempotence and repair of existing generated files.

## ISSUE-086 — Repeated iOS audio INIT is not acknowledged when already configured
Status: FIXED IN PATCH; full iOS build and device verification pending.
- Startup log line 292: signal 0 on OutputControlPort in state 7. Pinned Kodi's protocol identifies 0 as INIT; state 7 is CONFIGURED_IDLE (the enum's old comments are off by one). Configured idle/play inherit CONFIGURED but none acknowledged INIT, so it reached the unhandled warning.
- CActiveAE::Resume uses a synchronous INIT with a five-second reply timeout. Whether this particular logged request came from Resume or an asynchronous startup retry is NOT established; no timeout error appears in this capture.
- Fix: iOS CONFIGURED handles INIT by replying ACC without restarting the sink. SUSPENDED still handles INIT in its more-specific state and performs its normal reconfiguration. Other platforms unchanged.
- C++ host branch checks exercise repeated iOS replies, non-iOS behavior and unrelated signals. Full patch applies to pinned `a3a448d26b8d560a65655dab2cd122994dc4e146`. These are stubbed branch tests, not a full ActiveAE integration or Apple SDK compile.
- The first host harness incorrectly used an int return for a void handler; corrected the harness, then all tests passed. Staged build tag r22; verified executable pin stays r21. No build run or IPA requested.

## ISSUE-087 — Expected JSON-RPC schema dependency is logged as a parse warning
Status: DIAGNOSTIC CORRECTED IN PATCH; iOS build/device pending.
- Setting.Details.SettingList refers to Setting.Details.Setting, whose union in turn includes SettingList. The existing resolver intentionally defers the forward reference and resolves it later; the supplied log confirms successful JSON-RPC v13.5.0 initialization.
- Log expected missing-reference deferral at DEBUG; retain WARNING when parsing fails without a missing dependency. Resolver behavior and INFO dependency-registration messages remain. A compiled host branch test checks both classifications; no claim that a failed RPC was repaired.

## ISSUE-088 — Opening Kodi until posters appear is slow
Status: PARTIAL HOST FIX; end-to-end iPhone cause and timing remain open.
- Owner clarified the problem is opening Kodi until posters appear, not switching already-preloaded tabs. Historical 0.1–0.2-second numbers describe tab switching, not full app launch. Supplied log reaches Home.xml after 1.100 s and running application after 1.175 s, then ends at 5.795 s without custom bootstrap/cache diagnostics or a first-poster measurement.
- Found redundant work: service.py calls navigation.upgrade twice per startup; each re-read/parses the skin files and generator templates even when unchanged. Add a source/code/keymap fingerprint to skip repeated parsing. File additions/removals/replacements, template/XML edits, keymap edits and code updates invalidate it. Keymap/skin symlink checks remain; invalid marker JSON falls back to the full scan. Backups and actual repairs remain.
- Repeatable isolated benchmark: scripts/bench_startup_checks.py on text-only pinned Fuse (223 XMLs, 19 templates), five samples, two upgrade calls/sample, current portrait generator used for both variants. Median 0.266 s before versus 0.0175 s after. This measures the navigation subsystem on Linux only. First repair/update still scans; no iPhone or first-poster speedup claimed.
- Full portrait regeneration separately measured around 2.5 s on this host, versus ~0.003 s for an unchanged portrait fingerprint; regeneration/reload can discard preloaded rows. Not proven to recur on this phone.
- Cached feeds still require a Python plugin (one per row/hero); uncached feeds invoke TMDb Helper. Background copies begin after 20 s and may not all exist after a brief first session. No capture here establishes actual cache coverage, Python-entry latency or time to rendered poster textures.
- Add bounded startup-only list readiness milestones (hero/first provider row, at most 60 s), bootstrap stage/import timing, portrait refresh duration and cache-hit timings. Logs contain stage names/keys/counts, no titles or stream URLs. List-item readiness is distinct from image rendering. Preloader retained; no lazy-hub rollback.
- Evidence and 361 passing host tests/25 suites: reports/startup-followup-validation.json. Next: a complete startup capture extending until posters appear, then separate bootstrap delay, rebuild/reload, cache miss/live TMDb work and image decode. No IPA built.

## ISSUE-089 — Startup iOS audio underrun
Status: OPEN; warning intentionally preserved pending diagnosis.
- Supplied log line 358 reports 7456 available bytes for an 8200-byte callback. The preceding startup negotiates 44.1 kHz float input over a 48 kHz hardware route; Kodi explicitly allows Core Audio resampling, so that fact alone is not an error or proof of the underrun's cause.
- Pinned AESinkDARWINIOS renderCallback logs actual ring-buffer shortages. The log has no playback event, repeat pattern, audible symptom, crash or callback timing. Startup/tail handling versus scheduling/producer starvation remains undetermined.
- Do not hide the warning, arbitrarily change sample rates or enlarge audio buffers based on this one line. A longer run/callback evidence is required before a root-cause fix can be claimed. Separate from the old ISSUE-075 playback/seek stall.


## ISSUE-090 — Bottom menu bar takes at least five seconds to appear
Status: SOURCE REORDERED; five host regressions pass, device timing pending.
- Owner reports the bottom navigation bar appears at least ~5 s after opening Kodi. This joins ISSUE-088's launch-to-posters complaint; the supplied log does not identify when the native bar appeared.
- Before: service.py imported the full bootstrap/generator/provider stack, then portrait.run_service initialized Continue Watching, the listing cache and GUI publishers before creating its native bar controller. The first tick waited another 0.5 s. Python runtime scheduling and native main-queue delay remain unmeasured.
- Now: a lightweight native_ui worker is started before the heavy setup imports. It requests the bar immediately before search setup or its first polling wait, then owns the bar/search field independently of provider/cache/layout work. ios_tabs.py supplies the same actions to the skin and native controller; there is one native owner. Recovery does not start a duplicate worker; standalone portrait service retains a fallback start. Missing/failed native frameworks restore the skin bar.
- INFO timestamps distinguish native worker entry, first native show REQUEST, full bootstrap entry and data readiness. A show request is not proof the UIKit view has appeared; Python startup and main-queue/UI work still need a phone capture. No fixed five-second win or restored 0.1 s launch is claimed.
- Five tests: immediate first show without provider/GUI modules, landscape exclusion, missing framework fallback, load-failure fallback, and early-entry/recovery contract. Existing glassbar/search actions and portrait generation regressions also run. No native framework changed and no IPA built.


## ISSUE-091 — Owner bug 1: Continue Watching redownloads a completed movie; retain Umbrella origin
Status: FIXED ON HOST / PINNED RESOLVER CONTRACT; device playback retest pending.
- Owner confirms the completed copy is playable in Google Drive / Library. Completed movies tapped in Continue Watching reopen Elementum buffering/downloading rather than use that existing copy. Attached screenshot shows this behavior for a reported completed movie. The owner also requires titles originally opened through Umbrella to resume through Umbrella. No new reproduction log was required to locate the source defects; the exact phone failure path is not yet established.
- Pinned TMDb Helper 6.18.1 source reveals an invalid local-player construction: `PlayerItemLocalMovie({'tmdb': ...})` supplies no `item.details`, which its real resolver accesses when building a ListItem. Use the proper movie/episode class with `player.dictionary`, retaining metadata and literal file/Drive actions. Reproduced the old AttributeError against the actual pinned resolver; corrected local movie, local episode and Drive paths pass that same resolver/ListItem contract with Kodi API stubs.
- Completed-copy checks now run before reusing the saved provider or asking for a player. Search the correct completed movie/show folder and the current app's standard Kodi Downloads location (covers stale absolute container settings); require a positive-sized matching file. Retain empty Elementum folder slots, exclude active-folder overlap from completed-folder claims, require 100% torrent completion for seeding files, and filter each matching file before choosing the largest completed version. Tighten title/year matching against unrelated titles/remakes/sequels.
- Continue Watching also checks the existing signed-in Drive › Kodi Downloads catalog, since the uploader defaults to deleting the confirmed phone copy. Use Drive's existing play route, without rescraping or presenting another download. Refresh cached misses before declaring the file absent; Drive HTTP failures are not treated as absence. Read requests use an eight-second timeout; uploads retain their existing 120-second timeout.
- Playing a completed local/Drive copy preserves the original provider and remembered version; record the playback location separately. With no completed copy, reuse the saved Umbrella/Elementum player. An unavailable saved provider or missing previously local copy stops with a message instead of substituting Elementum. A failed completed-copy lookup and TMDb resolver retry stop rather than start a replacement download. Ordinary explicit player selection can still change the chosen provider.
- Kodi iOS Watch Options version 1.4.2. Added 19 behavioral regressions; updated existing Drive, history and player tests. 140 affected host tests/12 suites pass; three checks exercise actual pinned helper resolver classes with dependency/Kodi stubs. Evidence: reports/continue-watching-validation.json. No live account/media access, native build, IPA or device success claimed. This fix remains in draft PR #8.
- Validation recovery: an old test asserted the literal text of a function call and failed after adding an argument. Replaced it with real routing/negative-path tests; retained the failure here rather than treating string presence as behavioral proof.
- Device acceptance after a separately requested build: (1) completed phone movie from Continue Watching, (2) Drive-only completed movie after phone cleanup, (3) Umbrella-origin title without a completed copy, (4) unavailable provider/offline Drive must not silently start Elementum, and (5) playback resumes at the expected position. Do not retest these changes on the unchanged build-141 and call that validation of this fix.


## ISSUE-092 — Search genre categories ignore Movies/Shows filter; lag during downloads
Status: CATEGORY ROUTES FIXED ON HOST; phone acceptance and multi-download lag remain open.
- Owner: Movies → Drama/Sci-Fi shows television series; Shows must likewise remain strictly television. Typed query + media filter already works (e.g. Lanterns) and must be preserved. Screenshot matches the hardcoded TV discovery path in every category tile; no extra reproduction log required to locate this source defect.
- Generated static tiles now condition their actions on the existing Portrait.Search.Type property at click time. Movies uses `discover/movie`, Shows uses `discover/tv`. Shared genre IDs retain their values; movie Sci-Fi/Fantasy maps to 878 OR 14, Action/Adventure to 28 OR 12, War to 10752. Reality and Kids are TV-only and hidden for Movies. All preserves existing TV-category behavior. No changes to typed-search routing/controller or the native search field.
- Pinned Kodi GUIStaticItem reads conditional item visibility and click actions; GUIAction snapshots matching conditions before execution. Checked against Kodi a3a448d26b8d560a65655dab2cd122994dc4e146. Pinned TMDb Helper 6.18.1's actual discovery translation methods retain media/genre constraints for all 22 supported routes with dependency stubs; no live TMDb/media requests.
- Found avoidable contention: tile artwork can invoke twelve background TMDb Helper listings on a first/stale Search visit. Publish cached artwork immediately, defer further cosmetic requests while off Search, a query is present, downloads/uploads are active, video plays or a modal is open; pace requests by 0.2 s and honor abort. Uses Notices.Active rather than adding engine polling. Existing artwork and tile gradients remain available while refresh waits. Cannot cancel an already-running listing. No evidence yet establishes all download-related lag causes or an actual phone speedup.
- Six new regressions cover all generated movie/TV routes, correct combined movie genres, TV-only visibility, cached artwork while blocked, abort and resumed/paced refresh. Existing typed-search, portrait, artwork, native UI, startup, notification, page, performance-budget and bootstrap tests are included in reports/search-categories-validation.json. Future requested CI runs include the new suite; this publication skips CI to honor the no-IPA instruction.
- Phone acceptance after a separately requested build: Movies → Drama/Sci-Fi must contain movies only; Shows → Drama/Sci-Fi must contain shows only; repeat switching types; verify typed search remains correct; compare search responsiveness with multiple active downloads and no downloads. Installed build-141 lacks these fixes. No IPA, native build, merge or device acceptance claimed; keep draft PR #8.


## ISSUE-093 — AirPlay forward seek stops; cancellation, 4K and format coverage
Status: SOURCE FIXES VERIFIED BY CLEAN HOST/SDK CI; actual Drive/TV performance, all-format acceptance and device verification remain OPEN.
- Owner supplied a screenshot (`video conversion: cancelled`) and a later playback log (1,565 lines, SHA-256 abc1311ef27c1fb8d970ad11e03c86accff5622d0de2f2a8921db0ccecda5dd5). Owner clarifies the screenshot is a new error variant; typical forward seeks stop playback. Raw log/private media paths and IDs remain outside GitHub.
- New log confirms Drive download proxy, 3840×1608 HEVC 10-bit/23.976 fps, advertised SDR. The TV receives 1920×804 H.264 through actual VideoToolbox + GPU transfer, so CPU fallback is not this capture's explanation. Conversions include 2.7–3.8 s per six-second segment; later request 4.8 s total. Audio requests reach 7.0/8.4 s. Large seek to about 52:06 has repeated requests waiting up to 26.7 s before final `session stopped` errors. This capture does not contain the screenshot's exact segment-37 error.
- Reproduced screenshot-class failure in the old server scheduler: concurrent forward request cancels a connected foreground conversion and produces HTTP 500 plus fatal message (two of twelve targeted checks fail). Now cancel only speculative jobs; clear background ownership before releasing its lane so a stale marker cannot cancel the next foreground conversion. Prioritize foreground work and distinguish typed cancellation from genuine conversion errors. Slow-request diagnostics separate lane wait from production; genuine errors remain visible.
- Expanded format tests exposed VP9+Opus rejection before either bridge could run: the segment planner required a copy-compatible track. Allow planning on decodable video while retaining no-copy selection, making conversion mandatory. Unsupported conversion now reports a clear failure instead of succeeding with sound only. AVI/MPEG-4/MP3 and WebM/VP9/Opus media/timeline tests pass.
- 1,095 native host checks and 33 Python/static tests pass. An actual 3840×2160 10-bit HEVC fixture verifies downscale, tail seek/keyframe/decoded frames and backward seek; it is six fps and uses the Linux MPEG-4 Part 2 test encoder. No iPhone throughput, VideoToolbox/H.264 output or TV acceptance claim. Corrected an existing synthetic PQ fixture that lacked frame transfer metadata on this host; failure and recovery retained in reports/airplay-seek-validation.json.
- Remaining work and compatibility matrix: docs/AIRPLAY.md. Long Drive source/production delay is not fully diagnosed; current source still has MP4 direct-routing, AV1, additional demuxer/decoder, HDR tone-mapping/Dolby Vision and bitmap-subtitle gaps. No universal every-file support claim. Retest small/large/repeated seeks on phone/Drive/active Elementum, subtitles on/off, after a separately requested build.
- Source-only staging in draft PR #8. Published framework pin stays r11. A future requested IPA must first build/publish a NEW KodiAirPlay framework release and verify/pin its hash; reusing r11 will omit these C fixes. No workflow dispatch, native framework build, IPA, release or merge.


### ISSUE-093 continuation — compatibility expansion requested now
- Owner explicitly asks to fix source gaps now, then says resume. Same draft PR #8, no IPA/merge. Source now inspects MP4/MOV codecs, retaining copy on capable routes and conversion for other receivers/profiles; HLS remains native. Native Dolby Vision profile-5 MP4 with compatible audio preserves the original direct route.
- Add checksum-pinned dav1d 1.5.3 (BSD-2-Clause) and iOS AV1 VideoToolbox request with software fallback. Expand legacy container/decoder and audio bridge coverage. Real AV1, WMV/WMA, FLV, Theora/Vorbis, MPEG-PS/MP2, RM, WTV, NUT/float PCM and ProRes/24-bit PCM conversion/seek tests pass.
- HDR correction: pinned FFmpeg 8.1.1 does provide tone/gamut mapping through its frame API; the previous legacy caller bypassed it. Use high-precision RGB mapping, downsize before the expensive map, preserve HDR metadata and retain SDR GPU behavior. Pixel checks caught a neutral-chroma defect in managed YUV output; the final RGB-to-YUV pack avoids it. PQ/HLG and full HDR media tests cover actual pixels, not just tags. Phone speed/color acceptance pending.
- Open-GOP MP4 sample indexes contain decode timestamps with varying presentation offsets. A constant shift failed receiver alignment tests. A small shipped LGPL patch exposes existing MOV table presentation timestamps with no media scan; copy/conversion alignment now passes. Raw MPEG-video probing and sparse-index checks also fix program-stream admission and giant-segment planning. The patch applies to clean pinned upstream source and matches the compiled file.
- Embedded PGS/DVD/DVB/XSUB palette burn-in uses a 32 MiB/256-rectangle cache, time/clear handling, scaling/clipping/alpha and backward seek. Actual synthetic PGS packets and burned-video comparison pass. Additional I/O timing separates source wait/reconnect from conversion production for later Drive diagnosis.
- Remaining limits: profile-5 Dolby conversion requires an RPU-aware renderer; native routing test is synthetic configuration, not color validation. External bitmap files and arbitrary HLS codec conversion are not implemented; not every enabled codec/profile has an individual fixture. Long Drive seek timing and iOS hardware/24–60 fps/TV acceptance remain device-unverified. Evidence: reports/airplay-coverage-validation.json and docs/AIRPLAY.md. Framework pin remains r11; no release or IPA was produced.


### ISSUE-093 continuation — Drive transport and external bitmap inputs
- Bound HTTP probing to 256 KiB and following ranges to 1 MiB, with keep-alive where supported. This limits the pinned Drive proxy's open-ended chunk growth/wasted reads; extra request latency and sustained high-bitrate performance still need device results.
- Replace the retry path's reused AVIO context and nested HTTP backoff with fresh contexts at the requested offset under one monotonic read deadline. Keep the existing configured timeout and explicit stop. Previous committed reader fails two transport regressions; a synthetic one-second stall budget took 5.211 s before, about 1.002 s after. This is not owner movie-seek timing.
- Add local external SUP and IDX/SUB demuxers, bounded/lazy bitmap rendering, future clear retention and backward replay, without scanning movie bytes for a long external cue. Connect app subtitle discovery/selection; require IDX's companion data. Later read failures propagate through conversion. Real PGS/DVD decoder, pixel, long-cue, far/backward/clear/cache and whole burned-video comparisons pass in focused validation. Missing/corrupt input checks retained.
- Remaining: embedded fresh-seek lookback can miss very long cues; external multi-language VobSub currently chooses its first supported stream. Dolby profile-5 rendering for incompatible TVs, arbitrary HLS conversion, full iOS compilation/TV acceptance and long Drive seek/4K throughput are still open. Framework r11 pin unchanged; no IPA, framework release, workflow dispatch or merge. Latest evidence/totals: reports/airplay-coverage-validation.json.


### ISSUE-093 continuation — close renderer/subtitle source gaps; native candidate validation
- Add validated profile-5 RPU polynomial/MMR reshaping, nonlinear offsets/matrices, PQ transfer and RPU/HPE linear conversion before SDR tone mapping, retaining high precision/source mastering luminance. Profile-5 files now use compatibility conversion across receivers; missing RPU errors explicitly. Pinned libplacebo LGPL attribution/full licence shipped; no iOS libplacebo/Vulkan dependency.
- Independent libplacebo comparison passes 172,800 channel samples: mean absolute luminance error about 0.0105 nits, maximum 0.3604 nits. Negative control ignoring RPU differs substantially. One-dimensional PQ tables replace a rejected inaccurate 3D LUT. Test image is synthetic IPT from physical RGB with generated RPU metadata, not owner media; MMR orders/cross terms also have exact algebraic pixel tests.
- Old embedded-subtitle preroll discards video and may scan until the next caption/clear beyond the target. Observe video timestamps, stop at the target, widen cold lookback when no display state is recovered, retain sequential coverage. Real 59-second PGS cue fresh/far/backward/decoded-pixel tests and scan-end diagnostics added. Owner log confirms embedded subtitles were selected; full 26.7-second cause/resolution remains device-unverified.
- External VobSub language aliases follow Kodi's selected language and persist through replay. Distinct English/Spanish bitmaps verify selection. Corrected the generated second-language IDX byte offset after its initial test failure. Initial native-test compile also needed the fixture_dir forward declaration; obsolete source assertions and generated-mux timestamp failure retained in validation notes.
- 1,381 native checks plus 35 Python/static checks pass. Isolated validation/airplay-source push is for host and iPhoneOS framework candidate only; no IPA/release workflow trigger on that branch. PR stays draft with skip-ci commits. Source-lock published r11 pin unchanged. Native result and device acceptance are recorded separately in the coverage report; no perfect/every-file/device success claim.


### ISSUE-093 final automated verification — 2026-11-05
- Clean run https://github.com/onlykappa/Kodi-Ios/actions/runs/41946561571 passes both jobs: 1,385 host checks / zero failures and iPhoneOS arm64 framework compile, required symbols present and source availability warnings resolved. 35 Python/static checks and independent numerical color comparison pass.
- Confirmed RPU failure by downloading the synthetic CI movie: an extra trailing NAL zero causes FFmpeg 8.1.1 to misdetect DM v2 metadata. Shipped LGPL padding patch fixes the exact reproduction; 29 focused checks pass with CRC validation and deliberate padding. Original parser/insertion-order hypothesis was disproved; all failed attempts retained in the report.
- Cancelled speculative decoder/source is retired before reuse; preroll stops at target video timestamp; long cues, VobSub language, profile-5 rendering and format/HTTP seek regressions pass. Test source: b148d23f819b5e427c294ed5a075aafbabf858f6; isolated CI differs only by a validation marker.
- Physical iPhone/Drive/Roku acceptance still pending. No IPA, release or merge. Published r11 pin unchanged; a future authorized IPA requires a new verified framework release/pin. Evidence: reports/airplay-coverage-validation.json; no universal/device success claim.

## ISSUE-094 — Owner bug 4: downloaded Library, refresh and phone-file reconciliation

- **Reported:** completed movies/shows missing from Library; grey `..` tile opens “The media route is incomplete.” Owner requests manual refresh and Settings › Library scan to upload missing phone videos to Drive and remove verified phone duplicates.
- **Causes confirmed in source:** plugin root treated navigation as an incomplete media request; no completed-phone listing; Drive TV only included folders and missed loose episodes; five-minute cached listings; upload invalidation skipped earlier successful files when a later batch transfer failed. Drive folder creation also treated a failed lookup as no folder, potentially creating duplicate folder branches that first-match discovery ignored.
- **Changes:** real root directory; completed phone and verified finished-seeding discovery; local show episode navigation; loose Drive episode filtering; all matching Drive folder branches/pagination; HTTP folder failures stop creation; manual refresh in Library/context/header and Settings; visible-page membership polling with busy/selection guards. Foreground artwork uses cache only; bounded background hydration yields during playback/transfers and cannot overwrite newer cache with stale foreground data.
- **Phone scan:** Settings › Library › Scan iPhone files for movies and shows selects Kodi Downloads or another accessible local folder. Index all app-created Kodi Downloads movie/TV branches, hash in bounded memory, upload missing media and remove duplicates only after an unchanged source, matching size/MD5 and fresh non-trashed Drive metadata. Name/size alone is insufficient. Automatic uploader now verifies checksums too and shares a cross-process transfer lock. Active/default/stale-sandbox torrent roots, symlinks, samples/partials, empty files and app data are excluded. Errors/cancellation retain unverified originals.
- **Verification:** **258 tests across 15 suites pass**, plus project/iOS static and diff checks; exact results/source hashes are recorded in reports/library-downloads-validation.json and docs/BUG-4-PROGRESS.md. Tests include actual plugin/directory dispatch with Kodi API stubs and local HTTP upload/verification integration; no live owner account changes.
- **Device acceptance pending:** complete a movie and episode; observe phone/seeding and Drive appearance, refresh an empty Library, navigate `..`, play exact episodes including specials, scan a missing file and a duplicate, verify Drive playback and phone cleanup, cancel a scan and retry offline. iOS permits only Kodi's files and folders made available to it. Source tests cannot establish these phone outcomes. No IPA, release or merge; continue in draft PR #8.

## ISSUE-095 — Launch shows logo, then Kodi splash, then menus; tab bar appears last

Status: SOURCE CHANGED; native r22/r5 builds and phone timing pending.
- Owner logs (2026-11-03): Home active 0.5-0.9 s after Kodi's first log line; first Python output 1.65-4.5 s after Home; the Python-driven bar cannot precede that. Timeline in docs/PERFORMANCE.md.
- Kodi splash off via special://xbmc/system/advancedsettings.xml (applies to existing installs); launch-screen logo replaced by a black PNG of the same size.
- Kodi executable r22 (staged) drives KodiGlassBar r5 (staged) from CApplication::Process with the add-on's rules and tab actions; the add-on attaches (owner flag) and keeps only the Search field. Old executable or framework: unchanged add-on behaviour.
- Static skin rows before Python considered and rejected (static items cannot carry the rows' art, playable semantics or context entries). No IPA built; no phone timing claimed.

## ISSUE-096 — Build 142: Home rows missing, app quits about 35 s after launch

Status: ROWS AND CPU-KILL FIXES IN SOURCE; device evidence pending.
- Owner log (build 142, 2026-11-05): Kodi read the skin includes from 1080i at 04.65 s, before the screen turned portrait (05.87 s, "Screen size out of step"). Kodi then reloaded each window for the portrait layout but not the includes, so Home logged every portrait variable as undefined (`Portrait_Hero_Art`, `Portrait_Card_Art`, `Portrait_Cache_Row_*`). With no row content, tab taps failed to focus rows 4000/14000/24000.
- Fix: the same variables are also written to `1080i/Includes_Portrait.xml`, and one include line (added once) in Fuse's `1080i/Includes.xml` loads it, so they are defined whichever folder Kodi reads first. Both files count as written by us in the portrait fingerprint. Test: `test_variables_defined_when_kodi_reads_1080i_includes`.
- Crash: the Kodi log just stops at 06:12:40 with no error. The owner's iOS report `Kodi.cpu_resource_fatal-2026-11-05-061610.ips` (r22 binary, UUID 861CCE81, symbolicated with llvm-symbolizer) says iOS **killed the process for CPU use**: 48 s of CPU in 53 s (91%) against a limit of 80% over 60 s, while Kodi was not the frontmost app in 9 of 12 samples. 765 MB footprint, so not a memory kill.
  - 7 of 12 samples: `WSDiscovery::CWSDiscoveryListenerUDP::Process`, mostly in the kernel (Kodi's SMB/Windows-network discovery listener spinning). Fix: one-time `services.wsdiscovery` = false (bootstrap `phone_housekeeping`); Kodi stops the listener when the setting changes (NetworkServices.cpp). Nothing here uses SMB.
  - Python samples: `builtin___import__` → `builtin_compile` → `Py_CompileStringObject`, i.e. modules compiled from source. The bundle is read-only and shipped no .pyc for the standard library (1089 .py, 0 cached) or most add-ons (TMDb Helper 371, ResolveURL 318, Burst 224 files). Fix: the IPA build precompiles both with CPython 3.11 as unchecked-hash .pyc (`build_customized_ipa.precompile`, setup-python 3.11 in import-review.yml); the build fails if os/json .pyc are missing from the IPA.
  - Not device-verified. The two 2160p torrents resuming on the phone at launch remain worth watching.

## ISSUE-097 — Build 145: downloaded movies grey in Library; phone copies of Drive videos stay on the phone

Status: FIXED IN SOURCE; device evidence pending.
- Owner screenshot and log (build 145, 2026-11-05): Library › Movies showed Hell House LLC, Inception and The Blair Witch Project grey (no poster). All three played from `Documents/Kodi Downloads/Movies/<Title (Year)>/` on the phone; the Drive items had art. Rows on Home now load (listing cache 5–30 ms per row), and Kodi did not quit.
- Grey cards: the visible-page art worker (library_watch) skipped while `Notices.Active` was 'true', which is the case for as long as any Elementum download runs (one was running at 12 MB/s). Parsing and TMDb lookups for the three file names were checked on the host and all return posters. The download condition is removed; art still waits for playback, dialogs and page loads.
- Phone duplicates: the automatic uploader (`driveupload.run_once`) never checked Drive for an existing identical copy (only the manual "Scan iPhone files" did). It now lists Drive › Kodi Downloads once per pass (`library_scan.remote_files`), skips the upload when size + MD5 match with fresh Drive metadata, and removes the phone copy under the existing verification rules. With "Remove the phone copy" off, a file already on Drive is remembered and never uploaded or hashed again.
- Also: the first upload pass runs 30 s after start (was 120 s; the owner's log ended at 91 s with no pass), each pass logs what it found, and background hashing is paced to half a core (CPU kill, ISSUE-096).

## ISSUE-098 — Build 146: Library shows listed three times, pages titled "Kodi iOS W", bare downloaded-show page

Status: FIXED IN SOURCE; device evidence pending.
- Owner screenshots (build 146): Library › TV Shows listed Lanterns three times. The same show came from the phone episode file, a season pack still seeding (folder "Lanterns (2026) …", so a different year) and the Drive folder. The page header read "Kodi iOS W" (Container.FolderName falls back to the add-on name when the page is opened from the Library tile). The show page had no background, no episode names, plots or stills, and the same episode twice (phone + Drive).
- One card per downloaded show (same name ignoring case, punctuation and year; Kodi's own library rows untouched). It opens `?action=library&type=tv&show=…&merge=1[&folder=…]`, listing the phone's and Drive's episodes. A movie both on the phone and on Drive shows once (the phone copy).
- Show page: each episode once (phone copy first), in season/episode order, with the show's TMDb background and poster (`tvshow.fanart`/`tvshow.poster` for the existing show header) and TMDb episode name, plot, still, runtime and air date (`drivelibrary.season`, cached; fetched by the visible-page worker like posters).
- Titles: "Downloaded Movies", "Downloaded TV Shows" or the show name (`Container.PluginCategory`, now used by `Portrait_Page_Title` before the folder name). Test: `scripts/test_library_pages.py` (in CI).

## ISSUE-099 — Owner request: the video player's back button everywhere

Status: DONE IN SOURCE; device check pending.
- Owner (build 146, screenshot): prefers the video player's back button (a bold white chevron with no circle, 104 in a 150 touch area) to the 108 glass circle with a 46 glyph used on the other pages.
- `portrait.nav_button` draws back and refresh that way (same size on the phone in both layouts) and is used for: video/Library/episode pages (back + refresh), Choose a version, Notifications, and the Settings header (Settings, Accounts and the pages built on it). The glyph dims while focused. Test: `test_back_and_refresh_look_like_the_player_everywhere`.

### ISSUE-098 screenshot continuation — downloaded seasons / Play and Continue

- Owner's Claude screenshots showed the unfinished follow-up: downloaded Lanterns still used a bare episode page, with no logo/genres/Play and an extra grey play tile; movies/TV could show the Watch add-on name.
- Downloaded shows now return seasons and season-specific episode routes, cached full-show metadata and exact completed-file Play/Continue state. Background fetches remain bounded; metadata is also allowed during downloads as fixed by Claude. All matching Drive folders participate, with phone copies preferred. Bookmark reads batch local directories; plugin paths never trigger filesystem bookmark RPCs.
- Actual local/Drive playback resolver retains resume and provider/version history, and clears unrelated history when TMDb identity is unavailable. Returning from playback refreshes the button after progress changes. Refresh stays in header/context instead of a fake episode folder; non-episode decorations are hidden. Titles use show/plugin category fallbacks. Watch add-on version 1.4.4.
- Evidence: reports/downloaded-show-validation.json; 362 tests/24 suites pass. New native layout behavior is tracked in ISSUE-100; phone acceptance pending.

## ISSUE-100 — Show page scrolls only the lower episode list

Status: FIXED IN SOURCE, NATIVE PATCH STAGED; pinned r22 lacks the new code.
- Root cause: portrait seasons/episodes lived in a fixed lower list below an unscrolling header. Simply nesting another vertical list does not help because Kodi's child list captures same-axis gestures.
- One portrait Videos group (window 10025, group 9900, lists 52/60) now contains header, actions, plot, seasons and a full-height lazy episode viewport. A single native pan delta moves the header first then episode offset; reverse gestures rewind episodes before restoring the header. Short seasons avoid extra blank extent, edge/inertial scrolling clamps, horizontal chips retain independent movement, and keyboard focus keeps ordinary scroll-into-view behavior. Touch selection cannot jump the header away.
- A downloaded-show-only parent-row guard suppresses Kodi's synthetic `..` item so it cannot occupy a blank season/episode slot; back navigation remains available. Unrelated native patch sections are preserved byte-for-byte.
- Validation: production method bodies compiled/executed with GUI geometry stubs, scoped parent-row branch compiled/executed, generated layout/visibility checks, 44 portrait regressions, full patch applied against 30 original files at Kodi a3a448d26b8d560a65655dab2cd122994dc4e146. Applied-source comparison changes only five intended GUI files. Total 362 tests/24 suites pass; first formatting/interpreter failures and successful rechecks retained in the report.
- Remaining: full iPhoneOS SDK build/release/verified executable pin, then actual phone touch/momentum, short/long seasons, local/Drive resume and visual acceptance. No new native build, IPA, release or merge performed; current executable pin stays r22.

## ISSUE-101 — Notifications › Preparing row: two text lines overlap (build-152)

Status: FIXED IN SOURCE; device check pending.
- Owner screenshot (build-152): "Step 3 of 3 · Preparing audio · 40% · 8 remaining" was drawn over "…one file · source resolution"; the title was a raw release name and "8 remaining" appeared twice.
- Root cause: the upload card drew its status line (left) and a fixed hint (right) as two labels in the same box (`SIDE+184, 158, w-210`); the preparation card was a string-replaced copy of it. The download card did the same with progress (left) and speed (right). The hint also used `DIM` (≈2.2:1, below the text-contrast minimum).
- Fix (`portrait.notices_page`): one `transfer()` builder for upload and preparation cards with one label per line (title, summary, bar, status); the hint moves into the summary ("Movies · then off the phone"); the download card's progress and speed share one truncating line; section summaries and timestamps get reserved widths and readable grey; titles go through `drivelibrary.display_title` ("Lanterns · S1 E1", "Inception (2010)"); the preparation count appears only in the summary. Text widths measured with Inter: typical lines 389–678 of 762 units; longer titles and folders truncate.
- Regression: `test_notices.OverlapTests` checks that no two labels on the page share space (it caught two further 2–4 unit box overlaps, now fixed), that the detector flags the build-152 layout, and that no `DIM` text remains. Policy: docs/design/APPLE-UI-POLICY.md (PR #11) §4.2.

## ISSUE-105 — Portrait pages drawn 9 % too tall; Activity sheet off the bottom; pill without a picture (build 154)

Status: FIXED IN SOURCE (local draft, not pushed: owner testing); rig and device checks pending.
- Owner screenshot (build 154, device): the Activity sheet's bottom runs off the screen, the ring around the app tile is an oval blob, and the owner wants the pill to show a photo of what is downloading instead of the blue app tile.
- Root cause (confirmed in Kodi 21.3's xbmc/addons/Skin.cpp `closestRes` and `RESOLUTION_INFO::DisplayRatio`): Kodi chooses a skin resolution by the ratio its `aspect` *label* states, not by its width and height.
  - The portrait entries were labelled `9:19.5` (0.462) and `9:16` (0.563). On the iPhone 16 Pro's 0.517 safe area, `9:16` was closer, so every portrait page was drawn on 1080 × 1920 and stretched into the 1080 × 2090 space it was designed for.
  - The result: everything 9 % taller (rings and circles were ovals: the screenshot's tile ring is 116 × 128 px, the bell 90 × 95), and anything placed by absolute position near the bottom 170 units low. The sheet's top measured exactly at 2090 − 570 in 1920-unit space.
  - The desktop rig (603 × 1167, the same ratio) had the same choice, which is why the round-3/4 rig renders showed the sheet cut off too.
- Fix:
  - The portrait entry is labelled with its true ratio, `1080:2090`. `9:16` stays for home-button phones.
  - `add_resolutions` now also upgrades a phone's existing writable skin copy on every start. Kodi reads the skin's resolutions when it loads the skin, so the change shows from the next start.
  - The pill and the Activity sheet rows show the TMDb poster of the download (or upload) inside the progress ring, cropped to the rounded tile. It comes from the Library's cached `drivelibrary.artwork` with TMDb Helper's key, is looked up once per title in a background thread, and falls back to the app tile while loading or when there is no match. A finished job shows the green check.
- Expect every portrait page to look about 9 % shorter (as designed), with things previously cut off at the bottom now visible. This needs a rig re-render and an owner check on the phone.
- Regression: `test_portrait.ResolutionChoice` (Kodi's rule replayed: 16 Pro → 1080 × 2090, old labels → 1920, home-button phones → 9:16, in-place upgrade once), `test_activity.Posters` (4).
## ISSUE-103 — The same show in two Drive folders, the same episode prepared twice (build 152)

Status: FIXED IN SOURCE; device check pending.
- Owner screenshots (build 152): Drive › Kodi Downloads › TV Shows held "Lanterns" and "Lanterns (2026)", the same show, each with S1 E1. Both were queued for preparation ("7 remaining"). The owner asked for a duplicate check before any uploading or downloading, then (DEC-028) for the extra copy to be deleted and for a check before Elementum downloads.
- Root cause: upload folders were named from each release's file name ("Lanterns.S01E01…" gives "Lanterns", a release with the year gives "Lanterns (2026)"). Duplicates were only identical bytes (size + MD5), so two releases of one episode were both uploaded and both queued.
- Fix:
  - One rule, `drivelibrary.media_key`: the same episode means the same show name, ignoring case, punctuation and year (the Library's merge rule), plus the same season and episode. The same movie means the same title and year. Copies whose named years disagree are never treated as one: "The Office (2001)" and "The Office (2005)" are different shows. A bare `S01E01.mkv` in a "Season 1" folder gets no key.
  - Before an Elementum download (`download.py`, using `ios_downloaded.completed_copy`, the same phone + Drive lookup as Continue Watching):
    - A movie or episode already downloaded asks "Download again?" and names where it is.
    - The episode chooser marks downloaded episodes, and picking them asks first.
    - A whole season says how many of its episodes are already downloaded.
    - A failed check never blocks the download.
  - Before an upload: an episode goes into the show's existing Drive folder. If Drive already has the same episode or movie at equal or higher resolution, the phone copy is the extra one. It is removed once Drive's copy is confirmed with fresh metadata, and only with the "remove phone copies" setting on (otherwise it is kept and reported once). A seeding torrent is removed through Elementum. A better phone copy is uploaded, verified, and then the worse Drive copy goes to Drive's Trash. Settings › Library scan follows the same rule.
  - Before preparation downloads a Drive file: one copy per episode or movie is kept. The kept copy is chosen in this order: already prepared, then being saved or with working files, then the highest resolution, then the largest. Once the kept copy is confirmed on Drive, the others go to Drive's Trash, along with a show/release folder left empty (never Kodi Downloads' own folders). A copy being saved, or changed since it was listed, is never trashed.
  - Deletion on Drive is always to the Trash, restorable there for 30 days, never permanent. Every removal produces one notification naming what was kept and what went.
  - "Ready for Kodi and AirPlay" names the title ("Lanterns · S1 E1"), not the file.
- Regression: `test_drive_library.Duplicates`, `test_drive_upload.SameEpisode` (6), `test_prepare_downloads.OneCopyEach` (8: best copy kept, trash plus empty folder, shared folder kept, prepared or in-progress copy wins, unconfirmed or changed copies kept, different years), `test_library_scan` (same movie replaces the phone copy only when confirmed; different years upload), and `test_updates_calibration.AlreadyDownloaded`.

## ISSUE-104 — Owner sees no movies being converted (build 156)

Status: FIXED IN SOURCE (local draft, not pushed: owner is testing build 156); device check pending.
- Owner: "check if the auto converter starts at launch because I don't see any files being converted and I know all my movies need to be", and asked for a Settings entry to check the library.
- Launch: the service's first pass runs 5 s after start (idle, Drive signed in, setting on). The owner's build-152 screenshot showed it preparing Lanterns, so it starts.
- Two queue bugs could keep every movie waiting:
  1. One video Drive could not describe (`metadata` error) aborted the whole launch scan, so nothing after it was queued, on every pass.
  2. The queue only resumed a half-downloaded video (to save phone space). If that video was in a retry wait (low space, network), nothing else could start, for up to an hour each time, indefinitely.
- Fix:
  - The scan skips an unreadable file (keeping its existing work) and records totals: videos, ready, unreadable, checked time.
  - A stuck half-downloaded video no longer holds the queue. A resumable one still goes first, and every job checks free space itself.
  - New Settings › Library › Kodi and AirPlay › **Check library for conversion** (also in the add-on's Google Drive settings). It asks the service to check now; a conversion in progress pauses and resumes where it was. It then shows how many videos are ready, waiting or paused, with the reasons.
- Regression: `test_prepare_downloads.LibraryCheck` (7) plus the updated service wiring test.
- Open question for the owner: are the movies in Google Drive › Kodi Downloads › Movies? Videos elsewhere on Drive are not scanned.

## ISSUE-106 — "Best" 4K source for Fall (2022) downloaded Fall.2.Deadpoint.2026 (build 156)

Status: FIXED IN SOURCE (local draft, not pushed); device check pending.
- Owner screenshot (build 156): after choosing Fall (2022) › 4K › the best source, Elementum's buffering dialog showed `Fall.2.Deadpoint.2026.2160p.4K.WEB.x265.10bit.AAC5.1-[YTS.GG - YTS.BZ].mkv`.
- Root cause: the source check (`source_match`, run on every provider's results in Burst) is correct for this name: it returns "wrong title" for the 2026 sequel and accepts `Fall.2022…`. But some sites (YTS look-alikes such as YTS.GG/YTS.BZ) label each result from their own movie catalogue ("Fall 2022 2160p"), so the label passed. The torrent's real name only exists once Elementum has its metadata, after the choice was made.
- Fix: `source_guard.py`, a service thread reusing the shared engine list every 2 s.
  - Every torrent added after a source search is judged against the search current when it first appeared (so several chosen episodes never judge each other), for 5 minutes, once its real name is known.
  - A clear mismatch stops the download: for a film, another title or year, or an episode; for a show, another show. The torrent and its files are removed, with a Notifications › Problems entry ("Fall.2.Deadpoint.2026… is not Fall (2022) (wrong title)… choose another version").
  - Uncertain names (no year, hash-only names before metadata), torrents that were already there, searches over 30 minutes old, and a hidden source the owner chose deliberately are left alone.
- Not changed: Elementum's own ranking of the "best" source (it re-sorts Burst's results by its quality/seeds setting).
- Regression: `test_source_match.WhatTheTorrentReallyIs` (7, including the owner's exact name and the several-episodes race).

## ISSUE-107 — AirPlay refused for every prepared movie; preparation stuck on phone space (build 157)

Status: FIXED IN SOURCE; device check pending.
- Owner (build 157): "AirPlay won't work at all" ("AirPlay: cannot open the stream (Connection refused)") and repeated "Video preparation paused: Free phone space is needed" (5 times). The phone had about 51 GB free of 256 GB.
- AirPlay root cause (kodi.log): KodiAirPlay was given `http://10.0.0.247:57527/…/Scary.Movie…mp4`, the Wi-Fi address of the Google Drive add-on's helper, which only answers on 127.0.0.1 (the same refusal as build 132). `cast.py` used the phone's own link only for files that were not Apple-playable. Prepared movies are `.mp4`, so every prepared movie got the Wi-Fi link. Fix: `cast.airplay_source`. A converting framework (r5+) always reads the video itself and gets the 127.0.0.1 link; an older framework keeps the Wi-Fi link for Apple's player.
- Space root cause: preparing a video needs the Drive file and the prepared copy on the phone at the same time (about twice its size; the native step takes local files). The queue started videos without checking that, kept a stuck video's partial download on the phone, and notified on every retry.
- Fix:
  - A video starts only when twice its size plus a margin fits while leaving 5 GB free for the owner (`KEEP_FREE`). Videos that fit go first.
  - A half-prepared video that cannot finish gives its space back.
  - Running out midway frees the working files quietly and waits.
  - "Waiting for phone space" is notified once when the list grows; other problems are notified once per video and reason.
  - Settings › Check library for conversion shows how many videos wait for space.
- Not solved here: a video larger than (free space − 5 GB) / 2 still waits. Halving the need means reading straight from Drive instead of downloading first, which requires a KodiAirPlay native change (local-path-only input today) and a macOS framework build.
- Regression: `test_prepare_downloads.NeverRunsOutOfSpace` (5), `test_airplay_remux.PhoneSource.test_a_prepared_mp4_also_uses_the_phones_own_link`.

## ISSUE-108 — Preparation must not download movies first (owner, after build 157)

Status: IN SOURCE; KodiAirPlay r14 build, then device check pending.
- Owner: "Please have it read from the drive as my storage can't handle large scale downloads." Before this, a movie needed its Drive file and its prepared copy on the phone at once (about twice its size; ISSUE-107).
- Native (KodiAirPlay r14, `kr_prepare.c`): probe and prepare accept `http://127.0.0.1:` sources as well as local paths (loopback only, never the internet), opened with bounded timeouts, reconnects at the same offset and Range seeks. The spool passes already read through `kr_source`, which handles HTTP. `kodi_airplay_prepare_streams()` (exported) tells the add-on the build can do it. Host test: `test_preparation_http` prepares two fixtures through the range server, gets byte-identical video packets to the file version, and refuses a non-loopback URL.
- Add-on: `drive_stream.DriveStream`, a 127.0.0.1 server (random session secret, registered Drive files only) that answers byte ranges by fetching them from Drive as the converter asks; nothing is written to the phone. With r14, `prepare_downloads` streams instead of downloading, skips the local-copy checksum (a Drive change meanwhile is still refused by `replace()`'s fresh version/checksum check, and the output is still validated for resolution, HDR and duration), deletes any copy an older build left, and plans space for about 1× the movie (`space_needed(item, streaming=True)`). An older framework keeps the download path.
- Trade-off: more data is read from Drive (a movie whose audio needs converting is read twice), in exchange for half the phone space.
- Regression: `test_prepare_downloads.StreamFromDrive` (8).

## ISSUE-109 — "Check library for conversion" did not seem to work; no view of what is ready (owner, after build 157)

Status: FIXED IN SOURCE; device check pending (build 158).
- Owner: "when i click library check for conversion it doesnt seem to work, I want it to open a menu showing me whats converted and is good to go and what still needs to be converted or if its still downloading."
- Root cause: the row asked the service for a check and then waited up to two minutes behind a progress dialog for a plain-text summary; while a video played or a long check ran, nothing visible happened, and the summary gave counts, not videos.
- Fix: Settings › Library › Library status (owner-approved mockup, `docs/design/library-status-mockup.html`), skin `library_page.py`, rows `library_rows.py`, controller `library_status.py`. Every video in Google Drive › Kodi Downloads grouped as preparing now, downloading, waiting (in line, waiting for phone space, retrying after a problem), ready for Kodi and AirPlay, kept as it is; a ring with ready of total, phone space, four filters, Check now, and a details sheet per video. Its actions (Prepare next, Try again now, Keep as it is, Prepare it after all) go to the service through `preparation-requests.json` (`prepare_downloads.request` / `Queue.apply_requests`), so the page never writes the queue's state. The library check now records each video (`state['library']['items']`).
- Owner (build 158): "the buttons i press better work". A choice made while a video was being prepared only reached the service after that video (it reads choices between videos), so the page looked as if nothing happened. The page now shows a choice at once (`prepare_downloads.apply_to` on a copy of the state, with `pending_requests`), the service wakes within 5 s for one, and a choice with preparation turned off asks to turn it on instead of doing nothing.
- Regression: `test_library_status` (32): view, rows, filters, details actions, requests applied once, kept videos skipped, every button at least 44 pt, ids and properties the controller uses, wiring; `TapEveryButton` runs the real controller against a fake Kodi and taps Back, Check now, the four filters, Show all, every row action (Prepare next, Keep as it is, Prepare it after all, Try again now), the sheet's ✕, the dimmed backdrop and the back key.

## ISSUE-110 — Library status did nothing when tapped (build 159)

Status: FIXED IN SOURCE; device check pending.
- Owner (build 159, kodi.log): tapping Settings › Library › Library status did nothing. Every tap logged `RuntimeError: No valid addon id could be obtained` at `library_status.py` `xbmcaddon.Addon()`.
- Root cause: scripts started as `RunScript(service.kodi.ios.bootstrap,page)` run through `default.py`'s `runpy`, so Kodi cannot tell which add-on a bare `xbmcaddon.Addon()` means. The old Check library for conversion (`prepare_check.py`) had the same call, which is why it "didn't seem to work" (ISSUE-109). The fake Kodi in `test_library_status` accepted the bare call, so the tests passed.
- Fix: both scripts name the add-on (`Addon('service.kodi.ios.bootstrap')`). The fake Kodi now refuses a bare `Addon()` as Kodi does.
- Regression: `test_library_status.EveryScriptNamesItsAddon` (no RunScript page calls a bare `Addon()`); `TapEveryButton` runs the real controller against the strict fake.

## ISSUE-111 — Kodi uses about 10 GB of the phone (owner, build 159)

Status: PARTLY FIXED IN SOURCE; what the 10 GB is will show on Library status (device check pending).
- Owner: "does this fix why kodi is eating 10gb?" The bundled log showed only startup, so the 10 GB could not be attributed from it.
- Found while checking: a video whose preparation failed, or that the owner chose to keep as it is, kept its half-made working files until its next try (or forever when kept). With KodiAirPlay r14 a streamed preparation cannot resume, so those files were only taking space.
- Fix: `Queue.tidy()` before every video: working files stay only for a video that carries on where it was (waiting, paused for playback, saving to Drive); failed, kept, blocked, done and unknown ones give their space back at once. Library status's Phone space card now measures what Kodi keeps on the phone (preparation, Elementum downloads and data, videos on this iPhone, artwork, temporary files, add-on downloads and data; each file counted once) and names the two largest, and its bar shows Kodi's share.
- Regression: `test_library_status.PhoneSpace` (5).

## ISSUE-112 — Tapping a notification should show its log (owner, build 159)

Status: IN SOURCE, not yet built (owner: "dont build this just have it ready for next round"); device check pending.
- Owner: "when i tap a notification it brings me to that log." Kodi's own pop-ups ("Kodi iOS Automatic Setup and Recovery… Check the log for more information.") said only that, and a row did nothing unless the message carried an action.
- Kodi writes a new kodi.log at every launch, so the lines are kept with the message when it arrives: the bootstrap service's bell loop (`notices.publish`) calls `notices.attach_logs` with `special://logpath/kodi.log`; each new message gets, 2 s after it arrived, the records from 90 s before to 1 s after it (`notices.excerpt`): every error (a Python error report is one record, said in one sentence with its file and line: `plain_record`), warnings that name the message's add-on, Kodi iOS lines that report trouble from the last 15 s; Elementum's web server and its own info lines, add-on config dumps and touch tracing are left out, repeats merged with a count. Kept in `notice-logs/<id>.json` (removed with the message and by Clear All).
- Tapping a message opens `portrait/IOSNoticeDetail.xml` (`notice_page.py`, built from the Library status sheet's pieces): the message, "What happened" (the worst record in one sentence), and "From kodi.log" (newest first, error red, warning orange, app folders shortened). A message's own action is the sheet's Open button. A message from before this build reads the current launch's log when tapped.
- Checked against the owner's build-159 log: the crash pop-up shows "RuntimeError: No valid addon id could be obtained… (library_status.py, line 39)", 5 times; an Elementum message shows only Elementum's repository error, not its ~280 lines of chatter.
- Regression: `test_notice_log` (14): parsing, excerpt choices, attach once / clear, the sheet (44 pt buttons, ids, properties, fits above the button), and taps on the real Notifications page in the fake Kodi (crash → log; action → Open; dimmed page and back close).
- Visual check pending: no render in this environment; first seen on the device.

## ISSUE-113 — Library status: grey boxes for section names; owner wants folders (build 160)

Status: FIXED IN SOURCE; device check pending (build 161).
- Owner (build 160 screenshots): "I hate the grey boxes next to 'waiting' and 'ready for kodi and airplay' … it needs to be in like a folder so ready will show 7 then if i tap it it shows the movies." The footnote also showed as a row with an empty poster.
- Root cause: the list used conditional item layouts (`<itemlayout condition="String.IsEqual(ListItem.Property(kind),header)">`). Kodi chooses among them by global conditions, not per item, so every item, the section names too, was drawn with the video row layout.
- Fix: one layout for every item whose parts show by `ListItem.Property(kind)` (row, folder, foot). All shows what is happening now (preparing, downloading) as rows, then folders (Waiting, Ready for Kodi and AirPlay, Kept as it is) with a coloured tile, what is in them and the count; a folder opens its videos and the page title becomes its name; Back (arrow, gesture or back key) returns to All and closes only from All (the skin's Close is conditional too).
- Regression: `test_library_status` (folders, one layout, positions, folder open and back in the fake Kodi).

## ISSUE-114 — Phone space: 29 GB shown, iPhone says about 49; Inception waited on a figure the page did not show (build 160)

Status: FIXED IN SOURCE; device check pending (build 161).
- Owner: "It says my phone has 30gb free but it has 50 and we made it so my phone storage doesnt matter so it shouldnt be waiting at all."
- Root cause 1: `shutil.disk_usage` (statvfs) counts only space free right now; iOS Settings also counts space it clears on its own when an app needs it. Fix: `phone_space.free` reads `NSURLVolumeAvailableCapacityForImportantUsageKey` through the Objective-C runtime (ctypes; never less than statvfs; statvfs elsewhere or on any failure); used by the queue, the preparation step and the page.
- Root cause 2: the queue and the page used "the file's size", the preparation step its own estimate from the native probe (picture copied, or re-encoded at about 7 Mbit/s per 1080p, twice while it is made). Inception's step wanted far more than the 14 GB the page showed. Fix: the probe is kept with the job; `work_bytes` / `space_needed` give one figure for all three; a video that waits says why ("its picture (AV1 10-bit) cannot go into MP4 as it is, so it is re-encoded") in its details.
- Not solved here: a movie whose picture must be re-encoded still needs room for the new picture on the phone while it is made (MP4's index is written after the picture). Which codec Inception has will show on its details sheet with KodiAirPlay r15 (the probe now reports codec and bit depth).
- Regression: `test_library_status.SpaceAsTheIPhoneCountsIt` (4).

## ISSUE-115 — Interstellar kept as it is: picture subtitles (build 160)

Status: IN SOURCE (KodiAirPlay r15); CI build, then device check pending.
- Owner: "Interstellar isnt being transferred and doesnt say ready … It needs to be ready for airplay."
- Root cause: its Blu-ray picture subtitles (PGS) cannot go into MP4, and preparation never drops subtitles silently, so the file was kept as it is.
- Fix: KodiAirPlay r15 `kodi_airplay_prepare_keep_image_subs(1)` writes each PGS track, untouched, to `output.sub<track>.<lang>[.forced].sup` (FFmpeg's `sup` muxer, now built) and prepares the MP4 without them. The add-on saves them next to the video on Google Drive as `<video>.<lang>[.forced].sup` (as Kodi names external subtitles) before replacing the video, and gives videos kept only for that one new try. Off by default in the framework. DVD picture subtitles or a second video track still keep a file as it is.
- Regression: host `test_remux.c` (the .sup holds every PGS byte, none in the MP4, probe reports codec and PGS count), `test_image_subtitles` (9).

## ISSUE-116 — Play on TV: a Ready movie "can't play (MP4)"; Play on TV pressed twice (build 160)

Status: FIXED IN SOURCE; device check pending (build 162).
- Owner: "this movie is under ready and it gives me this bs" (Apple's AirPlay player can't play this video (MP4)…) and "its super buggy i like have to press it twice for it too work".
- Log (build 160, The Nightmare Before Christmas, prepared MP4, TCL Roku TV): every attempt shows "Play on TV: opened" twice about 10 s apart. Nothing was on screen while the TV connected, so Play on TV was pressed again; the second session's start tore down the first session's file server (the first failed with -1004 "Could not connect to the server"), and the first session, failing, closed the second one's. The failure then fell through to the Screen Mirroring text, which names the file's extension (MP4).
- Fix: one Play on TV at a time (Home property `KodiIOS.PlayOnTV`, 90 s; a second press says "Still connecting to the TV…"); a "Connecting to the TV…" progress with Cancel from the moment AirPlay starts (Cancel and failures let Kodi's video carry on); with a converting framework a failure says what Apple's player reported in everyday words ("AirPlay didn't start on the TV: the TV could not connect to the phone") instead of blaming the format.
- Still to see: whether this TCL Roku TV shows the picture of a prepared HEVC MP4 (prepared files go to the TV as they are; build 136-era logs needed the H.264 picture for this TV). If it plays sound only, the existing "No picture on the TV" alert says so.
- Regression: `test_play_on_tv_start` (5).

## ISSUE-117 — Downloads fill the phone; a large movie can never download (build 160)

Status: IN SOURCE; device check pending (build 162).
- Owner: "a movie im downloading goes onto my phone still … its eating all my storage and if i do a large movie it wont ever download" (Files: Fall.2022.2160p.WEB-DL… 19.83 GB). Chose "AllDebrid straight to Drive".
- Root cause: Download always went through Elementum; a torrent is written to the phone, uploaded to Drive, then deleted, so it needs its whole size free.
- Fix: with AllDebrid signed in (Umbrella › Accounts, `alldebridtoken`), Download only (movie, episode, chosen episodes, whole season) hands the version picked to AllDebrid (`alldebrid.py`) and Elementum drops it and its files; the service (`debrid_loop`, `debrid_drive.step`) waits while AllDebrid fetches it on its servers, then copies each video into Drive › Kodi Downloads › Movies / TV Shows › <show> with `Drive.upload_stream` (16 MB at a time, resumes at Drive's offset; nothing written to the phone), rescans the library and asks preparation to check. Progress shows on the Uploading card, the pill and Library status. Without AllDebrid, or with Download and watch, Elementum as before.
- Owner, same day: "Download only or download and watch doesnt appear when i select the source it just starts downloading". Playing a version from the source page goes through Elementum, which this app sets to keep downloading after playback, so the whole movie still landed on the phone. Fix: with AllDebrid signed in, the service takes every unfinished Elementum torrent after 3 minutes with nothing playing (never while a video plays or buffers; `debrid_drive.adopt`), queues it for AllDebrid and Drive, and Elementum drops it and its files. A finished one goes to Drive the usual way.
- Regression: `test_debrid_drive` (16).

## ISSUE-102 — Activity pill and sheet (PR #9): review against the Apple UI policy (rig screenshots, 2026-11-05)

Status: OPEN; findings only, no code changed. Evidence class: **desktop Kodi rig** renders of unmerged PR #9 (603 × 1311 with the safe-area bars, owner-supplied), not device. The owner's installed build-151 does not contain the pill. Measured approximately, taking the image width as 402 pt.
- **Progress ring badge renders empty:** PR #9 deliberately draws a 72-unit ring badge on the tile corner (`activity_skin.py`: `ring_20.png` track at 25 % white plus `Activity.Ring` fill tinted `Activity.RingTint`). In the pill render only the faint track shows, while the same job has visible progress in the sheet (≈17 % bar) and a time estimate. So the fill is missing or near zero for this job, which was fed by the rig's stand-in Elementum engine. Cause not yet established, and it may differ with the real engine. Check `ring_name()`/`Pct` for engine-sourced jobs and the badge's legibility (a grey ring on a dark dot reads as a stray circle). If there's no percentage, show the spinner instead of an empty ring.
- **Touch targets below 44 pt (confirmed in PR #9 source):** the pill's pause group is 104 units (≈ 39 pt) and the sheet's pause button is 96 units (≈ 36 pt). Both are below the 118-unit minimum (policy §4.5). Enlarge the touch area to 118 or more and keep the drawn circle. The bell and profile circles measure ≈ 39 pt on screen; check their touch areas the same way.
- **Tiny, inconsistent glyphs:** the bell, profile and Info "i" glyphs are about 7–8 pt, while the Play triangle is about 13 pt and the tab bar icons are much larger. Icons inside buttons should share one size (46 units ≈ 17 pt, policy §5.5).
- **The pill repeats the sheet's row instead of summarising:** same tile, title and status line. That is fine for one job. With several jobs it must switch to "N running" (PR #9 does this). Confirm on device with 2+ jobs.
- **Tab bar in the renders is Kodi's fallback, not the native bar:** the rig cannot load `KodiGlassBar`, so the renders say nothing about the native bar's material. On the device, check that the pill sits correctly above the native Liquid Glass bar and that labels stay legible over bright artwork (HIG `materials.md`, `tab-bars.md`).
- **Blue accents:** the Movies tab, the "Done" button, the progress bar and the app tile use at least two blues (see policy §4.3 drift). Pick one per role when the pill is restyled.
- What already matches the policy: floating capsule pill above the tab bar, one line per text run with no overlap, white primary/secondary text hierarchy, sheet with grabber, large title and Done, dimmed backdrop, thin progress bar, one primary (white) action on the hero.
- Next: fix as part of the pill work on PR #9 (rebase onto main first), re-render in the rig, then build a test IPA when the owner authorises it so the pill can be checked on the phone for the first time.

## ISSUE-118 — Pages disagree; "Paused while a video plays" with nothing playing; work stops for playback (build 192)

Status: IN SOURCE on PR #16 (build 193 Phases 1–5, not built); visual and device checks pending.
- Owner (build 192): "Notification center isn't linked with Library status properly or it is just SUPER SLOW … it still says paused as a video plays and it seems to be converting … if I click on it it says nothing is moving … stuff should ALWAYS be moving even if an AirPlay movie is playing, just slower."
- Root causes (full review with log lines and file:line: docs/LOG-REVIEW-192.md): (1) the converter's own `prepare: …` lines went through the AirPlay log and `airplay.activity` took them as AirPlay playing for 90 s, which held the conversion, its Drive reads and uploads and the AllDebrid copy, and made the queue wait 120 s; (2) `prepare_cloud.waiting()` always said "a video plays"; (3) a stopped job and a failed library check kept running words; (4) each page used its own freshness clock (1, 15, 30, 60 s, none).
- Fix: only the AirPlay server's and Apple's player's lines mark AirPlay (`airplay.airplay_lines`); playback never holds work any more, it slows it to a share of the line and CPU (`slowdown.py`: video 35 %, AirPlay 25 %, 8 % for 60 s after a TV read slower than 1.5 s; used by the converter pace, Drive reads, upload pieces, phone uploads and AllDebrid copies); the owner's Pause stays a real pause and now says "Paused by you"; one status model (`work_state.py`, written every 2 s, older than 6 s never shown as running, the reason stored with the state) read by Library status, the Queue, Notifications, Transfers and the bell; a failed check clears its card; AllDebrid progress carries its time, tries reset after a piece goes up, a retry says "trying again in N min".
- Retest: all scripts/test_*.py, check_project, check_ui_guidance (local). Device: needs a build-193 log with a video and with AirPlay playing during a conversion.
- Second log (13:49-14:16): Fall 2's faster start failed on "MP4 packet: Invalid argument" at 22 %; a re-pack that fails on a converter writing error now stays as it is (it plays) instead of restarting from 0 % for ever (`prepare_cloud.REPACK_STOPS`; `test_drive_prepare` 2 tests). Converter cause not yet found (needs time stamps in its log).
- Regression: `test_slowdown` (10), `test_work_state` (20); old pins updated in test_airplay_room, test_conversion_speed, test_hold_menu, test_notices, test_prepare_downloads.


### ISSUE-118 — Phase 4/5 follow-through (2026-11-07)
- The approved nine boards are implemented in portrait XML; working cards and graph labels are shared, all live
  wording comes from `work_state`, and unread messages no longer create a red bell badge. Full source matrix and
  remaining evidence requirements: [BUILD-193-UI-HANDOVER.md](BUILD-193-UI-HANDOVER.md).
- Validation found standalone import/texture/XML defects and an inherited Queue label overlap; fixed with
  generated-XML/asset checks. A queued ready faster-start movie was initially counted twice and dropped by the
  Queue's eligibility filter: it now occupies one summary category, remains reorderable and keeps Play actions.
  Regression: `test_build193_pages.test_queued_faster_start_is_counted_once_and_keeps_play`.
- All initial failures were diagnosed and retested. Visual verification remains PENDING without a Kodi rig;
  build-193 iPhone results are still required. No converter change or device-success claim.


### ISSUE-118 — Eight build-193 review findings

- Owner supplied a source review: title-only transfer joins hid the kept original; download Pause used an unsupported
  pause-file kind; incomplete transfers offered Play; notification cards lacked cancel identifiers; live actions
  dropped QUICKER; recovery opened behind modal windows; graphs re-rendered unchanged samples; first-seen starts reset
  and blocked faster-start jobs showed ineffective retry.
- Fixed all eight in the page/data controllers. Graph files are cached by job and sample signature; stopped
  faster-start retries are hidden rather than unblocking a known converter failure. No converter or slowdown rules
  changed. Per-item fixes and regression names: [BUILD-193-UI-HANDOVER.md](BUILD-193-UI-HANDOVER.md).
- Regression protection: ten additional `test_build193_pages.ReviewFindings` tests, including real controllers with
  fake Kodi controls, correct engine/cancel targets, recovery dismissal ordering and renderer call counts. Device
  verification remains with the owner; the desktop rig is not being used as acceptance evidence.
- Retest: **80/80 test scripts passed** (only `test_drive_runtime.py` excluded); the page suite passes **24 tests**.
  `check_project.py` and `check_ui_guidance.py` both pass with zero issues/problems. No app/IPA build was run.

## ISSUE-119 — Build-193 pages look nothing like the approved mockups (device screenshots, 2026-11-08)

Status: FIXED IN SOURCE on PR #16 (build 194, not built); checked in the desktop Kodi 21.3 rig; iPhone check pending.
- Owner (build 193 on the iPhone): "this looks nothing like the mocs i approved". Empty bars, a filter row and a
  ring instead of the summary card, posters in Up next, "•••" on the cards, a clipped "Library status" link, the step
  repeated under the title, a flat zero graph, half-size icons and a red bell count that never showed.
- Root causes, found by rendering every page in a real Kodi 21.3 build (desktop rig, Xvfb, 603 × 1167):
  (1) a `<control type="progress">` bound to `Window().Property(x)` stays empty in Kodi 21; bars now have ids and are
  set with `setPercent` (`status_ui.id_bar`, summary segments with `setWidth`/`setPosition`);
  (2) a label whose text is only a number ("1") is read as a localized string id; the Queue uses `$NUMBER[n]`;
  (3) Kodi reads `!!X` as `!X`, so `'!' + has(x)` inverted conditions (the bell's count badge never showed, History's
  retry card); `status_ui.neg()` writes the opposite of a condition;
  (4) the icon PNGs keep their shape in the middle half of the 128 px canvas, so a 59-unit icon drew a 30-unit
  shape; `status_ui.glyph()` draws at twice the size around the same centre;
  (5) the generators were written from the roadmap text, not measured against the boards.
- Fix: every board measured with Playwright (`docs/design/build-193-measurements.md`) and rebuilt to it; details per
  board in [BUILD-193-UI-HANDOVER.md](BUILD-193-UI-HANDOVER.md) ("Build 194 visual pass"). No change to
  `work_state.py`, `slowdown.py` or the converter.
- Regression: `test_build193_pages.Board194` (11 tests: sizes against the measurement table within 4 units, segment
  widths and colours, the step bars at 100 % when done, the graph placeholder at rate 0, no "•••", the always-visible
  link, the bell's grey track and count, `$NUMBER`, no `!!` on any page, History card heights); old pins updated in
  test_library_status, test_library_tools, test_notices, test_transfers, test_prepare_downloads, test_check_beside.
- Retest: 80/80 test scripts (only `test_drive_runtime.py` excluded), `check_project.py` and `check_ui_guidance.py`
  pass. Known leftover outside these boards: the landscape AirPlay sheet (`library_tools_page.airplay_sheet`) still
  has one `!!` condition; it is pinned to its earlier source by a test and was left unchanged.

## ISSUE-120 — Ready movies cannot connect over AirPlay (build-194 device log)

Status: FIXED IN SOURCE / DEVICE RETEST PENDING on PR #16. Native r34 diagnostics are staged in source;
build/release/pinning await owner approval. Released KodiAirPlay r33 remains pinned.

- Evidence: owner log 18:11–18:15, repeated AVPlayer -1004, zero server `GET /…`/receiver `client:` lines;
  Play on TV opened twice at 18:12:45 and 18:12:50. Full sanitized analysis:
  [LOG-REVIEW-194.md](LOG-REVIEW-194.md). Raw log stays outside Git.
- Root causes found in source: missing Local Network purpose declaration; picker check/set race; no first-request
  deadline; source URLs mistaken for server diagnostics; incoming accepts/early requests not recorded. The log
  does not prove permission denial: Apple's TN3179 exempts incoming TCP, while unicast TV discovery needs access.
- Fix: stage the purpose string; hold a process-shared lock before the picker; stop an unreachable attempt at
  15 seconds without retry; resume Kodi and persist a needs-you recovery card across script/service interpreters.
  r33 uses shared request-log evidence. r34 source adds strict en0 selection, endpoint/listen/peer/request/timing
  diagnostics with a non-draining API, ordered native session work, cancellation generations and app Settings.
- Regression: 13 tests in `test_play_on_tv_network.py`, plus the staged-plist test in `test_customized_ipa.py`.
  Updated old lock/progress/retry assertions to the corrected behavior. The full sweep also found a pre-existing
  r23 tag/hash assertion after this branch had pinned r24; updated the exact assertion without changing the pin.
- Retest: **82/82 test scripts pass** after that correction/retest (only `test_drive_runtime.py` excluded).
  `check_project.py`, `check_ui_guidance.py`, shell syntax and diff checks pass. Native r34 runtime tests and
  iPhone playback remain pending; no app/native build, release or merge was run in this pass.
- Owner subsequently approved native verification/release and explicitly requested an installable iPhone IPA.
  Added compiled host regressions for non-draining network snapshots, reported listener/endpoint, and excluding
  phone/loopback requests from TV evidence. Preflight found that only `127.0.0.1` was excluded; the whole `127/8`
  range is now excluded and phone User-Agent checks ignore case. Candidate CI must pass before r34 is pinned.
- Delivered in **build 196** after owner approval: native run 42441688126 passed 3,107 checks and 199 end-to-end
  checks with zero failures; r34 publication 42442400925 and IPA run 42442484724 succeeded. Release equals the
  candidate; the downloaded IPA's purpose string, identity and normalized r34/r24 binaries are verified.
  [Delivery evidence](../reports/airplay-r34-delivery.json). Device playback retest remains pending.
- Final 82-script sweep had one scheduling-sensitive `test_drive_prepare.BackgroundUpload` timing failure
  (1.2217 s against 1.0 s). All 26 tests passed unchanged on focused rerun; no worker code or timing threshold was
  altered. All other scripts passed; `test_drive_runtime.py` remained excluded as requested.

## ISSUE-121 — Kodi r24 pin used the archive hash instead of the executable hash

Status: FIXED; verified against the immutable `kodi-ios-portrait-r24` release before the next IPA build.
- Preflight for the owner's approved AirPlay IPA found `executable_release.sha256` contained the ZIP's hash
  (`efdc2f0e…`), while `ios_portrait.fetch` verifies the unpacked `Kodi` executable. Build 195 had failed earlier
  at the stale r23 test assertion, before it reached this fetch; the wrong pin would block the next build too.
- Downloaded the r24 release, checked ZIP integrity and its GitHub asset digest, then hashed `Kodi` inside it:
  `02d5357af48bbf991efddc9ed5babecf06e19b826c5c648cf335c7073d767a80`. Corrected only the checksum; r24 is unchanged.
- Regression: `test_glassbar.IpaTests.test_executable_pin_checks_the_binary_inside_the_zip` accepts the binary pin
  and rejects the archive pin. The repository's exact pin assertion now checks that verified binary digest.
- Build 196 successfully fetched r24 using the corrected pin. Its downloaded executable equals the verified r24
  release after signature removal; the app's build identity records the corrected `02d5357a…` binary checksum.

## ISSUE-122 — Build 196 declares the TV unreachable before the stream opens; screen-lock lifetime is fragile

Status: FIXED IN SOURCE, native candidate verification and device retest pending on PR #16.

- Device evidence: two attempts expire at 15 seconds, but the first listener appears about 129 seconds after
  startup. No TV request or successful playback appears. Local Network is enabled. Full timeline and limits:
  [LOG-REVIEW-196.md](LOG-REVIEW-196.md).
- Root cause: one startup/connection deadline and queued cancellation behind blocking source I/O. AirPlay's
  fragmented-MP4 opener also missed the index option already present in preparation/Kodi r24. Background lifetime
  depended on a diagnostic lease and the download preference; the silent download helper could replace the
  player's audio session. The log proves startup ordering, not the result of the screen-lock fix.
- Fix: indexed opening, interruptible initial HTTP open, 45-second native startup bound, reserved session tickets,
  scoped immediate cancellation, separate TV-choice/connection clocks, no automatic retry, and native playback
  ownership independent of logs/download settings. Preserve the playback/movie audio session and audio background
  mode through screen lock; clear active on completion/failure/close and allow legitimate replay.
- Regression: Python controller/network/lifetime tests; compiled native cancellation, stale work/cleanup and
  indexed-request/byte bounds; staged IPA preserves existing background modes and adds audio. Old source API pins
  now assert the ticket implementation. Candidate build/release, complete suite and iPhone results follow below.
- Owner explicitly requested a new build and screen-locked playback; native r35 release and IPA are authorized.

## ISSUE-123 — Build 194 crashes Kodi when a live page's controls are freed (desktop Kodi rig, 2026-11-08)

Status: FIXED IN SOURCE (not built). **Build 194 must not be installed.**
- Found while running the new rig from scratch: two segfaults in a Python thread, in
  `CGUIProgressControl::SetPercentage` and `Control::setWidth` (addr2line on the rig's kodi-x11).
- Root cause: build 194's pages set bars, segment widths and positions from their 2 s refresh threads. xbmcgui caches
  the Control objects it hands out; Kodi frees a script window's controls when the window closes (WindowXML loads every
  time) and when the skin reloads (Fuse rebuilds its menus on a first start or after an update) while the page stays
  open. The next refresh wrote into freed memory. Reproduced: open Library status, `ReloadSkin()` — crash on cycle 0.
  Notifications' and Transfers' single setPercent (since earlier builds) had the same latent risk.
- Fix: `resources/lib/live_window.Guard` — control changes run only while `Window.IsActive(id)` (false as soon as a
  window starts closing), under a lock the page's own close also takes, and each control is looked up afresh through a
  new `xbmcgui.Window(id)` wrapper instead of the cached one. Used by Library status, its sheet, Notifications,
  Transfers and the Queue.
- Retest in the rig: 20 open → ReloadSkin → close cycles over the four live pages, no crash (build 194 code: crash on
  the first). Regression: `test_build193_pages.Board194.test_issue120_controls_only_while_the_window_is_open`; the
  fake Kodi in test_library_status now refuses a control used after its window closed.

## ISSUE-124 — AirPlay plays only the sound of a prepared HEVC movie on a TCL Roku TV (build 198, 2026-11-08)

Status: FIXED IN SOURCE (native r36 candidate pending); device retest pending.
- Owner: "airplay is connecting to tv but it says action cant be completed and only audio plays on my tv" (photo: a
  music note on the TCL TV). Log (build 198, AirPlay r35): the movie opened in 0.4 s and was inspected by its index in
  1 s (r35 works); every request to the phone's server came from the iPhone itself (AppleCoreMedia, 192.168.1.24);
  the player reported `presentation 0x0, external 0`, then -11819 "Cannot Complete Action".
- Root cause: iOS gave the TV the AirPlay route as sound only: this third-party receiver cannot take the prepared
  4K HEVC picture (already noted in ISSUE-116 and HANDOFF-PROGRESS: "The TCL Roku TV may play only the sound of HEVC";
  build-136-era logs needed H.264 for it). The H.264 compat restart existed for live HLS only: `build-airplay.sh`
  disabled it for `/prepared.mp4`, no trigger covered "external playback never starts", and `kr_remux.c` served the
  prepared file again even in compat mode.
- Fix (r36 source): `kr_remux.c` converts a prepared file in compat mode; the player restarts once with the H.264
  picture when the TV is on an AirPlay route but external playback has not started for 4 s (or Apple's player fails
  that way), unless the picture is already H.264. Prepared movies keep the fast as-is path for TVs that take them.
  Python: going back to opening restarts the TV-choice and connection clocks (`cast.airplay_outcome`), so the
  restart is not cut off as "unreachable"; the card says "Converting the picture for your TV".
- Regression: `test_remux.c` (compat start of a prepared file is converted HLS, then as-is again);
  `test_play_on_tv_network.SoundOnlyRestart` (3). Native compile and host/E2E: candidate CI.

## ISSUE-125 — Build 200: Kodi's plain dialogs instead of the Play on TV card, and the H.264 restart cancelled (2026-11-08)

Status: FIXED IN SOURCE (card: Python; restart: native r37 candidate pending); device retest pending.
- Owner (build 200, photo of Kodi's OK dialog): "didnt work and doesnt look pretty", "none of the new cards ported".
- Cause 1 (the card): `EXCEPTION: XML File for Window is missing`, then "card unavailable (RuntimeError), using Kodi's
  dialogs". The start-up refresh wrote `1080i/IOSAirPlayFlow.xml` after Kodi had listed `1080i`, and Kodi answers
  "does this window file exist" from its directory cache (as for Transfers, build 173). `portrait.refresh_skin`
  re-listed only the portrait folder. Reproduced in the desktop Kodi rig: the same exception before a re-list, the card
  opens after one.
- Fix 1: `refresh_skin` re-lists every folder it wrote a file to (1080i included); `cast.FlowUI` re-lists `1080i`
  and tries once more on RuntimeError.
- Cause 2 (sound only again): r36 began its H.264 restart ("the TV took the sound only … restarting in compat mode"),
  but in the same second `airplayWatch` logged "could not open the stream" (-11819) and set the state to -1. Python
  showed "failed" (its reason was the restart's own note "Converting the picture for this TV…") and closed the player,
  so the restart was cancelled ("start result -1: AirPlay canceled").
- Fix 2 (r37 source): `compatBusy` is set while a restart runs. `airplayWatch`, `routeWatch` and the failed-to-play
  observer ignore the old item's failure while it is set, and a failure counts only after 1.5 s, so the 1 s player
  timer can start the restart first.
- Regression: `test_transfers.NewPageFound` (2 new), `test_play_on_tv_network.SoundOnlyRestart` (old item's failure).
  Native compile and host/E2E: candidate CI.

## ISSUE-126 — Build 201: the TV took the H.264 picture, then stopped (phone reading Drive too slowly); bare Apple alert (2026-11-08)

Status: FIXED IN SOURCE (Python card; native r38 candidate, not published or built: owner tests the Apple TV first).
- Owner (build 201, two photos): "did not work … It didnt even play audio". Apple's "AirPlay stopped: The operation could
  not be completed"; earlier, "Converting the picture for this TV…" written across Apple's skip-10 s buttons.
- Log: the card loaded and the r37 restart held (ISSUE-125 fixed). The TCL TV (MFi AirPlay, 192.168.1.8) took the
  H.264 master for the first time and asked for video segment 0. Converting it needed the movie from Drive: "segment 0
  stopped after 21817 ms, source I/O 20689 ms". The TV gave up after 10 s. The 4K movie is 24.7 Mbit/s (about 3 MB/s);
  Drive delivered about 0.9 MB/s; Kodi's own playback had stalled before Play on TV; a Drive upload ran at 0.20 MB/s.
  The sound waits for the picture, so nothing played. Python had already reported "playing" (on the TV's first
  request) and closed its card, so Apple's alert was all the owner saw.
- Fix: Kodi keeps watching for 45 s after "playing" (`cast.airplay_settle`). While Kodi polls `kodi_airplay_state`,
  native r38 (clock: NSProcessInfo systemUptime; QuartzCore is not linked) leaves a stop to Kodi's card instead of Apple's alert. After the close, `cast.slow_source` reads the
  waits (requests or source reads of 5 s or more, or a near-empty served range) and shows the slow-internet card
  (`airplay_flow` kind `slow_source`, wifi icon, Try again / Keep watching here). The owner wants uploads to keep
  working in the background, so this card has no pause button and nothing is paused. The converting text is now a
  pill at the top, clear of Apple's controls.
- Not fixable in code: converting a 4K movie streamed live from Drive needs about 3 MB/s. A downloaded movie, or an
  HEVC-capable receiver such as the owner's Apple TV (the prepared file plays as-is), avoids it.
- Regression: `test_play_on_tv_network.SlowSource` (7). Desktop Kodi rig: the card renders (3 lines, fits).

## ISSUE-127 — Apple TV: black screen, the Apple TV never asked for the movie (build 201, 2026-11-08)

Status: FIXED IN SOURCE (native r38 candidate pending); device retest pending.
- Owner: "it just gives me a black screen on my phone and nothing changes on the tv" (photo: Apple's player, black,
  only its close button). Log: the prepared movie (7.1 GB, 22 s fragments, 24.7 Mbit/s) opened in 0.26 s and its
  index in 0.8 s; then only the iPhone's own player (AppleCoreMedia) read prepared.mp4, in open ranges at 73, 112, 136,
  168, 214 ... 592 MB, 0.4-3.9 MB each, 3-7 s apart. The Apple TV made no request; the player never became ready.
- Root cause: given a progressive fragmented MP4, AVFoundation walks every fragment header (moof) before it plays; it
  does not use the fragment index at the end (mfra). Across about 400 fragments of a Drive file that would take
  half an hour. The same was measured by karbassi/undertone#8 ("AVFoundation reads the whole fragmented MP4
  regardless"); their fix, like Beamly #11 and Pley #83 for HEVC/HDR, is fMP4 HLS. This probably also explains the
  "sound only" starts of ISSUE-124 (external playback never started because the item was never ready).
- Fix (r38): at start the server reads the prepared file's mfra (two small reads) and serves `prepared.m3u8` (one
  variant: CODECS from the hvcC/avcC and every copied audio codec, RESOLUTION, FRAME-RATE, VIDEO-RANGE PQ/HLG/SDR,
  BANDWIDTH = the largest fragment's rate) and `prepared-media.m3u8` (EXT-X-MAP = ftyp+moov byte range, one
  EXT-X-BYTERANGE per fragment, ENDLIST). Apple's player and the TV fetch only the fragments that play. Without a
  usable index the MP4 itself is served as before.
- Open: the movie's audio tracks are muxed in each fragment, so the TV plays the file's first audio track; picking
  another needs separate renditions. 4K streamed from Drive still needs about 3 MB/s from Drive.
- Regression: test_remux.c (master and media playlists, first range is a moof, init range is ftyp+moov);
  `test_play_on_tv_network.PreparedAsHls`. Device: owner's Apple TV.

## ISSUE-128 — Build 202: AirPlay works on the Apple TV; stopping it went back to the start; no subtitles (2026-11-08)

Status: FIXED IN SOURCE (native r39 candidate pending); device retest pending.
- Owner: "IT WORKED ... if i stop airplay it restarts the movie it seems or goes back to where it started airplaying?
  And subtitles didnt work". Log: prepared HLS over 141 fragments; the Apple TV (10.0.0.40) asked 3.3 s after start
  and played; the player started at 0.0 s although Kodi was further in, and "closed at 246.9 s" left Kodi where it
  had paused. Subtitles: Kodi's choice -2 (the file's default); the prepared file's English text subtitles ride in
  the fragments as mov_text, which HLS ignores.
- Fix (r39): `kodi_airplay_start_at(seconds)` (new export, 27 checked) is set from Kodi's position before
  `kodi_airplay_play`; the native player seeks there once ready. `airplay.activity` (both readers of the native log)
  moves Kodi's paused video to "closed at X s" (`airplay.back_to_kodi`, nothing under 5 s). The prepared master
  lists the file's text subtitles as WebVTT renditions (the converted path's /subs/ playlists and cue files), the
  one Kodi shows (else forced/default/first) as DEFAULT; the native player selects the DEFAULT legible option.
- Not covered: image subtitles (PGS, kept beside the movie as .sup) and external subtitle files over AirPlay.
- Regression: test_remux.c (h264_aac_srt prepared: SUBTITLES group with DEFAULT=YES, playlist and WEBVTT cue file);
  `test_play_on_tv_network.AfterAirPlay` (4).

## ISSUE-129 — Play on TV for any TV on the Wi-Fi: Roku, Chromecast and DLNA got a link they could not open (2026-11-08)

Status: FIXED IN SOURCE (native r40 candidate pending; build 204); device test pending.
- Owner (build 203): "ideally i want it to work on any tv thats connected to the same wifi". Research:
  Roku locked "Play on Roku" (channel 15985) in Roku OS 11.5 (home-assistant/core#83819: it opens and exits), which is
  why this TCL Roku TV answered 404 (build 138); Home Assistant moved to the free Media Assistant channel
  (MedievalApple/Media-Assistant, Channel Store id 782875: /launch/782875 or /input with u, t=v, videoName,
  videoFormat). Roku is not a DLNA renderer. No maintained iOS library covers every TV; every caster combines
  AirPlay, Cast, DLNA and Roku ECP, as Play on TV already does.
- Root cause for the non-AirPlay TVs: they were sent Kodi's link with the phone's address; Drive's and Elementum's
  helpers answer on 127.0.0.1 only, so the TV could never open it, and Drive links need the phone anyway.
- Fix (r40): `kodi_airplay_serve(url, compat, out)` (export 28) starts the phone's server on the Wi-Fi address without
  Apple's player and returns its link: prepared movies as the byte-range HLS (ISSUE-127), other files remuxed.
  Play on TV (`cast.tv_link`) gives Roku and Chromecast that playlist, DLNA the prepared MP4 itself; an HLS source
  or an unavailable server keeps Kodi's link. Roku: Media Assistant first, then the old channel; a 404 says to add
  Media Assistant (or use AirPlay on a Roku TV). Chromecast starts at Kodi's position. Kodi must stay open (the
  phone serves the movie).
- Open: TVs without HEVC get the picture as it is (compat 0); a per-TV H.264 choice needs each TV's capabilities.
- Regression: `test_play_on_tv_network.AnyTv` (4), `test_updates_calibration` (Media Assistant URL, order, 404 text).

## ISSUE-130 — Customisation said 15 rows on Home (7 showed) and Add seemed to do nothing (build 202, 2026-11-08)

Status: FIXED IN SOURCE (Python; build 204); device retest pending.
- Owner (screenshot of Tabs & Rows › Home, "15 rows on the page"): "i only have 7 rows ... when i press add and
  nothing is added ... this applies to all, home movies and tv". The editor and Home read the same Skin Variables
  lists (rows_editor.NODES = portrait.NODES), so changes did reach Home; but Home hides a row while its list is empty
  (portrait.row: visible while NumItems > 0), e.g. Trakt rows without a Trakt sign-in (the desktop Kodi rig shows the
  Trakt 401) and empty library rows, while the page counted every row that could show. Add appended the new row
  after all the others, below the fold on the page and at the very end of Home.
- Fix: `rows_editor.empty_rows` judges each row as Home does: TMDb Helper rows by the service's listing copy (it keeps
  one for every list with items; without any copy, nothing is judged), library rows by a one-item JSON-RPC
  Files.GetDirectory (`folder_counter`), add-on rows not at all. Empty rows are faded with "Empty now · hidden on Home"
  or "Empty · sign in to Trakt", and the header counts only what shows ("10 rows on the page · 2 empty right now");
  the Customisation counts use the same rule. Add puts the new row first, under Continue Watching, and says so.
- Regression: `test_customisation.RowsScript` (count, empty marks, no-copy case, folder counter, Add first). Desktop
  Kodi rig: page renders, text fits (screenshot not committed).

## ISSUE-131 — Tabs & Rows: trending lists to add, rows added at the bottom, and a 4.7 s wait after every change (2026-11-08)

Status: FIXED IN SOURCE (Python; desktop Kodi rig verified); device retest pending.
- Owner (build 204): "I want trending movies to be a option and trending shows, and Now Playing under movies ... I do
  like the home how it is but make it so i can add the rows i want ... add a row and see if it populates correctly at
  the bottom and switch rows around ... ensure its quick".
- Add Row lists: Home: Trending Movies, Trending Shows, Trakt Trending Movies/Shows, Now Playing, Airing Today,
  Popular, Recommended (Trakt), Recently Added; Movies: Trending Movies, Trakt Trending Movies, Now Playing first;
  TV: Trending Shows, Trakt Trending Shows, Airing Today first. Home's own rows are unchanged.
- A new row goes last among the rows Home shows (ISSUE-130 had put it first) and the page moves its focus to it.
- Speed: closing the page ran the full portrait refresh (every texture drawn in Python): 4.7 s in the rig before Home
  changed. `portrait.refresh_rows` rewrites only the hub files (`row_files`, identical to the full build's; a test
  compares them) and brings the start-up marker up to date: 0.055-0.063 s in the rig.
- Desktop Kodi rig (real UI, SendClick): Add → Trending Movies landed at the bottom of Home with 21 titles; moved up
  three places and the rows around it kept their titles (21 each); Netflix Original Movies moved to the top; TV:
  Trending Shows added at the bottom with 21 titles. The rig's lists were put back afterwards.
- Regression: `test_customisation` (Add Row lists, add position and focus, row_files = full build).

## ISSUE-132 — Build 205: seeking nearly froze the app; one season showed as one download; no buffering progress (2026-11-08)

Status: FIXED IN SOURCE (Python; build 206); device retest pending.
- Owner: seeking an Umbrella episode (Dragon Ball Super: Beerus, H.264 + E-AC3 + ASS) "completely nearly broke the
  app ... have it show like a buffer percentage ... it should use download speeds"; "i went to download a entire
  season and it seems only 1 thing is downloading".
- Log: `AddVideoPicture - timeout waiting for render` at 11:25:20 and :26 while an AllDebrid → Drive copy read 32 MB in
  2.4 s (13 MB/s) during playback (slowdown gave background work 35% of the time but each read ran at line speed);
  Kodi's cache was 20 MB at 4x.
- Fix: background downloads (AllDebrid copy reads, preparation's Drive reads) keep under 1 MB/s while a video or
  AirPlay plays and wait while Kodi buffers (`slowdown` reason 'buffering' from Player.Caching); uploads keep the
  time share. Kodi's cache set once to 96 MB at 10x (`portrait.tune_cache`). "Buffering 45%" pill
  (`Custom_1156_Buffering.xml`, Player.CacheLevel) between the centre controls and the title; rendered in the desktop
  Kodi rig (forced visible: "Buffering 99%"). A video window control was not drawn in the rig, hence its own dialog.
- Season queue: the copy names its episode and "N of M"; the season's other episodes and the other AllDebrid jobs are
  listed as up next (`work_state.drive_next`, Queue page).
- Regression: test_slowdown.DownloadCap (5), test_work_state.SeasonQueue (4), test_portrait.BufferingPill (2).

## ISSUE-133 — "I pressed full season" (Lanterns) and got episode 1 only; Next Episode button (2026-11-08)

Status: FIXED IN SOURCE (Python; build 206); device retest pending.
- Log: Elementum's season download (/show/95350/season/1/download) used the version picked from 29 results of
  "lanterns season 1"; it held one 8.4 GB file, S01E01 (4K HEVC HDR), which was copied, listed and prepared. A season
  search lists single-episode releases too and the version page did not say which was which.
- Fix: `source_match.coverage` tells a season pack from "Episode 1 only"; the version page lists full seasons first with
  a FULL SEASON / EPISODE N ONLY badge. A season download that held one episode ends with "Only one episode was in
  that download" instead of "Saved to Google Drive".
- Next Episode (owner: "i want a button at the top to watch next episode"): top left beside back, episodes only;
  `next_episode.py` plays the playlist's next item, else TMDb Helper's play for the same show and episode + 1 (by the
  show's TMDb id when tagged, else its title). Not yet seen in the rig (the owner stopped that run).
- Regression: test_source_match.SeasonCoverage (2), test_debrid_drive (one-episode season), test_next_episode (4).

## ISSUE-134 — Whole seasons: the other episodes follow the first quality pick (2026-11-08)

Status: BUILT IN SOURCE (Python; build 206); device test pending.
- Owner (build 205): "cant it automatically pick sources based off my first quality pick? like if i pick 4K hd, then it
  can find compatible sources for each episode of that show automatically? ... i want shows to be able to be easily
  downloaded".
- How: the version picked for a season (or the first of several ticked episodes) is kept as a profile (quality, HDR
  kind, codec, source type, size, what it held: `deck_picker.profile`, Home property KodiIOS.SeasonPick). When that
  version was a full season nothing more happens. When it held some episodes only, one question ("Get the other N
  episodes automatically in the same quality (4K · HDR10)?") and then `download.rest_of_season` starts Elementum's
  download of each listed episode not yet owned, one by one with a cancellable progress bar, with KodiIOS.AutoPick
  set: the version page picks by itself (`deck_picker.auto_choose`: same quality, else the nearest lower; the same HDR
  kind and codec; no AV1 when avoidable; seeds; the nearest size) and `elementum_cloud.route` queues it with the
  first answer to "Save to Google Drive" (never playing an episode Drive already has). One summary notice: "Lanterns
  season 1: 8 episodes queued in 4K · E04 in 1080p · not found yet: E05".
- Regression: test_auto_season (6); test_elementum_cloud, test_deck_picker, test_source_match unchanged and passing.

## ISSUE-135 — Build 206: season copy read AllDebrid at 1.3 MB/s; Transfers stuck bar, no graph, Peak 0.0 (2026-11-08)

Status: FIXED IN SOURCE (Python; not built). Device test pending.
- Owner (build 206, log d85fe349 + Transfers screenshot "Lanterns · S01E02 · 2 of 8 · 46%", bar at the start, Peak and
  Average 0.0 MB/s, no graph): "downloads should be based of download speed? im wondering why its going so slow".
- Cause 1 (speed): build 206 added `slowdown.Gate.after(..., download=True)` after every 1 MB the copy reads. Each call
  re-asked `slowdown.reason()`, whose answer comes from Kodi's GUI (`getCondVisibility('Player.Caching' /
  'Player.HasVideo')`). In the background that call waits for Kodi's GUI lock. Log: the first two pieces (app on screen)
  read at 9.3 and 15 MB/s; from 13:10:25 ("silent audio running", app in the background) every 32 MB piece took 16-33 s
  (1.0-2.0 MB/s, average 19.9 s) with nothing playing, no slowdown words and Drive PUTs at 20-25 MB/s. Build 205 (logs
  a747e2ef, 15d60fb0) read 13-16 MB/s in the background, on the same path minus the per-MB gate.
- Fix 1: `slowdown.watch` (started by the service) asks Kodi once a second on its own thread; `reason()` only reads its
  answer, so no worker ever waits for Kodi. Each change is logged ("Kodi iOS slowdown: Slower while a video plays" /
  "full speed"), so a slow copy in a future log shows whether it was slowed on purpose. The cap during playback stays.
- Cause 2 (no graph, Peak/Average 0.0): the history titled the copy by its show ("Lanterns"), the pages by the episode
  ("Lanterns · S01E02"), so Transfers and the Library status sheet dropped its speeds. And the copy's speed window
  (20 s) held one mark when pieces came more than 20 s apart, so the rate read 0.
- Fix 2: `transfer_history.activity` uses the same per-episode title; the copy's speed window always keeps the piece
  before.
- Cause 3 (bar at the start): `live_window.Guard` (ISSUE-123) asked `self.window.getId()`. Kodi 21's script windows
  have no getId() (only Action has), so `open()` was always False and no script-set bar, width or position on
  Transfers, Library status, its sheet, Notifications or the tool pages was ever changed. ISSUE-123's unit test used a
  fake window that had getId(). Once the guard worked, the rig crashed (gdb: SIGSEGV in
  `ControlProgress_setPercent`): the control came from an `xbmcgui.Window(id)` wrapper freed at once.
- Fix 3: the guard finds its window id from `getCurrentWindowDialogId()` / `getCurrentWindowId()`, confirmed by a marker
  property set on the page itself (never another window's controls), and keeps one fresh wrapper alive for the whole
  change. Desktop Kodi rig: Transfers bar at 38% (scenario 38%), Library status row bar and segmented bar filled;
  ReloadSkin with each page open and five open/Back cycles: no crash, no SIGSEGV under gdb.
- Not fixed, same mistake: `cast.py` `shown()` also calls `self.win.getId()`, so it is always False and the cast sheet is
  shown again on each question. Harmless so far; left for a separate change.
- Regression: test_slowdown.Watched (3), test_transfers.SeasonEpisodeSpeeds, test_debrid_drive
  (speed between slow pieces), test_build193_pages (guard without getId).

## ISSUE-136 — Build 207: seeking a downloaded episode froze the app for ~100 s (2026-11-08)

Status: FIXED IN SOURCE (build 208); device test pending.
- Owner (build 207, log 34cd7aac, Lanterns S01E01 from Drive): dragging the bar "did nothing for 30 seconds then it
  moved but still froze up".
- Cause: Kodi buffered from 15:07:09 ("Kodi iOS slowdown: Waiting while the video buffers") until ~15:08:38 while a
  phone-to-Drive upload kept sending 8-28 MB/s and preparation read Drive. Build 206's wait-while-buffering and cap
  applied to downloads only; uploads and the converter only took a share of the time, and a full-speed upload
  starves the video's download on the shared Wi-Fi.
- Owner (after the first patch): "it never buffered and never loaded it just froze ... completely freezing is
  unacceptable and the bar needs to move smoothly ... umbrella streams downloaded movies and shows everywhere". The
  log agrees: no input was handled and no Python thread logged from 15:07:09 to 15:08:53, while the converter, a Drive
  upload and an AllDebrid copy all ran beside a 4K HEVC episode.
- Fix (decision, owner's words above take priority over build 193's "always moving"): while Kodi itself plays or
  buffers a video, from any source, every background worker waits until it stops: `slowdown.Gate.after` holds
  uploads and AllDebrid copies, the converter holds through the owner's Pause path (`Sink.hold`, prepare_cloud) and
  the Drive read-ahead stops (`DriveStream.hold`). AirPlay keeps build 193's rule (slower, never stopped; the TV plays).
  Uploads also pass their bytes, so they keep the 1 MB/s cap during AirPlay.
- Not proven: whether the freeze needs more than this (the log has no player lines in the gap). Device test pending.
- Regression: test_slowdown.DownloadCap (holds while Kodi plays or buffers, AirPlay cap and share, converter hold
  wiring), test_conversion_speed (hold wiring).

## ISSUE-137 — The "Buffering NN%" dialog froze Kodi's main thread (2026-11-09)

Status: FIXED IN SOURCE (build 210); device test pending.
- Owner (build 209, log 3efdc5ca): "still laggy not smooth at all".
- Evidence: in both freeze logs Kodi's main thread logs nothing from the moment it loads `Custom_1156_Buffering.xml`
  (build 206's buffering pill, its own dialog opened on `Player.Caching`) until it closes: 34cd7aac 15:07:09 →
  15:08:53, 3efdc5ca 15:53:08 → 15:53:41; every tap in between is handled in one burst afterwards. Background work
  was already held in 209 (ISSUE-136), so it was not the cause this time. Exact mechanism inside Kodi not proven.
- Fix: the dialog stays in the skin but never opens (`<visible>false</visible>`, so an old copy cannot come back); the
  same "Buffering NN%" text is a label in the video controls, under the play button, visible on Player.Caching.
- Regression: test_portrait.BufferingPill.

## ISSUE-138 — Roku: reaches the TV, then fails (2026-11-09)

Status: R41 FAILED ON THE OWNER'S ROKU in build 213 (2026-11-09). Both Media Assistant and AirPlay still failed
for two movies. Native run 42547843379 and IPA run 42550189064 proved the build, not playback. Delivery receipt:
`reports/roku-drive-test-delivery.json`. The follow-up repair and evidence are tracked in ISSUE-139 below.
- Owner (build 209, log 1430bbc1, Roku without the Apple TV): "it reaches tv but fails"; Media Assistant shows a black
  screen with the title and time, then "wifi issues on my phone".
- Media Assistant route (16:55:44): the Roku (Roku/DVP-15.3) took the link and read prepared.m3u8, prepared-media.m3u8
  and the MP4's first 3,764 bytes (the init), which took 7,816 ms to serve; it asked for nothing more.
- Roku's own AirPlay (build 211, log daaf1c8c, 17:26:06 and 17:26:30; client "AirPlay/2.0 MFi_AirPlay_Device", TV
  192.168.1.8): read prepared.m3u8 (286 B) only, never the media playlist, then Apple's player stopped "The operation
  could not be completed" 0.5 s later, with external playback on. No restart was tried: r36's conversion triggers need
  "no external playback", and r8's is off for prepared links. The phone's own player asked
  `bytes=0-73921655` (init and first fragment, 74 MB) and got its first 64 KB after 9,902 ms (2,164 ms the second time).
- Fixed earlier on this branch: a TV fed by the phone's server did not count as playing ("slowdown: full speed" at
  16:55:46). `airplay.mark_serve` now slows uploads and copies as for AirPlay.

Cause 1: the 7.8 s for 3.7 KB (code). `serve_prepared` reads through `prepared_read`. On a cache miss it fills a whole
4 MB block (`PC_BLOCK`) from the source before the first byte goes out, while holding the cache lock. The kept-open
Drive connection was last used for the index reads at the end of the file (`mfro` at size-16, then the `mfra`, in
`prepared_playlists`), so offset 0 needs a new range request through Kodi's 127.0.0.1 Drive helper and then 4 MB at
Drive speed. In the build-211 log that speed was low: Drive copy "0.01 MB/s from the source", uploads at 0.16 MB/s,
and Kodi's own player still reading. 4 MB at 0.5-1 MB/s is 4-8 s. The playlists were never slow (built at start,
0 ms).

Cause 2: the stream is outside Roku's specifications. These come from Roku's "Streaming specifications" page,
developer.roku.com/dev/docs/media:
- **Muxed fMP4 is not supported.** The HLS chunk format row reads "video: TS, CMAF (muxing audio and video not
  supported for CMAF)". The prepared fragments carry the HEVC and AAC samples together. The master declares
  `CODECS="hvc1…,mp4a.40.2"` on one variant with no AUDIO group. This is the documented mismatch, for both routes.
- **The segments are too long.** "Roku recommends media chunk durations between 4 and 6 seconds" and "< 10 seconds for
  VOD". The prepared fragments run up to 70.2 s, and the first one is 74 MB. A TV that downloads a whole segment
  before playing waits 40-70 s at Drive speed.
- **HEVC Main 10 is accepted on 4K Rokus.** HEVC profiles are "main, main 10", levels 4.1/5.0/5.1, and "Roku 4K
  devices support HEVC up to level 5.1 and bitrates up to 40Mbps". `hvc1.2.4.L150.90` (Main 10, level 5.0) and a
  15.1 Mbit/s peak are within that on a 4K Roku, but not on a non-4K one. The page lists no codec-string rules
  (hvc1 versus hev1).
- **EXT-X-BYTERANGE is not documented.** Roku's "HLS and DASH" page mentions it only for image (thumbnail)
  playlists. Its support for media segments is unknown, and the fix avoids it.
- **The master's attributes look fine.** WebVTT in HLS is supported (fragmented, unfragmented and side-loaded), so the
  SUBTITLES group is not the problem. VIDEO-RANGE is not mentioned (standard HLS; SDR here, and one variant, so the
  rule "no HDR and non-HDR variants in the same manifest" holds). CODECS: see the muxed point above.
- **Roku's AirPlay receiver: no Roku documentation found.** Roku publishes no list of what its AirPlay 2 receiver
  plays. This TV's own history: build 136, demuxed HEVC copy, it read the init then hung up; builds 138/201, demuxed
  H.264 (converted), it took the master and asked for video segment 0. This time it turned the prepared master down
  without reading the media playlist. Inference, not proven: the receiver judges the variant line (muxed hvc1+mp4a)
  and plays H.264 in demuxed HLS.
- Why the Apple TV plays the same stream: AVPlayer accepts muxed fMP4 byte ranges and long segments, and fetches
  inside a range progressively (builds 202-204).

Fix (r41 source, smallest change found). Rejected alternatives:
- A "Roku playlist" of shorter byte ranges is not possible. An fMP4 segment must start at a moof, so a fragment
  cannot be cut shorter, and its audio and video stay muxed.
- Giving Roku the progressive MP4 has no Roku documentation for fragmented MP4 with an mfra. It also risks the same
  fragment walk as ISSUE-127.

The changes:
1. Media Assistant: `kodi_airplay_serve_segmented(url, out, outlen)` (export 29) starts the server in
   `KR_COMPAT_SEGMENTED` mode. A prepared movie goes through the ordinary remuxer instead of as-is: picture copied (no
   conversion, no extra phone work), 6-s segments (`SEG_SECONDS`), audio as its own rendition (`AUDIO="aud"`),
   WebVTT subtitles, `master.m3u8`. Segment 0 is made ahead at start (existing `prefetch_push`). `cast.tv_link` uses
   it for kind `roku` when the framework has it; Media Assistant gets `videoFormat=hls`. Chromecast and DLNA, and
   older frameworks, keep the r40 behaviour.
2. AirPlay: once external playback has been on and no fragment was served to the TV, Apple's player failing restarts
   once in compat mode. The `everExternal` flag survives the route dropping in the same second. Compat mode is the
   existing r36 path: H.264, demuxed, 6 s, the stream this TV took in builds 138 and 201. This needs Drive at about
   the movie's rate (peak 15.1 Mbit/s, about 1.9 MB/s). Slower, and ISSUE-126's slow-internet card shows.
3. First bytes in about 1 s: right after the prepared playlists exist, a background thread reads the first 8 MB
   (blocks 0-1: the init and the start of fragment 1) into the cache. The thread is counted in `S.active` and
   interrupted by `abort_sources`. It leaves the kept-open Drive connection positioned for the first fragment. Block 0
   is never evicted, so the init is always in memory. The log line `prepared: first N MB in memory after X ms` shows
   whether it finished before the TV asked. The playlists were already cached.

Still open:
- A cold cache miss still waits for a whole 4 MB block. Serving bytes as they arrive would cut it to Drive's
  first-byte time.
- The first fragment of the as-is path (up to 74 MB) cannot arrive in 1 s at Drive speed.
- A non-4K Roku has no HEVC: Media Assistant would need compat 1 (H.264), which needs a way to know the model (ECP
  `query/device-info`).

Regression:
- `test_play_on_tv_network.RokuSegmented` (5).
- Updated: `AnyTv`, `SoundOnlyRestart`, and `test_conversion_speed` (export count 29).
- `test_remux.c`: segmented start of a prepared file gives master.m3u8, no byte ranges, target ≤ 12 s and audio
  apart; the read-ahead log line appears.
- Initial source validation was syntax-only. Subsequently, native candidate CI 42547843379 passed 3,177 host
  checks, the E2E conversion checks and the iPhoneOS framework compile. The owner then authorized test IPA
  packaging; build 213 passed the full packaging workflow and downloaded-artifact verification. Device retest pending.

Owner's TV must verify:
1. Media Assistant with a prepared movie: the picture starts. kodi.log should show `/video/index.m3u8`, `init.mp4`,
   `seg0.m4s` and audio requests from Roku/DVP, and `prepared:` is gone.
2. Roku's AirPlay with a prepared movie: "the TV turned down the prepared playlist … converting the picture", then
   the H.264 picture or the slow-internet card.
3. The time of the first init and segment requests.
4. What the Roku screen says if it still fails.
5. The Roku's model, from Settings › System › About.


## ISSUE-139 — Build 213: Drive startup stalls and false slow-internet diagnosis (2026-11-09)

Status: REPAIRED TEST CANDIDATE DELIVERED in build 214 with r42. Native CI 42639212562 and IPA CI 42641842437 passed; downloaded artifact verified. Actual iPhone/Roku acceptance remains pending. Owner authorizes repairs and a new test
build in the current request. Keep the existing Drive library and file identities; no required local download.

The private build-213 log (two movies, Media Assistant and AirPlay) provides concrete failures:

- Media Assistant's tiny audio/video init responses took 17.5/26.0 seconds for one movie and 23.0/45.3 seconds for
  the other. The log attributes the delay to waiting for a production lane, with zero production in the request.
  `get_part` took the segment lane and `make_part` generated the whole first segment before splitting its init.
- A prepared-file request for 128 KiB waited 18.3 seconds while warming the first 8 MiB held the same 4 MiB cache
  lock. Cached prefixes could not bypass warming, and a partial block was marked present without a refill path.
- Separate video/audio/subtitle sources fetched/probed the same Drive bytes independently. The converted-video
  path records actual source I/O of 12.7–13.8 seconds; queue waits alone do not identify its cause or Wi-Fi speed.
- A subtitle response took 43 seconds. The existing 1.5-second limit covered only waiting for its mutex;
  opening/probing/reading afterward had no whole-request deadline.
- The slow-source classifier treated any five-second lane wait or near-empty canceled HTTP response as slow
  internet. A successful playlist fetch also counted as playing before any video media had reached the TV.
- The initial resume timer and compatibility restart both sought on a replacement item (requested position versus
  0.0 seconds). Prepared-file delivery counters were updated only after an entire long range finished.
- Roku was launched before the asynchronous first-segment producer finished, leaving its own timeout to absorb
  the Drive startup delay. A launch acknowledgement also stopped Kodi and reported success immediately.

Repair:

1. Per-movie shared byte cache (128 KiB blocks, 128 MiB maximum, first block retained), with independent cursors,
   cancellation and connections. Duplicate in-flight reads share a fill; cached prefixes bypass missing-block I/O.
   Cache locks never span network reads. Partial blocks extend on demand; premature EOF reconnects at the missing
   offset within one timeout budget. The cache is released with the session, never shared across movie versions.
2. Copy-track init headers are built from probed codec metadata before producers start. Converted-video headers
   publish after the first encoded packet; an init waiter can take them while the full media producer continues.
   AC-3/E-AC-3 retain their first-packet parser path when their codec configuration cannot be synthesized safely.
3. Prepared reads request only the needed bytes, share the source cache, and use one kept-open foreground cursor.
   Warming uses another cursor and at most 1 MiB, so it cannot own the foreground connection or a 4 MiB lock.
4. Before launching Roku, buffer the first video and default audio segment. Native segmented AirPlay and its
   compatibility restart buffer the actual requested resume segment. Preparation remains bounded and cancelable;
   subsequent segments use existing prefetch. Compatible 4K HEVC is copied by the Roku path.
5. Optional subtitle opening, probing, reading and lane waiting share a 1.5-second deadline. An expired demuxer is
   retired; media lanes continue, and later cues can retry using the session cache.
6. Network snapshots distinguish TV requests, delivered media and delivered video. Playlists and audio alone
   remain connecting. Prepared-video counters update during delivery. Media Assistant waits for video before
   stopping Kodi; failure restores playback and never launches a known-unavailable phone stream.
7. Slow-source classification requires measured source I/O. The card reports a movie-loading timeout, without
   asserting slow internet or recommending local files. One timer owns the replacement item's resume seek. Kodi pauses its own playback before buffering a TV
   handoff and resumes it on failure/cancel; background work slows from the start of buffering.

Regression protection: native shared-read/stall/cancellation/partial-refill and no-media-read init tests; real
converted init callback timing; startup priming at a resume position; bounded distant subtitle request; existing
packet/frame/timestamp/seek/shutdown suite. Python regressions cover playlist/audio-only false readiness, launch
monitor bounds, and queue/cancellation false source diagnoses. Full validation and build receipts are recorded in
PROGRESS when completed. An early local harness run hit a shell parse error because its script changed while it was
running; rerun from stable files is required. The first new startup test also omitted the session token prefix and
received HTTP 404; its request setup was corrected before retesting. Neither is device evidence. The full host run then exposed a 167 ms copy/converted timestamp mismatch in
metadata-only init headers (the normal delayed header carries a decode-lead edit list) and incorrect buffered HTTP
seeks after opening a clone at a nonzero offset (the protocol and AVIO cursors started at different positions).
Added the matching metadata-derived edit list and synchronized the AVIO cursor; regression tests retain both
cases. Early init also exposed an FLV rewind failure after canceling the initial segment: a failed seek to zero left
no frames. The converter now reopens once for an empty rewind and uses its buffered beginning. The targeted
streaming regression passes 117 checks, including all these failures; the expanded source and startup sets pass
39 and 13 checks. Full-suite and iPhoneOS candidate validation still must pass before framework publication.

Recommendations and acceptance steps: docs/ROKU-STREAMING.md. Device startup, sustained playback, sound, HDR and
forward/backward seeks remain unverified until the owner tests the resulting IPA. The log proves contact with the
TV; it cannot establish a Wi-Fi throughput problem. Main is unchanged.


ISSUE-139 follow-up found during final review: a generated 32-second movie with a 30-second GOP advertised six
six-second windows, but segment 0 carried about 30 seconds and later requests repeated the same tail. The prepared
file's fragment lengths in the owner log do not by themselves prove its GOP structure, but the existing source
path cannot safely assume a short keyframe interval. For indexed MP4s, Roku now takes real random-access boundaries
from the complete mfra index; video and audio use the same truthful plan. Old long-GOP files retain longer windows
and their original 4K picture. The output and byte caches are bounded at 128 MiB each to retain an old prepared
unit without discarding it before launch. Copy demuxers discard other tracks to avoid duplicate 4K reads for audio.
Newly converted video uses two-second encoder keyframes with the existing preparation workflow, resolution
and HDR policy. This does not require downloading/replacing old Drive movies to use the repaired route.
The long-GOP regression decodes the complete picture and checks every frame once, plus the audio timeline.

The first long-GOP test used FFmpeg's raw empty-moov output, whose zero init duration hid the final two seconds;
the fixture now carries the finite init duration written by the real preparation path. The corrected regression
passes all 141 streaming checks. The older r32 assertion requiring only 1–3 large fragments in a 65-second file
was updated to require about eleven six-second fragments, with its sample-interleaving check retained.


Final-candidate run 42635055257 passed 3,223 native checks and the iPhoneOS compile but failed one E2E performance
budget: a saved 65-second-style short-fragment layout caused 226 sequential Kodi range requests for long_big.mkv
(limit 60). Restored the established coalesced/interleaved saved-file layout; Roku still uses truthful random-access
windows, and new video encodes retain frequent keyframes. This preserves the r32 efficiency requirement instead
of accepting more Drive requests. The earlier fragment-count assertion is restored with the saved-file layout.
Local non-assembly FFmpeg also exceeded the 4.5-second HDR-cancellation timing budget in repeated runs; CI's
accelerated host build passed that check. Further tracing isolates the delay to the first synchronous HDR color conversion (6–7 seconds), including with
input on tmpfs; cleanup itself completes within milliseconds. This local FFmpeg was built with `--disable-x86asm`.
The cancellation callback cannot interrupt an in-progress scaler call. The native close API remains asynchronous,
but actual iPhone HDR/cancellation timing still needs device evidence. Added the native demuxer's interrupt callback so its own parse/seek loops
observe cancellation too; device timing remains unverified. Do not report the slow local timing run as passing.

Final retest: source 0385902, native run 42639212562 passed 3,231 checks and the E2E conversion/resume suite.
Sequential playback now uses 39 requests (budget 60). The verified r42 pin is recorded in source-lock.json and
reports/roku-streaming-repair-native.json. The local software-HDR timing limitation remains explicitly recorded;
SDR cancellation passed 20/20, and accelerated CI passed its cancellation check. Device acceptance is still open.

Delivery retest: build 214 (IPA run 42641842437) passed the app tests and full packaging. The downloaded IPA's
SHA256 is 7decfff5fa03b593844e940d02f7e5e7a3ba4e4d28814ddaf7dc220cba44ad46; its r42 framework, casting Python
sources/3.11 bytecode and 154 unsigned, unencrypted ARM64 images were verified. Receipt:
reports/roku-drive-test-delivery-r42.json. The owner must still check real TV startup, sustained picture/sound and
seeks. This delivery does not mark device behavior as passing.


## ISSUE-140 — Build 214: coalesced fragments, partial delivery and missing captions (2026-11-09)

Status: owner's device retest failed; host repair candidate implemented, native CI and new test IPA pending.
The latest owner-provided log identifies build 214/r42. Media Assistant takes the link and Roku reads both
playlists and both init headers immediately; Wi-Fi discovery/connection succeeded. Its segment responses then
show cancellations and zero-byte totals. Those totals are unreliable: `respond` recorded bytes/counters only
when the entire body finished, so a canceled large response erased its delivered prefix. They do not establish
zero network transfer or establish a decoded picture. Apple TV's subsequent native AirPlay requests are visible;
this log does not establish a successful attempt through Roku's built-in AirPlay receiver.

Root causes and repairs:

- The prepared writer coalesces several GOPs into large storage fragments. The r42 plan used only each fragment's
  first indexed sample, so even frequent-keyframe movies became 30–70-second HLS segments. A bounded four-cursor
  metadata scan now reads moof sample durations/flags/CTS offsets, gathers the complete keyframe timeline and
  chooses actual boundaries around six seconds. It leaves the saved file, Drive workflow, resolution and encoded
  picture alone. Invalid metadata falls back without publishing a partial plan; true long GOPs still need longer
  windows. The saved-file fragment layout stays coalesced for efficient normal Kodi playback.
- Segment sends now report actual partial bytes and media progress while writing, preserving cancellation evidence.
  Headers, HEAD and one-byte range probes do not count as delivered picture. Optional Roku ECP feedback adds actual
  play/buffering/error state when available. Unsupported feedback remains optional. Model and playback logs contain
  an explicit safe field list, excluding media URLs, serials, MACs and account state.
- Caption requests used the video seek index, read every stream, then filtered packets. The 1.5-second deadline
  repeatedly produced eight-byte empty WebVTT responses. The dedicated caption demuxer now discards video/audio
  before reading and seeks its own subtitle index. If a backward seek before the first indexed cue fails, a forward
  seek recovers that cue instead of retaining the probe's later buffered position. This keeps overlap cues and
  forward/backward caption seeks. Media Assistant also receives Kodi's current subtitle choice; its master now
  marks that text rendition as default. Roku's caption visibility setting still applies.

Research: Roku's streaming/closed-caption/ECP specifications, Media Assistant's published deeplink parameters,
Home Assistant's Roku media path and KSPlayer's AirPlay picker were reviewed. The existing AVPlayer/AVRoutePicker
approach matches those native AirPlay patterns. No third-party player/UI code was imported. Receiver projects are
not drop-in sender/packaging repairs; the concrete fixes above address the observed sender failures.

Regression protection: a private generated 32-second, constant-bitrate MP4 has coalesced storage, internal two-second
GOPs and text captions. Before changes: 46 checks, four failures (oversized HLS window, missing partial delivery,
zero-byte cancellation log and lost captions). After changes plus selection, seek and malformed-header checks:
102 checks, zero failed. The copied movie decodes every one of 768 frames exactly once. Additional local checks:
141 streaming, 13 startup and 142 Python checks passed. The initial caption test used a master-only path helper and
was corrected to strip either playlist filename before confirming the real deadline failure. The first code compile
needed a forward declaration for the moved sender helper. A mistakenly named Python test path was corrected to
`test_play_on_tv_start.py`. The first project scan rejected the two new native source files; their exact paths are
now allowlisted, retaining all other scanner rules. These setup failures are not hidden as passing device tests.

Receipt: reports/roku-build214-retest.json. Native CI/new IPA and real phone/Roku acceptance remain pending.

Additional regression finding (synthetic evidence, not inferred from the owner's raw movie): a B-frame fixture
using signed composition offsets initially returned HTTP 500 for later segments. FFmpeg 8.1.1's `mov_read_trun`
read version-1 offsets as unsigned during MFRA-to-DTS arithmetic. The shipped LGPL patch sign-extends these offsets
and prefers explicit TFDT for actual sample decode timestamps, retaining MFRA for fragment lookup. The first local
patch rebuild needed a PRId64 string correction; the final patch reverse dry-run passed. A remaining first-cue
presentation offset was corrected to one stream-wide offset instead of re-anchoring each fragment to TFRA. Finally,
the container average rate made decode ladders overlap and MOV marked opening keyframes as discard; the nominal
rate selected by `av_guess_frame_rate` keeps those boundaries monotonic. The expanded 102-check suite now decodes
all 768 B-frames as well as the original 768-frame fixture exactly once, with no failed segment requests. Existing
static tests were updated for the selected-subtitle master and functional native caption-seek coverage.


## ISSUE-141 — Touch seeking and apparent download stalls, build 214 (2026-11-09)

Owner supplies a new private log and the player-bar screenshot. The supplied log ends during Settings/Library
navigation; it does not record the actual playback/drag gesture. The native slider bug was established from
Kodi 21.3 source and a compiled handler harness, not inferred as a measured device frame rate.

Touch root cause: GUISliderControl's mouse-drag branch marks `m_dragging`, but the touch gesture branch did not.
Consequently every PAN ran the seek action and Process kept replacing the thumb with Player.Progress. The native
patch marks touch BEGIN/PAN as dragging, commits the seek once on END, and restores playback progress after ABORT.
A compiled harness using the actual handler reproduced failure before the patch and passed after it: 100 PAN
moves, no intermediate seek, one seek on release, cancellation and mouse-click behavior. The patch applies cleanly
to the pinned upstream slider source. Actual iPhone touch smoothness and a new native build remain unverified.
No player layout or artwork changes are made.

Download evidence: AllDebrid-to-phone reads varied from about 1.1–11.9 seconds per 32 MiB; Google Drive PUTs took
about 8.3–31.4 seconds. HTTP 308 means Drive accepted a resumable-upload piece, not a failed download. Progress
updated only after a whole 32 MiB upload, so the bar stayed still for those intervals. The streamer now uses at
most 8 MiB per piece, preserving the existing one-piece read-ahead and resume checks. A bytearray avoids repeated
copying of an ever-growing immutable buffer. Source reads check cancellation between 1 MiB reads.

A second confirmed bug put the playback throttle before processing successful upload responses. An upload that
had already finished could wait through playback before being marked done. Confirmed offsets and final success
are now processed before throttling the next piece, for both streamed and local uploads. Existing intentional
playback pauses and buffering protection remain; this is not a claim that real network slowdowns disappeared.

Validation: 22 AllDebrid/streaming tests, 23 upload tests and two HTTP-piece tests passed, including resumed bytes,
8 MiB progress checkpoints, progress-before-throttle and no throttle after completed upload. The first new test
run lacked the mock patch import, now corrected. A patch-check command initially used a not-yet-created working
directory; rerunning after creating it passed. Raw logs/media stay outside Git. Actual-device retest is pending.

An owner-attached episode can be used as a private rig fixture for decode, timeline and seeking tests. Keep it
outside Git, use its existing path in the rig and compare with synthetic fixtures. Desktop rig results cannot
establish iPhone gesture dispatch, networking or background behavior. No episode was attached in this turn.


ISSUE-141 follow-up: the public 4K movie host check passed startup, five seek requests and four first-frame decodes.
The first run could not connect because its private HTTP stand-in had stopped; restarting that stand-in resolved
the harness failure. No desktop app is claimed: release/artifact inspection found no compatible Linux rig binary.
See reports/public-movie-seek-check.json. The native CI host job remains in package installation, so its full suite
and new IPA are not represented as passed. No additional desktop Kodi build was started after the owner asked to
reuse the branch version.


## ISSUE-142 — Owner-approved streaming recommendations and test IPA (2026-11-09)

Owner explicitly requests adding the recommended capability checks, buffering/cancellation, adaptive chunks,
clear transfer stages and seek diagnostics to this IPA and pushing it. Main merge is not authorized. Native r25
includes the prior touch seek fix plus gesture duration/submission timing and elapsed video-flush-to-first-decoded
picture queued to the renderer. The latter is queue readiness, not a measured display-vsync event. Host handler
checks and pinned-file patch application passed; native build and device acceptance follow. Other recommendations
are in progress. UI policy and its project skill were read before changing visible stages; reuse existing layouts.
The first diagnostic patch-write helper ran from the fixture directory with a relative repository path; rerunning
with the absolute repository root passed.

The preceding native run 42685265901 passed the framework compile but failed one of 3,307 host checks: the signed-CTS
B-frame fixture decoded 769 frames instead of the local expected 768. Investigate source fixture frame count and
packet preservation before accepting any candidate; do not relabel that run as a full pass.


ISSUE-142 implementation: explicit HD-only Roku capabilities start in H.264 SDR/AAC stereo mode; unknown
capabilities preserve the existing route. A connected receiver failure gets one compatibility retry, preserving
phone pause ownership. Native buffering uses a bounded 12–18 s target and cancels obsolete copied-video reads
on seek, then clears interrupted demux read state before reuse. Upload chunks adapt at 256 KiB boundaries within
1–8 MiB, retaining one-piece read-ahead and Drive-confirmed resumability. Existing transfer rows name the active
read/upload/hold stage. A regression test ensures playback labels never hide a real scheduled network retry.

Fixture diagnosis: FFmpeg versions can duplicate a frame under the default output cadence when transcoding
negative-composition-offset input. The fixture now explicitly passes timestamps through. The assertion compares
all decoded output frames with actual input frames and the ordered compressed video packet digest, rather than
a local hardcoded frame count. The digest helper reports track count (not frame count); an initial new comparison
mistakenly compared the three-track source with the video-only output, corrected before commit. Focused tests
now pass 103 checks, including signed CTS. Recommendation checks pass 37 checks, including actual stereo audio,
retaining compatible 4K HEVC and successful decoding after canceling an old copied read. Full native CI is required.

Python checks pass: casting 61, direct transfer 24, upload 23, status 26, remux contract 29, calibration 41 and
portrait 50. UI guidance/project scans pass. The patch checker initially flagged whitespace-only unified-diff
context; preserving valid empty context lines fixed it, and pinned upstream patch application passes. Existing
rig start fails because the desktop Kodi binary is absent; visual and iPhone/Roku acceptance remain pending.


ISSUE-142 follow-up checks: slow-source latency passed 46 checks; prefetched segments returned in 4.3/1.8 ms.
Casting now passes 62 tests with additional failed/canceled fallback, HD-only capability and already-paused-phone
cases. Compatibility preparation itself is inside the exception handler so an interrupted retry also restores
phone playback. A CLI artifact download was rejected by the artifact storage endpoint; the GitHub connector
successfully fetched the same candidate archive, which was downloaded and SHA256 checked locally. No release
pin is accepted until the full native suite passes.


ISSUE-142 full candidate run 42694006257: framework compilation passed; host suite failed 3 of 3,319 checks
(all one legacy prepared-file test), so no framework release or IPA was published from it. The synthetic DoVi
fixture has HEVC level 255. The new documented Roku codec limit correctly requires conversion, while the old test
required copy mode and had restored the unavailable host H.264 encoder. Update that test to require conversion
for this invalid-level fixture, retaining packet-copy assertions for the compatible sources including 4K HEVC,
and use the same MPEG4 host reference encoder as other conversion tests. Full native retest follows.
The public 4K H.264 test produced valid 1080p seek output and three decoded samples, but cold Linux software
conversion took 31–133 s, which fails real-time performance. This is retained in its report; iPhone hardware
conversion and actual Roku/caption acceptance remain pending.

The precommit scanner blocked a generated Python bytecode file from the private native-artifact inspection
(import run without `-B`). Removed that generated file, reran with bytecode disabled, and rescanned before commit.
No binary, media or private account data was committed.


Packaging checks: the initial customized-IPA unit run failed its Python 3.11 bytecode check because only 3.12 was
installed locally. Installed an isolated managed Python 3.11 under private scratch storage; all 11 customized-IPA
checks then passed, alongside 7 unsigned-IPA and 11 foundation checks. No packaging requirement was relaxed.
The corrected candidate is run 42695837108 from source 0a5ad576ad757233384532186a105a096a8517fc; its framework
compile passes and full host/E2E checks remain pending at this checkpoint.

Follow-up status regression: a resumed transfer used its last pre-pause byte acknowledgement to calculate silence,
briefly labeling the playback hold as a network delay. Status now uses the latest explicit phase transition for
that timer while retaining Drive-confirmed percentage; 27 state tests pass, including a real subsequent stall.
The glass-bar contract test also matched a literal space on an otherwise blank patch context line. Aligning it
with the whitespace-clean native patch retains the surrounding frame-loop code assertion and updates verified
r25/previous-r24 release expectations; no native behavior change is required.


ISSUE-142 verified candidate: run 42695837108 from 0a5ad576ad757233384532186a105a096a8517fc passed all 3,319 host
checks, end-to-end conversion/interruption/resume/expired-session/slow-source checks (zero failures), and the
ARM64 iPhoneOS compile. Its candidate archive SHA256 is c1562e136d42d3fe694435b6175bfdac600a08bcdd450946e9e227210d243be8.
The r25 executable was separately built, released, hash checked and compared exactly with its CI artifact.
Publication and IPA packaging are authorized by the owner; actual phone/Roku/visual acceptance remains pending.


ISSUE-142 packaging failure: run 42697763579 (build 215) passed app regression tests and bundle apply/restore,
then stopped fetching the portrait executable. The new r25 pin mistakenly used the release ZIP hash; the existing
fetch contract checks the extracted executable hash. Corrected `executable_release.sha256` to verified binary
c3f0560c3731f53408a9e7c202b7108ef472272e72c873042e7b400bc1c79e2c and retained the archive digest separately
as `archive_sha256`. The binary still equals the successful native CI artifact; no native rebuild or behavior
change is needed. Validate through the actual portrait fetch helper before retrying packaging. No build-215 IPA
was published. This was a pinning mistake, not an upstream download or runtime streaming failure.


ISSUE-142 delivery/retest: the actual portrait fetch helper accepted the corrected r25 binary digest and published
r6 glass bar; all 28 glass-bar contract tests passed. Packaging run 42698801783 then passed every stage and
published build 216 from fd6ef1cdc7ca26397d1cfea0c0486bb270490417. The downloaded public asset matched SHA256,
ZIP integrity, exact verified r43 framework and r25 executable after signature removal, current casting/transfer
helpers, Python 3.11 bytecode, seek markers and 154 unsigned/unencrypted ARM64 images. Delivery receipt is
reports/streaming-recommendations-delivery.json. Native/software gates are complete; actual iPhone/Roku smoothness,
caption rendering, sound and visual acceptance remain pending. No live Drive account access or main merge.


## ISSUE-143 — Build 216 device retest: seek release resets position; conversion queue idle (2026-11-09)

Owner reports smooth dragging but release jumps to the beginning, seven conversions stay queued, and Start now
has no effect. This request is a findings review. Raw log and device screenshot remain outside Git.

Confirmed log evidence: build 216 with Kodi r25 and AirPlay r43 is installed. At 13:18:14, 13:19:14, 13:20:14
and 13:21:14 the preparation state has seven waiting jobs and empty current; no worker heartbeat is present.
The screenshot independently shows zero Working/seven Up next. Conversion is not observed actively encoding.
The library refresh and local playback from Drive succeed, with about 23.2 GB free. No Drive authentication,
network-timeout or out-of-space error establishes those as the cause in this capture. No new TV casting result
is established by this log.

Confirmed seek regression in the previous slider repair: pinned Kodi GenericTouchActionHandler sends gesture
END as velocityX/velocityY followed by finger x/y. GUIWindow turns the first two amounts into the point passed
to the exclusive slider. The new END handler calls SetFromPosition(point), treating velocity as a coordinate;
a stationary release clamps to zero. A 50%-pan/zero-velocity-release reproduction produces a 0% seek. Four device
release logs at 13:20:15/19/25/30 and subsequent flushes/sync warnings corroborate the owner report. The prior
handler harness checked drag ownership and seek count but stubbed coordinates, so it missed the resulting
position. Future regression protection must exercise real END payload packing and target percentage.

Confirmed conditional Start now bug: the action writes priority/retry state but never clears persistent paused-conv.
The service skips process_one while that pause exists and no current job is running; request consumption occurs
inside process_one. Reproduced with actual request/pause files in an isolated synthetic profile: the request stays
pending and applying it does not clear the pause. The device log does not include the saved pause flag, so this
is a proven blocking code path and a plausible queue explanation, not a confirmed on-device pause-state diagnosis.
A future fix should process explicit start requests before the pause skip and retain the intended pause ownership.

Review only: source behavior unchanged; no new IPA published. Device acceptance remains failed/open for these
symptoms. The new build's prior host/build passes do not override this actual device evidence.


ISSUE-143 repair authorized: owner requests fixes and a new IPA, then clarifies that eligible downloads/uploads/
conversions must automatically start while idle. Native r26 commits the already-dragged percentage via SendClick
on END; no release velocity is interpreted as position. A new compiled test extracts the actual pinned Kodi
slider methods, generic gesture-END packing and window dispatch, with platform/rendering stubs. All 32 target,
velocity, scale, cancel and tap scenarios pass; the previous r25 patch fails the same test (target 0 becomes 100
with a high release velocity). Initial harness compilation lacked two control-ID stub members; adding these
platform fields fixed compilation without changing tested Kodi methods. The native build runs this test against
its actual patched source tree, and IPA CI repeats it. Queue/scheduler repairs are in progress; device acceptance
remains pending and no new build is represented as delivered.


ISSUE-143 implementation follow-up: Start now resumes only the conversion channel for a valid pending job;
upload pauses and unrelated queue actions retain their ownership. The service reads saved requests before its
pause skip, recovering requests left pending by older builds, and checks for new idle work every 20 s instead
of 120 s (startup remains 5 s, pending commands 5 s, known retry backoff remains respected). Diagnostics now include
pause flags, request counts and scheduler reasons, without file IDs/names. The old log lacks the pause flag, so
the exact prior idle gate is not retrospectively established. The new evidence makes that gate observable.

The first r26 native run 42705056711 stopped in the new host regression harness, before native compilation:
the actual patched GUIWindow also references layout/property helpers that the initial harness omitted. Added
those platform stubs and made default tests apply the window patch too; all 32 scenarios pass against that path.
The first scheduler harness missed the service function-attribute stub, and the initial diagnostic request counter
used a dict-only reader for a JSON list. Added the function stub and explicitly counted list requests; the
scheduler/control diagnostics tests now pass. Full native rebuild and IPA validation follow.


ISSUE-143 scheduler coverage now executes the actual service loop with isolated queue/control files. Ten tests
pass: automatic idle conversion, upload followed by conversion, old/new Start now, preserving unrelated upload
pauses, invalid/blocked requests, honoring explicit conversion pause, retry eligibility, missing account, busy
transfer lock and privacy-safe control counters. Silent missing-account/lock skips now emit a scheduler reason.
Focused existing suites also pass: preparation 59, runtime 4, diagnostics 14, slowdown 21, library status 48,
status model 27, pages 37, direct downloads 24 and uploads 23. Portrait suite is still running at this checkpoint.
Native r26 run 42705743785 from 403bd10e683e8054c6437a1883895d662f80d1d9 is building; the previous failed
harness run remains recorded above. No app layout, styling, Drive library, credentials or main branch changes.


ISSUE-143 native verification (2026-11-10): run 42705743785 from 403bd10e683e8054c6437a1883895d662f80d1d9
passed all 32 real gesture/slider dispatch scenarios against the patched native tree, then compiled and published
Kodi r26. The public release executable equals the CI artifact, with binary SHA256
f4379642605486f9a09f16366e9d2f32279f3ce8c8c0b665a7465a17404678d3. Archive SHA256 is recorded separately as
d34ea5d0c349906b428a406ebf4a1dc4dfcf4e765223bec4a516d609ed2e220b. Native patch and pinned upstream commit
also match. The actual portrait fetch helper accepts the new binary pin; glass-bar contract 28, portrait 50,
scheduler 10 and the other focused suites pass. IPA packaging follows. Owner authorized this test IPA; no main
merge or device acceptance is implied. AirPlay r43 is reused unchanged.


ISSUE-143 delivery (2026-11-10): run 42732787090 passed every packaging gate and published build 217 from
16daca2621ad1272a84991e4fcb9b5c4cd051c30. Downloaded public IPA matches the release digest, ZIP integrity,
exact verified r26 executable and unchanged r43 framework after signature removal, current scheduler/controller
helpers, compiled Python 3.11 hashes for all four changed helper modules, and 154 unsigned/unencrypted ARM64
images. Receipt: reports/seek-queue-repair-delivery.json. The current worktree scan and UI guidance pass.
This closes the source/build/delivery work, while actual device seek release, automatic background work and
Roku/caption acceptance stay open. No live Drive credentials/media access or main merge occurred.


## ISSUE-144 — Build 217: conversion appears frozen behind slow Drive uploads (2026-11-10)

Owner supplies a screenshot rounded to Converting 8% and a new log. Review only; raw log/screenshot stay outside
Git. The log confirms build 217. At launch conversion_paused=true and 15 pending preparation requests; the service
clears that pause, consumes the requests, reports seven eligible jobs and automatically opens an episode. This
provides actual device evidence that the ISSUE-143 pending-start recovery works; it does not accept seek behavior.

Conversion progress advances from 3.024% at 18:57:04 to 5.992%, then 7.519% at 19:02:04 (device log time).
The worker heartbeat remains fresh (0–1 s), pause flags are false, and no Drive-read error is recorded. Most
importantly, Drive PUTs continue to succeed: 32 MiB in 145.655 s at 18:58:55, 141.016 s at 19:01:16, and
121.274 s at 19:03:18, all HTTP 308 acknowledgements (0.22–0.26 MiB/s). The capture ends at 19:03:36, eighteen
seconds after the last acknowledged piece. This is ongoing work with long stalls, not evidence of a permanent
app freeze. The upload path is the measured bottleneck; the log does not identify whether the underlying cause
is local uplink, carrier/router, Drive routing/throttling, or another transport factor.

Source confirms conversion output still uses drive_prepare.Sink MAIN_CHUNK=32 MiB and a bounded four-piece
queue. The earlier adaptive chunks changed Drive.upload_stream for direct copies, not this separate conversion
sink. A full output queue blocks the producer, so source reads and converter progress can remain unchanged for
minutes while a large PUT is in flight. prepare_cloud publishes current/rate from native progress callbacks;
upload acknowledgement alone does not refresh that UI model. Consequently stale/dash speed fields and the
unchanged generic Converting label conceal the upload wait. The source video is copied (HEVC 3840x1920, 10-bit,
copy=True), with audio processing; this log does not establish a slow 4K picture encoder.

Future repair should adapt aligned upload pieces in the conversion sink and expose upload/backpressure metrics
independently of native progress. Keep checkpoint windows independently sized: reducing MAIN_CHUNK must not
silently reduce MARK_CAP and break large-fragment/re-encode resume. Smaller pieces improve responsiveness and
recovery, but cannot establish increased uplink bandwidth. No code repair, new IPA, or runtime completion is
claimed in this review.


## ISSUE-145 — Unnecessary Drive preparation and separate Umbrella source-opening timeout (2026-11-10)

Owner wants compatible files kept unchanged, distinguishing this efficiency change from Umbrella's AirPlay bug.
The supplied latest build-217 log has Umbrella playing H.264 + EAC3 + ASS in MKV; Kodi demux takes 22 s and later
buffers once. First AirPlay attempt opens the source in 1.954 s, spends 43.045 s inspecting its index and reaches the
45 s startup deadline. There is no HLS endpoint or TV handoff. Later attempts are cancelled after 2 and 7 s, so they
are not codec-rejection evidence. A concurrent 32 MiB upload takes 128 s, but the log does not establish contention
or Wi-Fi as the sole cause. Raw log, source URLs/headers and test media stay outside Git.

Efficiency fix: actual native copy-video/codec inspection now stops full preparation for supported H.264/HEVC
video before creating an upload sink. Exact ID/checksum/size/version binds local readiness; a changed file must be
inspected again. The original keeps its ID/content/properties, with no false remote prepared markers. On-demand
container/audio adaptation still serves playback. Optional automatic repacks of already prepared movies stop.
Pending app-owned staging is journaled for cleanup; committing/promoted transactions and owner-kept choices are
protected. Watch-after-download and existing-file reuse recognize inspected originals.

Separate Umbrella candidate: reuse Drive's bounded HTTP byte-range cache for resolved remote MKV/AVI/WebM before
the existing native bridge opens them. Foreground profile uses 2 MiB blocks, 16 retained blocks, two-block read-ahead
and no background slowdown gate. Preserve provider headers; do not forward Drive authorization. Loopback control
and media URLs have random per-launch tokens. The service owns the source through TV playback; secrets/source
URLs stay in memory. New sources replace old ones; stale leases cannot close new sessions. Existing Drive/Elementum
loopback and direct MP4/HLS routes remain as before. This reduces repeated remote opens; it does not prove the
owner's provider or Roku now works.

Failures and corrections: (1) Initial wrapper would close the service source after AirPlay's 45-second settle check
returned successfully. Code review caught native playback outliving the script. Successful playing handoff now
retains the source; cancelled/failed/exception paths release it. Runtime tests verify both AirPlay and TV handoff,
including native exceptions. (2) The conversion-speed suite failed two source-string checks: one omitted the new
foreground read-ahead profile, and the other predated adaptive direct-copy chunk arguments already in the branch.
Updated expected wiring while retaining actual range, cache, background slowdown and adaptive upload tests.
(3) A build-192 wiring check required optional automatic repacks; updated to the newly owner-requested policy.
An attempted nonexistent test_drive_stream.py invocation also failed; actual range-cache coverage is in
conversion-speed and the new remote-media suite. No failed attempt is treated as a device regression/pass.

Retest: 17 focused suites, 442 tests pass, including compatibility 12, remote cache/controller 19, casting 62,
preparation 59, cloud transactions 26, conversion-speed 48, resume 12, scheduler 10, status 48, tools 31 and existing
library/watch/bootstrap suites. Real unchanged native host bridge streamed a generated H.264 MKV with identical
first video segment hash both ways: direct 7 upstream requests / 1.080 s; cache 3 / 0.335 s under 150 ms per-request
latency. Earlier run varied to 9 / 1.406 s versus 3 / 0.363 s; report records the latest repeat. These are host source
measurements, not iPhone/Roku acceptance. New suites run in import-review CI. UI guidance and project scanner pass;
policy read, existing text slots reused, visual/device review pending. Evidence: reports/compatibility-filter-review.json.
No native source/pin change, new IPA publication, account access or main merge in this patch.


## ISSUE-146 — Adaptive preparation uploads, accurate transport status, expired links and explicit Refresh (2026-11-10)

Owner approves the three recommendations and asks Refresh to inspect files before converting an already ready
episode. Root causes extend ISSUE-144/145: conversion output still issued whole 32 MiB PUTs; upload evidence only
updated at the end of the producer batch and UI relied on native callbacks; Refresh could only reuse an existing
probe rather than inspect a previously unknown original; retrying an expired resolved Umbrella URL reused it.

Repairs: preserve 32 MiB producer/on-disk pieces and the independent 256 MiB resume window, while each PUT starts
at 1 MiB and adapts between 1–8 MiB in 256 KiB multiples. Successful small pieces do not consume the retry budget.
Partial/lost ACKs query/resume only unconfirmed bytes and every confirmed piece updates speed. Final size/checksum
verification still protects the original. Finalization now checks upload-thread errors while waiting for queue room.

The independent runtime heartbeat exposes confirmed bytes, upload speed, active request age and transport phase.
It updates existing progress slots even while the producer waits for queue room or final flushing. Upload waits
longer than ten seconds say Waiting for Drive, with no invented ETA. Owner pauses and source verification retain
priority. Library status's explicit Refresh requests actual native inspection over the Drive range stream. Exact
identity caching survives restart; unknown/changed/failed sources cannot inherit readiness. Active conversion's
native instance is never probed beside itself: metadata/cache refresh runs beside it and unknown probes remain
requested until idle. Newer refresh requests and owner-kept/committing files are protected.

Umbrella AllDebrid's recognized unlock method registers selected link, resolved URL, name and size in a RAM-only
Home property, then the service broker keeps it with that exact source. HTTP 401/403/404/410 gets one unlock through
the existing account, shared between readers. A new filename/size/range total is rejected; provider headers/ranges
are preserved and the account credential goes only to the AllDebrid API. No new scrape, torrent, file download or
account flow. Unrecognized upstream hook shape is left unchanged. Other providers retain their current route.
Current public upstream blob 181335b6a51ff73575bbcef10935edfa248c30b6 was patched, compiled, executed with stubs
and checked for idempotence outside Git; actual owner provider access was not used.

Failures/diagnosis/retest: the existing upload concurrency test expected literal 32 MiB HTTP requests; its byte
integrity/nonblocking checks remain, now asserting bounded requests and exact total. The first adaptive sender
review caught that an eight-iteration loop would count successful pieces as retries; the revised loop counts
failures and a >8-piece regression passes. Another review caught finalization's blocking sentinel enqueue after
an uploader fails; a regression now fails promptly instead. The slowdown source-string test predated the foreground
cache profile from ISSUE-145; expected wiring now includes it, retaining actual background slowdown tests. A
heartbeat test's fixed 40 ms wait failed under host load (initial phase observed); it now waits up to one second
for the actual phase, retaining heartbeat/expiry assertions. All failure records remain; no device pass is implied.

Validation: 24 focused suites / 545 tests pass (report includes exact scripts/counts), scanner and UI guidance pass.
Native host comparison with 150 ms local request latency produces identical 467,251-byte video segments: direct
8 requests / 1.255 s, cached 3 / 0.378 s, cached+simulated HTTP expiry 4 / 0.511 s and exactly one API renewal.
These are generated fixtures/local HTTP/mocked AllDebrid responses, not live provider/iPhone/Roku results. Source:
reports/refresh-streaming-checks.json. Existing UI layout/style and verified r26/r43 native pins are unchanged.
Owner requests this updated test build for a retest; IPA packaging follows. Device and visual acceptance remain open.


ISSUE-146 packaging attempt: build 218 / run 42755096028 from 7c27f81d9d17bdfab366da0776d49af57607e2d6
stopped before IPA creation/publication. test_airplay_remux still required the old "AirPlay converts this video"
label, removed under ISSUE-145 because supported originals do not require background conversion. Corrected the
wording assertion while retaining functional source-routing checks; all 29 tests pass. The subsequent artifact
upload failure was secondary: tests stopped before producing the review ZIP. Ran every remaining packaging-test
script locally; all pass after setting the installed KODI_IOS_PYTHON311 path for the customized-IPA bytecode test
(the first local run omitted that environment variable; CI already supplies it). The app source/pins did not change
for this CI correction. Exact additional scripts/counts are in the checks report. A new source checkout/build run
is required; rerunning the immutable failed checkout would retain the old assertion. Build 218 was never delivered.


ISSUE-146 delivery: corrected source/test checkout 2d658de5ede446f9d8170a5c0185b1e5ee3c3efa passed every
workflow stage in run 42755715794 and published IPA 219. Downloaded release digest/ZIP, exact r26/r43 native
binaries after unsigning, 18 current helper sources and Python 3.11 source hashes, and 154 unsigned/unencrypted
ARM64 images independently verified. 24 focused suites / 545 tests and 38 remaining packaging test scripts pass;
all actual CI gates pass. Receipt: reports/refresh-streaming-delivery.json. This closes source/build/delivery work;
actual iPhone/Roku/provider behavior remains pending owner retest. Build 218 failure is preserved above. No main
merge or live owner-account/media access occurred. UI status values/text reuse the existing layout; visual review
remains pending.


## ISSUE-147 — Seek intent rollback, blank AirPlay captions and missing continuous-hour stop evidence (2026-11-10)

Owner supplies a new log, reporting that releasing the seek bar does not retain/play the chosen point. They add
missing subtitles and a stop after about an hour, and confirm the hour was continuous TV playback through AirPlay.
This is an investigation request; no new app fix/native release/IPA is produced in this review. Raw logs, URLs,
identifiers and the expanded host harness stay outside Git. Report: reports/seek-subtitle-stop-review.json.

Capture identity/limits: device log spans 21:38:48.457–21:43:56.863 (308.406 s, device clock), identifies build 217
with Kodi r26/AirPlay r43, the same native components retained in build 219. The logged TV user-agent reports Apple
TV. The hour-long session itself is absent; do not call a short-session error proof of that earlier hour-long stop.

Seek evidence: eight release handlers run and every submission takes 500 ms. Video first-picture-after-flush
markers range 846–7561 ms (some also occur during startup/return from AirPlay, not only seek release). The info-level
log does not include requested/landed times or all pointer-event IDs. Source trace explains the synchronous 500 ms
submission wait: VideoPlayer::SeekTime calls SynchronizeDemuxer, which can wait 500 ms on the calling GUI thread.

Expanded host reproduction compiles pinned real SendClick/SetFromPosition/OnMouseEvent, window gesture dispatch,
generic END packing and the actual Process player-info refresh block, with platform stubs. Normal drag 50% releases
50%, then the next info refresh while the backend is still at 3% redraws 3%. Insert an unrelated mouse-motion event
before that refresh/release and OnMouseEvent's unconditional m_dragging=false lets it overwrite intent: release
submits 3%. This is a concrete code defect and a plausible path for the reported behavior, not proof that this
exact event interleaving occurred on the phone. The earlier 32 r26 scenarios passed their limited dispatch cases;
they omitted render refresh/unrelated events and did not prove retention during an unfinished seek. First expanded
harness compile failed because its SetIntValue stub omitted default arguments; adding those defaults allowed the
actual-method reproduction. Product code is unchanged in this review.

Subtitle evidence: Kodi selects ordinal 0 and Apple's player selects English. Prepared fast path advertises two
text renditions. There are 32 subtitle-read I/O failures and 31 HTTP 200 responses containing only 8 bytes of empty
WEBVTT, completing in 1509–1599 ms. Native serve() gives lock acquisition, demux opening and cue reading a single
1500 ms deadline, closes the demuxer/source on expiry, and responds successfully with empty WEBVTT after failure.
Repeated requests can therefore keep opening/aborting the reader and serve blank captions as successful content.
A cue-free interval is valid, but these logged I/O failures are not evidence that captions were disabled or absent.

Stop evidence: this short session reaches playing and later closes with Apple's local clock at 16.6 s. Source reads
of 64 KiB take 1011–3453 ms, video byte-range responses repeatedly end partially, and Apple reports -12889 plus two
-15628 CoreMedia errors. These show real source/streaming trouble during this captured session. An incomplete range
can also result from a receiver closing/reseeking, so do not label every partial response an upstream failure.
There is no basis here to assign the earlier hour-long stop to Wi-Fi, an expired link, or a hard time limit. Need
kodi.old.log or the actual log covering that continuous hour and its stop, before further restarts rotate it away.

Repair direction: keep dragged/pending seek intent independent of progress polling and unrelated pointer events;
avoid a synchronous demux wait in the touch UI path; record requested and landed times. Warm/prefetch/cache captions
on an independent worker, retain unfinished work and distinguish failure from a genuinely cue-free interval. Native
rebuild/device retest would be required for a shipped native repair. These are findings/directions, not a claim
that build 219 fixes them. Device acceptance and main remain unchanged.


ISSUE-147 supplied kodi.old.log follow-up (2026-11-10): the new file is the same build-217 session, with all
1,993 prior lines an exact prefix. It adds 59 lines / 17.764 seconds, ending at 21:44:14.627; total capture length
326.170 seconds. Added lines show Kodi starting orderly application shutdown at 21:44:10.741 and services exiting.
The captured AirPlay player had already closed at 21:41:10.298, so this later shutdown is not the initiating cause
of that earlier AirPlay failure. There is no crash trace in the added tail; the file ends during teardown, so this
is not proof of final process exit status or an OS-level absence of termination. No hour-long playback/stop is
present in either file. The seek/caption findings stand; the specific continuous-hour stop cause remains unknown.
For a future recurrence, export immediately after the actual stop before exiting/restarting Kodi, since rotation
can replace the needed session. Follow-up recorded in reports/seek-subtitle-stop-review.json. Review only; no app
source change, new tests/build/IPA, account access or main merge.


## ISSUE-148 — Build 219 skips faster opening; Umbrella cache fails to register (2026-11-10)

Severity: HIGH. Components: Library status Refresh / preparation policy; service-owned foreground source cache.
Owner: compatible video skipped conversion successfully, but also skipped faster opening; Refresh should audit
the entire library and repair missing preparation. Umbrella stays loading and never connects.

Evidence: supplied build-219 session spans 06:35:11–06:43:22 (device clock). At 06:35:24 the media_source_bridge
startup raises AttributeError: PosixPath has no setProperty. Both Umbrella starts report source_cache=false.
First attempt is cancelled after about 36 seconds; the next takes about 42 seconds inspecting its index and
reaches the 45-second opening deadline. This fails before TV connection; Wi-Fi failure is not established.
Raw logs remain outside Git.

Root causes:
- DEC-031's codec-only skip also cancelled repack jobs and trusted prepared/cache flags before any full file audit.
  Manual Refresh inspected only unknown files, so a compatible cached file could never regain missing faster-open work.
- The source broker was registered on the service's home filesystem Path rather than Kodi's Home window.
  Standalone cache tests passed but never executed the service setup, missing the integration error.

Repair:
- Manual Refresh re-reads every eligible file, probes actual tracks and checks bounded MP4 box/index ranges.
  Compatibility and fast-open evidence are separate. Naturally front-indexed MP4 and valid indexed prepared files
  are kept; MKV, tail-moov MP4, unindexed fragments and known older prepared layouts queue only missing layout work.
  Supported picture is copied; unsupported video retains native conversion. Source identity is rechecked afterwards.
- Already-ready metadata cannot bypass a requested repair. Owner-kept/committing/promoted originals stay protected;
  active native conversion defers inspection; failed reads retry without reporting a fresh successful audit.
  Repeated Refresh preserves existing output/checkpoints and failure backoff for a still-needed repack.
- Service registers the cache through Window(10000); lifecycle closes startup failures and clears its own endpoint
  on abort. Drive/Elementum loopback and already-working MP4/HLS routes are unchanged.
- Existing status fact slots show faster opening independently; no redesign or native component rebuild.

Regression evidence: full-library/repeated-refresh tests, prepared-marker override, missing-layout repair through
actual queue promotion/verification, changed-source rejection, owner/commit safety, cancellation and range guards;
real generated native MP4 layouts checked. Actual service startup regression fails against original HEAD and passes
with Path home after the repair, including selected-source range read and shutdown. See checks report for totals.

Status: source repair implemented; host checks recorded separately. iPhone/Roku/provider acceptance is pending.
The source-opening timeout can have additional provider causes; this fixes the observed missing cache route.
ISSUE-147 seek intent, subtitle timeout and unobserved continuous-hour stop remain open; no repair is claimed here.

ISSUE-148 follow-up before delivery: final review found the full-audit marker could be consumed when its only
file was actively converting or recovering a transaction. The marker now remains pending through both cases,
then inspects the resulting file when safe. Two actual-queue regressions cover this. Build-220 packaging was
superseded and cancellation requested before delivery; its workflow outcome is recorded in the checks report.

ISSUE-148 delivery: verified IPA 221 from fcae63e0f3dc83a8fb537cbea4d863e3ebfc5b29, run 42842353113 success.
66 suites / 1,174 unit tests plus 32 existing slider scenarios and all CI stages pass. Downloaded IPA checksum/ZIP,
19 helpers and Python 3.11 source hashes, verified native binaries and 154 unsigned ARM64 images checked.
See reports/refresh-layout-cache-delivery.json. Source/host repair complete; actual iPhone/Roku/provider and UI
acceptance remain pending. ISSUE-147 is not included. Main remains unchanged.

## ISSUE-149 — Build 221 cancels AirPlay during native startup (2026-11-10)

Severity: HIGH. Components: AirPlay controller, native first-segment priming, source diagnostics.
The supplied build-221 capture has two Umbrella attempts with source_cache=true. Inspection takes about
13 and 15 seconds. Both hit the controller's 60-second startup_timeout before TV handoff. Pausing background
uploads/conversion does not remove the second timeout. Video production takes about 14 seconds; audio finishes
with result -5 only after cancellation, so that result alone does not establish corrupt media/provider failure.
The older native “not H.264/HEVC” message is also misleading: copy eligibility can reject profiles/chroma/depth.
The capture does not identify the exact source-I/O bottleneck or establish a Wi-Fi fault.

Root cause: independent, overlapping clocks. The outer 60 seconds includes inspection; native priming starts its
own 55-second budget afterwards and produces video then audio sequentially. Unconditional segment-zero prefetch
can also compete with the resumed segment (63/64 in the capture); missing init can regenerate zero again.

Source repair: preserve a single native 100-second reservation-to-buffer deadline across queued work, inspection
and priming; advertise it to Python with 5 seconds of controller grace (old frameworks keep legacy behavior).
Prime video and audio concurrently at the actual resume target, cache that target's init and avoid unrelated zero
prefetch. Cancellation and bounded startup remain enforced. Logs now report codec/profile/pixel depth, separate
audio open/seek/scan/packet/I-O time, cache hit/miss/wait counts, HTTP status/retry/error/read time, deadline versus
cancellation and background pause state. Signed source URLs and account state are not added to diagnostics.

Host regressions: reservation includes queued delay; resumed first video/audio units are cached; copied and
converted target segments decode with their init; cancellation/readahead, streaming and seeking pass. The initial
recommendations run had 1/37 failures because its cancellation setup depended on old implicit zero-prefetch. It
now explicitly consumes zero to schedule real readahead, preserving its cancellation assertions; 37/37 pass.
One run against a separately launched range server failed after that server exited on resume, and the harness
continued into an unavailable playlist. The server is now owned by the same orchestration as the test, and failed
source-open assertions return before dereferencing missing playlists. Four healthy-server native suites pass
(211 checks). This environment failure is retained, not attributed to the iOS app.

Python test adapters initially assumed the source URL was the last controller argument, an exact old broker-status
shape and a pre-metrics unlocked DriveStream mock. Updated adapters assert the URL/lease separately and preserve
renewal/privacy assertions while checking safe metrics. Final targeted suites pass. Settings tests initially
assumed every Library option was an action; they now distinguish the new boolean and verify its default/help.
See reports/airplay-opening-episodes-checks.json for final counts and acceptance limits.

Status: implemented/tested as source only. No iPhone native framework rebuild, native pin update, workflow,
IPA/publication/push or main merge; owner explicitly holds the IPA. Verified AirPlay r43 remains pinned and does
not contain these new native changes. Rebuild/verify/pin native AirPlay before the next authorized IPA. Actual
provider/iPhone/Roku acceptance remains pending. ISSUE-147 seek/caption/hour-stop issues are not repaired here.

## ISSUE-150 — Newly released episodes require manual downloads (2026-11-10)

Owner requests automatic downloads for anticipated episodes of shows they download, checking on opening rather
than continuously. Source now enrolls confirmed TV downloads with canonical show TMDb ID and selected quality/
HDR/codec/source/size preferences. Existing shows can use Follow new episodes only in the season download menu;
Library settings offers Download new episodes automatically, default enabled. Registration is after confirmation,
not after a canceled picker; manual show registration does not require a running download engine.

Opening/foreground passes use fresh TMDb show/season dates, never episode titles as release proof. Future,
undated, special and older episodes are skipped. Bounds: 25 shows, 8 source attempts, 180-second planning budget,
30-minute per-show cooldown; an already-started source request can extend the pass up to its 120-second timeout.
A lightweight 15-second app-state check schedules only launch/foreground passes, postponing busy UI; it does not
periodically search sources while the app stays open. Media playback, background state, disabled setting, transfer
pauses and abort stop further work. Network/ownership failures defer; missing accounts/engine do not open dialogs.

Actual Drive/phone inventory plus matching queue jobs prevent repeats. Failed jobs retry a different source on a
later eligible opening; cancellations remain protected. Request IDs and exact show/season/episode matching ensure
only the requested automatic choice is queued. Late timed-out responses are suppressed rather than opening a
manual picker. Queue deduplication is now serialized and includes season, fixing the concrete collision between
same-number episodes from two seasons of one pack. Stale service saves preserve newly attached show identity.

Thirty watcher tests include advancing a synthetic future episode's actual date, restarts/preferences, ownership
failure, bounds/cooldowns, later seasons, dates versus names, cancellations, retrying failed queues, fresh exact
selection, canonical ID recovery, cross-season/concurrent queue writes, late/empty automatic results and the real
catalog-adapter → deck picker → queue integration with synthetic network/Kodi dependencies. Initial calendar test
incorrectly treated every season's episode 1 as owned; fixed the fixture to S1E1 and hardened season-row checks.
UI policy/routed HIG guidance read; existing settings/menu/notification controls only. No desktop Kodi binary
available, so visual/device and real provider/new-release acceptance are pending. No owner account/media accessed.
Status: code/host verification ready; held with ISSUE-149 for an eventual authorized native/IPA build. No release,
push or main merge. The owner should use Follow new episodes only for shows downloaded before this feature.

ISSUE-147 authorized repair follow-up (DEC-034, 2026-11-10): owner requests the three recommendations and a test
IPA. Slider polling now holds the dragged/pending percentage until reported landing or a bounded 15-second timeout;
unrelated mouse movement cannot end a drag. Progress actions use SendThreadMessage outside touch dispatch, with
requested/observed target and timing logs. Expanded actual slider/gesture/info-refresh harness passes 45 scenarios.
Native Kodi r27 candidate source 780c990 / run 42878755013 compiled and published successfully; artifact verification
and pinning precede IPA packaging. Patch generation initially introduced context trailing spaces; normalized them,
reran the harness/project/diff checks and published the corrected source, retaining both source commits.

Subtitle requests now use a bounded independent worker/cache. A request waits up to eight seconds without canceling
its in-flight read; pending/failed work is retryable HTTP 503 with Retry-After, and only successfully read cues enter
the cache (including legitimately cue-free intervals). Worker reading has a separate 45-second bound and media
lanes remain independent. Selected/next cues warm in the background; session cancellation wakes waiters, aborts the
reader and joins before freeing the plan. A generated-media regression deliberately delays a subtitle read ten
seconds: first request gets 503, the same work completes with actual text, a repeat hits the cache, invalid track
gets 404. Eight native checks pass. First compile inserted the worker before helper definitions; moved it behind
those definitions and recompiled. First delay test's control reply used HTTP/1.0 against a helper expecting 1.1;
the seven caption checks passed, control-response assertion failed. Fixed the control fixture's protocol/close,
then all eight passed. One old Python source assertion required the replaced trylock approach; updated it to the
bounded worker wait; actual delayed native test protects behavior. Full native/CI evidence follows in the report.

Automatic stop evidence samples safe native player/time/buffer/error/route fields, source cache/HTTP counters and
network progress. A bounded eight-minute local history and three rotating stop files are retained, the useful tail
is also emitted into kodi.log, and Export diagnostics includes them. A continuous-hour synthetic test verifies
capture after failure; normal end, explicit close, pause, seek and suspension are distinguished. This adds evidence
for the previously uncaptured hour-stop; it does not identify that historical failure's cause or guarantee a fix
for every receiver. No account/media URLs are added to these snapshots. Device and visual acceptance pending.

## ISSUE-151 — Downloaded movies bypass resume history (2026-11-10)

Owner adds: downloaded-library movies start at the beginning instead of offering Continue. Local and Drive movie
rows bypassed the shared history/resolver, unlike downloaded episode rows; initial zero during opening and paused
Kodi time during TV playback could also overwrite a saved point. Movie rows now batch actual local/Kodi bookmarks,
match shared history by title plus year, offer Continue from / Start from beginning / Cancel in existing Kodi select
controls, resolve the exact completed copy with its chosen offset and register it in shared progress. No TMDb ID
is fabricated: uncached movies retain a valid downloaded-copy route in Continue Watching. Existing provider/version
choices remain intact. Provider URLs are never browsed by filesystem RPCs; local copies still require the actual
completed-movie inventory. Native-library rows keep their existing route. The idle movie page refreshes when the
history revision changes. Initial near-zero opening samples cannot erase a saved point for twenty seconds; live
AirPlay position is saved and a bounded handoff guard protects it while Kodi moves from its old paused position.
Sixteen focused regressions pass; expanded packaging/UI/library/progress checks and device review follow. UI policy
and routed HIG playback/slider guidance read; existing controls and select menu, no layout/style redesign. Owner
approved native builds/IPA under DEC-034; no main merge. No owner account or media was accessed.

ISSUE-147 final regression follow-up: found that integer player progress within one percent of a fractional target
could still clear against the unchanged baseline. Record the pre-submit observed percentage and require it to
change before accepting landing; the fractional regression fails without this guard and passes with it. Kodi r27
is superseded before IPA; r28 source c829a92 / run 42881626230 passes 46 local scenarios and is building. Full native
suite also retained two assertions against the previous misleading conversion log string; update to the corrected
conversion reason while retaining actual decode/format checks. The first AirPlay candidate run 42881365570 compiled
its framework but is superseded for that test correction. Python restart assertion likewise needed its new diagnostic
wrapper reflected; library refresh's old raw-path assertion now checks the exact copy inside the resume route.
One unrelated upload nonblocking timing check measured 1.074 seconds against a 1-second bound while native/video,
portrait generation and parallel suites competed; retain the bound and rerun in isolation. No product relaxation.

ISSUE-147 verification follow-up: isolated nonblocking upload test passed unchanged, but full-file reruns measured
2.729 and 1.116 seconds at the one-second wall-clock assertion. Replace that timing proxy with a deterministic
blocked-upload event: the producer must finish all three writes while PUT is still deliberately blocked, then
release the network and verify the exact stored bytes. This strengthens the nonblocking guarantee without changing
application upload behavior or simply raising the old limit. The full 26-test preparation suite is rerun with it.
Local full native run (3251 checks) also lacked KR_TEST_FONT, causing 14 text-render failures despite valid cue
parsing. Use the host runner's documented DejaVu fallback for retest; no iOS font change. Four old burned-text
checks now assert the intentional unadvertised-track 404 and the old optional-caption timeout check now asserts
bounded retryable 503 plus prompt cancellation. One prefetch latency assertion ran under concurrent generation
load and is retained for isolated retest. Original full-run failures are kept in the checks report.

ISSUE-147/151 verification: final local native suite passes 3252/3252 with documented host font, strict prefetch
timing unchanged. All 62 Python suites / 1094 tests and 46 actual gesture/info-refresh scenarios pass; a final
post-pin packaging test needed its existing Python 3.11 environment variable restored and then passed. Stop
classification also captures an apparent end notification well before known duration and retains the final
snapshot on normal closes. Kodi r28 artifact/release/upstream/patch/ARM64 verified; AirPlay final candidate
923131c / 42883448916 passes native host, framework and end-to-end conversion jobs; exact artifact digest/ZIP,
new exports and ARM64 checked. Pins r28/r44 staged for verified framework publication then requested test IPA.
Device/provider/visual acceptance and historical hour-stop attribution remain pending. No main merge.

ISSUE-147/151 native publication verified: Kodi r28 release binary equals run 42881626230 artifact; exact patch
and upstream digest checked. AirPlay final 42883448916 passed host/framework/end-to-end jobs; verified artifact
digest/ZIP/new APIs/ARM64, publication 42886188374 succeeded and release archive independently downloaded and
compared byte-for-byte. Pins r28/r44 now point at these verified immutable releases. IPA packaging is next;
device/provider/visual behavior remains pending and the historical continuous-hour cause is still unknown.

ISSUE-147/151 packaging retry: build 222 / run 42886688945 stopped before packaging at GlassBar's stale r26
tag/digest snapshot after the verified r28 pin update; no IPA was produced or delivered. Subsequent audit found
AirPlay's old r43/previous-release snapshots too. Updated strict expectations to independently verified r28/r44
and their actual previous pins, rather than weakening/removing the checks. All workflow scripts from GlassBar
onward rerun under the existing Python 3.11.17 and pass, including 46 actual seek scenarios. Native app sources
and binaries are unchanged. Missing upload artifact was a secondary consequence of the early test failure.
Next dispatch a fresh packaging run from these verified test-only corrections; keep 222 in failure history.

ISSUE-147/151 delivered as verified test IPA 223: source f6b40982b97c8d67976e748e98381cfe7fd03759, run
42887751497 success. All 62 CI Python suites / 1094 tests, 46 actual slider scenarios, native CI 3336 checks plus
end-to-end conversion and local native 3252 checks pass. Downloaded asset digest/ZIP, exact r28/r44 binaries after
signature removal, 22 source helpers / 21 matching Python 3.11 hashes and 154 unsigned ARM64 images verified.
See reports/playback-retention-delivery.json. Failed 222 remains recorded; no app/native change was needed for
its strict test-pin correction. Historical hour-stop cause remains unknown; automatic evidence is added. Resume
reuses saved history; a progress point never recorded by old builds cannot be recreated. Device/provider/visual
acceptance pending, no main merge or roadmap acceptance-count change.

## ISSUE-152 — Full season offers individual episodes; quality must reflect usable sources (2026-11-11 UTC)

Owner found a Full season search offering an episode when no pack exists. Sorting partial releases below packs
still allowed a partial to satisfy that interaction. Automatic rest-of-season selection could also lower quality;
counting a source-picker result as a queued download was insufficient proof of acceptance.

Source repair: a scoped pack request exposes only verified, seeded, non-bad releases with full coverage. Cancel
ends the pack interaction. With no genuine pack, list aired episodes, exclude owned/queued entries, inspect their
sources without selection, then offer only qualities actually returned by the verified picker with episode
coverage. Exact-quality selection never falls back to a lower resolution. Queue receipts must match the request
ID and require the real cloud queue save. Explicit old episodes awaiting that quality are persisted separately
from following future releases and retried on opening/foreground. A foreground season interaction holds the
opening watcher's search lane. No source URLs or credentials are persisted. Unknown source formats/identity fail
closed; a completed no-results search can enter the fallback. Existing manual non-season pickers retain behavior.

Regression coverage includes real picker filtering and the HTTP redirect/cloud-save boundary, not just selected
source mocks: unavailable 4K, zero seeds/wrong titles/episodes, full versus partial packs including long lists,
empty/malformed sources, vanished chosen quality, actual queue receipt, cancellation and old-episode strict retry.
Initial new retry test exposed a pre-existing default logging callback that rejected keyword fields; corrected
the no-op callback. An inflight-filter edit initially shadowed the queued-result list; renamed the helper and
reran the focused suite. Desktop Kodi rig evidence and final check counts are recorded at the delivery checkpoint;
no device/provider success is inferred and no IPA is published under the current hold.

## ISSUE-153 — Accepted downloads invisible while uploads are paused, including after Refresh (2026-11-11 UTC)

Owner's build-223 logs show an accepted new job after the movie selection: total debrid jobs 11 → 12, new jobs
2 → 3, while one older job remained copying with an empty current record. uploads_paused=true throughout the
relevant interval and through the end of the later log. The second attempt did not increase the count again.
This proves a durable acceptance and a persistent pause, rather than proving a missing job or a Wi-Fi failure.
The older show report has the same paused/pre-transfer condition. Private log paths and media IDs stay outside Git.

Concrete model/UI defects: _copy returned None before any transfer progress; Library status ignored drive_next;
Queue access depended only on preparation jobs; Queue drew only the first three Drive entries without paging.
Refresh rescanned Drive media while these accepted transfers were omitted, yielding 0 Working / 0 Up next.

Repair: publish the first pre-transfer job as queued/indeterminate or explicitly paused, include remaining
transfers in Library status with stable identities and their owning actions, and make Queue reachable for Drive
work. Page all Drive entries using the existing page controls; never send transfer IDs to preparation reorder
handlers. Library/Queue reread durable transfer jobs and pause controls locally, retaining the service's freshness
for other jobs. Resume/cancel go to transfer_control. A new download while paused offers explicit resume-upload or
keep-queued choices and a truthful notification. Quiet automatic jobs preserve the pause. Safe queue-save events
record kind/status/pause/count without media names or identifiers.

Verification failures retained: rebuilding every model from raw state initially discarded the published native
heartbeat and immediate reorder previews (three status tests and one Queue test failed); changed to refreshing
only durable Drive transfers while preserving the published non-transfer model, and all affected tests pass.
The first paused-notification regression exposed an incomplete old fake Kodi lacking Window; completed the fake
so it now exercises the success notification instead of silently catching an AttributeError after queue save.
The desktop rig dependency install first ran out of disk; removed reproducible old downloaded IPA duplicates and
one public-media archive, retained build 223 and all receipts, repaired dependencies and resumed the isolated rig.
Final desktop evidence/check counts follow; this does not prove actual phone transfer throughput or receiver use.

## ISSUE-154 — Browse for subtitle blocks the interface during streamed movie playback (2026-11-11 UTC)

Owner screenshot and build-223 log: FileBrowser.xml loads at 15:47:16 device time; subsequent touch events reach the
iOS view but produce no handled Kodi clicks, while background diagnostics continue through 15:47:39. This narrows
the failure to opening/browsing the subtitle file dialog. It is not evidence of an online subtitle-service failure:
owner subsequently confirms Download subtitle works and captions appear on the phone. The later attempted taps do
not establish a separately handled Download action after Browse blocked the UI.

Kodi 21.3 BrowseForSubtitle starts the file browser at the playing item's dynamic path and its browser performs a
synchronous directory listing. A streamed movie URL is therefore a candidate blocking directory. The log contains
no completed directory error or thread stack proving the precise blocked operation. Investigate/reproduce with a
controlled slow HTTP folder in the desktop rig before attributing the exact root cause or changing native code.
Current source repair does not claim to fix Browse. AirPlay captions and Media Assistant's reported five-second
stall are separate follow-ups to ISSUE-147/149; latest received logs contain no corresponding AirPlay session.
Requested a fresh post-test log and whether captions were enabled before or after TV handoff. Native pins remain
r28/r44; owner holds the IPA.

ISSUE-153 final source handoff: desktop UI exposed queued transfers duplicated in Waiting and Drive sections;
exclude transfer rows from preparation holds. QPREV/QNEXT existed in controllers but were never rendered; add the
actual controls with disabled boundary states. A conditional link also unnecessarily shortened a header; use the
full-width header when the link is elsewhere. Relevant controller/generated XML regressions pass. Final real UI
paging/action recheck remains pending at the owner's handoff request.

ISSUE-154 follow-up: reproduced in real desktop Kodi with a synthetic HTTP movie and a parent directory delayed
25 seconds. The subtitle settings UI stays on screen and cannot process Close during that directory request.
Source guard clears an HTTP(S) initial browser path; local/SMB paths retain behavior. Complete patch applies to
pinned upstream, Linux engine rebuild passes, and the same browser opens without another parent request afterward.
Normalized added patch context whitespace and rechecked the complete patch. No iOS binary rebuilt/pinned and no
IPA published; device acceptance remains pending. Native r28 is still the old delivered engine.

## ISSUE-155 — Downloaded show folder opens an empty page (Phony) (2026-11-11 UTC)

Owner's show is present in source-search logs. Downloaded TV discovery includes Drive folders without requiring
completed episode files; preparation/status discovery indexes video files and jobs. A folder poster therefore
cannot prove a completed episode. Paused queue omission is repaired under ISSUE-153. The distinct empty show page
still needs a truthful empty state and action, or completed-membership filtering without foreground network cost.
An attempted empty-page CTA populated properties in the desktop rig but did not render its header correctly;
owner requested committing completed work and leaving the rest out. Those UI/backend/test changes were removed
and saved as a local patch outside Git. No completed fix claimed for this page. See archive/REVIEW-HANDOFF-PR16.md.

Rig failure history: stock Home widgets produced unauthenticated Trakt prompts, isolated by moving to Settings.
A real engine occupied the fixture's initial port; move controlled provider replies to another port through a
transport adapter. Add the actual Kodi Six dependency to the direct picker fixture. Missing Umbrella metadata in
the desktop add-on subset required intercepting its account adapter before constructing the absent add-on. The
phone's bundled bootstrap path also required a rig-only resource alias. These were fixture/environment issues,
not product account failures. The final container stopped with exit 255/OOM=false; further diagnosis and smoke
tests were stopped at the owner's explicit handoff request. Completed evidence remains on disk.
## ISSUE-156 — Subtitles and Audio menus with Download and apply (2026-11-11)

Status: IN SOURCE, LOCAL ONLY (not pushed, not built; owner: "code it but dont push it").
- Owner: the CC and waveform buttons opened Kodi's settings dialog ("those look meh"); wanted working download /
  find subtitles, "a button that will find, download and apply the subtitles". Mockup approved: PR #17 round 2.
- Done: `tracks.py` (page `tracks`) + `1080i/IOSTrackMenu.xml` (`pages.track_menu`) replace
  `osdsubtitlesettings` / `osdaudiosettings`. Tracks from Player.GetProperties, one tap switches and closes with a
  notice; Timing (subtitle / audio delay), Volume boost (volume amplification); More: Choose another, Add from a
  file, Use for all videos (`locale.subtitlelanguage`). Download and apply: no subtitle add-on is installed on the
  phone, so `track_menu.py` searches Podnapisi (free, no account) by title, year and episode in Kodi's subtitle
  download language, ranks by the file's release name, downloads the zip and `setSubtitles()`.
- Verified (desktop Kodi rig, landscape 1311x603, a generated test video with 2 audio and 2 subtitle tracks): both
  menus render like the mockup with the real tracks. Not verified: tapping in the rig (stopped by the owner), the
  Podnapisi answer (this sandbox cannot reach podnapisi.net; API shape from subliminal's provider), the phone.
- Known gaps: Volume boost shows no value (Kodi has no info label for it); the More page is Kodi's select list, not
  the drawn sub-page; a downloaded subtitle is not remembered for the next play yet.
- Regression: scripts/test_track_menu.py (9).

## ISSUE-157 — Settings rig audit: blank app settings, labels under switches, cut footers (2026-11-11)

Status: FIXED IN SOURCE, LOCAL ONLY (not pushed, not built). Desktop Kodi rig (portrait 603x1167), every Settings route.
- Routing: all 23 Settings routes open the right window with no errors (Settings, Interface, Player, Media, Services,
  System, PVR, Games, Skin Settings, Profiles, System info, Event log, File manager, Add-ons, Add-on updates,
  Favourites, Accounts, Search, Tabs & Rows, Library status, Customisation and its four pages, Library). The
  navigation menu only runs on iOS (System.Platform.IOS); customise_counts has no window by design.
- Fixed: the app's own add-on settings (Activity, Updates, Library…) showed no labels at all: settings.xml used
  plain-text labels, which Kodi 21 shows blank. 27 labels now numbered (32001+) with
  resources/language/resource.language.en_gb/strings.po (check_project allows .po).
- Fixed: toggle rows let long labels run under the switch (Media "Ignore different video versions on scan",
  Services "Announce services to other systems", add-on settings): the label now ends before the switch.
- Fixed: the add-on settings title scrolled sideways (caught mid-word); it now truncates.
- Fixed: footers had fixed heights, so longer ones lost their last line (Library › Library status); they grow
  with their text.
- Not fixed (belongs to the Settings inside-pages redesign, PR #18): Skin Settings, Profiles, Favourites and the
  Settings search keyboard are still Fuse's landscape windows letterboxed in portrait; Kodi's settings pages keep
  category chips, "- " sub-setting dashes and one help paragraph at the bottom; Add-on updates with nothing to
  update shows only "..". Check for updates in the rig says the private repository needs a token (rig only).

## ISSUE-158 — Downloads stopped for days: uploads stayed paused (build 223, 2026-11-11)

Status: FIXED IN SOURCE (build 224); device test pending.
- Owner: "I need downloading to work asap, its currently completely broken". Build-223 log 27f59dcd: uploads_paused
  true in all 122 status snapshots over two hours; debrid queue 1 copying + 3 new, none moved. AllDebrid itself
  answered (one transient URLError retried).
- Cause: Play on TV's "Pause and retry" (cast.py) set the owner's own pause on uploads and conversion "until resumed
  in Library status"; nothing lifted it, and Library status only said "Uploads paused · resume to download" in grey.
- Fix: that pause is now marked as AirPlay's (transfer_control why='airplay') and is lifted two minutes after
  AirPlay stops (release_airplay, from the service's AllDebrid loop); the first start of build 224 lifts any pause
  carried over, logged with a notice (reset_once); a paused upload with downloads waiting raises a "Downloads are
  paused" card with Resume at the top of Library status (work_state 'uploads_paused', page resume_uploads). Owner
  pauses still last until Resume.
- Desktop Kodi rig: the card renders; Resume removes the pause and reopens Library status. Also found: the rig's
  scenario wrote a new 'added' time every second and debrid_drive.save merges by it (468 duplicate jobs); scenario
  fixed, not an app defect.
- Regression: scripts/test_pause_release.py (6).

## ISSUE-159 — Kodi r29: Browse for subtitle guard built and pinned for build 224 (2026-11-11)

Status: BUILT, VERIFIED AND PINNED; device test pending.
- r29 = r28 plus the ISSUE-154 guard (no file browser started at an HTTP(S) movie URL). Run 42942056360 (macos-15,
  cached depends, about 20 min). Release kodi-ios-portrait-r29: zip sha256 9e1d40b9…, executable sha256 070b0baf…
  (both re-checked after download; arm64 Mach-O). Pinned in migration/ios-portrait/source-lock.json with r28 as the
  previous executable; test_glassbar's pin assertions moved to r29/r28 (the old-pin trap that failed build 222).

## ISSUE-160 — Settings redesign coded locally from the approved boards (2026-11-11)

Status: CODED AND RIG-CHECKED ON THE DESKTOP RIG; NOT PUSHED, NOT BUILT; device untested.
- Section pages (Interface, Player, Media, Services, System, PVR, Games) with category rows, big-title category
  pages without chips (Back returns to the section), Skin Settings landing + per-section lists with the Settings
  Level row, Download/Stream and quality pickers (tiles, second line), Profiles, Favourites, Search Settings
  (own edit field) and Add-on Updates pages. Wording: "Download" / "Stream" replace Elementum / Umbrella.
- Merge traps found: helper patches conflicted on PAGES, the portrait fingerprint, settings_page.files() and
  test routes; a bad merge duplicated the ROOT rows (caught by test_settings_page: duplicate control ids).
  Add-on Updates said "Everything Is Up to Date" even when Kodi's list could not be read; heading is now a property.
- Not done / unverified: add-on settings sheet tabs (board 08); "- " sub-setting prefix (Kodi core string); More
  menu links still use old native windows; Search keyboard (Action(Select) opens Kodi's own keyboard on desktop,
  iPhone behaviour unverified); [B] bold in search results; Favourites with real items (empty state only seen).
- Regression: test_settings_sections, test_skin_settings, test_pickers_redesign, test_profiles_favourites,
  test_search_updates, test_settings_search.

## ISSUE-161 — Umbrella AirPlay still cancelled at 60 s in build 224 (2026-11-11)

Status: ROOT CAUSE FIXED IN SOURCE (local); needs AirPlay framework r45 rebuild + pin; device untested.
- Owner log (build 224, Dragon Ball Super Beerus S01E01, debrid.it MKV, H.264 High 10 → converts): attempt 1 opened
  in 6 s, inspection took 21 s, the TV endpoint was ready at 27 s, then the sheet was closed at 31 s (aborted).
  Attempt 2 needed 3 open attempts (10 s) and 50 s of inspection; cast.py cancelled at exactly 60 s
  ("controller_budget_s":60, "start result -1: AirPlay canceled") before the first segment reached the TV.
- Root cause: ISSUE-149 gave the native side one 100 s startup deadline and exported kodi_airplay_startup_budget so
  Python waits 105 s. The function is defined in build-airplay.sh but missing from the -exported_symbols_list, so
  r44 hides it; airplay.startup_budget() hits AttributeError and keeps the legacy 60 s. kodi_airplay_health was hidden
  the same way (native health diagnostics never reached the log).
- Fix: both symbols added to the exports list. Regression: scripts/test_airplay_exports.py (every default-visibility
  native function and every lib.kodi_airplay_* call must be exported); fails on the old list, passes now.
- Secondary, not fixed: the source is slow per request (~2.6–3 s per 2 MiB range, about 0.7 MB/s) and Kodi's own
  paused player keeps reading the same debrid URL (CFileCache) during AirPlay startup. Even with 105 s, a 50 s
  inspection plus conversion of the first segment is tight. Next step if r45 still times out: stop Kodi's read-ahead
  (or stop playback) before inspection, and log inspection bytes/requests.

## ISSUE-162 — Owner: no Arctic Fuse keyboard on the phone; native keyboard everywhere (2026-11-11)

Status: CODED LOCALLY; Kodi patch needs the r30 executable build; device untested.
- Kodi 21.3 on iOS picks the skin's keyboard (DialogKeyboard) whenever CDarwinEmbedKeyboard::hasExternalKeyboard()
  says a hardware keyboard exists (GCKeyboard.coalescedKeyboard), otherwise the native one (DialogKeyboardTouch).
  Patch (kodi-21.3-portrait.patch, GUIKeyboardFactory.cpp): iPhone always uses the native keyboard; a paired keyboard
  types into the same native field. Applies cleanly to Kodi 21.3 (git apply --check). patch_sha256 in source-lock
  changes when r30 is built and pinned.
- Settings search: the board-11 rewrite had dropped the native search field and used a Kodi edit control plus
  Action(Select) (rig: Kodi's keyboard over the results). Restored: with the glassbar the iPhone's own search field
  sits where the board's field is (y 340), results update as you type, keyboard raised on open; the edit control is
  only the fallback without the glassbar.
- Season prompt in download.py used Kodi's number pad (Dialog.numeric); now Dialog.input (native keyboard), digits
  checked. Kodi's own PIN/time pads (CGUIDialogNumeric) are not changed.

## ISSUE-163 — AirPlay takes 60-90 s to start on debrid streams (build 224, 2026-11-11)

Status: FIXED IN SOURCE; needs AirPlay r45; host-measured, device untested.
- Build-224 log: before the first picture the native side read ~27 MB of the episode at ~0.7 MB/s (2 MiB requests,
  2.6-3 s each, two in flight) while Kodi's paused player kept downloading the same link.
- Cause 1: FFmpeg's Matroska demuxer reads every attachment (anime releases carry 10-30 MB of fonts) while opening;
  AirPlay never uses them (burn-in renders with its own fonts). Patch ffmpeg-mkv-skip-attachments.patch skips the
  data (EBML_NONE seeks past it). Host check, FFmpeg 8.1.1: MKV with a 20 MB attachment, open+probe read 20,459,324
  bytes before, 196,608 after; plain MKV unchanged (131,072).
- Cause 2: the TV's source cache fetched 2 MiB blocks two at a time. Now 4 MiB blocks, four in flight, 24 kept
  (96 MiB). Test SlowLink (0.5 s per request, 24 MB in order): 2.0 s, four in flight; old profile two in flight.
- Not changed: stopping Kodi's paused player during startup. It would break "AirPlay stop returns to the same spot"
  (back_to_kodi needs the open video) and a cancelled start would wait ~25 s for Kodi to reopen this file.
- Regression: test_airplay_exports (SkipAttachments), test_remote_media (SlowLink), test_conversion_speed.

## ISSUE-164 — Uploads to Drive at ~0.3 MB/s (owner, build 224, 2026-11-11)

Status: CHANGED IN SOURCE; device untested.
- Owner's Speedtest (5G) 3.94 Mbps up = ~0.49 MB/s. Build-224 log (Wi-Fi, while an episode streamed): 1 MiB pieces at
  0.14-0.33 MB/s, each waiting for Drive's 308 before the next. Mbps vs MB/s explained to the owner.
- Season jobs upload two episodes at once (debrid_drive LANES=2): each lane has its own resumable session copy written
  back under one lock; the season folder is created under the lock; `current` shows one upload whose rate is both
  lanes (parallel=2); the other lane is `current_also`. A failed lane keeps the other's finished episodes and its own
  session; the job retries as before. Movies (one file) are unchanged.
- Piece policy (StreamChunks): aim at ~10 s per piece (was 3 s), cut only past 15 s, grow under 6 s. At 0.3 MB/s a piece
  is ~2.75 MiB instead of 1 MiB.
- Not changed: two different jobs still go one after another (one `current` per job on the pages).
- Regression: test_debrid_drive (TwoLanes: two in flight, both speeds shown, one lane failing keeps the session; chunk
  policy), test_transfer_efficiency (slow line now 0.1 MB/s).

## ISSUE-165 — Build 226: Umbrella AirPlay still never reaches the TV; show downloads use the old menus (2026-11-11)

Status: FIXED IN SOURCE; needs AirPlay r46; host-measured, device untested.
- Owner log 9e2568a7 (build 226, Dragon Ball Super episode at 9 min, debrid MKV): attempt 1 inspected in 36 s, then
  "no usable Wi-Fi en0 IPv4" and blamed Wi-Fi; the retry 20 s later had 192.168.1.24. Attempt 2: video segment 91
  converted in 7.2 s, but the independent audio reader's seek took 100,004 ms with 0 packets; the 100 s deadline
  expired. The source cache meanwhile read 757 MB at ~8 MB/s (four parallel reads worked).
- Root cause: Matroska cues index only the video track. The audio-only rendition (gm_stream produce_sel) seeked by
  the audio stream, so FFmpeg walked every cluster from the start to 9 min. Present since independent audio readers
  (it was the "audio -5" seen in builds 221 and 224). Fix: an audio-only rendition seeks by the video index (backward),
  then the existing time window drops audio before the segment. Host check, 10-min MKV (video-only cues): audio segment
  80 read 42.2 MB before, 0.6 MB after; audio output byte-identical for segments 0, 1, 37, 80, 99.
- Wi-Fi: the address check now looks for en0 IPv4 for up to 5 s before failing.
- Show downloads: the season menu and the season quality list were still the old text lists. Now board 3: heading
  "<show> · Season N", choices with a second line, and each quality with its coverage ("All 8 episodes" in green, or
  "6 of 8 · episodes 1–6 now; 7–8 wait for 4K Ultra HD" in orange). Still not built: the All Links page with badges
  (board 4).
- CI host suite first failed (23 checks: every h264_ac3.ts audio segment, "seek input"): MPEG-TS seeks by reading the
  seek stream's timestamps, which this reader discards. Fix limited to Matroska; MKV result unchanged.
- Regression: test_season_sources (Rows); host measurement recorded here; CI host suite covers audio renditions.

## ISSUE-166 — Build 229 owner test: slow AirPlay connect, wrong card text, resume card, show page, ugly pickers (2026-11-11)

Status: FIXED IN SOURCE (rig-checked where possible); AirPlay part needs r47; device untested.
- AirPlay (log 5331b718): the phone primed the resume segment (118, 11:53) in 15 s, but Apple's player then loaded
  segments 0-6 from the start (each converted, up to 45 s) and seeked to 11:53 only once ready, a minute later; then
  converted 117-119 again. Media playlists now carry #EXT-X-START:TIME-OFFSET=<resume>,PRECISE=YES so the receiver
  fetches the resume segment first. Host test: primed at 9.1 s, both playlists carry the tag.
- Card said "Opening the movie" for an episode and its poster tile was grey (never set): now "episode" wording, the
  show's poster, and "Show · S1 E1" as the subtitle.
- Resume prompt showed the spotlight's card (owner: "asks me to resume the show at the top"): the 11:53 offer was
  Dragon Ball's own; Kodi's resume prompt is the context-menu window and its card used the focused spotlight item.
  The card is hidden when the second row is Kodi string 12021 (Play from beginning). Rig: centred menu, no card.
- Show page: Play/Download text ran under their glyphs (fixed glyph x). Inline capsule (glyph + auto-width label in a
  centred grouplist); labels "Play/Download Season N". Season chips scrolled away: a pinned row (same folder) appears
  once the page scrolls (Container(9900).HasPrevious); tap selects that season (SetFocus absolute + Control.Move -1).
  Chips read "Season N" (were "S1 • Kazeka..."). Episode titles/plots now wrap (Kodi draws list labels on one line;
  textboxes wrap and show whole lines); show plot shows 3 whole lines (was 4, the last cut). Rig screenshots checked.
- Pickers (owner: "still ugly"): the approved round-3 boards were built as Kodi's select box with second lines. Now one
  bottom sheet (choice_sheet.py, IOSChoiceSheet.xml): art card with kind badge and title, rows with tiles, detail
  lines, BEST / ALL n / k OF n tags, coverage bars, blue Show All row, footer, separate Cancel capsule. Used by How
  would you like to watch (watch add-on), Pick a quality (deck picker), the season menu and season qualities.
  Rig: real TMDb Helper play flow opens it; Back, Cancel tap and a row tap answer correctly. (A rig-only Trakt sign-in
  prompt opened under it once and froze input; not reproducible after dismissing it.)
- Regression: test_choice_sheet (new), test_airplay_flow, test_show_scrolling, test_source_match, test_deck_picker,
  test_season_sources, host test_remux EXT-X-START check.

## ISSUE-167 — Uploads to Drive at ~0.3 MB/s on a 115 Mbps line (owner, build 229, 2026-11-11)

Status: CHANGED IN SOURCE; needs AirPlay r47; device untested (the cause is inferred, not proven).
- Owner: Speedtest 512 down / 115 up Mbps on Wi-Fi. Log 5331b718, 06:48-06:57 with nothing playing ("full speed", no
  slowdown): Drive copy read the source at 110-360 MB/s, but each upload PUT ran 0.12-0.23 MB/s per lane; two lanes
  together ~0.35 MB/s, the same total as one lane earlier, and the same as on 5G. A shared limit inside the app, not
  the line or Google. No cap applies when nothing plays (slowdown.CAP is only for video/AirPlay).
- Likely cause: Python's TLS sends a body 16 KB at a time and every step waits for the interpreter shared by all the
  add-ons' threads. Change: upload pieces go through kodi_http_send (KodiAirPlay, NSURLSession: connection reuse,
  HTTP/2) while the Python thread waits outside the interpreter; everything else keeps urllib. The log says which path
  is used ("uploads use system networking") and each piece says "system networking".
- Regression: test_native_http (status/headers/body/error mapping; only PUT pieces >= 256 KB go native; wiring),
  test_airplay_exports (export list includes kodi_http_send; the build fails without it).

## ISSUE-168 — Build 232: uploads and AllDebrid copies never start (owner log eabc204b, 2026-11-11)

Status: FIXED IN SOURCE (#19); device untested.
- Log eabc204b 09:57:06: `Thread-16 (drive_uploads)` raised `UnboundLocalError: cannot access local variable 'airplay'`
  at `playback_lib=airplay.cached_load(...)`. The owner's download (Maze Runner, 09:58:05) was queued and never copied.
- Root cause: ISSUE-167's change added `import airplay,native_http` inside `drive_uploads`. Python makes a name local to
  the whole function when it is imported anywhere in it, so the earlier module-level use of `airplay` (line 277) failed.
  The thread also runs phone uploads and the AllDebrid → Drive loop, so all transfers stopped.
- Fix: import only `native_http` there; `airplay` is the module imported at the top of service.py.
- Regression: scripts/test_service_scoping.py fails on the old code ("drive_uploads: airplay used at line 277, imported at
  295") and passes on the fix. Host tests do not start the service's threads, which is why CI missed it.

## ISSUE-169 — A season download from a complete-series pack queued the whole series (owner log 10b3eee1, build 252)

Status: FIXED IN SOURCE (#19); device untested.
- Owner: "My queue is over 500 as I tried to download season 1-3 of Naruto Shippuden and somehow it's downloading
  everything." Log 13:50-13:56: the season searches kept file results from inside complete-series packs ("Naruto
  Shippuden (001-500) [Complete Series + Movies] … Season 01 (001-032)/Naruto Shippuden Episode 001 Homecoming.mkv").
  Drive then received episode 001 onwards and the films (preparation lines 14:57-15:39).
- Root cause: alldebrid.pick for a season kept only SxxEyy-named files and, when none matched (absolute numbering),
  fell back to every video in the torrent, once per season job.
- Fix: a season takes SxxEyy names of that season, else files under a "Season NN" / "S01" folder; a pack numbered for
  other seasons gives nothing; more than 60 unknowable files is refused with "This version holds N videos (a whole
  series), not one season. Pick a season pack." Owner request: "Cancel all downloads to Drive" in the upload card's
  long-press menu (Notifications) and "Cancel All" in the Library status sheet of a copy, with a confirmation.
- Regression: test_debrid_drive SeriesPack (Naruto layout: season 2 takes its 21 files, films never), CancelAll.

## ISSUE-170 — Continue Watching cards from Library playback had the file's name and no picture (owner, build 252)

Status: FIXED IN SOURCE (#19); device untested.
- Owner screenshot: "the maze runner" and "phony" (S1, E1) with blank cards. Both were started from Library.
- Root cause: ios_library.play_downloaded recorded Continue Watching with the row's label (the release name) and no
  art or TMDb id (record_downloaded_movie took params only; episodes got art={}). The card is drawn from that record.
- Fix: play_downloaded records the Library's saved TMDb name, id and art (playback_details); drivelibrary keeps TMDb's
  own name ('name') in its art cache; an all-lower-case file name is capitalised until then. Existing cards heal when
  drawn (ios_continue.heal: missing art or lower-case name -> saved TMDb name and art, no network).
- Regression: test_library_pages (heal, nice_title, Phony name).


## ISSUE-171 — Drive streaming retries rejected credentials without refreshing (PR #19 review, 2026-11-12)

Status: FIXED IN SOURCE; host tested, device acceptance pending.
- Root cause: drive_proxy asked token(force) after HTTP 401, but service.py discarded force and token_source only
  refreshed near expiry. A rejected, unexpired token was therefore sent twice, with no refresh.
- Fix: wire the real Drive token provider into the proxy; accept the rejected token as a refresh hint. Serialize
  refreshes and reuse a token another reader already renewed. Refused-refresh and busy-server backoff still apply.
- Verification: test_drive_proxy (6 cases, actual token_source through local HTTP) and test_drive_signin (7 cases,
  concurrent rejection, existing expiry, busy/refused recovery). Synthetic accounts only; no live provider claim.


## ISSUE-172 — Drive size checks can read an entire movie (PR #19 review, 2026-11-12)

Status: FIXED IN SOURCE; host tested, device acceptance pending.
- Root cause: HEAD used an unbounded read of the one-byte Range response, including HTTP 200 when Range was
  ignored. A large movie could therefore be downloaded into Python memory just to learn its size.
- Fix: validate the partial Content-Range and read at most one byte; use Content-Length without any body read
  for HTTP 200. Close/discard unread responses instead of reusing their connection. Metadata transport failures
  now produce HTTP 502 instead of silently terminating the local request.
- Verification: test_drive_proxy 10 cases pass, including a synthetic 20 GB size, ignored Range, malformed or
  missing size, and upstream failure. The metadata fixture fails any unbounded read; no media is allocated.


## ISSUE-173 — Season quality discovery waits for every slow episode; Cancel waits for HTTP (2026-11-12)

Status: FIXED IN SOURCE; host tested, live provider/iPhone acceptance pending.
- Cause: sequential 120-second episode searches had no whole-scan budget and only checked Cancel between calls.
- Fix: source discovery has a 60-second total budget and 25-second individual waits. Offer only qualities actually
  observed within that budget; unseen episodes join the existing exact-quality retry plan after selection.
  The shared automatic-picker lane remains serial: parallel requests would overwrite its window properties.
- Active HTTP header/body waits now run through an interruptible transport. Cancel closes/shuts down the socket,
  and redirect/queue actions remain on the caller after the cancellation check. Engine startup waits also honor
  Cancel. Failed/canceled requests retain the existing late-response tombstones; canceled queue work removes
  unprocessed planned retries. No new UI layout or visible wording.
- Verification: 29 season/source tests, 14 speed tests, 30 episode-watch tests, 13 cloud-route tests and 6 auto-season
  tests pass. Real local HTTP fixtures deliberately stall headers/body (including Connection: close): cancellation
  and timeout return under 1.5 s and never follow a late download redirect. A synthetic clock verifies the total
  scan budget and strict-quality retries for unscanned episodes.
- Test repair history: the first test insertion put four existing methods under the wrong fixture; moved them
  back. Closing a previously leaked HTTP response exposed an old fake with no close(); completed the fixture.
  All affected suites pass afterward. No real account/media was used.


## ISSUE-174 — Copy-safe HEVC still converts live on Roku AirPlay (PR #19 review, 2026-11-12)

Status: SOURCE REPAIR + COMPILED HOST CHECKS PASS; new native AirPlay build and device acceptance pending.
- Cause: generic preparation's copy_video says whether the original picture can be carried, not whether every
  receiver route accepts it. A third-party AirPlay receiver can still select the H.264 compatibility rendition
  of an otherwise ready HEVC movie. Re-running generic preparation cannot fix that receiver-specific mismatch.
- Owner chose to keep 4K via Media Assistant instead of preparing a separate H.264 copy. When an inspected,
  supported HEVC source is being converted for a connected Roku, the controller verifies that exact receiver's
  4K capability and installed Media Assistant, then switches its route. It never guesses from a discovered TV.
  Peer + User-Agent are correlated in a new native log record; separate old log records cannot activate it.
- The new kodi_airplay_serve_copy API explicitly forbids picture conversion. Unsupported profiles, oversized
  pictures and Dolby Vision-only inputs fail closed; a Media Assistant failure restores the phone instead of
  trying H.264 or looping back to AirPlay. The existing direct Media Assistant and Apple TV paths retain their
  behavior. No original is replaced or uploaded. TV serving now receives Kodi's current position and primes
  that position; the existing EXT-X-START behavior requires the new framework too.
- Host checks: 68 TV/network controller cases, 9 TV/start cases, 29 remux Python cases, 3 export cases, 10 flow
  cases, 3 preparation-gate cases pass. Compiled native recommendations suite: 41 checks, 0 failures, including
  4K HEVC copy under an MFi receiver and rejection of unsupported video without conversion. Shell syntax, project
  and UI-guidance checks pass. Completed an older fake response's close() method exposed by response cleanup.
- Native iOS/Objective-C compilation and actual TV acceptance are not established by host checks. Current pins
  remain Kodi r30 / AirPlay r46. The automatic fallback requires the new exported copy-only API and correlated
  receiver record, so an old framework cannot misinterpret the mode as a request to convert.
- UI policy/project skill and relevant HIG writing/feedback/loading/media guidance read. Reuse existing Play on TV
  flow/error card; no layout, style or control added. New error sentence is plain; device visual review pending.


## ISSUE-175 — Remaining speed/reliability roadmap coverage (2026-11-12)

Owner requests every speed and reliability item in PR #19. The screenshot's 34 speed rows precede 1G.7/1G.8;
the current scope is 36 speed + 6 reliability/measurement rows. An implemented source repair is distinct from
its measured phone target; unknown causes and unmeasured hardware/receiver behavior cannot be marked proved.
- 1E.7: reviewed and imported 5acee50's idle polling changes. Visible/active work retains fast polling; idle
  loops back off. 6 fake-clock polling, 36 activity and 7 native UI tests pass. Existing packaging suite initially
  lacked Python 3.11 on PATH; use the retained Python 3.11 runtime for bytecode tests, rather than alter the app.
- Integration history: the donor branch's appended progress notes conflicted with the PR's newer notes. Both
  histories retained; source changes were clean. No native/IPA workflow or main merge authorized here.

- 1E.2: imported/reviewed a334592's staging-only removal of unused binary add-ons. Required imports and mandatory
  system-manifest entries are checked before deletion, with media/input/archive support retained. Packaging suite
  passes 13 cases under the matching Python 3.11 bytecode runtime. The donor test context referenced its separate
  Drive-service change; excluded that unrelated fixture until its own repair. No base installation is modified.

- 1E.3 (Drive portion): imported/reviewed 5804295, then corrected its blanket service filter to preserve configured
  exports and source/favourite integrations. Unused workers stop; the stream proxy remains. Unknown configuration
  fails conservatively by keeping its worker. Fourteen packaging tests pass, including saved exports/sources.
  Umbrella/account update services and the skin's required monitor are not blindly disabled.

- 1F.4: imported/reviewed 99ab30a's bounded three-lane season copying, per-file resumable sessions and truthful
  aggregate rates. Movies stay single-lane; two remaining episodes use two lanes. Tests: 33 debrid, 9 transfer
  efficiency and 29 season/source cases pass. More lanes are capacity, not proof of 1.5x speed on the phone.

- 3.3: found two remaining expiry gaps: the foreground bridge allowed only one renewal per movie, and queued
  copies waited for a full job retry when a resumed source URL expired. Renewals now coalesce with a 60-second
  cooldown instead of a lifetime limit; copy source reopen renews the selected file at the same offset and checks
  its name/size before accepting bytes. Original source selection and resumable upload sessions are preserved.
  New host cases cover a second expiry an hour later and a queued copy recovering without a job delay. This
  is a concrete recovery repair, not attribution of the owner's earlier hour-long stop.

- 1F.2 / 3.2: native HTTP now owns its upload bytes, bounds response buffering before/while data arrives, and
  enforces an absolute deadline with task cancellation (the old semaphore waited forever). A new capability
  gates bounded NSURLSession range reads for preparation and foreground media. Redirects cannot forward private
  credentials to another origin; ranges and renewed Drive credentials are checked. Old frameworks use Python.
  Seven native-adapter, 59 preparation, 14 renewal, 29 remux and 3 export cases pass locally. Foundation itself
  is unavailable on Linux: three real compiled transport/fault cases are added to the macOS candidate workflow.
- Validation history: the service excerpt fixture needed its new native_reader dependency; completed it. A
  stale exact-source assertion was updated to the actual constructor. The existing 24 MiB slow-link benchmark
  exceeds its 3-second wall budget on this execution host (new source 6.68 s; unmodified e6041ae baseline 9.47 s).
  Its byte-integrity/concurrency assertions pass; no performance acceptance or app regression attribution is
  inferred. The threshold was not weakened. Real provider speed and Wi-Fi/cellular handoff remain device checks.

- 1F.3: a capability-gated native range-to-PUT piece keeps media bytes out of Python. Native code checks exact
  source offsets/total, bounds memory, follows safe redirects without forwarding credentials to another origin,
  and applies one overall deadline. Python retains per-file sessions, confirmed offsets, pause/cancel, source
  renewal and receipt checks. An uncertain PUT is queried before retrying; no progress is invented.
  Nine adapter cases and 35 debrid cases pass, including a committed piece whose receipt is lost and a Python
  reader that fails if any video bytes reach it. Five real Foundation fault/copy cases are queued for macOS.
- Native candidate 43138216141 at 1de2395: framework compilation and the first three actual Foundation transport
  tests passed. This validates the bounded transport, not the later copy API or iPhone/TV performance. Linux
  native host job was still running at this checkpoint. No native release/pin or IPA was made.

## ISSUE-176 — Repeated Drive MP4 fragment-index reads (1A.3, 2026-11-12)

The lean proxy previously forwarded every mfro/mfra range to Drive, including unchanged prepared files on
repeat opens. Add a private persistent index cache, bound to fresh Drive ID/checksum/size/version/modifiedTime.
Capture only a complete validated mfra from the player's existing bounded EOF read; no extra movie prefetch.
Recheck identity before saving. HEAD/front opens validate live identity (immediate HEAD-to-front shares it);
within a playback, identity expires after five minutes. A changed version/checksum discards the saved index.
Index bytes are bounded to 2 MiB each, 8 MiB total, 64 entries; cache writes are atomic and optional. Network
waits do not hold the shared cache lock. Metadata gets one three-second transport attempt, then a 30-second
failure cooldown; streaming keeps its existing authenticated path. Metadata checks still require connectivity.

Validation: 22 new tests cover exact HTTP 206 ranges, restart reuse without remote index reads, same-size content
changes, version changes, mid-read changes, malformed/oversized/short/wrong ranges, bounded contexts/eviction,
disk failure, metadata timeout and fail-open streaming. Existing proxy 10, library 22 and service-scoping one
also pass. The first malformed-index fixture changed a valid track ID rather than the version byte; corrected
the fixture offset and retained the negative regression. Project checks pass. Logs contain only safe byte counts.
Actual iPhone opening-time improvement is unmeasured. No IPA or native binary/pin change.

## ISSUE-177 — AI Upscale (DEC-039/DEC-040): bugs found while building the measurement build (2026-11-12)

Found by the new host tests before any phone build; each is fixed, retested and kept as a regression test.

1. **The converter refused an upscaled copy before it started** ("video conversion: no H.264 encoder in this
   build"). Root cause: `kr_video_open` checks for the H.264 encoder up front (the live AirPlay bridge needs it); an
   upscaled copy only needs HEVC, which is checked when its encoder opens. On the phone both exist, so this would only
   have hidden on builds without H.264, but it blocked every host test of the path. Fix: skip the H.264 check while an
   upscale is set for the conversion. Retest: `remux/tests/upscale_host.py` 23/23 (Lanczos engine on the host:
   1280×720 HEVC, both audio and both subtitle tracks kept, tag read back, HDR and same-size refused, the setting used
   once, cancel mid-copy then a fresh copy). Protection: that test runs in airplay-remux CI.
2. **"All videos (my default)" copied the show's title and date into the default** (picture.apply). Root cause:
   `_clean` kept every key of the entry it was given, and the resolved show entry carries title/updated. Fix: `_clean`
   returns only upscale and saturation. Retest/protection: `scripts/test_picture.py` (13 tests; in import-review).
3. **The measurement results file was never written on a fresh profile** and the error was swallowed. Root cause:
   the add-on data folder may not exist yet; `open()` failed inside a bare `except: pass`. Fix: create the folder and
   log the reason if saving still fails. Retest/protection: `scripts/test_upscale_measure.py` (10 tests; in
   import-review).

4. **The measurement kept the Drive read-ahead for its video after the run.** Root cause: `upscale_measure` called
   `DriveStream.url()` (which registers the file) but never `forget()`, unlike the queue. Fix: forget in a `finally`.
   Retest/protection: `test_upscale_measure` `test_drive_read_ahead_is_let_go`.

Regression check: the existing remux host suite (run_host_tests.sh, KR_HDR_TESTS=1) passes with the r48 changes:
3341 checks, 0 failed. AirPlay r48 built with Xcode 26.3 / iPhoneOS 26.2 SDK (airplay-ios run 43263786191).

Not yet checked (needs the owner's iPhone, measurement build): the AI engine itself (model download, speed, heat,
battery, output size), Xcode 26 building the framework in CI.

## ISSUE-178 — Build Season leaves out episodes that exist, and sizes one from a box set (owner logs 77b35834, 7027e593, build 300)

Naruto Shippuden S1: episodes 1, 9, 17 and 22 "Not found in any quality", although Burst found 11 sources for every
episode; episode 5 read 4.1 GB. Rick and Morty S1: 3 of 11 left out the same way.

Root causes (all from the three-lane Build Season of PR #21):
1. **One shared identity slot.** Burst publishes the episode a search is for in one Home-window property; with three
   searches at once the version page read whichever finished last (log: two pages checked against S01E03 at the same
   millisecond; episode 1's page hid its own links as "wrong episode"; Rick and Morty: E02, E05, E08 reused).
2. **Unsafe lane fallback.** A page whose episode matched no lane answered into the first live lane, so another
   episode's lookup took this page's links and the real episode got nothing.
3. **Scan limit too short with three lanes.** Elementum answered episodes 9 and 22 in 22-26 s; the limit was 25 s and
   nothing retried.
4. **Box set out-seeded the single files.** The scan reported the best-seeded copy's size and the automatic pick did not
   prefer one-episode files over season packs / box sets, so episode 5 would also have downloaded a 4.1 GB box.

Fixes: source_match keeps the last 8 identities and a page takes only the one for its own SxxEyy (never another
episode's); deck_picker answers no lane when several are live and none matches; Build Season scans get 45 s in lanes
and one 60 s retry each, on their own, for any episode still missing; deck_picker.mark_multi marks links holding more
than the episode (season pack, range, box set by name, or > 3x the median size) and ranks them last for sizes and
automatic picks (still used when alone).

Retest: new tests in test_source_match (each page its own identity), test_deck_picker (no-lane page answers nobody;
one lane keeps the old behaviour; box set neither sizes nor picks the episode; box used when alone), test_season_sheet
(missed episode looked up once more; still nothing → left out). Each fails on the old code and passes now; the
related suites (auto_season, episode_watch, import_builder, customized_ipa) pass. Phone check: next IPA.

## ISSUE-179 — Build Season: every episode found but none queued (build 302, owner logs dab02446 / 0296adce / 1138649a) — FIXED on host, owner retest pending

After ISSUE-178 the scan works (build_scanned found 32/32, scan_retry found episode 9). The queue phase fails for all
32: episode_result queued:false, one queue_deferred TimeoutError, card "No episode could be added". For each episode
the picker logs "Choose a version (automatic): … S01E0N: <name>" and elementum_cloud then logs
"automatic pick refused (different version)" followed by "automatic pick refused (no matching automatic request)"
(elementum_cloud.auto_season → refusal(wanted, selected, choice)). So the queue receipt
(KodiIOS.AutoPick.Queued<lane>) is never written.
Also: for E01, E03-E08 the automatic pick was a file inside "Naruto Shippuden (001-500) [Complete Series + Movies
(1080p)] … Season 01 (001-032)/…" although WHOLE_SERIES / mark_multi should rank it last; check what auto_choose had
to choose from (strict_quality 1080p may have filtered every single-episode file).
Suspects to check first: (1) refusal() compares the picker's Result (`name` of the chosen link) with what Elementum
resolved (`choice`): for a file inside a pack the names differ → "different version"; (2) with three lanes, the
cloud route's lane lookup (auto_season loops lanes and checks each lane's Result) may test the wrong lane's Result;
(3) ISSUE-178's `_unmatched` guard must not affect the queue phase. Reproduce with a host test of
season_sources._build's queue phase + deck_picker.run(purpose='queue') + elementum_cloud.auto_season with three lanes.
Not fixed (session ran out); build 290 queued episodes one lane at a time, so compare with the pre-lane code.

Root cause (owner log 1138649a, build 302): suspect (1), and it was not only packs. Elementum's link names the torrent
its own way (the magnet's dn, else the search query), while the picker's Result `name` is Elementum's whole label line
with Torrentio's stats ("Naruto Shippuuden - 002 [1080p] dual audio 10bit.mkv 👤 10 💾 945.19 MB ⚙️ NyaaSi…"). Even the
single-file episode 2 was refused "different version". With no lane accepted, route's request_id check then logged
"no matching automatic request" and returned without the receipt. Yet route already had the answer: each lane's lookup
calls route(url, request_id=<that lane's id>), so the link's lane is known and the name test was never needed there.
Fix (elementum_cloud): auto_season(…, request_id) looks only at the lane whose AutoPick has that request id and calls
refusal(…, own=True), which skips the name comparison and still checks found, request id and (when the link carries
them) season and episode. Without a request id (a hand pick while a season runs) names are still compared, now with the
stats suffix cut and a file-in-pack vs bare file match, and a refusal logs both names
('different version (picked "…", Elementum "…")').
Pack question: the "001-500 Complete Series" file was chosen only where it was the sole 1080p copy the title/episode
check kept (E01: the other 1080p links were hidden as "no season/episode in the name"); auto_choose already ranks
WHOLE_SERIES last and E02 took the single file. AllDebrid's pick() downloads just that episode's file from the pack.
Retest: scripts/test_elementum_cloud.py SeasonQueueThreeLanes (three lanes, deck_picker.run answers each, Elementum
links named differently from the picker reach auto_season in shuffled order: every lane accepted; another lane's link is
refused "different episode"; a hand pick with a different name is refused with both names logged). It fails on the
old code. Related suites (episode_watch, auto_season, season_sources, deck_picker, debrid_drive) pass.
Regression protection: that test in import-review.yml (test_elementum_cloud already runs there). Phone proof: the owner's
next Build Season log should show episode_result queued:true and no "refused" lines.

## ISSUE-180 — AI Upscale test closes Kodi (build 302, owner logs 0afdfd7b / 1ff17f50) — guarded on host, retest pending

Symptom: Settings › AI Upscale test, "First 5 minutes, best AI engine", on Hell House LLC Origins (1920x1040) and Phony
S01E02 (1920x1080). Kodi closes seconds after "upscale: AI super resolution (image model, 4x), 1920x1080 -> 7680x4320";
the log just ends (no Python error), which points at iOS stopping the app, most likely for memory.
Root cause: this iPhone's support line says the AI models make 4x pictures only ("image": factors [4]; "video":
factors [4], fits 0 for 1080p; "fast": max 1280x1280, so not 1080p). kr_upscale.pick_factor falls back to the largest
factor when none is near the 2x needed, so "auto" took the image model at 4x: 7680x4320 frames in the engine's
half-float format (about 265 MB each, several held at once), then scaled down to 4K. Run 1 also logged "model download
failed (VTFrameProcessorErrorDomain error -19743)" at the moment the conversion opened, although the status said ready
10 s earlier (to look at with the native code; not the crash's cause on run 2, where the model was ready).
Fix (Python, no new framework): upscale_queue.pick_engine uses an AI model only when what it makes is no larger than
the size asked for (5 % slack); otherwise the test stops with the reason ("its AI models would make image model 4x =
7680x4320, more than 4K UHD …") and the background step marks the copy 'blocked'. On this iPhone that means 1080p and
720p videos cannot be AI-upscaled with Apple's models as they are; 540p and smaller can (4x = 4K).
Retest: test_upscale_measure.test_a_phone_with_only_4x_models_does_not_make_8k_frames (the owner's support line; no
conversion starts; compare mode skips the image model and still runs Lanczos) and test_upscale_cloud
test_only_4x_models_block_a_1080p_copy_instead_of_closing_kodi. Phone proof: the next test log should say why it
stopped instead of Kodi closing.
Open: a way to get 1080p -> 4K on a 4x-only phone needs native work (for example tiles of the frame through the
low-latency model, or the 4x model on a smaller source) and a new KodiAirPlay build; to decide with the owner.
Follow-up (owner: "i want 720 and 1080 to be upscaled"): KodiAirPlay r49 (staged) runs the low-latency AI model on
tiles. A 1920x1080 picture is cut into overlapping tiles no larger than the model's 1280x1280 (2x1 tiles of about
992x1080, 16 px shared margin); each tile is enlarged 2x, and the tiles' middles are joined into one 3840x2160 RGBA
half-float picture (about 66 MB), which kr_video fits and encodes as before. Tiles are cut with a clean-aperture
attachment and CropSourceToCleanAperture (no copy on the CPU); the join is a row copy. The 4x video/image models are
now refused natively too when they would overshoot. 720p gets 2x (2560x1440), then kr_video fits it to the size chosen.
Not compiled here (no iOS SDK): the airplay-ios run is the compile check, the owner's AI Upscale test log the proof
(speed, heat, joins). pick_engine already chooses the tiled fast model from the r49 support line ("fast" fits 1).

## ISSUE-181 — Build Season: one episode opened the version menu; card text cut (build 309, owner log 8bb997da) — FIXED on host

Result of ISSUE-179's fix on the phone: 31 of 32 Naruto episodes queued (episode_result queued:true) and Drive copies
started. Episode 9 was not: its version page ("Available streams for Naruto Shippūden S01E09 (2007)") came with no
identity ("not checked (the title being played is not known)"), so the picker opened the version menu in the middle
of the season (owner screenshot: "this menu also shows up as its downloading"). The card read "Adding to your do…".
Root cause: Burst's searches for episodes 8 and 9 finished in the same millisecond (11:38:21.393); both rewrote
source_match's shared KodiIOS.SourceMatch.Recent list and episode 9's entry was lost.
Fix: source_match.published lets a page that names its episode take a recent identity of the same show (title in the
page heading) with the page's own season and episode ('borrowed'); deck_picker.run never shows a menu for a page with
no identity while a Build Season lookup is running (that lookup gets nothing); season_sources._build tries every
episode not added once more on its own before the season is done ('queue_retry' event); the card says "Adding
episodes".
Retest: test_source_match (borrowed identity, other show refused), test_deck_picker NoMenuDuringBuildSeason,
test_season_sheet test_an_episode_not_added_is_tried_once_more; season suites pass. Phone proof: next Build Season log.

## ISSUE-182 — AllDebrid to Drive copies far below the line (build 309, owner log 31996cd8) — FIXED on host, r50 staged

Owner: "my upload and download are super high ensure there are no app caps" (Speedtest: 182 Mbps down, 101 up).
Log: 124 "Drive copy native" pieces, all on one thread, 8 MB in 2.9 s on average (~2.8 MB/s, ~22 Mbps), later
4-8 s a piece. Two caps:
1. One episode at a time. The three upload lanes (ISSUE-164, Roadmap 1F.4) only run the files of one job (a season
   pack); Build Season makes one job per episode, so a season copied one episode after another.
2. 8 MB pieces. Each native piece reads its range from AllDebrid, then PUTs it to Drive and waits for Drive's answer;
   with nothing overlapping, the fixed waits (first byte from AllDebrid, Drive's confirmation) dominate. The native
   copier refused pieces over 8 MB (kodi_http_copy), and StreamChunks was capped at 8 MB too.
Fix: debrid_drive.step takes up to two more ready one-file jobs (debrid_drive.companions: AllDebrid has them, their
file picked) beside a one-file job, so three episodes copy side by side; a companion's failure stays its own (tries,
retry_at), never the first job's. KodiAirPlay r50 (staged) takes pieces up to 32 MB (kodi_http_copy_max) and allows
up to 180 s for one; native_http.copier reads the limit (8 MB on older frameworks) and gives a piece at least 1 s per
MB; driveupload's native path grows pieces to that limit after three fast pieces.
Retest: test_debrid_drive (build_season_episodes_one_job_each_copy_three_at_a_time; a companion failing does not fail
the first), test_native_http (r50 32 MB pieces, older frameworks keep 8 MB, pieces grow to 32 MB). Phone proof: the
next log should show three "Drive copy native" threads and pieces growing to 32 MB.

## ISSUE-183 — Build Season downloads show as hash-named cards with no metadata (build 314, owner screenshot) — FIXED on host

Owner screenshot: Library › Downloaded TV Shows lists "3c90db2e052…" and "ee34425d559…" with no title or poster, and
the upload card names the hash; "awh man and i forgot meta data not working".
Root cause: Build Season's automatic picks often reach elementum_cloud.route with no torrent name (no magnet dn, no
query), so name fell back to the info-hash; the job's title, its Drive folder (Kodi Downloads › TV Shows › <hash>)
and the Library card came from it. Second, anime files number episodes absolutely ("Naruto Shippuuden - 002
[1080p].mkv"), so even in the right folder the Library could not tell which episode a file is.
Fix: season_sources.request puts the show's title in the automatic request's target; route names such a job
'<show> S01E02' with the show's title. debrid_drive.retitle gives jobs already queued under a hash the show's title
from the season plan (episode_watch, by TMDb id); rehome moves files already copied into a hash folder into the show's
folder (and trashes the empty hash folder); episode_name names an episode's Drive file '<show> S01E02 - <original>'
when the original does not say its season and episode (new copies and moved ones).
Retest: test_debrid_drive HashNamedJobs (retitle, move, rename, parse back to show/season/episode),
test_elementum_cloud SeasonQueueNames; related suites pass. Phone proof: after the next IPA, the two hash cards become
Naruto Shippūden with its episodes (the service moves them on its next AllDebrid step).

## ISSUE-184 — Copy speed on build 314: three lanes work, pieces ramp too slowly (owner log 4beafff6) — tuned on host

Build 314 (ISSUE-182 fixes) on the owner's 101 Mbps upload: three "Drive copy native" threads at once, 950 MB in
132 s = 7.2 MB/s (~58 Mbps), up from 2.8 MB/s on build 309; each lane ~2.4 MB/s (per-connection limit, AllDebrid or
Drive). Pieces started at 1 MB and needed most of the two minutes to double up to 16 MB.
Change: LANES 3 → 4 (a fourth connection adds about a quarter); native pieces start at 8 MB (every framework takes it)
and still halve after a lost answer. Retest: test_debrid_drive (four lanes; native copy resumes after a lost answer
with 8, then 4 MB pieces). Phone proof: four threads and 8 MB first pieces in the next log.
Also in the log: one "Drive source changed; preparation will rescan" for episode 2 at start (the file was still
arriving); the rescan then kept every episode unchanged (compatible). No action.

## ISSUE-185 — Downloads "frozen" in the background: iOS took the silent audio and it never came back (owner log ed63fe73, build 317)

What the log shows: copies ran well (8-16 MB pieces, three at a time) until 13:18:14 "audio interrupted by iOS; work
will resume when allowed". The silent audio that keeps Kodi working in the background came back only at 14:19:59
("running again after 3705 s", when the owner opened Kodi). In between, iOS throttled the app: from about 13:42 copy
pieces timed out at ~20 s, each timeout halved the piece size down to 1 MB, and the copy crawled from 0.1 % to 3.1 % in
32 minutes. No slowdown reason was set (nothing was playing), so playback throttling was not the cause.

Root cause: KodiAirPlay's keepUpdate() returned at once while `keepInterrupted` was set, so the add-on's restart
request every second (background.watch) was ignored. Only iOS's "interruption ended" (often never sent), or Kodi
leaving/returning to the screen, cleared it.

Fix (KodiAirPlay r51, staged): while work waits in the background, the mixable silent audio is tried again 15 s after
the interruption and every 10 s after that; a refused try stays interrupted until the next. Retest: test_airplay_remux
BackgroundRetry (fails on r50's code). Phone check on the next IPA: lock the phone with a season copying, play music
in another app, stop it; the log should show "silent audio running again after N s" within ~10-30 s, not an hour.
Also seen (not fixed yet): episode 006's preparation restarted from the beginning at 13:38 after 20 min of work while
throttled; and piece sizes recover slowly after timeouts. Both to recheck once the audio no longer drops.

## ISSUE-186 — AirPlay of an Umbrella stream: long start, then broken sound (owner log 3b94b426, build 319) — FIXED on host, r52 staged

What the log shows (The Lorax via Umbrella, 1920x1040 H.264, 27.8 Mbit/s): the stream reached the phone at about
0.6 MB/s, under a fifth of what the movie needs (3.5 MB/s). Video segment 0 (11.6 MB) took 18 s, segment 1 took 39 s.
Kodi's own playback of the same link buffered again and again afterwards ("Waiting while the video buffers" 10 times),
and the AllDebrid → Drive copy ran at 1 MB per 6-20 s, so the connection itself was slow at the time.
The TV (Apple TV, external playback on) asked for video segment 1 all along ("No response for media file in 6s"),
took audio segments meanwhile, and after 30 s the r6 "sound only" check took that for a TV that cannot decode the
picture: "the TV takes audio segments but no video ones (avc1.640029)", then "restarting in compat mode". An H.264
movie was re-encoded to H.264 on the phone from the same slow source: another 80 s with "presentation 0x0", the
picture lost and the sound out of step. The second try (16:28) took 18 s just to open the source and 36 s for the first
segment, and the owner gave up.

Root cause (the part we can fix): the sound-only check counted segments served, not requests still waiting, so a
slow source looked like a codec refusal. The slow source itself (Umbrella's host / Wi-Fi at that moment) is outside
the app.

Fix (KodiAirPlay r52, staged): kr_remux_video_waiting() counts video requests still being made; while the TV waits
for one, the player logs "the TV is waiting for a video segment the source has not delivered yet (slow source, not the
codec)" and never restarts in compat mode. Retest: test_airplay_remux SlowSource; test_play_on_tv_network updated.
Phone check on the next IPA: the same kind of stream should either play (late) or stay on the waiting line, never
"restarting in compat mode" for an avc1 movie. A faster source (a Drive copy, or a smaller Umbrella result) is the real
cure for a 28 Mbit/s file on a ~5 Mbit/s link.
Background in the same log: no queued work was left waiting with the app in the background, so r51's retry did not need
to fire (the "running again after 5494 s" line follows 2 h of foreground playback, where the silence is not used). The
Drive copy held while the movie played and buffered (by design: the video goes first) and resumed at 18:45.

## ISSUE-187 — Library status "Up next" out of order: E006, 002, 006, S1 E6, E4… (build 319, owner screenshot) — FIXED on host

Root cause: within the same priority the queue (prepare_downloads.order_key and library_view) broke ties by the job
key, which is a SHA-256 of the file's identity, so episodes came out in a random but stable order.
Fix: prepare_downloads.line_key sorts by show, season, episode (from SxxEyy, "Episode 006", "E004" or " - 002"; an
episode with no season counts as season 1), before the job key; the owner's own choices (Start now, ▲ ▼) still go
first. Retest: test_prepare_downloads EpisodeOrder. Also: test_work_state had a stale needle after the debrid_drive
rename (job → owner) and was not in the CI list; fixed and added to import-review.yml.
Not fixed here: the same episode can appear twice (two releases of episode 6 from different sources); that is the
source matching, to look at with the next log.

## ISSUE-188 — Season copy crawled on one lane for hours; "Invalid Drive confirmed position" (owner log 3b94b426, build 319) — FIXED on host

What the log shows: Build Season started four lanes at 16:01. Pieces timed out at 20 s and halved (8 → 3.8 → 1.8 MB).
At 16:02:37 and 16:02:56 two lanes failed with "Invalid Drive confirmed position"; a third ended silently (the job's own
episode: its error is only raised when every lane is done). From 16:03 to 19:17 one lane (one episode) copied alone at
1-4 MB per 5-20 s, and the season's other episodes waited.
Root cause: (1) after a timed-out piece, Drive went on to keep that piece's bytes, so its next answer confirmed more
than the piece just sent, which driveupload treated as fatal; (2) a lane whose episode failed dropped it for the whole
turn, and with nothing left in the list the lane ended.
Fix: driveupload accepts any Drive position up to the file's size and carries on from there (logs "Drive kept N MB more
from an earlier piece"); debrid_drive puts a failed episode back in line up to RETRIES_IN_RUN (2) times in the same turn,
its Drive session kept, before it waits for the next turn. Retest: test_debrid_drive LateBytes and
TwoLanes.test_a_lane_whose_episode_fails_once_tries_it_again_in_the_same_turn (both fail on the old code).
Also: a job still named after its info-hash with no saved season plan now takes its show's title from another job of
the same show (retitle; HashNamedJobs test) — the "ee34425d5595…" card. The slow pieces themselves matched a slow
connection at that time (Kodi's own playback buffered too), see ISSUE-186.

## ISSUE-189 — Downloads still named after the hash, the same episode queued several times, no posters (build 325, owner screenshots and log 7698974a)

What the screenshots show: Library › TV Shows lists "3c90db2e05217cc29aef549b4…" (1 copying) and
"ee34425d5595f37297bc8c94…" (31 copying) with no poster; Library status › Up next lists "Naruto Shippuden Episode 006
Missi…" three times, "Naruto Shippuuden - 002" twice (one already on Drive and converting) and "Download · S1 E4/E8/E9".
Root cause: (1) these jobs were queued by builds before 315 with the info-hash as their title; queuing the same
torrent again returned the old job without renaming it, and retitle only knew the season plan or a sibling job, and the
Library had no cached name for Naruto (its files went into hash-named folders), so the pages fell back to the hash or
"Download"; (2) the queue was de-duplicated per torrent only, so each Build Season or download from another version
added the same episode again.
Fix: retitle also takes the Library's cached name, TMDb's (by the show's TMDb id, cached in drive-library-art.json,
so posters follow; a failed lookup waits 10 min), or the release / file name (title_from_name); a new request for a
hash-named job renames it. queue() returns the episode already waiting from another torrent (same show, season,
episode); drop_duplicates removes not-started duplicates already in the queue (the one copying stays). Retest:
test_debrid_drive HashNamedJobs, Duplicates. Phone check: the hash cards become "Naruto Shippūden" with a poster; Up next
lists each episode once.
Also in the log: four copies at 0.2 MB/s each (8-20 s per 2 MB piece) while a conversion read from Drive at the same
time; the connection was the limit (see ISSUE-186). Not changed. Not fixed: an episode already on Drive under an
absolute number ("Naruto Shippuuden - 002") can still be queued as S1 E2 by an older job; it needs the Drive listing in
the queue check.

## ISSUE-190 — Stuck copy card, episodes already on Drive copied again, four slow lanes (build 325, owner screenshots, log 7698974a) — FIXED on host

- Stuck card ("Waiting for Google Drive · no answer for 23 min" at 0 % while other copies moved): the card is the
  'current' lane saved in the state; a new run's lanes did not always write over a lane of the earlier run. Fix: each run
  clears the old lane cards before it starts, and the status card shows whichever lane moved last (current or
  current_also). Tests: test_debrid_drive (old card cleared), test_work_state FreshLane.
- "Naruto Shippuuden - 002" on Drive and converting while S1 E2 waited to be copied: the queue never looked at Drive.
  Fix: drive_episodes reads the Library's saved Drive listing (number-only names count as season 1) and drop_on_drive
  removes a waiting episode job that has not copied anything when the episode is there; show_match makes "Shippūden",
  "Shippuden" and "Shippuuden" one show. Test: Duplicates.test_an_episode_already_on_drive_leaves_the_queue.
- Four lanes at ~0.2 MB/s with every piece timing out at 20 s, beside a conversion reading and writing Drive on the
  same connection: two lanes while a conversion runs (BUSY_LANES). The connection is still the ceiling (the log does
  not say Wi-Fi or cellular; the owner's screenshot shows 5G).

## ISSUE-191 — Season copies sent their bytes twice on a slow link (owner log ec3b0956, build 325, 24 min) — FIXED on host

What the log shows: four lanes for 24 minutes; each sent 143-203 MB in 104-111 pieces but Drive confirmed only 3-4 %
of a ~2 GB episode (~60-80 MB). 37-40 pieces per lane (about 40 %) ended at 20.2-21.6 s: the native copier's deadline
is max(20 s, 1 s per MB), which assumes 1 MB/s, and the lanes got ~0.1 MB/s each (~0.5 MB/s together). A piece cut
off at its deadline kept only what Drive had confirmed and the rest went again. One ConnectionError was retried in the
same turn (ISSUE-188 working). The conversion of "Naruto Shippuuden - 002" beside it failed with a Drive read error at
20:28 and waits for a retry.
Root cause: a deadline that does not follow the link's real speed.
Fix: driveupload.Pace measures the speed Drive confirms and gives each piece three times its expected time (20 s floor,
the framework's 180 s cap); debrid_drive's copier passes it on. The log line now says the deadline. Retest:
test_debrid_drive Paced. Phone check: "piece in … (deadline N s)" with few pieces at their deadline, and the confirmed %
rising about as fast as the MB sent.

## ISSUE-192 — Copies still slow: 4-6 GB episodes; two spellings of Naruto; empty hash folder; stray bar (build 327, owner log b2f10d1f and screenshots) — FIXED on host

What the log shows: the ISSUE-191 deadline works (4 of 57 pieces at their deadline; nothing sent twice). Two lanes
(a conversion was running) at ~0.13 MB/s each. The card says "S1 E3 · 3 % · 303 KB/s · 3 h 56 min left": ~4.4 GB for a
23-minute episode. Build Season's automatic pick took 1440x1080 10-bit H.264 releases of 4-6 GB, which then also need
converting for AirPlay. Owner asked whether downloading first and uploading last would help: no, the upload to Drive is
the slow side and the bytes go up either way (and it would need 4-6 GB of phone space per episode); smaller files help.
Fixes:
- deck_picker.auto_choose: at the same quality, a version that needs no conversion (not 10-bit H.264), then one of a
  normal episode size (EPISODE_GB: 1080p 3 GB, 720p 1.5 GB, 4K 10 GB) before a bigger one; a huge one is still taken
  when nothing else has the episode. Test: test_deck_picker SmallerEpisodes. Already queued picks are not changed.
- "Naruto Shippuden" and "Naruto Shippuuden" as two shows (titles from different release names): one_spelling gives a
  show's jobs one title (the TMDb one when known); files already copied move over (rehome). Test: one_title_per_show.
- An empty "3c90db2e05…" folder (0 episodes) stayed while its episodes copied into the show's folder: rehome now runs
  for renamed jobs that are not finished too, and trashes the old folder once it is empty.
- Library status: a flat purple speed graph under a conversion with no speed yet; it now shows only beside a speed.
- Up next: "Naruto Shippuden · S1 E1 · Naruto Shi…": a one-episode job's title already names the episode.

## ISSUE-193 — End-to-end check of season downloads: wrong file from absolute-numbered packs, removals undone, folders per release name (owner request, build 328) — FIXED on host

Owner: "before u push ipa ensure the show download system fully works". The desktop rig cannot reach AllDebrid or
Drive, so scripts/test_download_e2e.py runs the real queue, lanes, retries, naming, duplicate and Drive checks, rehome
and the status cards against a fake AllDebrid and a fake Drive that speaks Drive's HTTP (resumable sessions, folders,
moves, Trash), on the owner's situation: a complete-series pack named by absolute number with 32 episode jobs from an
old build titled by hash, episode 2 already on Drive in a hash folder, episode 6 asked for from two more torrents, a slow
link (timeouts with part kept, lost answers after Drive took the bytes, dropped connections), a conversion beside it and
the app closed mid-copy. It found three bugs the unit tests did not:
1. alldebrid.pick for an episode found no S01E06 in "Naruto Shippuden Episode 006 ….mkv" and copied the pack's
   largest file (its film) as "S01E01" for every episode: likely the 4-6 GB "episodes" on the phone. Fix: absolute
   numbers count as season 1 episodes; with several videos and none matching, nothing is copied (the job says so).
2. Jobs removed as duplicates or already on Drive came back at the next save (save merges jobs found on disk), so the
   ISSUE-189/190 removals never held. Fix: removed jobs are remembered (state['removed']) and never merged back.
3. A show's folder came from each release's file name ("Show/…", "Naruto Shippuuden/…"): the two-Naruto folders. Fix:
   an episode with its show's title goes into that show's folder.
Result: 4 scenarios (the owner's season, Pick Better Versions, a new Build Season, Up next order) × 20 fault patterns:
80 of 80 pass. Evidence class: host simulation, not the phone.

## ISSUE-194 — Absolute-numbered packs copied nothing past season 1 (found while checking, 2026-11-13) — FIXED on host

ISSUE-193's fix mapped "Naruto Shippuden Episode 006" to season 1 only; a season 2+ episode job on such a pack copied
nothing (and the source filter took "Episode 013" for S2E13, which is really S1E13). Fix: drivelibrary.season_counts
(TMDb's per-season episode counts, cached as counts:ID) and absolute_offset; debrid_drive passes the offset to
alldebrid.pick (episodes and season lists), and waits instead of failing while TMDb is unknown; source_match fills the
absolute number from TMDb when Elementum did not and, for season 2+, takes only that number. Retest:
test_download_e2e test_season_two_of_an_absolute_pack / test_season_two_waits_when_tmdb_is_unknown, test_source_match
LaterSeasonAbsolute.

## ISSUE-195 — Library status: one card for four copies, Up next out of order, slow scrolling, wrong time left (build 329, owner screenshots) — FIXED on host

- Four copies ran, one card ("1 working"): only 'current' / 'current_also' were saved and read. Every lane is kept
  (state 'lanes', with the job it copies); work_state._copies makes a card per lane; notices.uploads names each
  episode. Up next leaves out the episodes being copied and goes in episode order (debrid_drive.in_line, which the
  copier also follows). Rig: four cards, Working 4, Up next from E5.
- Scrolling "doesnt scroll far": the page rewrote ~1,130 window properties every 2 s (141 pooled rows x 8) plus every
  bar, each taking Kodi's GUI lock. Only changed values are written now. Phone check needed (the rig cannot fling).
- "About 16 min to go" with 31 waiting / "84 h": see E17 (work_state.copy_bytes_left).
Also from the same round: the picker (source_match) hid a file named after its pack ("[uP] … Vol.01 (…) [uP] … - 005")
as the wrong title, so episodes 5-6 got 4 GB upscaled copies (4a3ab1f).

## Build pipeline (2026-11-13)

- import-review builds the IPA only on Run workflow or the build-ipa label; every push runs the tests (owner: "one new
  build with everything not 1000").
- kodi-ios-portrait skips its one-hour build when the locked release exists from the same patch (a check job).

## ISSUE-196 — Library status: a long press closed the page; download rows had no menu; Show page Back dead; graph error hid rows (build 347, owner) — FIXED on host (rows) / OPEN (poster, refresh card)
- **Seen:** owner screenshot + log f96cd4bd (build 347). Holding the Working-on-now card showed Pause/Cancel but Library status had closed behind it. Holding a download/transfer row did nothing. IOSLibraryShow.xml control 9001 tapped 12 times, never handled. `Library status: [Errno 2] … extras/portrait/spark/spark-…` twice.
- **Root cause:** iOS delivers a long press as action 10 (also Back) plus 117; library_status treated 10 as Back. The Show window's round back button had no onclick and `Show.onClick` ignored 9001. Two open copies of Library status share the `spark` graph namespace and `GraphCache._tidy` deleted the other copy's folder; the exception aborted `refresh()` before the download rows were drawn.
- **Fix:** library_status.onAction reads 10/101/117 on a card (Working on now, Downloading and Up next transfer rows) as a long press with a 1.5 s debounce, else Back. `transfer_control.row_menu` gives copy/upload/Elementum menus (Pause/Resume uploads, Cancel this download, Cancel all…); `held` flag carried in library_rows.with_model. Show Back closes. Select/FreeUp ignore 10 on a row. GraphCache only removes its own stale folders or foreign ones untouched for 60 s; write retried once; graph failure no longer stops the row redraw.
- **Retest:** test_library_status LongPressCancel (fake Kodi: one menu per press, page stays open, cancel copy / pause uploads / Elementum resume, 10 off a card still Back), test_library_files ShowBack, test_build193_pages plot cache. Phone retest pending.
- **Still open (owner, same session):** (a) Downloaded TV Shows: Naruto Shippuden card has no poster; (b) remove the "Refresh Library" card from Downloaded TV Shows / Movies (ios_library.py ~line 641, the `if not show_page:` refresh item) since the page has a refresh button; (c) Free Up Space "Watched episodes" not wired (library_manager.model passes no watched set; library_delete.free_up_groups takes `watched`).

## ISSUE-197 — Downloaded TV Shows: Naruto with no poster; a "Refresh Library" card; Free Up Space › Watched never filled (build 347, owner) — FIXED on host

- **Seen:** owner (same session as ISSUE-196): the Naruto Shippūden card in Downloaded TV Shows had no poster; the
  grid ended with a "Refresh Library" card although the page has a refresh button; Free Up Space never offered
  Watched episodes.
- **Root cause:** (1) drivelibrary.remember_show records a downloaded show by TMDb id alone (`{'tmdb_id'}`) under its
  names; artwork() returned that cache hit as is, so the poster was empty and the show was never looked up. A folder
  named without the macron ("Naruto Shippuden") also missed the recorded "Shippūden" slot. (2) ios_library.directory
  always added the refresh item. (3) Nothing kept what was watched: Continue Watching drops a title once it is
  finished, and library_manager.model passed no watched set to the rows or to free_up_groups.
- **Fix:** artwork() fills poster, fanart and plot from show_details(tmdb_id) for such hits (cached or fetched) and
  caches the result; remember_show also records accent-free names. The refresh card is gone (the header button and the
  long-press Refresh Library stay). ios_continue.stopped() remembers each finished title's Drive file id / phone path
  (data['watched'], newest 2000); library_manager.model reads it and passes it to show, episode and movie rows and to
  free_up_groups.
- **Retest:** test_drive_library (tmdb-id-only hit gets its poster, cached, plain spelling too), test_library_refresh
  (no card, empty library renders nothing), test_watch_continue (finished Drive episode and phone movie remembered),
  test_library_files WatchedFreeUp (model → Watched episodes group). The whole import-review test list and
  check_project pass. Phone retest pending (the one IPA).

## ISSUE-198 — Network trouble ended copies and conversions for good; no way to tell Wi-Fi from cellular (build 350, owner logs 94711fae / b3c5d6eb) — FIXED on host

- **Seen:** 33 minutes with nothing playing: AllDebrid → Drive pieces fell to 1 MB at ~0.1 MB/s per lane (one Drive PUT
  of 1 MB took 16 s, 0.06 MB/s); preparation's Drive reads were 0 MB/s for over 5 minutes, then "Source read:
  Input/output error"; four compatibility checks timed out. The minute snapshot: 65 of 116 copy jobs "failed",
  8 of 29 preparation jobs failed. The log never said whether the phone was on Wi-Fi or cellular.
- **Root cause:** every error counted toward a copy's 20 tries (debrid_drive.step) or a conversion's back-off of up to
  an hour (prepare_cloud), including network trouble that goes away by itself (a dropped or switched connection, the
  phone asleep, Kodi closed, HTTP 5xx). After a long stretch of it, jobs ended "failed" for good although Drive kept
  their sessions. A copy waiting out its back-off did not notice a new connection.
- **Fix:** debrid_drive.network_error() classifies such errors; they wait 15 s, 30 s … up to 5 min (net_wait),
  never count toward giving up, and carry on from what Drive confirmed (copies) or the last mark (conversions:
  status 'waiting', net_attempts). revive() puts copies that had failed for network trouble back in line once.
  kick_on_new_link(): when the connection changes, waiting copies try again at once. Settings › Library › Download
  problems (copy_problems.py) lists what ended, with its reason, Retry All and Clear. The minute snapshot gains
  `network`: link (wifi / cellular), copy lanes and MB/s, preparation read MB/s, copies waiting for the network, and
  link_changed_from.
- **Retest:** test_debrid_drive NetworkTrouble (what counts; 50 drops never fail a copy and it finishes; revive once;
  problems / retry / clear; a new connection wakes waiting copies), DownloadProblemsPage, test_drive_prepare (an I/O
  error waits 15 s and the conversion then finishes), test_diagnostics (network summary). Phone proof: next log.
- **Already covered (checked):** Kodi stays awake with the screen off while any copy is unfinished (service `why`:
  debrid_drive.active), including copies waiting for the network; a killed app resumes copies from their saved Drive
  sessions and conversions from their marks; the picker already ranks 10-bit H.264 as "needs conversion" (PR #22).

## ISSUE-199 — Mobile data, a Wi-Fi switch and other apps: what the app did (build 350, owner log a0a4e492) — partly FIXED on host

Owner test 06:16–07:15: mobile data, then a better Wi-Fi source (~07:05), opening other apps meanwhile.
- **Copies:** 0.15–0.43 MB/s on mobile data with pieces stuck at 1–2 MB; after the switch 1.1–1.4 MB/s, pieces back to
  16 MB, and preparation reads 1–3 MB/s. Two lanes dropped together at 07:12:40 (ConnectionError) and went on. The
  switch itself was handled; ISSUE-198 (PR #23) also wakes waiting copies on the new connection.
- **Compatibility checks on mobile data:** 27 timeouts from 06:32 to 07:01, each marked the file failed and tried again
  60 s later, spending bandwidth on an optional check. **Fixed:** on cellular the checks wait for Wi-Fi
  (prepare_downloads.cellular_now; "compatibility checks wait for Wi-Fi" logged once); a check that hits network
  trouble is 'waiting' with the 15 s–5 min back-off, never 'failed'. Retest: test_compatibility_filter
  (on_mobile_data_checks_wait_for_wifi, a_check_that_times_out_waits_instead_of_failing).
- **Other apps:** at 06:25:17 iOS took the audio session ("audio interrupted by iOS") and Kodi was suspended for
  581 s: every copy and read stopped until 06:34:59. Two later interruptions recovered in 5 s and 3 s. The silent-audio
  method cannot stop another app from taking the audio. **Open (native):** iOS 26's BGContinuedProcessingTask lets
  user-started long work (our copies and conversions) carry on in the background with a system progress item; needs
  KodiAirPlay code and Info.plist task identifiers (ROADMAP R7).
- Harmless: TMDb Helper's missing log_tagger folder (GetDirectory, 15×), audio underflow warnings at start.

## ISSUE-200 — Copies use a fraction of a fast but high-latency Wi-Fi (owner log a0a4e492 + Speedtest, build 350) — partly FIXED on host

- **Seen:** owner: "1.4mb compared to 70 is crazy". Speedtest on that Wi-Fi: 441 Mbps down, 79.7 Mbps up (~10 MB/s), ping
  469 ms, jitter 216 ms. After the switch the copies ran at 1.1–1.4 MB/s with **two lanes the whole time**; Drive PUTs of
  4–8 MB took 1.6–17 s (0.5–2.5 MB/s each).
- **Root cause:** (1) two lanes is the cap beside a conversion (BUSY_LANES = 2), and a conversion ran most of the time;
  (2) lane learning kept the speeds measured on mobile data after the switch, so more lanes looked useless; (3) the
  ceiling was 4; (4) each piece reads its range from AllDebrid, then sends it to Drive, then waits for Drive's answer,
  one after another, and on a 469 ms line each request spends several round trips before data flows, so few serial
  connections cannot fill the uplink.
- **Fix:** LANES 6, START_LANES 3, BUSY_LANES 4, CELLULAR_LANES 2 (E16's crawl on mobile data); lane learning starts
  again when the connection changes. Retest: test_debrid_drive LaneLearning (up to six; a new connection forgets),
  TwoLanes (four beside a conversion, five files five at once).
- **Owner follow-up (7:19):** the 469 ms ping was a VPN; without it the same Wi-Fi tests 355 Mbps down, 115 Mbps up,
  22 ms ping. The lane changes still apply (two lanes beside a conversion was the cap either way); the next log, without
  the VPN, shows how close six lanes get to ~14 MB/s. If the phone uses a VPN, copies are limited by it.
- **Open (native, ROADMAP R10):** within a piece, start the Drive PUT while the AllDebrid read is still arriving (one
  streamed pass instead of read-then-send) and keep the connections open between pieces (no new handshake per piece).

## ISSUE-201 — One copy lane uses well under the line: read-then-send pieces (owner: "drastically speed up downloads") — fixed in code (AirPlay r53 pinned)

- **Cause:** kodi_http_copy read a whole piece from AllDebrid into memory, then sent it to Drive, then waited for
  Drive's answer: each side idle more than half the time, and pieces capped at 32 MB by the memory they held.
- **Research:** a server-side relay (Cloudflare Worker / VPS) would skip the phone, but AllDebrid is reported to refuse
  datacenter IPs and to flag several IPs at once (ElfHosted docs, a Trustpilot report); rclone confirms a plain URL
  always passes through the copying machine. The phone stays the copier; the known-good pattern is streaming the
  download straight into Drive's resumable upload (Node.js stream → resumable gists, rclone's chunked Drive upload).
- **Fix (r53):** each piece streams: the PUT starts at once and reads a 1 MB pipe (CFStreamCreateBoundPair) that the
  GET fills as bytes arrive (back-pressure: the GET waits when the pipe is full); a short or refused source ends the
  PUT short and Python asks Drive what it kept (existing path). Pieces up to 256 MB, starting at 32 MB when the
  framework streams (kodi_http_copy_streams). Redirects: https only, no source credentials to another host.
- **Pinned:** r53 built by airplay-ios run 43455191676 from 83ebc88; asset digest and downloaded zip both sha256
  10df323f…02b8; the binary exports kodi_http_copy_streams and kodi_http_copy_max.
- **Retest:** test_native_http (streams flag, 256 MB limit); the native code compiles in the airplay-ios run (macOS);
  phone proof: the next log's "Drive copy native" pieces (size, seconds) and the network line (MB/s per lane).

## ISSUE-202 — A finished conversion reads "Converting 79%" for 20 minutes while it uploads (build-350 log) — fixed in code

- **Evidence:** Naruto S1 E2 (CPU re-encode) made 47 of 47 units by 07:19:30; the job then showed "Step 3 of 3 ·
  Converting" at 79.48% past 07:42, Drive reads stopped, the worker heartbeat stayed fresh, and the conversion's
  own Drive pieces kept going up every minute ("4.0 MB piece in 14 s, 0.30 MB/s"). Not a hang: the converter was done
  and the upload backlog drained over a slow line, with no word of it on screen.
- **Cause:** the "Uploading to Google Drive" wording only showed while the converter was blocked on a full queue;
  after the last unit nothing said the rest was the upload. Movie pieces were also capped at 8 MB, a Drive round trip
  for every 0.6 s of a fast line.
- **Fix:** once every unit is made (stage 3, or n of n), the Sink reports upload_left / upload_total and the line
  reads "Uploading to Google Drive · N%" with "X MB left to upload" and a time from the upload speed; the bar holds at
  80 so the Drive check (82) never steps back. Movie pieces start at 1 MB and may grow to 32 MB (still aimed at ten
  seconds each, so a slow line keeps small pieces).
- **Retest:** test_drive_prepare (upload share after the last unit; 32 MB limit, 1 MB start; slow-upload test bound
  is MAIN_CHUNK), test_preparation_runtime (the wording, 300 MB left, ETA from speed).
- **Regression protection:** those tests in import-review.yml. Phone proof: the next log's preparation after its last
  unit shows the upload share rising.

## ISSUE-203 — The bell page showed one copy while the pill said "3 running" (owner screenshot, build 356) — fixed in code

- **Evidence:** the activity pill read "3 running · Uploading to Google Drive · 74%"; the bell's Notifications page
  listed only Inception under RUNNING NOW.
- **Cause:** the page had one upload card ('up.'), filled from the first copy; Library status and the pill already
  show one card per copy lane (work_state._copies).
- **Fix:** six copy cards (notifications_skin.cards(): 'up.', 'up.2.'..'up.6.', ids 9432 and 9441-9445, bars
  9471 and 9476-9480), each with its own poster, line, bar, tap (the speed graph) and long-press menu (cancels that
  copy). Same compact card, no new style.
- **Retest:** test_build193_pages (two copies fill up. and up.2.), test_hold_menu (9441/9445 are copy cards).
- **Visual check:** pending (desktop Kodi rig, then the owner's iPhone).

## ISSUE-204 — "It's doing Inception again?" and hash-named rows in Download problems (build 356) — fixed in code

- **Evidence:** log 96e194ae: "Inception: back in line (it had stopped for network trouble: write operation timed
  out)" at start; it then copied at 6 MB/s (77% of 4.4 GB by 08:42). Download problems listed another Inception with a
  source error and two rows named "45e2c1e0…".
- **What happened:** ISSUE-198 brings each copy that failed for the network back once. This Inception copy had never
  finished (0.5% confirmed at start), so copying it was right; but nothing stopped a revive or Retry when another
  source of the same video had finished.
- **Fix:** revive() and Retry skip a copy whose title, season and episode match a finished copy; problem rows with no
  title use the cleaned file name, else "Unnamed download", never the hash.
- **Retest:** test_debrid_drive (a finished Inception keeps the failed one from coming back or being retried;
  untitled rows).
- **Follow-up:** the Download problems page redesign is a mockup awaiting approval
  (docs/design/download-problems-mockups.html).

## ISSUE-205 — Download problems was a plain select list (owner: "that is ugly!") — fixed in code (approved mockup)

- **Evidence:** owner screenshot (build 356): "Retry All (2)", "Clear All (64)" and 64 rows, two named by hash, every
  reason cut off.
- **Fix:** the approved mockup (docs/design/download-problems-mockups.html) as a real page,
  portrait/IOSDownloadProblems.xml (copy_problems_page.py), filled by copy_problems.py:
  - a summary (can try again · new source · cancelled) and the segmented filter (All · Retry · Source · Cancelled);
  - rows grouped by what you can do, each with a poster, the title, what it is, a plain reason in the group's colour
    and one action (Retry · Find · Restart);
  - Retry N (white capsule); Clear Cancelled (red, behind an alert) on the Cancelled filter;
  - tapping a row opens the choice sheet with the whole reason (Find Another Source · Try This Source Again /
    Restart · Remove From List, which asks first);
  - the empty state.
  Find opens the title's TMDb search (movies or shows). Restart clears the old cancel request first. Retry and remove
  name a copy by its key (hash, season, episode, added), not its place in the list.
- **Retest:** test_debrid_drive DownloadProblemsPage (groups, plain reasons, colours, row ends, the Cancelled filter, the
  sheet's choices, one problem retried or removed by key, the page XML).
- **Visual check:** desktop Kodi rig renders of the All and Cancelled filters match boards A and B; the footnote height
  was raised after the rig showed its third line clipped. The iPhone check is still pending.

## ISSUE-206 — Copies stayed at 3 lanes on a faster line (build-356 log) — fixed in code

- **Evidence:** log 96e194ae: "network" snapshot copy_lanes 3 throughout at 13-17 MB/s; the owner's speed test:
  254 Mbps down, 180 Mbps up (about 22 MB/s). Each lane ran 4-7 MB/s ("32.0 MB piece in 5.5 s").
- **Cause:** lane learning remembered the 4-6 lane speeds measured on the slow VPN line, so 3 always looked best.
- **Fix:** each measured lane speed has a time; anything older than six hours is forgotten (a new connection already
  forgets all), so a line that got faster is tried with one more lane while each addition pays off (15 %).
- **Retest:** test_debrid_drive LaneLearning (old speeds forgotten, 3 → 4 → 5 → back to 4 on +2.5 %).

## ISSUE-207 — The Library file manager offered the grid on Movies only (owner, build 356) — fixed in code

- **Fix:** the list/grid button shows on TV Shows too; the grid shows each show's poster, "N ep · size" and its first
  state chip as the badge; a tap opens the show (board B). Each side remembers its own choice (library-view.json
  'movies' and 'tv').
- **Retest:** test_library_files (TV grid properties, per-side view memory, the button on both sides).
- **Visual check:** pending (the rig has no Drive library to show).

## ISSUE-208 — Cancelling the download queue and Library status's Refresh were slow (owner, build 356) — fixed in code

- **Owner:** "the refresh in the library status is super slow and deleting the download queue is also slow as hell, it
  needs to be instant; it seems it only refreshes after I press the refresh".
- **Causes:**
  - Cancel and Cancel All write a request at once. The copier applied it only on its next turn: after the running
    piece and its wait (20 s to 5 min). Until then every page read the copier's saved list, so the copies still showed.
  - The "copies waiting" count came from the service's last snapshot.
  - Refresh (the library check) asked Drive for each video's details one after another, hundreds of round trips, and
    saved the state file after every video.
- **Fix:**
  - The pages apply pending cancels to what they show (work_state.pending_cancels), so cancelled copies leave Library
    status, the bell and the pill at once, and the waiting count is recounted on every read.
  - The copier's wait wakes within a second when a cancel request is waiting.
  - A request with no unfinished copy left is forgotten, so the copier never spins on it.
  - The library check asks for video details eight at a time (prepare_downloads.fetch_metadata) and saves every ten
    videos.
- **Retest:** test_work_state InstantCancel (cancelled copies vanish before the copier runs; stale requests
  forgotten), test_prepare_downloads QuickCheck (eight at a time, order kept, a failed file reported).
- **Phone check:** pending: Cancel All on a long queue, and a Refresh's time in the next log.


## ISSUE-209 — Continue Watching had no way to tidy a title off the row without losing its place (owner request, 2026-11-13) — fixed in code
- **Seen:** owner screenshot (Ghost Soldier long press: Choose source, Resume from 00:00:52, … Reset resume position): "put a remove from continue watching, dont make it erase the continue from progress … if i watch it again it can show back up".
- **Cause:** the row (ios_continue.entries) listed every started title; the only ways off it were finishing it or Kodi's Reset resume position, which loses the place.
- **Fix:** long press › **Remove from Continue Watching** on every row (phone titles and Kodi library items). `ios_continue.hide` records the title in `continue.json`'s `hidden` map (key → time, capped at 400); `entries` leaves a title out while it has not been played since. The saved position, player and version are untouched. Playing it again updates `played`, so it returns, newest first. Route `?action=continue_hide` in default.py, then Container.Refresh (as ios_remove does). Icon: the existing "Remove" glyph in the skin's context menu (CTX_ICONS); no new UI.
- **Retest:** test_watch_continue (removed row keeps position 52 s and comes back after a new play; a library item by its file; the menu entry and route). Phone: hold a Continue Watching card › Remove; check the Home row refreshes at once (if not, it does on the next Home visit).

## ISSUE-211 — F3: a re-package read Drive at 3–7 MB/s while copies moved ~15 MB/s (PR #24 roadmap, build-356 log 68d43660) — fixed in code
- **Seen:** `preparation: Drive reads: … (2.93 MB/s)` … `6.80 MB/s` every minute for re-packages (Naruto `index_after_media`, Inception `not_mp4`), copies beside them at ~15 MB/s (roadmap Evidence table).
- **Cause:** drive_stream already fetched READ_AHEAD = 4 blocks (8 MB each) in parallel, and Drive serves one connection at about 1.5 MB/s on that line, so a read ran at about 4 × 1.5 MB/s. A re-package only moves bytes (picture copied), so its speed is the blocks in flight.
- **Fix:** `drive_stream.ahead_count(playback, slowed, wide)`: READ_AHEAD_WIDE = 8 blocks when the job is a re-package (`prepare_downloads` sets `stream.wide` from the probe's `copy_video`, cleared at each job start). Playback (2), a video / AirPlay playing (1) and the owner's pause (0) are unchanged; 8 blocks stay inside KEEP (24 blocks, 192 MB). Real conversions keep 4 (CPU-bound).
- **Retest:** test_slowdown WideReadAhead; test_conversion_speed's read-ahead check updated. Phone: the once-a-minute `Drive reads:` line during a re-package should rise toward the copy speed (needs the owner's log). test_conversion_speed's AV1Speed / QuickFirst failures predate this (native-source text checks; that file is not in the CI list).
- **Follow-up (same day):** the first commit set `stream.wide` only in `prepare_downloads.process_one`'s local-copy path; the phone runs `prepare_cloud.process_one` (native outputs), so it had no effect there. Now set in prepare_cloud after the probe and cleared at each job start; test_slowdown checks both paths.

## ISSUE-210 — F5: the picker did not prefer files that need no preparation (PR #24 roadmap) — fixed in code

- Seen: owner log 68d43660 (build 356, via the PR #24 roadmap): Naruto Shippuuden S1 E5 (index at the end) and Inception (MKV)
  were queued for a re-package that reads the whole file back from Drive at 3 to 8 MB/s. Whether an equal-quality MP4 was on
  offer for them is not in the log.
- Cause: `deck_picker.auto_choose` ranked by quality, HDR, codec, AV1, size and seeds, never by container, so among releases of
  the same quality an MKV could win over an MP4 that lands ready to play.
- Fix: `deck_picker.prep_cost` = (container: .mp4 / .m4v / .mov 0, anything else 1; picture: H.264 and HEVC 0, because
  preparation keeps their packets, 10-bit H.264 and AV1 2, reusing `slow_to_prepare` / `converts_for_tv`). It sits in the
  `auto_choose` score after the no-conversion and heavy-file terms and before size fit, seeds and source, so quality and the
  rule "Episodes without your quality are not downloaded in a lower one" come first; wording unchanged. (A first version
  ranked HEVC below H.264; that broke test_deck_picker's "seeds still matter" case, and HEVC is not re-encoded, so it was
  dropped.)
- Retest: test_auto_season NeedsNoWork (MP4 beats MKV; H.264 = HEVC before Hi10P / AV1; a lower-quality MP4 never beats the
  chosen-quality MKV); test_deck_picker, test_season_sources, test_season_sheet, test_source_match, test_download_e2e pass.
  Phone: the next Build Season log should show fewer `repack` preparations when MP4 releases exist.

## ISSUE-212 — Up next called every unread job "Convert", most of them re-packages (PR #24 roadmap ticket, build-356 screenshot) — fixed in code
- **Seen:** Library status Up next: 25 rows "Convert · 0.2–4.3 GB" while the log showed them to be re-packages (picture copied, only the container / index moved).
- **Cause:** `job['repack']` is set only when a job is read (`skip_compatible`, at its turn), so every job not yet read fell to "convert".
- **Fix:** `work_state.next_what(job)`: "faster start" for a known re-package (repack, or a probe with `copy_video`), "convert" only when the probe says the picture is re-encoded, "prepare" while it is not known yet. Used by Up next (work_state._next → Library status, bell) and the Transfers page (transfers.queue_lists). Wording only, no new colours, tokens or helpers (APPLE-UI-POLICY).
- **Retest:** test_work_state (next_what cases, Up next list), test_repack_label (prepare for an unread job), test_library_status.

## ISSUE-213 — Preparation stopped while a video played; the first check after opening the app came 12.5 min late (owner, build-356 log 7249de4d) — fixed in code
- **Owner (2026-11-13, F6 answer):** "Id like it all to be ready before i watch, if they are not prepared ensure they are in the queue to be prepared … preparing in the backround if im watching something else or if the app is in the background". Decision: F6 is closed as *no skipping*; every video on Drive that is not ready is queued (as today), nothing waits for Play on TV.
- **Seen (log 7249de4d, 08:38–09:31):** preparation idle from 08:38:46 (`scheduler … reason no_jobs`) until 08:51:08 while three videos already on Drive waited; the next ones joined within a minute of each copy finishing (09:02–09:11: copies done 23→52, preparation jobs 31→56), so the done → check path works. From 09:06 27 jobs waited behind one Inception re-package reading at 3–7 MB/s (`prep_read_mb_s`), the case F2 / F3 address.
- **Cause:** (1) the service's first `preparation.scan` was not forced, so a recent `last_scan` from before the app was closed delayed it; (2) build 208 (ISSUE-136) held the converter's upload (`Sink.hold`) and Drive read-ahead (`DriveStream.hold`) the whole time Kodi played, so preparation stalled during every video. ISSUE-137 later showed that freeze was the buffering dialog; background work was ruled out in build 209.
- **Fix:** the first scan after the service starts is forced (`checked_at_start`). New `slowdown.preparation_holding()` (only while Kodi buffers) for the converter's sink and read-ahead: while a video plays preparation keeps its SHARE (35 %) of the time and the 1 MB/s download cap (Gate), so playback keeps the line; AirPlay unchanged (slowed, never stopped). AllDebrid copies and phone uploads keep `holding()` (unchanged). In the background preparation already runs at BACKGROUND_SHARE of a core (app_state.Pace), the iOS limit.
- **Retest:** test_slowdown (preparation goes on for 'video', waits for 'buffering'; copies keep HOLD; first check forced), test_prepare_downloads, test_conversion_speed wiring. Phone: watch something with Up next waiting; Library status should keep moving slowly, and seeking must stay smooth (if it is not, that is the regression to report).

## ISSUE-214 — F2: one re-package at a time while 27 waited (PR #24 roadmap, build-356 log 7249de4d) — fixed in code
- **Seen:** from 09:06 one Inception re-package read Drive at 3–7 MB/s (`prep_read_mb_s`) and uploaded its output over one connection at 5–8 MB/s, while 27 jobs waited (snapshots `waiting: 27`, `eligible_jobs 15`) and copies used ~15 MB/s of a 22 MB/s line.
- **Cause:** the preparation queue ran one job (`process_one`, one `current` card); a re-package only moves bytes, so one connection each way was the limit, not the phone.
- **Native check:** kr_prepare.c's per-run state is allocated per call (source, plan, fragment writer); the shared settings (`marks_on`, audio / subtitle languages, keep image subtitles) are fixed configuration; only the AI Upscale box changes per call. New host test `test_preparation_parallel` (test_remux.c) runs three re-packages at once over HTTP and checks each validates and keeps the original packets.
- **Fix:** `prepare_cloud.process_one(q, keep_going, lane)`: lane None is the main lane (any job, heartbeat, `current` card); lanes '2' and '3' (`prepare_downloads.REPACK_LANES = 2`) take only known re-packages (`known_repack`: `repack` or a probe with `copy_video`, not under audit), claim their job in `q.running_slots` so no two lanes run one job, and write their card to `state['lanes'][N]`. Service: a worker per lane runs only while the main lane is busy, nothing plays (`slowdown.reason()` empty), the owner has not paused converting, no Prepare next / Keep request is pending, and no AI Upscale copy is being made (`q.upscaling`; the upscale step also waits until no lane runs, since it changes converter settings). Drive reads: each re-package lane's file is "wide" (`DriveStream.widen`), read-ahead 8 / 8 / 6 blocks for 1 / 2 / 3 lanes so the 24-block cache is never overrun. Status model: `work_state._lanes` adds a card per lane (kind repack, its own percentage), Up next leaves those titles out.
- **Retest:** test_repack_lanes (lanes claim distinct jobs, extra lanes never take a real conversion or an unread job, lane cards reach the model and leave Up next, read-ahead fits the cache, service rules), test_drive_prepare, test_slowdown, test_work_state, native test_preparation_parallel (airplay-remux CI). Phone: with several re-packages waiting, the log should show 2–3 `preparation: … opening Drive file` running together and `prep_read_mb_s` above the single-lane 3–7 MB/s.
- **Not done here:** Library status draws the main lane's card in "Working on now"; extra lanes show in the counts and the model, not as their own cards on that page (a layout change needs an approved mockup, APPLE-UI-POLICY).
- **Unrelated CI note:** airplay-remux.yml's macOS "Foundation HTTP transport" check fails on PR #23 as well: r53's `kodi_http_copy` refuses a non-https upload target (right for Drive) and the test's local stand-in uploads to http://127.0.0.1, so `test_copy_stays_native_and_preserves_range_after_a_redirect` gets -1 before any redirect. The product path is unaffected. Fixed in the test (2026-11-13): the guard is asserted present in the shipped source and lifted for 127.0.0.1 in the test build only; the stand-in reads a chunked streamed upload; a mismatched source range must send no bytes (the streamed PUT may open first). airplay-remux run 43477344783: the transport step passes.

## ISSUE-215 — F1: every re-packaged file crossed the phone three times (PR #24 roadmap, build-356 log 7249de4d) — fixed in code, device proof pending
- **Seen:** AllDebrid → phone → Drive (the copy), then Drive → phone → Drive again (the re-package): Naruto S1 E5 `index_after_media`, Inception `not_mp4`, both `copy=True`; 27 jobs in Up next behind them.
- **Spike result (the roadmap's open question):** no new native work is needed. The converter already writes a fragmented MP4 with its index (mfra) as a stream through `drive_prepare.Sink` (option (a) of the roadmap; this is the format every prepared file already has, and Kodi, the AirPlay bridge and the TV play it today). It only needed to read the AllDebrid link instead of Drive.
- **Fix:** `DriveStream.add_external(key, with_link)`: the local block proxy serves a file from another server through the same cache and read-ahead (no Drive token on those requests; an expired link is renewed by the copier's `with_source`). New `debrid_ready.copy`: probe the file through the proxy; if the picture is copied (`streamable_video`) and it does not open fast as it is (`fast_open` False), convert it straight into Drive's staging folder, verify it against the source (marker, size, picture, duration, tracks, seeks: the same checks as a preparation), then `drive_prepare.promote` it into the show's folder as `<name>.mp4` with the preparation marker. `debrid_drive.step(ready_copy=…)` offers each fresh file once (not one whose plain copy is already under way; at most READY_TRIES = 3 starts); the service wires it to the preparation queue's converter and stream. At most `debrid_ready.LANES` = 3 at once (the native test runs three).
- **Fallbacks:** a file that needs a real re-encode, or already opens fast, is copied as before (the fastest path for it). A converter or verification problem → the staged file is discarded and the file is copied plainly (`entry['plain']`), so a download never depends on this path. Network trouble / pause / cancel → raised to the copier as before; the upload carries on from its checkpoint (`resume_store`, slot `f1-…`). Setting **Make downloads ready while they copy** (Transfers, default on; `prepare_while_copying`).
- **Retest:** test_debrid_ready (ready file in the show's folder with the marker and nothing left in staging; plain copy for re-encodes / fast-opening files / converter errors; unverified output never placed; cancel; three at once; the proxy reads an outside link, renews it, sends no Drive token), test_download_e2e (`test_a_file_made_ready_on_its_way_is_not_copied_again` through the real `step`). Phone: the log should show `AllDebrid: … made ready while it copies`, no `preparation: … opening Drive file` for that episode, and it should play on the TV at once. If anything looks wrong, turn the setting off: the previous path is unchanged.
- **Not proven:** speed on the phone (the read goes through the Python block proxy and one Drive upload per file, not r53's native streamed copy; expected about the same per lane, with the second trip saved), and resume after the app is closed mid-file.

## ISSUE-216 — F4: copies and preparation split the line with no regard for what is watched next (PR #24 roadmap) — fixed in code
- **Seen:** build-356 log 7249de4d: copies ~15 MB/s, the preparation beside them 3–7 MB/s, whatever was being prepared; Up next went re-packages first, then by name.
- **Fix:** `watch_next.py` reads Continue Watching (continue.json, no network): each started episode and the next 3 of its season are "next to watch", matched by show / season / episode whatever the file is called (`debrid_drive.show_match`, so Shippūden = Shippuden = Shippuuden). (1) Preparation order: `prepare_downloads.order_key` puts them right after the owner's own choices (Start now, Prepare next, ▲▼), before all other work. (2) The line: while such a video is being prepared its card carries `watch_next`, and the copier caps itself at `PRIORITY_LANES` = 2 lanes (`debrid_drive.priority_running`) instead of 4, so the preparation gets most of the line; with nothing next-to-watch in preparation the copies keep their lanes. F1 (ISSUE-215) already makes most next episodes ready as they copy.
- **Retest:** test_watch_next (episode 5 started → 5–8 wanted, any spelling; order after owner choices and before other re-packages; cached reader follows the file; lane cap only for a fresh `watch_next` card), test_repack_label, test_prepare_downloads, test_download_e2e. Phone: needs the `network` snapshot (`copy_lanes`, `prep_read_mb_s`) while a next episode is prepared beside copies.

## ISSUE-217 — "Phony" listed twice on AI Upscale; cancelled seasons named by their hash on Download problems (owner screenshots, 2026-11-13) — fixed in code
- **Seen:** AI Upscale › Shows and movies: "Phony · 3 ep" and "Phony · 2 ep" as two rows. Download problems › Cancelled by you: "45e2c1e044af006c8fbf…" rows (Season).
- **Cause:** (1) `upscale_page.library` grouped by `picture.show_key`: episodes with a TMDb id went to `tv:<id>`, the others to `title:phony`. (2) `debrid_drive.problem_title` returned the job's title even when the title (and name) was the torrent hash, which Build Season jobs of builds 317-319 carry.
- **Fix:** a name-only group joins the TMDb group of the same show (`debrid_drive.show_match`), counts and episodes merged; different shows stay apart. A hash is never a title: the job's files (drive name, name, path) name it, else "Unnamed download".
- **Retest:** test_upscale_page OneRowPerShow, test_debrid_drive ProblemTitles; test_upscale_e2e, test_library_files, test_library_status pass.

## ISSUE-218 — Download problems: Clear on the "Cancelled by you" heading (DEC-044 board C) — built, rig-checked
- **Owner:** "I want a clear by the 'cancelled by you' under download problems so i can remove that list" (62 cancelled rows under the two fixable ones; Clear only existed inside the Cancelled filter).
- **Fix:** copy_problems.model gives the Cancelled heading `headclear='Clear'`; copy_problems_page draws a blue text link on that heading (status_ui.link, 118-unit hit area, ids 9500+slot), and onClick runs the existing Clear with its alert ("Clear N cancelled downloads?"). "Season · 1 episodes" now reads "1 episode".
- **Retest:** test_debrid_drive DownloadProblemsPage. Desktop Kodi rig render (evidence class: rig): All view with "CANCELLED BY YOU · 2 … Clear", hash-named season shown by its file name (ISSUE-217).

## ISSUE-219 — AI Upscale had no way to pause, cancel or reorder a copy (owner, 2026-11-13; DEC-044 boards A/B) — built, rig-checked
- **Owner:** "It wont allow me to cancel anything or open whats being done and overall looks poor".
- **Fix (engine):** upscale_queue gets a control file (upscale-control.json) the page writes and the service applies each pass (`apply_control`): `set_paused`, `cancel` (Cancel this copy / Remove from Up next → status `cancelled`, never re-added by `plan` until `revive` when the show's size is chosen again), `reorder` (an `order` field `next_job` and `up_next` follow), `cancel_all`. upscale_cloud: a paused queue makes nothing; a copy being made holds in place while paused (and stops if a video waits to be prepared, which goes first); Cancel mid-copy stops it and marks it cancelled. Originals are never touched.
- **Retest:** test_upscale_e2e OwnerControls (pause/resume, remove two from Up next, revive, cancel mid-copy, new order, cancel all).
- **Fix (page, boards A/B):** new windows drawn by upscale_main_page.py and filled by upscale_settings.py from upscale_page.main_view / copy_sheet / next_rows: IOSUpscale.xml (Making now card with the bar and a round pause/resume, Up next with Edit and up to three rows plus Show all, one row per show, Settings, This iPhone, Space → Free Up Space, red Cancel All Upscaling behind an alert; refreshes every 2 s), IOSUpscaleCopy.xml (the copy's sheet: poster, title, line, bar, stages, Pause/Resume and Cancel Copy behind an alert), IOSUpscaleNext.xml (Up next › Edit: – removes behind an alert, the lines icon opens Move to Top / Up / Down because Kodi cannot drag rows, Remove All, Done). A tap on an Up next row offers Make Next / Remove From Up Next. A copy saved without a file name takes its prepared video's name (the rig showed a blank "Making now" row). Choosing a show's size again revives its cancelled copies.
- **Rig (evidence class: desktop Kodi rig):** page, sheet and edit list rendered with the rig's sample copies; Edit had opened behind its parent (a full window from a dialog) and is now a dialog. Phone check pending.

## ISSUE-220 — Library status showed one preparation while three ran (F2; DEC-044 board D) — built, rig-checked
- **Fix:** library_page draws up to two lane rows (ids 9360+, bars 9370+) under the Working on now card, in the copy rows' card style with a purple percentage and bar; the card's eyebrow reads "WORKING ON NOW · N". library_status fills them from the model's lane jobs (work_state._lanes); tap opens the video's details sheet, long press gives the conversion menu (Pause converting / Cancel conversion) for that video.
- **Retest:** test_library_status PreparationLanes (two lanes → "· 3", 63 % / 22 %, none → as before, ids drawn). Desktop Kodi rig (`kodi_rig.py scenario lanes`, new): card plus two lane rows, each with its own bar. Phone check pending.

## ISSUE-221 — The Queue page still paged with Previous / More and had no posters (DEC-045 board E) — built, rig-checked
- **Fix:** new IOSQueueList.xml (queue_page.py), filled by tool_windows.open_queue from library_tools.queue_page_view: one scrolling list, "Downloading to Google Drive · N" then "Preparing for Kodi and AirPlay · N" (the main preparation, the extra lanes, then the line), posters, a percentage and bar on what moves. Edit switches the same window to edit mode: red – (stop a copy / keep a video as it is, each behind its alert), the lines icon on movable rows (Move to Top / Up / Down → prepare_downloads requests next / up / down), Done, and the red "Cancel All Downloads to Drive". A tap on a row offers Prepare Next / Keep as It Is (or cancels a copy).
- **Retest:** test_library_tools (one list with every copy, Edit + moves send down / up / next, the window's ids). Desktop Kodi rig (scenario lanes): list and edit mode rendered.

## ISSUE-222 — Favourites showed its title twice and a plain empty line (DEC-045 board F) — built, rig-checked
- **Fix:** settings_page.favourites_page: the header keeps the back button and drops its small centred title (the large one stays); the empty state is the star in a yellow-tinted disc, "No favourites yet" and "Hold a poster anywhere and choose Add to Favourites."; with favourites, the segmented All / Movies / Shows (notifications_skin.segmented, ids 9020+) over the same poster grid. favourites_rows.kind_of reads movie / tv from the favourite's link (TMDb Helper's tmdb_type, Kodi's videodb paths); a filter with nothing in it says "No movies in your favourites".
- **Retest:** test_profiles_favourites (one title, empty line, the filter's ids, kinds and filtering). Desktop Kodi rig: empty state and three favourites with the filter.

## ISSUE-223 — "Video preparation paused" for a video that is kept as it is (owner screenshot, Naruto Shippuuden S1 E16, build 360) — wording fixed; the track not yet identified
- **Seen:** Notifications: "Video preparation paused · Naruto Shippuuden · S1 E16: This file has tracks MP4 cannot preserve; original retained".
- **Cause:** kr_prepare refuses to replace a file when that would drop a kept-language picture subtitle it cannot save beside the MP4 (a DVD / VobSub subtitle) or a second video track (by design: never silently discard tracks in an in-place replacement). prepare_cloud already marks the job blocked (one more try through retry_image_subtitles), but the notice said "paused" with the converter's words.
- **Fix:** the notice is now "Kept as it is · <video> still plays in Kodi as it is; it has DVD picture subtitles or a second video track an MP4 can't keep, so it isn't made ready for AirPlay.", once per video (flag `kept_told`, kept across the retry), and Transfers › History says "kept as it is: …".
- **Open:** which track S1 E16 has: the log line's `video={…}` (cut off in the screenshot) lists the tracks; with it, dropping a non-kept-language DVD subtitle could be allowed in a later native release.
- **Retest:** test_drive_prepare test_a_track_mp4_cannot_keep_is_kept_as_it_is_with_plain_words (one notice across two passes, original untouched), test_image_subtitles.

## ISSUE-224 — Preparation stopped while AI Upscale made a copy (owner log 20d8a992, build 360) — fixed in code
- **Seen:** 09:57 Naruto S1 E15 failed ("tracks MP4 cannot preserve"); 09:58 an AI Upscale copy started (Hell House LLC), then Phony S1 E2 from 10:01 to 10:16 at 0.7 MB/s, while the scheduler counted 23 eligible videos and Library status showed nothing moving. Both copies ended in "Source read: Input/output error". Once upscaling stopped, preparation went through 20+ videos in minutes (23 MB/s reads).
- **Cause:** service.py started AI Upscale whenever `process_one` returned False, which a failed preparation also does, not only an empty queue.
- **Fix:** AI Upscale starts only when no video waits to be prepared (`upscale_cloud._prep_waiting`), and a copy being made stops as soon as one does (it starts again later; the owner wants everything prepared before watching). The page shows it waiting.
- **Also in this log, not a bug:** Naruto Shippuuden S1 E9–E16 (640x480 release) carry their English subtitles as a DVD picture subtitle (`other_image_subtitles: 1`, the only subtitle); the converter will not replace a file and drop it, so they are kept as they are (ISSUE-223 makes the notice say so). A release with text subtitles avoids it.
- **Retest:** test_upscale_e2e PreparationFirst (a download landing mid-copy stops it; it is made once the queue is empty), test_upscale_e2e, test_upscale_cloud.

## ISSUE-225 — Notification details showed raw errors twice and log lines with JSON; vague problems had nothing to do (owner screenshots; DEC-046 boards G/H) — built, rig-checked
- **Fix:** notice_help.explain turns a notice into plain parts: a title that names the video, one line for the list, "What happened", a "Nothing was lost" line when true, and up to three fixes mapped to things the app can do (Library page / Library status / Download problems / Accounts / Run Setup Again / Share the log / AI Upscale / Retry the copies / the notice's own action). Known errors: picture-subtitle files, preparation failures, copies (blocked sign-in, busy), setup, Drive sign-in, kept as it is, Trakt, AI Upscale ready; anything else gets plain words and Share the log. IOSNoticeDetail.xml: the plain view (card, white capsule, fix rows, Technical details ›) and, in the same sheet, Technical details (a facts table read from the failure line: step, video, picture subtitles, when; the kodi.log lines; Share Log). Notifications list rows wrap the title and line to two lines (textboxes, owner: "ensure text fits and its not just ...") and problems with a fix get a Fix button (9601+).
- **Not done from the mockup:** "Copy Details" (Kodi has no clipboard on iOS) and "Restart Kodi" (no reliable restart from a script on iOS); Run Setup Again and Share the log cover them.
- **Retest:** test_notice_log (the owner's three notices explained, copies and unknown problems, facts from a failure line, rows wrap and get Fix, the sheet's ids), test_notices, test_build193_pages. Desktop Kodi rig: list with Fix buttons and two-line titles, the sheet, Technical details.

## ISSUE-226 — Repair / Repair All did nothing for Naruto, preparation never retried, and Download problems did not list it (owner log a1729c16, build 361) — found, not coded
- **Seen:** 11:54:21 Repair on a Naruto Shippuuden episode, 11:54:25 show ••• › Repair All Problems; no preparation started afterwards (only library checks: "compatible video kept unchanged" ×20), scheduler `queued_jobs 0, reason no_jobs`. Download problems (11:56:53) showed no Naruto row although the show page counted problems.
- **Cause 1:** Repair sends the `retry` request; `prepare_downloads.apply_requests` resets status/attempts/error but not `blocked`, and every queue filter skips blocked jobs, so a video kept for "tracks MP4 cannot preserve" stays out of the queue for ever.
- **Cause 2:** the converter (kr_prepare.c) saves only PGS picture subtitles beside the MP4; Naruto S1 E9–E16's only (English) subtitle is a DVD/VobSub picture subtitle, so it refuses to replace the file.
- **Cause 3:** Download problems shows only AllDebrid copy problems; preparation problems live in Library status / the show page.
- **Plan:** ROADMAP "Preparation repair roadmap — 2026-11-13" P1–P6. Not coded (owner: findings only).
- **P1 fixed (branch claude/preparation-repair):** `prepare_downloads.apply_to` ('retry' and 'now') calls `forgive(job)`, which clears `blocked`, `kept_told`, `repack_failed`, `image_subs_retried` and `hdr_retried`, so Repair / Repair All puts a kept video back in the queue and it says what happened again. Test: test_drive_prepare `test_repair_puts_a_kept_video_back_in_the_queue` (a blocked job retried by request is queued, really runs again, and Start now clears it too). Device check pending.
- **P6 fixed:** Repair no longer looks like it worked when it can't. `prepare_downloads.cannot_prepare` names a video the converter can't keep the tracks of (DVD picture subtitles or a second video track) while the converter lacks the capability (`preparation-capabilities.json`, written by the service from `native.keeps_dvd_subs`, the `kodi_airplay_prepare_keep_dvd_subs` export P2 will add). Repair on one episode says why, that it still plays in Kodi, and offers Find Another Version; Repair All Problems retries the rest and gives one message for the stuck ones. The "Kept as it is" notice and its help page already said the same (notice_help `_kept_tracks`). Tests: test_library_files `RepairSaysWhy`. Device check pending.
- **P4 mockup (approved by the owner 2026-11-13):** docs/design/download-problems-mockups.html board E: a "Preparing for Kodi and AirPlay" group and Prepare filter on Download problems, a row sheet (Find Another Version · Try Again · Keep as It Is) and the Library status "can't be made ready" count opening it.
- **P4 coded:** Download problems lists preparation problems (`prepare_downloads.preparation_problems`: kept or stopped, not owner-kept, done or faster-start-failed). New "Preparing for Kodi and AirPlay" group, a fourth summary tile ("Not ready"), a Prepare filter, per-row Find / Retry, the row sheet (Find Another Version · Try Again · Keep as It Is, no red) and Try Again N. The service adds a Library status "N can't be made ready · Review" Needs-you entry that opens the page on the Prepare filter (`copy_problems,prepare`). Retry on a video the converter can't keep the tracks of explains why instead (P6). Tests: test_debrid_drive (`test_preparation_problems_are_listed_with_the_copy_problems`, `test_the_page_has_four_tiles_and_five_filters`). Desktop Kodi rig render of the Prepare filter matches board E1; the iPhone check is pending.
- **P2/P3 coded (native, KodiAirPlay r54 staged):** `kr_prepare.c` copies a kept-language DVD picture subtitle (`dvd_subtitle`, VobSub) into the MP4 as `mp4s` (FFmpeg's mov muxer stores it with its palette; checked with the FFmpeg CLI in faststart and fragmented modes) when `kodi_airplay_prepare_keep_dvd_subs(1)` is set, and leaves out a second video track no bigger than the main picture (noted in the converter log); a bigger one still refuses. The refusal now names the track: `...tracks MP4 cannot preserve (video track 1: mpeg2video 720x480); original retained` (the add-on still matches the same words). New fixtures (`h264_dvdsub.mkv`, `h264_second_video.mkv`, `h264_bigger_second_video.mkv`) and `test_remux.c` `test_dvd_subtitles_and_extra_video`. The host test and the iOS build run only in the airplay-ios CI (the code needs a newer FFmpeg than this container has; `kr_prepare.c` and the new test compile syntax-clean here apart from an unrelated FFmpeg-version error).
- **P5 coded:** `Queue.retry_dvd_subtitles` gives a video kept for tracks MP4 cannot preserve one automatic new try once the framework exports the DVD switch (`native.keeps_dvd_subs`); `FORGIVEN` includes `dvd_subs_retried` so an owner's Repair gives another. Tests: test_image_subtitles `DvdSubtitles` (added to import-review.yml).
- **r54 pinned:** airplay-ios run 43500839856 (30cacbe, host tests and iOS build passed) published kodi-airplay-r54; the release notes, asset digest and downloaded zip all give sha256 0a00cb69…06315 and the binary contains the DVD switch. **Open:** phone proof is Naruto Shippuuden S1 E9-E16 preparing by themselves and showing the DVD subtitle in Kodi.

## ISSUE-227 — Repair taps seemed to do nothing, then everything happened a minute or two later (owner log 0b5ecceb, build 368) — fixed in code

- **Owner:** "my taps did nothing for repair all or repair, it was just super slow to do anything for a moment."
- **Seen (13:15–13:19):** the worker made an AI Upscale copy of The Cat In The Hat from 13:15:44 to 13:17:38 (it then failed on "Source read: Input/output error"). The Repair requests sat in the request file until then; at 13:17:43 the scheduler showed 29 videos eligible (the Naruto set, back in the queue), then a library check ("Checking compatibility and faster opening", 58 videos, one at a time) used the worker for the rest of the log. The episode page ignored pending requests, so nothing changed on screen meanwhile. The Repair itself worked: r54 loaded (`dvd_subtitles: true`) and 29 videos queued.
- **Cause:** (1) AI Upscale started because nothing was waiting (the Naruto jobs were blocked) and a Repair does not stop it; (2) the show / episode page read the saved queue without the owner's pending requests (Library status and Download problems already applied them).
- **Fix:** an owner's Repair / Try Again / Start now / Prepare next stops a running AI Upscale copy (`prepare_downloads.wakes_work`, used as its keep-going in service.py; the copy starts again later); `library_manager.model` applies pending requests, so the episode row moves to "Converting" at once.
- **Retest:** test_library_files `RepairShowsAtOnce`.
- **Not fixed (found in the same log):** the AI Upscale copy failed with "Source read: Input/output error" after 2 minutes; and a Library status Refresh (an inspecting check) probes every video one at a time and holds the worker (ISSUE-208 made only the metadata requests parallel).

## ISSUE-228 — Hold on the AI Upscale copy closed the page; Cancel All Upscaling did nothing (owner, build 368) — fixed in code

- **Owner:** "if I hold down on a movie that is currently downloading it closes out the setting; I want the option to cancel instead of only pausing. And cancel all upscaling isn't working."
- **Causes:** a long press is a right click, which Kodi turns into "previous menu" (the page's Back); and Cancel All wrote a request that only the upscale pass applied, a pass that waits behind every preparation, while the pages never showed it and the Up next pages consumed requests the copy being made still had to see.
- **Fix:** a long press on the copy being made opens Pause / Resume, Cancel This Copy and Cancel All Upscaling (an Up next row: Make Next / Remove); pages show a pending cancel at once (`upscale_queue.preview`) and never consume it (`apply_control(keep=True)`); the service applies requests within seconds (`upscale_control` thread, except while a copy is being made, which sees them itself).
- **Retest:** test_upscale_cancel (new, in import-review.yml). Device check pending.

## ISSUE-229 — r54 wrote a prepared MP4 with the DVD subtitle and then rejected it: 30 failed conversions (owner log 5f05cd99, build 368) — fixed in code (AirPlay r55 staged)

- **Seen:** Naruto Shippuuden S1 E1, 3, 4, 7, 8, 9, 17-20: 30 attempts, each a full read and write on Google Drive, every one ending "Prepared video did not preserve resolution/HDR; original retained" at "Verifying the Drive file and seek index". The picture was fine (640x480, 8-bit, copied); the real cause was `kr_prepare_ready`, which accepted only text subtitles, so a prepared MP4 holding a DVD subtitle was "not ready". None finished in 39 minutes.
- **Missed:** the converter host test (workflow "AirPlay MKV remuxer", job host-tests) failed on exactly this on every commit of PR #26 (4 checks: the kept DVD subtitle, its palette, verification) and I read only the framework build, so r54 was pinned as checked. Both jobs are now read before pinning.
- **Fix:** `kr_prepare_ready` accepts `dvd_subtitle`; the test also asserts a prepared MP4 with a kept DVD subtitle counts as ready. **r55 pinned:** airplay-remux host-tests (run 43515845318, 3,3xx checks, 0 failed) and the framework build (airplay-ios run 43515845857) are green; release notes, asset digest and downloaded zip give sha256 5ba3eca8…23f1c94 and the binary exports the DVD switch.

## ISSUE-230 — Verification failures retried as full conversions; preparation ran on mobile data; Refresh held the converter; AI Upscale read errors failed the copy; small items (owner log 5f05cd99)

- **Final check:** a failed final verification (picture / ready / HDR mismatch, checksum) now stops after ONE attempt: `VerifyFailed` blocks the job, clears the staging files, notifies once and names the failed check ("The prepared file is not marked ready…", "The prepared picture is WxH, the original is WxH", "HDR changed…"). A re-package that plays shows as Ready; others stay in Download problems; Repair clears it. Network errors in the final check still retry. (Errors from the C-level `native.verify` still retry as before.)
- **Mobile data:** preparation does not start new videos on mobile data (Start now overrides); a running one stops cleanly and resumes from its mark when Wi-Fi returns; Library status says "Waiting for Wi-Fi · videos are prepared on Wi-Fi only".
- **Refresh:** an inspecting check no longer runs while a video is ready to prepare; the waiting videos go first, the request stays and the check runs when the queue is idle; a video inspected during the same request is not re-read after a stop or restart (a new Refresh still re-reads every file).
- **AI Upscale read errors:** a network-class error (including "Source read: Input/output error") leaves the copy waiting with "Waiting for the network" and a 15 s to 5 min back-off instead of failing it; permanent failures still fail. It restarts from the start (no resume mark yet).
- **Upload piece size:** the first main-track piece of a prepared file starts at the size the last good one reached (per link kind), not at 1 MB; a failure or slow piece forgets it.
- **Settings root "AI Upscale · On · 4K" when off:** the summary says On only when something is really set (Upscale new downloads on, or a show/default size), and "Unavailable" when the device has no AI engine; the root and the page pass the engine state.
- **"Control 9110 in window 13002 has been asked to focus, but it can't":** the AI Upscale show page's default control was its size segments, which show only after the page fills them; its default is now Back (the window id could not be mapped from the source, so this is the best match; pending a log check).
- **Retest:** test_drive_prepare (FinalCheck, MobileData, LearnedPieceSize), test_compatibility_filter, test_work_state, test_upscale_cloud, test_upscale_page. Device checks pending.

## ISSUE-231 — A season built at 1080p came in at 480p (owner, build 374) — fixed in code

- **Owner:** "why does it say Naruto is in 480p? I selected 1080 … 480p is ass, I never selected it."
- **Cause:** the automatic season pick took every episode from "Naruto Shippuden (001-500) [Complete Series + Movies (1080p)]". The 1080p is the pack's label: most of its files are 640x480 DVD episodes ("Naruto Shippuden Episode 001 Homecoming.mkv", 262 MB) and a few are the uploader's own upscales ("…_2.25x_1920x1080_alq-10"). The picker trusted the label; nothing checked each file.
- **Fix, before the download** (deck_picker `below_quality`, strict quality 720p and above): a version whose own name says SD (480p, 576p, DVD, SD…), that is an upscale of a lower quality (a "2.25x_1920x1080" scale, alq, waifu2x, ESRGAN, Topaz, "upscaled"), or whose file is far too small for the quality (bitrate under a third of the quality's floor; HEVC and unknown codecs judged leniently so small HEVC anime encodes still count) is never picked. A file named only "Episode 001" cannot be judged by name, so:
- **Fix, after the copy** (prepare_cloud, before any preparation): the copy job now remembers the quality chosen (automatic strict picks only); when the probed picture is clearly lower (1080p needs 1700 wide or 1000 high, so 4:3 and scope 1080p count), the copy ends failed "Not the quality you picked: 640x480, you chose 1080p" (Download problems, Find), the file goes to Google Drive's Trash (30 days), it is not prepared, the owner is told once, and the next automatic search for that episode leaves that version out.
- **Retest:** test_season_quality (new, in import-review.yml). Phone proof: a fresh Naruto season at 1080p.

## ISSUE-232 — A read-back during a dropped connection counted as a failed file; the card froze while the made movie uploaded (owner log 47e2276a, build 374) — fixed in code

- **Seen:** 9 Naruto episodes prepared in 22 min (done 28 → 37) with r55. E10's final read-back failed while Drive dropped the connection 7 times (-1005) and read "Prepared Drive file validation failed" (its 6th try). After the last unit, the card read "Making it start faster · 78.7 %" for 6 min while the made movie went up at ~1.3 MB/s.
- **Fix:** a read-back that fails while the Drive stream reports a read problem is network trouble (waits 15 s to 5 min, no attempt counted). Once every unit is made, each confirmed upload piece updates the card: "Uploading to Google Drive · N%" and what is left (`Sink.on_confirmed`).
- **Retest:** test_season_quality `UploadAndReadBack`.

## ISSUE-233 — Deleting videos mid-conversion left them in the preparation queue, failing every minute (owner log 1ae21097, build 374) — fixed in code

- **Owner:** "deleting stuff seems to bug out if it's mid conversion."
- **Seen:** Naruto was deleted around 15:14 while E24 converted; then every deleted episode (E10, E23, E25-E32) was opened again and failed "Drive video is unavailable or incomplete" (32 times by 15:20, attempts 1, 2, 3 …), each counted as a problem and holding the converter.
- **Cause:** neither delete path (Library › select and Delete, `library_delete.delete`; the long-press Remove, `ios_remove`) told the preparation queue, and a trashed or missing source counted as an ordinary failure.
- **Fix:** both delete paths ask the queue to forget the deleted videos (`prepare_downloads.forget`, a whole show folder included); a forget stops the running conversion of a deleted video (`interrupts`); a source that is trashed or gone (`SourceGone`: 404 or trashed) leaves the queue quietly instead of failing and retrying.
- **Retest:** test_season_quality `DeletedMidConversion`.
- **Also seen, not fixed:** an AI Upscale copy (Phony S1 E2, 1920x1080 to 4K) failed after 2 min with "video conversion: encode: Generic error in an external library" (the next copy carried on); "EXCEPTION: Window id does not exist" after a page closed (14:57, 15:14).

## ISSUE-234 — Library status Refresh did nothing while videos waited (owner: "library status doesn't really refresh, it's awful") — fixed in code

- **Cause:** ISSUE-230 made an inspecting check wait while any video was ready to prepare. That deferred the whole check, including the Drive listing, so with a season in the queue a Refresh listed nothing (new, removed or changed videos stayed as they were) and the page sat on "Checking…" until it gave up after 5 minutes.
- **Fix:** while the inspection waits, the Drive listing runs at once, once per Refresh (`scan(listing_only=True)`): the page shows new and removed videos and "checked just now"; the per-video inspection keeps its request and runs when the queue is idle.
- **Retest:** test_season_quality `RefreshLists`. Phone check pending.

## ISSUE-235 — Settings › AI Upscale still read "On · 4K" with Upscale new downloads off (owner screenshot, build 374) — fixed in code

- **Cause:** the row was right that something was on: a show was set to 4K (the log made 4K copies of Phony at 15:15-15:20). "On" did not say what.
- **Fix:** the row says what is on: "New downloads · 4K", "All shows · 4K", "1 show · 4K" / "N shows · 4K", "Off", or "Unavailable".
- **Retest:** test_upscale_page.


## ISSUE-237 — Repair took an uploader's upscale ("_2.25x_1920x1080_alq-10") for Naruto S1 E5/E6 (owner log f63389f1, build 376) — fixed in code

- **Seen:** 15:48:52 and 15:49:21 `Kodi iOS repair: S01E05 / S01E06 queued (any quality)`; the automatic pick took "Naruto Shippuden Episode 005 The Kazekage Stands Tall_2.25x_1920x1080_alq-10.mp4" (4.14 GB) from the Complete Series pack, and it was made ready while copying at 1920x1080. S01E06 was queued twice (two Repair taps 6 s apart; the copier keeps one per hash).
- **Cause:** Repair took its quality from the show's ready episodes (`library_repair.qualities`), and those were the 480p DVD episodes, so no quality applied, then the "any quality" pass ran. Without a chosen quality the ISSUE-231 checks (SD names, upscales, too small) never run. In a fallback, an upscale still ranked as 1080p (distance 0), ahead of a real 720p.
- **Fix:** `library_repair.chosen` uses the quality the owner chose for the show (episode_watch's planned episodes, then the show's strict preference), and the ready episodes only when nothing was chosen; `tries_for` drops the "any quality" pass after a chosen quality (the strict pick already falls back to the best available, with one notice). In a fallback, a version that only claims its quality (`below_quality`: upscale, SD name, far too small) comes after every real version, so a real 720p, then the original DVD episode, are taken before the same episode blown up 16 times; it is still taken when it is the only one.
- **Retest:** test_season_quality `RepairQuality`; test_season_sources now expects ISSUE-236's fallback (a strict pick with nothing at the chosen quality queues the best available, marked fallback), which PR check run 381 caught as the old "never lower" rule. Phone proof: the season re-download log.

## ISSUE-238 — A failed converter check (native.verify) still repeated whole conversions (handoff open item from ISSUE-230) — fixed in code

- **Cause:** ISSUE-230 stopped a video after one failed final check only for the add-on's own checks (picture, ready, HDR, checksum). The converter's check (`native.verify`: duration, every track, middle and end seeks over HTTP) raised a plain RuntimeError, so it counted as an ordinary failure and the video was made again after the back-off, each time a full read and write on Drive.
- **Fix:** `prepare_cloud.native_verify_problem` turns a failed `native.verify` into `VerifyFailed` (one conversion, the original kept, one "Kept as it is" notice, listed in Download problems, Repair clears it), except when it is network trouble (`debrid_drive.network_error`, or the Drive stream reports a read problem): that still waits 15 s to 5 min and carries on.
- **Retest:** test_drive_prepare `FinalCheck` (`test_the_converters_own_check_failing_stops_after_one_too`, `test_the_converters_check_during_network_trouble_waits`); `test_invalid_completed_temp_is_regenerated_on_retry` now regenerates through Repair instead of by itself.

## ISSUE-239 — "EXCEPTION: Window id does not exist" just after a page closed (owner logs 1ae21097 14:57 / 15:14, a1729c16 11:55:11) — fixed in the build

- **Traced:** in a1729c16 the line comes from thread T:2925927, the thread that logs `[plugin.video.themoviedb.helper]` at start-up: TMDb Helper's list-item monitor, not one of the app's pages (their refresh threads go through `live_window.Guard`, which never touches a closed window). When the window changes, the monitor empties its list on the window it last saw (`ListItemMonitorFunctions.add_item_listcontainer` → `xbmcgui.Window(self.cur_window)`); that was the page that had just closed, so Kodi raised and logged the exception, which TMDb Helper then caught. Harmless, but it read as a crash in the log.
- **Fix:** the build's TMDb Helper patch (`build_import_review.patch_listitem_tools`) checks `Window.IsVisible(id)` first and skips a closed window; skipped, not failed, if a later TMDb Helper changes that line.
- **Retest:** test_import_builder `test_tmdb_helper_checks_the_window_is_open_before_emptying_its_list`. Phone proof: no such line after closing Notifications in the next log.

## ISSUE-240 — Prepared files uploaded at ~1.3 MB/s while reads ran at 7–10 MB/s; pieces fell back to 1 MB after every dropped connection (owner log 47e2276a, handoff open item) — fixed in code

- **Cause:** a prepared file's upload is one resumable Drive session, so its pieces go one after another (Drive does not accept parallel pieces in one session); what a piece costs is the round trip plus its size. On a failed piece (a dropped connection, -1005, or a 5xx), `Sink._send_parts` judged the piece as slow over at least 6 s (`observe(len, 0, max(6, elapsed))`), which cut it toward 1 MB after a long drop, and `learn_piece(0)` made the next file start at 1 MB again. Seven drops in that log kept every piece small for the rest of the file and the files after it.
- **Fix:** a failed piece halves the piece size once (256 KiB aligned, never below 1 MB) and the next file starts from that halved size; three fast pieces double it again as before. Repeated drops still reach 1 MB. Build 376's log f63389f1 (no drops) shows 3.5–6.7 MB/s in total across the parallel uploads with pieces growing to 30 MB, so the drops, not the piece logic, were the slow part.
- **Retest:** test_drive_prepare `LearnedPieceSize` (`test_a_dropped_connection_halves_the_piece_and_it_grows_back`; a failure now leaves 8 MB learned from 16 MB, not 0).

## ISSUE-241 — An AI Upscale copy failed with "video conversion: encode: Generic error in an external library" (owner log 1ae21097, Phony S1 E2, 1920x1080 to 4K) — handled in code; cause not proven

- **What the error is:** FFmpeg's AVERROR_EXTERNAL from `avcodec_send_frame` (kr_video.c `send_conv`, "encode"), which the VideoToolbox encoders return when Apple's encoder session refuses a frame. iOS ends encoder sessions and GPU work (the upscaler runs on the GPU) when an app goes to the background, and under memory pressure; a new session normally works. The log was not available in this session, so which of these it was is not proven.
- **Before:** an ordinary failure, with the 5 min to 6 h back-off, and the copy started again from the beginning.
- **Fix:** `upscale_cloud._encoder_trouble` recognises encoder and GPU refusals (`Generic error in an external library`, `Insufficient Permission`, `kVTInvalidSessionErr`, -12902/-12903/-12905). Stopped in the background: the copy waits with "Waits for Kodi to be open" and is made when Kodi is on screen, never counted as a failure. Stopped on screen: one more try with a new encoder in 30 s ("Starting the AI engine again"); a second refusal on screen is a real failure with the usual back-off. The log line says whether Kodi was on screen, so the next log shows which case it is.
- **Retest:** test_upscale_cloud `test_an_encoder_that_stops_is_tried_again_not_failed`. Phone proof: a 4K copy that finishes; the log line names on screen / background if it happens again.

## ISSUE-242 — AI Upscale copies started again from the beginning after every stop (handoff open item) — fixed in code

- **Cause:** a copy is stopped often by design: a video waiting to be prepared goes first (ISSUE-224), the owner's Pause, Kodi closing, network trouble (ISSUE-230) and now an encoder that stops (ISSUE-241). `upscale_cloud` made its Sink without the resume store, so every stop threw away the work done (a 4K copy of a 23-minute episode is several minutes of GPU work and a large upload).
- **Fix:** the copy uses the same resume path as a preparation: `resume_store` keeps the Drive upload session and the converter's last mark (`Sink(spool, checkpoint, keep_pieces, on_checkpoint)`), and the next run calls `convert_to(..., resume=mark, upscale=...)` (KodiAirPlay's resume works with the upscaler: the copy's picture is an ordinary re-encoded track, and the mark's track layout is checked). The identity names the size asked for, the source's size and the bit rate, so a mark from another size never carries on; a mark that no longer fits (`ResumeFailed`) or a Drive session that is gone starts the copy again. Finishing, cancelling (Cancel This Copy / Cancel All) and a real failure forget the mark; a stop, network trouble and an encoder that stopped keep it. The log says "carrying on from N s".
- **Retest:** test_upscale_cloud `CarriesOn` (a stopped copy carries on from its mark and the mark is gone once it is ready; another size never carries on; a failure forgets the mark). Phone proof: a copy paused or stopped by a preparation that carries on instead of restarting.

## ISSUE-243 — Show page: the ••• menu let taps fall through and sent the owner out; rows showed the show's name; Select was bare (owner screenshots, build 384; DEC-047) — fixed in code

- **Seen:** tapping ••• on a show (Naruto Shippuuden) drew Home's artwork behind Kodi's menu, and the next tap left the page. Every row read "3 · Naruto Shippuuden" (the show's name), with no pictures and a big red Repair; Select listed "S1 E1 · 189 MB" with grey circles and no actions; Library status listed 140 ready videos that Library › Movies / TV Shows already show.
- **Cause:** the show page was a full Kodi window (`WindowXML`) opened over the Library dialog; `Dialog().contextmenu` then made Kodi draw and route taps to the window stack underneath. Episode titles came from the file name (`episode_rows` was never given TMDb's names, though the Library's art cache has them).
- **Fix (DEC-047):**
  - Board A: Library status no longer lists ready videos (no Ready list, no Ready filter); the summary keeps its count.
  - Board B: rows show the episode's TMDb still and title (`episode_meta` from the art cache, fetched once in the background for a season not cached yet), "E3" on the still, the title on one or two lines (`ep.N.two`, never "…"), one state line, a round outlined Repair; the third number becomes "N not added / need you" in red when something needs the owner. While Repair looks an episode up, its row says "Looking for 1080p…" at once with a ✕ that stops that search (`library_repair.mark_searching` / `cancelled`, Window(Home) properties read every 2 s).
  - Board C: the show page is a dialog and draws its own ••• menu (ids 9799-9804: Repair N Episodes, Find Missing Episodes, Pick Better Versions, Select Episodes, Delete Season…); a tap outside closes only the menu; Delete Season asks first and uses the same delete as Select (`delete_items`).
  - Board D: Select shows stills, titles, season chips, "N selected · size", and a toolbar: Better Version (looks the episodes up again at the show's quality; `better_version` lets the new download past the copier's "already on Drive" check and sends the old file to Drive's Trash once the new one is saved), Prepare Again (the retry request), Delete (asks first). Other lists (Free Up Space, Check Drive) keep the red capsule.
- **Retest:** test_library_show_menu (new, in import-review.yml), test_library_files, test_library_status, test_build193_pages, test_season_quality, test_speed_fixes. Desktop Kodi rig render: pending. Phone proof: the owner's next log.

## ISSUE-244 — Repair stuck on a dead torrent; six 640x480 episodes copied in full and then trashed; Download problems repeated a reason and drew a red square; no way to hide a problem for good (owner log 3df2f247 and screenshot, build 384) — fixed in code

- **Stuck after Repair (S1 E5/E6):** Repair goes through `season_sources.request`, which, unlike the automatic episode checks, never left out versions that had failed before. The pick for E5 was a torrent AllDebrid could not fetch ("File not available due to no peer", 16:25:43), and a Repair could pick it again. In the meantime the copier logged "left for its own turn (Problem)" for it every pass. **Fix:** `debrid_drive.avoid_names` (one helper for episode_watch and Repair): failed versions of that episode are never picked again; ones found lower than the chosen quality only when nothing else exists.
- **Copied, then trashed:** 16:15–16:19, E27–E32 from the "Complete Series (1080p)" pack were each probed as 640x480 on the copy-while-preparing path ("not made ready while copying (LowQuality …); copying it as it is"), copied in full anyway, and sent to the Trash by the after-copy check a few minutes later. **Cause:** `debrid_ready.copy`'s general error handler turned the refusal into a plain copy. **Fix:** a refused quality is raised to the copier, which ends the copy before anything reaches Drive (ISSUE-236's path).
- **The sheet said it twice:** "Not the quality you picked. Not the quality you picked: 640x480, you chose 1080p". **Fix:** `copy_problems.detail_text` shows the full reason once when it starts with the short one. "File not available due to no peer" now reads "No one is sharing this source".
- **Red square:** "Remove From List" set a red tile with no glyph. It has the trash glyph now.
- **Hide for good (owner: "one more option that clears it for good and only will show up if there is a different issue … for all problems"):** every row sheet in Download problems has "Don't Show Again" (grey tile, eye-slash; "It comes back only if something else goes wrong"). `problem_ignore` keeps {problem key: signature of its reason, numbers ignored}; a hidden problem shows again only when it fails another way. Library status' "N can't be made ready" count leaves hidden ones out.
- **Retest:** test_debrid_drive (Don't Show Again, the sheet text, no bare red tile), test_season_quality, test_debrid_ready.

## ISSUE-245 — AI Upscale made a copy by itself with Upscale new downloads off (owner log 3a30b6ef, 16:26, build 384) — fixed in code

- **Seen:** "upscale: 1 copy to make (4K UHD) … Naruto Shippuuden · S1 E2 — 1440x1080 to 4K UHD". Upscale new downloads was off. Owner: "I want full control over it".
- **Cause:** `upscale_queue.plan` made a copy of every finished video whose show (or all videos) had a size chosen, so every later download of that show got one too.
- **Fix:** a copy is made only of a video the owner asked for. Choosing a size on a show's AI Upscale page asks for the videos there at that moment (`upscale_queue.ask`; Off and Remove the copies take them back). Every new download gets a copy only when Upscale new downloads is on. Copies already waiting or made are untouched; to make copies of a show's later episodes, choose its size again.
- **Not changed:** the Picture menu on AirPlay still sets which copy plays; it does not ask for new copies.
- **Retest:** test_upscale_queue `test_a_later_download_gets_no_copy_unless_asked`, test_upscale_cloud, test_upscale_e2e (the page's choice now asks, as the app does).

## ISSUE-246 — Uploads sluggish while Rick and Morty episodes were made ready as they copied (owner log bfde8a13, build 384) — fixed in code

- **Seen (16:46–16:50, Wi-Fi):** three episodes (S01E01–E03) made ready while copying at once; their uploads ran at 3.7–5 MB/s together (~1.3 MB/s each), pieces of 4–8 MB taking 4–9 s, while plain copies had measured 13.6 MB/s on the same line. The first unit took 20.3 s for 30 s of film (later units 1.3–1.8 s). Meanwhile a Refresh's file inspection re-read the library ("Checking compatibility and faster opening", "compatible video kept unchanged" 47 times in 4 minutes), probing through the same converter. The interface was fine (interpreter wait p95 5–6 ms).
- **Causes:** (1) ISSUE-230/234 made a Refresh's inspection wait for queued preparations, not for downloads being made ready while they copy (F1); (2) a made-ready upload's pieces grew only after three pieces under 6 s, which a line shared by three uploads never gives, so each upload paid a Drive round trip every few MB.
- **Fix:** `debrid_ready.active()` counts the copies being made ready; while any run, a Refresh lists Drive at once and keeps its file inspection for later (`listing_only`), as with queued videos. In `drive_prepare.Sink`, a steady piece (6–15 s) grows the next one toward about ten seconds at the speed it just had (never above 32 MB); slow pieces still shrink, drops still halve (ISSUE-240).
- **Retest:** test_debrid_ready `test_a_refresh_inspection_waits_while_copies_are_made_ready`, test_drive_prepare `test_steady_pieces_grow_toward_ten_seconds` (it also caught a name clash in the first version that ended the upload early). Phone proof: a season made ready while copying, with a Refresh during it.

## ISSUE-247 — Refresh re-read every video, even ones already good to go (owner: "make a smarter refresh system") — fixed in code

- **Before:** every Refresh opened every video on Google Drive (a few seconds each through the converter: 47 in 4 minutes in log bfde8a13), by an earlier owner rule ("a new Refresh still re-reads every file").
- **Now (DEC-048):** Refresh lists Drive at once (eight metadata requests at a time, ISSUE-208) and opens only the videos that are new, changed (id, checksum, size or version differ from their last check), not done, kept, blocked, waiting for a faster start, whose last check failed, or that were checked by an older version of the checks (`INSPECT_VERSION`, raised whenever the checks change). A settled video (`prepare_downloads.settled`) keeps its stored check. Holding Refresh offers "Check Every Video" (asks first), which reads all of them as before (`request_check(inspect='full')`; an automatic request never downgrades it).
- **Retest:** test_compatibility_filter (`test_smart_refresh_reads_only_what_is_new_changed_or_not_ready`, `test_a_full_check_rechecks_the_actual_file_even_after_restart`, `test_refresh_reads_each_listed_video_once_until_it_changes`, a restarted Refresh).

## ISSUE-248 — "Drive source changed; preparation will rescan" right after a copy landed; "Control 32503 … can't" in every log (owner logs 3df2f247, 6984524f, bfde8a13) — fixed in code

- **Source changed:** seconds after a download was saved, its preparation failed with "Drive source changed" and waited for another library check: the copier names and files a new download just after saving it, which changes Drive's `version` but not the video. **Fix:** when the Drive record differs only in name, folder or version (`prepare_downloads.same_content`: same id, checksum and size) and nothing has been made yet, preparation carries on with the current record. New bytes are still a changed source.
- **Control 32503:** the version picker's page asked Kodi to focus its list before the picker had filled it. **Fix:** the page opens on Back (32500); `deck_picker.fill` focuses the list once its rows are in.
- **Retest:** test_drive_prepare (`test_a_rename_right_after_the_copy_does_not_fail_the_preparation`, `test_new_bytes_are_still_a_changed_source`), test_library_show_menu `VersionPickerFocus`.

## ISSUE-249 — Desktop Kodi rig render of the DEC-047 pages found layout faults (2026-11-14, evidence class: desktop Kodi rig) — fixed in code, re-render partly done

- **Show page:** a title that fits on one line was laid out as two (status line too low). Wrap cut-off is now 28 characters, 20 beside Repair (`library_manager.TWO_LINES*`). Re-rendered: OK.
- **••• menu:** the card behind it was missing (Kodi takes no window property as a height). Each row draws its piece of the card (`row_back`, `menu.N.pos`). Re-rendered: OK, matches board C1. Tapping outside closes only the menu: OK. The ••• focus highlight was a square over the round capsule; now a fade. Not re-rendered.
- **Select:** the size line sat far below one-line titles, and two-line titles ran into it (`it.N.two`, 30 characters); the empty check drew as a filled dot, then as a broken ring (now `circle_line.png`). Re-rendered: OK, matches board D1.
- **Choice sheet tiles (Download problems):** "Don't Show Again" and "Remove From List" drew bare coloured squares because the glyph was a bare name; `choice_sheet.glyph_path` adds the skin's icon path. Its grey line is shorter. **Not re-rendered yet** (interrupted).
- **Retest:** test_library_show_menu (`SheetGlyphs`), test_library_files, test_choice_sheet. Rig: re-render the Download problems sheet.
- **Seen, not changed (older page):** Download problems row titles end in "…" ("Naruto Shippuuden · S…"); the owner dislikes "…" (DEC-046).
- **Rig re-render (2026-11-14, desktop Kodi rig):** the Download problems choice sheet shows the eye-slash (Don't Show Again) and trash (Remove From List) tiles, no bare squares; the show page's Select · ••• capsule with focus on ••• has no square highlight. Phone check pending.

## ISSUE-250 — Download problems listed 13 Naruto problems while the show's card said 2 (owner screenshots and log 2095825c, build 393) — fixed in code

- **Seen:** TV Shows › Naruto Shippuuden: "28 ready · 2 problems · 21 copying"; Download problems: about 13 Naruto rows ("No one is sharing this source", "Not the quality you picked"). The log: 16 failed copy jobs, 21 copying.
- **Cause:** Download problems listed every failed copy job, once per version tried, including episodes since copied from another version or being copied again right now. The card counted each episode once and left out those on Drive (but counted ones being copied again as both copying and a problem).
- **Fix:** one rule on both: an episode (or movie) is a problem only while no other version of it is copying, waiting or done, and it is listed once (its latest failure). `debrid_drive.problems` and `library_files._copying_episodes`.
- **Retest:** test_season_quality `ProblemsAgree`; test_debrid_drive updated (a failed Inception is no longer listed beside a finished one).

## ISSUE-251 — Play on TV: the progress card goes, Apple's AirPlay list opens at once (owner, build 393) — fixed in code (AirPlay r56 pinned)

- **Owner:** "I would like this page removed everywhere and have it open straight to the AirPlay list instead of the ugly loading screen"; also "investigate why an Umbrella stream takes so long to AirPlay"; and "remove Media Assistant and just have it open to AirPlay".
- **Done so far:** `cast.py` hides the progress card (`QUIET_PROGRESS`) and calls `kodi_airplay_open()` right after `kodi_airplay_play`; the framework opens the list again only when no AirPlay output is chosen (needs r56).
- **Open:** the test updates (test_play_on_tv_network: 6 failures expect the card), the r56 release, the phone check, the speed-ups and the Media Assistant removal: docs/archive/HANDOFF-PR26.md "Play on TV work in progress".
- **Done:** tests updated (the card's deadline/cancel tests run with the card on; `QuietPlayOnTV` checks the owner's flow). **r56 pinned:** airplay-ios run 43545050950 and airplay-remux host-tests (run 43545050788) green; digest 91be96af…416f7 checked by download.

## ISSUE-252 — Play on TV goes straight to AirPlay; Media Assistant is no longer used (owner, build 393) — fixed in code (Media Assistant kept, see the update)

- **Owner:** "Media Assistant does work … why can't we make it play natively on the Roku AirPlay app instead? I'd love to remove Media Assistant and just have it open to AirPlay."
- **Findings (log 9c11baa7):** "Roku took the link via media-assistant" in ~10 s; the Roku fetched the phone's own master.m3u8 (the same server AirPlay uses). Roku has no API that starts its AirPlay receiver with a link: a Roku TV is reached as an AirPlay receiver only through Apple's AirPlay list, where it already appears ("Bedroom Roku TV").
- **Fix:** `cast.DIRECT_AIRPLAY`: Play on TV skips the in-app TV list and the Roku search and goes to AirPlay (Apple's list opens at once, ISSUE-251); the automatic switch of a converting stream on a Roku to Media Assistant is off. The Roku code stays dormant behind the flag (its tests still run) and can be deleted once the owner confirms Rokus play well through AirPlay.
- **Retest:** test_play_on_tv_network `QuietPlayOnTV`. Phone check pending.
- **Update (owner, 2026-11-14):** "I'll keep Media Assistant until I know AirPlay works": `DIRECT_AIRPLAY` is False again, so the in-app TV list, the Roku search and the Media Assistant hand-off are back. The quiet start (no card, Apple's list at once) stays for AirPlay TVs. `QuietPlayOnTV` now checks the flag is off.

## ISSUE-253 — AirPlay of a 10-bit H.264 stream took 28 s to reach the TV (owner log a176bcec, build 393) — partly fixed in code

- **Seen:** Dragon Ball Super: Beerus S1 E1, 10-bit H.264 1080p MKV with a subtitle: source opened +1.8 s, index +4.6 s, first segment converted in 9.7 s (software decode of the 10-bit picture, VideoToolbox encode, subtitles burnt in; audio 8.8 s in parallel), stream ready +18 s, TV playing +28 s; then each segment kept the TV waiting 1-3 s (conversion ~160 % of real time).
- **Analysis (native code read):** the audio reader already seeks by the file's index and shares the video reader's byte cache; the converter already works three segments ahead; the limit is decoding 10-bit H.264 on the CPU (the phone's hardware decoder does not take it) and the source's speed. A shorter first segment would touch the uniform segment math (gm_stream) for little gain.
- **Fix:** Apple's AirPlay list opens at once, so choosing the TV overlaps the preparation (ISSUE-251); the source picker treats a "10bit" release that names no codec as 10-bit H.264 (badged "10-BIT · SLOW ON AIRPLAY", ranked after versions that play as they are), so a version that needs no conversion is preferred.
- **Not done:** a second conversion lane and a lower output size for 10-bit H.264. Prefetching the source while Kodi plays: done in ISSUE-259.
- **Retest:** test_season_quality `SlowOnAirPlay`.

## ISSUE-254 — "Waiting for the network" while online; season 2 of Naruto never started (owner screenshot and log fd2ee25a, build 398) — fixed in code

- **Owner:** "fix the waiting for network issue, it should only appear if I'm fully offline."
- **Seen:** Library status: "Naruto Shippuuden · S2 E33 · 0% · Waiting for the network · trying again in 5 min" on Wi-Fi. The log: "AllDebrid: Naruto Shippuuden: try 12, again in 360 s: RuntimeError: Waiting for TMDb to say where season 2 starts". Not the network at all.
- **Causes:** (1) the card said "Waiting for the network" for any copy waiting to try again, whatever the reason; (2) the season sizes that place an absolute-numbered pack episode (S2 E33 = episode 65) come from TMDb with TMDb Helper's key, read from special://home/addons, but TMDb Helper is bundled with the app, so no key was found, the sizes were never asked, and every season-2 episode waited; (3) that wait counted toward the 20 tries that end a copy.
- **Fix:** the card says why a copy waits: "Waiting for the network" only when the phone has no connection at all; online network trouble reads "Couldn't reach AllDebrid or Google Drive"; the TMDb wait reads "Waiting for TMDb's episode numbers"; anything else gives its own short reason. TMDb Helper's key is found through Kodi (getAddonInfo path, then the old paths). A TMDb wait never counts toward giving up (1 to 10 minutes between tries).
- **Retest:** test_work_state `WaitWords` (and the two older network tests updated). Phone check pending: Naruto S2 should start copying.


## ISSUE-255 — No way to stop Play on TV while the TV starts, now the card is gone (owner, 2026-11-14) — fixed in code

- **Owner:** "do 2": a plain Stop while the TV starts, with no loading screen.
- **Cause:** ISSUE-251 removed the progress card, and its Cancel with it.
- **Fix:** while a TV is getting ready the app keeps `KodiIOS.TV.Starting`; a short notice says "Getting it ready · tap Play on TV again to stop"; tapping Play on TV again within 3 minutes sets `KodiIOS.TV.Stop`, which the quiet flow treats as Cancel. Both are cleared when the start ends. Setting or clearing them never stops Play on TV when the window is unavailable.
- **Retest:** test_play_on_tv_network `StopAndSlowWarning`; test_remote_media (window doubles without clearProperty).

## ISSUE-256 — A 10-bit H.264 version went to AirPlay without warning (owner, 2026-11-14) — fixed in code

- **Owner:** "do 3": ask before a 10-bit version on AirPlay.
- **Fix:** Play on TV with a 10-bit H.264 version (HI10P, 10BIT, "10 bit" naming no HEVC, x265, H.265 or AV1) asks first: "Slow on AirPlay … Cancel / Play Anyway". HEVC and 8-bit versions do not ask (ISSUE-253 explains why only 10-bit H.264 is slow).
- **Retest:** test_play_on_tv_network `StopAndSlowWarning`.

## ISSUE-257 — Download problems: episode titles cut off before the episode; no way to clear a whole show (owner, 2026-11-14) — fixed in code

- **Owner:** "do 4": "Naruto Shippuuden · S…" was cut off before the part that matters.
- **Fix:** the row title puts the episode first ("S1 E5 · Naruto Shippuuden"). A copy problem's sheet adds "Clear All for <show>", which asks, then removes every non-prepare problem of that show.
- **Retest:** test_season_quality `ProblemsPageAndMemory`.
- **Desktop Kodi rig (2026-11-14, build-406 add-ons):** rows read "S1 E14 · Naruto Shipp…", so the episode is always visible. The first sheet label "Clear All for Naruto Shipp…" was cut off, so it now reads "Clear All for This Show" with the show name on the grey line below, which fits.

## ISSUE-258 — "Not the quality you picked" loop for a season with no real 1080p (owner, 2026-11-14) — fixed in code

- **Owner:** "do 5": early Naruto Shippuuden has no real 1080p, and each episode was copied, refused and searched again.
- **Fix:** when the picker takes a fallback for a tracked show, `debrid_drive.remember_fallback` records show, season and quality in `addon_data/service.kodi.ios.bootstrap/quality-fallbacks.json` (on the phone, not in Git). Later episodes of that season are copied without the strict-quality refusal. The picker still prefers a real match whenever one exists.
- **Retest:** test_season_quality `ProblemsPageAndMemory`.

## ISSUE-261 — AirPlay to the Apple TV sat loading for 2 minutes (owner photo and log dd13eb14, build 406) — fixed in code

- **Seen:** a Drive movie (MP4, 8-bit H.264 1920x1040, AAC 5.1; no conversion) sent to an Apple TV: source opened at +0.6 s,
  index at +8.4 s, first segment ready at +14.1 s, the TV asked at +14.5 s. Then the phone sent the TV its first video segment
  at about 1 Mbit/s: 786 KB in 12 s ("Receiver write failed"), then 3.3 MB in 29.8 s. Apple's player gave up ("Media file not
  received in 29s (seg0)", "No response for media file in 10.4 s (seg1)"), so the TV showed the spinner at 0:00 until the
  owner stopped it at +125 s.
- **Causes (log):**
  - The segments were already in the phone's memory, so this was the phone-to-TV Wi-Fi, not the converter. That link was
    shared with two AllDebrid copies, a "made ready while it copies" preparation of two Rick and Morty episodes, and the
    movie's own Drive reads.
  - While AirPlay plays, background downloads were still allowed 1 MB/s (8 Mbit/s), several times what reached the TV.
  - The strain check that should slow them saw none of it: a write the TV gave up on is logged as "-200 …" and did not
    match, and Apple's "Media file not received" lines were ignored.
  - The Drive reads themselves crawled: audio segment 1's reader waited 50 s and video segment 1 took 60 s for about 3 MB
    (about 0.4 Mbit/s). This is not a double read: kr_source's cache is shared by the video, audio and subtitle readers,
    and a reader waits for a block another is loading (checked in kr_source.c). The cause is the same shared Wi-Fi.
- **Fix:** `slowdown`:
  - A failed write and Apple's "not received" or "no response" lines now count as strain. So does KodiAirPlay's
    "the TV is waiting for a video segment".
  - While the TV is short of the movie, every background worker waits up to 30 s per piece. Then downloads keep under
    0.25 MB/s until the TV keeps up again (60 s after the last strain).
  - Work still never stops for good while AirPlay plays (owner rule, build 192).
- **Retest:** test_slowdown `TVShortOfTheMovie`.
- **Phone check:** the same movie on the Apple TV, and the log's TV GET times. If segments still take more than about 6 s
  with nothing else running (try Pause on transfers), the Wi-Fi between the phone and the TV is the limit.

## ISSUE-259 — Play on TV opened the source and read its index only when tapped (owner: "faster start", item 7) — fixed in code

- **Seen (ISSUE-253, log a176bcec):** Play on TV spent about 6 s opening an Umbrella or AllDebrid source and reading its index
  before the first segment could start, although Kodi had been playing that same file.
- **Fix:**
  - While Kodi plays a remote file (an http(s) link, not local, not Drive through the app proxy, not HLS), the service's
    `remote_media.watch` waits for 8 s of steady play on Wi-Fi. It then asks the media broker to warm that file once:
    it reads the first two 4 MiB blocks and the last block (the start, and Matroska's or MP4's index).
  - Play on TV's `acquire` then takes the warm source with its blocks (`warmed` in the source_cache event).
  - Stopping or changing the video releases a warm source no TV took. A TV playing from the cache is never disturbed
    (`busy`).
  - Nothing is read on cellular or while Kodi buffers.
- **Not done:** a second conversion lane for 10-bit H.264 (native; needs a KodiAirPlay release), kept as a later speed-up.
- **Retest:** test_remote_media `Warm` (5 tests). Phone check: the log says "the playing video is ready for the TV", and the
  next Play on TV's source_cache event has warmed=true and a shorter "indexed inspection finished after".

## ISSUE-262 — 22 Naruto Shippuden season 2 episodes failed "This torrent has no video file" (owner screenshot and log e56f8adf, build 406) — fixed in code

- **Seen:** Download problems: "NEED A NEW SOURCE · 22", rows S2 E36, E41, E42, E43, E44 … "This source has no video file". The picker
  chose "Naruto Shippuden (001-500) [Complete Series + Movies (1080p)] (Dual Audio)", whose season 2 files are
  "Season 02 (033-053)/Naruto Shippuden Episode 033 The New Target.mkv".
- **Cause:** ISSUE-254 let the season sizes through (season 2 starts after 32 episodes). But TMDb numbers this show's later
  seasons on from the last (S02E33 is the 33rd episode), and `alldebrid.pick` always added the 32. So S02E33 looked for
  episode 65, found nothing, and failed.
- **Fix:**
  - `alldebrid.pack_number`: an episode number past the episodes before its season is already absolute; otherwise the
    offset is added (S02E13 is still 45).
  - `debrid_drive.repick_packs`: later-season episodes that failed "has no video file" go back in line once, so the 22
    copies start by themselves.
- **Retest:** test_debrid_drive `PackNumbering`; test_download_e2e `test_season_two_of_an_absolute_pack` (relative numbering)
  still passes.
- **Also on the page, not this bug:** "S1 E6 · Unnamed download · No one is sharing this source" is a dead torrent whose job
  had no title.

## ISSUE-263 — Find on a dead or missing episode opened a manual search instead of taking the best version (owner, 2026-11-14) — fixed in code

- **Owner:** "it's probably because I asked for 1080p and it only is in 480p. As I said earlier have it select highest quality
  available then I can upscale later."
- **Before:** "Find" on a Download problems row ("No one is sharing this source", "no video file") opened the TMDb search,
  and the owner had to pick a version by hand.
- **Fix:**
  - Find on an episode of a known show runs the automatic Repair search (library_repair_page) for that episode at the
    show's chosen quality. Its pick takes a real match when one exists, otherwise the best version that exists, with one
    notice (ISSUE-236), and leaves out dead torrents (ISSUE-244). ISSUE-258 then remembers that season.
  - Movies and downloads with no show keep the manual search. `problems()` now carries `show_tmdb`.
- **Retest:** test_season_quality `FindTakesTheBestVersion`.

## ISSUE-264 — Repair looped on a "1080p" pack whose season 2 is 640x480 (owner screenshot and log bd7af2c1, build 415) — loop fixed in code; approval question in mockup

- **Seen:** Notifications full of "Repair: looking up Naruto Shippuuden S02E38 again at 1080p", "S02E38 is downloading ·
  1080p", "Not the quality you picked: 640x480, you chose 1080p". The log shows "repair: S02E33 … S02E47 queued (1080p)" and
  matching refusals.
- **Cause:**
  - ISSUE-262 made the pack's episodes findable, and Repair picked "Naruto Shippuden (001-500) [Complete Series + Movies
    (1080p)]" for each episode. Its season 2 files are 640x480, so each copy was refused.
  - The refusal was remembered only for that episode and only under the job's name. That name was the info-hash, while
    the list shows the version by its folder and file name. So E34 picked the same pack again, as real 1080p (no fallback
    flag), and was refused again.
- **Fix:**
  - The job keeps the name the version had in the list (`pick_name`, from the automatic pick's result).
  - `avoid_names` counts a refusal for the whole season, by that name and by its pack folder (`pack:<folder>`).
  - `deck_picker.is_lower` matches either.
  - The season's next episode therefore takes a real 1080p if one exists, otherwise the best that exists as a fallback.
    The copy is then not refused, and ISSUE-258 remembers the season.
- **Owner's request, mockup only (not coded):** docs/design/quality-choice-mockups.html. It shows one notice per season, a
  choice sheet ("Use the Best · 480p / Choose Another Version / Keep Looking / Always Use the Best for This Show"), a
  versions list with each version's real picture size, and the show page's waiting card. It waits for approval.
- **Retest:** test_season_quality `RefusedPackForTheSeason`.

## ISSUE-265 — AI Upscale said "Starts when nothing is converting" with nothing converting (owner log 0b99a266, build 415) — fixed in code

- **Owner:** "fix AI upscaling … it doesn't start, it says after a conversion but there is no conversion".
- **Cause:** "Starts when nothing is converting" was the page's default line for a waiting copy, whatever held it. The real
  holds were `upscale_queue.may_run`: copies are made only while charging (default on; the log says charging 0) and not
  while the phone is hot (the log says thermal serious). The service writes those reasons only once it reaches the copy,
  and it does not reach it while a video waits to be prepared, so that reason was never written either.
- **Fix:**
  - The service writes "Waits while a video is made ready for Kodi" on the next copy when preparation goes first
    (`upscale_cloud.hold`).
  - The page's default is "Up next".
  - The charger, battery, Low Power Mode and heat reasons were already written by process_one, and now show.
- **The test (measurement) did run:** the AI video model (4x) on a 640x480 episode made 122 pictures in 60 s at 485 ms each,
  about 0.07x real time, with the phone at thermal "serious". The log ends 1.2 min in. A 24-minute SD episode to 4K is
  hours of work, which is why copies are made in the background while charging.
- **Retest:** test_upscale_cloud `RealWaitingReason`.

## ISSUE-266 — DEC-049 coded: ask once per season when the chosen quality does not exist; DEC-050 no cut-off text (2026-11-14) — fixed in code

- **Owner:** approved docs/design/quality-choice-mockups.html ("Yes"). "We need a fully working repair system." On the rig
  renders: "ensure there is no … texts can't be cut off, maybe put that in the policy for mockups".
- **Done (DEC-049):**
  - A fallback pick for an unanswered season is not queued (`elementum_cloud.held_for_choice`). The episode is held, the
    season asks once, and the search is told "held".
  - Board A: one notice, "No real 1080p for season 2 · <show> · the best is 480p (…). Tap to choose.", whose detail page
    offers Choose.
  - Board B and C: the `quality_choice` script and choice sheets. The answer is kept in quality-choices.json:
    - Use the Best, and Always Use the Best: the held episodes go to Repair, the fallback is let through, and the copy is
      not refused (ISSUE-258).
    - Choose Another Version: that version's pack goes first in automatic picks (`deck_picker` `prefer_names`).
    - Keep Looking: nothing downloads, and the season asks again after a day.
  - Board D: the show page's season card "Waiting for your choice" with Choose. Waiting episodes say so instead of
    "Looking for 1080p…".
  - Repair:
    - Several episodes give one start line and one summary, not two lines per episode.
    - A season that waits is not searched.
    - A held episode reads "Waiting for your choice", not "nothing found".
  - A copy refused for its quality records the real size for board C, and is not announced again while its season waits.
- **Done (DEC-050):**
  - The choice sheet has wrapped row forms: the title on up to three lines, the detail on up to two, the row as tall as
    its text.
  - Version names are cleaned, not cut (`quality_choice.short`).
  - Download problems rows wrap a long title onto two or three lines, and a long reason onto two. The fallback reason is
    no longer cut at 60 characters.
  - APPLE-UI-POLICY §4.2 and §7: no "…" or clipped text in pages or mockups.
- **Evidence (desktop Kodi rig, 2026-11-14):** board B, board C (the pack name on three lines, the real-size chip "480p" in
  orange), and Download problems with a three-line film title: nothing cut off. Board D's rig render is pending (no
  Library fixture in this rig).
- **Retest:** test_quality_choice (new, in import-review.yml); test_season_sources
  `test_selected_quality_missing_queues_the_best_available_as_a_fallback` (held first, queued after "Use the Best", end to
  end through the real route).

## ISSUE-267 — No AllDebrid copy or Drive upload ran ("frozen waiting for AllDebrid"); Repair queued the 640x480 "1080p" pack again (owner log b98d5fc2, build 421) — fixed in code

- **Seen:** 21 Naruto S2 episodes "new" for 7 minutes, with no copy lane and nothing logged by the copy loop.
- **Cause 1, the freeze:** the service thread that runs every AllDebrid copy and Drive upload died at start: "cannot import
  name 'tls_context' from 'clouddrive.common.remote.request'". Kodi's own add-on updater had installed
  plugin.googledrive 1.6.13 and script.module.clouddrive.common 1.5.20 from the official repository into
  special://home/addons. Those copies shadow the app's patched 1.6.8 / 1.5.11 (scripts/build_customized_ipa.py
  DRIVE_PATCHES).
- **Fix 1 (`pinned_addons`, run by the service before the copy thread starts):**
  - Kodi's per-add-on "don't update automatically" rule (Addons DB update_rules, rule 1) for the four add-ons the build
    patches: Google Drive, its library, Elementum and Burst.
  - A home copy whose version differs from the bundled one is moved to special://temp/shadowed-addons. Kodi rescans
    (UpdateLocalAddons), and a notice asks for a restart. A home copy of the same version, as in the desktop rig, stays.
  - The copy thread puts the bundled clouddrive first on its path. If `tls_context` is still missing it uses a plain
    certifi one instead of dying.
- **Cause 2, the pack again:** Repair queued all 21 episodes from "Naruto Shippuden (001-500) [Complete Series + Movies
  (1080p)]". The refusals made by build 415 were saved without the version's list name, so ISSUE-264's season-wide match
  had nothing to match.
- **Fix 2:** the first refused copy of a pack holds the season's other unstarted episodes from the same torrent
  (`debrid_drive.hold_pack`), records the real size, and asks once (DEC-049 notice: "the version named 1080p is really
  640×480"). Board B then offers "Use the Best Available". The jobs now carry `pick_name`, so the next pick knows the pack.
- **Retest:** test_pinned_addons (new); test_quality_choice `RefusedPackHoldsItsSeason`.
- **Phone check:** after installing, the log says "automatic updates blocked for …" and "… was moved aside", with one
  "Add-ons put back" notice. After a restart, copies start.

## ISSUE-268 — One message per season request, one per episode only for a single episode (owner, 2026-11-14) — fixed in code

- **Owner:** "ensure it's only one stating the full season needs help, not 23 notifications if there are 23 episodes" and
  "per episode alerts should only appear when I download per episode, and full season alerts need to appear when I do a
  full season".
- **Before:** every download in a season posted its own messages ("AllDebrid is fetching it", "Saved to Google Drive",
  "Couldn't download to Google Drive", "No 1080p version"). A season meant tens of entries. "Saved to Google Drive" did not
  even name the episode.
- **Fix:**
  - A season request tags its downloads with a batch: Build Season (both paths), Repair of several episodes, and the
    quality choice's look-up (it runs Repair).
  - `notices.add(group=…)` merges a message of the same kind and title from the same batch into one unread entry, which
    moves to the top: "Naruto Shippuuden · 21 episodes · straight from AllDebrid…".
  - A single episode (no batch) keeps its own message, which now names the episode ("Naruto Shippuuden · S2 E33").
  - The quality question was already once per season (DEC-049). Repair already gives one start line and one summary.
- **Retest:** test_notices `OnePerSeasonRequest`.

## ISSUE-269 — A stopped download service was silent (owner log b98d5fc2, build 421) — fixed in code

- **Owner:** "it seems frozen waiting for AllDebrid". The copy thread had died at start (ISSUE-267), and nothing said so.
- **Fix:** the service runs drive_uploads under `keep_copying`. If it stops with an error, one notice says "Downloads
  stopped (<reason>). It starts again by itself; if this keeps coming back, share the log." It is merged into one entry
  (ISSUE-268 group), and the service starts again after 30 s, doubling up to 10 min.
- **Also looked at in the same log (no change):**
  - TMDb Helper's "GetDirectory … plugin.video.themoviedb.helper/resources/players/": it checks an optional home folder;
    the bundled copy is used and playback continues.
  - "…discover…with_companies=178464…page=3": the owner's Refresh moved the TMDb rows to page 3, which that studio row
    does not have. The row hides itself for that page (it shows only with items).
- **Retest:** test_pinned_addons `Watchdog`.

## ISSUE-270 — Wi-Fi to cellular deep dive; Library lists and the Drive proxy failed after the add-on restore (owner log 4e5fb2dd, build 424) — fixed in code

- **Owner:** "look what happens when I disconnect from Wi-Fi, ensure the download begins again on cellular, do a deep dive."
- **Wi-Fi to cellular (07:36:32, log):**
  - Copies did not stop. Two lanes were running (Naruto S02E33/E34, made ready while they copy). The piece in flight when
    Wi-Fi went took 46 s (14 MB at 0.30 MB/s) and finished without an error or a retry; system networking moved the
    connection over.
  - On cellular, pieces adapted from 10–16 MB to 1.5–6 MB, at 0.2–2.2 MB/s per lane. The snapshot's link went
    "cellular", link_changed_from "wifi", with copies_waiting_for_network 0 and copy lanes 2 (CELLULAR_LANES).
  - Preparation (conversion reading Drive) waits for Wi-Fi on mobile data by design (ISSUE-232).
  - Nothing to fix in the switch itself.
- **Found:**
  - From 07:35 every Library list refresh (every 10 s) and the Drive proxy failed with "No module named
    'clouddrive.common.remote'". ISSUE-267's restore had moved the repository copy aside while the session still had its
    half-imported clouddrive package and path, so later imports looked in the moved folder.
  - The copy thread itself ran, with the plain tls_context fallback.
- **Fix:** `pinned_addons.use_clouddrive()` is used everywhere clouddrive is loaded (service, drivelibrary.client, the
  Accounts page, elementum_cloud). It drops clouddrive modules loaded from another or a moved folder, removes stale path
  entries, and puts the app's bundled patched copy first. So it works in the same session, before the restart.
- **Retest:** test_pinned_addons; the full import-review list.
- **Next:** the owner's log after reconnecting to Wi-Fi (same session). Check the lanes and piece sizes grow back, and that
  preparation starts again.

## ISSUE-271 — Copies recovered slowly after a Wi-Fi <-> cellular switch (owner logs 4e5fb2dd and 18a4f9c7, build 424) — fixed in code

- **Owner:** "it appears it may already be working now, but it did take a long time; ensure it has a quicker and smoother
  recovery when switching from Wi-Fi to cellular or cellular to Wi-Fi."
- **Seen:**
  - Copies never stopped, but the run kept the old link's plan. The connection was read only when a copy run started, and
    a run holds whole episodes (minutes on mobile data).
  - The piece in flight at the switch hung 46 s.
  - Pieces on cellular started from Wi-Fi sizes and timed out, or started small and took minutes to grow again on Wi-Fi.
  - Back on Wi-Fi one lane ran, still with the cellular plan.
  - The snapshot's copy speed (1.19 MB/s) did not change for four minutes.
- **Fix:**
  - `netwatch` reads the connection every 2 s. A switch counts when the new link is seen twice and is not "no address",
    so a flicker does not restart anything.
  - A copy run that sees the switch ends at the next piece boundary. The upload sessions are saved, so nothing is sent
    again. The next run starts after 1 s, not the 30 s of a pause, with the new link's lane count (CELLULAR_LANES on
    mobile data, the Wi-Fi lane plan learned again, ISSUE-200).
  - `driveupload.LinkMemory`: the piece size and the Drive-confirmed speed that last worked on each link. A copy on a link
    starts there. A link not seen yet starts at 4 MB on cellular and at the framework's size on Wi-Fi. So the first
    pieces after a switch neither time out nor creep up from 1 MB.
  - Diagnostics count only lanes that reported in the last 90 s (`quiet_lanes` for the rest).
- **Not changed:** the one native piece already in flight at the moment Wi-Fi goes cannot be cancelled from Python. It
  ends at its paced deadline (here 46 s) and is then confirmed against Drive, so no bytes are lost.
- **Retest:** test_netwatch (new); test_diagnostics `test_network_summary_says_link_lanes_and_speeds`.
- **Phone check:** turn Wi-Fi off and on during a season copy. The log should say "connection changed to cellular while
  copying: carrying on at once", lanes should change within seconds, and there should be no 20 s piece timeouts after
  the switch.

## ISSUE-272 — Reconnect-to-Wi-Fi review; "[pseudo] 1080p" upscales passed as real 1080p (owner log 8de561f4, build 424) — partly fixed in code

- **Owner:** "here is a log after I have reconnected to Wi-Fi, review it and see what you can improve."
- **Timeline (same session as ISSUE-270/271):**
  - Cellular from 07:36. The copy run noticed Wi-Fi to cellular only at 07:43:19, 7 min late.
  - Wi-Fi came back about 07:45:46. The piece in flight took 68 s (0.18 MB/s), then pieces restarted at 1.8–2 MB and needed
    about 30 s to reach 16–28 MB. The run noticed cellular to Wi-Fi only at 07:49:12, 3.5 min late. Three lanes ran from
    07:49 at 2–11 MB/s each (snapshot 16–27 MB/s).
  - From 07:48 a preparation ("Checking downloaded videos") read Drive at 49 MB/s on the same Wi-Fi, and the copies'
    pieces fell to 0.8–3 MB/s.
  - ISSUE-271 (not in build 424) removes the late detection and the slow regrowth. The in-flight piece at the switch moment
    remains, bounded by its paced deadline.
- **Found:** S02E33–E38 were copied as "[AnimeRG] Naruto Shippuden - 0xx [1080p] [x265] [pseudo]" (1404x1080).
  "pseudo" marks an upscale of the DVD, so it passed the height check while not being real 1080p. E39 then came from
  another release (704x480).
- **Fix:** `deck_picker.UPSCALED_NAME` also matches "pseudo" (as a word) and "Anime4K". Such a version counts as lower than
  the quality it names, so a season with no real 1080p asks (DEC-049) instead of taking an upscale.
- **Also seen, harmless:** TMDb Helper's daily clean-up listing log folders that do not exist yet; the Library list
  errors (64) are ISSUE-270.
- **Open ideas, not done:**
  - Keep one release for a whole season (mixed AnimeRG / Anime Time episodes).
  - Let copies go first while a preparation reads Drive on the same Wi-Fi.
- **Retest:** test_season_quality `test_versions_that_are_not_really_the_chosen_quality_are_left_out`.

## ISSUE-273 — Copy cards choppy, no graph on a copy's sheet, nothing said "getting it ready" (owner screenshots and log 3848afa9, build 424) — fixed in code; circle design in mockup

- **Owner:** "these are super choppy to update, not smooth like the conversion pages"; "have the AllDebrid to Drive look just
  like the conversion tab … a graph of speed and a circle of progression"; "it doesn't show anything about getting things
  ready; ensure all downloads and preparation and everything shows in the status".
- **Seen:**
  - S2 E48/E49/E50 sat at 92/91/94 % with "Waiting for Google Drive · no answer for 1 min".
  - Their sheet showed "Right now —" and no graph.
  - All three were "made ready while it copies" (704x480 HEVC). From 07:53 every Drive piece crawled at 0.03–0.1 MB/s,
    against about 24 MB/s a minute earlier on the same Wi-Fi.
- **Causes:**
  - A copy reports when a piece is confirmed: 6–30 s apart, longer at low speed. Conversions report every second.
  - The transfer history kept one copy ("up"), the shown one, so the other lanes had no graph. The sheet also matched it
    by title, which differs for single-episode jobs.
  - Copies made ready on their way had no words of their own.
- **Fix:**
  - work_state glides a copy card between reports at its measured speed: at most MAX_GLIDE 20 s, never to 100 %.
  - A copy made ready on its way says "Getting it ready for Kodi and AirPlay", and when quiet "Getting it ready · waiting
    for Google Drive · no answer for N min".
  - transfer_history records every fresh copy lane ('up', 'up.<slot>') with its job. The sheet finds the lane by the job
    and draws its graph.
- **Mockup:** docs/design/unified-status-mockups.html, waiting for approval.
  - Board A: one card style for every job, with a progress circle, the step, speed/left or why it waits, and a speed line.
  - Board B: the copy sheet like the conversion sheet, with a large circle and the speed graph.
  - It changes DEC-036 (bars everywhere), so it waits for the owner.
- **Retest:** test_copy_status `Card`, `Graphs`.

## ISSUE-274 — One release per season (owner, from ISSUE-272) — fixed in code

- **Seen:** S2 mixed "[AnimeRG] … [pseudo]" 1404x1080 and "[Anime Time]" 704x480 episodes.
- **Fix:** `debrid_drive.season_names` (the list names of the season's copied episodes) goes with each automatic request.
  `deck_picker.release_group` reads the "[Group]" tag or the scene "-Group". At equal quality a version from the season's
  group goes first; it never wins over a better quality.
- **Retest:** test_copy_status `OneReleasePerSeason`.

## ISSUE-275 — A preparation read Drive at 49 MB/s while copies crawled (owner log 8de561f4 / 3848afa9) — fixed in code

- **Fix:** while an AllDebrid copy lane reported in the last 30 s, prepare_cloud starts no new preparation, except the next
  to watch or one the owner asked for now. Its Up next row says "Starts when the downloads finish". Copies made ready on
  their way are copies, so they are not held.
- **Retest:** test_copy_status `CopiesFirst`.

## ISSUE-276 — Library pages showed different numbers: TV Shows stuck at 28 Naruto episodes with no season 2 while Library status said 84 of 87 ready (owner screenshots and log 8d661d6e, build 424) — investigated; proposal in a new draft PR

- **Root cause of the season 2 gap:** after a repository update replaced the app's patched Google Drive add-on, every TV Shows list refresh failed (`No module named 'clouddrive.common.remote'`, 207 times in 45 min), so Library › TV Shows kept its last good list (28 episodes) while season 2 was copied. Library status uses a second, separate Drive listing (the preparation scan), which kept working. ISSUE-270 (in build 430) fixes the import; nothing told the owner the list was stale.
- **Design cause:** two Drive listings of the same folder and four sets of counting rules (Download problems, show card, show page, Library status' Kept). Details and the proposal (one Library index every screen reads): docs/investigations/library-one-source.md.
- **Step 1 coded (PR #27):** `library_index.py` builds one entry per movie and episode from the Drive listing, preparation jobs, AllDebrid copies, AI Upscale copies and the Don't Show Again list, with one state each (copying, converting, ready, kept, problem, cancelled) and one set of counting rules (`counts(scope)`: whole library, TV, movies, one show, one season). Rules decided once: a failed copy of a video on Drive or copying again is not a problem; a copy saved without a title takes its show from its TMDb id; one entry per video (extra files listed as duplicates). Test: test_library_index (the owner's state from log 8d661d6e: every screen's numbers add up; S1 E6 is not a problem; season 2 grows as it lands).
- **Step 2 coded:** the service keeps `library-index.json` (a background thread rebuilds it when the preparation state, the copies, the AI Upscale queue, the Don't Show Again list or a pending action changes, and at least every 30 s); a change counter in `Window(Home).Property(KodiIOS.LibraryIndex)` lets open pages redraw at once. `library_index.intend` is the one action path: a video the owner deletes, stops, retries or hides shows "Deleting…" / "Stopping…" on every page until the real state takes over. The TV Shows list refresh now records Drive health (ok / "Can't reach Google Drive") in the index for the health line.
- **Step 3a coded:** Library › TV Shows, Movies, the show page, Select and Delete Season read their videos and states from the index (`library_index.show_rows` / `episode_rows` / `movie_rows`, `library_manager.episodes_of`); the saved Drive listing only gives posters, years and TMDb ids. A season being copied shows in its show and grows; the show page's numbers are `counts()`. Test: test_library_index `PagesReadTheIndex` (a stale saved list of 28 season 1 episodes: TV Shows still shows seasons 1 and 2, with Library status' numbers).
- **Step 3b coded:** Download problems keeps its rows and sheet but lists only the problems the index has (`copy_problems.from_index`): a failed copy of a video on Drive or copying again is gone, and a copy saved without a title is named after its show. Library status' "N of M ready" and its Ready / Working / Kept tiles are `library_index.counts` (`library_rows.page_properties(index=…)`). Tests: test_library_index `DownloadProblemsReadTheIndex`, `LibraryStatusReadsTheIndex`.
- **Still to do (DEC-052):** the self-check (Drive vs copies vs preparation), the minute log line with the same numbers, and, after mockups: the health line, season progress on the chips, Undo after Delete, and each page redrawing on the counter. Then a desktop Kodi rig render with one fake library, and an IPA with the owner's OK.
- **Step 4 (no new UI) coded:** every minute the log carries the numbers the screens show (`library: 84 of 87 ready · 3 working (… copying, … converting) · 2 kept · 1 need you · 0 hidden · Drive ok`), and every five minutes a self-check logs duplicate files, copies saved but not on Drive, and preparations of files no longer on Drive (`library_index.summary` / `check`). Test: test_library_index `SelfCheckAndLogLine`.
- **Step 5 (one action path) coded:** Delete (Library pages) and Stop (any copy, from any page that calls `transfer_control.cancel_copy`) now record an intent in the index (`library_index.intend_for`, by Drive id or torrent hash), so every page shows "Deleting…" / "Stopping…" for that video at once; a preparation job the owner chose to forget no longer counts its file as in the library. Test: test_library_index `StopOrDeleteEverywhere`.

## ISSUE-277 — "Couldn't download to Google Drive · The copy to Google Drive stopped: Rick and Morty · S2 E7" while nothing had failed, Download problems showed 0, and E8–E10 never started (owner screenshot and log 27c3ca14, build 430) — fixed in PR #27

- **What happened (log):** Download Season queued Rick and Morty S2 E1–E10 at 08:34. E1–E6 were stored on AllDebrid and were copied by 08:39. E7's version was not: from 08:40 to the end of the log (08:44) it sat at AllDebrid "fetching 0%" (`debrid` statuses `fetching 1, new 3`), and nothing failed in this run (no `failed:` line, the failed count stayed 94).
- **Root cause 1 (the notice):** the notice was "AllDebrid is fetching it · Rick and Morty · S2 E7" (Downloads group, download icon). The notification sheet (`notice_help.RULES`) treated any notice with "AllDebrid" anywhere in its title or text as a failed copy, so it opened as "Couldn't download to Google Drive · The copy to Google Drive stopped". Every "Saved to Google Drive · … straight from AllDebrid" notice opened the same way. Download problems showed 0 because nothing had failed.
- **Root cause 2 (the line):** a torrent AllDebrid is fetching stayed at the head of the copy line (`step` took `jobs[0]`), so E8–E10 waited behind E7. With no peers, AllDebrid keeps a magnet at 0% for up to 72 hours, so it never became a problem anywhere.
- **Root cause 3 (the brain):** the Library index counted it as "Copying to Google Drive · 0%".
- **Fix:**
  - The sheet matches the notice's title. "AllDebrid is fetching …" explains that AllDebrid is downloading it first and that the copy starts by itself. "Saved to Google Drive" is good news. A real failure says "Couldn't copy <video>" ("is waiting" only when AllDebrid is busy or blocked).
  - `debrid_drive.poll_fetching` checks fetching torrents beside the line every 15 s, so the next episode copies meanwhile.
  - A fetch that has not moved for 30 minutes ends failed with "Nobody is sharing this version: AllDebrid got no further than N% in 30 minutes. Pick another version." It sends a real notice, joins Download problems, and the next automatic search leaves that version out.
  - The index says "AllDebrid is fetching it · N%" / "Waiting to copy", and a stalled fetch counts as a problem on every page (Download problems, the show page, the season, Library status).
- **Tests:**
  - test_debrid_drive `FetchingDoesNotHoldTheLine`: E8 starts while E7 fetches; no progress for 30 min ends in `problems()`; progress keeps it going. These failed on the old code.
  - test_notice_log: fetching / saved / failed sheets.
  - test_library_index `StalledFetchIsAProblemEverywhere`.
- **Phone check still needed:** on the next build, a version AllDebrid has to fetch shows "AllDebrid is fetching it · N%". The next episodes copy meanwhile. If it never moves, after 30 min it is in Download problems with the same count on Library status. The minute `library:` log line carries the counts.
- **Not proven from this log:** the 94 older failed copies. Download problems lists a video only when no other version of it is on Drive, copying or hidden, and the log does not carry the phone's copy list. The new build's minute `library:` line (… need you · … hidden) will show whether the count is right.

## ISSUE-278 — AirPlay of Naruto S1 E1: only the sound reached the Roku TV, then "AirPlay couldn't play this · Cannot Complete Action" (owner screenshot and log 33942e4f, build 430, AirPlay r56) — fixed in native source (r57 build pending)

- **Seen (09:00:11–12):** Play on TV › AirPlay with the prepared file of Naruto Shippuuden S1 E1 (H.264 `avc1.640028` and AAC, served as HLS over the file's 23 stored fragments of up to 69.3 s, audio and video muxed together).
  - Every request came from the iPhone itself (AppleCoreMedia), none from the TV, and external playback never came on.
  - The phone's player read 3.4 MB of the first 10.7 MB range, hung up, and stopped "Cannot Complete Action" 1.5 s after start. The native player then logged "problem left to Kodi's card", with no restart.
- **Root cause:** the same receiver shape as ISSUE-124 and ISSUE-138. Roku's streaming specifications do not support muxed audio-and-video fMP4 and want segments under 10 s, and the prepared playlist breaks both. The restart rules missed this case:
  - r36's "sound only" and "player failed" restarts skip any H.264 picture: they were written for HEVC.
  - r41's prepared-playlist restart needs external playback to have come on once (`everExternal`). This time the TV got the sound only, so external playback never came on.
  - So nothing ran, and Kodi showed the card.
- **Fix (`build-airplay.sh`, r57 source):**
  - A prepared file that the TV takes as sound only, or that fails while the TV has only the sound, restarts once, H.264 too.
  - A prepared H.264 picture is kept as it is: it restarts in `KR_COMPAT_SEGMENTED` mode (6 s segments with the audio as its own rendition, the picture copied). This is the stream ISSUE-138 made for Roku's own player, so the phone does no conversion work.
  - Any other codec keeps the H.264 conversion.
  - Log line: "restarting in 6-s segments for this TV (H.264 picture kept as it is)".
- **Tests:**
  - test_play_on_tv_network `test_a_prepared_h264_file_the_tv_turns_down_restarts_in_segments`.
  - test_airplay_remux updated for the one guarded restart path.
  - Host checks only: the Objective-C compiles in the airplay-ios workflow on macOS.
- **Built and pinned (owner OK, 2026-11-14):** r57 was published by airplay-ios run 43622274914. Digest 9a112807…42fbda was checked by download, and the binary carries the new restart notes. Host tests: airplay-remux run 43621764007.
- **Phone check:** AirPlay a prepared H.264 episode to the Roku. The log should show "restarting in 6-s segments", then `/video/` and `/audio/` segment requests from the TV, and the picture on the TV.
- **Not done yet:** remembering that this TV needs segments, so the next start skips the failed first try (about 1.5 s).

## ISSUE-279 — The video controls never went away: a tap outside the buttons did nothing and they never timed out (owner, build 430, log 72b62563) — fixed in code

- **Seen:**
  - 09:03:23–09:03:40: ten taps on the playing video's controls landed on no button and were logged "Click at … in VideoOSD.xml: control 0 (not handled)". The controls stayed.
  - After the last tap they were still up 12 s later, until the owner tapped back.
- **Root cause:**
  - The controls (`player_osd.window`) had nothing under the buttons to take a tap.
  - Kodi only auto-closes its controls when a mouse move opened them, never after a tap.
  - The app's own timer (Settings › Customisation › Video Controls › Hide Controls After, Fuse's `OSD_Timeout`) ships empty, and empty means never.
- **Fix:**
  - A clear full-screen button (id 7100) under every other control closes the controls, as a tap does in Apple's player. Real buttons above it keep their taps, and arrow-key focus never reaches it.
  - Hide Controls After becomes 5 s the first time the controls open (once, `ios_osd_timeout_default`). The shipped skin settings stay as they are: they are pinned by hash.
  - Emptying it later, or setting 0, still means never. While paused or with Continue Watching open, the controls stay, as before. Nothing new is drawn.
- **Tests:** test_customisation `test_tap_anywhere_hides_and_five_seconds_by_default` (plus the updated alarm test); test_portrait skips the clear area in its safe-inset check.
- **Phone check:** while a video plays, tap the picture away from the buttons and the controls hide. Leave them and they hide after 5 s. Paused, they stay.

## ISSUE-280 — Umbrella streams sat at "Getting ready to play… 0%" for about 30 s, then the video appeared (owner screenshots, build 430, log 72b62563) — speed fixed in code; the card's new line waits for mockup approval

- **Seen (Black Clover S02E07, 1.70 GB WEB MKV through AllDebrid):** the open took 32.2 s ("handoff 11.3 s, open 21.0 s"), and 27.8 s the second time. Kodi's own open of the file accounts for 19 s, from `Creating Demuxer` at 09:03:01.5 to the probe at 09:03:20.2, inside FFmpeg's `avformat_open_input`.
- **Root cause (inferred, not measured on the phone):**
  - Kodi reads an Umbrella link itself, over one connection. ISSUE-163 measured AllDebrid at about 0.7 MB/s per connection.
  - An MKV's start (header, tracks, the first clusters for probing) plus a jump to its end (tags and index) is roughly 13 MB of reads and reconnects at that speed: about 19 s. Kodi's FFmpeg already skips attached fonts (roadmap 1B.1).
  - Umbrella's card percentage stops once it has the link, so the card said 0% throughout.
- **Fix (speed):** an Umbrella MKV / AVI / WebM now opens through the service's stream cache (`remote_media`, ISSUE-145/163/259), which until now served only AirPlay.
  - `umbrella_recovery.remember`, which already runs inside Umbrella's AllDebrid unlock, swaps `response['link']` for the cache's 127.0.0.1 address (`remote_media.for_kodi`). The cache reads with four connections at once, and asks for the file's first two 4 MB blocks and its last block the moment the link is known.
  - Fallback: any failure, a missing service or another kind of link leaves Umbrella's link unchanged. Already-patched Umbrella installs need no re-patch.
  - Play on TV translates the cache address back to the real link (`remote_media.original`), so a TV never gets 127.0.0.1, and it shares the same cache instead of reading the file again.
  - The source Kodi reads is released after 120 s with no reads; a TV reading it keeps it alive.
- **Tests:** test_remote_media `KodiPlays` (6) covers: the cache route with start and end asked for; other links unchanged; Play on TV gets the real link and shares the cache; idle release; the Umbrella unlock hands Kodi the cache; cast translation.
- **Card (UI):** `docs/design/stream-opening-mockups.html` board S1 has three honest stages under the bar: getting the link (sliding bar, seconds), opening the video (real MB read of 12 MB), and a slow-source note with the real speed. It waits for the owner's approval before code.
- **Phone check:** an Umbrella MKV opens in a few seconds rather than about 30. The `open timing … via umbrella` line shows the new open time. Play on TV of the same episode still works.
- **Card coded (board S1, owner-approved 2026-11-14):**
  - `umbrella_ready.stage` writes IOSReady.Line / Right / Fill / Slow every quarter second from two sources: the unlocked link (`KodiIOS.UmbrellaRenewal`) and the stream cache's counts (`remote_media` stats now include `kodi`, `cached_blocks`, `block_size`).
  - `pages.umbrella_ready` shows the line. The bar fills by Fill or slides, and Umbrella's own percent stays the fallback.
  - Test: test_pages `OpeningStages` (3).
  - Desktop Kodi rig render of stages a, b and c: matches the boards, no cut-off text (screenshots kept out of Git). Phone check pending.

**Delivery (owner OK, 2026-11-14):** IPA build-442 was built from f1d6447 (import-review run 43623141308) and carries ISSUE-276 to 280 and AirPlay r57. It was downloaded and checked: sha256 982d4a24…4ed7dbb, the zip is valid, and the framework carries the r57 restart note. The library index, poll_fetching, the for_kodi route, the tap-to-hide area and the stage line are all inside. Phone checks are pending for every item.

## ISSUE-281 — Umbrella stream stuck at "Opening the video · 0 of 12 MB", then a crash on Resume (owner, build 442; ISSUE-280 regression) — fixed in code; crash log asked for

- **Seen:** an Umbrella episode never opened; the opening card stayed at "0 of 12 MB". Pressing Resume crashed the app.
  Log 6cf2a4c5 starts after the crash, so it does not hold the crash itself.
- **Cause (from the code and log 6cf2a4c5):**
  - `remote_media.start` runs inside `drive_uploads` before the ISSUE-282 NameError. Every watchdog restart (30 s, 60 s,
    120 s … 600 s) made a new cache and moved the Home property to it.
  - Umbrella's unlock (`for_kodi`) could hand Kodi an address on one cache while the opening card (`umbrella_ready`, reading
    the property's stats) counted another, empty one: "0 of 12 MB" for good.
  - A later Resume reopened an address whose cache was no longer the one in charge.
  - `for_kodi` also handed Kodi the cache before knowing the link answered at all.
- **Fix:**
  - `remote_media.start` keeps one cache per service run (`_BROKER`). A restarted Drive loop reuses it and points the
    property back at it.
  - `for_kodi` gives Kodi the cache only once the cache knows the file's size (the link answered) within FIRST_ANSWER = 5 s.
    Otherwise Kodi gets the real link, as before ISSUE-280, and the cache lets the source go (`drop`).
  - The stats name their source by a fingerprint (`source_id`), never the private id.
  - With ISSUE-282 fixed, the restarts themselves stop.
- **Asked for:** the crashed session's log (kodi.old.log), to confirm the crash's own cause.
- **Test:** test_stream_fallback (new: the cache used once the link answered; the real link and `drop` when it does not;
  one cache per run; no private id in the stats); test_remote_media (52) still passes.

## ISSUE-282 — "Kodi iOS Drive: downloads stopped (NameError); starting again in 30/60/120 s" from startup (owner log 6cf2a4c5, build 442) — fixed in code

- **Seen:** from 10:29:55 the service's Drive loop stopped at once on every start, and the ISSUE-269 watchdog restarted it.
  The log gave only the error's type.
- **Cause:** PR #27 (DEC-052, library index step 2) starts `library_index.publish` inside `drive_uploads` with
  `set_property=window.setProperty`. `window` is a name of `run()`, not of `drive_uploads` (which calls the Home window
  `home`, a path, and has `xbmcgui`). So `drive_uploads` raised NameError right after the Library lists thread started.
  Nothing after it ran: no AllDebrid copies, no Drive uploads, no preparation, and the library index never published.
- **Fix:**
  - `xbmcgui.Window(10000).setProperty`.
  - The watchdog logs the message too ("downloads stopped (NameError: name 'window' is not defined)"), redacted, 200
    characters.
  - Two latent undefined names in `library_tools_page` (`u` in `_card_row` / `_arrow`) are fixed as well.
- **Test:** test_undefined_names (new; symtable over the service, the page scripts and every library module: a function
  may only use its own, an enclosing function's, the module's or a builtin name). It reports `drive_uploads uses window`
  on the old code.
- **Also:** test_library_tools `test_failures_are_noted_where_jobs_fail` expects 4 failure records in debrid_drive. PR #27
  added one for jobs that end while AllDebrid fetches, and the test still said 3, so the import-review list failed on
  this branch before this change.

## ISSUE-283 — Video controls hide after 3 s, not 5 (owner, build 442) — fixed in code

- **Owner:** the controls should hide after 3 s. They still stay up while paused (confirmed working on build 442).
- **Fix:** `player_osd.DEFAULT_TIMEOUT` is 3. A second one-time step (`ios_osd_timeout_3`) moves installs that got the earlier
  5 s default (ISSUE-279) to 3 s. A value the owner sets later, 5 included, is kept. `ARM_WHEN` still waits while paused.
- **Test:** test_customisation `test_tap_anywhere_hides_and_five_seconds_by_default` (the first default is 3, the 5 to 3 move
  happens once, paused keeps them).

## ISSUE-284 — "Remove From Continue Watching" did nothing (owner, build 442) — fixed in code

- **Cause:** the long-press entry (`plugin.video.kodi.ios.watch` `continue_hide`) recorded the title as removed and ran
  `Container.Refresh`. That reloads only the page's own list, never a row of the Home, Movies or TV hubs, so the row kept
  showing the title until the app reloaded it for some other reason.
- **Fix:**
  - The rows' path carries `&stamp=$INFO[Window(Home).Property(KodiIOS.ContinueStamp)]` (`portrait.CONTINUE_STAMP`).
  - A removal sets that property, so Kodi loads every Continue Watching row again at once.
  - A library item (a downloaded movie or episode, key `file:…`) also has its resume point in Kodi cleared
    (`VideoLibrary.SetMovieDetails` / `SetEpisodeDetails`, resume 0), so Kodi's own in-progress lists drop it.
  - A phone title (Umbrella / Elementum / TMDb) keeps its saved position: owner, 2026-11-13, "don't make it erase the
    progress … if I watch it again it can show back up". It stays off the rows until it is played again.
- **Test:** test_watch_continue `RemoveFromContinue`; test_portrait `test_continue_watching_leads_each_hub` (the stamp is in
  the row's path).
- **Retest (follow-up):** test_listing_cache `test_a_rows_address_cannot_change_when_the_home_tab_is_shown_again`
  failed on the stamp (it reads `Window(Home)`). The stamp changes only when a title is removed, never on a tab return,
  so the test now ignores exactly `portrait.CONTINUE_STAMP` and still rejects any other window info in a row address.

## ISSUE-285 — "AllDebrid … RuntimeError; trying it again after the others" named no cause (owner, build 442) — logging fixed; cause waits for the next log

- **Cause of the blind spot:** `debrid_drive` logged only the error's type (`RuntimeError`) when a copy was queued for a
  retry. A RuntimeError there can be any of eight things (Drive upload start / upload HTTP status, Drive did not confirm
  the upload, the download stopped before the end, an invalid receipt or confirmed position, the refreshed download is
  a different file, Drive has a different size). Log 6cf2a4c5 was not available in this session, so the cause could not
  be read from it.
- **Fix:** the retry line now names the episode (`episode_label`) and the error's own words, redacted
  (`diagnostics.redact`: links, keys, magnets) and cut at 160 characters (`debrid_drive._said`). The startup line of
  ISSUE-282 does the same for `keep_copying`.
- **Next:** the owner's next log after a retry shows which one it is; the fix follows in its own entry.
- **Test:** test_build442_logs (the retry line carries `_said(error)`; `_said` keeps the words and removes a link).

## ISSUE-286 — Deleting the "Unnamed download" did nothing (owner, build 442) — fixed in code

- **Cause:** two parts.
  - A video that is only an AllDebrid copy or problem (no Drive file) showed "Remove from Library…" on its sheet
    (`library_manager.fill_item`), but its action was empty, so the tap closed nothing and changed nothing. Delete
    Season and Select only passed videos with a Drive id, so they left these behind too.
  - `debrid_drive.clear_failed` removed only the failure Download problems shows. An older failed version of the same
    video then became the latest, so the problem came back.
- **Fix:**
  - `library_index.remove(profile, keys)` is the one path for videos not on Drive: a copy that ended leaves with every
    failed version (`clear_failed(..., whole_video=True)`), and a running copy is stopped (`transfer_control.cancel_copy`).
    "Deleting…" shows on every page at once (`intend`), and the index is rebuilt.
  - The item sheet's "Remove from Library…" (problem) and new "Stop and Remove…" (copying) call it after a confirmation.
    Delete Season also removes the season's copies and problems that are not on Drive.
  - Videos on Drive keep the existing Delete (Drive's Trash).
- **Test:** test_library_remove (two failed versions of an untitled episode both go; a running copy is stopped; a Drive
  video is untouched; the sheet and Delete Season use the path). The test fails with `whole_video=False`.

## ISSUE-288 — AI Upscale did not list Naruto season 2 (owner, build 442) — fixed in code

- **Cause:** the AI Upscale page (`upscale_page.library`) and its copy planner (`upscale_queue.plan`) read only the
  preparation queue's finished jobs (`status == 'done'`). A video that was never prepared (it played as it was), was kept
  as it is, or whose job was superseded never appeared, while Library (library_index) showed it.
- **Fix:** `upscale_page.jobs_from_index(index, prep)` turns every video in library_index that is on Drive and plays
  (ready or kept) into a finished job: its own probe when it has one, otherwise the size from the quality in its name
  (480p, 576p, 720p, 1080p). A video of unknown size is left out. `upscale_cloud.planning_state` feeds it to both the
  page (`upscale_settings.model`) and the service's planner, falling back to the queue before the first index exists.
  Videos that were never prepared get a copy only when the owner chooses a size on their show's page, never from
  "Upscale new downloads" (ISSUE-245: "I want full control").
- **Test:** test_upscale_from_index (season 2 episodes without a finished job are listed; unknown size and converting are
  not; never-prepared videos wait for the owner; service and page share the path).

## ISSUE-289 — "Trakt connected" and "Elementum daemon has started" filled Notifications at every start (owner, build 442) — fixed in code

- **Request:** owner, 2026-11-14: "hide these notifications permanently; the only time it should appear is if it doesn't
  start or there is an error with Trakt/Elementum, because it's a given that Elementum will start and Trakt will start
  every time".
- **Cause:** Kodi's own pop-ups (`toasts.jsonl`) are all recorded (`notices.ingest`), so each start added the two
  successes again (twice after a restart).
- **Fix:** `notices.routine(item)` marks a Trakt connected/authorised/signed-in or Elementum started/running notice
  that is not a problem and has no trouble words (failed, error, could not, stopped, refused, timed out, not started).
  `notices.add` does not record it, and `notices.load` drops ones already saved, so they leave the page and the unread
  count at once. A failure still shows.
- **Test:** test_routine_notices (starts dropped, failures kept, old saved ones disappear).

## ISSUE-290 — Notification centre: a lot of grey space, cut-off text (owner, build 442) — fixed in code (C1, approved)

- **Request:** owner screenshot, 2026-11-14: "there is a lot of grey open space, can be cleaner … the notifications
  themselves look good but the grey space and everything just looks poor". C1 in `docs/design/build442-mockups.html`
  approved the same day ("i love the mock, code it").
- **Cause:** every message row was a fixed 236-unit block: a 97-unit tile, the title, then the text pinned at y=138
  whatever the title's length, so a one-line title left a grey band and a long text was clipped ("stopped (name
  'window' is not"). Repeated notices took a row each. The Fix capsule took the text's width.
- **Fix (`notifications_skin.py`, `notifications.py`):**
  - A message row is stacked from parts the page's grouplist lays out: the title part (1, 2 or 3 lines, `msg.N.tl`),
    the text part (1 to 4 lines, `msg.N.ll`), a Fix part, and an end part. `notifications_skin.lines` counts the
    lines conservatively (whole words, a few characters short of the real width), so a row can be a little tall but
    text is never cut (DEC-050).
  - 30 pt tiles, the time on the right with the unread dot before it, "Fix ›" as a blue text action under the text.
  - The same notice again (kind, title, text) folds into one row with a "×N" chip (`notifications.fold`).
  - TODAY and EARLIER are separate grouped cards (first/last per section).
  - Running now is one grouped card of 64 pt rows: poster, title, line and a progress ring (ring_00..20).
  - One tap area per row reaches under its parts (each part has no button of its own).
- **Retest:** desktop Kodi rig (Kodi 21.3, synthetic notices with a 168-character text, a two-line title, a repeat
  and an old notice): rows sized to their content, corners round per card, nothing cut. Rig evidence, not the phone.
  Two faults found on the rig and fixed before commit: `!(…)` is not a Kodi condition (Kodi uses `![…]`), so the
  square background covered the rounded one; and a one-line title's header is shorter than its tile, so the tile is
  drawn by the following part.
- **Unlike the mockup:** the unread dot sits before the time, not after the title (Kodi cannot place an image after
  wrapped text). A two- or three-line title shows its "×N" under the time.
- **Test:** test_notification_centre_c1 (line counting, every height has its part, no `!(` and no "…" in the window,
  folding, sections and per-section positions).

## ISSUE-291 — A row's title opens the row as a poster grid (owner, build 442) — done in code

- **Request:** owner, build 442 screenshots: "when I tap these bars it opens a grid view of the shows with the meta art
  only, like how downloaded movies and TV shows work; apply this to all rows".
- **Cause:** the title above each row ("Trending Movies ›") was a label; the chevron promised a page that did not exist.
- **Fix:** `portrait.title_tap` lays a 128-unit (44 pt+) borderless button over every row's title on Home, Movies and
  TV (`row()`, ids 5701+). It runs `titled_page`, the same action as Library › Movies: the Videos window with the
  poster grid, titled with the row's name, showing the row's own list. A 1-unit group, so the page's layout is unchanged.
- **Retest:** desktop Kodi rig, a real pointer tap on "Netflix Originals ›" on Home: the grid opened with the row's
  titles and the heading "Netflix Originals". Rig evidence, not the phone. (SendClick from a script did not reach it; a
  pointer tap did.)
- **Test:** test_row_title_grid.

## ISSUE-292 — Library status still showed the big "Working on now" card and thick copy cards (owner, build 442; DEC-051) — board A coded

- **Request:** owner, build 442: "the agent didn't update Library status to make AllDebrid downloads look like the
  others". DEC-051 board A round 2 (unified-status-mockups.html), approved 2026-11-14.
- **Cause:** DEC-051 was approved but not coded: the conversion had its 398-unit card, each AllDebrid copy its own
  231-unit card with a bar, and the extra lanes their own cards. The subtitle line was also cut ("checked just n…").
- **Fix (`library_page.py`, `library_status.py`):**
  - The summary card moves to the top. Then one grouped card "WORKING NOW · N" with one slim row per running job (the
    conversion, each extra lane, each AllDebrid copy; `RUN_SLOTS`): a 34 pt ring with the percentage, the title, one
    status line (step · speed · time left; orange when it waits), the speed line for the conversion. About 47 pt a row;
    a long title or status grows the row to two lines instead of cutting it (`k.tl` / `k.sl`, DEC-050).
  - The tap targets stay (WORK / WORK+100, LANE+n, 9310+n), so each row opens the sheet it opened before.
  - Up next and Kept rows are slim too (126 units). The subtitle under the title wraps.
  - `library_status.slim_rows` builds the rows' properties (ring, number, status, first/mid/last, the heading).
- **Not yet:** board B (a copy's sheet like the conversion sheet). The copy rows open their existing sheet.
- **Retest:** desktop Kodi rig, scenario `lanes`: three running rows in one card, Up next and Kept slim, nothing cut.
  Rig evidence, not the phone.
- **Test:** test_slim_status; test_library_status `test_the_rows_are_drawn` now looks for the WORKING NOW heading.
- **Follow-up (owner screenshot of the rig render: "no graph on the bottom 2 and no time, they should all look like the
  first one; uneven spacing"):** every row now has the same parts. Its speed line comes from the service's history for
  that title (transfer_history) or from the speeds the page has seen for the row (`sparks`). Its time left is the
  job's own estimate or, without one, worked out from how fast its percentage moves (`with_eta`, after 10 s). Each copy
  row is matched to its model job by title for speed and time. Line counts now come from the text's estimated width in
  Inter (`notifications_skin.lines_in`), not a character count, so a one-line status is never given two lines (that was
  the uneven first row). Retest on the rig: three even rows, a speed line on each. The rig's lanes scenario keeps the
  lanes' percentages fixed, so their time left could not show there; test_slim_status covers the estimate.

## ISSUE-293 — Queue and Notifications bypassed the shared library record — fixed in backend

- **Request:** Build 442 item 15: Rick and Morty season 3 must agree in Library status, Transfers and Running now.
- **Cause:** work-state independently inferred membership and titles from lane/preparation snapshots; a quiet or missing
  worker report hid indexed videos. The ISSUE-282 NameError previously prevented the index publisher starting at all.
- **Fix:** library_index decides video membership, titles and counts; work_state attaches worker telemetry by identity.
  All three consumers use that projection; missing measurements leave the video queued. Ready/problems cannot reappear
  as active transfers. Pending cancellations are applied to the index. Its publisher refreshes on every service pass,
  survives a failed pass and updates KodiIOS.LibraryIndex only on a visible change. Concurrent writes use unique temp files.
- **Retest:** The supplied current build-442 log has 12 repeated NameError restarts, no library summaries and no upload
  piece timings (raw log retained outside Git). A four-video fixture (copying, converting, problem, ready) agrees across all consumers; missing telemetry and
  transient publisher failure are covered. Host checks do not establish device behaviour; owner retest remains pending.
- **Test:** scripts/test_queue_index.py; updated publisher fixture in test_work_state.py; check_project and every test
  listed in import-review.yml run before commit.


## ISSUE-294 — Upload speed omitted first pieces and mixed lane/total rates; graphs arrived in bursts — fixed in backend

- **Request:** Build 442 item 8: actual per-lane rolling MB/s, regular history, total, ETA and progress-ring data.
- **Cause:** Rate marks started after the first acknowledgement, and the primary lane's rate was overwritten with a sum.
  History saved every five seconds, independent of the shared work model. An index reader could briefly retain a completed
  job until the next service pass (caught by the full-suite queue visibility test during ISSUE-293 validation).
- **Fix:** driveupload emits acknowledged bytes and measured request duration for the first, intermediate and final pieces.
  Native rates use the very timings printed by the native piece log; partial/recovered acknowledgements cannot multiply
  the bytes just sent. Each copier lane keeps a time-weighted rolling rate. Ready-on-copy uses Sink upload statistics,
  never its film percentage as byte speed. Phone uploads carry the same measurements. Work state samples measured rates
  once per second (60 samples per lane and total); paused/stale work becomes zero, and job changes reset lane history.
  Transfers and copy detail graphs can read these points directly. Index input fingerprints make current() reflect a
  newly finished job without waiting for the service. The first piece is also included in lane-count learning.
- **Retest:** Deterministic 32 MiB / 8 s native pieces report 4 MiB/s including the final piece; two lanes at 2 and 3 MiB/s
  total 5, with independent graphs. 70 ticks retain 60 one-second points, preserve confirmed bytes and expire stale speed.
  The supplied build-442 log has no piece timings because startup keeps failing; it cannot establish actual bandwidth.
  Code already permits six lanes (starts at three, learns gains), native pieces up to 32 MiB, with lower cellular/playback
  limits. No evidence justifies increasing these caps. The clearly wrong aggregation/first-piece accounting is fixed;
  native/framework/network limits still require a post-fix device log.
- **Test:** scripts/test_upload_speed.py; test_season_sources queue visibility; check_project and all workflow-listed tests
  before commit. Host validation only; device throughput and rendering remain unverified.


## ISSUE-295 — Subtitle tracks could belong to another episode or fail the video's timing — filtered in backend

- **Request:** Build 442 item 6: reject clear subtitle mismatches, rank the rest, select the best and expose short reasons.
- **Cause:** Streams were shown by language only; downloads were ranked by release words and installed without checking
  cues. A ZIP containing one subtitle from the wrong episode bypassed the episode check. No playback-start matcher ran.
- **Fix:** A pure scorer reads SRT/VTT/ASS/SSA/MicroDVD and VobSub IDX timestamps, checks duration bounds, distant first/last
  cues, empty/short tracks (forced tracks exempt), filename/declared/preferred language, episode/absolute numbering and
  strong supplied/measured timing offsets. Ambiguous offsets do not prove mismatch. Tracks are ranked and clear mismatches
  cannot be installed. The downloader tries up to five candidates, validating before setSubtitles. A playback-start
  monitor automatically prefers the best allowed stream, preserves Off/current ties and later manual choices. Rows and
  KodiIOS.SubtitleMatches expose score/rejection/reason/timing evidence; no menu layout changed.
- **Retest:** Sixteen host cases include wrong-episode ZIP, bounds, formats, offset, language, forced captions, short/empty,
  conservative movie filenames, actual controller rejection/fallback, and the service adapter selecting the best stream.
  Important boundary: Kodi's Python/native probe currently exports embedded subtitle counts/names/languages, not DVD cue
  packets or speech timing. Such tracks say “Timing not checked”; their speech/timing cannot be verified in Python here.
  The scorer can use cue/speech intervals when supplied. Naruto DVD speech alignment still needs device/native evidence;
  no claim that text/speech recognition or an unavailable native cue API was implemented.
- **Test:** scripts/test_subtitle_match.py; existing test_track_menu, test_subtitle_sources and test_undefined_names;
  check_project and all workflow-listed tests before commit. Host checks only, owner playback retest pending.


## ISSUE-296 — Data for folded notifications, timed steps and live season-quality coverage — implemented without layouts

- **Request:** C1 identical-notice folding and 2/3-line data; N2 up to three timed steps; Q2 per-quality episode coverage
  as answers arrive, without sample-episode wording or any sheet/menu layout change.
- **Cause:** Raw notices had no reusable list/detail projection or retained lifecycle times. The quality sheet reported
  start/middle/end sample episodes and only a found/not-found flag; that was not whole-season coverage.
- **Fix:** notice_help.folded / notice_models.fold combine exact kind/title/text matches, preserve member IDs/unread state,
  count notice occurrences (not a stored season's episode count), and expose lines=2/3 from text length. A separate bounded
  runtime sidecar records copy-start/problem/retry/ready steps, folding starts across a season's concurrent episodes/files;
  notice_help.detail_model exposes timeline with actual time, colour_kind, kind and text. No notices.py routines changed.
  The Build Season check now scans every remaining episode once, reuses those answers for the build, and publishes exact
  found/total/checked/pending/unknown counts per quality plus checking_qualities. Empty/error responses stay unknown,
  never proof of absence; incomplete checks do not disable a quality. Sample-episode wording/helpers were removed.
- **Retest:** Exact-repeat folding with an existing episode count, immutable inputs, line count, timed-step reload/cap,
  pack-file identity, single-episode lookup, the real copier retry producer, partial/failed quality replies, and the real
  season builder publishing before completion all pass. Existing season sheet/source tests pass. UI binding and visual
  behaviour belong to the UI agent; this entry makes no rendering/device claim.
- **Test:** scripts/test_notice_season_data.py (seven cases), updated test_season_sheet, check_project and every listed
  import-review test before commit.


## ISSUE-297 — Permanent copy failures retried unchanged files — stopped and sent to Download problems

- **Request:** Follow up ISSUE-285: audit every RuntimeError in debrid_drive, driveupload and debrid_ready; stop retries
  that cannot repair a changed source, wrong size or invalid result, and explain the problem.
- **Cause:** Generic RuntimeErrors all entered the inline/later retry budgets. Permanent source/receipt/position failures
  were treated like connection failures; a main failure could be overwritten as done. Legacy phone uploads also retried
  the same unchanged file on each service pass. HTTP 403 was ambiguous without inspecting its reason code.
- **Fix:** copy_errors distinguishes permanent identity/integrity/access/input failures from transient network/rate/server
  and expired-session failures. Drive renews a refused access token once before a terminal refusal. All upload paths
  validate final receipts and confirmed positions. Permanent workers stop before inline retry, retain a clear reason,
  notify/history once, and expose a Download problem; companion failures stay isolated and completed companions still
  get their completion callback. Saved known permanent failures retire without another copy/unlock call. Terminal notice
  details keep the real reason and no longer offer an unhelpful Retry now.
  An explicitly rejected Drive ID stays a problem even when listed on Drive; a separate valid duplicate still wins.
  Phone uploads retain a failure fingerprint and mirror a source=phone failed job into the same index/problems record;
  automatic passes skip that unchanged file. A changed fingerprint or explicit manual retry clears the block/session;
  synthetic phone hashes are never submitted to AllDebrid. Failure/retry handling never deletes phone media.
- **Retest:** Changed source/size, native/buffered/resumed receipt/position, HDR verification, permission/quota errors,
  transient 403/429/5xx, expired sessions, token refresh, persisted errors, companion isolation and phone repeated-pass /
  fingerprint/manual-retry/index consistency cases pass. Remaining raw RuntimeErrors are recoverable metadata wait,
  premature source EOF and an upload not yet confirmed. The supplied private log has no RuntimeError or piece lines;
  it cannot identify the owner's original individual failure. Host checks do not prove device recovery.
- **Test:** scripts/test_terminal_copy_errors.py (26 cases); updated test_debrid_drive, test_drive_upload and
  test_library_tools fixtures; check_project and every workflow-listed test before commit.

## ISSUE-298 — Review of the PR #30 backend (Agent C, host review of 2cd5cdd): four fixes — fixed in code

- **Sign-out retired the whole copy queue.**
  - Cause: `copy_errors` treated "Sign in to Google Drive", folder access (401/403) and a full Drive as permanent. `debrid_drive` then failed every queued copy for good, which contradicts the Sign-in notice ("copies wait until you sign in").
  - Fix: `copy_errors.needs_owner()`. AllDebrid copies keep their place and wait 10 min between tries, with no try counted. Phone uploads still record the file's own problem row, so one file never holds up the others.
- **A blanket HTTP 4xx rule.**
  - Cause: any saved error text containing "http 4xx" retired the copy, including source/AllDebrid texts.
  - Fix: the rule now applies only to Google Drive's own answers.
- **The subtitle filter switched subtitles off.**
  - Cause: when no track was usable (all rejected), `PlaybackMatcher` selected Off.
  - Fix: subtitles now stay as they are. The reasons are still published.
- **Controls timer, first open after an update.**
  - Cause: Kodi evaluates all onload conditions first, so the open that set or moved the timer armed the old value (none, or 5 s).
  - Fix: that open is re-armed with a literal 00:03.
- **Tests:**
  - test_terminal_copy_errors: `needs_owner` cases, Drive-only 4xx, `test_signed_out_copy_waits_for_the_owner_and_keeps_its_place`.
  - test_subtitle_match: `test_no_usable_track_never_turns_subtitles_off`.
  - test_customisation: FIRST_ARM.
- **Handed to Agent A:** the reviewer's other high finding, the Umbrella source closed after 120 s of pause (the Resume crash, ISSUE-281).

## ISSUE-299 — Continue Watching did nothing for an Umbrella stream; the row only showed downloaded titles (owner, build 442, log beee3eba) — fixed in code

- **Seen (13:18:04 and 13:18:09):**
  - Two taps on Black Clover S2 E7 from Continue Watching. Each time: "watch: completed-copy check failed: SignedOut", and the menu stopped. Google Drive's sign-in had expired.
  - A fresh Umbrella play (13:18:37) reached the source card, but Umbrella had not handed the link to Kodi when the owner cancelled 15 s later. That is part of the stream fix (ISSUE-281/280 follow-up).
- **Cause:** `ios_watch_dialog.choose_player` stopped on any failed completed-copy check, so that a download would never start a second time. That also stopped every stream whenever Drive was signed out.
  - The row lists only titles with a saved position above 0. A stream that never starts never gets one, which is why only downloaded titles showed.
- **Fix:**
  - A failed check now carries on without a copy. Only Elementum (a real download) still stops with the old message.
  - `portrait.progress_tracker` logs one line per playback: "continue watching: following episode · umbrella", or "nothing recorded for this video". The next log shows what the row follows.
- **Tests:**
  - test_continue_downloads: `test_lookup_error_lets_a_stream_carry_on` (replaces the old stop-on-any-error test), `SignedOutDriveDoesNotBlockStreams`, and Elementum still stopping.
  - test_playback_retention: `ContinueWatchingSaysWhatItFollows`.
- **Also for the owner:** sign in to Google Drive again (Settings › Accounts). Copies wait for it (ISSUE-298).

## ISSUE-287 — The activity pill and its sheet are removed (owner, build 442: "I use Library status or the notification tray") — done in code

- **Owner decision (2026-11-14):** remove the activity pill and its sheet entirely.
- **Removed:**
  - `activity.py`, `activity_skin.py`, `activity_page.py` and the service loop that read Kodi's background box every half second.
  - The pill windows (Custom_1187_Activity.xml, portrait and landscape) and the sheet (IOSActivity.xml).
  - The pill's tap area injected into every page.
  - The start-up box that fed the pill ("Getting things ready").
  - The add-on settings category "activity".
  - Existing installs: `portrait.write` deletes the old pill windows.
- **Kept (moved to `skin_textures.py`):**
  - The ring_00–ring_20 textures (Notifications, Library status).
  - sheet_bg and row_only/first/last.
  - Kodi's background progress box drawn invisible (otherwise Kodi's own box would show again).
  - The fonts p_pill and p_pill_s (Notifications).
- **Kept (new `background_box.py`):** Elementum Burst's error lines in that box still reach Notifications, once per appearance. It looks every 2 s while nothing shows (the pill's loop looked every 0.5–1.5 s).
- **More menu:** "Transfers" (which opened the pill's sheet) is now "Library status".
- **Tests:**
  - test_skin_textures (new): textures and hidden box generated, no pill anywhere, old windows deleted, Burst error reported once, service wiring.
  - test_polling_loops (Burst watcher wake-ups), test_library_status, test_notice_log, test_speed_fixes (updated).
- **Phone check:**
  - No pill on any page, nothing where it used to be.
  - Kodi's own grey progress box never appears.
  - More › Library status opens Library status.
  - A Burst error still shows in Notifications.

## ISSUE-281 (continued) — No Umbrella stream played in build 442; Resume after a pause crashed — fixed in code

- **Owner, build 442:** no Umbrella stream plays, either fresh or from Continue Watching. Log beee3eba: the source card showed for 15 s with no hand-off to Kodi.
- **Fix 1:** the stream cache route for Kodi's own player (ISSUE-280) is off: `remote_media.KODI_PLAYBACK=False`. Kodi reads the AllDebrid link itself, as in build 430, so Umbrella's unlock no longer waits on the cache. Play on TV still uses the cache. The route can come back once it is proven on the phone.
- **Fix 2:** the broker never closes a source that is still Kodi's playing file, paused or not, up to 30 min with no read. Before, it closed it after 120 s with no read, so Resume met a dead 127.0.0.1 address (found by the PR #30 review).
- **Tests:** test_remote_media `test_the_route_is_off_by_default` and `test_a_paused_source_survives_while_kodi_has_it_open`. The ISSUE-280 route tests still run with the route switched on.

## ISSUE-300 — A resumed Umbrella episode took 23.5 s to open (owner, build 466, log 074adcd9) — fixed in code; rig-measured

- **Seen:** Continue Watching › Black Clover S2 E7: "open timing: 23.5 s via umbrella (handoff 3.2 s, open 20.2 s)". The hand-off was already quick; the 20 s was Kodi opening the MKV over one AllDebrid connection.
- **Cause (desktop Kodi rig, a local server at 0.7 MB/s per connection with 0.4 s per request):**
  - A plain MKV opened in 2.2 s. The same MKV with 20 MB of attached fonts, as Crunchyroll WEB releases carry, took 29 s.
  - Kodi read it in one sequential pass from byte 0, through all the font data, over one connection.
- **Fix:**
  - The stream cache route is back on (`remote_media.KODI_PLAYBACK=True`). It was switched off for build 466 because of the build-442 failure, which came from the ISSUE-282 restart loop (a new cache on every restart, with Kodi pointed at an old one); that loop is fixed.
  - The ISSUE-281 fallback was effectively always taken: it waited for the file's size, which was only known after the whole first 4 MB block (~6 s at 0.7 MB/s, more than its 5 s limit). The size now comes from the link's first answer (`Foreground.answered_size`), so the cache is used and the fallback is kept for a link that truly doesn't answer.
- **Rig result (`for_kodi` end to end, same file and speed):** hand-off 0.5 s, then Kodi's open 7.3 s, against 29 s direct. The cache read the start with four connections at once.
- **Tests:** test_remote_media `test_the_route_is_on_by_default` and `test_size_is_known_from_the_first_answer`; test_stream_fallback is unchanged and passes.
- **Phone check:** the `open timing … via umbrella` line for a resume, expected about 5–8 s instead of 20 s.

## ISSUE-301 — Refresh Library read every video one by one (owner, build 466, log 074adcd9: "the scan was a little slow") — resolved (owner log 181477d9, build 486)

- **Confirmed (build 486, log 181477d9):** Library status › Refresh: lists refreshed from Drive in 5.3 s (20:15:31.5 tap,
  20:15:36.9 done); only three videos were read again, each with its reason: Rick and Morty S1 E5 (repack), Iron Man
  (never checked), Fall 2 Deadpoint (repack). The build-466 slowness was the first Refresh after the library came back.

- **Seen:** 49 "preparation: compatible video kept unchanged" lines from 13:46:58 to 13:54:39, about 9.4 s per video, one at a time.
- **Code:** plain Refresh (`request_check(inspect=True)`) already skips a video whose last check was good and whose Drive file is the same (ISSUE-247, `settled`); only Check Every Video reads them all. Nothing in these checks changed since build 442 (INSPECT_VERSION 1).
- **Likely cause:** this was the first Refresh after the library came back from Drive, so no video had a settled check yet and all were read once. The log did not say why each video was opened.
- **Fix:** each re-read now logs its reason: never checked, last check failed, changed on Drive, checks updated, audit, repack, blocked, kept, not ready, or Check Every Video (`prepare_downloads.reread_reason`). The next Refresh shows whether anything is read again without a reason to.
- **Not done:** reading several videos at once. The native prober is shared with the converter (`inspection_deferred`), so it needs its own design.
- **Test:** test_compatibility_filter `RereadReason`.
## ISSUE-302 — Umbrella episode sat at "Opening the video · 4 of 12 MB", AllDebrid at 0.2 MB/s, no picture after 126 s (owner, build 470, log 2979ea67) — fixed in code, needs the phone

- **What the log shows:** Black Clover S02E07, Wi-Fi, nothing copying (`link: wifi`, 0 copy lanes). The cache was
  handed to Kodi (the opening card read its stats), the card said "AllDebrid is sending it slowly right now
  (0.2 MB/s)", and `open timing: no picture after 126 s via umbrella`. The log holds no line from the stream cache
  itself, so the link's own speed per connection is read from the card: 4 MB in about 20 s.
- **Cause:** ISSUE-280/281 put the cache between Kodi and the AllDebrid link. A block is 4 MiB and is fetched as ONE
  request; nothing is served until the whole block is here. Debrid links are slow per connection (ISSUE-163), so at
  0.2 MB/s a block took 20 s. The three opening blocks (first, second, last: 12 MB) were also fetched one after
  another, 60 s in all, and Kodi's own open waits for them (the first bytes, then the file's tail). Before the cache,
  Kodi read the link itself with no whole-block wait; the cache made a slow link look broken.
- **Not a regression of the source:** the link is genuinely slow (AllDebrid, cold file). This change makes the app
  use more connections on it; it cannot make AllDebrid faster. If the same file stays at 0.2 MB/s per connection,
  the opening takes about 12 MB / (8 connections x 0.2) = 8 s instead of 60 s.
- **Fix (`remote_media.py`):**
  - `Foreground._fetch` reads a block as `SPLIT` (4) ranges at once, joined in order (short last block and files that end
    inside a block are exact). At most `PIECES` (8) requests run at once for the source.
  - `prefetch` fetches the second and last opening blocks together, not one after another.
- **Retest:** host tests with a link throttled per connection (test_stream_slow_link): a block takes under 0.6 x the
  single-connection time, the three opening blocks under 0.5 x the serial time, the short last block is exact, at most
  8 connections. Both timing tests fail with `SPLIT = 1`. **Not proven on the phone**: it needs the owner's iPhone.
- **If it is still slow on the phone:** send the next log. The cache logs nothing about itself, so the next step is a
  log line with the first block's time and the connection count, and a fallback to the direct link when the first
  block has not arrived after about 15 s.
- **Test:** test_stream_slow_link (new); test_remote_media now counts blocks, not requests.


## ISSUE-303 — Umbrella never opens in build 473 after partial opening progress — source fix; device retest pending

- **Owner:** build 473, opening card repeatedly moves between 0, 4 and 8 MB; video never opens.
- **Evidence:** current private log SHA-256 `3ea31786284de14c35e2a9c98a9a74f22012dbd91f20b881d5aacc9ad0b5bb8c`, build `ceb06e7`: system networking, source selection, roughly 45 seconds without a player-open event. Old log SHA-256 `97c9e567dd5cb200afe227276fc7d9b71573504ed2a64539eb5f8791d816dcf8`, build 470 `1bc5d1e`: separate no-picture timeout after 126 seconds. No evidence of concurrent copy traffic in the relevant snapshots. No claim that the shorter build-473 capture contains that timeout. Private logs remain outside Git.
- **Reproduced cause:** `answered()` accepted Content-Range size before the opening blocks were complete. The iPhone's system opener buffers a split piece before returning; one finished piece can still expose the size while the rest of that block stalls. The loopback handler needs a complete block before answering HEAD, so premature handoff strands Kodi behind an unfinished probe. Five of the original seven real-HTTP regression cases fail on unchanged build-473 source.
- **Additional reproduced gaps:** closing the cache left active upstream readers alive; split pieces with conflicting totals could be joined; the request cap missed unsplit reads; independent timeout budgets could extend opening across later probes and redirects.
- **Fix:** require complete validated first/second/tail blocks (deduplicated and clipped for small files) within one five-second opening budget. Otherwise drop the cache and return the original direct URL and pipe headers unchanged. Track/interrupt active reads, stop queued requests, cap every request, validate complete joined ranges and consistent file identity. Native redirect sends and renewed-link retries use the same deadline. No native rebuild or UI redesign.
- **Diagnostics:** one safe opening line logs route, elapsed milliseconds, completed/required/pending blocks, byte/request/error counts and status, without URLs, credentials or media IDs. The supplied logs do not establish the exact mechanism behind every progress reset; this line makes the next phone report distinguish fallback from cache admission.
- **Validation failure retained:** initial combined checks found stale fallback mocks expecting size alone, a brittle source-text assertion, and a real regression in changed-file rejection when only `blocks.sizes` knew the prior total. Restored that identity check; renewed-file regression suite passes. Updated the old readiness fixtures to assert actual completed readiness.
- **Regression protection:** real socket stalled-body/native-buffered/next-playback/resume tests, range-integrity and resource-cleanup tests, native redirect/deadline tests; added the new suites to the IPA workflow. Final counts and artifact follow in [UMBRELLA-473-PROGRESS.md](UMBRELLA-473-PROGRESS.md).
- **Limits:** all-probe admission can deliberately fall back on a valid slow provider. Five seconds bounds the cache attempt, not total playback time; direct Kodi/provider throughput remains independent. Host tests cannot prove a fix on the owner's iPhone. Owner authorized a testing IPA on 2026-11-14; no merge requested.

## ISSUE-304 — Favourites import glued an unnumbered line onto the line before it (owner, PR #29 review, 2026-11-14) — fixed in code

- **Seen:** in a numbered list, "‼️ Attack on Titan" (no number) merged into "Naruto Shippuden", giving one entry
  "Naruto Shippuden Attack on Titan". The numbered-list reader joined every line before splitting at the numbers, so a
  title without a number vanished into its neighbour.
- **Owner's real list** (56 lines: numbers, ✅ ‼️ 🎥 markers, "(3)" watch counts, "(STARTED)", "//" splits, "RYANNE"
  notes) is now the test's sample.
- **Fix (`favourites_import._lines`):** a line without a number is its own entry. It rejoins the line before only when it
  is plainly the tail of a wrapped title: it starts in lower case or with a bracket and the line before ends in a letter
  or digit (no tick or marker). Whatever precedes number 1 (the list's key or legend) is still dropped. A paste with no
  line breaks still splits at each number.
- **Test:** test_favourites_import `OwnersList` (the real list reads one title per number; an unnumbered line is its own
  entry, with or without markers; a wrapped tail rejoins).

## ISSUE-305 — PR #29 merged into build442: Favourites list import and the anticipated-episodes bell (DEC-053)

- **What:** PR #29's branch (claude/modest-hopper-8z5ar8, features coded 2026-11-14, owner-approved mockups G–J) is merged
  into this branch. Conflicts: default.py's page list keeps both lists and drops `activity_page` (ISSUE-287);
  check_project's mockup list, DECISIONS.md and PROGRESS.md keep both. Its decision, which used DEC-047 (taken by the show
  page here), is DEC-053.
- **Host tests:** test_favourites_import, test_favourites_flow, test_anticipated_bell; the full list passes.
- **Gaps against the approved mockups (from the review), handled in the next entries:** the bell sheet (G3), the import
  report, J3.

- **ISSUE-303 delivery checkpoint:** testing IPA [475](https://github.com/onlykappa/Kodi-Ios/releases/download/build-475/Kodi-iOS-Customized-Touch-r10.ipa), source `2f447c7`, CI run 43653853433 succeeded. 125 focused host checks pass; downloaded IPA digest/ZIP/source/pins verified. Owner iPhone retest remains pending.

## ISSUE-306 — Umbrella still never opens in build 475: six sources handed over in a cycle, none plays (owner, log eadd0349) — loop broken; cause on the phone still to confirm

- **What the log proves (build 475, c1bb11c, Black Clover S02E07):**
  - Every hand-off to Kodi is a `stream opening: route=cache … ready=True blocks=3/3 errors=0 status=206`, 3 to 4.4 s
    each. The ISSUE-293/303 cache fixes work: the three opening blocks (9 to 12 MB) arrive in about 4 s.
  - Ten of them follow one another about 5 s apart, from 15:50:26 to 15:51:08, until the owner cancels. Their byte
    counts repeat in a cycle of six (9.2, 10.2, 11.9, 9.9, 9.8, 8.6 MB, then 9.2, 10.2, 11.9 again): Umbrella goes
    through its six sources ("kept 6") and starts again. Each hand-off is Umbrella resolving a source; it moves on 1 to
    2 s after it is given the cache's address.
  - Kodi logs no error in that window (`OpenInputStream`, `CDVDInputStream…` and similar are errors and would show), so
    Kodi was not asked to play, or did not report failing. Umbrella moves on without playing.
  - Where the cache route was off (build 466, log 074adcd9) the same episode played, after 23.5 s. Every build with it
    on (470, 473, 475) has not opened on the phone.
- **What it cannot prove:** why Umbrella rejects the address. Its code is not in the repo or the IPA (it is installed
  when the app first runs), and the log has no line from Umbrella. A host test shows the cache answers HEAD, plain GET and
  Range requests correctly, so the address's shape is the difference we can act on:
  - the cache's address was `http://127.0.0.1:PORT/SECRET/media/source` with `Content-Type: application/octet-stream`.
    The Drive proxy, the loopback server Kodi really plays Drive copies from on the phone, serves `/drive/<id>/<file
    name>` with a video type. No Kodi video path had ever played from the cache's shape on the phone.
- **Fix (`remote_media.py`, `drive_stream.py`):**
  - Kodi now opens `…/media/<the file's own name>.mkv` and the reply says `video/x-matroska` (`video/x-msvideo`,
    `video/webm` for those). The AirPlay engine reads the same server and ignores the last part.
  - The cache counts the bytes a reader really took (`served`, in the stats and in the `stream opening` log line).
  - A hand-off made within 90 s of one whose bytes Kodi never read (`served == 0`) is played DIRECTLY, and the old
    cache source is dropped: the cycle stops at the second source instead of going round. The log line says
    `route=direct … served=0 reason=previous source never read by Kodi`.
- **Phone check (this is the step that settles it):** play the same episode. In the log, after the first
  `route=cache` line, expect either playback (and no second hand-off) or one `route=direct reason=previous source
  never read by Kodi` line and playback from the direct link (about 20 s, as build 466). `served=N` on the later lines
  says how much Kodi took from the cache. If it still cycles, the log now shows `served`, which says whether Kodi
  ever connects to the cache.
- **Test:** test_stream_loop (address and type, served count, loop goes direct, a read source and a later play are not
  loops, the log line).

## ISSUE-307 — The bell sheet as approved (G3): real switches and Done, slim pill switches (owner, 2026-11-15) — done in code; rig-checked

- **Request:** PR #29's review: the bell sheet was the choice sheet with On/Off tags and Cancel, not board G3. Owner, on the
  rig render: "the s is cut off and the switches look a little bulky, should be more pill shaped, not so fat".
- **Fix (`choice_sheet.py`, `anticipated.py`, `anticipated_bell.py`):** rows can carry a `switch` (on/off): the chevron is
  replaced by a 112 x 56 full pill (green on, grey off, white 46 knob). `choose(..., toggle=)` flips a switch in place:
  the sheet stays open and saves each flip at once; the bottom button says Done. A switch row's text column is 110 units
  narrower, so long lines wrap clear of the switch. Other sheets keep their chevron and Cancel.
- **Retest:** desktop Kodi rig (rig_smoke_sheet.py bell): two rows, slim pills, Done, nothing cut. Not the phone.
- **Test:** test_anticipated_bell (switch rows, properties, a switch flips in place and Done closes); test_favourites_flow.

## ISSUE-308 — The import report: a full page (board I3) from Notifications or Import a List, never popped up (owner, 2026-11-15) — done in code; rig-checked

- **Request:** owner: "full page … don't make it pull up when it's done, make a place for me to manually check"; then "put
  the notice in notification center … if I tap it, it can open that page"; mockup N/R/S approved ("moneyyyy").
- **Fix:**
  - `favourites_import.save_report` keeps the last import (duplicates, open questions with their choices, names not found);
    `report_properties` builds the page; group texts list whole names, then "and N more" (`listed`, measured to three lines).
  - `favourites_report_page.py` (IOSImportReport.xml): Last import, the added card, Duplicates / Needs your answer (blue) /
    Not found (orange), each as tall as its text, a footnote, View Favourites. Needs your answer asks one "Did you mean…"
    per name; Not found opens the keyboard with the name to search again; answered names leave the report.
  - After an import nothing opens: a Notifications message "Import finished · N added … · M need a look" with a star and
    Review ›; tapping it opens the page (`favourites_import_page report`). Import a List has a third row, Last import.
- **Retest:** desktop Kodi rig: the message with the star and Review ›, the report page; nothing cut. Not the phone.
- **Test:** test_favourites_flow (no pop-up, the message, the saved report, the page's groups act, Last import row, "and N
  more", the message's star/Review and its tap).

## ISSUE-309 — Umbrella still took 13-28 s to open and glitched just after it started (owner, build 477, log 47ee1590) — fixed in code; needs the phone

- **What the log shows (build 477, Black Clover S02E07, three plays):** ISSUE-306 worked: no more source cycling, every
  play started. Timings: 15.9 s (cache; hand-off 7.5 s, Kodi's open 8.4 s), 28.4 s (direct: the cache had 1 of its 3
  opening blocks after its 5 s budget; Kodi's open 20.5 s), 12.9 s (cache; 5.2 + 7.7 s).
- **Concrete cause:** while each stream opened, the app was copying a 4K film (Iron Man 2160p) from AllDebrid to Drive
  and preparing it for AirPlay ("AirPlay: prepare: carrying on from 6206 s, byte 4978723283") at full speed. Its Drive
  pieces took 0.2-0.7 s before the open and 3.6-9 s during it: the phone's line was shared. The slowdown rule
  (`slowdown.reason`) only looked at `Player.HasVideo` and `Player.Caching`, which are false while Umbrella resolves a
  link and Kodi opens the file, so nothing slowed until the picture appeared (16:31:45.48 "Slower while a video plays",
  9 s after the open began). Then copies were held but preparation went on at its share; the audio stalled 4 s after the
  picture ("CVideoPlayerAudio::Process - stream stalled"): the glitch the owner saw.
- **Fix (`slowdown.play_reason`, service.py):** the watch add-on's start mark (Home `KodiIOS.Open`, set when Stream is
  tapped) counts as `buffering` (copies, uploads, preparation and background downloads wait) until the video has played
  for 15 s (`SETTLE`), 120 s at most (`OPENING_LIMIT`). Then the usual 'video' rule applies. AirPlay and Kodi's own
  buffering keep their rules. The stream cache's own reads are not slowed (its gate is the foreground one).
- **Expected on the phone:** the cache's opening blocks within its budget every time (no `route=direct` from a busy
  line), Kodi's open close to the rig's 7 s, no stall after the picture. Background work pauses for about 15-30 s per play.
- **Test:** test_opening_hold.

## ISSUE-310 — A movie copying (and being made ready) showed nowhere as running (owner, build 477, log 47ee1590) — fixed in code

- **Seen:** Iron Man 4K was copying from AllDebrid and being made ready for AirPlay ("made ready while it copies",
  5.1 of 6.0 GB). The library index logged it every minute ("1 working (1 copying)"), but Library status and the
  Notifications page never showed anything running when the app opened.
- **Cause:** every screen (Library status, Transfers/Queue, Running now, the bell) reads one model that
  `work_state.from_index` builds from the library index (ISSUE-293); a live copy is attached to its index entry by
  `same_copy`. That compared the copy's job id (`hash:season:episode`) with the entry's season/episode: a movie's job id
  is `hash::` and its entry is season 0, episode 0, so no movie ever matched. Each running movie copy was demoted to a
  quiet "queued" row (`drive_next`): not under Working now, not in Running now, no bell ring. Episodes have numbers, so
  they matched; that is why only films disappeared.
- **Fix:** an empty season or episode counts as 0 when matching; a positive match returns at once, anything else falls
  through to the existing file-name and season-pack checks.
- **Audit (owner: "ensure all screens use the library index"):** Library status, Transfers/Queue, Notifications' Running
  now and the bell all read that one model; the remaining direct reads of the copy/preparation state only pick which
  job a card's Cancel/Pause acts on. Library, AI Upscale (ISSUE-288), Download problems and deletes use the index.
- **Test:** test_queue_index `test_a_movie_copy_being_made_ready_shows_as_running` (running, not queued; "Getting it
  ready for Kodi and AirPlay"; the same in Library status, the Queue, Running now and the bell). Fails on the old code.

## ISSUE-311 — Reviewer low items: orphaned pill strings, Continue Watching panel on the video controls not refreshing

- **Cause:** (1) ten settings strings (#32001-#32010) of the removed activity pill were still in `strings.po`, and
  `rig_smoke` had a pill entry (already removed). (2) The video controls' Continue Watching panel (`player_osd.py`) did not
  end with the hubs' `&stamp=` (`portrait.CONTINUE_STAMP`), so Remove From Continue Watching did not refresh it.
- **Fix:** the strings are deleted. The panel's path now ends with `CONTINUE_STAMP`, XML-escaped (`&amp;`) at the use site;
  an unescaped `&` made the controls window not well-formed (found by test_customisation, two errors).
- **Retest:** test_customisation passes again.
- **Test:** test_review_low_items (no pill strings, the controls window parses and its panel ends with the stamp).

## ISSUE-312 — J3: opening a favourite show did not mark its in-progress episode "Continue"

- **Cause:** the show page is TMDb Helper's seasons/episodes list; the app's own progress (continue.json) never reached it,
  so only Kodi-library items drew a progress bar. The page docstring claimed episodes carried Continue; nothing did.
- **Fix:** `favourites_import_page.mark_show` (on opening an imported show) finds the show's latest unfinished episode in
  continue.json (30 s in, under 92 %) and sets Home properties `KodiIOS.ShowContinue{Tmdb,Season,Episode,Left}` (cleared when
  none). `portrait.episode_item` shows a blue "Continue · 11:20 left" line on the matching episode of that show only
  (season, episode and the folder path's tmdb_id must all match).
- **Retest:** host test only; the rig cannot list a show without TMDb (network). Needs the phone.
- **Test:** test_favourites_flow `test_a_show_page_marks_the_episode_in_progress_continue`.

## ISSUE-314 — A show added by hand with Add to Favourites did not appear once a list was imported (owner)

- **Cause:** `favourites_page.read` returned `(imported + own)[:90]`. The owner's import fills the 90 cells, so Kodi's own
  favourites (long-press > Add to favourites), which came after it, were cut off.
- **Fix:** `favourites_rows.merged`: hand-added favourites lead, newest first (Kodi appends new ones, so its order is
  reversed), and are never trimmed; the imported list follows, trimmed to what is left of the 90 cells. A title in both
  shows once, as the hand-added one (same TMDb id and type, or the same name, and year when both have one). `entries`
  now carries each favourite's `tmdb` id. TMDb Helper tv/movie favourites already count for the Shows/Movies chips (`kind_of`).
  Rank badges (#n) stay on imported rows only.
- **Retest:** desktop Kodi rig: a show added with Favourites.AddFavourite while 90 imported titles are seeded shows first.
  Not the phone.
- **Test:** test_favourites_flow `HandAdded`.

## ISSUE-315 — An Umbrella episode took 41.8 s to open: two hand-offs raced; the cache route's own open took 9 s (owner, build 479, log bdbdac02) — fixed in code; needs the phone

- **What the log shows (Black Clover S02E07, good network):**
  - 18:00:04 play: 41.8 s (hand-off 17.9 s, Kodi's open 24.0 s). TWO `stream opening` lines for this one play, from two
    threads: hand-off A began about 18:00:16.9, hand-off B about 18:00:17.6, for different links. The cache holds one
    source, so B's `open` closed A's. A's readiness check then saw another source's stats and returned at once:
    `route=direct wait_ms=1019 blocks=0/0`. Kodi played A's link directly (`VideoPlayer::OpenFile` 18:00:22.7, demuxer to
    probe 26.7 → 46.4: 20 s over one AllDebrid connection). B finished at 18:00:22.98 (1 of 3 blocks), too late.
  - 18:00:55 play: 16.6 s on the cache route (hand-off 7.3 s, of which 4.6 s fetching the 9 MB opening blocks; Kodi's
    open 9.3 s). Kodi reads on past the three opening blocks while it opens an MKV (tracks, attached fonts), and those
    blocks were only fetched once Kodi asked for them.
  - The opening hold (ISSUE-309) worked: "Waiting while a video opens or buffers" at each play, "Slower while a video
    plays" after.
- **Fix (`remote_media.py`):**
  - A Kodi source opened under `RACE` (20 s) ago is kept beside a new one (`Broker.previous`, one at most) instead of
    being closed. `stats`, `drop` and `origin` take the hand-off's own id, so each hand-off checks, keeps or lets go of its
    own source. The kept one closes when Kodi has left it alone for KODI_IDLE (or never read it), after a minute at least.
  - Once the opening blocks are in, the next `KODI_AHEAD` (4) blocks (16 MB) are fetched at once (`prefetch(extra=)`).
- **Unknown:** why Umbrella resolves two links for one play (its code is not in the repo). Both now finish on the cache.
- **Test:** test_stream_race (a second hand-off keeps the first source alive and serving; each sees its own stats; one
  previous at most; the next blocks are fetched with the opening). Fails on the old code.

## ISSUE-316 — Scrolling is poor on every page but Home, Movies and TV (owner, build 442 item 9) — Kodi patch ready; needs a native build (r33) and the phone

- **Measured (desktop Kodi rig, System.FPS while dragging, uncapped):** Home ~135-139; Notifications ~70-97; Library
  status ~86; Favourites ~64-68. The page under a dialog is not the cause (Favourites opened over an almost empty window
  was no faster).
- **Cause (Kodi 21.3 `CGUIControlGroupList::Process`):** "we render all controls, even if they're offscreen": a group
  list calls `DoProcess` on every child on every frame. Home, Movies and TV are a group list of rows that are *lists*,
  which process only the items on screen; every other page is one long group list (90 favourite cells, every
  notification row, every status row), all processed on every frame wherever the page is scrolled. The touch flick and
  its momentum are the same for both (portrait patch, ISSUE r20); the frame rate is not.
- **Fix (`kodi-21.3-portrait.patch`, GUIControlGroupList.cpp):** a visible child more than one screen above or two screens
  below the visible part (and without focus) is not processed; its visibility is still updated (sizes stay right) and it
  is processed again as it comes near.
- **Retest (rig A/B, same session, same pages):** original Home 139 / Favourites 68 / Notifications 70; patched Home 140 /
  Favourites 83 / Notifications 88 fps. The phone's CPU has far less headroom, so the gain there should matter more; only
  the phone can say how it feels.
- **Release:** needs the native executable rebuilt as `kodi-ios-portrait-r33` (source-lock `build_tag`, `patch_sha256`
  updated; `executable_release` stays r32 until r33 is built and its digests checked), then the IPA pinned to it. Held
  for the owner's OK; the change waits on branch claude/wip-smooth-scroll.
- **Test:** test_smooth_pages (the patch skips far children; the lock names r33 and this patch).

## ISSUE-317 — Umbrella: 12 MB loads fast, then "loading video" sits ~30 s (owner, build 482, logs d3c14036 / cf038697) — fixed in code; needs the phone

- **Seen (owner):** play 1 on the cache route, all 3 opening blocks ready in 4.3 s, then Kodi's open took 31.3 s. Play 2
  fell back to the direct link (2/3 blocks after 5.3 s) and opened in 19.6 s. The card loads 0–12 MB quickly, then sits
  at "loading video". So the network was fine, and the time goes after the hand-off, inside Kodi's open through the cache.
- **Rig (desktop Kodi rig, set up like the phone):** the portrait patch's 3 MB / 3 s probe limits, filecache 96 MB /
  readfactor 1000, a null ALSA device. The test MKV's attachment data was turned into EBML Void elements, so FFmpeg
  seeks past each font as the phone's patched FFmpeg does. A throttled server ran at 0.7 MB/s per connection with
  0.4 s per request, and `for_kodi` was tested end to end.
  - Kodi's open seeks across the font area (e.g. 10.8, 17.0, 20.7, 21.0 MB), then reads from the first cluster. Those
    offsets are in blocks 2–5, outside the three opening blocks, so Kodi waits for them.
  - 30-font MKV (about 20 MB): direct 16.9 s (15.2 s seeking); cache as in build 482 3.8 s hand-off + 4.7 s = 8.5 s;
    24 MB before admission with a 15 s wait 7.4 s + 1.1 s = 8.5 s (only moves the wait); 16 connections instead of 8:
    Kodi's demux wait 3.7 → 1.9 s.
  - The rig does not reproduce a 30 s stall with a fast link.
- **Concrete cause (owner log cf038697, play 1, 18:35):** `stream opening: route=cache wait_ms=4282 blocks=3/3 errors=0`,
  `Creating Demuxer` 46.21, then Kodi's reads from the cache were cut three times: `CCurlFile … Transferred a partial
  file(18)` at 51.60, 05.45 and 16.61 (with `CFileCache::Seek … failed to get remaining data` and `source read returned 0!
  Will retry`), and `probe limits` only at 17.46: 31.3 s. The loopback server cuts a read only when the block it waits on
  fails (`drive_stream` closes the connection), and each cut cost Kodi 5-14 s before it read again. Weak spots found in
  the code: (1) the opening's 5 s budget (deadline + 5 s connect timeout) applied to every request of the source,
  including the KODI_AHEAD blocks started at ~4.3 s, which got well under a second to download a 1 MB piece (the phone's
  native opener buffers the whole piece within that timeout), and to Kodi's own reads made before the budget was cleared;
  (2) a block that failed after its 3 tries per piece cut Kodi's read instead of being fetched again. The exact error of
  each failed block is not in the build-482 log; the new `cache block: … error=` lines will name it.
- **Changed (`remote_media.py`, `drive_stream.py`):**
  - Every read Kodi makes through the cache is logged as it starts and as it ends (`Kodi iOS cache read: at= offset=
    asked=` / `read done: sent= took= waited= waited_for=`), and every block fetch with its time or error (`Kodi iOS
    cache block:`). This covers the first READ_LOG_FOR (90) seconds, at most 150 lines, with no URLs.
  - Served bytes are written in 1 MiB slices, so `sent=` and `served=` count what a reader really took.
  - Upstream requests go through `_Gate`: the same cap (PIECES), but a free place goes to a block Kodi waits on, then
    the opening blocks, then read-ahead. The KODI_AHEAD blocks start with the opening ones once those have queued.
  - `OPEN_BLOCKS` (default 2, as before) sets how many leading blocks must be in before Kodi is handed the cache.
  - The opening budget applies only to the blocks that decide the route (the opening blocks and the last); the next
    blocks, read-ahead and blocks Kodi waits on always get the normal 20 s timeout (`budgeted` in `remote`, the deadline
    read live so a renewal still uses up the budget).
  - A block a reader waits on is fetched again up to BLOCK_RETRIES (2) more times before the read is cut.
- **Rig after the fix:** same file and speed, the cache route 3.8 s + 4.6-4.7 s, no block errors, 60 read lines logged.
- **Expected on the phone:** no `Transferred a partial file` while an Umbrella stream opens; `open` a few seconds. If it is
  still slow, the `cache read` / `cache block` lines show which read waits and why.
- **Test:** test_stream_reads (read trace without the address, the log window, gate order, priorities, OPEN_BLOCKS, the
  budget only for the opening blocks, a failed block fetched again; the last two fail on the build-482 code).
  test_stream_opening_fallback now counts only the `stream opening` line, and still checks all lines for private data.

## ISSUE-318 — Build Season check named sample episodes, showed empty "4K · …" placeholders and a gap (owner, build 442) — Q2 done; rig-checked

- **Cause:** the check card was drawn for a fixed three-episode lookup ("Looking at episodes 1, 6 and 10"), with one
  placeholder slot per quality, a fixed 3-row card and empty space under it. The header read "· 10 episodes" when the
  show title was empty.
- **Fix:** owner-approved Q2 (docs/design/build442-mockups.html), on the backend's live coverage (ISSUE-296).
  - `season_check.chips`: the found qualities as up to three chips, green "1080p · all 21" for the whole season and
    orange "720p · 18 of 21" for part of it. One plain intro line until something is found; "Still looking · …" or
    "None found · …" under the bar. No sample-episode numbers.
  - `pages.season_quality_sheet`: the card ends right under the bar and its line (one or two chip rows). While it
    checks, the sheet's top comes down to meet Build (conditional slides; `_sheet(shift=)`), so there is no gap. A
    sliding bar while it looks.
  - `season.sub` drops an empty title.
- **Rig (desktop Kodi rig, `IOSSeasonQuality.xml` with properties from the real model):** nothing found yet, two partial
  chips, three chips (two rows), done with "None found · 4K". No gap, nothing cut off.
- **Test:** test_build442_sheets `Q2Chips`; test_season_sheet (the 20-step bar is gone; chips and the slide are present).

## ISSUE-319 — Notification detail: a fixed tall sheet with gaps, no sense of what happened when (owner, build 442) — N2 done; rig-checked

- **Fix:** owner-approved N2 (docs/design/build442-mockups.html).
  - `notifications.detail_properties` reads `notice_help.detail_model` with the profile, which loads the retained steps
    (ISSUE-296), and publishes up to three `tl.N.time / text / tint` steps (blue copying, orange problem or retry,
    green ready). Old notices get no invented steps.
  - `notice_page.sheet`: what happened, the timeline, then the actions as one grouped list (`status_ui.row_back`; each
    row's place set as `fixN.pos` / `tech.pos`): the main fix in blue, the other fixes, and Technical details as the
    last row ("What the app logged, Share Log"). Parts that are not there close up (grouplist), and the sheet comes down
    by their height, so it is as tall as what it says. Technical details keeps the full-height view.
  - Also fixed: the plain view's condition was built as `!!String.IsEmpty`; it now uses `status_ui.neg`.
- **Rig:** with a timeline and without one, plus the Technical details view. Nothing cut off.
- **Test:** test_build442_sheets `N2Timeline`; test_notice_log (every property the sheet uses).

## ISSUE-320 — A copy's details sheet: conversion steps, blank Average / Started, cut-off text (DEC-051 board B) — done; rig-checked

- **Fix:** owner-approved board B (docs/design/unified-status-mockups.html).
  - A copy's sheet keeps the conversion sheet's layout (speed card, Pause and Cancel) with its own steps: "Found on
    AllDebrid" (or "Fetching on AllDebrid"), "Copying to Drive · N%", "Ready for Kodi and AirPlay".
  - `library_rows.speed_card_text` fills Average, Done and Started from the lane's own samples and Drive's confirmed
    bytes (ISSUE-294) when there is no older history record.
  - Rig found two cut-off texts (DEC-050): the step labels ("Found on AllDeb…", "Ready for Kodi …") now wrap to a second
    line, and the needs card's sentence ("…saved sign-in. Downloa…") wraps to three lines (`status_ui.NEEDS_H`).
- **Rig:** the `airplay` scenario's Inception copy and the Scary Movie conversion sheet: everything fits above the
  buttons, nothing cut off.
- **Test:** test_build442_sheets `BoardBCopySheet`; test_build193_pages allows wrapping for exactly these two labels.

## ISSUE-321 — Umbrella stream stuttered just after it started; glitchy on exit (owner, build 486, log a30fb0aa) — fixed in code; needs the phone

- **Seen:** two plays of Black Clover S2 E7, both opened in 8.6-9.1 s (open 2.1-2.2 s: ISSUE-317 holds). About 1-2 s
  after the picture, every block fetch in flight failed with `ConnectionError` (blocks 2-4 after 5.7 s, 6-9 after 2-5 s),
  Kodi's reads waited 6.6-22.9 s (`waited_for=6,7,…`) and the audio stalled ("stream stalled"); later fetches of the
  same blocks succeeded, block by block at 5-8 s each.
- **Causes found in the code:**
  - The ISSUE-309 settle hold never held: `slowdown.play_reason` read the start of the play from `KodiIOS.Open`, which the
    open-timing line clears as soon as the picture plays, so "Slower while a video plays" came 1 s after the picture
    instead of 15 s.
  - The next blocks fetched after the opening (KODI_AHEAD, blocks 2-5) were the MKV's attached fonts, which this Kodi
    skips: Kodi read 0-6.3 MB and then went straight to the first video at 22.57 MB (block 5). 12 MB of unused fetches
    competed with the video's blocks at the moment playback began.
  - A failed block cost Kodi a full new block fetch through the same crowded connections; the trace logged only the
    error's type.
- **Fix:**
  - `play_reason` remembers the play's start until the video stops (SETTLE 15 s now holds after the picture).
  - `remote_media.video_start` walks the MKV's top-level elements in block 0 (tracks, attachments, tags) to where the
    first video begins; the next blocks are fetched from there.
  - A block that fails on the way (not an answer that contradicts the file: `INTEGRITY`) is fetched once more over one
    connection, and the request gate gives half its places for CALM_FOR (30) s.
  - The trace names the error and its words, with addresses removed (`describe`).
- **Rig (desktop Kodi rig, 30-font MKV, 0.7 MB/s, a 6 s window where the server drops every connection):** old and new
  both rebuffer about 5-6 times. A total outage cannot be retried around, and the phone's failure (slow, partial) is
  not reproduced. The new trace line will name the phone's error.
- **Test:** test_stream_reads `Stutter`, `SettleHold`.

## ISSUE-322 — Holding a favourite closed Favourites and opened Kodi's menu with "Add to favourites" (owner, build 486) — fixed in code; rig-checked

- **Cause (log 181477d9):** iOS sends a long press as Back (10) and then the context menu (117); Favourites closed on the
  Back and Kodi's own context menu opened over Home.
- **Fix (`favourites_page.py`):** on a poster a long press opens the page's own menu (the choice sheet): Download (the
  existing download script: a movie, or a season of a show), View Details (TMDb Helper's info window, 1190), and Remove
  from Favourites last, in red. No "Add to favourites". The second action of the same press is ignored, as in Library
  status (ISSUE-196).
- **Rig:** the menu renders with all three rows and Cancel, nothing cut off. Download and View Details need the phone
  (TMDb and Elementum are offline in the rig).
- **Test:** test_favourites_menu `Menu`.

## ISSUE-323 — A 96-name list added 58; 20 "not found" (owner, build 486, log 181477d9) — lookups retried; names logged

- **Seen:** "favourites import: 96 lines, 57 added, 1 known, 21 questions, 20 not found". The 21 questions wait for a
  pick in Import a List › Last import (several titles close to the name); the 20 are listed there as not found.
- **Cause found:** a lookup that raised (a timeout, TMDb busy) was counted as "not found" without a second try.
- **Fix:** each lookup is tried up to three times; one that keeps failing is marked and logged as "could not be looked
  up". The log names the titles not found, failed and waiting for an answer, so the next import shows which it was.
- **Test:** test_favourites_menu `Lookups`.


## ISSUE-324 — "Seven deadly sins" asked between four obscure shows and never offered the anime (owner, build 486) — matcher fixed; poster picker mocked up

- **Seen (screenshot):** Last import › Needs your answer: "Seven deadly sins" offered four "Seven Deadly Sins" (TV 2010,
  1966, 2008, 1993), each shown only by its year; "The Seven Deadly Sins" (the 2014 anime) was not among them. Not found
  opened the keyboard for each name in turn ("a typing page").
- **Cause:** `favourites_match.norm` kept a leading "the", so the exact-named obscure titles scored 1.0 and the anime
  scored lower; only titles within 0.02 of the top are offered.
- **Fix:** a leading The / A / An is ignored when matching. The anime now scores 1.0 too and, being far more popular
  (ISSUE-305's 3x rule), is matched without asking.
- **Not built yet:** choosing by poster instead of by year (boards K7 and K8 in docs/design/favourites-manager-mockups.html,
  for owner approval with K1-K6).
- **Test:** test_favourites_import `test_a_leading_article_does_not_hide_the_famous_title` (the fake search now
  normalises its own keys).

## ISSUE-350 — The IPA build was killed by its own 10-minute limit while publishing (run 43769622376, build of claude/sports-ipa) — fixed in the workflow

- **Seen (2026-11-15, 22:30–22:40 UTC):** `import-review.yml` dispatched on `claude/sports-ipa` (PR #31's head plus the Sports work). Steps 1–11
  passed, including "Build and validate full customized unsigned ARM64 IPA"; step 12 "Publish raw IPA as a prerelease download" was cancelled after
  the job had run 10 minutes 12 seconds. No release was made.
- **Cause:** the `review` job's `timeout-minutes: 10`. Each added test suite (the Sports work added five) and step makes the job longer; build 528 had
  finished just inside the limit.
- **Fix:** `timeout-minutes: 25`.
- **Retest:** the build is dispatched again; a release `build-NNN` must appear (recorded in docs/PROGRESS.md).
- **Test:** `scripts/test_workflow_limits.py` (the limit is at least 20 minutes, the publish step is still there).

## ISSUE-349 — Play on TV to a Roku (its own player) showed no progress while the phone made the stream ready (owner: "make airplay work seemless on any device mainly roku") — fixed in code

- **Seen (review):** ISSUE-345's banner was only made on the AirPlay route (`send_airplay`). Play on TV to a Roku, a
  smart TV (DLNA) or a Chromecast goes through `send`, where the progress card has been hidden since ISSUE-251
  (`QUIET_PROGRESS`): nothing showed while the stream was made and the Roku launched it, so a second tap started it
  again.
- **Fix (`cast.send`):** that route makes the banner too, in two steps (getting ready → waiting for the TV, no AirPlay
  list), with the TV's name on the small line ("Step 2 of 2 · TCL 55 inch Roku TV Living Room"; in the title a long
  name was cut off in the rig), "Playing on your TV · <name> · From m:ss" before the phone's video stops, and the
  same start guard (a second tap only logs, Stop stops). A Roku that refuses and hands over to AirPlay keeps one
  banner.
- **Retest:** desktop Kodi rig, landscape 1311x603, with a 30-character TV name: all three states fit. Device: needs
  the owner's iPhone and Roku.
- **Test:** `scripts/test_tv_banner.py` (`RokuToo`).

## ISSUE-348 — Play on TV's problem card drawn stretched over the upright app, title cut off (owner screenshot IMG_0156, log a83e06c7) — fixed in code

- **Seen:** "The movie took too long …" with the icon tile, the close button and "Try again" drawn as tall ovals over the
  show page ("Starting the video… 7 s"): the owner had closed the video (08:32:18) while Play on TV was still starting,
  and its problem card opened afterwards.
- **Cause:** the card (`IOSAirPlayFlow.xml`) and ISSUE-345's banner (`IOSTVBanner.xml`) are landscape (1080i) windows
  with no portrait copy (`portrait.VIDEO_ONLY`); opened with no video on screen, Kodi draws them on the upright screen,
  stretched.
- **Fix (`cast.py`, `airplay_flow.sheet_spec`):** with no full-screen video (`video_on_screen`), the problem is asked in
  the app's portrait choice sheet: the title, the first sentence under it, one row per action (Try again, Pause uploads
  and try again, Open Settings), the rest of the advice and the checklist as its footnote, and "Not now" (no video
  to keep watching). The banner opens only over the video (waiting up to 3 s for Library's Play on TV to bring it up)
  and closes itself when the video goes.
- **Also (`choice_sheet.py`):** a row title wraps from 24 characters beside a tile (was 30): "Pause uploads and try
  again" (27) was cut at 24 in the rig.
- **Retest:** desktop Kodi rig (portrait 603x1167): the slow-source, unreachable and busy-internet sheets; every word
  shows, nothing cut off. Device: needs the owner's iPhone.
- **Test:** `scripts/test_tv_banner.py` (`NoVideoOnScreen`).

## ISSUE-347 — Subtitles were checked by timing and names only, never against what is said (owner: "match subtitle check needs to be added") — built in code (needs an AirPlay framework build)

- **Seen:** a downloaded subtitle could be for another release or for the original script of a dub, or seconds out of
  time, and nothing could tell: `subtitle_match` only had cue times, names and languages.
- **Fix:** the phone listens to two 45-second stretches of the playing video (about 30 % and 60 % in) and compares
  the words with each candidate subtitle before it is turned on (Subtitles › Download and apply, and ISSUE-342's
  dub captions):
  - `kr_speech.c`: the chosen audio track (Kodi's audio stream number) as 16 kHz mono, at most 48 MB read per stretch;
  - `kr_speech.m` (`kodi_speech_words`, `kodi_speech_authorize`, `kodi_speech_state`): Apple's speech recognition,
    **on the phone only** (`requiresOnDeviceRecognition`; a language the phone cannot recognise by itself is not
    sent anywhere and the check is skipped); words with their times;
  - `speech_check.py`: the share of heard words found in a cue at the best shift. Almost none of plenty of words
    (≤12 %): "Words do not match the speech", the next result is tried. A clear shift of 0.4 s or more: every cue in
    the file is moved by it before it is turned on. Agreement: +10 to the match score. Too few words, or sound in
    another language than the subtitles: no claim.
  - It listens only when a download is checked (not at every playback start: another reader on a debrid link can make
    the host refuse ranges, ISSUE-344), once per video (`KodiIOS.SpeechHeard`). The first time, iOS asks for
    permission (`NSSpeechRecognitionUsageDescription` in the IPA's Info.plist).
- **Build:** `build-airplay.sh` compiles `kr_speech.m`, links `-framework Speech`, exports the three `kodi_speech_*`
  functions and checks them with `nm`; staged as AirPlay r62 with the owner's OK (2026-11-15). Before r62 is in the
  app, `listen()` finds no `kodi_speech_words` and the check is skipped (logged).
- **Follow-up (airplay-ios run 43743217717, nothing published):** the first r62 build failed to link
  (`_kr_speech_pcm` undefined): `kr_speech.m` was compiled to `kr_speech.o`, over `kr_speech.c`'s object. It is now
  `kr_speech_objc.o`; `test_airplay_exports.py` checks that no two sources make the same object.
- **Retest:** CI host tests (`test_speech_sound`). Device: needs the framework build; the owner's iPhone log should
  show `speech check: ok at … s: N words` and `applied … (speech fits|shift …)`.
- **Test:** `scripts/test_speech_check.py`; `tests/test_remux.c` (`test_speech_sound`: a tone is heard after the
  5.1 downmix, from the asked time, past the end, missing track, byte budget, over HTTP);
  `scripts/test_customized_ipa.py` (the purpose string).

## ISSUE-346 — A prepared movie's first cast still scanned every storage fragment for keyframes (owner: "do the keyframe during prep") — fixed in code (needs an AirPlay framework build)

- **Seen:** ISSUE-335 saved the keyframe scan only after a cast had made it, so each prepared movie's first cast still
  read every fragment header before the TV got its playlist (`segmented: 171 keyframes inside 29 storage fragments …
  (metadata 5587 ms)`, owner log 65cca4ce).
- **Cause:** nothing knew the keyframes until a cast read the finished file.
- **Fix:** the preparation reads each fragment header as it goes out (`kr_mp4_moof_keys`, the same parser the cast
  uses) and, after the index (mfra) is written, saves the list under the key a cast computes (mfra bytes, file size,
  picture track; `kr_mp4_cache_*`, moved from `kr_remux.c` to `kr_mp4.c`). The saved list is in the track's own ticks
  (`KRKF2`) and the cast turns it into seconds as before, so a saved and a fresh scan give the same segments. A
  preparation that carries on after Kodi was closed gets the earlier keyframes from its mark (`kfirst`, `kcount`,
  `kf` lines, kept across marks by `drive_prepare.parse_mark` like the `tfra` lines); a mark without them (an older
  one) or with some missing still resumes, and then nothing is saved and the first cast scans. The cast logs
  `from this phone's saved scan (made while preparing)`. Saved scans from before (`KRKF1`) are read again once.
- **Retest:** CI host tests (`airplay-remux`). Device: needs a framework build (new rNN tag) and the owner's iPhone:
  the first cast of a movie prepared after the update should log "made while preparing".
- **Test:** `tests/test_remux.c` (`prepared_scan_matches`: a straight and a resumed preparation save exactly the
  keyframes a fresh scan finds; a record missing keyframe lines saves none); `scripts/test_prepared_keyframes.py`;
  `scripts/test_resume.py` (marks keep the `kf` lines).

## ISSUE-345 — Play on TV showed nothing while the stream was made ready, so it was tapped again and again (owner log a83e06c7, build 513; mockup C chosen) — fixed in code

- **Seen (08:31):** after Play on TV the phone showed no progress for about 25 s while the source was inspected and
  converted; Play on TV was tapped 13 more times ("second press ignored"). Before ISSUE-251 removed the full progress
  card, a second tap stopped the start (ISSUE-255).
- **Cause:** with the card gone (`QUIET_PROGRESS`), the only sign was a notification, sent late, after
  `remote_media.acquire`, and a second tap during the start stopped it.
- **Fix:** a slim banner at the top of the video (owner's choice, mockup C in
  `docs/design/play-on-tv-connecting-mockups.html`): `1080i/IOSTVBanner.xml` from `airplay_flow.banner_page()`, shown
  modeless by `cast.Banner` before anything else happens. It names the step (getting ready or converting → choose your
  TV → waiting for the TV), a thin bar and a red Stop capsule (100 px, about 45 pt); when the TV plays it says
  "Playing on your TV · From m:ss" for two seconds and goes. A second tap on Play on TV only logs; only Stop stops.
  Apple's AirPlay list (`FlowUI.ask`) closes the banner. If Kodi says the window file is missing (written after it
  listed the skin), the skin's 1080i folder is listed again and the window opened once more.
- **Also:** `airplay_flow._capsule` takes a height; short capsules use `pill_96.png` (cutting the 128 px pill's border
  pointed its ends).
- **Retest:** desktop Kodi rig, landscape 1311x603: getting ready, converting, choose your TV, waiting for the TV and
  done all fit on one line, nothing cut off. Device: needs the owner's iPhone.
- **Test:** `scripts/test_tv_banner.py`; `scripts/test_play_on_tv_network.py` (a second tap gives no notice and does
  not stop; the banner's Stop stops a start).

## ISSUE-344 — AirPlay of an Umbrella stream: AllDebrid refused ranged reads, the start took 25 s and then failed (owner log a83e06c7, build 513) — fixed in code

- **Seen (08:31:43, a 10-bit H.264 Umbrella episode, converted for the TV):** the stream cache's blocks failed again and
  again with `ConnectionError: Drive answered without the asked byte range` (ISSUE-321's error text) while Kodi and the
  AirPlay converter read the same AllDebrid link; single fetches went through. The source took 24 s to inspect
  (`indexed inspection finished after 23895 ms`), Play on TV was tapped 13 more times meanwhile ("second press
  ignored"), the video on the phone was closed at 08:32:18, and the cast ended with `audio segment 118 … result=-5`
  (source I/O). The same refusal is the likely cause of ISSUE-321's failures just after a stream starts.
- **Cause:** the server answers a ranged request with the whole file (status 200) when too many connections ask at once;
  the cache treated that like any failure (half its 8 places for 30 s) and never retried the block over one connection
  (it was listed as an integrity error).
- **Fix (`remote_media.py`):** that answer leaves 2 request places for 60 s (`REFUSED_PLACES`, `REFUSED_FOR`; a later
  looser calm never loosens it), and the block is fetched again over one connection (the answer is still checked; it is
  no longer in `INTEGRITY`).
- **Also:** the Play on TV banner (mockup C, ISSUE-345) shows progress at once, so a slow start is not tapped again.
- **Open:** "sometimes only audio": the 08:21 cast to the Apple TV sent the picture as HEVC 10-bit unchanged and the TV
  fetched video segments, so the existing sound-only restart did not apply; which cast was audio-only is asked of the owner.
- **Test:** test_stream_reads `test_a_refused_range_leaves_two_places_for_a_minute`, the INTEGRITY check.

## ISSUE-343 — AirPlay subtitles on the Apple TV doubled and badly out of sync (owner log 1f143748, build 513) — fixed in code (needs an AirPlay framework build)

- **Seen:** a prepared HEVC episode cast to the Apple TV (`segmented: … 148 streaming segments`, picture copied,
  `SUBTITLES="subs"`, `player: subtitles on: Unknown`): the owner saw each line twice and the timing far off. On the Apple TV
  the subtitles come only from the WebVTT rendition (the burn-in is for third-party receivers' converted picture).
- **Causes (gm_stream.c):**
  - Every WebVTT segment said `X-TIMESTAMP-MAP=MPEGTS:900000,LOCAL:00:00:00.000`, the value Apple's segmenter writes for
    media that starts at 10 s. Our video and audio segments keep the source's own absolute times (`gm_ts`, the test
    table's "absolute tfdt"), and the cue times are those same times, so every subtitle was shown 10 s late (also the
    "subtitles delayed" of ISSUE-335).
  - Anime subtitle files draw one line several times on stacked layers (outline, fill, sign copies). Kodi's renderer
    stacks them into one line; each became its own WebVTT cue and the TV showed the line twice.
- **Fix:** one header for every cue file and the empty answer (`GM_VTT_HEADER`: `MPEGTS:0` ↔ `LOCAL 0`); in a segment, a
  cue with the same text as one already written that overlaps it in time is skipped.
- **Retest:** the AirPlay host tests (CI `airplay-remux`); the phone check needs the next AirPlay framework (rNN) and IPA.
- **Test:** test_remux.c (every subtitle fixture: the media-time map and the line exactly once; new fixture
  h264_aac_layers.mkv with a line on two layers); test_airplay_subtitle_sync (wiring).
- **Follow-up (CI run 43736061457, 2 of 3461 host checks failed):** the new fixture row moved the table, so the HTTP
  check of `h264_ac3_dts_srt.mkv` used TrueHD's expectations (`&fx[4]`); it now uses its own row (`&fx[5]`).

## ISSUE-342 — Dubbed video with no caption made from the dub: none was downloaded at playback start (owner, after ISSUE-339) — fixed in code

- **Seen:** ISSUE-339 ranks CC / SDH / dub tracks first, but when the file had only a plain English track (the translation
  of the original script) nothing better was fetched by itself; the owner had to open Subtitles › Download and apply.
- **Fix (`dub_captions.py`, started from `subtitle_match.run`):** once the playback-start check has run for a video, when
  it is dubbed (`subtitle_match.dubbed`), subtitles are on, no track is marked CC / SDH / dub (`dub_marked`) and a SubDL or
  OpenSubtitles key is saved, a background thread searches with the dub preference (`subtitle_sources.find(dubbed=True)`),
  keeps only results marked CC / SDH / dub, downloads up to three with the usual timing check (`choose_download`), and turns
  the best on with `Player.setSubtitles`, only if the same video is still playing. Once per video; logged as
  "Kodi iOS dub captions: …". Without a key, or with no marked result, nothing changes.
- **Retest:** host tests; the phone check is a dubbed anime episode whose file has only plain English subtitles.
- **Test:** test_subtitle_match `DubCaptions`.

## ISSUE-341 — Next Episode after a season's last episode asked for an episode that does not exist (owner) — fixed in code

- **Cause:** `next_episode.plan` always asked TMDb Helper for episode + 1 of the same season.
- **Fix:** `show_seasons` reads the show's seasons from TMDb (TMDb Helper's key, 4 s) and `aired_seasons` counts the
  episodes aired in each (specials left out; the airing season up to its last aired episode; later seasons 0). After a
  season's last aired episode `next_of` gives the next season's episode 1; after the last aired episode of the show,
  "That was the last episode out so far." Without TMDb it is episode + 1, as before. The notice and log name the episode.
- **Test:** test_next_episode `AcrossSeasons`.

## ISSUE-340 — Umbrella: a 5 s cache wait that could not finish before opening directly (owner log 218a6000, build 502) — fixed in code

- **Seen:** "route=direct wait_ms=5017 ready=False blocks=0/3 … bytes=3145728": the opening blocks (3 × 4 MB) were
  arriving at ~0.6 MB/s, the cache waited its whole 5 s budget, then Kodi opened the link directly; 15.8 s in all.
- **Fix (remote_media.hopeless):** after 1.5 s the wait stops when, at the speed so far, the opening blocks cannot be
  complete within the budget, or nothing has arrived; fast sources keep the cache route.
- **Test:** test_umbrella_early_exit. Needs the phone: Umbrella opening times in the log.

## ISSUE-339 — Dubbed episodes: the file's English subtitles translate the original script (owner, Naruto Shippuden 1x01) — fixed in code

- **Seen:** English audio, the file's one "English" track on: "near but not exactly what they say".
- **Cause:** for dual-audio anime the English track is usually the translation of the Japanese dialogue, not the dub's
  words; downloads put hearing-impaired (CC/SDH) versions after plain ones.
- **Fix:** `subtitle_match.dubbed` (more than one audio language, the one playing is the subtitle language): tracks and
  downloads marked CC / SDH / dub / hearing impaired come first, an unmarked one is ranked down (playback-start choice,
  the Subtitles menu and Download and apply). Not yet: a dub caption is not downloaded on its own at playback start.
- **Test:** test_subtitle_match `Dubbed`.

## ISSUE-338 — Favourites search "nearly kicks me out"; the "Most likely" badge never showed (owner log a42d17d7, build 502) — fixed in code; rig-checked

- **Seen:** on the poster picker (IOSFavPick) Kodi logged "Trying to add unsupported control type 7" four times and
  "Control 9600/9601 … asked to focus, but it can't"; tapping the search field closed the picker, opened the iPhone
  keyboard over a blank landscape-sized screen ("Click … in (1280 x 720 layout): control 0 (not handled)"), and a tap
  outside it cancelled; the picker was then built again.
- **Cause:** (1) the search closed the picker for the keyboard and rebuilt it afterwards; (2) type 7 is Kodi's button:
  list cells take no buttons (GUIListGroup), so the auto-width "Most likely" pill added in ISSUE-325 was dropped on the
  phone (the desktop rig render had looked right).
- **Fix:** the keyboard opens over the picker and the results refill it in place (`Pick.refresh`); the badge is a fixed
  240-unit pill image with a centred label.
- **Test:** test_favourites_manager `Picker` (no button/edit/toggle inside any cell; the badge label is at least the pill
  wide; the search refreshes in place). **Rig:** K7 "one peice": "Most likely" shows in full on the first poster.

## ISSUE-337 — AirPlay of a prepared episode: the TV got the raw MP4, then "Cannot Complete Action" (owner log d8524f8d, build 502) — fixed in code (AirPlay r60 staged); needs phone retest

- **Seen:** Kodi opened the prepared HEVC 10-bit episode "by its fragment index", but Play on TV logged "prepared: no
  usable fragment index; Apple's player gets the MP4 itself": the TV read the 168 MB file in jumps for 12 s, then "the
  player failed while the TV had the sound only"; the H.264 restart made its first segment in 2.9 s, yet 1.3 s later
  "could not open the stream: … -11819 Cannot Complete Action". The owner's retry took the raw MP4 path again and failed
  the same way.
- **Cause:** (1) the AirPlay index reader rejected the whole index when one entry did not run forward (preparations that
  resumed write it from both runs; Kodi's reader tolerates that), and with no index the TV was given the MP4 itself;
  (2) the first failure left Apple's player itself failed (AVPlayerStatusFailed), which cannot be used again, and the
  restart put the converted stream into that same player.
- **Fix:** (1) entries are sorted by offset and only those that do not run forward are dropped; why an index is
  unusable is logged; a fragmented prepared file without a usable index goes as six-second segments (picture copied),
  never as the MP4 itself (a plain MP4 with its moov in front still plays as it is: CI run 43729474040 caught the first
  version sending those to segments too). (2) A restart replaces a failed player with a new one of the same settings (every watcher follows it).
- **Test:** C host test `test_prepared_index_repairs` (a copy with two index entries swapped, and one without an index:
  both served in segments covering the whole film, each logs why); test_airplay_source_stall (wiring). The player
  replacement runs only on the phone.

## ISSUE-336 — After a source stall the TV paused itself and never resumed (owner log 53a92f39, build 502) — fixed in code (AirPlay r60 staged); needs phone retest

- **Seen:** casting a Drive copy (06:26): video segment 1 took 32.6 s (one quiet Drive read, ISSUE-335); the TV logged
  "-12889 No response for media file in 10.416s (seg1.m4s)" and "-15628", then sat at 7.4 s with rate 0.0 for 7 minutes
  ("120s: at 7.4 s, rate 0.0 … segments served video 26") although every later segment had been made. The owner gave up
  and pressed Play on TV again (06:34; a second press 10 s later was ignored while it started). The same session's audio
  segment 1 also took 32 s with 1.3 s of its own I/O: it waited on a cache block the stuck video read was loading.
- **Cause:** the player watcher restarts for receivers that refuse the picture and reports a failed item, but a TV that
  paused itself after a stall (item not failed) was left alone.
- **Fix (build-airplay.sh, the native player watcher):** when the TV's position has not moved for 6 s, an error-log entry
  came within 15 s of it stopping, and no video segment is still owed, the player is told to play again; if it still
  does not move, the stream is reloaded at that position (at most three recoveries). A pause long after any error is
  left alone. The quiet read itself is cut after 4 s (ISSUE-335), which also frees the waiting audio.
- **Test:** test_airplay_source_stall (wiring). The watcher runs only in the iOS framework (macOS build): phone retest.

## ISSUE-335 — AirPlay froze 30 s and read Drive too slowly (owner logs 87d9a389, 65cca4ce, build 502) — fixed in code (AirPlay r59 staged); needs phone retest

- **Seen:** casting a Drive copy took 10.6 s to the first picture (0.6 open, 1.2 index, **5.6 keyframe scan**, 2.8 first
  segment), then the TV sat at 1.5 s for ~30 s: video segment 1 took **31.7 s** of source I/O while every other segment
  took 1-3 s, and the TV logged "-12889 No response for media file in 10.416s (seg1.m4s)". The Naruto cast (06:24) read
  6-s segments in 6.5-12.5 s (~0.5 MB/s over one connection), slower than playback, so the TV kept stalling around 45 s
  while subtitles came and went ("subtitles delayed and not working").
- **Cause:** a read only gave up at its whole 15-30 s budget, so one Drive connection that stopped sending held the
  segment; each cursor read over one connection; the prepared file's keyframe timeline was rebuilt on every cast.
- **Fix (kr_source.c, kr_remux.c):** (1) a no-progress watchdog: a read that receives nothing for 4 s is cut, its
  connection closed, and the read retried on a fresh one (not for Elementum's local server, which waits for torrent
  pieces); (2) the keyframe scan is saved on the phone (Library/Caches/KodiAirPlay), keyed by size, track and a hash of the
  file's fragment index, so later casts of the file skip it; (3) when a cursor reads in order and measures slower than
  1.5 MB/s, two helper connections fetch the 1 MiB chunks ahead of it and publish each 128 KiB block as it arrives.
- **Host measurements (system FFmpeg, local range server, 6 MB):** quiet connection once 30 s → 4.2 s; 0.4 MB/s per
  connection 15.3 → 8.7 s; 1 MB/s 6.3 → 4.3 s; 1 MB/s with a quiet connection 10.6 → 4.3 s; a fast high-latency source
  unchanged (0.31 s; helpers stay off). Every byte matched in every run.
- **Test:** C host tests `test_quiet_connection` (range_server `/quiet/`: every byte, under 15 s) and `test_long_fragments`
  (second cast uses the saved scan, same segments); test_airplay_source_stall (wiring).
- **Not done:** the scan is saved on the first cast, not yet while a download is prepared.

## ISSUE-334 — Tapping a season hid the season row; it came back only after Back (owner screenshot + log 88be95be, build 502) — fixed in code; rig-checked

- **Seen:** on a show page (Naruto), tapping Season 2 showed its episodes under the show's header with no season row;
  the row returned only after Back. Log: `Click … MyVideoNav.xml … control 50 (handled)`.
- **Cause:** the season row is the page's own view list (id 50). Kodi sends a tap on a view list to the window, which opens
  the season as its own episodes page (Content(episodes), list 52); a skin `<onclick>` cannot stop that (CGUIBaseContainer
  OnClick: only lists with their own `<content>` run their onclick). The episodes page had no season row. Reproduced in
  the desktop Kodi rig (Naruto, Season 2: Content episodes, no row).
- **Fix:** the episodes page of a TMDb Helper show now shows the same season row (list 48, from the show's seasons folder,
  `tvshow.tmdb_id` of its episodes), the shown season white. A tap goes up to the show and into the other season
  (`Action(ParentDir)` then `Container.Update`), so Back still returns to the show; `Container.Update(…,replace)` was
  tried first and cleared the history (Back left the add-on).
- **Rig (desktop Kodi rig):** Naruto Season 2 page shows Season 1-4 chips with Season 2 white; Season 3 chip opens Season 3;
  Back returns to the seasons page. Needs the phone: tapping chips, scrolling the page.
- **Test:** test_portrait `test_episode_page_keeps_the_season_row`.

## ISSUE-333 — Show page: "Misplaced [" errors; Continue badge and bell condition never true (owner log 218a6000, build 502) — fixed in code

- **Seen:** opening a TV show page logged `Misplaced [` and `Error parsing boolean expression
  string.isequal(listitem.season,$info[window(home).property(kodiios.showcontinueseason)]) …` and the same for the bell
  (`… string.isequal(window(home).property(kodiios.bell.tmdb),$info[container(50).listitem.…`).
- **Cause:** Kodi does not resolve `$INFO[...]` inside a condition. Its string conditions compare against another infolabel
  when the second argument is a bare infolabel (GUIInfoManager.cpp, string bools: TranslateSingleString of param 2).
  So the show page's "Continue" episode mark (ISSUE-312) and the anticipated-episodes bell never showed.
- **Fix:** both conditions use bare infolabels; the Continue mark matches the show by `ListItem.Property(tvshow.tmdb_id)`
  instead of a `String.Contains` on the folder path with `$INFO`.
- **Test:** test_portrait `test_no_infolabel_markup_inside_conditions`: no `$INFO[`, `$VAR[` or `$ESCINFO[` in any
  generated `<visible>` or `condition=""`. Needs the phone: the Continue mark on a favourite show's episode, the bell.

## ISSUE-332 — Actions can no longer publish releases: r33 built but "HTTP 403: Resource not accessible by integration" (2026-11-15) — blocked on a repository setting

- **Seen:** kodi-ios-portrait run 43681992197 (workflow_dispatch, r33 for ISSUE-316): the executable built; the publish job's
  `gh release create` failed with HTTP 403, and again on a re-run of that job alone. The pull_request run before it
  failed the same way. r32 was published by the same workflow from a workflow_dispatch run on 2026-11-13 (run 43362838057).
- **Cause (likely):** the workflow asks for `contents: write`; a 403 from the releases API means the token was given
  less, so a repository or organisation setting changed after 2026-11-13 (Settings › Actions › General › Workflow
  permissions, or a ruleset on tags/releases). Not visible from this session.
- **Fix:** owner: allow "Read and write" workflow permissions (or lift the rule), then re-run only the failed publish job
  of run 43681992197: the built executable is kept as the run's artifact (no one-hour rebuild). The AirPlay framework
  build (airplay-ios.yml, ISSUE-326) also publishes a release and waits for the same change.
- **Retest:** release kodi-ios-portrait-r33 exists; then pin it (digests checked by download) and build the IPA.
- **Update (owner, 13:30Z):** workflow permissions were already "Read and write" and there are no rules, so the setting
  was not the cause. The publish steps (Kodi, AirPlay framework, IPA) now fall back to tagging the default branch when
  the branch commit is refused, and kodi-ios-portrait takes `from_run` to publish an earlier run's executable without
  building. Run 43719679425 (from_run 43681992197) published r33 on its first try, tagged on b6f75b9 (the fallback was
  not needed): the refusals were tied to tagging 04ffff0; the exact reason is still unknown. Zip 7ebe1377…fb00 and
  executable 091eb4a4…1435 checked after download (arm64 Mach-O) and pinned. Status: worked around.

## ISSUE-331 — Next Episode lagged and asked again; it should pick the next episode by itself (owner, build 486) — fixed in code; needs phone retest

- **Request:** "review the next episode button as it seemed to lag out … it should only show up for tv shows and it should
  simply select the next episode if its downloaded through elementum then it should find and recognize that, if its
  through umbrella it should auto select best source based off the first quality i originally picked".
- **Cause:** the button sent TMDb Helper a link without the show's TMDb id whenever the playing item had no
  `tvshow.tmdb` id (a search by name, slower, and it skipped the fast path that plays a downloaded copy at once), and
  without any sign that it came from Next Episode, so the watch menu asked "How would you like to watch?" again and the
  version page asked for a quality again. A second tap while it was starting started it twice.
- **Fix:** `next_episode.py` takes the show's TMDb id from Continue Watching's entry for the playing episode and adds
  `ios_next=<that episode's key>`; a second tap within 10 s is ignored and a short "S1, E3" notice shows at once; a
  movie never gets it (the button also hides when `VideoPlayer.Content(movies)`). With the TMDb id, a downloaded copy
  (Elementum on the phone or Drive) plays before TMDb Helper loads (fast_copy, unchanged). Otherwise the watch menu
  (`ios_watch_dialog.following`) uses the player the previous episode used, without asking, and passes its quality and
  size; the version page (`deck_picker.next_wanted`) takes the version closest to them (`auto_choose`, the Build Season
  ranking) without showing, and remembers it so the episode after follows the same way. With no saved player it asks
  as before.
- **Not covered:** the last episode of a season does not move on to the next season's first episode.
- **Test:** test_next_episode (FromContinueWatching), test_watch_dialog (next episode reuses the player and quality;
  without a saved player it asks), test_deck_picker (next episode picks the closest quality without the page).
- **Retest:** phone: Next Episode on an Umbrella episode (no menus, same quality), on a downloaded episode (plays the
  copy), and on a movie (no button).

## ISSUE-330 — Continue Watching showed every episode of a show (owner screenshot, build 486) — fixed in code

- **Seen:** "Phony S1, E2" and "Phony S1, E1" as two cards. Owner: "it needs to go by per show and keep the most recent
  episode i watched".
- **Cause:** `ios_continue.entries` listed every started title; each episode is its own entry.
- **Fix:** one card per show, its most recently played episode, matching the show by TMDb id or by name (Kodi's library
  copies have no TMDb id). When an episode is finished, older unfinished episodes of that show stay off the row
  (`show_done`); a later episode played afterwards shows again. Saved positions are untouched.
- **Test:** test_watch_continue (test_one_card_per_show_with_the_latest_episode).

## ISSUE-329 — Settings › Library: four rows the owner no longer needs (owner screenshot, 2026-11-15) — done in code; rig-checked

- **Request:** "remove check drive for problems and download problems, as all problems will show elsewhere … we can also
  remove scan iphone files with refresh library since there is a refresh in the status".
- **Checked first:** the service already scans Kodi Downloads on the iPhone by itself; Library status and the Movies/TV
  pages have Refresh; Download problems opens from Notifications ("Open Download problems" in its help). Check Drive for
  problems was reachable only from Settings.
- **Fix:** the iPhone Files section, Refresh Library, Check Drive for problems and Download problems left the page;
  Library now holds Movies and TV Shows, and focus starts on Movies. So that Drive problems still "show elsewhere",
  the service now posts one Notifications message ("Problems on Google Drive", tap to review the same list) when it
  lists Drive again and finds problems it has not reported before (`library_delete.notify_drive_problems`). The
  scripts stay (the add-on's own settings and the service use them). Lost: choosing another folder to scan from Settings.
- **Test:** test_settings_page (rows gone, Movies first, navigation), test_settings_search, test_library_files
  (test_drive_problem_notice: one message, not repeated, new again after a fix), test_debrid_drive.
- **Rig:** Settings › Library rendered in the desktop Kodi rig: three groups, nothing cut off. Needs a look on the phone.

## ISSUE-326 — AirPlay of a prepared movie slow to start, first try failed (owner log ebc9c063, build 486) — fixed in code; needs phone retest

- **Seen:** casting a prepared (Drive copy) movie took long to start and the first try failed on the Roku; the log shows
  `prepared.mp4 bytes=0-53040145`, "HLS over the file's 36 fragments (… longest 63.0 s …)", `seg0.vtt` answered 503 after
  8010 ms and Apple's player stopping with -12889 "No response for media file in 6s (seg0.vtt)". The movie resumed at
  about 40 min, yet the player first asked for subtitle segment 0.
- **Cause:** a prepared file stores fragments of about 64 MB (6-60 s by bitrate) for efficient Kodi reads. Served as HLS
  over those fragments, Apple's player must fetch a whole fragment (up to 63 s, 49 MB) before it can show it, and one
  slow fragment hits its 6-s timeout. The subtitle server waited up to 8 s for a cue file, also past that timeout, and
  answered the player's early segment-0 request (before it moved to the resume point) the same slow way.
- **Fix (kr_remux.c):** before choosing the prepared route the fragment index is measured; when a fragment runs longer
  than 10 s the movie goes the six-second keyframe-segment route the Roku already uses (picture and audio copied,
  nothing converted; Roku's codec limits still apply only to Roku). Subtitle waits end after 4 s (a retryable 503 inside
  Apple's 6 s). While resuming, a cue file behind the resume point is answered empty at once; once the player reaches
  the resume point the ordinary path returns, so seeking back still gets real captions.
- **Trade-off:** this deliberately breaks the old rule "an unfinished cue is never a blank 200" for cue files behind the
  resume point only, before the player gets there.
- **Test:** test_airplay_long_fragments (wiring) and the C host test test_long_fragments in test_remux.c (a 30-s-fragment
  prepared movie is segmented with keyframe segments ≤ 8.1 s, picture copied; seg0.vtt after priming at 20 s is empty in
  < 500 ms; real captions after the player reaches the resume point); subtitle wait bounds tightened to < 5.5 s; the
  slow-cue test retries after each 503 like a player (CI run 225: its 10-s stall outlasted two 4-s waits).
- **Retest:** phone: AirPlay a prepared movie to the Apple TV and the Roku, from the start and resumed; first try plays.

## ISSUE-327 — 165 "Connection reset by peer" tracebacks filled the log (owner log ebc9c063, build 486) — fixed in code

- **Seen:** 165 Python tracebacks (`socketserver … http/server.py handle_one_request … ConnectionResetError: [Errno 54]`),
  two or three a second whenever a Drive copy played or went to AirPlay; about 40 lines each, most of the 1.1 MB log.
- **Cause:** the Drive proxy's server (`drive_proxy.Server`, which Kodi and AirPlay read Drive copies from) had no
  `handle_error`, so Python's default printed a full traceback each time a reader hung up (Kodi seeks, AirPlay stops a
  range). The stream cache's server (`drive_stream._Server`) already ignores these (build 169).
- **Fix:** the same `handle_error`: a reset, broken pipe, aborted connection or timeout from a reader is ignored; any other
  error is still reported. Less log I/O while playing, and logs readable again.
- **Test:** test_quiet_hangups (both servers stay quiet on hang-ups and still report other errors).

## ISSUE-325 — Settings › Favourites as the Favourites manager (boards K1-K8, owner-approved) — done in code; rig-checked

- **Request:** the owner-approved boards K1-K8 (docs/design/favourites-manager-mockups.html): a manager page from Settings
  with what needs a look (Needs your answer, Not found, Duplicates), each imported list, and Import / Order / Open
  Favourites; K7/K8 pick a title by its poster.
- **Cause of the draft's failure (rig render):** the WIP drew every page as ONE Kodi list whose `<itemlayout>`s had
  `condition="String.IsEqual(ListItem.Property(kind),…)"`. Kodi picks one layout for the whole list
  (`CGUIListItemLayout::CheckCondition` evaluates with DEFAULT_CONTEXT, no item), so every row came out as the first
  layout (grey section captions) and the cards, counts, chips and buttons never showed.
- **Fix:** IOSFavManage.xml is a column of `SLOTS` (70) slots, filled from window properties (`r.N.kind`, `r.N.label`, …);
  each slot holds every kind's drawing (the WIP's layouts, `to_slot` points them at the slot) and shows the one its row
  is; a slot is tapped through its own button (`ROW_TAP` + N). The segmented control is the column's first group. A page
  clears what the last one set (`slot_properties`). Rig fixes on the way: the stat tiles' number colour, row icons'
  path, round count/action/chip pills, the poster row's text full-width unless a chip or action sits at its right
  ("Best guess: The Eminence in Shadow · TV" was cut), "Most likely" sized to its text. `start=ask|missing|dups|list:<name>`
  opens a page directly. Settings › Favourites opens it.
- **Retest:** desktop Kodi rig: K1 landing (stats, Needs a look with counts, Your lists, Manage), K2 Needs your answer,
  K3 Not found (segments, Search, Skip All), K4 Duplicates, K5 a list (segments, stats, ranked poster rows, Added chips),
  K7 picker (three posters, kind · year · seasons, Most likely). Nothing cut off. Not the phone; posters need TMDb art.
- **Test:** test_favourites_manager (no per-row list layouts; every slot has every kind and its tap; every kind the model
  makes is drawn; slots never keep a previous page's values; Settings opens it).

## ISSUE-328 — One Continue Watching entry without a show title emptied the whole row (rig) — fixed in code

- **Seen:** `KeyError: 'tvshowtitle'` in `ios_continue.directory` (plugin.video.kodi.ios.watch): the whole Continue
  Watching row failed to list because one saved episode had no show title.
- **Fix:** a missing title or show title takes the other; an entry with neither is skipped; the row lists the rest.
- **Test:** test_favourites_manager `ContinueRow`.


## Provider fallback integration failure log — PR #32

Real rig testing exposed required Crew artwork imports despite a guarded main artwork helper; restored the pinned dependency. Worker RunScript UUID arguments broke Otaku numeric plugin handles and broad library paths shadowed stdlib calendar; scoped numeric plugin arguments and dependency module paths fix both. Host and rig regressions caught canceled primary searches starting backups, unusable backup quality being treated as cancellation, cached zero-seeder sources being dropped, and verified anime coordinates being rejected again by the picker. Explicit cancellation markers, reusable source-check callbacks and exact authoritative mapping retain original TMDb queue coordinates. Direct downloads validate request ownership and byte ranges and preserve headers; Stream rejects unresolved magnets instead of initiating a download. Final regression and real rig counts are recorded in reports/provider-fallback-validation.json. Live provider/account availability and phone behavior remain unverified.

## ISSUE-351 — PR #32 shipped a syntax error in the startup service (found after merge)

- **Seen:** after PR #32 merged, `service.py` in the app did not parse: its two provider-fallback lines sat between an
  `if` and its `elif` (line 127). On the phone that would have stopped the setup service from starting at all. PR #32's
  commits skipped CI (`[skip ci]`), so nothing compiled the file; six existing suites (notices, service_scoping,
  undefined_names, pinned_addons, speed_fixes, updates_calibration) failed with `SyntaxError` as soon as they ran.
- **Cause:** the hook install was inserted into the middle of an if/elif chain.
- **Fix:** the install now runs after the chain (Umbrella present, whichever source window it has).
- **Retest:** all suites in the workflow run; the six pass again.
- **Test:** `scripts/test_bundle_syntax.py` parses every shipped Python file and pins the order.

## ISSUE-329 — Upcoming timer could delay closing the page — fixed before first commit

- **Seen:** the host `test_speed_fixes.py` regression check rejected the new Upcoming timer's use of
  `Monitor.waitForAbort(1)` while a separate stop event controlled the page lifetime.
- **Cause:** Kodi waits for a script's background threads at exit; that sleep would ignore Back until its timeout.
- **Fix:** use the existing `page_wait.idle` helper, which wakes when the page closes or Kodi exits.
- **Retest:** the page controller tests and the stop-aware-loop regression checks pass. The desktop rendering was
  checked before this wait-only correction; it is not iPhone evidence.
- **Test:** `scripts/test_speed_fixes.py` (`PageLoops`) and `scripts/test_sports_upcoming.py` (controller lifecycle).

## ISSUE-330 — Upcoming could not reach the approved scrolled position — fixed in the desktop rig

- **Seen:** board 11 needs the later days higher in the viewport than the original list's scroll range allowed.
- **Cause:** its 260-unit trailing clearance allowed only about 208 pt of scrolling with the sample's wrapped
  league chips; the approved board scrolls 330 pt before allowing for the extra chip row.
- **Fix:** reserve 720 units after the final day, so the header can scroll away and the later games can occupy
  the approved positions without the tab bar covering their text.
- **Retest:** desktop Kodi 21.3: wheel scrolling and Last Page show Tomorrow and Sat, Nov 21 with complete titles,
  times, counts and source details above the fallback tab bar. Device gestures remain unverified.
- **Test:** `scripts/test_sports_upcoming.py` checks the shared six-game, three-day projection and generated XML;
  the actual scroll range was checked visually in the desktop rig.

## ISSUE-331 — Returning from a game reset the Upcoming filter — fixed in the desktop rig

- **Seen:** choosing NBA, opening its game, then pressing Back restored All rather than the chosen league.
- **Cause:** Kodi calls the parent window's `onInit` again when the child closes; it reset the filter and created
  another timer. The unconditional default focus also discarded the row's navigation position.
- **Fix:** initialize each Sports window once and let Kodi restore its existing focus on return.
- **Retest:** desktop Kodi 21.3: NBA → game → Back preserves the NBA chip, one-game count and selected row. The
  controller regression simulates the repeated `onInit` and checks the existing filter and stop event survive.
- **Test:** `scripts/test_sports_upcoming.py` and `scripts/test_sports_game.py` cover re-entry without new workers.

## ISSUE-332 — A long source description lost its final line — fixed in the desktop rig

- **Seen:** the long-source fixture ended after “Loop Guide, Sports”, clipping “Hub” in the Also on line.
- **Cause:** the estimate allowed too many characters per line beside the Also good badge. The language and
  alternative-provider text needed six actual Kodi lines, while the model reserved five.
- **Fix:** use more conservative wrapping estimates for each badge width, grow the row to fit and provide forms
  for up to nine detail lines. The source title and details remain complete.
- **Retest:** desktop Kodi 21.3: International Sports Network, French Canadian commentary and all three alternative
  provider names now fit, including the final Hub line. Standard board 12's row sizes remain the same.
- **Test:** `scripts/test_sports_game.py` keeps the exact long fixture and checks its required line allocation.

## ISSUE-333 — Two-digit start hours were shortened in the game card — fixed in the desktop rig

- **Seen:** opening the later Manchester City game drew “12:30 …” instead of its complete start time.
- **Cause:** the central clock's 360-unit label was narrower than the existing headline font's 12:30 PM text.
- **Fix:** widen the centered label to 430 units, within the gap between the crest/code columns. Keep the same font
  and center point, so board 12's 7:30 PM appearance is unchanged.
- **Retest:** desktop Kodi 21.3 shows 12:30 PM and the day in full without touching either crest. An offline font
  check of every 12-hour clock string found a maximum width of 386 units.
- **Test:** `scripts/test_sports_game.py` checks the later-day value and enough clock space between the crests.

## ISSUE-334 — Game refresh test assumed mutable provider snapshots — fixed for the updated contract

- **Seen:** GitHub's PR check failed the empty-after-refresh test although all local scripts passed.
- **Cause:** the base branch advanced: Sample now returns independent copies. The fixture edited a returned game
  and expected that edit to change the provider's next response, which the updated contract deliberately prevents.
- **Fix:** have the test provider explicitly return the next empty-source snapshot. The application still reads
  only the public provider methods and needs no change.
- **Retest:** all 137 listed scripts, including the thirteen game-page cases, pass against the actual PR tree
  combined with the updated base. The feature checkout's game-page tests also pass; GitHub is checked after push.
- **Test:** `scripts/test_sports_game.py`, `test_failed_refresh_keeps_seed_and_success_can_remove_sources`.

## ISSUE-335 — Upcoming's timer could replace a failure with loading placeholders — fixed in the desktop rig

- **Seen:** a cold provider failure was drawn once, but the next normal redraw no longer knew the request failed.
- **Cause:** `draw(error=False)` used a temporary argument rather than preserving the last fetch result. With no
  cached data, the periodic redraw selected loading again until another request finished.
- **Fix:** retain the failure flag across redraws; clear it only when a fetch succeeds. Keep cached games visible
  when refresh fails, and distinguish a successful empty result from an unavailable provider.
- **Retest:** desktop Kodi 21.3: advancing the fixture clock by 31 seconds keeps board 15 visible. Repeated failure
  stays on the error screen; Try again with a recovered test provider restores the game list.
- **Test:** `scripts/test_sports_upcoming_states.py` covers persistent error, retries, successful emptiness, cached
  results, stale rows/chips and closing during a fetch.

## ISSUE-336 — State icon backgrounds and error text needed renderer corrections — fixed before commit

- **Seen:** the first desktop render showed a thin seam across a translucent icon circle; automatic body wrapping
  also put Check on the wrong line and used tighter line spacing than approved board 15.
- **Cause:** nine-slice scaling was unnecessary for a circular texture, and the generic textbox's wrap/line spacing
  differed from the approved two-line state message.
- **Fix:** scale the circular mask uniformly and expose the approved description lines separately, preserving the
  complete plain-text message. Draw them at the board's 21 pt spacing and keep both primary controls' focus visible.
- **Retest:** desktop Kodi 21.3: both icon circles are seamless; boards 14–15 match the approved copy, line breaks and
  action positions. Retry and See Leagues show focus feedback without moving the layout.
- **Test:** state projection checks preserve the complete message across the rendered lines; the seam, typography
  and button feedback were checked visually in Kodi, not inferred from a unit test.

## ISSUE-337 — Leagues badges initially referenced unavailable resources — fixed before commit

- **Seen:** implementation review caught references to a 118-unit capsule asset and bold-caption font that the
  existing generator did not supply.
- **Cause:** the approved 44 pt badge's display size was mistaken for an existing texture/font resource name.
- **Fix:** scale the existing circular pill_124 texture and use the existing caption font with bold text markup.
- **Retest:** desktop Kodi shows full league codes and badges in boards 16–17, including the scrolled sections.
- **Test:** `scripts/test_sports_leagues.py` covers generated controls and registration; actual font/texture rendering
  was checked in Kodi. No new asset or font variant was added.

## ISSUE-352 — Sports discovery was skipped for twelve hours after an earlier empty run (owner log 0d2dbf1a, build 544)

- **Seen:** build 544 opened Sports but logged nothing from the discovery walk, although The Loop family and The Crew were installed.
- **Cause:** build 538's walk (the add-ons were not installed then) had saved an empty answer, and the walk is only repeated every 12 hours.
- **Fix:** an earlier answer that listed no add-on at all is retried after ten minutes (`sports_loop.wait_for`).
- **Retest:** host tests only; the phone needs the next build.
- **Test:** `test_sports_loop` (`test_an_empty_earlier_discovery_is_retried_soon_but_a_good_one_keeps_for_twelve_hours`).

## ISSUE-353 — The Play on TV banner's bar sat at one number for the whole first step (owner, build 544: "show progress when it's preparing TV")

- **Seen:** casting a 4K movie took 25-28 s to start and the banner's bar stayed at 22 % throughout; short starts (5-10 s) looked the same.
- **Cause:** one fixed percent per step (`BAR_PCT`), and "usually a few seconds" as the only words.
- **Fix:** the bar climbs the whole time inside each step toward the next step's start (estimates: the native side reports no
  percentage), is lifted by the native phase (opening, inspecting, ready), never goes back, and stops short of full until the TV plays.
  The first step's line names the phase ("Reading the video", "Getting the first seconds ready"). `cast.airplay_outcome` calls a
  `tick` twice a second; a failing tick never stops the start.
- **What the log showed about the slow starts (not changed here):** 4K 10-bit HEVC casts took 25-28 s: the keyframe scan of a prepared file
  that has no saved scan (12-14 s, `segmented: ... (metadata 13926 ms)`) plus the first picture and sound segments read cold from Drive (7-9 s).
  A phone-local show (Naruto) took 5.5 s; a 1080p Umbrella show 10.5 s. Quality is not the cause; file size and where it is read from are.
  The scan is saved after the first cast of each movie, so a second cast of the same movie skips it.
- **Test:** `test_tv_banner` (bar bands, phase floor and words, the controller tick).

## ISSUE-354 — The first cast of a 4K movie from Drive spent 12-14 s scanning for keyframes (owner log 0d2dbf1a, build 544)

- **Seen:** `segmented: 1697 keyframes inside 109 storage fragments give 772 streaming segments (metadata 13926 ms)` on a first cast; 12.4 s on a second
  4K movie; 4 s on 1080p. The scan is saved afterwards (ISSUE-335/346), so later casts skip it, but every library title pays once.
- **Cause:** the scan read each fragment's index with two requests (the 8-byte box header, then the moof) on four connections: about 0.5 s per
  fragment per connection against Drive.
- **Fix (r63, `kr_mp4.c`):** one request of 40 KB per fragment (a fragment's index is about 30 KB; a larger one reads the rest) and eight
  connections. Same parser, same saved result, so the segments are unchanged. Expected: roughly a quarter of the time (about 3-4 s for the 4K movie); to be measured on the phone.
- **Not changed:** the 7-9 s the first picture and sound segments take to arrive from Drive (cold connections; the source reader already adds helper
  connections on a slow link). The next log will show the scan time and, with it, what remains.
- **Test:** the converter host tests (airplay-remux) cover the scan; a phone log gives the time.

## ISSUE-355 — Drive copies would not play after the app had been in the background ("Umbrella streams not working", owner log 46025e07, build 545)

- **Seen:** Phony S01E04 (an Umbrella show kept as a Drive copy) failed to open with `CCurlFile::Open - http://127.0.0.1:62654/drive/... Could not connect to
  server(7)`, over and over. Before it, `JSONRPC Server: Accept of new connection failed: 9` and Elementum's `jsonrpc service stopped ([Errno 9] Bad file
  descriptor), starting it again` (it restarts itself).
- **Cause:** iOS closed the app's listening sockets while it sat suspended (about 25 minutes). The Drive proxy (`drive_proxy`, the loopback server every
  Library play of a Drive copy goes through) was started once and never checked, so it stayed dead until the app was quit and opened again.
- **Fix:** `drive_proxy.supervise` asks the proxy for a page every 4 seconds; one that does not answer is stopped and started again (on the same port when it
  can be, else another; the Home window property follows), and the log says so.
- **Retest:** host tests; on the phone: leave the app in the background for half an hour, then play a Library episode.
- **Test:** `test_drive_proxy_alive` (health probe on a real server, restart on the same port, fallback port, clean stop when Kodi closes).

## ISSUE-356 — Sports discovery never finished: its walk ran on a thread of the page's own script (owner logs 3633b638, 70f32729, builds 544-545)

- **Seen:** with The Loop family and The Crew installed, three logs had no "Kodi iOS Sports discovery" line at all, even after the per-build fix.
- **Cause:** the walk (a minute or more: every folder is a call to an add-on that goes to the internet) ran on a daemon thread of the Sports
  page's RunScript process. Kodi ends that process when the page closes, so the walk died before it logged or saved anything.
- **Fix:** the page only sets `KodiIOS.SportsDiscover`; the service (alive as long as the app) walks 45 s after start and whenever asked
  (`sports_loop.serve`), and logs "started", "walking <add-on>" and one line per folder with its time as each answers, so a log exported at
  any moment shows how far it got.
- **Also (ISSUE-355 follow-up):** a Library play checks the Drive proxy first; a dead one is restarted at once and its new port read, else
  the Drive add-on's stream plays the copy (`drive_proxy.live_port`, `supervise(nudge=...)`).
- **Test:** `test_sports_loop` (per-folder log, the page's ask, the service loop), `test_drive_proxy_alive`.

## ISSUE-357 — Walking The Crew's menu ended the app, and the walk came back 45 s after every start (owner log f8d75848, build 548)

- **Seen:** the discovery walk ran in the service as designed (ISSUE-356) and showed what the add-ons do: The Loop failed (`Invalid params`, after a
  confirm box), Loop TV's own server answered 404 when it registered, Loop Guide listed five buttons (Open EPG, Open Sports Guide, Refresh Guide, Settings, Exit).
  Then, four seconds after "walking plugin.video.thecrew", Kodi started again from the top: the app ended during The Crew's menu.
- **Cause:** not known (no crash report). Because the walk never finished, no result was saved and it was due again 45 s after each start: a repeating crash.
- **Fix (build 549):** The Crew is not walked (`HELD_BACK`); each add-on's walk is wrapped in a marker file (`Guard`), and an add-on whose walk ended the app is never
  walked again for that build; the service walks only when the Sports page asks, not at every start.
- **Test:** `test_sports_loop` (held-back Crew, the guard, ask-only walk).
- **Still open:** the sports data itself. None of the three Loop add-ons gives games on this phone (The Loop errors, Loop TV's server is gone, Loop Guide has only buttons).

## ISSUE-358 — No sports walk until a source is chosen: The Loop blocked for 22 minutes, and none of the add-ons gives games (owner log c22859a4, build 548)

- **Seen:** (build 548, 18:56-19:19) Library shows and AirPlay worked: the Drive proxy served the episode, AirPlay r63 started in 11.5 s, and the saved keyframe scan was
  used ("148 keyframes from this phone's saved scan ... 1 ms"). The sports walk: The Loop took 1352.8 s (22 minutes) to fail with `Invalid params`, Loop TV 1.7 s (its server
  answers 404), Loop Guide listed five buttons; then The Crew's walk began and the log stops.
- **Cause:** The Loop's plugin waits (probably on a dialog nobody sees); a walk can also raise dialogs over the screen. None of the add-ons returned games.
- **Fix (build 550):** `sports_loop.WALK = False`: the service never walks and never calls an add-on until the sports source is chosen. The Sports pages say "Can't load" as before.
- **Test:** `test_sports_loop` (`test_no_walk_runs_while_the_sources_are_not_chosen`).

## ISSUE-359 — Subtitle lines stacked on the TV instead of replacing the old one (owner photo, build 549)

- **Seen:** four caption lines at once on the TV ("[group] Hi, Sharla!", "I'm back doing PI work", "[Sharla]", "Yeah, it's been a stressful time."); the old line did not leave when the new one came.
- **Cause:** each WebVTT cue stayed up until its own end time (a 5 s fallback when a sample has no duration, or a file whose end times overrun), past the start of the next cue. The TV shows
  overlapping cues stacked.
- **Fix (r64, `gm_stream.c`):** each cue now ends where the next one starts (the next cue of the segment, or the first cue after the segment, which is read but not used); cues that begin
  together stay together. Segment by segment the same rule gives the same result.
- **Retest:** the converter host tests (airplay-remux) must still pass; on the TV a new caption replaces the old.

## ISSUE-360 — Sports had no data source (DEC-060)

- **Fix:** ESPN's public scoreboard feed (see DEC-060). First run: `HTTP 400` because the feed rejects a date range; fixed by asking for the plain scoreboard and tomorrow's date; the "Live Now" tile
  no longer splits "1 / more".
- **Retest:** desktop Kodi rig with the live feed (Live Now with crests, scores and clocks; Upcoming; Leagues; the landing): evidence class desktop Kodi rig, not device.
- **Test:** `test_sports_espn` (11), `test_sports_landing`.

## ISSUE-361 — The Play on TV bar reached about 50 % and then the TV played (owner, build 549, with a screenshot)

- **Seen:** the banner's bar (Step 1 of 3 · Opening the video) stopped near half and the TV started at once; the first version of the moving bar (ISSUE-353) was built from three bands per step, with
  step 1 capped at 52 %, and a repeat cast now takes only about 6-11 s.
- **Fix:** one curve for the whole start, tuned to how long this phone's last start took (`KodiIOS.TVStartSeconds`, blended 60/40 with the one before; 14 s until measured), lifted to the native phase's floor
  (reading the video 15, first seconds ready 40, the TV connecting 70), never going back, under 97 % until the TV plays; on playing the bar fills to 100 % for a moment before "Playing on your TV".
- **Not changed:** the native side reports no percentage, so the bar stays an estimate. The 7.5 s cold read of the first segments from Drive is not changed (owner: skip it for now).
- **Test:** `test_tv_banner` (curve, floors, expected time).
- **AirPlay stopping when the phone locks or another app opens (owner):** the 548 log shows a 22-minute cast with the app off the screen playing on ("stays awake for AirPlay", segments served all the way), so
  the framework's silent-audio keep-alive works there. The case that quits is not in any log yet: after it happens, export the log at once.

## ISSUE-357 follow-up — The Loop failed because it was unzipped in place, not installed (owner Steam Deck files + rig, 2026-11-16)

- **Correction:** an earlier message claimed the desktop rig had reproduced the exact "unofficial repository" popup from the owner's phone.
  That rig test used a hand-copied file drop outside any Kodi install process, which is not how the real IPA ships add-ons, so it did not
  actually confirm the phone's cause. The Loop/JetExtractors files from the owner's Steam Deck matched our bundled copies byte for byte,
  ruling out a bad package.
- **Real cause:** the build unzipped The Loop's files straight into the add-ons folder. Kodi then has no record of where the add-on came
  from (no repository origin), and The Loop's own code treats that as untrusted and fails ("Invalid params" in the owner's log).
- **Fix:** only a small pointer add-on, `repository.loop` (The Loop's real repository, pinned with a checksum), is bundled now. The app's
  background service calls Kodi's own `Addons.InstallAddon` once (no confirm box; it is the JSON-RPC method, not the `InstallAddon()`
  builtin) to fetch `plugin.video.the-loop` properly, which brings LoopTV, Loop Guide and JetExtractors with it as declared dependencies —
  proven in the desktop Kodi rig: the live-installed Loop listed real sport links ("Todays Football", "Todays Rugby", schedules) with no
  popup and no crash, where the old unzip-in-place method failed. The discovery walk (`sports_loop.WALK`) is on again.
- **JetExtractors' own protection is untouched.** It still refuses a caller it does not recognize; this fix never calls it directly — The
  Loop calls it the way it is designed to, because The Loop is now a real, properly-installed add-on.
- **The Crew stays held back** (`HELD_BACK`): its own walk ended the app earlier and the cause is still unknown. The per-add-on guard
  (ISSUE-357) still protects every add-on this discovery walks, including The Loop, in case anything regresses.
- **Test:** `test_sports_loop` (`ensure_installed`: installs once, retries bounded, no-op without the repository bundled, never raises),
  `test_provider_addons` (`SportsLock`: only the pointer add-on is bundled, not the Loop files themselves).


## ISSUE-362 — Sports "See upcoming", Upcoming and Leagues did nothing (owner log 6f2ebc1a, 2026-11-16)

- **Seen:** Live Now opened ("no games are live"), but "See upcoming", the Upcoming tile and Leagues did not open; kodi.log: "Activate of window ... refused because there are active modal dialogs".
- **Cause:** the Sports landing and Live pages are `WindowXMLDialog` (modal); Upcoming, Leagues and Game were full `WindowXML` windows, which Kodi will not open over a modal dialog.
- **Fix:** those three pages are `WindowXMLDialog` too (they stack). Verified in the desktop Kodi rig, before and after.
- **Test:** `test_sports_dialogs` (every Sports page class derives from `WindowXMLDialog`).

## ISSUE-363 — Sports had no real games or streams: ESPN gave games but no streams, The Loop had no adapter (owner, 2026-11-16)

- **Seen:** every game said "No sources yet"; the owner wants The Loop family's own source add-on (JetExtractors) as the source of games and streams, not ESPN.
- **Fix:** `sports_jet.py` asks the JetExtractors scrapers (through the add-on's own `get_extractors()`; nothing is worked around), turns each JetItem into merge records, merges them, and plays a source through
  JetProxy (`plugin://plugin.video.jetproxy/play/...?h=`) or Kodi's player. A page waits 18 s, then shows what has answered; slow scrapers finish in the background. ESPN stays in the app (`KODI_IOS_SPORTS=espn`).
- **Unknown until a phone log exists:** JetExtractors may refuse a caller that is not The Loop. The first build logs why (`Kodi iOS Sports: jet: ...`: scraper counts, names, a few titles; never a stream address). If it refuses, the
  fix is on The Loop's side (a prompt for the owner's agent), not a workaround here.
- **Test:** `test_sports_jet` (titles, leagues, state, records, merge of two scrapers, failing and slow scrapers, nothing-answers, JetProxy path).

## ISSUE-364 — Sports said "The sports add-ons didn't answer": our script could not import `requests` (owner build 552 log 916e0a6a)

- **Seen:** every Sports page showed "Can't load sports right now"; the log said `jet: no scrapers (JetExtractors is not installed (ModuleNotFoundError: No module named 'requests'))` although
  JetExtractors 3.3.33 and requests 2.31.0 were both installed.
- **Cause:** Kodi puts a module add-on on the python path only for an add-on that declares it. The Sports script is not JetExtractors, so JetExtractors' own imports (requests, bs4, dateutil...) failed.
  JetExtractors was never asked anything, so this says nothing yet about whether it accepts our caller.
- **Fix:** `sports_jet.add_module_paths` adds the module folder of JetExtractors and of every add-on it requires, recursively, from their addon.xml files; a missing one is skipped.
- **Test:** `test_sports_jet.ModulePaths`.

## ISSUE-365 — Sports: JetExtractors failed with "No valid addon id could be obtained" (owner build 554 log a01ae2c6)

- **Seen:** with the modules importable (ISSUE-364) every page still said "Can't load sports right now"; log: `jet: no scrapers (JetExtractors refused or failed (RuntimeError: No valid addon id could be obtained...))`.
- **Cause:** JetExtractors asks Kodi for "the current add-on" with a bare `xbmcaddon.Addon()`. Our scripts run through `default.py`'s `runpy`, where Kodi cannot tell which add-on that is (the same cause as the Library status failure in the build 159 log, test_library_status.EveryScriptNamesItsAddon),
  so it raises. (A first guess, that only a page's worker thread was the problem, was wrong; a separate script alone does not fix it.)
- **Fix:** Jet's work runs in its own script `sports_jet_run` (a page's thread is not used, and the page only reads the answer from a Home window property: partial answers after 6 s, the rest as they come, 2 min reuse; playing
  a source goes the same way), and while that script runs `sports_jet.named_addon` makes a bare `Addon()` mean this add-on (`service.kodi.ios.bootstrap`). JetExtractors is not changed and its own checks stay; this only says who we are.
  If it still refuses, the next step is a prompt for The Loop's side with the exact error.
- **Test:** `test_sports_jet.Remote` and `NamedAddon`.

## ISSUE-366 — Sports: tapping a stream did nothing (owner, after JetExtractors accepted the add-on)

- **Seen:** games list from JetExtractors (owner's config.py change on their side), but no stream opens.
- **Found so far:** the Live page handed whatever `sports_provider.play` returned to `xbmc.Player().play`; the Jet route returns `True` after starting the play script, so Live would try to play "True". Fixed (skips `True`).
- **Still to check on the phone:** the Game page route (`sports_jet_run play`) and what `expand()`/JetProxy do with a real stream. Needs the kodi.log from just after a tap (look for `jet: play failed` or `sports: playing`).
- **Test:** `test_sports_jet.LivePageDoesNotPlayTrue`.

## Sports build 557: source tap fails and collection work repeats — 2026-11-16

Owner build 557 log confirms an asynchronous Jet play request returned True and Live Now passed it to Player.play; ResolveURL was installed but absent from the script import path; failed extractor resolution could pass a webpage to Kodi. Load ResolveURL's declared dependency graph, accept only actual playback strings at the page boundary, and reject unresolved links. Forced refresh now joins an active collection, with a process-wide file lock preventing simultaneous interpreter scans. Keep existing results during refresh and avoid rewriting unchanged page properties. Provider outages in the log remain upstream failures; these changes cannot guarantee their availability or phone frame rate.

All 14 sports suites pass (179 tests). Seven focused regression cases cover dependency loading, the asynchronous acknowledgement, refresh joining and failed/successful link resolution. Existing mock window failures exposed the need to cache previous properties within each page; corrected and all suites rerun. Owner also approved review/merge of PR #44 and one combined testing IPA. PR #44 merged as 9b276e7 after its 265 Python tests and project check passed. Next: integrate newer sports/subtitle source with main, run native candidate CI, verify/pin its framework, then package and verify the IPA. Actual iPhone playback/scrolling/AirPlay checks remain pending.

## Drive startup follow-up — optional index admission blocks playback (2026-11-16)

Build 554's first decoded picture was queued 4.168 s after Play, while the streams-ready
poll logged 3.2 s. First display scanout was not measured. Index capture synchronously
revalidated Drive metadata and persisted the optional cache before returning player bytes.
The proxy now performs that admission in bounded background work, preserving live identity
checks before reuse. Added blocked-validation/changed-identity/bounded-admission regressions;
25 index + 25 proxy + 9 timing tests and check_project pass. Five-run loopback medians with
200 ms metadata: cold 0.4098 → 0.2021 s, warm 0.00108 / 0.00137 s. This is a fixture,
not iPhone evidence. Full findings and device gaps: DRIVE-STARTUP-AIRPLAY-PROGRESS.md.

## AirPlay audio without completed TV video — source fix (2026-11-16, build 554)

Receiver fetched audio and converted init, retried converted segment 0, and received zero video
bytes before AVPlayer failure at 32.5 s. Phone-only copied video must not count as TV picture.
After MP4 sample-scan failure, the storage-index plan (up to 70.3 s) also drove conversion,
making a first converted segment much too long. The failure card blamed Drive using I/O from
a different copied-video read-ahead; zero converted-cursor I/O does not rule out shared-cache
waits. Exact scan-failure cause and encoder-versus-shared-wait split remain unproven.

Fix: separate six-second converted timeline plus matching audio routes/cache keys; preserve
copy keyframe windows, packet quality and selected subtitles. Diagnose converted failures
only with that lane's measurements; add shared-cache wait metric. Same host fixture fails on
old source (32-s conversion window) and passes fixed (6-s windows, all 768 frames, A/V bounds,
caption drawing, exact copied packet digest, seek/cancel/recovery). 375 related native checks
and 265 Python tests pass. Device success remains pending; no native pin/release/IPA change.

Retained validation failures: main service SyntaxError required PR #42's existing prerequisite;
native string-wiring assertions needed audio-route updates; initial continuity assertion
misinterpreted the first packet edit-list anchor (all later pairs and boundaries now checked);
standard rig setup lacks sudo; first desktop harness used an unsupported JSON-RPC option.
Detailed evidence/remaining checks: DRIVE-STARTUP-AIRPLAY-PROGRESS.md.

## Combined build integration: portrait source digest mismatch — 2026-11-16

 38dad1e is pushed on PR #43. Native candidate run 43907784636 tests and builds that source, including r64 subtitle changes and PR #44's separate six-second converted timeline. No IPA has been built yet. The ordinary import CI caught a portrait patch digest mismatch: PR #44 adds an optional first-frame logging marker, but the approved r33 executable was built without that marker. The testing branch now retains the exact r33 patch and pin together; the marker remains in main for a future Kodi executable build. This does not remove the Drive admission or native AirPlay playback fixes; first-picture timing remains explicitly unmeasured. test_smooth_pages passes after restoring that consistency.

Native infrastructure failure retained: candidate run 43907784636 passed host tests but GitHub canceled its unassigned macos-15 ARM64 compile after 15 minutes: "The job was not acquired by Runner of type hosted even after multiple attempts"; annotations report ARM64 capacity constraints. Retry compilation on the documented macos-15-intel image (Xcode 26 available). A manual reuse_host_run option verifies the earlier host job succeeded and the entire migration/airplay-ios Git tree is identical before allowing the compile; default PR runs still execute the full host suite. This reuses evidence, not an older binary.

## Build 561 artifact validation: signed versus unsigned r33 comparison — 2026-11-16

The private verification helper initially compared the unsigned packaged executable to the signed r33 pin. It now verifies the pinned original archive/binary and compares the exact result of the existing unsign function. One signature command removed; all other bytes match. Release SHA, ZIP CRC, repaired source and exact r65 framework checks pass. Build 561 published; device acceptance remains pending. No app change or extra IPA was needed.

- **Update (owner log b7b8ef70, build 557):** games load (9 scrapers: LiveFeeds 229 games, Embedsport2 160, ...). Every tap chose Embedsport2, whose own stream request to its helper host failed on the phone (`[SSL] unknown error`),
  while other scrapers list the same matches; and quick taps raced on one Home window property (`KeyError: 'play'`, 3 times).
  **Fix:** a game's source now carries the other add-ons' play values as `alts`; `play` tries the source's own add-on and then up to four others until one opens (one log line per failure, no addresses); each tap uses its own
  property. **Not fixed (not ours):** Embedsport2's helper server failing on iOS. **Test:** `test_sports_jet.Fallback`, `test_sports_merge` (unchanged and still passing).

## Build 563: Sports playback candidates and repeated snapshot work — 2026-11-16

A 36-second scraper run contained upstream DNS failures; Leagues and Upcoming called the provider repeatedly while partial data was available. Snapshot reuse avoids repeated waits and briefly caches the same merged result, invalidating when the snapshot changes. The adapter also abandoned sibling streams after one ResolveURL failure and passed the original embed URL after a successful resolution. It now tries nested candidates and the scraper’s own resolver, passes the resolved address, and combines resolver/extractor headers for Kodi or JetProxy; app-owned failure logs omit exception URLs. The full sports suites pass. Desktop Kodi 21.3 with 300 synthetic games rendered both pages, reused one merge across four provider calls, and played a local video after a failed first mocked resolver and again via a mocked scraper-owned fallback. No live-provider or iPhone acceptance claim. Evidence: reports/sports-563-rig-validation.json.

Rig follow-up: a Python optimized-mode assertion initially skipped a synthetic probe; explicit runtime checks and two independent reruns corrected that harness error. Two orphaned desktop Kodi rig processes also competed for port 8089; only those test processes were stopped, the rig was restarted, and the final probe passed. These were rig issues, not diagnosed phone failures.


## Sports provider refusal repeats after refresh — 2026-11-17

- **Seen:** build 566 repeatedly displayed JetExtractors refusal dialogs during Sports refresh; independent listings continued.
- **Cause:** every collection launched JetExtractors again, and the previous in-memory pause only handled one refusal string for the current Kodi session.
- **Fix:** explicit ban or authorization refusal pauses JetExtractors for six hours in a profile file and Home-window property; a changed build or expiry permits another attempt. Paused playback skips JetExtractors and allows alternate sources. This does not lift a ban or restore access.
- **Test:** `test_sports_pause`, `test_sports_independent`, and `test_sports_playback_repair`; phone validation remains pending.

## Independent sports playlist rejected — 2026-11-17

- **Seen:** build 566 phone log and host checks show HTTP 403 on the initial HLS playlist before Kodi requests segments.
- **Cause:** unknown. Player embed exposes a playlist URL; header, cookie, URL-query and access-decision requirements are not established. Host response passed through an intermediary; no conclusion about the upstream decision is justified.
- **Fix:** unresolved; no protection bypass or speculative playback change.
- **Test:** `test_sports_independent` covers header propagation at resolution and safe failure diagnostics, not successful live playback.


## Import test batch: intermittent stream accounting assertion — 2026-11-17

- **Seen:** `test_stream_loop.py` reported 0 rather than 100 served bytes once during the 173-command batch; the same suite passed immediately when rerun alone.
- **Cause:** not established; the failure occurred in the existing asynchronous stream accounting assertion.
- **Fix:** none made for this unrelated intermittent failure.
- **Test:** standalone `python3 -B scripts/test_stream_loop.py` passed; retain this observation for future investigation.

Public reference investigation: a plaintext Kodi extractor describes a source-issued access-grant playlist for one embed format; the currently observed embed did not contain that grant marker. A separate Android WebView project names the embed host. Neither establishes the cause of this phone’s 403 or proves a working stream; no third-party code was copied.


## FawaNews independent source candidate — implementation pending validation

- Seen: owner Deck shows FawaNews local-proxy playback, while phone StreamsCenter returns 403.
- Cause: providers differ; FawaNews has no explicit schedule in the extractor, so existing Sports classification drops unknown-time entries.
- Fix candidate: independent FawaNews parsing matched only to unique live ESPN schedule events; isolated MIT local proxy from the owner Deck bundle, no JetExtractors authorization import; direct ffmpegdirect HLS handoff and existing script lifetime handling.
- Test: test_sports_fawa, existing Sports tests; real rig proxy playback pending. No phone or real-playback claim.


## Local FawaNews HLS resource paths rejected by FFmpeg — candidate fix

- Seen: real Linux Kodi ffmpegdirect 21.3.8 / FFmpeg 9 rejected proxy segment addresses with a query encoded into the pathname.
- Cause: exposed local URL did not end in an allowed media extension.
- Fix candidate: new loopback proxy assigns opaque media-suffixed paths and keeps the complete source URLs server-side; shares session and headers for playlists, segments and URI attributes. No token mutation or authorization bypass.
- Test: test_sports_hls_proxy uses a real controlled HTTP server and verifies master, media, key and segment traversal with headers/cookies and unchanged query. Real playback retest pending.

- Real retest: Linux Kodi with ffmpegdirect 21.3.8 / FFmpeg 9 played an actual FawaNews source through the new proxy; after initialization time advanced 9267.7 -> 9272.7 -> 9277.7 -> 9282.7 in five-second intervals and remained playing. This verifies desktop playback, not stream identity or iPhone behavior. Removed the unused vendored proxy after replacement.


## Shared Loop proxy media-path compatibility — rig verified candidate

- Seen: fresh unmodified Loop route reached ffmpegdirect but FFmpeg 9 rejected local resource paths; extension-only patch then produced segment failures.
- Cause: local proxy embedded query strings in pathname, and variant flattening returned relative media references without retaining their child-playlist base.
- Fix candidate: version/hash-guarded compatibility patch gives local resource aliases media suffixes and preserves exact original references; variant resolver rebases child media/key references before flattening. Only two readable proxy modules change; authorization and caller identity are untouched.
- Test: test_sports_loop_proxy_compat, test_sports_loop_routes, actual fresh Loop/FawaNews first-link rig playback. Kodi speed 1, time advanced 1:41:53 -> 1:42:08 across fifteen seconds. No claim that all scrapers or iPhone are verified.


## Sports cards lacked normal Loop plugin routes — catalog integration checkpoint

- **Seen:** normal Loop playback worked in the rig, but our cards still used direct JetExtractors discovery under the bootstrap caller.
- **Cause:** the real plugin listing/route handoff had no catalog adapter.
- **Fix:** discover native Loop Scraper Zone listings, schedule-match unambiguous team pairs, retain exact plugin routes, and dispatch through normal Loop. Skip replay/account menus. When Loop is installed, avoid direct bootstrap Jet imports and the inferred-live independent StreamsCenter listing.
- **Test:** test_sports_loop_routes covers discovery, ambiguous matches, exact route/card preservation and no direct Jet import. Real desktop scan discovered 43 eligible routes; Upcoming displayed 61 games. Actual card tap reached Loop; selected source returned HTTP 403. This establishes UI dispatch, not successful playback for that source or all providers. Upcoming initial-error recovery and asynchronous playback fallback still need work.


## Sports Upcoming stayed in error after late scan results

- **Seen:** real Loop scan produced its first usable result after the page's bounded initial wait; Upcoming remained in error until Retry.
- **Cause:** the periodic timer only redrew old page data.
- **Fix:** timer retries failed/uninitialized data loads through the existing guarded refresh; closing the page prevents retry.
- **Test:** test_sports_upcoming_states covers late recovery and closed-page suppression; fresh real desktop scan recovered automatically to 57 games without a Retry tap. Later snapshot contained 61 upcoming games and no confirmed live games.

## Different native Loop providers collapsed into one unknown-quality card

- **Seen:** several unrelated Loop providers appeared as one source because each reported blank quality/language; asynchronous native-plugin failures could not reach synchronous fallback.
- **Cause:** source merge treated identical missing metadata as proof of the same stream.
- **Fix:** native Loop records retain separate selectable routes with unique source identities; unknown quality is stated plainly and receives no Best claim. Existing synchronous alts behavior is unchanged.
- **Test:** test_sports_merge verifies separate choices and identities; test_sports_game verifies readable missing-quality copy. Real desktop game page displayed four separate provider buttons without clipped text. Native plugin dispatch is not proof that a source plays; automatic fallback after asynchronous native failure remains unresolved.


## Slow native Loop workers outlived the collection lock

- **Seen:** real native Loop discovery needed roughly 113 seconds, while refreshes started another collector after the original 40-second wait; the new collector overlapped older workers.
- **Cause:** run_script released its process lock and marked the snapshot complete after a bounded wait even though provider workers were still active.
- **Fix:** retain scan ownership until completion, update the heartbeat while waiting, and honor Kodi shutdown. Page waits remain bounded. Upcoming and game timers reread incremental snapshots without forcing a new scan.
- **Test:** test_sports_playback_repair checks lock ownership throughout late completion and release afterward; test_sports_upcoming_states/test_sports_game cover incremental results without another forced refresh. Real rig retest pending.


## Background native channel catalogs interrupt Sports pages

- **Seen:** native Loop Foxxy listing displayed a modal progress dialog over another Sports page.
- **Cause:** source discovery included standalone channel catalogs and several replay menus that cannot yield schedule-matched game cards.
- **Fix:** omit Foxxy/CDNLiveTV channel catalogs and explicit legacy Video replay menus from automatic game discovery; their original add-ons remain available normally. No third-party dialog or authorization code modified.
- **Test:** test_sports_loop_routes checks replay/account/channel menu exclusion. Fresh rig candidate scan/visual retest pending; retain the observed failure rather than claiming every native catalog is quiet.


## Native Sports opening acknowledged before fallback could observe failure

- **Seen:** a card dispatched Loop but downstream 403/404 occurred asynchronously, after the old synchronous fallback returned success. Distinct buttons helped manual selection but not automatic routing.
- **Cause:** Player.play acceptance is not AV startup.
- **Fix candidate:** Play best available ranks reported quality and provider priority, puts native Loop routes into Kodi's video playlist, and lets native playback skip unplayable routes. The observer only reports playing after AV startup/video state, then clears remaining entries so the game does not replay from another provider. Non-native alternatives retain the existing resolver door; user Stop prevents another fallback. Manual provider choices remain available. Native nested-link choosers can still require selection.
- **Test:** test_sports_loop_router, test_sports_game and import-review registration. Real Kodi controlled plugin test: failed route skipped, next fixture video played (1.0 -> 2.03 -> 3.03 seconds), remaining playlist empty without stopping video. Test-only validator accepted a separately named fixture addon, with no identity/auth changes. This is not a live-provider success claim. Real card/queue retest pending.

## Kodi playlist timeout carried into a later Sports request

- **Seen:** controlled all-failed queue followed later by a failed-first/good-second queue aborted before the good entry.
- **Cause:** upstream Kodi 21.3 PlayListPlayer.cpp leaves the consecutive-failure timestamp/counter after the no-playable-items branch; the default elapsed-time threshold can abort a subsequent queue at its first failure. Verified in source and rig.
- **Fix candidate:** packaged system advancedsettings sets playlisttimeout to 0, keeping Kodi's retry-count cap and profile overrides. App queue monitoring still has its own opening timeout, but cannot interrupt a blocking native Player.play call. This changes the system default for playlists, not authorization or provider rules.
- **Test:** test_customized_ipa checks the installed setting and receipt hash; repeated controlled native routing succeeds in the restarted rig using that packaged default. Native/iPhone behavior remains unproven.

## Rig process exited during simultaneous native plugin initialization

- **Seen:** third stress scan ended the private Kodi process as eight Loop Python interpreters initialized together; cgroup reported no OOM kills.
- **Cause:** unproven; no usable native crash backtrace captured.
- **Mitigation candidate:** limit native Loop discovery to two concurrent starts and prioritize providers already seen returning matched games. Direct extractor concurrency is unchanged.
- **Test:** test_sports_loop_routes checks peak native concurrency of two. Fresh real scan underway; this is not a proven native crash fix.


## Automatic queue's real Loop opening still stalls — unresolved

- **Seen:** Play best available from a real game card logs seven native choices, then shows Kodi busy opening; controlled separately named plugin fallback succeeds.
- **Cause:** unknown; native Loop initialization/GUI calls, observer callbacks and overlapping listing are candidates, not diagnoses.
- **Fix:** unresolved. Async payload now preserves the queue and UUID ownership; old requests cannot clear a replacement queue.
- **Test:** test_sports_loop_router covers payload roundtrip and cancellation/replacement; controlled Kodi fixture proves native skip/AV cleanup, not Loop success. Real provider opening remains blocked. No IPA or completion claim.


## Direct Loop playback missed the shared proxy repair

- **Seen:** owner requested a phone test by opening The Loop directly, outside our Sports pages.
- **Cause:** hash-guarded proxy preparation only ran from our playback handoff, so direct addon playback could still import the original proxy files.
- **Fix:** startup worker prepares the same two recognized readable proxy modules after a short abort-aware delay, without listing menus or touching authorization/configuration. Legacy menu discovery is disabled because the on-demand native catalog supersedes it. Native dispatch/collection no longer enters the bootstrap bare-Addon replacement context.
- **Test:** test_sports_loop_routes covers startup preparation, shutdown and secret-safe failure; test_sports_loop covers disabled default/explicit diagnostic mode; test_sports_loop_router covers native context and staged handoff. Phone direct-addon playback remains to be tested.

## Resolved media HTTP errors did not advance the native source queue

- **Seen:** a plugin can resolve successfully, then its media HTTP request fails; native resolver skipping alone did not advance that case.
- **Cause:** this real Kodi build delivered Started/Stopped before AV startup without the expected Error callback.
- **Fix candidate:** pre-AV media failure advances an explicit candidate cursor, reconstructs a cleared playlist when necessary, and preserves current request ownership across independent alternatives. Stale requests are discarded. Playback dispatch is staged until the Sports modal stack closes.
- **Test:** controlled actual HTTP 404 -> fixture video succeeded and advanced 1 -> 2 -> 3 seconds with no remaining queue; test_sports_loop_router/test_sports_game cover failure, ownership and deferred dispatch. Actual Loop/card dialog wait remains unresolved; debugger captured the provider waiting in Dialog.select/CGUIDialog.Open, not an established network wait. No universal source or iPhone success claim.


## ISSUE-367 — Sports needs ESPN games with Crew playback (2026-11-17)

Seen: owner phone report confirms Crew plays; build 567 log opens live HLS with inputstream.adaptive, H.264/AAC decoding and fullscreen about 2.2s after OpenFile. The log does not independently attribute the opener; Loop's analytics observer runs globally. Loop still refuses its recorded repository origin. Owner chooses Crew and American ESPN leagues only, filters/motorsport/boxing later.

Cause: existing catalog discovers Loop routes and creates games only when a source lists a matching pair. It has no Crew adapter, and source absence prevents scheduled games appearing. Native unknown-quality Crew routes would also collapse behind one source.

Fix candidate: read Crew's normal plugin directories, retain exact native playback routes, publish authoritative selected ESPN schedule before source discovery, overlay uniquely matching sources while retaining ESPN ids/scores/status, and keep native choices distinct. Crew-only playback does not initialize Loop/JetExtractors. Reuse existing Live/Upcoming/Leagues/game UI; no category/filter redesign.

Test: new test_sports_crew_routes.py (registered in import-review) covers matching, dates/league separation, native identity/route validation, Crew priority, no Loop calls, source-free/empty schedule snapshots and American league selection. Full workflow suite and serial rig retest pending. Parallel rig source scan exited the process after the first 75-game schedule published; source matching and live playback are not yet proven. Do not mark device integration fixed from listing success.


ISSUE-367 validation follow-up: 179 import-review commands passed; all 23 affected Sports suites reran with no failures and the final Crew regression suite has 23 passing cases. check_project passes. Selected ESPN schedule published 75 upcoming games in 1.25s (zero live). Exact routes include Crew's content=addons selector; stripping it would incorrectly select movie scraping (observed in an initially incorrect private fixture, corrected before accepting the result). Actual Upcoming → game card → Crew source → native Crew sports player → VideoPlayer played owned fixture media at speed 1, time 0 → 0.602 → 1.604s. No real broadcast/source match was verified in that schedule; phone acceptance is pending.

Discovery/playback resource handling: serial bounded Crew traversal skips search/replay/account menus and yields to new play ownership or active video; a per-listing Home marker clears in finally and playback waits up to 10s for the outstanding listing. Tests cover preemption, marker cleanup, wait, complete query retention, aliases/ambiguity/date/league, missing Crew and failed source discovery retaining the ESPN schedule. Crew-only real pages and collector do not call Loop, direct Jet or the independent adapters.

Failure retained: both broad parallel and serial native scans exited the desktop rig; GDB captured SIGSEGV in Python 3.14 PyThreadState_Swap called from CPythonInvoker::onExecutionDone. Another startup stopped in PyEval_RestoreThread. No OOM was recorded. This is a host-runtime failure, not proof of equivalent failure or success on the iPhone's Python 3.11. Final controlled UI check used private background-addon isolation/minimal Home, with Crew files unchanged. No production Python/Kodi binary patch, authorisation change, IPA or merge. See reports/sports-crew-validation.json.

## Build 568 Sports repeated discovery and refresh — 2026-11-17

- **Seen:** owner log captured three complete Crew scans lasting 150, 146 and 177 seconds, each with zero matched streams, followed by another. It also shows ignored taps during dialog closing; no causal link to discovery is established. The owner reports Crew works, but this log contains no video-start event.
- **Cause:** Crew discovery included leagues with only upcoming ESPN games, and opening Upcoming, Leagues or a game forced a new scan despite a fresh snapshot.
- **Fix:** use ESPN for both upcoming and live games, but start Crew discovery only for live games and their leagues; no live games means no Crew root listing. Reuse fresh snapshots on page entry, keep explicit refresh, and recheck stale snapshots after 45 seconds. A long scan can still delay reflecting an ESPN state change until it finishes.
- **Retest:** regressions cover zero live games, mixed live/upcoming leagues, cached snapshot expiry and no forced page-entry refresh. A real ESPN host check returned 75 upcoming, zero live, and made zero Crew calls. First test run failed because older window tests blocked forced refresh; updated them to block the actual background reads and reran. iPhone smoothness, real live source matching and cancellation during startup remain open.

## Sports stop while a native source is opening — 2026-11-17

- **Cause:** Kodi can emit the same pre-AV stopped callback for a user stop and a failed media open. Treating it as a failure could start the next source after cancellation; an ambiguous timeout or empty queue could also trigger an independent alternative.
- **Fix:** cancel on ambiguous Stop, timeout, unclassified empty queue or generic dialog; only a definite playback-error callback advances the native queue. Some real failed opens that Kodi reports only as Stop now require manual retry.
- **Retest and limitation:** focused regressions cover stop, timeout, dialog, definite error and replaced request. A desktop Kodi 21.2 slow HTTP fixture initially reached a RuntimeError after the stop and could have triggered another adapter; after fixing the timeout, it returned InterruptedError and did not invoke the second source. Kodi took about 21 seconds to unwind, so immediate stop and iPhone behavior remain unproven.
- **Diagnostics:** ESPN scheduling and Crew source traversal now log elapsed times and aggregate counts without URLs or headers. The test IPA workflow now preserves older test releases instead of deleting them.
## ISSUE-368 — Crew live title decorations prevent ESPN matching (2026-11-17)

- **Seen:** a desktop Kodi rig showed an ESPN-live college basketball game in three Crew provider listings, but the collector matched no sources for the observed decorated titles.
- **Cause:** provider-added live text, a half clock or an Eastern broadcast time became part of a team name or was parsed as a team separator.
- **Fix:** remove only the observed decorations before comparing both teams against ESPN names and aliases; reject ambiguous games and different teams.
- **Retest:** with Crew active, a rig collector matched three native routes for the real game. Regression tests cover the observed titles, distinct and ambiguous games, and source collection through direct and nested routes. This does not establish video playback or iPhone behavior. Automatic Crew activation beneath Sports remains open.

## ISSUE-369 — Crew listing needs its Kodi container beneath Sports (2026-11-17)

- **Seen:** outside Crew, real provider folders returned no results; when Crew was active, listings included a live ESPN game. Kodi refused to activate Crew after the Sports modal was already displayed. Crew also opened a non-cancelable busy dialog during some background listing requests, blocking Sports interaction.
- **Fix candidate:** open Crew's normal Kodi container before the Sports dialog, bound the startup wait, and tie discovery to a session token. Close the Sports-owned scan on exit and restore the preceding container if this session opened Crew. During a Sports-owned listing only, dismiss Crew's blocking busy dialog; stop doing so for playback ownership. Playback requests cancel the scan before the native handoff.
- **Rig retest:** actual Sports dialog over Crew found three routes for one live game. Back during an active listing closed Sports and returned to Home; another test restored the previous video folder, and a pre-existing Crew folder remained open. Quick exit/reopen started a fresh scan. A controlled immediate playback handoff retained Crew and ownership while the Sports script closed. The current in-flight request can finish after exit. A separate existing Kodi modal can prevent activation; a desktop rig cannot establish iPhone responsiveness or video playback. Visual review in the custom portrait skin and device testing remain pending.

## ISSUE-370 — Live source handoff and unresolved Crew list expressions (2026-11-18)

- **Seen:** a real Live Now source tap reached Kodi VideoPlayer but no video started; its input was an unresolved `$doregex[makelist2]` expression. All 24 sampled Crew source choices had the same structural form. A private attempt to resolve one through Crew's native directory action returned a listing error.
- **Cause:** the Live Now page previously dispatched native playback before dismissing its Sports modal stack. This ordering could block the native picker. The separate reason Crew exposes unresolved list expressions as playable entries remains undiagnosed.
- **Fix candidate:** stage native dispatch until Live Now and its modal stack close, matching the existing game-page handoff. Preserve normal direct-source behavior and report dispatch failures without private data.
- **Retest:** the actual Live Now tap closed the page and reached Kodi VideoPlayer, but the unresolved expression did not play. Focused tests cover modal/dispatch ordering, direct playback and failure notification. Full real-provider playback, safe fallback, portrait review and iPhone validation remain open.

## ISSUE-371 — Crew resolver cache is invalidated between Sports league scans (2026-11-18)

- **Seen:** an ESPN-live source selected from Sports reached Kodi with Crew's unresolved `$doregex[makelist2]` expression. The same source plays when opened through Crew after its normal parent menus are reopened.
- **Cause:** Crew clears its whole regex resolver table when each league root opens. Sports collects more than one league, so a saved route from an earlier league can outlive its resolver entry.
- **Fix:** retain the genuine Crew menu ancestry and ESPN team match with each native choice. Immediately before play, reopen the ordinary Crew path and accept only a uniquely matching fresh route. The automatic queue stages one refreshed candidate at a time, because refreshing a later league can invalidate an earlier candidate. Unknown, ambiguous, replaced, stopped or timed-out handoffs cancel safely.
- **Test:** `test_sports_crew_routes.py` covers stale-route renewal, ancestry validation, ambiguity and ownership replacement; `test_sports_loop_router.py` covers one-at-a-time staging and confirmed-error progression. In the portrait desktop rig, actual Sports Live Now → NHL → Buffalo–Philadelphia → Crew feed played H.264/AAC at 1080p with time advancing past 49 seconds. A second real Ottawa–Winnipeg route reached Crew's normal feed picker, but its selected feed did not produce video in this run; it is retained as an availability result, not treated as a routing success. iPhone playback, cancellation and source failure behavior remain to be tested.

## ISSUE-372 — Build 575 phone cards have no source choices before discovery ends (2026-11-18)

- **Seen:** owner sees ESPN cards without Sports sources, then plays manually in Crew after several failed links. Phone log identifies build575; NHL returns36 matched streams after53.37s, while NBA/NCAAB/FullLiveSites each visit0folders. Both completed Live Now visits end before the first discovery completes. Direct Crew later opens media with H.264/AAC.
- **Cause:** unresolved. The category gate and session cancellation can explain later categories not starting when Sports closes; this needs reproduction. The log does not prove incorrect team matching, permanent source failure, or which direct provider succeeded.
- **Fix candidate:** scan one Crew folder at a time, rotate among live categories after each folder, and publish partial category matches immediately. Each category retains its own traversal, unique matches, folder limit and cancellation checks. A slow individual listing can still block the next turn.
- **Test:** Crew scheduling regression checks category rotation and partial publication; Crew and Jet suites pass. Actual phone discovery, exit/reopen and live playback are not yet verified. The remaining roadmap covers game routing and fallback.

## ISSUE-373 — Crew segment proxy service removed during packaging (2026-11-18)

- **Seen:** build 575 phone log contains 28 segment-proxy-service-not-running failures across seven streamer names.
- **Cause:** the verified pinned upstream Crew manifest declares `service.py`, but the provider lock instructs packaging to remove Crew's service. The pinned launcher starts Crew's service, which starts the segment proxy. Build 565 also contained Crew without the declaration, so merely changing the lock for newly installed add-ons does not repair an already bundled copy.
- **Fix candidate:** preserve the pinned Crew service as the exception in DEC-064. For an existing pinned-version Crew copy, restore its upstream service declaration only after confirming the launcher matches the verified archive; reject a different version or launcher. Other provider services stay disabled.
- **Retest:** the genuine upstream archive digest and rig launcher/module files matched. With the original service declaration restored, a normal Kodi restart published Crew's segment-proxy port and the proxy accepted a loopback connection inside the isolated rig. A direct script launch failed because Kodi did not provide normal add-on identity; it is not used. A build 565 staged-copy check restored the declaration idempotently. This does not establish that the service starts on iPhone or that any particular source plays.

## ISSUE-374 — Round-robin Crew discovery can revisit expired league folders (2026-11-18)

- **Seen:** Crew root navigation clears a shared resolver cache. In the real Kodi rig, an NBA provider folder returned an error after opening the NHL root, but reopening NBA and uniquely finding that provider again returned five entries. The earlier fair-scheduling candidate published matches for NBA, NHL and NCAAB, so this observation does not mean every later category was empty.
- **Fix candidate:** keep Crew requests serial and reopen the genuine, uniquely identified parent folders after switching league roots before traversing the next folder. Honor session cancellation between every ancestor; do not guess ambiguous folders. Publish partial matches after each scheduled turn.
- **Retest:** a controlled regression reproduces stale-cache loss before the fix and matches both leagues afterward; additional tests reject ambiguous folders and stop on cancellation. In the real rig baseline, the league-specific NCAAB/NHL/NBA traversals logged 16/22/22 unavailable folders, while the shared live-sites route supplied the nine matches. With the candidate, NCAAB completed with zero unavailable folders and five matches; partial results included NBA, NHL and NCAAB. Parent reopening adds latency: the full scan was still running after 250 seconds. Schedules changed between runs, so this is not a controlled speed comparison. No phone result is implied.

## ISSUE-375 — AirPlay copied-audio segment failures and recovery loop (2026-11-18)

- **Seen:** owner-supplied build 575 log has two native AirPlay sessions reporting `playing`, with an external receiver active. In the second, copied-audio requests repeatedly failed with `empty segment`, followed by 36 receiver HTTP 500 errors and repeated player stall/reload recovery. At 20:15:51 the player reported being stuck around 125 seconds; it reloaded after the stall, and the 20:16:11 sample was around 81 seconds. The log contains 62 conversion-failure messages and retries of segments 12, 13, 18 and 19; these counts are repeated events, not distinct media files. The owner reports choppiness and screen mirroring as a workaround.
- **Cause:** not yet established. The conversion/serving path reports audio segment generation failed, and `gm_stream.c` marks a segment empty when no packet was written. The logs alone do not establish why packets were outside the segment or whether network conditions contributed. Some earlier receiver-write failures also occurred; their cause is unproven.
- **Next:** reproduce with an authorized local fixture matching the logged stream timing and audio layout; inspect packet timestamps, segment boundaries, seek and selected-stream behavior. Fix and regression-test only after establishing the cause; any native AirPlay rebuild/release requires the owner's separate authorization. Keep private log and media details outside Git.
- **Host investigation:** a synthetic 160-second H.264/AAC fragmented MP4 with approximately 70-second fragments successfully generated all 27 requested audio segments. An injected transient end-of-file yielded an empty segment, but a retry on the same reader succeeded. These host tests use system FFmpeg and a test-only index stub; they do not reproduce the phone's HEVC source, timestamps or iOS build. Long fragments alone and a single transient EOF therefore do not establish the phone failure's cause or justify a production retry change.

## ISSUE-376 — A source-free live game has no focused search action (2026-11-18)

- **Seen:** the phone showed live ESPN cards without source rows before the first Crew scan completed; such a card had no usable game action. A full serial rig scan with cache-safe ancestor refresh took almost five minutes.
- **Fix candidate:** show an existing-style Find sources button on a source-free live card, open the existing game page with searching/empty/error states, and temporarily prioritize that ESPN-live game in the one-at-a-time collector. Restart its genuine category traversal if necessary, retain other games' already-published records, resume fair discovery afterward, and cancel only the owned request when the game closes. Do not search upcoming or ambiguous events.
- **Rig retest:** on a cold Sports scan, tapping Find sources on the real UNLV–Kansas card opened its game page in the searching state; that page updated to three matched Crew choices. One choice opened Crew's native sport picker; its downstream provider reported an authorization block and Kodi showed playback failure. This is not successful real video or unattended nested selection. The Live Now polling thread was also found running after a child playback handoff, and is now stopped on changed playback ownership; rig validation of that cleanup remains pending.
- **Safety:** automatic native playback still advances only on a confirmed playback-error callback; ambiguous Stop, cancellation and timeouts do not select another source. The candidate now requires advancing video time after AV start before reporting success. Real fallback, current native picker behavior, portrait review and iPhone acceptance remain open.
- **Controlled rig follow-up:** injecting a first-choice error callback caused the production queue to try the second local fixture, whose video advanced from 1.14 to 2.99 seconds; an injected Stop callback cancelled after one attempt. These are controlled callbacks, not evidence that a real failed provider emits the required error. A separate actual HTTP-failure experiment produced an ambiguous interruption, and another attempt ended in a Kodi 21.2 rig process abort with a busy-dialog error. Its cause and applicability to the phone are unknown; do not claim reliable real-source fallback from these fixtures.

## ISSUE-377 — AirPlay position lost after a stalled reload (2026-11-18)

- **Seen:** the owner's build 578 session stalled near 948 seconds, reloaded, then reported an empty player at zero before it was closed. The existing close-log handoff ignores zero, leaving Kodi at its earlier position. The existing Continue Watching tracker could also overwrite its last TV position with that zero during a prolonged reload.
- **Fix candidate:** retain the last sampled position when the AirPlay item is unready, its buffer is empty and its position temporarily reports zero. When that same native generation ends, return the retained position to Kodi only if the same Kodi file is still open. A ready player reporting a deliberate rewind is followed normally; an unavailable or replaced file is never sought. This is limited to a sampled position and does not establish sync for other AirPlay failure modes or items without a Continue Watching entry.
- **Validation:** controlled Python regressions cover a prolonged zero during stalled reload, same-file handoff, deliberate rewind and replacement video. Relevant playback and project checks pass. Actual iPhone/Apple TV close, watched-status persistence and accuracy remain unverified. The owner separately confirmed switching apps and locking the phone work.
- **Step 5 follow-up:** the last native snapshot can be newer than the last periodic history update; use and persist it for the same file and generation before seeking Kodi. A ready, nonempty final snapshot at zero can represent a deliberate rewind, while a stalled unready zero remains ignored. A changed Kodi file detaches the old generation so it cannot update the next video's history. The independent close-log handler now fingerprints the originating Kodi file in memory and refuses to seek a different video. Controlled tests use the real local history implementation for final position, completion and replacement and cover rewind and close ownership. The first run exposed a test window without `clearProperty` on an absent owner; the handler now returns before clearing an absent mark and the suite passes. Native player, Kodi library/provider-specific history and iPhone behavior remain unverified.

## ISSUE-378 — Build 578 slow AirPlay source ranges (2026-11-18)

- **Seen:** the owner's phone log shows range responses without the requested byte range, repeated source retries and cache waits during inspection and playback; the TV reported six-second media request timeouts. It does not prove why the upstream server refused requests or how much of the stall was conversion versus source contention.
- **Step 1 fixture:** `scripts/test_airplay_range_fixture.py` runs a real loopback HTTP source through the production foreground cache. It injects 80 ms per request and two status-200 responses without Content-Range for each piece of one block, either during simulated inspection or concurrent simulated media reads. It verifies exact returned bytes, range rejections, retries and a shared cache wait. Speculative read-ahead is disabled in this fixture to isolate the injected faults; production settings are unchanged. The HTTP readers do not decode media or emulate iOS, FFmpeg, AirPlay or a TV.
- **One controlled run:** healthy inspection 0.298 s and concurrent reads 0.116 s; inspection faults 1.159 s and playback faults 1.095 s, with eight rejected responses and eight retries in each fault scenario. These numbers describe this fixture, not the phone. Step 2 must compare any candidate under the same fixture as well as slow/fast sources and production read-ahead; no latency or buffering fix is claimed yet.
- **Step 2 candidate:** distinguish an upstream range refusal from a wrong or inconsistent range. Split-piece reads now stop retrying that refusal and use the existing constrained single-connection block fallback; ordinary Drive reads and other transient errors retain their previous retries. Existing consistency checks remain in force. In one synthetic concurrency-limited comparison, concurrent reads fell from 0.597 to 0.368 s. When both split and fallback ranges were refused twice, the candidate reduced requests from 20 to 15 but took 1.172 s versus 1.061 s before: it is not a universal speedup. Fixture read-ahead tests returned exact bytes for fast, slow and rejected-range sources; single noisy timing samples are not evidence of no performance regression. Actual conversion, stream playback and iPhone results remain unverified.
- **Checks:** relevant source, opening, native transport, preparation, conversion and fixture suites pass, as does `check_project.py`. Optional `test_slowdown.py` has two failing source-text assertions that predate this change: they expect an older inline service implementation, while the committed service uses `slowdown.play_reason`. No slowdown production code was changed for this candidate.
- **Step 6 regression:** full import CI run 44347647630 failed `test_stream_reads.py`: after an early split-range refusal the fallback exhausted its three attempts before the synthetic server recovered. Preserve a bounded additional fallback budget specifically for range refusal; do not retry forever or change other error types. The original recovery regression and a new permanent-refusal bound both pass locally. Re-run the full workflow; fixture improvements do not establish real phone buffering.
- **Slowdown check repair:** the two optional source-wiring assertions described above referred to the service before its `slowdown.play_reason` refactor. Updated them to verify the current service wiring; all 26 slowdown tests pass, and the suite is registered in import CI. No slowdown production behavior changed.
- **Full retest:** GitHub import run 44358013453 passed after the bounded-fallback repair. All 180 then-registered commands also completed locally: 179 passed on the first run, and the Python 3.11 packaging case passed after installing an isolated interpreter. The initially missing interpreter was a local test prerequisite, not an IPA build. No real iPhone playback result follows from these tests.

## ISSUE-379 — H.264 High 10 AirPlay compatibility investigation (2026-11-18)

- **Seen:** build 578 inspected the owner's H.264 High 10, 10-bit 4:2:0 video and enabled conversion to 8-bit H.264. The normal app policy explicitly converts H.264 above High Profile or 8-bit. Conversion is a cause of work at startup, but the same log also contains slow source reads; bypassing conversion cannot be assumed to eliminate buffering.
- **Apple documentation:** the general Apple-device HLS authoring specification limits H.264 to High Profile or below and separately allows HEVC Main 10: https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html. High 10 H.264 is a different profile from High and is outside that stated HLS limit. Apple TV generation/model and actual High 10 decoding in the owner's particular receiver remain unverified. Do not claim every Apple receiver necessarily fails every nonconforming file.
- **Existing host evidence:** successful `host-tests` job 133441177291 in run 43907784636 exercised a synthetic H.264 High 10 input through the normal converted route, fetched a seek segment and decoded host-encoder output; it also tested compatible HEVC copying and strict original-picture refusal for High 10. The job uses a host MPEG-4 encoder, not iPhone VideoToolbox or a real Apple TV. The current native source and host test scripts match that run; the source-lock metadata later changed. Its overall run failed only because the separate macOS framework job was canceled, while a subsequent framework candidate succeeded as documented in progress.
- **Decision / limitation:** retain the existing conservative conversion rather than silently enabling an HLS profile outside Apple's specification. No receiver-specific passthrough or fallback was implemented or tested. The owner's model and a direct iPhone/Apple TV experiment would be needed to establish that receiver's behavior; the user has not requested a new IPA. 10-bit HEVC is a possible alternate source, subject to receiver and subtitle compatibility and device testing. Applicable Python AirPlay remux and long-fragment checks pass.

## ISSUE-380 — Stall reload plays before seeking (2026-11-18)

- **Step 2 review:** replacement waits for item readiness, seeks once, checks generation/current item/active ownership on completion, and plays only after successful completion. Timeout calls playbackStateFor with active=0, preventing a later seek callback from playing; generation replacement also rejects old callbacks. Seven source-wiring and22 local-history cases pass, but these do not execute AVPlayer. User-pause intent is not explicitly captured: recovery itself pauses the replacement and completion calls play, so rate=0 alone cannot distinguish recovery's pause from a user pause. The earlier first-stage stall recovery can also call play after a recent error. A reliable intent signal and controlled AVPlayer test are still needed before claiming user-pause correctness. Linux cannot run UIKit/AVKit or reproduce external-receiver scheduling; native compilation is insufficient. No speculative pause-policy patch made.

- **Seen:** build 578 logged a stall near 948 seconds and replacement of the player item, after which the receiver requested a segment near the initial 732-second start; the replacement never became ready and playback remained at zero. The native recovery code calls `play` on the new item before waiting for readiness and seeking to the saved stall position. The log is consistent with premature opening but does not prove AVPlayer's internal request cause.
- **Fix candidate:** pause before replacing the item, retain the saved position, wait for the replacement to be ready and play only after an uninterrupted seek completes on the same live player generation and item. Prevent further automatic reloads during the pending recovery, and end that recovery with the existing error presentation after 30 seconds rather than waiting indefinitely. Disable a late initial seek for the replacement. A new native framework build and pin are necessary before any IPA can contain this source.
- **Validation / limitations:** Python source-wiring regressions check ordering, completion ownership, cancellation and the deadline; shell syntax and the applicable existing AirPlay tests pass. These are static checks, not a simulated or real AVPlayer. Native framework compilation and device behavior are still unverified; a paused replacement may still need its initial HLS media to become ready and can time out. Do not claim the backwards request or buffering is fixed on iPhone without a real retest.
- **CI follow-up:** run 44343640378 passed native host tests; its framework job was canceled because a hosted runner was not acquired. A failed-job rerun has been started; see the run for its current status. No native framework release or IPA was published.
- **Native retry result:** run 44343640378 attempt 2 passed the host job and compiled the iPhone framework candidate for commit `95bb0d2`. This is not execution of the stall path on AVPlayer. The candidate is not published or pinned; the existing r65 pin and build 578 still lack the source change.
- **Artifact access:** the Actions artifact exists but this workspace receives a storage-service Forbidden response when downloading it. The successful GitHub compilation is verified through job status; independent local binary inspection remains open.

## ISSUE-381 — Sports opening candidate critical review (2026-11-19)

- **Seen:** PR47's opening-surface candidate (b99d6ba) passed its own stated checkpoint (five lifecycle unit tests, 53 Crew/23 Jet/22 Live/20 Game tests, a controlled rig render) but was explicitly flagged as not yet critically reviewed: no real source had played through the new loader, and the checkpoint itself warned passing tests do not prove correct wiring.
- **Defect 1, build-breaking, fixed:** `sports_opening_page.py` does `import pages`, but `portrait.py` loads every sibling module (including `pages` itself) via `importlib.util.spec_from_file_location`/`exec_module` into local variables only, registering just two explicit `sys.modules` opt-ins (`status_ui`/`notifications_skin`, and `sports_page` for the same reason). `pages` was never one of them. Reproduced deterministically in a clean environment: `ModuleNotFoundError: No module named 'pages'` at import time. Both the real IPA build (`scripts/ios_portrait.py`) and the desktop rig sync load `portrait.py` the same bare way, so this broke the entire skin build, not only Sports. Fixed with the same `sys.modules.setdefault('pages', pages)` precedent already used for `sports_page`; verified a clean import and a clean `kodi_rig.py sync`.
- **Defect 2, existing regression test broken, fixed:** this PR made the native play path in `sports_jet.run_script` unconditionally construct and `.open()` a real `xbmcgui.WindowXMLDialog` before calling `play()`. `test_sports_loop_router.py::test_native_script_does_not_replace_the_addon_constructor` stubs `xbmcgui` as an empty namespace and was not updated for this new step, so `opening.open()` raised and `play()` was never reached — confirmed present on b99d6ba before any of this review's fixes. Fixed by stubbing `sports_opening.Opening` in that one test so its original intent (no addon-constructor replacement on the native path) is still exercised.
- **Review question 1 (can the opening Surface block Crew's native picker), empirically checked, favorable but partial:** a rig probe opened the real `Surface` class exactly as `sports_opening.py` does (`WindowXMLDialog(...).show()`), then created a genuine `xbmcgui.DialogProgress()` carrying Crew's own confirmed scraper-search title/text (read from the pinned Crew add-on's `control.py`/`sources.py`). The rig screenshot (controlled fixture, not device, not real Crew) and logged `xbmcgui.getCurrentWindowDialogId()` show the `DialogProgress` (window id 10101) rendering on top of the Surface (window id 13001) and remaining the current dialog for its duration. Separately, by design this candidate's route for `TheCrewRoute` never activates Crew's own container/navigator window — `refresh_link()` resolves a leaf file URL in-process and `xbmc.Player().play(file)` is called directly — so the historical ISSUE-369/370 failure (Crew's container refusing to activate beneath an already-shown Sports modal) does not apply to this flow as written. This is one controlled observation of one native dialog type, not proof covering every Crew dialog/selector.
- **Review question 4 (stale/late `onAVStarted`), partially mitigated:** `xbmc.Player` callbacks fire for any playback in the app on every live `Player` subclass instance, not scoped to the instance that issued `play()`. Added an ownership check inside `Observer.onAVStarted` (matching the one `tick()` already performs) and clear `self.observer` in `close()` so a finished Opening's Observer is released for GC promptly. This narrows but does not provably eliminate the exposure, since Kodi's API does not expose per-call-scoped playback callbacks; no other code path in this app calls `xbmc.Player().play()` concurrently with an open Sports loader in normal use.
- **New tests:** `scripts/test_sports_opening.py` grew from 5 to 9 cases (long team names, malformed/empty native-queue descriptors, observer dropped on close, late ownership-mismatched callback ignored). These remain pure logic tests of `Opening` with fakes for `home`/`window`; they do not exercise real Kodi XML generation, consistent with the standing caution against treating passing tests as proof of correct GUI wiring.
- **Checks:** `scripts/test_sports_opening.py` (9), `test_sports_jet.py` (23), `test_sports_crew_routes.py` (53), `test_sports_live.py`, `test_sports_game.py`, `test_sports_loop_router.py` (17, after the fix above) all pass; `check_project.py` and `check_ui_guidance.py` pass; `kodi_rig.py sync` succeeds cold. See `docs/SPORTS-OPENING-REVIEW.md` for the full per-question checkpoint, including what is still outstanding (app-shutdown path, background-thread `setProperty` safety, slow-wait text/stage ordering under a live call sequence, cold-install robustness beyond the `pages` fix, pixel comparison to the approved mockup, and any real Crew source played end-to-end through this loader). No real-source playback demonstration, no native Crew chooser interaction with a live provider, and no before/after timing measurement were produced in this review pass; none of that is claimed as done.

## ISSUE-392 — Build600 receiver seek repeats an empty MP4 audio window (2026-11-19)

- **Post-IPA602 investigation:** added continuous-audio indexed and fragmented MP4 fixtures and replay of windows0,9,132,171,178,1,178,178,9,0 over HTTP. Each reused-reader fragment must be nonempty and byte-match an independently opened fresh-reader fragment (excluding init metadata). This distinguishes request-history corruption from content/window differences in controlled media. Native execution pending; no playback behavior or r68 pin changed. It does not simulate the phone's exact source, receiver timing or lane contention.

- **First replay result, run44647499269:** indexed MP4 comparisons passed. Fragmented cases rejected windows after0 because empty_moov fixture headers advertise no finite duration and probing saw only5.04s; corrected fixture duration metadata to1300s, matching its generated media. This is a test setup correction, not the phone's empty-audio failure. A separate pre-existing retry assertion also failed: both lanes succeeded after35s without an application retry, so the assumed fault path was not reached. Preserve that failure rather than weaken its assertion. Added focused audio-replay mode for independent diagnosis; corrected matrix retest pending.

- **Corrected matrix result:** focused native run44648845367 (cfa3a1c) passed84/84 checks for indexed/fragmented MP4 seek replay and fresh/reused media-fragment equality. The synthetic continuous-audio files do not reproduce the owner's failure. Full regression status is not inferred from this focused run; original-source timing and simultaneous receiver/audio lane contention remain open. IPA602/r68 remains unchanged.

- **Diagnostic candidate:** bounded packet-window summaries now record selected audio stream/timebase, requested window, packet timestamps, filter/write counts and scan exit, correlated with request/session IDs, cache state, lane wait and reader reuse. No URLs, headers or packet payloads are added. A deliberately absent-audio fixture verifies empty-window reporting followed by successful later audio on the same reader; this is not reproduction of the owner's source. Native run44640470233 is the final validation gate. Earlier run44639179231 passed3810/3811 checks; its retry-log assertion used an8192-byte partial drain, now enlarged without weakening the assertion. Owner authorized diagnostic framework/IPA publication; phone root cause remains unresolved.

- **Seen:** owner reports downloaded short/long seek failures. MP4 attempt requests video178 successfully, but audio178 repeatedly returns HTTP500/empty segment,2scanned packets,0ms source I/O, without cancellation/deadline expiry; receiver/app eventually fail.
- **Cause:** unresolved; inspect independent audio reader reuse, seek/window timestamps and out-of-order requests. Do not equate packets scanned with packets muxed or infer corrupt media. Container/order align with the downloaded report but do not independently prove origin.
- **Fix:** none yet. Prioritize deterministic reproduction of0→9→132→171→178 including audio1 contention; see docs/AIRPLAY-BUILD600-ROADMAP.md.
- **Test:** phone regression evidence, not a passing fix. Verify ordinary receiver HTTP requests separately from PR49's initial-priming retry; no new runtime tests in this documentation checkpoint.

## ISSUE-393 — Build600 MKV AirPlay preparation/delivery remains slow (2026-11-19)

- **Build608 step1 reproduction candidate:** native host test `test_receiver_resume_handoff` exercises phone copy master/prime followed by an MFi receiver master at20s, with subtitle-burn routing. Indexed prepared MP4 and long-GOP MP4 cover same/different copy/conversion grids. Read-only cache/plan observers are compiled only under KR_REMUX_TEST and absent from frameworks. Observation mode must show cached copy, cold converted target and background conversion of0; desired-contract mode must fail exactly the four readiness/obsolete-zero checks, with other requests succeeding. Registered via import workflow shell validation and focused native workflow receiver_handoff_only; execution pending. No playback behavior, framework pin or IPA changed. This does not reproduce AVPlayer/receiver failure or prove all latency comes from these defects.

- **Step1 result:** run44664113987 on5ccd958 passed19 observation checks and confirmed exactly four expected desired-contract failures across both fixtures. Actual production HTTP/cache/converter reproduces cold TV target after copy priming plus obsolete0 work. See docs/archive/AIRPLAY-TV-HANDOFF-REPRO.md for limits and the step2 red-to-green transition. No fix/device result is claimed.

- **Step2 repair (source, native result pending):** `kr_remux.c` now prepares, on a third-party receiver's master request, the converted init and the converted unit holding the resume position (and converted audio when a converted plan exists), mapped through the converted plan's own grid (`resume_segment`, `receiver_prepare`), instead of queueing converted segment 0; after an init the following units are those after the resume segment of that rendition. The phone/Apple route still converts nothing. The expected-red wrapper was replaced by a normal regression gate `--receiver-handoff` (also in the full native run): copy cached, converted cold for the phone, converted target (and audio) cached after the MFi master, zero never made, repeated masters safe, init+window decode frames, zero-start still prepares segment 0. `test_airplay_remux.py` now forbids `prefetch_push(R_VCOMPAT, 0)`. Native result: run 44666362184 (27fbb06) failed only the decode check because the focused run does not create its output folder (test defect, fixed in 5a60990); run 44667223229 (5a60990) passed: **40 receiver handoff checks, 0 failed** (copy cached, converted cold for the phone, converted resume window prepared after the MFi master on both grids, no segment 0, repeat masters safe, init+window decode frames, zero start OK). Edge cases added afterwards (subtitles off, backward seek, rewind to 0, stop during preparation, next session unaffected) are in `test_receiver_handoff_edges`; their native result is recorded when run. No framework pin, IPA or merge changed.

- **Build611 phone log (owner, TV "Bedroom" = an Apple TV, copy route; installed AirPlay r67, so no r68 request traces): seeks restart near the beginning, then AirPlay stops with "empty segment".** Seen in the log: (1) a seek asks for `/video/seg24` (about 2:24); producing it took 5.9 s (source I/O 4.1 s, audio window 3.7 s on a second lane) and the TV gave up after its 6.006 s limit ("-12889 No response for media file in 6.006s", "Receiver write failed (32)"); (2) the player's clock still read the old position (14.9 s), so the existing stall recovery "reloading the stream there" reloaded at 14.9 s, the new item began at segment 0 and was moved only 8 s later ("compat stream ready, resuming at 14.9 s"): the viewer's seek was lost and playback restarted near the beginning; (3) later, `audio: copy segment=16 ... packets=2 result=-1`, "empty segment" for a window inside the movie (stream 2, jump from segment 8, reader reused, no scan, no source I/O), repeated for segments 10 and 11, then HTTP 500 and "AirPlay stopped ... /audio/2/seg10.m4s: empty segment". Same signature as the earlier ISSUE-392 window (two packets, zero I/O, no cancel/deadline).
- **Build611 changes (source, native result pending):** (a) the server remembers the latest receiver jump (`note_video_request`, start of the requested video segment, `kr_remux_recent_seek_target`); the stall reload now resumes at that target when it is recent (60 s), else at the player's clock as before, and names the position with `kr_remux_set_resume` so the reloaded stream's playlists carry `EXT-X-START` and a TV's converted resume window is prepared for it (no first fetch of segment 0); (b) an empty copied-audio window on a reused shared reader (at most 8 packets, under 1.5 s, inside the movie, not stopped or canceled) closes that reader, opens a fresh independent one and retries once; both attempts are logged ("reopening the independent reader once", "audio: reopened reader ..."). The cause of the empty answer itself is still not proven (a local reproduction with PyAV on a two-audio fragmented MP4 did not show it), so (b) resets suspect reader state and is evidence-producing, not a claim of root cause; if the reopened reader also answers empty the log will show it. Not changed: the slow production of seek targets (copied video 4-6 s, audio window scan 3-9 s competing on the same source), which remains the measured smoothness target.
- **Build611 tests:** `test_seek_target_and_empty_window` (native: in-order reads are not a seek, a jump and a jump back set the target, an old jump expires, a reload's playlist starts at the resume position, an injected empty audio window is recovered by one fresh reader and the next window is served); `test_airplay_remux.py` requires the new symbols. Host fixtures only; the TV result needs the owner's phone.

- **Build612 phone log (owner: "airplay didn't connect to TV again"; installed r69, request traces present, Apple TV "Bedroom", Drive copy, no uploads running):** the TV (and the phone's own player) chose audio track 2 while priming had chosen track 1 (the engine's default). Priming then made audio ahead for track 1 (`prefetch_after`), and the background worker kept starting track 1's next windows (5-6 s each, source I/O 2-3.5 s) because audio "demand" was counted per track while all copied audio shares one lane and one independent reader. The TV's first audio window (track 2, segment 0) waited 11.3 s (`waited 11305 ms`), the TV hit AVPlayer's 6.006 s limit ("-12889 No response for media file ... seg0.m4s"), cancelled its video request after 720 KB ("Receiver write failed (32)"), and after one reload ("still stuck at 0.0 s ... reloading") the stall recovery gave up ("stall recovery timed out before the seek completed" -> "The TV could not play the converted stream"). Build611's log showed the same wait (9.7 s) for the same reason. Also seen and NOT fixed: after audio was ready the TV took 16.6 s to receive a 4.4 MB video segment (about 2 Mbit/s; the stream needs about 12 Mbit/s) with the library idle, i.e. a slow phone-to-TV Wi-Fi path at that moment (the same TV took a 4.4 MB segment in 1.3 s in the build611 log); no source change can make a path faster, and a lower-bitrate variant for a slow path is a separate design.
- **Build612 changes (source, native result pending):** audio demand now counts for the whole shared lane (`lane_demand`), so background audio work waits while any audio track has a request waiting; a foreground request for one audio track drops queued windows of the other tracks; priming no longer makes audio ahead (the receiver's first audio request does, for the track it actually picked). Test `test_audio_lane_follows_the_receiver` (new two-AAC fixture, injected slow source via `kr_remux_test_audio_delay`): priming makes one window, nothing runs ahead, the other track's first window is served after at most the window in progress and the primed track's later windows did not run ahead of it. Host evidence only; a TV result needs the owner's phone.

- **Build612 downloaded-show log (owner, r69 installed, "airplay did seem to work"; correction of the Wi-Fi remark above):** 7 minutes of real-time playback after a 16-25 s start stall; the r69 seek resume worked ("reloading the stream there (resuming at 498.5 s, the seek the viewer made)"). Windows already cached when the TV asked reached it at a median 36.5 Mbit/s and none took longer than real time, so the earlier "slow Wi-Fi" reading was wrong: those slow sends were waiting for Drive production, not for the network. What was slow: 64 audio requests waited over 2 s (worst 10.4 s; the shared audio lane, fixed in r70), and even in steady state 16 of 71 video and 25 of 74 audio requests waited over 2 s because the lead made ahead was only 12-18 s while a Drive-bound window costs about 60% of its playing time. The Drive proxy log line showed 75-150 ranged requests a minute at a 0.5 s median first byte.
- **Retry-evidence test (ISSUE-393, runs 44647499269 and 44685089607; owner approved the change, 2026-11-20):** `test_seek_audio_retry` asserted that the application's own "retrying ... segment" line appears. The fixture's fault (the first qualifying request is never answered for 35 s) is recovered by whichever layer meets it first: the application retry or the byte source's fresh-connection retry below it. In run 44685089607 the whole prime lasted 35 005 ms and succeeded with no application retry line, so the assertion failed although the recovery was real. The assertion now accepts either recovery but still requires proof that the fault fired (the application retry logged, or a prime that lasted at least 25 s and succeeded); a run in which the fault never fires still fails. The earlier failures stay recorded here. A fully deterministic fault (forcing which lane meets it) was not built.
- **Build613 follow-up change (source, native result pending):** the lead made ahead is longer: 5 video windows deep and 24 s (30 s when a window costs over 70% of its time), audio 18 s. Test `test_video_lead_is_long_enough` (after one served window the next four video windows are made). Evidence limit: host fixture; whether the phone buffers less depends on Drive speed on the day.

- **Seen:** likely streamed MKV attempts prime video/audio in31.6–41.6s; High10 video is converted with subtitles, some6s video windows take7–16s production. One attempt fails, another advances before close. Owner reports long-seek TV response timeouts.
- **Cause:** not isolated. Source I/O, shared waits and conversion overlap; summing them would be wrong. The log does not independently isolate a>10minute user seek in these MKV sessions. Canceled requests following receiver failure are not automatically the initiating cause.
- **Fix/test:** none yet; reproduce constrained source+conversion workload and separate timings before changing retries or timeouts. Preserve codec compatibility. Roadmap and phone acceptance remain open.

## ISSUE-391 — AirPlay seek kills the session when its parallel audio fetch fails once (2026-11-19)

- **Release validation follow-up:** native host/compiler run44612304285 and independent artifact inspection44617321795 passed; verified r67 is in testing IPA600 (source684d54b), confirmed by exact packaged binary hash. Earlier verification status below is historical. The deterministic fixture creates a read timeout and confirms retry recovery; it does not prove the owner's provider enforces a particular concurrency rule. Real receiver/source acceptance remains pending. PR49 is not merged to main.

- **Seen:** owner's phone log, build 596 (AirPlay r66, already includes the ISSUE-377/380 stall-recovery fix), a real Umbrella episode streamed from Drive. A seek roughly 10 minutes forward sent the video and its independent audio connection new byte-range requests together. The video segment buffered successfully but slowly (23.5 s, of which 15.2 s was raw source I/O); the audio segment failed outright about 1 s later (zero packets, result -5). AirPlay reported "The operation could not be completed" and stopped. The owner's retry got stuck in "opening" for 97 s (against the code's own 100 s deadline) and failed for real: "The movie could not be buffered from Drive in time." The owner confirmed seeking in local (non-AirPlay) playback on the same kind of stream is fine, which points at this native remux/seek path specifically, not general source slowness; "Drive" in that message is this pipeline's generic buffering-failure wording, not a claim that Google Drive itself was the source.
- **Root cause:** `kr_remux_prime_for` (`migration/airplay-ios/remux/src/kr_remux.c`) fetches the video segment on the main thread and the audio segment on a parallel thread (`prime_audio`), each via `get_part` exactly once with no retry. The independent audio reader (`audio_demuxer`/`S.asrc`) is a second long-lived connection to the same resource, opened once per session and reused; a big seek makes both connections issue new range requests to the same resource at roughly the same moment. The evidence (one succeeds slowly, the other fails fast with zero bytes) matches a server refusing a second concurrent connection to the same resource more than it matches a timeout. Because `prime_audio` never retries, that single fast failure overrides an otherwise-successful video fetch and fails the whole seek.
- **Fix:** on an audio-fetch failure during a parallel prime, retry it once, serially, after the video fetch's own connection traffic has settled — still bounded by the existing overall startup deadline (`S.startup_end_ms`) and the request's own cancellation/ticket checks, so it cannot hang past what was already enforced. A first-try success is unaffected.
- **Test:** added a `/busy/` fault mode to the host-test fixture server (`migration/airplay-ios/remux/tests/range_server.py`) that refuses a second concurrent connection to the same resource and recovers once the first connection finishes — the same shape as the observed failure, not a plain dropped-connection truncation (`kr_source_read` already recovers those transparently; this is a different failure class). New host test `test_seek_audio_retry` (`migration/airplay-ios/remux/tests/test_remux.c`) opens a real session against a 1300 s / 600+64 kbit/s fixture, seeks to 40 s (comfortably past the fault's 256 KiB-per-connection threshold on both tracks), and asserts the seek recovers to `KR_READY` and that the retry actually ran (checks the log line, so the test cannot pass on a lucky first try).
- **Verification status:** both changed C files compile cleanly (`gcc -fsyntax-only`); the full host-test suite needs this project's pinned FFmpeg/libass host build, which exists only in CI (building it from scratch locally was judged too slow/expensive for this session), so it has not run locally. Dispatched on branch `fix/airplay-seek-audio-retry` via the `airplay-remux.yml` workflow (host tests + native framework compile) — see that run for the actual result before this is pinned or shipped. Not merged to `main`. No framework publish, pin or IPA build has happened yet for this change.
## ISSUE-382 — Sports: a league filter, applied to every page (owner request, 2026-11-19) — backend done; pages and logos next

- **Owner:** "make a way to edit what leagues show up … so if you only want to see NFL games then that's the only option picked" (approved board B, docs/design/sports-redesign-mockups.html).
- **Done:**
  - `sports_filter.py` keeps the leagues turned off in `sports-leagues.json` (default none, so every league and any new one shows).
  - `FilteredProvider` wraps the one provider every Sports page reads (`sports_provider.get()`). It filters live games, upcoming games and leagues, and recomputes the overview (live count, sports, next game, more today, league count), so the hub, Upcoming and Leagues always agree.
  - `all_leagues()` lists every league for the Edit sheet, filtered or not.
  - `summary()` gives "Showing NFL and NBA", "Showing 4 leagues" or "No leagues selected".
- **Tests:** test_sports_filter (12). test_sports_espn, test_sports_loop and test_sports_model now look through the wrapper (`sports_filter.unwrap`).
- **Done in the app (desktop Kodi rig, sample data; screenshots kept out of Git):**
  - **Edit button** on the hub, Upcoming and Leagues (`sports_edit_button.py`): blue "Edit", white "Edit · 11" while a filter is on.
  - **Edit sheet** (`sports_edit.py`, on the app's choice sheet): step 1 lists the sports with "3 of 4 leagues on" and an icon each, plus "Turn every league on"; step 2 shows one green switch per league with its logo. Every flip is saved at once and the pages follow (Bundesliga off: the Leagues page showed 11 leagues).
  - **Real league logos** (`sports_logos.py`) on the Leagues rows, the Edit sheet and each Upcoming game, replacing the letters. Fetched from ESPN's image host on first use and kept on the phone; never committed. A league with none (boxing) gets a neutral ring.
  - A test had written logo files beside the code (a stand-in for Kodi's path translation, with network access). `sports_logos.fetch` now writes nothing unless the profile path is a real folder (test added). The commit that shipped it contained no images.
- **Tests:** test_sports_filter (20), test_sports_logos (4), test_sports_leagues (RealLogos).
- **Not done yet:**
  - The cleaner page layouts of board A (the hub keeps its approved gradient tiles; Upcoming and Leagues keep their rows).
  - "Only" per sport and "All off" shortcuts in the sheet.
  - The hub's "Showing NFL and NBA" line is coded but not seen in the rig with a filter on.
  - Logos on the Live Now page and the game page.
  - The phone check.

## ISSUE-383 — Sports game page: Remind me, then Play with the best source (owner request, 2026-11-19)

- **Owner:** "follow should ask to send a reminder to your phone, then when the link is available it will replace the remind with the play button providing you with best source" (approved board C, docs/design/sports-game-mockups.html). Kodi can notify, so the reminder is real.
- **Done:**
  - `sports_reminders.py` keeps `sports-reminders.json` (one record per game, two switches: "when a source is ready", "15 minutes before it starts"), decides what is due, and `watch()` runs in the service (`sports_reminder_loop`), searching for sources about every 10 minutes for reminded games. Each notice is sent once, pruned 6 hours after the game, and opens the game on tap (`RunScript(...,sports_game,<id>)`).
  - `sports_remind.py` is the reminder sheet on the app's choice sheet. A new reminder is saved only by "Turn on reminder"; an existing one saves each flip at once and can be turned off.
  - Game page: no sources → white "Remind me" capsule; reminder set → "Reminder on" capsule plus a note of what we'll notify; sources → "Play" with "Best source: …" under it.
- **Tests:** test_sports_reminders (13), RemindThenPlay in test_sports_game (the old "sports_game is not in default.py" assertion was inverted on purpose: a notification opens a game by id).
- **Desktop Kodi rig (sample data):** Remind me → sheet (no cut-off text) → "Reminder on" with its note. Not seen on a phone yet.
- **Not done yet:** see ISSUE-384 (Info and standings).

## ISSUE-384 — Sports game page: Info, recent form and standings (owner request, 2026-11-19)

- **Owner:** approved board D (one scrolling Info page), minus the "Watch on" row ("this is literally the player").
- **Done:**
  - `sports_game_info.py`: venue (from the scoreboard), each team's record and home/away split, the last five results (ESPN team schedule, W / L / D) and the standings (ESPN standings, `level=3`). The table shown is the smallest one holding a game team (division, or a league table for soccer); sports with divisions also get a "Wild Card" view (the conference by playoff seed). A game team below the 8-row cut replaces the last row. A feed that fails leaves only its own part out; answers are reused for 10 minutes.
  - `sports_espn.parse` now keeps team id, record, split, venue and the league path on each game.
  - Game page: Kickoff / Venue card, "Recent form" card with W / L / D dots, "Standings · AFC South" with crests, the two game teams tinted, and a Divisional / Wild Card switch. A part with no data is not drawn.
  - `KODI_IOS_SPORTS=sample` shows board D's Colts at Texans fixture in the desktop rig (never used in the app).
- **Tests:** test_sports_game_info (15), listed in import-review.yml.
- **Desktop Kodi rig (sample data):** Info card, recent form, standings (tint, header, rows) and the switch to Wild Card and back, no cut-off text. Checked live ESPN answers for NFL, NBA and EPL with a script.
- **Not built:** the "Full standings" link (the app's choice sheet holds 8 rows, so a 32-team table does not fit it; needs its own page). Not seen on a phone yet.

## ISSUE-385 — Sports pages rebuilt to the owner's mockups, one page at a time (2026-11-19)

- **Owner:** eight mockup screens (hub, Upcoming, Leagues, Edit sheet x2, game page, Remind sheet, Game info) — "this is ideally how I want it", "one at a time … show me the rig match".
- **Page 1, the hub (mockup A1):** compact Live Now card (grey "Nothing live right now · Next game starts at …", or the red gradient with the "4 live" capsule), "Up next" (the next three games in the Upcoming page's own rows, with See all) and two short Upcoming / Leagues tiles ("59 games · 2 more today"). The "Finished today" placeholder row is gone (it only said "coming in an update"). The page scrolls as one list.
- **Time style (A1 and A2):** the time is "4:30" large and blue with "PM" under it, and "in 44 min" under that when the game is close; Upcoming uses the same rows (`sports_upcoming_page.game_row`, now shared).
- **Tests:** test_sports_landing updated to the new properties plus a test for the Up next rows.
- **Desktop Kodi rig (sample data):** live state and idle state (filter hides the live leagues) checked against the mockup. Not seen on a phone yet.
- **Page 2 follow-up (owner):** the Upcoming league chips wrapped and left one chip alone on a second line. They are now one row that scrolls sideways (the screen edge cuts what does not fit), `CHIP_LINES = 1`; test_sports_upcoming updated. The Live Now page's chip grid is not in the owner's mockups and is unchanged.
- **Page 2, second follow-up (owner: "is that even needed if we have our filter?"):** the chip row is removed from Upcoming; the Edit filter already chooses leagues for every page. A league opened from the Leagues page still filters to that league and the subtitle names it ("NBA · 1 game coming up · …"). test_sports_upcoming updated.
- **Page 2, option A withdrawn (owner):** the League capsule is removed again; the Leagues page already opens a league's games, so Upcoming has no picker (state of caebe63).

## ISSUE-386 — Sports Edit sheet rebuilt to the mockups; golf, UFC and F1 added (owner request, 2026-11-19)

- **Owner:** the Edit filter must look like mockups B1/B2 "and actually work", and "include app data" for the sports the mockup shows.
- **Data (`sports_espn.py`):** PGA Tour, LPGA Tour (golf), UFC (combat sports) and Formula 1 (motorsport) from ESPN's public scoreboards. A tournament or race weekend is one game with just its title (`sm.versus` returns it alone; a golf tournament in progress is live and its round is the clock); a UFC card is its main event's two fighters. Golf joins `sm.SPORT_ORDER`. The game page draws only the first side when there is no opponent. Boxing has no ESPN feed (owner: does not matter), so it is not listed.
- **Sheet (`sports_edit_page.py`, `sports_edit.py`, `sports_filter.sheet_items`):** one scrolling sheet instead of the two-step choice sheet: "Leagues" with a white Done capsule, the help line, All on / All off, then each sport with "Only" and a row per league (real logo, name, next game, green switch). Every tap is saved at once and the page behind redraws when the sheet closes. The old two-step specs are removed.
- **Not built:** the third chip "Only what I picked · N" from the mockup (it is a status, not an action; the Edit pill already says "Edit · N").
- **Tests:** test_sports_filter (sheet items, properties, actions, sheet XML, the new leagues' parsing); sample data gained a PGA league, so the sample league count is 13 in three tests.
- **Desktop Kodi rig (sample data):** sheet, "Only" on Hockey (the file and the hub behind it follow). Live golf, UFC and F1 data checked against ESPN with a script. Not seen on a phone yet.

## ISSUE-387 — Sports game page rebuilt to the owner's mockup (page 6) (2026-11-19)

- **Owner:** page 6 of the eight mockups: "Remind me if there are no sources, and then game info", plus (later the same day) "remove the Only button, it should only be simple switches".
- **Game page (`sports_game_page.py`, `sports_game.py`):** each team's colour glows behind it; big crests (a ring with the code when there is none), the short name ("Colts") and the record under it; the time in the middle with "Today · in 2 h 10 min"; the league's code above. A narrower centred capsule: Remind me / Reminder on / Play. Under Remind me: "No source yet. We'll tell you when one is ready." (the reminder's own line once it is on). **Sources** is a card: "None yet · Checked 2 minutes ago · Check now" (Check now looks for sources again, for upcoming and live games), or the source rows. **Game info** is a card ("NFL · Week 11 / Today at 5:15 PM") that opens the facts page.
- **Facts page (`sports_game_facts_page.py`, `sports_game_facts.py`):** the Info section that used to sit under the sources moved here unchanged (kickoff, venue, recent form, standings with the Divisional / Wild Card switch). Page 8 of the mockups (tabs, compact hero) is next.
- **Data:** ESPN's team colour, short name and the week number are kept on each game; `sm.until_text`; sample teams RS and AC carry colours so the glow can be seen in the rig.
- **Edit sheet:** the per-sport "Only" links are removed (plain switches only), All on / All off stay.
- **Tests:** test_sports_game (+5, Hero), test_sports_game_info (facts window), test_sports_filter (colour, short name, week).
- **Desktop Kodi rig (sample data):** page 6 and the facts page opened from the Game info card. Not seen on a phone yet.
- **Page 6 / 8 follow-up (owner: "page 6 needs help", "the info page should look like the photo, not whatever you provided"):** the Info page is now the mockup's (board D1/D2): the same hero and action capsule as the game page, an Info | Standings switch, Kickoff / Venue / Recent form, or the table with the Divisional / Wild Card switch; a game with no table has no tabs. The hero is one shared module (`sports_hero.py`). Game page cleanup: richer team glows (ESPN's dark colours are lightened), "We'll tell you" and "Best source:" are bold white inside the grey line, the live game shows "● LIVE", the score and the clock (mockup C5), "Other sources (n)" jumps to the list, and the "Choose a source to play." line and the Sources count are gone. Standings headings are the table's own name ("AFC South"). Tests: test_sports_game (live, lighten, other sources), test_sports_game_info (tabs, page content).
- **Page 6 wording and logos (owner):** no bold "We'll tell you": the note under Remind me is plain, "No source yet. Tap Remind me for a notification when one is ready.", and once a reminder is on it says "Reminders are set for this game." Real team logos, not circles: crests are downloaded once from ESPN's image host and kept on the phone (`sports_logos.crest` / `crests`, ESPN host and PNG only, 400 KB cap, never beside the code), for the hero and for every standings row; the ring with the team code now shows only while a crest is not there yet. The sample teams carry real ESPN crest addresses so the rig shows logos. Tests: test_sports_logos (Crests), test_sports_game (crests, note wording).

## ISSUE-388 — Sports reminder sheet to the owner's mockup (page 7) (2026-11-19)

- **Owner:** "lets do the remind sheet".
- **Done (`sports_remind_page.py`, `sports_remind.py`):** its own bottom sheet over the dimmed game page instead of the app's choice sheet: grabber, "Remind me about Colts at Texans", "A notification on this phone. It opens this game.", a card with the two green switches ("When a source is ready · Then Play appears here", "15 minutes before it starts · Today at 5:00 PM"), a wide white "Turn on reminder" capsule with the bell and a blue "Cancel". With a reminder already on it shows the same switches (each flip is saved at once), a white "Done" and a red "Turn reminder off". The save / cancel / turn-off rules are unchanged (`ask()` and its tests).
- **Tests:** test_sports_reminders (SheetWindow: wording, which tap answers what, the XML).
- **Desktop Kodi rig (sample data):** both versions, and Turn on reminder → "Reminder on" → reopened as Done / Turn reminder off. Not seen on a phone yet.

## ISSUE-389 — Sports: scores, clocks and times were not live (owner, 2026-11-19)

- **Owner:** "we need to ensure times and scores are live, directly from ESPN, and update on the second; I remember times were not syncing or updating regularly."
- **Root causes (read in the code):** on the phone the games come from the Crew provider and ESPN only overlays live scores: asked at most every 45 s and trusted for 90 s (`sports_jet._with_scores`); the game page drew every 30 s and asked for data every 30 s; the game clock text ("Q3 · 4:12") only changed when a new answer arrived; the hub never refreshed itself; and a start time uses Python's idea of the time zone, which can be UTC inside an iOS app.
- **Fix:**
  - Scores are asked for at most every 8 s while a page polls and trusted for 40 s (`SCORE_EVERY`, `SCORE_STALE`).
  - ESPN's countdown clock seconds are kept on each live game (`clock_secs`, `clock_mark`) and `sports_jet.annotate_clocks` stamps when they were read and whether the clock is running (it moved since the last answer, or ESPN says in progress; a timeout or end of period stops it). `sports_model.live_clock` counts it down second by second between answers, never more than 90 s without a fresh one; soccer and baseball keep ESPN's own text.
  - The game page redraws every second (only changed values are written) and asks for fresh scores every 5 s while the game is live (30 s otherwise); Live Now ticks every card's clock every second; the hub refreshes itself every 15 s.
  - `sports_model.device_offset` takes the phone's time zone from Kodi's own clock (`System.Time`) when asked about now, falling back to Python's table, so a Python that believes it is UTC no longer shifts every game.
- **Tests:** test_sports_game (live clock, ticking page), test_sports_filter (clock seconds from ESPN), test_sports_jet (clock stamps, cadence), test_sports_model (Kodi clock), test_sports_scores updated.
- **Limit, stated plainly:** ESPN's scoreboard changes every few seconds, not every second, so a score appears within about 5-10 s of ESPN having it; the clock itself moves every second. The sample data in the desktop rig counts a basketball clock down for real (4:03 → 3:55 over 8 s); a running clock on a real ESPN game was not seen because the only live game at the time was at half time. Not checked on a phone.

## ISSUE-390 — Home / Movies / TV header icons: no circle, one size, a light ring (owner, 2026-11-19)

- **Owner:** "a clear background behind the settings and refresh button, make the settings icon cleaner and the refresh button a bit bigger so all of the icons are the same size; the bell can stay as it has the ring" and, after seeing it, "make the settings look like this (the 6-tooth gear), maybe a light ring around them, Apple glass style, so they know where to tap".
- **Done (`portrait.py`: `header_button`, `refresh_button`, `bell`, `bare_glyph`, `hdr_ring`):** the filled glass circles behind settings and refresh are gone. All three icons come from the skin's one solid family: the 6-tooth `gear.png` (replacing the chunky 8-tooth drawn gear), `arrow-rotate-right.png` (replacing the thin drawn arc; it still spins while the rows load and ticks when done) and the bell, each shown at the same size (`HDR_BOX`, 40 units visible). Each has a hairline ring (white at about 40 %, no fill, `hdr_ring.png`) and a faint shadow copy under the glyph so it stays readable over artwork. The bell shows the ring only while idle (its progress ring takes over while something runs). Hit targets stay 118 units (44 pt). Settings, Movies and TV share the same helpers, so they follow.
- **Policy note:** APPLE-UI-POLICY §5.5 says to match the existing glyph size; the ring and the 40-unit glyphs are the owner's call (Kodi cannot blur, so the faint shadow is what keeps a bare glyph legible on bright artwork).
- **Tests:** test_header_icons (new, registered). `test_header_buttons.py` is not in import-review.yml and four of its tests (list URLs, row hashes, favourites route) already failed before this change; its one header assertion was updated.
- **Desktop Kodi rig:** Home before and after. Not seen on a phone yet.

## ISSUE-391 — Sports on the phone: wrong AM/PM, no UFC/F1/golf, sources not found, Crew overlapping the lists (owner screenshots, 2026-11-20)

- **Owner:** game times read "4:00 AM" where they should be PM; only basketball, soccer and football showed (no UFC, F1 or golf); opening a game said "Can't search for sources right now"; Crew ran behind the lists and overlapped the loader.
- **Times (root cause, found in `sports_model.kodi_offset`):** Kodi's clock text on a 12-hour phone ("04:00:00 PM") did not parse, so the offset fell back to Python's zone, which is UTC inside the iOS app, and every game showed in UTC. `parse_clock` now reads 24-hour and 12-hour text. Tests: `test_sports_model` (KodiClock: 12-hour text, New York and India cases).
- **Leagues and scores (root cause):** the phone's provider was JetExtractors, which only lists what Crew's add-ons carry, and it started Crew's collector each time a list loaded. Now `sports_hybrid.HybridProvider` takes every game, league and score from ESPN (lists refresh every 8 s, so scores and clocks are live), and Crew is asked only for one game's sources.
- **Sources:** `request_game` runs `sports_provider.crew_sources(game)` on a thread and matches Crew's games by league, start and team names (`sports_merge.same_game`). Opening a game (from Upcoming, the hub or Live Now) now searches on open. A search that Crew cannot answer shows "Can't search for sources right now" with Try again; one that finds nothing shows "None yet".
- **Tests:** test_sports_hybrid (new, registered): lists from ESPN including UFC, no Crew start on a list, sources only for a page that asks, failure vs "none yet", the one-game match, the eight-second refresh. test_sports_loop and test_sports_game updated to the new provider and the open-on-search call.
- **Not verified:** Crew's sources on a real phone (the owner's device); the rig runs sample data only. Whether Crew finds the streams for a given ESPN game is what the next phone check decides.

## ISSUE-392 — Live Now rebuilt as option B (owner picked B, 2026-11-20): big cards, real logos, no league tabs

- **Owner:** "I would like B now, code it all and ensure it matches with the rig and logos instead of circles of letters"; then "clean that up and remove the tabs at top".
- **Done (`sports_live_page.py`, `sports_live.py`):** each live game is one big card: the league and the clock on top, both crests (230 units, in a light circle) with the names under them, and the score in the middle with a red LIVE above it. A tap anywhere on the card opens the game page (where Play is). Source rows and "Find sources" buttons are gone from this page. Team crests are downloaded once and kept on the phone (`sports_live.with_crests`, through `sports_logos.crests`); a team with no crest shows an empty ring, never letters. The league chip row (All, NBA, NFL…) is removed.
- **Fixes found in the rig:** a score that wrapped into "88 – …" (the centre column is now wider); a team name that broke mid-word (names use the smaller font).
- **Tests:** test_sports_live (24, updated to the card model; the crest tests use temporary folders).
- **Desktop Kodi rig (sample data):** the card layout with real NBA crests; empty rings for teams without a crest. Not seen on a phone yet.

