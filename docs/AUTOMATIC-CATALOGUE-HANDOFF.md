# Automatic catalogue handoff: private Windows 1.4 candidate

The optional extension uses installed Chrome. A small native-messaging launcher
uses an existing Python 3.8+ installation. This feature bundles neither a browser
runtime nor a Python distribution. Shared metadata, Drive sync and UI controls
are implemented; live acceptance is still pending as described below.

## Setup and use

1. In Chrome's extensions page, load the unpacked `resources/chrome-reader`
   directory shipped inside `service.kodi.windows.bootstrap`. Keep that directory.
2. Copy its extension ID. In Kodi, open Settings > Reimagined settings > Library
   & storage > Saved sources > Connect Chrome, and enter that ID.
3. Open an HTTPS UIndex results page in Chrome. In the extension choose Connect
   to Kodi and approve its optional UIndex/native-messaging permissions yourself.
4. Saved sources > Scan UIndex in Chrome offers 1, 5, 10 or 100 pages. Completed
   pages are retained immediately; downloading or manually importing JSON is optional.
5. Normal UIndex checks and integrated title searches can use the connected tab.
   The existing public-list/direct path remains available when disconnected.

The native registration is current-user only, bound to one extension origin and
one explicitly selected Kodi profile. Conflicting registrations are refused.
Chrome must stay open with the selected UIndex tab. Missing Python is reported as
setup needed. This is an unpacked test extension, not a Web Store or TV release.

## Request boundaries

Only HTTPS UIndex `/`, `/search.php` and `/top.php` requests are queued. URL
credentials, sensitive query keys, fragments and cross-origin next links are
refused. Normal health checks retain the existing permission gate and four-request,
twenty-second budget. Chrome answers cannot be network controls for direct Kodi
requests. Explicit coverage jobs start at page 1 and follow actual same-query
next links, at most 100 pages, two seconds apart, twenty seconds per page and
fifteen minutes overall. A cap is not reported as whole-site completion.

The worker fetches HTML without redirects or dependent assets and stops at two
MiB. Fetched scripts do not run. Cookies stay in Chrome; only validated parsed
metadata crosses native messaging. Stop, gate loss, disconnect, expiry, repeated
pages and verification end a job. Late replies cannot add metadata. Refused,
rate-limited and honest empty responses remain distinct. Unknown peers stay unknown.

## Storage, scanner and sync

The active profile holds
`addon_data/service.kodi.ios.bootstrap/browser-catalog.sqlite3`; native jobs use
`chrome-metadata-jobs.sqlite3` alongside it. Existing provider records are additive.
Normal integrated-provider results are captured as well as UIndex observations.
Hashes deduplicate; aliases, provider provenance and dates are retained. Missing
later observations never delete earlier links. This catalogue is separate from
provider health and working-link history.

The scanner can consider thirty matching saved hashes absent from current results.
Title/year/episode, quality, provider switches and permission gates still apply.
Persisted peer/cache flags are discarded. Archive rows enter playable candidates
only after a current cache hit or positive current peer evidence through the
existing gated scanner. Silence does not prove dead or available.

Saved sources reuses existing Kodi select/progress/file dialogs. Both platform
source paths offer status, opt-in automatic Drive sync, Sync now, Stop sync and
JSON import/export. Windows adds Chrome setup/scan and a Providers shortcut.

Drive sync uses the existing downloads account and OAuth integration, with no new
scopes, credentials or public shares. Each device owns one private snapshot under
`Kodi Reimagined/Saved sources`. Sync unions remote snapshots before updating its
own file, preventing devices from overwriting one another's files. One background
job runs at a time, every five minutes when enabled, or on manual request. Account
changes, Stop and shutdown are checked between logical requests and during merges.
An already-running HTTP call may finish first. Credentials are pinned to the job's
account, including during token refresh.

The discovery marker uses Drive `properties`, visible to other applications
that already have access to the file; it does not change the file ACL or create
a public share. Legacy `appProperties` markers remain readable and the owning
device migrates them. This avoids relying on app-private metadata across distinct
platform OAuth applications. Reference:
[Google Drive custom properties](https://developers.google.com/workspace/drive/api/guides/properties).

Portable format `kodi-shared-link-catalog` version 1 is bounded to 100,000 hashes
and 64 MiB per snapshot/import. It includes names, hashes, sizes, aliases, provider
names and dates. It excludes cookies, credentials, account IDs, media, tracker and
playback URLs, cache flags and peers. Bare magnets are reconstructed locally.
Imports validate records, roll back on cancellation and add no duplicates on repeat.
Local device/config/progress state stays outside exports and Git.

## Evidence and outstanding acceptance

- Final Python 3.8 offline runner: all 423 tests pass, including the unknown-peer
  fix, cross-app Drive discovery, setup, worker and app-lock regressions.
- Installed Chrome in isolated offline tests: 27 DOM/pagination tests passed.
  Seven Node VM worker regressions and four setup/profile regressions passed.
- Windows packaging: initializer 55, package 9 and installer 8 tests passed.
  UI guidance: 186 vendored files and eight authored files passed.
- Compiled native launcher: framed messages, invalid origins and Chrome's
  `--parent-window` argument tested. The worker remains source-only in packages.
- A regression demonstrated unknown browser peer counts becoming known zero
  before the parser fix, and passing afterwards. Connected-check and manual-scan
  tests cover the private branch's real permission API.
- Cross-app Drive discovery failed before switching the marker to file properties;
  all twelve sync tests pass after the fix, including legacy-marker migration.
- Changed-file source scan: zero findings. Full repository scan: 65 findings in
  unchanged files (mockup file types/sizes, logos and synthetic test fixtures).
  No baseline findings are filtered out of the full check. AGENTS.md's pre-commit
  gate needs an explicit owner exception before a commit/build can proceed.

The latest live Chrome attempt returned `ERR_QUIC_PROTOCOL_ERROR` before UIndex
loaded, including after one reload. A working site connection and the user's
extension consent are needed before claiming real automatic handoff. No challenge
is automated. 1337x live automation remains excluded.

Earlier user exports establish a 500-row five-page scan with 468 unique hashes,
and pages 2–100 with 9,900 raw rows, 9,857 unique hashes and 43 duplicates. The
latter omitted page 1. Their union is 9,857, not 10,000 unique hashes or the site's
advertised 1.8 million entries. Host round-trip import retained all 9,857 and
repeat import added zero. Public pagination does not establish whole-database access.

Real Drive upload/download, Windows visual acceptance, playback of recovered
hashes and native Android/iOS execution remain unverified. No iOS device or simulator
is available. The Windows workflow now smoke-tests Saved sources in packaged Kodi;
a passing future run will establish that runtime check, not live site/playback.
Only the private `chat/provider-check` branch and private Windows build are in scope.
No public publication, merge or IPA release is authorized.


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
