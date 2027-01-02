# Shared link catalogue: integration handoff

Historical source-only handoff. Superseded by
[Automatic catalogue handoff](AUTOMATIC-CATALOGUE-HANDOFF.md), which includes
native messaging, in-app tools and opt-in Google Drive sync. The unfinished-work
list below records the earlier research checkpoint.

Prepared against local Windows 1.4 research baseline `24783e9`, itself based on
public `windows-239` (`74487e127cc4f91463f40e844e77cdcc73ac6e16`). Local work only;
no push, build, merge, deployment, or installed Kodi profile changes.

## What is ready

`shared_link_catalog.py` is shared Python 3.8 standard-library code with no Kodi,
Chrome, network, Windows registry, or platform-specific imports. It uses the same
SQLite database as `browser_catalog.py`, in the explicit profile's
`addon_data/service.kodi.ios.bootstrap/browser-catalog.sqlite3`.

- A validated UIndex browser JSON import enters the shared catalogue.
- Completed, verified normal provider results are captured through
  `independent_sites._remember`, after the existing search gate. Capture runs on
  one bounded daemon worker, never waiting for database I/O on the search thread.
  Eight batches may wait; `note()` returns false if full. Pending writes can be
  lost at shutdown. Explicit imports are synchronous and report storage errors.
- One canonical 40-hex BTIH per record. Uppercase hex and 32-character Base32
  normalize to the same record. Sources union across devices and searches.
- First/last observation dates, release names/aliases, sizes and provider IDs
  remain searchable after a later scan omits a hash. Omission is not deletion.
- The portable file contains no resolved playback URL, account state, headers,
  cookies, service key, peer count, or cached flag. Bare magnets are rebuilt from
  hashes only when the host asks for discovery candidates.
- `discover_missing(profile, request, current, off, cancel)` compares the catalogue
  against a live search and returns matching hashes that search did not return.
  It checks release-name identity, year/episode and disabled source IDs. This is
  metadata matching, not proof of the torrent's contents or availability.
- `independent_sites.search_all(..., on_discovered=callback)` exposes that local
  discovery lane separately. It runs only inside the existing open gate, respects
  Stop and provider settings, and does not change the returned playable list or
  provider-health report. A stopped search never emits a discovery callback.
- The existing integrated `own_pipeline.run` also reads the catalogue after its
  normal search, regardless of early-search wrappers. At most 30 extra hashes
  enter its existing batched cache check. Only a current cache hit or positive
  seeder evidence from its existing gated peer scanner admits an extra row.
  Unknown, unavailable and cancelled extras never reach its resolver. Live
  candidates survive a missing, corrupt or unavailable catalogue.

## Host integration

All platforms use the same library and file schema. Call these operations from a
background job; large imports/discovery are not UI-thread operations.

```python
import shared_link_catalog as catalogue

# A completed extra source search; use its actual adapter ID, not a new domain.
catalogue.observe(profile_path, rows, source='knaben', cancel=stopped)

# Export on one device; copy through the owner's chosen file-sharing service.
catalogue.export_file(profile_path, shared_filename)

# Import on another device. Dates remain observations from the exporting device.
catalogue.import_file(profile_path, shared_filename, cancel=stopped)

# Existing scanner supplies its current candidates and locally disabled IDs.
extra = catalogue.discover_missing(profile_path, request,
    current=live_results, off=disabled_ids, cancel=stopped)
```

`extra` has `needs_availability_check=True`, `catalogue_metadata_only=True`,
`seeders=0` and `seeders_known=False`. Alternative host scanners must submit these
hashes to their existing authenticated debrid/cache or live-peer validation,
behind their permission gates and budgets, then validate the selected file. The
existing integrated pipeline is wired to those stages. Neither import nor
callback marks an item cached/playable or a site working.
Imported provenance labels are unverified metadata, not trusted provider grants.
No new provider is registered or enabled by importing this file.

Example callback seam (metadata intake only):

```python
independent_sites.search_all(request, cancel=stopped,
    on_discovered=availability_queue.accept_metadata)
```

`availability_queue` is an example for alternative host scanners, not a newly
created component. The existing pipeline uses `catalogue_extras` and
`admit_catalogue` directly, so early-search wrappers need no callback changes.
The callback must return promptly. Any later network work must recheck Stop,
the service/P2P/VPN gates and the existing request budget.

## File format and merge behavior

Kind `kodi-shared-link-catalog`, version 1, UTF-8 JSON. `count` describes the
exported unique rows; each row holds `torrent_hash`, `name`, byte `size`, epoch
`first_seen`/`last_seen`, `aliases`, and `sources` containing per-provider IDs and
observation dates. Additional input fields are ignored. Names and dates are
untrusted metadata. No arbitrary URL from a file is followed.

The receiver unions records by hash, preserves the earliest observation and
latest metadata, and unions per-source history. Same-time name/size conflicts
use deterministic ordering. Up to eight aliases and 64 source IDs per hash;
100,000 hashes and 64 MiB per portable file. A capacity error rolls back an
explicit import instead of silently evicting existing entries. Cancel during
an import transaction rolls it back. Discovery returns at most 150 rows by
default (hard maximum 500), using at most 2,000 text-match candidates.

Only a locally imported recent browser observation can serve the existing
browser health check. A portable-file import never writes that health snapshot.
The legacy UIndex cache API does not relabel another provider's stored hashes
as UIndex results. Corrupt catalogue storage does not break normal live searches.

The file contains viewing-interest metadata. Sharing is the owner's explicit
choice. No cloud service or automatic upload is added. To exchange both devices'
changes, import their files by union, then export the merged result; replacing
one cloud file without first merging could discard the other device's updates.

## Tools and verification

From a full matching 1.4 checkout:

```text
python -B scripts/test_shared_link_catalog.py
python -B scripts/test_browser_catalog.py
python -B scripts/test_browser_page_results.py
python -B scripts/test_stream_providers.py
python -B scripts/test_own_pipeline.py
python -B scripts/shared_link_catalog_tool.py export --profile PROFILE --file shared-links.json
python -B scripts/shared_link_catalog_tool.py import --profile OTHER_PROFILE --file shared-links.json
python -B scripts/shared_link_catalog_tool.py compare --profile PROFILE --file current-results.json --title "Example Film" --year 2024
```

`current-results.json` is an array of current candidates. Compare prints only
matching saved hashes absent from that array, marked for availability checks.
No command automatically discovers or edits an installed Kodi profile.

Offline Python 3.8: 32 new shared-catalogue tests, 5 retention tests, 13 browser
bridge tests, 19 provider-check tests and 61 existing pipeline tests pass. Four
new regression tests fail with the original `24783e9` import/search-history and
pipeline functions (no shared capture or supplemental candidates), and pass
with the new hooks. The broader independent-site suite
has 35 passes and two Kick4ss fixture/domain failures reproduced unchanged using
the baseline source. A pre-existing unclosed-file ResourceWarning is emitted by
the passing provider-check suite. No new online provider requests are tested by
these suites.

Real user exports: 468 and 9,857 hashes overlap completely. Their union exports
9,857 records in 3,669,295 bytes. A separate simulated receiving-device profile
imports 9,857; importing again adds zero; re-exported contents match exactly.
This does not establish additional unique coverage from another live provider.

## Still outside this handoff

- Automatic Chrome-to-Kodi job dispatch: unfinished separate prototype.
- Automatic cloud transport, scheduling, account/Drive setup, and a mobile
  import/export page: not implemented here.
- This source upgrade is wired into the integrated scanner, but no new binary
  has been built or installed. Alternative scanners can consume the callback.
- Native Android/iOS execution, SQLite versions, app integration, playback of
  extra catalogue candidates, and concurrent cloud-file conflict handling:
  not device-tested.
- Full UIndex database access, whole-site coverage, or a guarantee that saved
  torrents remain alive: not provided.

The unfinished `browser_native_bridge.py` scaffold in the working directory is
excluded from the commit and delivery package.
