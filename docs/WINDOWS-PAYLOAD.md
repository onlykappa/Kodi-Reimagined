# Windows application payload and background services

PR102, feature/windows-desktop. No merge, distribution or release approval.

`scripts/windows_payload.py --output /outside/repo/payload` acquires the existing
application's Kodi/Jurialmunkey, Google Drive, provider and Elementum locks. Every
archive retains its existing checksum/Git-tree verification. The Windows build
consumes shared source unchanged, applies existing authentication patches to staged
copies, generates application assets and applies the Windows landscape Home.
Native/core add-ons come from the official Windows installation, never an IPA.
No owner profile or runtime account tokens are inputs. Google desktop application
configuration uses the same build environment variables as existing packaging;
without those variables Google sign-in remains explicitly unconfigured.

The complete upstream Windows Elementum add-on includes the callback service and
native daemon. Its staged defaults select engine18220/callback18221 to match the
shared app's existing endpoints. No torrents are started by validation. Other
upstream dependencies retain their service entry points and attribution/licenses.

`scripts/windows_initialize.py --install /new/Kodi --addons /payload/addons`
checks actual Windows dependency closure before promoting the staged installation.
The iOS launcher extension is disabled only in its Windows copy. The Windows
initializer owns runtime lifetime and an exclusive profile lock. It imports the
shared service as a module and calls its transfer worker functions; it never
calls that module's iOS launch function or enables a fake iOS platform condition.

Seven supervised workers own transfers, Drive playback proxy, Continue Watching,
followed episodes, setup status, in-app notifications and playback pacing. The
shared transfer worker already owns debrid copies, uploads, Drive list refresh and
the library index; Windows does not start a second index owner. Each top-level
worker retries independently with bounded backoff. Kodi abort stops them. Receipts
contain worker names/state/exception classes, never account or media values.
The Windows browser adapter hands existing OAuth links to the default browser.

The application-native CI job installs official Kodi21.3, assembles this real
payload, stages it, and checks automatic startup, worker health after35seconds,
Elementum HTTP and clean exit on first launch and restart. It supplies no fixture
metadata/accounts/media, and uploads diagnostics only. It does not publish an
installable package. Native results and retained failures follow in
WINDOWS-NATIVE-RUNTIME.md.

Known platform boundaries: Apple AirPlay framework, preparation/conversion and
closed-application iOS notifications have no Windows equivalent in this change.
Preparation defaults off; this does not claim conversion or full feature parity.
Remaining landscape destinations and actual account-backed transfer/playback
acceptance still require their own validation. Home uses real shared metadata
routes; a failed external provider remains a separate integration failure.

Build Windows sources with core.autocrlf=false before checkout: licence/Git-tree
pins cover original bytes, including line endings. CI enforces this before both
application and nested module checkouts. Upstream provider SQLite validation uses
a scoped Windows build connection adapter to close each temporary DB explicitly;
all original integrity and schema checks are retained.

## Portable test package (2026-12-10)

`scripts/windows_package.py --install <fresh Kodi 21.3 x64> --payload <payload>/addons --output <dir>` stages
the payload into a copy of a fresh official Kodi install and writes `Kodi-Reimagined-Windows-x64-TEST.zip`
(+ `.sha256`). The zip holds Kodi, the add-ons, a portable profile (`portable_data`), `Start Reimagined.cmd`
(runs `kodi.exe -p`, so the owner's normal Kodi profile is never touched), `README-TEST.txt` and
`PACKAGE-MANIFEST.json` (SHA-256 of every file). An audit refuses logs, databases, tokens or account data;
the zip is byte-identical for identical input. The payload build now applies every desktop screen
(`windows_apply_ui.apply`), not only Home.

The manual workflow `windows-package.yml` (workflow_dispatch only) builds it on a Windows runner, unzips it
into a new folder, starts it and checks the workers, then attaches the zip to the run for download.
Evidence so far: unit tests with a fixture install (Linux). Not yet run on Windows, not tried on the
owner's PC. Still open: installer, upgrade and uninstall (roadmap step 6), Google sign-in needs the
desktop client variables at build time, no signing (Windows may show a SmartScreen warning).

## One-file installer (2026-12-10)

The package workflow also builds `Kodi-Reimagined-Setup-x64-TEST.exe` (Inno Setup, `scripts/windows_installer.py`) and uploads it as the
artifact `Kodi-Reimagined-Setup`: one double-click, no administrator prompt, installs under `%LOCALAPPDATA%\\Programs\\Kodi Reimagined`, Start menu
entry (and optional desktop icon) that runs `kodi.exe -p`, and an uninstaller. A newer Setup.exe upgrades in place; `portable_data` is written only
when missing and is never removed by the uninstaller. The probe installs it silently, checks the files, uninstalls it and records the result in
`result.json` (`installer`). The portable zip remains as a second artifact. Not signed: Windows SmartScreen will warn. Not proven on the owner's PC.

## In-app updates (no uninstall, no re-install)

The Windows app updates itself from inside Kodi (`service.kodi.windows.bootstrap/updater.py`):

- **Where builds come from:** GitHub releases tagged `windows-N` (N = the CI run number of the "Windows portable test package" run), with
  `Kodi-Reimagined-Setup-x64.exe` attached. The repository is public, so no token is needed. Releases are made only by the manual
  `windows-release.yml` workflow, run by the owner after testing; nothing else publishes one.
- **Which build is installed:** `addons/service.kodi.windows.bootstrap/build.json` (`{"build": N}`), written when the installer is built. A copy
  without one counts as build 0.
- **When it checks:** about 90 s after start-up, then every 12 hours while Kodi is open. A newer build adds a bell notice ("… is available · Tap
  to update"). Settings → Tools → Check for updates checks at once.
- **What the button does:** asks (Update now / Later), downloads the installer with a progress bar, checks its size and sha256 (GitHub's recorded
  digest, or the one in the release text; a release with neither is never offered), runs it quietly (`/SILENT /CLOSEAPPLICATIONS`) and quits Kodi.
  The installer has the same AppId, so it replaces the program files in place; `portable_data` (accounts, library, settings) is never touched.
  `/relaunch=1` makes it open Kodi again when it is done.
- **Not signed:** the installer is not code-signed. A file downloaded by the app carries no browser "downloaded from the internet" mark, so
  SmartScreen does not stop it; a first manual install still may show the SmartScreen warning.
- **Evidence:** logic is unit-tested (`scripts/test_windows_updater.py`). The real download-and-install over an older build is **not yet proven**
  on Windows; it needs two published builds.
