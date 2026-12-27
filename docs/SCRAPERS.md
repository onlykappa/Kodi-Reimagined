# Own sports scrapers (DEC-088)

Goal (owner, 2026-12-05): Sports depends on a debrid service and the physical stream only, not on The Crew, The Loop or the JetExtractors add-on. The game page shows only "Source 1, 2, 3".

## What exists

- `migration/bundled-bootstrap/resources/lib/own_sources.py`: Kodi-free layer, `fetch` injected. For one ESPN game it asks each extractor for its events, picks the single event that is this game, resolves its streams to playlists that really answered `#EXTM3U`, and returns source dicts (`id`, `addon` = neutral `Own`, `quality`, `language`, `viewers`, `play`). `play` is `{"e":"OwnSources","l":{"address":"<hls>|Referer=..&Origin=..&User-Agent=.."}}`, so `sports_source_probe.checkable()` is true and `Resolver` (one new branch) reads it like any plain address.
- Switch: env `KODIIOS_OWN_SOURCES=1` or a setting named `own_sources` passed as a callable. Default ON since 2026-12-05 (owner: the scrapers replace Crew and Loop); `KODIIOS_OWN_SOURCES=0` or the setting `off` turns it off. Nothing in the live Sports provider calls `own_sources` yet; `sources_for()` returns `[]` and makes no request unless enabled.
- Matching: league code (`sports_jet.league_of`), two teams (`sports_merge.same_team`, either order, because sites differ on who is listed first), start within 45 minutes, game not stale (`sports_match.status`). An event with no start is never matched. Two different matching events (doubleheader, lookalike) return nothing. Short names do not match ("Lakers" is not "Los Angeles Lakers": the existing rule, never guessed).
- Tests: `scripts/test_own_sources.py` (hand-written fixtures, no network, in CI). Live probe: `scripts/own_sources_live.py` (opt-in, read-only, not in CI).

## Extractors

| Key | Site | Readable code | Needs | Viewers | Status |
|---|---|---|---|---|---|
| a | StreamsCenter (`streamcenter.st`) | `extractors/streamscenter.py` | listing page, `/watch/<id>`, `/api/stream-link/...`, embed chain, edge grant | no | Listing and chain work live (see below); final playlist answers HTTP 403 from this sandbox |
| b | Streamed (`streamed.pk`) | `extractors/streamed.py` | JSON API, embeds | yes (`viewers`, `hd`, `language`) | **Site closed.** Live 2026-12-05 every URL returns a "Streamed Closure" page ("We are no longer operating Streamed"). Kept in code, returns nothing; remove when decided |

Streamed's embeds on `embed.st`, `embedsports.top`, `pooembed`, `embedindia` need `util/embedsportstop.py` (an encrypted-response decode helper); they are skipped, not guessed. Most other readable extractors (methstreams, mutstreams, reedstreams, volokit, xyz_alt, gsports, ondemand, embedsport2) depend on that same helper, so none was added. None of the other readable extractors reports viewer counts (only Streamed does). Small ones without a helper that could be next, unread beyond their imports: `streameast.py`, `streamseast.py`, `topembed.py`, `embedstream.py`, `fawanews.py` (already has `sports_fawa`).

## Live results (this sandbox, 2026-12-05, read-only GETs)

- ESPN: reachable; real games listed.
- StreamsCenter: listing reachable (45 events); matched 3 of 8 ESPN games (NHL, EPL, Serie A); the watch page names an embed source; the chain `api/stream-link -> streamec.st -> embedcenter.st -> hls_co.php` loads and exposes an edge grant URL on `edgestream3.pro`. The playlist at that address (and the bare `/sh/cdn/` one) answered **HTTP 403** from here, so no playlist was verified and no picture size or bitrate was measured. Cause unknown: could be the data-centre address, a token tied to the player page, or a missing header. Not worked around (owner rule: record blocks). A phone on a home connection may behave differently.
- Streamed: closed (above).

## Unproven

- That any own source plays on the phone. Streams from edge CDNs in these scrapers were PNG-wrapped MPEG-TS needing a local proxy (`strip_png`); the original add-on ran one. A plain direct address may fail on the phone even when the playlist loads. The source check (`sports_source_check`) will show that as Failed; it is not proven either way.
- Viewer counts and `hd` claims: only the Streamed API gave them, and that site is closed. The StreamsCenter watch page also carries `streamNo`, `language`, `hd`, `status` per source; this layer does not read them yet.
- Grant lifetime/renewal for edge links (`?grant=1` on the embed page) is not handled; a source found earlier than a few minutes ago should be re-resolved.
- The 14 encrypted files in `NOT-IMPORTED.md` are untouched.

## Needs a live-network rig run (or phone)

1. `python3 -B scripts/own_sources_live.py` from a residential network during a busy game window, to see whether the 403 is the sandbox address.
2. If playlists load: check picture size and bitrate with the same script, then a desktop-rig or phone play with `KODIIOS_OWN_SOURCES=1`.
3. Wiring into `sports_hybrid` as an extra source provider (not done; default stays untouched).

## Live findings (desktop rig sandbox, 2026-12-05; read-only GETs)

Evidence class: sandbox network, not the phone.

- The earlier HTTP 403 was **not the sandbox address and not a header problem**. An edge grant (`edgestream3.pro/sh/access/<token>/...m3u8`) answers
  `#EXTM3U` for the first 1 to 3 requests and then returns 403 for good (a burst of 8 gave `200,200,200,403,...`; 8 s later still 403). Header variants
  (Referer, Origin, iPhone UA, no Referer) made no difference once the grant was spent. `own_sources.walk` spends one hit verifying the playlist, so a
  second fetch (the probe, or a player) was refused.
- The playlist is a live sliding window (4 s segments). Its segment addresses are signed `*.image` files on a TikTok CDN (`tiktokcdn-eu.com`), and they
  need no grant, no Referer and no cookie. Each is a PNG that wraps MPEG-TS.
- `segment_processor._strip_png` (already vendored in `migration/own-extractors`) turns those into real MPEG-TS: sync bytes at 188-byte spacing,
  about 1.9 MB per 4 s segment, **3.6 to 4.0 Mbps**, fetched at about 0.19 s each.
- So a direct address cannot play: the segments are PNG-wrapped, and the playlist cannot be refreshed because the grant is spent. A working source needs a
  small local proxy that (1) re-walks the embed chain for a fresh grant on each playlist refresh, (2) rewrites segment addresses to itself and (3) strips the
  PNG wrapper. The original add-on did this (`proxy_server.py`, `segment_processor.py`). That proxy is the next piece of work.
- `own_sources.walk` should return the playlist body it already fetched instead of fetching again, so verification does not spend the grant.

## Local proxy (own_proxy.py, built 2026-12-05, owner approved)

- `own_segment.py`: the readable PNG/WebP unwrapping copied from `segment_processor.py` (MIT), nothing encrypted.
- `own_proxy.py`: stdlib, 127.0.0.1, random port, at most 8 handler threads, started lazily by `Resolver` (`own_proxy.shared().open(embed, referer)`), stopped with `stop_shared()` (also at exit). `GET /live/<id>.m3u8` walks the embed chain for a fresh grant (a playlist is reused for 2 s; after the first walk the next refreshes start at the page that minted the grant, about 0.8 s instead of about 1.9 s; two full-chain retries; the last good playlist is served up to 12 s more, then 502), rewrites segments to `/seg/<id>/<n>.ts`. A segment is fetched from an address the proxy read itself (by number, never a client URL), unwrapped, size-capped (8 MB), checked for TS sync bytes, kept in a 12-entry LRU. Only public https addresses; one private address refuses the whole playlist; `EXT-X-KEY` and `EXT-X-MAP` playlists are refused.
- `own_sources.walk` now returns the playlist body it fetched, and a verified source's first body is handed to the proxy (`proxy.seed`), so verification does not spend the grant. A source's `play` now carries `embed` and `embed_referer`; `Resolver` turns that into the proxy address, so no port number is ever stored.
- Host tests: `scripts/test_own_proxy.py` (12 tests, fake embed chain and CDN on local sockets, a grant that dies after 2 hits, PNG-wrapped segments in the three shapes, a failing refresh, an oversized and a non-video segment, private hosts, path-traversal ids, bounded threads). 20 playlist pulls and 10 segments use at most 11 grant hits and never reuse a spent grant.
- Not wired into the live Sports provider or the player hand-off: `OwnSources` sources exist only when `KODIIOS_OWN_SOURCES` is on and something asks for them.

### Desktop Kodi rig, sandbox network (2026-12-05)

Evidence class: desktop Kodi rig on this sandbox's network. Not the phone.

- Setup: pulseaudio running, TMDb Helper disabled over JSON-RPC, rig started, one StreamsCenter event whose broadcast was in progress (a US college football game, live per the listing and the picture), `Player.Open` of the proxy URL.
- Result: **it played.** The rig screenshot showed the live broadcast picture with the score bug (screenshot kept out of Git: it shows broadcast content). The clock advanced 0 to 99.1 s in 100 s of wall time, measured by a 1 Hz JSON-RPC sampler. The segments unwrapped to H.264 1280x720 at 59.94 fps plus AAC (ffprobe on one proxy-served segment), 1.7 to 1.9 MB each, about 0.4 s per segment through the proxy.
- Not smooth: one freeze of 6 s in that 100 s run, and Kodi logged `CVideoPlayerAudio::Process - stream stalled` several times across two runs (4 lines in all). The first run (about 67 s, polled more coarsely) showed the clock sticking for about 6 s twice. The proxy logged "refresh failed, serving the last playlist" 4 times in the first run and once in the second: a walk to a fresh grant sometimes fails (the edge hands out grants of 1 to 3 hits, one test grant allowed only 1, and mints right after other mints sometimes failed), and ffmpeg then sees an unchanged playlist until the next refresh. Causes of the freezes are not isolated. The shortcut page and a longer stale window were added after the first run and the second run was better, but one run is not statistics.
- Not proven: the phone (CPU cost of unwrapping about 2 MB of PNG in pure Python every 4 s on an iPhone, memory, background throttling, whether the app's Kodi build allows plain HTTP to 127.0.0.1), a second concurrent viewer, a game that is not live, grants renewing for a whole game (several hours), other StreamsCenter sources, the page's source check going through the proxy end to end (only the Resolver branch is host-tested), and wiring into the player (nothing starts an `OwnSources` play yet).

## Why walks fail, and what the proxy does about it (2026-12-05, sandbox network)

Evidence class: sandbox network, read-only GETs, one third-party edge (`edgestream3.pro`). Not the phone.

- **The failures are not rate limiting.** Sequential mints against a channel that does serve, 12 per spacing: gap 4 s `44..44..4.44` (5 of 12 ok), 2 s `.44.4.4..44.` (5), 1 s `..44444..4..` (4), 0 s `4444..44.444` (4). Spacing makes no difference. Per walk the embed chain always answers (200 at every hop, 0.7 + 0.35 + 0.45 s); the refusal comes only at the first playlist request on the new grant (403 mostly, some 503), at random, about 4 in 10 succeed. On one grant, 24 mints with three hits each: first hit ok 8 of 24, and a later hit ok in only 3 more hits (two second hits, and one third hit on a grant whose first two failed), 11 of 72 hits in all, so "1 to 3 hits per grant" is really "any hit may be refused".
- **Parallel mints help as independent tries do:** rounds with at least one success, 10 rounds each: 1 walk 4, 2 walks 5, 3 walks 7.
- **Alternating sources does not apply here:** every game that gave a playlist had exactly one embed source in its StreamsCenter watch page (4 of 4 checked), so there was no second source to mint from. Not tested whether different games' grants are independent of each other; they were not rate limited either.
- **Many failures are just offline channels.** Of the 43 listed events, every source tried except 4 refused at once (403, 404 or 503 on the first hit), including every game that had not started and the Seattle-Anaheim game after it ended; a 6 s spaced series on that dead channel failed 12 of 12. A walk failing is therefore ambiguous (refused at random, or the channel is not live); the proxy cannot tell them apart.
- **What the proxy now does:** a background worker per stream the player is pulling (stops 40 s after the last request) refreshes every 3 s with up to 3 walks started together (the first playlist wins), 2 rounds (the second round restarts from the full embed chain). The player's playlist request never waits on a walk except the very first one (up to 15 s). A failed refresh leaves the last playlist in place; it stops being served only after 25 s without a new one (502). The served playlist is a window of up to 6 segments that we assemble ourselves (the edge gives about 3): consecutive numbers, `MEDIA-SEQUENCE` is the number of the first, `EXT-X-DISCONTINUITY` kept, older segments stay only while their bytes are still in the LRU. The 3 newest segments are fetched and unwrapped into the LRU as soon as a playlist arrives (prefetch), so a segment request normally does not wait on the CDN.
- Host tests added (scripts/test_own_proxy.py, now 16): the player never waits on a walk and gets prefetched segments with no miss, every refresh failing still serves the last playlist within 0.5 s, the window grows past the edge's with consecutive numbers, the worker stops when nobody pulls, parallel walks beat random refusals.
- **Cost, stated plainly:** with parallel walks the proxy asks the third party for about 1.3 walks per second per stream (about 6 HTTP requests per second) in the runs below. That is a lot for a polite client; whether it is acceptable, or whether it could get an address blocked, is not known. Lowering `PARALLEL` and `ROUNDS` in `own_proxy.py` trades stalls for load.

### Three 120 s rig runs (desktop Kodi rig, sandbox network, 2026-12-05)

Not live games: at that hour (about 06:20 UTC) no listed game was in progress, so the three runs used the three channels that did serve a playlist (labelled UCLA, Celtics, Grizzlies in the listing, all before their start times). They carry a real picture and the same grant/segment mechanics, but whether they are a live broadcast or a placeholder loop is not known. Sampler: 1 Hz JSON-RPC `Player.GetProperties time`; "freeze" = the clock not advancing for more than 2.5 s; "stalled" = Kodi log lines `stream stalled`.

| Run | Clock at 120 s wall | First picture | Freezes (longest) | Kodi "stalled" | Refresh ok / failed | Walks ok / started | Stale playlist served | Segment misses / fetched | Prefetched |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 117.0 s | 4.2 s | 1 (8 s) | 1 | 32 / 6 | 41 / 156 | 4 | 7 / 35 | 32 |
| 2 | 116.9 s | 3.9 s | 2 (7 s) | 0 | 36 / 1 | 55 / 168 | 0 | 4 / 32 | 32 |
| 3 | 116.6 s | 4.0 s | 14 (5 s) | 0 | 29 / 9 | 42 / 183 | 2 | 5 / 32 | 31 |

Read honestly: the picture played and the clock kept up in all three (about 3 s behind wall time, which is the start-up), but it was not clean. Run 3 shows 14 short clock freezes with no Kodi stall line, so either the clock reports in coarse steps for these streams or there were short real stutters; I did not separate the two (no video capture). Kodi's own stall counter was 1, 0, 0. Segment misses (4 to 7 per run) are mostly the first three segments at start-up, before the prefetch has run. Against the first rig run (one 6 s freeze, 4 stall lines over two runs) this is not clearly better or worse; three runs on non-live channels do not prove it.

### PNG strip cost (sandbox, 2.3 GHz Xeon, pure Python, 4 real segments of 1.55 to 1.96 MB)

- CPU time per segment: 0.18 s (first call, warm-up) then 0.06 to 0.075 s; wall time the same. Output 1.6 to 2.0 MB of MPEG-TS per segment of 4 s, so about 2 to 4 % of one core of this machine.
- Peak extra memory during one strip: about 17.6 MB (`tracemalloc`) for a 1.96 MB segment, so roughly 9 times the segment, transient. Resident: up to 12 stored segments of about 2 MB (24 MB) plus that transient.
- What this implies for an iPhone 7, qualitatively and **unproven**: pure-Python CPython on an A10 core is likely slower than this Xeon core by a small factor, so a strip of a few tenths of a second per 4 s segment is probably affordable CPU-wise, but it runs next to Kodi's own decode and the wrapper segments could be larger or use the slower filter paths (this sample unwrapped through the fast path; filter 3 and 4 PNG rows are per-byte Python loops and were not exercised). The transient memory of about 18 MB plus the LRU is the more likely concern on a small-memory phone. No phone measurement exists.

### Plain HTTP to 127.0.0.1 on iOS

- The shipped `Info.plist` (rig IPA `build-275.ipa`, and `build_customized_ipa.allow_local_network`, which adds only `NSLocalNetworkUsageDescription`, `NSSpeechRecognitionUsageDescription` and an `audio` background mode) has **no `NSAppTransportSecurity` key at all**: no `NSAllowsArbitraryLoads`, no `NSAllowsLocalNetworking`. Nothing in the repository sets one.
- App Transport Security applies to URLSession/NSURLConnection. Kodi's HTTP goes through libcurl (`CCurlFile`) and FFmpeg's own sockets, which ATS does not govern, so the missing key is not by itself a block. The repository already relies on 127.0.0.1 HTTP in the same app: `drive_stream.DriveStream` (a 127.0.0.1 server Kodi's player and the AirPlay converter read, ISSUE entries around lines 859 and 875) and `sports_hls_proxy`. I did not re-check the phone logs that show those working, and none of this was tested for the own proxy on a phone: **unproven**.

## Per-site status (2026-12-05, sandbox network, no game live during the session)

| Site | Ported | Evidence | Needs |
|---|---|---|---|
| StreamsCenter | yes (key a) | Chain verified live; edge refuses about 6 in 10 grants at random; segments are PNG-wrapped, so served through `own_proxy`. Rig runs above. | Live game on the rig, then the phone. |
| FawaNews | yes (key c) | Chain verified live: direct HLS, playlist verified, 633 kbps; plain direct play, no proxy. **Owner reports it played on the phone** (owner-reported, not measured by us; `docs/SPORTS-SOURCE-EVIDENCE.md` still says unproven and predates this report). | Live match test (team pairing) and a 120 s stall count. |
| TopSurge (s3.vertex.st) | yes (key d) | Chain implemented from a live-observed structure (`api/player.php` JSON, embed page, signed playlist). The sample channel was off air (404), so it never produced a verified playlist here. **Unproven.** | A live window. |
| Streamed | not enabled | Closed (helper hosts and dead embeds); kept in code, not in the default tuple. | Nothing. |
| 720pStream | dropped | Owner reports it played on the phone, but the page needs JavaScript (anti-embed) to produce the stream; no static resolution is readable. Not ported. | A readable resolver. |
| LiveFeeds (nexa) | dropped | Behind Cloudflare in the sandbox; not statically resolvable. | None. |
| Others on the candidate list (streameast, streamseast.ws, total-sportek, isportsurge, onhockey, kingdome, cdnlivetv, rockylive, dlhd, ondemand, embedsportstop decoder) | not ported this round | Not probed or ported: no game was live, so a source could not be judged by playlist and segment timing, and I did not port code I could not verify. | A live window for each. |

## Politeness design

One stream asks its site at most about 2 requests a second (`own_proxy.Gate`). A 429 pauses that stream 30 s; repeated failed refreshes slow the refresh interval (3 s up to 15 s). Listings walk only channels that are really live (`live_only`, plus a 15 min `LIVE_SOON` gate for timed ones). A per-site circuit breaker stops asking a site that keeps failing. A 403 is recorded and not worked around. Parallel walks for StreamsCenter are a measured trade (about 1.3 walks a second per stream); lower `PARALLEL` to reduce load.

## Wiring on the Sports page

`sports_provider` sets `hybrid.own_sources = own_sources.sources_for_game` only when `KODIIOS_OWN_SOURCES=1` (or the `own_sources` setting) is on; the default is off. `HybridProvider` asks it in the same step as Crew and the Loop, in its own thread, so a slow or failing site never hides Crew's sources. `find` runs the extractors in parallel with a per-extractor timeout and calls `emit` after each one finishes, so the first source shows at once and the rest join. Ranking is the existing `sports_source_rank` (viewers, claimed height, language, measured results) and the page shows only "Source N"; no provider name leaves the code. Own sources are not forced above Crew or the Loop; they rank where measurement puts them. Host tests: `scripts/test_own_wiring.py`.

## What still needs a live window or the phone

- A live ESPN game on the desktop rig with `KODIIOS_OWN_SOURCES=1` for a 120 s run per working site with stall counts (not done: nothing was live).
- Live team-pair matching for FawaNews and TopSurge.
- Everything on the phone: playback, proxy memory and CPU, local HTTP. Host tests and the rig prove none of it.

<!-- own-sources-check:begin -->

### Source checker run (`scripts/own_sources_check.py`), 2026-12-05 15:51 UTC, desktop sandbox network 2026-12-05

Each site's own listing, not ESPN matches. "Live-looking" = listed as on now (or starting within 15 min). "Playable" = playlist verified and at least one segment fetched.

| Site | Listed | Live-looking | Resolved | Playable | Median kbps | Median time to first segment (s) | Needed proxy | Note |
|---|---|---|---|---|---|---|---|---|
| StreamsCenter | 38 | 8 | 0 | 0 | - | - | no | blocked: HTTP 403, left alone |
| FawaNews | 169 | 169 | 3 | 3 | 3440 | 1.5 | no | - |
| TopSurge | 192 | 30 | 3 | 3 | 1337 | 2.2 | no | - |
| StreamsEast | 166 | 100 | 2 | 2 | 5188 | 2.5 | no | - |
| StreamEastCool | 15 | 15 | 3 | 3 | 5922 | 1.8 | no | - |
| OnDemand | 390 | 41 | 3 | 0 | - | - | no | - |
| StreamEastGa | 6 | 2 | 1 | 1 | 2568 | 2.2 | no | - |
| Kingdome | 35 | 7 | 3 | 3 | 3938 | 1.2 | yes | - |
| StreamFree | 78 | 29 | 0 | 0 | - | - | no | blocked: HTTP 403, left alone |
| LiveTV | 183 | 183 | 3 | 3 | 3718 | 2.5 | no | - |

| Channel | Site | Resolved | Playlist ok | Segment bytes | kbps | Picture | First segment (s) | Proxy | Host | If not |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | StreamsCenter | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 1 | FawaNews | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 2 | FawaNews | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 3 | FawaNews | no | no | 0 | - | - | - | no | - | HTTP 404 |
| 4 | FawaNews | no | no | 0 | - | - | - | no | - | HTTP 404 |
| 5 | FawaNews | yes | yes | 841488 | 898 | - | 1.46 | no | 193.47.62.41 | - |
| 6 | FawaNews | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 7 | FawaNews | yes | yes | 5160788 | 3440 | - | 1.2 | no | live01-cn-ali.kdptepw.cn | - |
| 8 | FawaNews | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 9 | FawaNews | yes | yes | 5664628 | 3776 | - | 1.5 | no | live01-cn-ali.kdptepw.cn | - |
| 1 | TopSurge | yes | yes | 657060 | 1314 | - | 2.19 | no | hls.lshls.st | - |
| 2 | TopSurge | yes | yes | 668904 | 1337 | - | 2.16 | no | hls.lshls.st | - |
| 3 | TopSurge | yes | yes | 679432 | 1358 | - | 3.03 | no | hls.lshls.st | - |
| 1 | StreamsEast | yes | yes | 2542324 | 5084 | 1080p | 2.49 | no | mossmatrix.s3.eu-north-1.amazonaws.com | the picture list did not load |
| 2 | StreamsEast | yes | yes | 1323144 | 5292 | 1080p | 2.57 | no | mossmatrix.s3.eu-north-1.amazonaws.com | segment answered 403 |
| 3 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 4 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 5 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 6 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 7 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 8 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 9 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 10 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 11 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 12 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 13 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 14 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 15 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 16 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 17 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 18 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 19 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 20 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 21 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 22 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 23 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 24 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 25 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 26 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 27 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 28 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 29 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 30 | StreamsEast | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 1 | StreamEastCool | yes | yes | 8348892 | 5565 | 720p | 1.71 | no | chatgpt.hereisman.net | - |
| 2 | StreamEastCool | yes | yes | 7403628 | 5922 | 720p | 1.8 | no | chatgpt.hereisman.net | - |
| 3 | StreamEastCool | yes | yes | 9144696 | 6096 | 720p | 1.8 | no | chatgpt.hereisman.net | - |
| 1 | OnDemand | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 2 | OnDemand | yes | yes | 0 | - | - | - | no | messi.damitv.st | segment answered 403 |
| 3 | OnDemand | yes | yes | 0 | - | - | - | no | messi.damitv.st | segment answered 403 |
| 4 | OnDemand | yes | yes | 0 | - | - | - | no | messi.damitv.st | segment answered 403 |
| 1 | StreamEastGa | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 2 | StreamEastGa | yes | yes | 3947060 | 2568 | - | 2.21 | no | edge.candyshop.st | - |
| 1 | Kingdome | yes | yes | 4181872 | 4151 | - | 1.37 | yes | dovomin.cyou | - |
| 2 | Kingdome | yes | yes | 3794592 | 3938 | - | 1.25 | yes | dovomin.cyou | - |
| 3 | Kingdome | yes | yes | 3240556 | 3363 | - | 1.19 | yes | dovomin.cyou | - |
| 1 | StreamFree | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 2 | StreamFree | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 3 | StreamFree | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 4 | StreamFree | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 5 | StreamFree | no | no | 0 | - | - | - | no | - | no stream (off air or not live) |
| 1 | LiveTV | yes | yes | 6959008 | 3472 | - | 2.41 | no | a121.azplay58.me | - |
| 2 | LiveTV | yes | yes | 7747292 | 3718 | - | 2.47 | no | a25.azplay58.me | - |
| 3 | LiveTV | yes | yes | 8554940 | 3925 | - | 8.86 | no | a120.azplay58.me | - |

| Candidate (not ported) | Listing probe |
|---|---|
| streameast.ga | answers (233444 bytes) at v2.streameast.ga, embed hosts: auth.streamea.st |
| v2.streameast.ga | answers (233444 bytes) at v2.streameast.ga, embed hosts: auth.streamea.st |
| stream-east.org | answers (267664 bytes) at stream-east.org |
| streameast.vg | answers (101079 bytes) at streameast.vg, 152 listed events |
| streameast.cool | answers (127460 bytes) at streameast.cool |
| gooz.aapmains.net | HTTP 404 |
| reedstreams.pk | answers (179907 bytes) at reedstreams.pk |
| reedstreams.to | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway> |
| rockylive.st | answers (105164 bytes) at rockylive.st |
| onhockey.tv | answers (16521 bytes) at onhockey.tv |
| cdnsport.ru | answers (44362 bytes) at cdnsport.ru |
| streamsports99.su | answers (6990 bytes) at streamsports99.su |
| streamcenter.st | answers (177087 bytes) at streamcenter.st |
| streamscenter.st | answers (122 bytes) at streamscenter.st |
| totalsportekl.is | answers (227233 bytes) at totalsportekl.is |
| totalsporteke.st | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| isportsurge.ws | answers (119987 bytes) at isportsurge.ws, feed hosts: isportsurge.ws |
| methstreams.gs | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| embedsports.top | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| embedsport.live | URLError: <urlopen error [Errno 104] Connection reset by peer> |
| ihdstreams.top | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway> |
| mut.st | HTTP 403 (blocked) |
| topembed.pw | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway> |
| cdnlivetv.tv | answers (166745 bytes) at cdnlivetv.tv, embed hosts: cdnlivetv.tv |
| kingdome.li | answers (7230 bytes) at kingdome.li |
| damitv.st | answers (853156 bytes) at ondemand.st |
| 720pstream.cx | answers (722996 bytes) at 720pstream.cx |
| givemenbastreams.com | answers (122 bytes) at ww17.givemenbastreams.com |
| givemenflstreams.com | answers (122 bytes) at ww17.givemenflstreams.com |
| flyembed.cfd | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway> |
| tim-streams.com | answers (1474 bytes) at tim-streams.com |
| volokit2.fun | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway> |
| nbawebcast.app | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| playoffsstream.com | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| blogs.st | answers (0 bytes) at blogs.st |
| soccerbox.st | answers (692566 bytes) at soccerbox.st |
| mybuffstreams.plus/home7 (Buffstreams) | answers (126413 bytes) at mybuffstreams.plus |
| livetv.sx/enx/ | answers (275058 bytes) at livetv.sx |
| sportsbite.org | answers (191976 bytes) at sportsbite.org |
| thedaddy.li | answers (1144120 bytes) at thedaddy.li |
| ntv.cx/matches/raptor | answers (10387 bytes) at ntv.cx |
| www.fctv33go.quest | answers (68543 bytes) at www.fctv33go.quest |
| strmcrnr.st | answers (2776 bytes) at strmcrnr.st |
| streamfree.top | answers (84843 bytes) at streamfree.top |
| roxiestreams.cc (status page) | answers (3340 bytes) at roxiestreams.cc |
| roxiestreams.info | answers (12434 bytes) at roxiestreams.info |
| roxiestreams.su | answers (12034 bytes) at roxiestreams.su |
| crackstreams.io/index-v73 | answers (29030 bytes) at crackstreams.io |
| www.fawanews.sc | URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate  |
| soccer100.st | answers (90963 bytes) at soccer100.st |

| Site (own_domains) | First known address | Serving now | Candidates contacted | Moved |
|---|---|---|---|---|
| streamseast | streamseast.ws | streamseast.dad | 8 | yes |
| streameast_org | stream-east.org | stream-east.org | 8 | no |
| streameast_cool | streameast.cool | streameast.cool | 8 | no |
| streameast_vg | streameast.vg | streameast.vg | 8 | no |
| reedstreams | reedstreams.pk | reedstreams.pk | 8 | no |
| ondemand | ondemand.st | ondemand.st | 8 | no |
| onhockey | onhockey.tv | onhockey.tv | 8 | no |
| rockylive | rockylive.st | rockylive.st | 8 | no |
| cdnsport | cdnsport.ru | cdnsport.ru | 8 | no |
| topsurge | topsurge.st | topsurge.st | 8 | no |
| fawanews | fawanews.sc | - | 8 | no |
| totalsportek | totalsportekl.is | totalsportekl.is | 8 | no |
| roxiestreams | roxiestreams.info | roxiestreams.cc | 8 | yes |
| buffstreams | mybuffstreams.plus | mybuffstreams.plus | 8 | no |
| kingdome | kingdome.li | kingdome.li | 8 | no |
| livetv | livetv.sx | livetv.sx | 8 | no |
| sportsbite | sportsbite.org | sportsbite.org | 8 | no |
| daddylive | thedaddy.li | thedaddy.li | 8 | no |
| ntvstream | ntv.cx | ntv.cx | 8 | no |
| fctv | www.fctv33go.quest | - | 8 | no |
| streamfree | streamfree.top | streamfree.top | 8 | no |
| crackstreams | crackstreams.io | crackstreams.io | 8 | no |
| streameast_ga | v2.streameast.ga | v2.streameast.ga | 8 | no |
| streamcenter | streamcenter.st | streamcenter.st | 8 | no |

Address changes seen (old -> new, date): streamseast: streamseast.ws -> streamseast.dad, 2026-12-05; roxiestreams: roxiestreams.info -> roxiestreams.cc, 2026-12-05

<!-- own-sources-check:end -->

## Sites added after the first round (2026-12-05, sandbox network, live window: Saturday football and F1)

Evidence labels: **sandbox** = this tool run from the build sandbox; **owner** = the owner says it plays on the phone; nothing here is proven on the phone by us.

| Site | Status | What the checker/probing showed | Why not (if not ported) |
|---|---|---|---|
| StreamsEast (streamseast.ws -> .dad) | ported (key e) | Listing has start times and the ESPN event id (exact match). End to end with a live Premier League game: match page `isLive = "in"` -> embed -> packed player script (plain arithmetic, `own_sources.unpack`) -> direct HLS, 4 rungs up to 1080p, advancing live playlist. At the time of the full table no match was flagged `in` (games had just kicked off, page still `pre`), so the table shows 0 playable. One caveat: the stream behind the "liverpool" slot was named `hull` in its file name; the picture could not be checked, so it is **not shown that it is that game's feed**. | |
| StreamEastCool (streameast.cool) | ported (key g) | Sandbox: 3 of 3 resolved channels playable, about 5 Mbps, 720p, first segment about 1.8 s, direct, no proxy. Chain: front page `LIVE` pill -> event page -> embed -> `window.atob('<base64 playlist address>')` -> multi-quality HLS. | |
| OnDemand (ondemand.st) | ported (key h) | JSON API with start times, teams, league, status and viewers; `extract-url/<id>` gives a signed playlist; sandbox: playlist verified, **segments answered 403** from `messi.damitv.st` (0 playable here). Recorded, not worked around; the owner says OnDemand works on the phone, so the phone may be accepted where this sandbox is not. | |
| LiveFeeds / TopSurge (topsurge.st, cdnsport.ru) | TopSurge ported earlier and now verified: 3 of 3 playable (about 1.35 Mbps, first segment 2.0 s). cdnsport.ru lists clean JSON (`/data.json`, 202 matches, 17 live) but every link is `nizar.nexa.st/ch.php?id=N` (the nexa player, JavaScript/Cloudflare), not statically resolvable. | | nexa links |
| stream-east.org | **not ported** | Listing is clean (`a.event-card.live-card`, ISO times, 113 events). The event page hands the player to `soccerbox.st/<league>/<slug>-stream`, whose player is `sts.ninguno.cc/.../embedv4.min.js` with an opaque `data-play` token: a JavaScript player. | JS player with token |
| streameast.vg (and soccer100.st, soccerbox.st, foxiy.st/foxje.st/ftrend.st feeds) | **not ported** | Listing is a readable JSON array (159 events, 9 flagged LIVE). Feeds go `trendy48.site/tai/...` -> `taifood-blog.asia/embed-noads/...`, where the player bundle mints the playlist with a protobuf POST that needs a network API key and a ChaCha20-Poly1305 answer. The vendored decoder hard-codes that key; copying it is excluded by the rules, so this is **not resolved statically**. | token + encrypted answer |
| RockyLive (rockylive.st) | **not ported** | Event pages embed `rockylive.st/embed/waiting.php?id=<event id>`; the vendored `embedhd_api` resolves it through the same taifood mint. | same token + encryption |
| ReedStreams (reedstreams.pk; api.reedstreams.link) | **not ported** | JSON API is readable (`/api/matches/all`, `/match/<id>` with sources). Sources are: `alpha.reedstreams.pk` (a DASH player with Clear Key kid/key pairs in the page, not HLS), taifood (token, as above) and `watchthematch.online/embed/<base64>` wrapping `click.blossomz.store:8443/play/<n>`, which reset the connection from the sandbox. reedstreams.to is unreachable from the sandbox (proxy 502). | DASH+key, token, host unreachable |
| OnHockey (onhockey.tv) | **not ported** | A 16 KB legacy page whose schedule is a script-filled div; hockey only. | JavaScript listing |
| streameast.ga / v2.streameast.ga | **not usable** | Redirect loop (302 to itself) from the sandbox; the vendored extractor targets it. | redirect loop |
| 720pStream, cdnlivetv.tv, kingdome.li, totalsportekl.is, isportsurge.ws, streamcenter.st, streamsports99.su, tim-streams.com, soccerbox/soccer100 | answer (listing probe in the table) | Not ported this round: no per-site chain was traced; those with a JSON API (cdnlivetv.tv, kingdome.li) are the next candidates. | not examined |
| livetv.sx, sportsbite.org, thedaddy.li, ntv.cx, www.fctv33go.quest, strmcrnr.st, streamfree.top, roxiestreams.cc/.info/.su, crackstreams | answer (200, real page) | Owner-reported addresses, probed only. roxiestreams.py, fctv.py and streameastV2.py are in migration/own-extractors/NOT-IMPORTED.md (encrypted) so they stay out; the other sites were not traced. | not examined |
| mybuffstreams.plus/home7 (Buffstreams) | answers (126 KB real page, 91 links, league pages such as /nflstreams2, /soccer-live-streams) | **not ported**: the event page was not traced (the first matching link was the home page itself) and the vendored buffstreams.py is in NOT-IMPORTED.md (encrypted), so there is no readable chain to follow; owner-reported as opening. Next step: trace one event page for iframe/player. | not examined |
| mut.st, ihdstreams.top, reedstreams.to, topembed.pw, flyembed.cfd, volokit2.fun | unreachable from the sandbox (403 or proxy 502) | Cause unknown (could be the sandbox proxy); not counted as dead. | |
| totalsporteke.st, methstreams.gs, embedsports.top, nbawebcast.app, playoffsstream.com, www.fawanews.sc | TLS verification fails through the sandbox proxy | Not counted as dead (FawaNews is verified live through the address its extractor uses). | |
| givemenbastreams.com, givemenflstreams.com, streamscenter.st, embedsports.me, gooz.aapmains.net | dead or parked | 122-byte `ww17.*` parked pages, `sportsframe.me/404`, 404. | parked |

## Domain resolver (`own_domains.py`)

The original add-on pushed current addresses into `domains.json` with an encrypted updater that is not imported. `own_domains.Domains` does it ourselves, Kodi-free with an injected fetch: owner's address, code address, the address a redirect gave, a status page for a brand that publishes one (roxiestreams.cc), an injected `discover(brand)` hook (a web search; the app has no search engine, so a person or agent run adds found addresses to `SITES[..]['known']` after checking the page), then the same brand on other endings (21 TLDs). At most 8 candidates per site per run, 4 at a time, 5 s each, a parked page (tiny body, `ww17.*` host, for-sale wording) never counts, the page content must show the site's markers, a success is cached for a day, a failure for six hours, and each move is logged (old, new, date). `export_domains_json()` gives the `{ExtractorClass: [domains]}` map `ownextractors/extractor.py` reads. `own_sources` uses it for StreamsEast, StreamEastCool, OnDemand and FawaNews (`base_of`). Address changes seen so far: streamseast.ws -> streamseast.dad (2026-12-05); totalsporteks.st -> totalsportekl.is (reported by the coordinator); crackstreams.io -> crackstreams.st was found by the resolver but its content check is weak (matches the word "crack"), so treat it as **unverified**. fctv33go.quest and v2.streameast.ga fail their content checks today, which is a marker problem or a real failure, not established.

## Third batch (2026-12-05, sandbox network; evidence labels as above)

| Site | Status | Evidence / reason |
|---|---|---|
| v2.streameast.ga (StreamEastGa, key i) | **ported** | The "redirect loop" is a cookie need: the address bounces through `auth.streamea.st/SsoHandoff.php`, which sets a cookie and sends you back; without a cookie jar it loops forever. `real_fetch` now keeps an in-memory cookie jar (this Kodi session only), as a browser does. Chain: front page `a.m-card--live` (+ `data-time` epoch) -> event page -> `wikisport.info/strm/N.php` -> `xstream.st` player page -> `const streamUrls=[...m3u8?st=..&e=..]` (signed). Checker: 1 of 1 resolved channel playable, 5.6 Mbps, 2.5 s to first segment (the other 3 live-looking cards had no stream). |
| kingdome.li | **ported later, see "Kingdome" below** | superseded: the decoder only wraps segments in PNG; own_segment strips them. |
| cdnlivetv.tv | not ported | `api.cdnlivetv.tv/api/v1/events/sports/?user=cdnlivetv&plan=free` lists 212 events with channel player URLs, but the player page assembles the playlist address from base64 fragments in script and adds a `ref_token` plus a P2P engine. Script-assembled address with a token. |
| streamfree.top | ported (fourth batch) | A documented public API (`/api/v1/streams?category=soccer`, 44 streams, with `match_timestamp`) giving `strmfree.st/embed/...` iframes; the embed's script builds `/live/<variant>/index.m3u8?_t=&_e=&_s=` from a token table (`_0x[VARIANT]`). **Corrected later (fourth batch): the table is plain JSON in the page, not computed; ported.** |
| thedaddy.li (DaddyLiveHD) | not ported | 1.1 MB front page with 1757 `watch.php?id=N` channels; it is a 24/7 channel list, and the vendored OnDemand code shows the same network uses a short-lived `hls-token` call. Not traced further. |
| livetv.sx | not ported | `eventinfo` pages lead to a script-driven web player; not traced. |
| sportsbite.org | not ported | The only `.m3u8` on the front page is an "all streams" playlist link (`/_ds/all-streams.m3u8`); event pages not traced. |
| ntv.cx, crackstreams.io, strmcrnr.st | not ported | ntv.cx is a small server-rendered app that was not traced; crackstreams answers with category pages only; strmcrnr.st is a 2.7 KB single-page app (a JavaScript bundle renders everything). |
| www.fctv33go.quest | resolver marker fixed | It answers (title "FCTV33 live sports today", per-sport `.html` pages). The earlier "fails its content check" was the resolver's 5 s timeout, now 8 s. Not ported (fctv.py is in NOT-IMPORTED.md; pages not traced). |

## Live rig run (desktop Kodi rig 21.3 on Linux, sandbox network, Saturday 2026-12-05 about 14:55-15:15 UTC)

Label: **desktop Kodi rig, sandbox network**; not the phone. A game was live: Serie A, Monza vs Como (`espn:SERA:401874975`). Own sources were found for it by the extractors (one stream each from FawaNews, TopSurge, StreamEastCool and OnDemand; none from StreamsCenter, StreamsEast (page `isLive "in"` but no embed offered for this match) or StreamEastGa). Each stream was played with `Player.Open` for 120 s with the headers the app would send (the address with its pipe headers). Sampler: 1 Hz JSON-RPC `Player.GetProperties time` of the active player; "freeze" = clock not advancing for more than 2.5 s; "stalled" = Kodi log lines `stream stalled`. No picture review (screenshots stay out of Git, and none were compared).

| Site | Clock at 120 s wall | First picture | Freezes (longest) | Kodi "stalled" | Notes |
|---|---|---|---|---|---|
| FawaNews | 108.8 s | 8.4 s | 1 (5 s) | 0 | plain `http://` address on a bare IP, direct |
| TopSurge | 103.7 s | 15.6 s | 1 (8 s) | 0 | direct, signed playlist |
| StreamEastCool | 103.5 s | 11.6 s | 1 (4 s) | 0 | direct |
| Kingdome (via own_proxy, F1/Chelsea-Liverpool slot) | 109.0 s | 1.5 s | 1 (4 s) | 0 | 14 refreshes ok, 0 failed, 0 stale served, 3 segment misses of 12 fetched; PNG strip works (100 % TS sync bytes on a real 2 MB segment) |
| OnDemand | 0 s | none | - | 0 | Kodi's ffmpeg got **HTTP 403** on the segments (`messi.damitv.st`, through a `/live-hls/proxy?url=` rewrite) with the headers the app sends; not worked around. Owner says it works on the phone: unproven here. |
| StreamsCenter | not run | | | | no listing matched this game; its channel list showed a block (403) in the checker runs |
| StreamsEast | not run | | | | for this game it listed the match as live but offered no embed; the earlier hand check on Chelsea-Liverpool gave a direct 1080p HLS, but its file name did not match the game and **the picture was not compared**, so it is not shown to be that game's feed |

An earlier pass of this run had a bug (the sampler read player id 1; the player is id 0), so its "clock 0" lines for TopSurge and StreamEastCool were discarded and the runs repeated above.

Through the real provider with the switch on (`KODIIOS_OWN_SOURCES=1`, host Python, not the Sports page UI): requesting the Monza game gave 2 own sources about 4 s after the request, appearing alongside the others as they finish (`sports_hybrid` own thread), named by the page as "Source N". **The Sports page itself was not driven in the rig** (no documented route to open it from the command line); checking, ranking and Play on that page are covered by host tests only.

## Kingdome (kingdome.li), verified

The embed page loads `v7-decoder` scripts (a "stego loader" for hls.js) but its segments are plain PNG images (on a TikTok image CDN) with MPEG-TS after the IDAT chunks: the existing `own_segment._strip_png` recovers them (10,688 packets, 100 % sync bytes at 188-byte spacing, about 2 MB per 4 s, about 3.8 Mbps). The playlist address `https://<media host>/<channel>?x=.m3u8` answers with no header or cookie (the media host is read from the embed script, `dovomin.cyou` today). Ported as key j, routed through own_proxy (the embed address is the playlist itself, which `walk` accepts). The decoder script itself was not read; only its effect was measured.

## Owner leads checked (2026-12-05, sandbox network)

- **TheDaddy (thedaddy.li):** confirmed the chain `/stream/stream-46.php` -> `dembed.st/premiumtv/daddy.php?id=46` -> `const SRC = "https://edge.wedd48c.top/premium46/index.m3u8"` (readable in the page). The playlist answers **403** (`forbidden`) also with the player's own `Referer`/`Origin` (`https://dembed.st`) and a phone UA; recorded and left alone. The player is a 650 KB minified, string-obfuscated bundle with a bot check (a `headless` user-agent test and other fingerprint probes), a P2P engine and its own `fetch` calls, so whatever it adds to be let in (cookie, token, key request) is not readable here and a plain script cannot reproduce it. Stopped, as instructed. What the owner could send: the request headers of the `index.m3u8` call from a browser network tab.
- **RockyLive:** `/embed/waiting.php?id=N` -> `rockyembed.st/source/fetch.php?full=N` -> script-made iframe `taifood-blog.asia/embed/<name>`. A `/embed/<name>` path on that host is exactly the case the vendored resolver sends to the taifood mint (protobuf POST with a network API key, encrypted answer), so it is the same mint; the page itself holds no playlist. Stays on the "needs the owner's network-tab address" list.
- **SportsBite (sportsbite.org):** `/_ds/all-streams.m3u8` is only a link inside an inert `<template>` on the front page; it answered 403 once and 404 on a second try with the page's own headers, so it is not a usable playlist. The real catalogue is plain JSON, `/api/forestgump/matches` (days -> events with `slug` such as `ppv-33350`, `live`, `category`, `popular`), same-origin with `Accept: application/json` (`/api/board/streams` is a compressed binary). The site is a React app (393 KB bundle) whose stream path goes through `/spb/manifest/...`, several helper hosts and a login/"premium coins" API; no game -> embed -> playlist chain was traced to a playlist. Not ported.

## Fourth batch: owner leads from the ChatGPT run, verified one by one (2026-12-05, desktop Kodi rig and sandbox network)

Each line says what was reproduced here and what was not. Nothing below is proven on the phone.

| Lead | Result | Detail |
|---|---|---|
| streamfree.top | **ported (key k, `StreamFree`)** | Confirmed and simpler than first recorded: the signed-address parameters are **not computed**; they sit in the embed page as plain JSON (`const _0x = {"<variant>": {_t,_ta,_e,_s,_sa}}`), and `/get-stream-key/<key>` answers `{"server_name":"externalcdn"}`. The page's own script builds `/live-externalcdn/<variant>/index.m3u8?_t=..&_ta=..&_e=..&_s=..&_sa=..`; the extractor does the same (server `origin` -> `/live/`, other names -> `/live-cdn/`, `is_external` -> the given address). `_e` was about 8 h ahead and the extractor refuses parameters within 60 s of expiry; the proxy re-reads the playlist from the same signed address. The listing is plain JSON (`/api/v1/streams`: name, league, `match_timestamp`, `iframe`). Segments are WebP-wrapped MPEG-TS on an image CDN: `own_segment._strip_png` (its WebP path) recovered them (100 % sync bytes), about 5-7 MB per 3.84 s segment, so a stream of this site is **about 10-15 Mbps** and only suits a good link. Rig play through `own_proxy` of a live Bundesliga game: clock 104.2 s of 120 s, first picture 8.5 s, 1 freeze (6 s), Kodi "stalled" 0. A screenshot during play showed a 1. FC Union Berlin player in the club's kit (the game was Hamburg SV vs Union Berlin); the score was not on screen, so only the team is confirmed, not the exact match minute. Embeds for matches that had not started answered 404 (not offered). After about 40 embed requests in a row the site answered 403 for one checker run; left alone. |
| mybuffstreams.plus/home7 | **not ported: no live chain to trace** | The listing is plain HTML (63 matches, `<time datetime=...>` in UTC, event links `/<league>/<slug>/<id>`), but an event page only offers stream buttons (`streamId`) shortly before kick-off; every match was still at least 1.5 h away, so no embed id existed to trace. `gooz.aapmains.net/new-stream-embed/` with no or another site's id answers an empty body, and `chatgpt.hereisman.net/playlist/<id>/load-playlist-multi` answers 404 for ids that are not real. The ChatGPT chain (base64 source in the embed JS -> `load-playlist-multi` master that needs Referer/Origin `https://gooz.aapmains.net/`) is therefore **unverified here**; to re-check when a game with stream buttons is on. It is the same `new-stream-embed` family as kingdome.li, but Kingdome's embed answers with a script that names a `dovomin.cyou` playlist, a different mechanism. |
| reedstreams.pk | not ported | `/api/matches` (110 matches), `/api/matches/live` (14) and `/api/matches/live/popular` list 264 sources in total: **every one** is a `taifood-blog.asia/embed/<league>/<date>/<match>` embed. No other host. |
| onhockey.tv | not ported (protected) | `schedule_table.php` lists 197 links; the playable ones go through `np_stream400.php?channel=//<host>/...` for matchora.st, tvp33.xyz, vertex.st, nexa.st, kora.st, thedaddy.li, embedsports.me and sportplus.watch. The matchora.st embed states in its own script that every `/api/play` call needs a "page pass" stamped into the served page (and optionally a Turnstile check) and that it exists so that "a program that never loads our pages gets no stream"; its segments are also wrapped in a Canvas image loader. That is an access control aimed at exactly this kind of client, so it was **not worked around**. |
| cdnsport.ru | not ported | `/data.json` (300 KB: matches, channels, leagues) names two hosts only: image links (`purecatamphetamine.github.io`) and `nizar.nexa.st/ch.php?id=` for every channel. No non-nexa provider. |
| soccerbox.st / sportsframe.me | not ported (protected) | `sportsframe.me/football/<slug>-stream-1` with Referer `https://soccerbox.st/` returns a page (9.7 KB) whose eval-wrapped script refuses to run unless it is embedded in a page of another site (checks for the top window, the referrer and sandbox attributes, and prints "Direct access blocked, place iframe embed code on your website"). Left alone. |
| livetv.sx | **ported (key l, `LiveTV`)** | The English front page marks games on now with `a.live` links (`/enx/eventinfo/<id>_<slug>/`, "Home &ndash; Away", a live score; no usable league or time, so matching is by the two teams for games ESPN says are live). An event page lists links `webplayer2.php?t=<type>&c=<channel>&eid=..&lid=..`; for type `tvope` that page iframes `emb.tvp33.xyz/p2p/?id=<channel>`, whose page states `window.__p2pPlayer = {"stream":"//<cdn>/hls/stream<name>/index.m3u8?cst=<token>"}` in the open. Playlist plain HLS, segments **plain MPEG-TS** (about 3.9 MB per 8.4 s, 1.2-1.3 s to fetch), no proxy needed. Rig play direct with the app's headers: clock 105.2 s of 120 s, first picture 5.7 s, 1 freeze (4 s), Kodi "stalled" 0. Other link types (`ifr`, `alieztv`) were not read. The `cst` token's lifetime was not measured (not re-minted by the app; a long watch is unproven). Caveat: the site's team names are short ("Hamburg", "Union Berlin"), and the matcher needs the same names as ESPN, so games such as Hamburg SV vs 1. FC Union Berlin do not match by name today. |
| thedaddy.li, sportsbite.org, RockyLive | see the section "Owner leads checked" above | 403 playlist behind an obfuscated, bot-checking player; catalogue only; taifood mint. |
| ntv.cx, fctv33go.quest, strmcrnr.st, crackstreams | not traced | Lowest priority and the taifood group's gate (below) made the first (ntv.cx, which ends at taifood) moot. |

### The taifood mint (Option B): stopped at the key, as instructed

The owner approved building our own implementation of the taifood issuer protocol (readable reference: `migration/own-extractors/ownextractors/util/taifood_mint.py`, MIT), on the condition that its API key is **read from the live embed page** at run time and never copied from the vendored file, and that if the live page no longer carries a key in any form the work stops. Result on 2026-12-05:

- The live embed page `taifood-blog.asia/embed/laliga/2026-12-05/rac-dep` (269 KB) holds ad scripts and, at the end, a loader that adds `/js/bundle-jw.js` (590 KB; a JW Player build with a P2P engine) or `/js/bundle.js` (Clappr). Neither the page nor either bundle contains, in plain text or after resolving `\xNN` / `\uNNNN` escapes: `indians`, `/fetch`, `octet-stream`, `access-control-expose-headers`, `indianservers`, `taifood`, a 64-hex string, or any ChaCha/Poly1305 code.
- The last 230 bytes of `bundle-jw.js` are `Function("YHQxCg5", "<LZString-compressed, obfuscated program>")`: the site's own player logic (which is where the request to the issuer and its key would be) is shipped compressed and obfuscated and is only unpacked and run by the browser. Reading the key means decompressing and deobfuscating that program, which is deciphering a protected payload, not reading what the page states; that is outside the rule the owner set. **Stopped here.** No mint module (`own_taifood.py`), RFC 8439 code or taifood extractors were written, because they could not be proven or used without the key.
- Consequence: stream-east.org (via soccerbox), streameast.vg, soccerbox.st, soccer100.st, RockyLive/EmbedHD, the taifood part of ReedStreams (all 264 of its sources) and ntv.cx stay unported.
- What would unblock it: the owner's browser network tab for one taifood stream (the request to `taifood-blog.asia/fetch`: does the `indians` header come from a page or script that is readable, and what is the current value's origin), or a statement that decompressing the player script is acceptable.

### Mirror directories seen (candidate status pages for `own_domains`)

reedstreams.link, ntvx.link, strmfree.link, foxlink.buzz (Foxje mirrors), taplink.cc/fctvlink, soccer100 via the ftrend.st mirror directory, roxiestreams.cc (already a status page). They are recorded here; the resolver does not read them yet.

### Fixes found while doing this

- `real_fetch` now percent-encodes non-ASCII letters in a path (a listing named a game "Monchengladbach" with an umlaut; the request failed with an ASCII codec error before it was sent).
- The checker no longer stops the whole table on a read timeout (it records the site as not served) and allows 12 MB segments (StreamFree's are 5-7 MB).

## Golf and F1 (2026-12-05, host tests plus a read-only run on the sandbox network)
- Before: `own_sources.pick` needed two teams ("A vs B") in a site's title, so a golf tournament or a race weekend (ESPN lists them as one name) never matched any site.
- Now: `event_matches` matches a one-name event by sport, a distinctive word of the name (a venue or tournament), start within 3 days (or on now for a live game), and the session
  (practice, qualifying, sprint, race) when both name one. A live tournament counts as live for up to 6 days (ESPN's 8 hour limit is for team games). Tests: `scripts/test_own_events.py`.
- Evidence: the sites list golf and F1 now (OnDemand, Kingdome, StreamEastCool, StreamsEast, FawaNews). With a live-shaped copy of the Abu Dhabi Grand Prix, the real pipeline matched
  an F1 event on several sites and returned one source in 3 s (the race is not on, so most had no stream). ESPN's live golf (Hero World Challenge) is listed by no site we ask.
- Unproven: any golf or F1 stream playing, on the rig during a session or on the phone.

## CdnLive and CrackStreams (2026-12-05, owner's link list; desktop sandbox network)
- **CdnLive** (`cdnlivetv.tv`, key m): its documented free-plan API lists events with channels and UTC starts (golf, motorsport, UFC, football, NFL, basketball). A channel's player page spells the playlist
  address as base64 pieces joined by its own script. Resolved live: 3 playlists for the Abu Dhabi Grand Prix, real MPEG-TS bytes from a segment. Nothing was on air to judge quality.
- **CrackStreams** (`crackstreams.st`, the methstreams/foxtrend family, key n): sport page -> event page -> feed page -> relay page -> the taifood issuer's player. `own_taifood.py` asks the issuer
  for a fresh playlist (protobuf + shifted ASCII + ChaCha20-Poly1305, pure Python, RFC 8439 test vector passes). Source = `taifood:<ref>`, so `own_proxy` mints again on every refresh.
- **Live run, real ESPN game** (EPL Coventry City at Manchester United, 33' on ESPN's own clock): `find()` returned 2 sources from this site (1080p and 540p), the local proxy served the
  playlist, 3 segments of about 4 MB each were valid MPEG-TS (sync bytes at 0, 188 and 376), 11.9 MB in 1.4 s. The segments arrive wrapped as WebP; `own_segment._strip_png` removes it.
- Matching: a game the site lists as live is matched by its two teams alone (the site's start time was 95 minutes off ESPN's); listings that are not live need start time and league as before.
- Unproven: playing it in Kodi (rig or phone), how long a minted address lives, and whether the issuer's request key rotates (it is in `own_taifood.INDIANS_KEY`).
- Family not yet ported (same issuer or the same page layout): methstreams.gdn / ftrend.st / foxje.st pages directly, rockylive.st, embedsports/sportsframe.me, reedstreams.pk.

## RockyLive, SportsBite, ReedStreams (2026-12-05, owner's link list; desktop sandbox network, real ESPN live games)
| Site | Key | How | Live games it found sources for (this run) |
|---|---|---|---|
| RockyLive (`rockylive.st`) | o | JSON list, event id minted by the taifood issuer | EPL, La Liga |
| SportsBite (`sportsbite.org`) | p | JSON list, embed page `atob` -> playlist path | NCAAF, EPL, Ligue 1 |
| ReedStreams (`reedstreams.pk`) | q | API list whose sources name the issuer's reference | NCAAF, NCAAB x2, EPL, Ligue 1 |
Left for later (looked at, not ported): matchora.st (a JavaScript player with a session handshake and token decoding), roxiestreams.info (clappr player script plus a remote domain list),
isportsurge.ws, soccer100.st / soccerbox.st (match pages hand off to the methstreams family), stream-east.org, strmcrnr.st (a single-page app), onhockey.tv (behind a challenge page),
givemenbastreams / givemenflstreams (parked domains), ninguno.cc (HTTP 406). None of the three above has been played in Kodi yet: only listing, resolving and a playlist fetch.

## Rig playback test, CrackStreams (2026-12-05, desktop Kodi 21.3 rig, sandbox network)

Evidence class: desktop Kodi rig. Not a phone result. The source was resolved by `own_sources` (CrackStreams, "Manchester United vs Coventry City"), served through the local proxy and opened in the rig's Kodi with `Player.Open`. Kodi's play clock was sampled every 5 s for about 125 s, twice.

- Both runs: playing speed stayed 1 in every sample (25 samples each); the clock advanced in step with wall time (step drift within 1 s); no stall or rebuffer seen; first picture within the first 5 s sample.
- The screenshot (kept out of Git) showed a real picture, a broadcaster promo clip on the feed at that moment, not the match itself, so this proves the pipeline plays video through Kodi, not that the match picture was right.
- At the end of a run the proxy logs a harmless `ConnectionResetError` because Kodi closes the connection when playback is stopped.
- Not covered: a side-by-side run against the Crew or the Loop, other sites, golf or F1, and anything on the phone.

## Number comparison: our scrapers, The Crew, The Loop (2026-12-05)

Not a same-run side by side: ours was measured on the sandbox network against the ESPN live list at the time; The Crew and The Loop numbers come from the owner's phone logs (build 1037, iPhone 16, logs 00858c55 and dad8d2b8, and 2cffb5ce). Different games, times and networks, so read it as scale, not a score. A same-run comparison needs the test build on the phone.

| | Ours (15 scrapers) | The Crew | The Loop |
|---|---|---|---|
| Live games with at least one source | 9 of 10 (NCAAF, NCAAB, NHL, UFC; golf Hero World 1 stream; Toledo v Buffalo none) | 3 NCAAB games, 5 streams (one league's folders) | 1 game searched: 3 streams matched |
| Sources per game | 4 to 8 (NHL and UFC 8, NCAAB 4, NCAAF 8) | about 1 to 2 per game | 3 for the one game |
| Time | 2 to 12 s per game, all 15 sites in parallel | 21.6 s for one league (20 s of folder reading) | about 3 minutes (11:03:05 to 11:06:08), whole app frozen |
| Checked without playing | yes (direct addresses) | no, opens in Kodi's player | no |
| Held the app up | no (own threads, failures are log lines) | folder walk kept the interpreter busy 20 s | yes, froze all Python for 2 min 20 s |
| Earlier log (2cffb5ce) | | | 0 of 6 providers found |

Playing: in the desktop rig 6 of the first 14 sites played in Kodi on the first pass and 4 more resolved but did not start (direct HTTPS opens failing in the rig, being investigated); see the rig sections above. Counts say how many, not how good: a source that is found but does not play counts as one.

## Open failures re-checked (2026-12-05, desktop rig, sandbox network)

The earlier "Kodi's own request fails" for TopSurge was a harness fault, not a site fault: the sampler polled a player id that was not the video player, so a stream that was playing read as "0 playing". The Kodi log for the TopSurge run shows ffmpeg opening the signed playlist and reading segments for about 45 s. The playlist answers repeatedly (6 of 6 repeat fetches 200) once the pipe headers (User-Agent, Referer, Origin) are sent; a request without them gets 403, which is what the first hand-made test saw. StreamEastCool played again. Still not resolved: OnDemand (segment 403 on the host check), CdnLive, StreamsEast and StreamEastGa (no stream found for the live games tried), RockyLive and SportsBite (not ported). Phone behaviour of all of these is unproven.

## GolyGoals feed (gostreameast.one / golygoals.com), added 2026-12-05

Owner sent the site ("stream east works"). `gostreameast.one` lists games from an encrypted feed (`cdn.strm-api.org/api/v1/gsc/matches`: `k1` + reversed, letter-swapped base64 of a 12 byte nonce and AES-256-GCM data). `own_strm.py` reads it in pure Python (the phone has no crypto package): 83 games decoded in 0.55 s, AES-GCM checked against NIST test case 15 and against the `cryptography` package, a changed byte fails the tag. The key and letter table were read from the site's script (run once in an isolated Node process with no file access and a fetch limited to the feed host); they can change when the site changes them, and decoding then raises ValueError, so the extractor gives no sources and nothing else breaks. Extractor `GolyGoals` (key h) lists live games, then walks each embed: StreamEast's (`gooz.aapmains.net`, a plain base64 playlist address, 29 of 29 live games had one) resolve; StreamCenter's (`streamec.st` -> `embedcenter.st`, a 636 KB obfuscated script) do not, and are skipped. Sandbox, 8 live games tried: 7 gave verified playlists (1-5 each, 1.7-12 s per game); the Wake Forest at Miami game has only StreamCenter embeds, so it gave none. Not played in the rig, not tried on the phone. Tests: `scripts/test_own_strm.py` (7).

## Own movie pipeline, Phase 1 (2026-12-05, branch claude/own-tv-movies; host tests only, not on a phone)

`own_pipeline.py` finds movie torrents with `independent_sites.search_all` (the same 12 site adapters the backup uses, in parallel with a total budget), marks each row cached / unchecked / uncached / unknown (TorBox `checkcached` in one batch; AllDebrid has no availability call in this app's client, so its rows stay `unchecked`), ranks (cached, resolution, size in GB capped at 40, audio/HDR, seeders) and resolves the best three through `integrated_stream` (AllDebrid, then TorBox). One log line per site ("Kodi iOS own: find site=<name> found=N | outcome=<typed>"), one for the check, rank and each attempt; no link, token, hash or release name. Reached by `plugin://service.kodi.ios.bootstrap/?action=play&type=movie&...` from the TMDb Helper player file `ios.own.json` (priority 100: opt-in, the other players are untouched). No site names in any text the person sees. Test: `scripts/test_own_pipeline.py`.

## Hosted file sources: 4KHDHub (2026-12-24, desktop PC network, read-only; host tests; not a phone)

`hosted_sources.py` reads one free file site and plays a file straight from a file host (DEC-HOST-001). It is automatic: it runs when no streaming service is signed in, before the P2P offer, and there is no setting (the P2P switch comes with the P2P update). Testing only: `KODIIOS_HOSTED=0` or a `hosted_sources.off` file turns it off. Chain: search page, title page (download rows), gate page (its target hidden in script calls), HubCloud page, button page, one file button, then a 1-byte Range request that must answer 206 with a total size and a non-page type.

- **Live run of the real module, 10 titles (5 films, 5 first episodes), up to 6 rows and 3 buttons per row:** 10 of 10 verified, 1.8 to 10.2 s each, 8 on `workers.dev` hosts and 2 on `cloudflarestorage.com`. No challenge page on any step.
- **What fails per row (probe, 20 rows):** Pixeldrain files gone ("not found", 11 of 11), a "TBOX Server" button that is another web page (7), a plain 403 from a `workers.dev` link (4, cause not investigated). Pixeldrain is tried last; a dead row falls to the next row.
- **The site moves its gate address** (`greenmotors.club` at the time, not the address named in Sootio's code): the gate is read from each title page, never written in the code. Only the title pages' own address is a constant (`BASES`).
- **Not proven:** real playback and seeking, link lifetime, IP binding, other networks, obscure titles. A 1-byte answer shows the server accepts a range, nothing more.
- **Other sites** seen in Sootio (hdhub4u, moviesdrive and others) are not read yet; each needs its own live check and rights note first.
