# Windows port audit — 2026-12-09

Draft PR: https://github.com/onlykappa/Kodi-Ios/pull/102. Foundation is main
6d4c7a0016440966733797c5ceed44137d290c49. No release or merge authorized.

## Reuse and adaptation

| Component | Finding and next action | Evidence |
| --- | --- | --- |
| Kodi | Official 21.3 Omega x64 installer available; downloaded bytes match official SHA-256. Installation not tested. | migration/windows/foundation.json |
| Rig | Reuse Kodi 21.3 build, scenarios and screenshot infrastructure. Do not ship its bootstrap_copy: it removes the production service and adds synthetic scenarios. | scripts/kodi_rig.py: fetch_addons, bootstrap_copy |
| Providers | Preserve source contracts and provider locks; rig extracts Python dependencies from the existing IPA. Native add-ons must come from Windows builds, never IPA libraries. Full dependency closure pending. | scripts/kodi_rig.py: fetch_addons; migration/ipa-addons |
| Drive / downloads / episodes | Four shared modules unconditionally imported fcntl, preventing Windows imports. Replace with one POSIX/Windows locking adapter, preserving blocking queue updates and nonblocking transfer ownership. | file_lock.py and test_file_lock.py |
| HTTP | Native acceleration binds kodi_http_send/copy in KodiAirPlay.framework. Python transport exists; throughput and cancellation need Windows measurement. | native_http.py |
| Preparation | Native codec probing/conversion uses kodi_airplay_* exports. Import portability does not supply a Windows conversion engine. Need Windows native Kodi/FFmpeg capability assessment before preserving prepared-file semantics. | prepare_downloads.py |
| Elementum | Shared wrapper expects custom port 18220 and a Home-window property consumed by patched iOS service. Upstream default 65220 is already documented. A native Windows service adapter and configurable endpoint are needed; copying iOS framework or merely changing the port is insufficient. | elementum_engine.py |
| Notifications | iOS notification functions are optional framework exports. Windows scheduled notifications while app is closed remain missing. | native_notify.py |
| Storage / app state | Objective-C probes have fallbacks; Windows fallback behavior requires tests. | phone_space.py, app_state.py |
| UI / sign-in | UIKit glassbar and native URL opening need desktop counterparts. Portrait generator cannot be shipped as landscape parity. No UI changes in this checkpoint. | glassbar.py, native_open.py |
| Live / Sports / Trakt / library | Shared Python logic is reusable; inputstream binaries, account flows and actual playback remain untested on Windows. | bundled-bootstrap resources/lib |

## Validation and failures

Linux host: four locking tests pass, including four spawned processes making 120
serialized updates, nonblocking contention and exception release. Existing preparation
62, debrid 75, episode tracking 37 and upload-piece 2 tests pass. These are Python
fixtures, not Kodi rig, Windows playback or feature-parity evidence.

Initial project scan failed because 21 preserved ZIPs were Git LFS pointers.
`git lfs install --local` and `git lfs checkout` restored downloaded objects; scanner
then passed. An attempted test_driveupload.py command failed because that file does
not exist; corrected to existing test_drive_upload_pieces.py (2 passing checks).
CI uses the corrected name. No baseline archives were modified.

Windows/Linux CI now runs the shared lock and affected backend fixtures. It is a
regression workflow, not yet a complete Windows packaging workflow. No customized
installer, portable ZIP, performance baseline or stability acceptance is claimed.

## Owner testing once a candidate exists

Use a clean Windows 10/11 x64 VM or PC and a separate writable portable directory.
Do not install into an existing Kodi profile. First verify artifact checksums and
version 21.3; launch without accounts, then sign in using your own accounts. Test
mouse selection/context menu/scroll, keyboard/back, windowed/fullscreen at 720p and
1080p, then authorized playback, downloads, Drive, Live/Sports, library and Trakt.
Record startup time, working set, playback errors and restart recovery. Test upgrade
and uninstall with existing data. Redact tokens and account details before sharing
logs. These steps remain pending until the customized candidate is assembled.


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


## Capability decisions — 2026-12-10 (DEC-WIN-003, roadmap item 2)

Evidence labels: fixture = Linux host test; Windows CI = Python runner (`windows-regression.yml`); none of these is native Kodi or the owner's PC.

| Capability | Decision | Replacement / limitation | Implementation | Evidence |
| --- | --- | --- | --- | --- |
| Preparation / conversion | Unsupported in this version | No converter bundled; no preparation worker runs. ffmpeg (pinned, checksummed, licence-reviewed) is a later owner decision | table entry; shared `prepare_downloads.Native` never constructed on Windows | fixture + Windows CI (table test); not proven that unprepared files upload on Windows |
| AirPlay | Unsupported | Kodi for Windows has no sender. OS screen mirroring (Win+K) is untested | `airplay`/`glassbar` find no framework from a Windows install path | fixture + Windows CI |
| Notifications, app closed | Unsupported | In-app notices only | `native_notify` reports unavailable, never raises | fixture + Windows CI |
| Foreground state | Supported by adapter | Kodi always on screen; only the playback slowdown rest remains | `migration/windows/app_state.py` copied over the shared module in the payload | fixture + Windows CI; ISSUE-WIN-2 |
| Account sign-in browser | Supported | Default browser through `os.startfile`, http/https only, no spaces or control characters | `migration/windows/native_open.py` | fixture (mocked `startfile`) + Windows CI; real browser launch not proven |
| Free space | Supported | OS disk usage | shared `phone_space` falls back | fixture + Windows CI |
| Network transport | Supported, unmeasured | Python networking, no system accelerator | shared fallback | not measured on a PC |
| Paths | Limited | Spaces, non-ASCII, UNC-style prefix, backslash names rejected in manifests; case-insensitive lookup tested on Windows only; over 260 characters unsupported until long paths are verified | initializer integrity check | fixture + Windows CI |
| Atomic file replace | Supported | Waits out a reader on Windows (DEC-WIN-002) | `file_lock.replace` for four modules; 76 raw calls remain under a ratchet | fixture + Windows CI |

`special://` locations resolve through Kodi's `translatePath` in the Windows service; a profile folder with spaces and non-ASCII names passes the integrity check. Nothing here is a claim of feature parity.
