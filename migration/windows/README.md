Current status for everyone: [docs/WINDOWS-STATUS.md](../../docs/WINDOWS-STATUS.md).

# Windows platform boundary

Owner direction (2026-12-09): Windows and iOS have separate launch/initialization
adapters. Further Windows work must not edit iOS sources. Work stays on
feature/windows-desktop in draft PR #102; no main merge or official release.

Windows-only implementation belongs here or in scripts/windows_*.py. Existing
shared modules may be consumed unchanged. The previously committed shared
compatibility repairs are historical work; further platform changes must use
Windows adapters instead of changing migration/bundled-bootstrap or iOS builds.

foundation.json pins the official Kodi 21.3 Windows x64 installer. elementum.json
pins an upstream Windows x64 archive for native investigation, not a production
integration approval. Native files are downloaded into an ephemeral Windows
runner, never committed.

scripts/windows_runtime_probe.py installs native Kodi into a disposable runner
directory, starts a portable profile, uses loopback JSON-RPC and a diagnostic
add-on to inspect embedded Python and the unchanged production bootstrap, then
tries the upstream Windows Elementum executable. It adds no torrents or accounts.
The diagnostic webserver is test-only. It is not an application launcher or a
production package and does not claim landscape UI or account parity.

Run the native-runtime job via workflow_dispatch in windows-regression.yml.
windows-native-runtime-evidence contains result.json and account-free diagnostic
logs. Automatic application configuration is an acceptance condition: an iOS-only
bootstrap no-op must remain a failed native test until a Windows adapter exists.
