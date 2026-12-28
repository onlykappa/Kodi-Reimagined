# Provider check review — 28 December 2026

Private work: `chat/provider-check`, from `beta/v1.4` at `512c7bfc`.
No merge or public release. The owner subsequently authorized a private test build.

## Findings

| Site | Cause and certainty | Change / recommendation |
| --- | --- | --- |
| Tokyo Toshokan | PROVEN: feed hashes occur in escaped description magnet links, including base32 BTIH. Unfiltered feed returned 150 entries; One Piece query 129; self-title query returned the same hash. | Read description magnets. Keep; filter and entries parameters worked. |
| ShowRSS | PROVEN: Stranger Things feed returned 50 items, including S01E01 at index 34. Newest-show feed returned two recent episodes. GUESS: historical-title coverage caused the original failure. | Assess raw name/hash rows independently of peer counts; prefer wanted episodes before truncation. Current baseline already retained up to 400 input rows. Keep. |
| Kick4ss | PROVEN: kick4ss.com homepage is an expired-domain page; its search returned 404. kickasstorrents.id and kkat.net returned real results; an impossible query produced a recognizable empty search page. | Prefer verified working origins; retain retired address history without retrying it. Keep. |
| Torrentz2 | PROVEN: configured torrentz2.nz failed DNS here while other sites answered. GUESS: there is no remaining current operator. | Recommend removing from active use until a genuine endpoint is verified; preserve saved key/name. This patch does not silently remove it. |
| 1337x | PROVEN: direct requests returned 403 challenge. Unauthenticated Torrentio and TorrentsDB returned 71 and 5 streams respectively labelled 1337x in the captured samples. | No challenge bypass. Direct reader remains available; it adds little demonstrated coverage on this connection. Labels establish reported provenance, not direct access or identical coverage. |
| TorrentDownload | PROVEN: search returned 403. Homepage linked official /feed_latest, which returned 50 entries with hashes. A script was appended after the RSS document. | Add safe RSS-prefix parsing; never execute trailing script. Keep recent-feed support; search refusal remains accurately reported. |
| MediaFusion | PROVEN: anonymous configuration UI generated a D-prefixed installation URL with zero streaming providers and no signed-in account. Public stream response also contained raw hash rows. | Keep owner configuration; no shared token. Instructions below. |
| UIndex | PROVEN: homepage, weekly, yearly, all-time and tested category Top 100 pages returned 200. Four general lists contained 420 rows / 251 unique hashes. Search, category browsing, all-torrents and detail requests returned 403, including with VPN off and with browser-style headers. | Owner approved enabling public lists as provider 33. Match locally; deduplicate by hash. Browse lists and Featured catalogue on demand. Featured release links may still be refused. |

Evidence is a point-in-time observation, not a guarantee of continuing availability.
No torrent payload, media file or playback was downloaded or tested.

## Check behavior

Normal Check: maximum four HTTP requests, two-second pauses, twenty-second budget,
cancel/gate checks before requests and during waits. Name plus valid nonzero hash
proves reading without asserting peer or debrid availability. Known-title misses
are coverage, not evidence of site failure. Result labels are additive; old keys,
records, switches and extension fields remain readable. Recent comparison controls
reuse two working responses within 120 seconds; they make no hidden extra requests.
Explicit Repair retains its existing separate address-discovery process.

Verified newest-list readers cover Tokyo, Nyaa, TorrentDownload, Kick, ShowRSS,
APiBay, YTS, EZTV, SubsPlease, TheRARBG, AnimeTosho, plus UIndex public lists.
Other adapters explicitly fall back to known-title checks: a universal latest-page
reader has not been implemented. ShowRSS rechecks the same show's feed, not a
global title search. UIndex self matching is local to its lists, not remote search.

## UIndex browser and expansion

Opening UIndex offers Trending; weekly, yearly and all-time Top 100; Movie/TV/Anime
Top 100; combined lists; Featured movies; and existing provider settings. Featured
loads one catalogue page at a time and follows the site's own release links on
selection. A film card is not a torrent source. Selecting a release shows metadata;
this browser does not itself start playback. Normal title search still uses the
existing identity/availability filters and source pipeline. Alternate encodes with
different hashes remain distinct. Matching hashes collapse to one source.

Source inspection found public autocomplete.php (names, IDs, seeders; no hashes)
and tmdb_hover.php (metadata, empty for the tested ID). Neither is an anonymous
full-index feed. robots.txt and sitemap.xml returned 404. No verified anonymous
full-catalogue API was found. The official RSS/Torznab offer requires account and
passkey and is excluded by the owner's constraints. No arbitrary endpoint scan,
browser-session token transfer or challenge solving was added.

LimeTorrents' old .lol origin redirected to .fun, which the existing reader parsed.
Remembered as the same provider, not an additional source family. Proven address
memory stores origin/host evidence only, with no query, title or configuration
token. AniDex RSS refused the connection here and remains unverified. A weekly
candidate-review scanner is plausible but not implemented; no automatic provider
enablement, approval queue, scheduler or new-provider review page was added.

## MediaFusion setup without credentials

1. Open https://mediafusionfortheweebs.midnightignite.me/app/configure.
2. Remain signed out. Leave streaming/debrid services unselected and credentials blank.
3. Choose ordinary preferences and select Generate Install URL.
4. From `https://host/D-<opaque-value>/manifest.json`, copy only the complete
   `D-<opaque-value>` path segment, including its prefix, into this app's setup box.
   The separate six-digit Kodi pairing flow is not this field.

The generated value is an opaque encrypted preferences bundle according to the
project docs. The host can interpret it; it contains no debrid credentials when
none are entered. No actual generated value is committed or shared. This instance
is publicly branded Midnight, a third-party community deployment; its legal
operator identity and production implementation were not independently verified.

## How upstream aggregators get 1337x results

Torrentio's inspected public code serves stored torrent metadata: PostgreSQL joins
files and torrents by IMDb, with provider labels; its architecture also describes
Mongo caches and Redis. The deployed current 1337x collection implementation was
not located in that public tree. TorrentsDB returned labelled results but no
authoritative current crawler implementation was found. Their results do not
prove that this Windows client can use the direct site in the same way.

Sources: [Torrentio repository](https://github.com/TheBeastLT/torrentio-scraper),
[repository queries](https://github.com/TheBeastLT/torrentio-scraper/blob/master/addon/crates/addon/src/infrastructure/repository.rs),
[TorrentsDB](https://torrentsdb.com/),
[MediaFusion quick start](https://github.com/mhdzumair/MediaFusion/blob/main/docs/getting-started/quick-start.md),
[UIndex RSS/API](https://uindex.org/vip.php).

## Validation and limits

Run `python -B scripts/run_provider_check_tests.py` offline; every suite runs in a
fresh interpreter with sockets blocked. Actual Python 3.8.10 is used locally.
The six captured-reader tests fail four assertions on 512c7bfc and pass after the
changes. Fixtures contain sanitized metadata excerpts, not whole challenge pages,
credentials, media, executable third-party scripts or generated setup values.

Browse-navigation tests cover menu/back, category/year/all-time selection,
Featured next/previous pages, refused release recovery and gate refusal. The
Windows package probe additionally opens the UIndex menu in native Kodi and
checks its DialogSelect window and Python log. Host mocks are not visual evidence.
Final native results belong to the linked workflow run. Not tested: exhaustive
live requests to all providers, every Featured page, all category/time combinations,
P2P or debrid playback, user upgrade state, account sign-in or iPhone behavior.
