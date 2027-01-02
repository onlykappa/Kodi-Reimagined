# Google Drive setup, recovery and device-test procedure

Phase 3 delivers a credential-free configuration, reproducible add-on packages and host/mocked tests. These instructions are for a future **authorized Phase 4** target installation. They have not been executed on the iPhone. No Google account was connected during development.

## Preparation and provenance

The target remains iPhone 16 Pro, owner-reported iOS 27.0.1, non-jailbroken, using the owner's sideloader. The intended deployment artifact is an unsigned ARM64 Kodi IPA. Foundation conversion, entitlements, signing, profile import and exact OS compatibility are unresolved Phase 4 work; these add-on ZIPs are not an IPA. Read [foundation research](ios-foundation.md), [configuration import](ios-configuration.md) and [OAuth trust design](google-drive-oauth-design.md).

Use pinned Google Drive **1.6.14** (`4afe90331a9bb8aed4324e3686f2fb6d410f338d`) and Cloud Drive Common **1.5.21** (`35c94f265eab8324e504f3929ce05da359c17eed`). The older Omega catalogue entry is not equivalent. Provenance/file identities are in [source-lock](../migration/google-drive/source-lock.json); the [package evidence](../reports/drive-addon-packages.json) is from the earlier 1.6.8 / 1.5.11 archives.

The verified source cache and archives stay outside Git. To reproduce from that cache, run from the repository:

```sh
python3 -B scripts/package_drive_addons.py \
  --source-cache /home/deck/Projects/Kodi-iOS-private/drive-source-cache \
  --output /home/deck/Projects/Kodi-iOS-private/drive-addon-packages \
  --private-source-userdata /home/deck/.var/app/tv.kodi.Kodi/data/userdata
```

This reads the source profile only to compare sensitive values; it writes no source files. All 103 pinned inputs are hash-checked. Production ZIPs include licenses, exclude upstream tests/editor files, and are deterministic. No account database, personal STRM, media or original add-on settings are bundled.

The archives are `plugin.googledrive-1.6.14.zip` and `script.module.clouddrive.common-1.5.21.zip`; no checksums are recorded here for these versions yet.

## Target installation procedure — pending Phase 4

1. Validate/sign/install the trusted ARM64 foundation using the owner's sideloader. Launch a clean target once; discover its actual writable Kodi profile and save a private clean recovery copy. Never guess the iOS app-container path or overwrite the Steam Deck profile.
2. Acquire and verify Kodi Python 3, dateutil and pyqrcode for the target. The candidate dependency plan is not a downloaded installation; confirm manifest versions and iOS behavior. Stop and record a blocker if dependencies are unavailable. Install common first, then Google Drive, verifying the above versions/hashes. If enabling ZIP installation is required, use it only for these reviewed packages and restore the previous setting afterward.
3. Import the reviewed sanitized configuration using the separate profile-import procedure after skins/helpers are installed. The new home submenu entry opens `plugin://plugin.googledrive/` without account or folder identifiers. Preserve an Estuary/settings recovery route if Arctic Fuse controls fail.
4. Confirm subtitles and resume prompts are enabled, directory listing disabled, and folder cleanup disabled. Authentication uses only the built-in Desktop Google client and direct PKCE flow; see [direct sign-in](DRIVE-WITHOUT-SERVER.md). No automatic media export, deletion or Google login is configured.
5. Add the owner's account privately through the add-on's current pairing/Google consent flow. Keep Safari and Kodi on a consistent network/IP context. Verify the consent is **Drive read-only**, which grants account-wide reads/downloads; a media-folder UI filter does not narrow OAuth authority. Stop for unexpected permissions/endpoints. Never paste passwords, pickup codes, QR captures, account/folder IDs or tokens into GitHub.
6. Browse existing personal videos without uploading media. For library widgets and durable library-indexed resume, investigate the add-on's optional **private** STRM/library export on the target. Review destinations before enabling it; keep cleanup disabled and all personal STRM paths outside the repository and IPA. Raw unindexed browsing resume across restarts is not verified. Do not represent a plain Drive shortcut as already populated Fuse library widgets.
7. Execute the device matrix below and record actual build/device/results before claiming compatibility. Keep any raw account/media captures private; publish only reviewed/redacted evidence.

Accounts live in the add-on's private writable profile/account database. This is not a promise of OS-keychain encryption. Drive was absent from the baseline, so its first grant is new; saved accounts for other compatible add-ons remain separate private migration work. Expired, revoked or device-bound sessions may require reauthentication. Never embed account state in IPA resources.

## Recovery and rollback

| Failure | Diagnosis and bounded recovery |
| --- | --- |
| Sign-in configuration missing | Supply the Desktop Google client at build time; the app shows one configuration message and stops. |
| Consent timeout | Confirm Safari can reach the one-time loopback page while Kodi stays awake; restart consent. Keep codes and tokens private. |
| Expired access token | Refresh directly with Google for a locally owned grant; an unknown grant asks for sign-in again. |
| `invalid_grant`, revoked token or repeated consent | Preserve a private recovery copy, diagnose provider/OAuth-project state, then request new consent if required. Testing-status OAuth apps may have short-lived refresh grants. Do not repeatedly erase account databases or revoke other devices. |
| Offline/network outage | Keep saved account state and retry a bounded operation when connectivity returns. |
| HTTP 503 | The pinned OAuth wrapper retains its bounded request retry budget. Capture redacted failure if exhausted; do not add an endless loop. |
| HTTP 429 or quota/download 403 | The current OAuth wrapper stops its call on 429; it does not universally schedule Retry-After. Wait/back off and inspect actual quota/download availability; do not assume 5 TB storage grants unlimited bandwidth, enable billing, or create public shares to bypass limits. |
| Playback/subtitle/resume failure | Capture redacted Kodi/build/version and case details privately, compare a known supported test clip, and log the issue. Library-indexed resume and arbitrary browsed-video resume must be distinguished. Do not edit the original media to make tests pass. |
| Account removal/revocation | Provider revocation can sign out other Kodi devices. Require an explicit owner decision; it is not routine troubleshooting. |

Before any authorized target import, save its clean profile privately. To roll back the new integration, close **target** Kodi, restore that target recovery copy, and verify clean launch. For offline engineering comparison, reconstruct the previously reviewed Phase 2 configuration from its recorded commit into a separate safe copy; do not reset history or restore over the working Steam Deck. Keep private account-state backups encrypted/access-controlled using the owner's chosen private transfer method. Never publish recovery archives or unredacted logs.

## Real-device matrix — all pending Phase 4

Use owner-approved existing clips or privately staged licensed/synthetic fixtures. Creating/uploading media or revoking grants is not implicitly authorized by this plan.

| Case | Required evidence |
| --- | --- |
| First launch, account pairing, browsing and start | Actual signed build/OS, dependency versions, consent scope and redacted result; no credentials/screenshots of codes. |
| Range seeking and restart | Startup latency, forward/backward and near-end seeks, full/open-ended ranges where observable, interrupted connection recovery. Host tests do not establish device codec/network performance. |
| Subtitles | Adjacent supported subtitle selection, sync and on/off behavior on actual playback. |
| Resume | Indexed library prompt, beginning/cancel choices, app exit/restart persistence; separately test unindexed browsing and record unsupported behavior. |
| Authentication recovery | Normal expiry/refresh, offline/network recovery and deliberate failed grant using safe fixtures. Any live grant revocation requires separate owner choice. |
| iOS lifecycle | Background/foreground, screen lock, process eviction/relaunch, local-service availability and safe failure handling. |
| Fuse presentation | Every affected menu/widget/settings/playback view and side-by-side source comparison under the Phase 4 visual plan; owner screenshot review before release. |

## Reproducible host evidence

Run the project checks listed in [Phase 3 validation](../reports/phase3-validation.json). The approved [CI run](https://github.com/onlykappa/Kodi-Ios/actions/runs/40940315803) passed all 42 pinned common-module tests. Twelve pinned provider tests and nine pinned-source mocked refresh/resume tests passed locally. The original eight local socket errors remain in their historical report. Cleanup/destructor warnings are retained in ISSUE-016 for lifecycle investigation. These results prove neither live Google authorization nor iOS playback.
