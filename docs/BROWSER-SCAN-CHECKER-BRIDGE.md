# Five-page browser scan and checker cache

Historical research notes. Current implementation and acceptance status:
[Automatic catalogue handoff](AUTOMATIC-CATALOGUE-HANDOFF.md). References below
to unfinished dispatch describe the earlier file-import prototype.

Owner's live export `2026-12-29T03:09:36.397Z` confirms five readable pages numbered
2–6: 500 valid rows, 468 exported unique valid hashes, 32 reported duplicates,
four new page requests, 11.1 seconds, stopped at page cap with more available.
Independent recount found 468 distinct hashes and no malformed or repeated hashes
in the export. Raw per-page hashes were not exported, so the 32-removal figure is
validated by its count ledger rather than reconstructing the original pages.
The query is empty/category 0: this was the All torrents listing, not a named-title
query. It does not include page 1 or later pages.

Extension 0.3 now supports chosen counts 1–100 and all exposed next-page links with
a 100-page safety cap. The user must open page 1 for full-view coverage. It reports
start/end page, requested/actual count and end-vs-cap completion explicitly.
Larger coverage jobs have a maximum fifteen-minute lifetime and per-fetch
twenty-second timeout, two-second pauses, Stop and popup lease cancellation.
These interactive jobs do not change the normal checker's four-request/twenty-
second network budget. Schema 3 imports accept up to 100 pages / 10,000 rows in
an eight-MiB bounded metadata file; schema 2 five-page imports remain supported.
The later user export read 99 pages numbered 2–100: 9,900 raw rows, 9,857 unique
hashes and 43 reported duplicates, with 98 new requests in 272.6 seconds. It
reached the last page but omitted page 1, so complete remains false. Website
pagination does not establish access to all 1.8M reported database entries.

The owner demonstrated a real UIndex title search returning 100 hashes through
the installed click-to-read Chrome extension. This proves that page's reading;
the later export proves that pagination run, but neither proves permanent
verification reuse. Retention and cross-device metadata exchange are now in
`SHARED-LINK-CATALOGUE.md`; automatic Chrome dispatch remains unfinished.

Extension 0.2 follows actual same-origin, same-search next-page links, up to five
pages including the open page. Only four new HTML fetches are allowed, with
two-second pauses and a twenty-second deadline. Returned HTML stays in an inert
template, so fetched scripts/assets do not run. Stop aborts fetch; popup closure
loses its heartbeat lease and aborts within two seconds. Hashes deduplicate across
pages while different encodes remain distinct. Partial results retain a reason;
verification, rate limits, repetition and malformed links are not labelled a
successful full scan. A Retry-After value is retained as bounded seconds only.

The experimental app patch accepts the exported JSON through
`scripts/import_browser_scan.py --profile PATH --file SCAN.json`. The profile must
be named explicitly. The importer validates shape, age, origin, hashes and limits,
strips unrelated fields, preserves unknown peer counts, and writes an atomic
metadata-only cache. Canceled scans never replace existing data.

On a normal UIndex Check, a fresh imported observation (120 seconds) goes through
the existing saved-record path. Old fields, off/dl_off and other providers survive.
The evidence explicitly says browser-reported; it does not invent an HTTP 200 or
peer/debrid availability. Older observations fall back to the normal checker.
Candidate matching may reuse imported hashes for ten minutes, combined with the
existing public lists; the original identity/year/episode/availability filters
still decide whether to use them. A wrong-year cached result does not suppress
the existing public-list requests. Server cooldowns remain in force.

This is a file-import/cache connection, **not an automatic Chrome job-dispatch
bridge**. Nothing is installed in the owner's running Kodi. That app must receive
the matching code before the importer can be used. Do not copy files into the
live app or claim normal Check can yet open Chrome by itself. Automatic dispatch
requires a separately tested local/native messaging bridge and an explicit setup
step; no cookie export or browser profile import is proposed.

The next owner acceptance step is the five-page live scan and exported JSON.
Larger scans remain pending that evidence. The extension and checker patches are
versioned separately and remain local; no build, release, public push or merge.
