# Windows hosted-source repair review

Private branch: `chat/provider-check`, based on `bc91fe8`. Catalogue/Chrome/Drive
work remains prepared on the same branch; it has not been pushed or packaged.
UIndex live acceptance is deferred because the owner confirmed the site is down.
The owner's screenshot of five plays is supplied evidence. Those specific play
traces are absent from the installed Windows logs inspected in this session.

## Findings

| Provider | Cause and certainty | Fix and present status |
| --- | --- | --- |
| Sootio | **PROVEN:** production code used `sooti.info`; that address resets the connection here (Windows error 10054). The developer announced `sooti.click`; its manifest is version 1.9.1 with the expected addon identity. Repair previously cleared a result and rechecked the same fixed URL, with no address refresh. | Default updated to `sooti.click`. Repair validates at most two reviewed service manifests, saves only the canonical hostname in shared provider-address memory, and normal scans/checks use it. A Python 3.8 Windows-host scan verified one real file in 3.31 seconds, without accounts or keys. Kodi playback remains untested. **Keep.** |
| 111477 | **PROVEN:** the configured endpoint returned two Dune candidates. The first tested file host answered 429; the exact quota cause was not captured. The old serial order placed this endpoint after native sites, Archive and Sootio. The screenshot's roughly four remaining seconds is consistent with that code, but those five exact plays were not reproduced. | Windows now asks 111477 first within the addon fallback. Earlier playback stages are bounded, leaving substantially more time. Existing two-candidate sequential policy, feature filtering, VPN/account gates and refusal/cooldown behavior remain. No repeated live file request after the 429. New code does not fix a remote quota. **Keep.** |
| 4KHDHub | **PROVEN:** search/title/gate/button pages parsed; the first tested file returned 206 for `bytes=0-0`, then 403 for Kodi's `bytes=0-`. Other tested rows also had file-host refusals. A requested twenty-second probe took 25.92 seconds with the old unbounded inner calls. This does not prove every file on the site is broken, or identify whether VPN/geography/quota caused each refusal. | Both range checks remain mandatory. Native Windows playback phase is bounded, late replies are ignored, and failing rows yield time to other sources. The new Python 3.8 live probe ended at exactly its eight-second cap. File-host 429/Retry-After prevents another same-host object request in the current interpreter. Provider evidence distinguishes file-host refusal from the site answering. **Keep as fallback; remote refusals remain.** |

Sootio sources:
[developer move announcement](https://www.reddit.com/r/StremioAddons/comments/1qb31g5/sootio_is_moving_to_a_new_domain_and_release_182/),
[upstream repository](https://github.com/sooti/sootio-stremio-addon).
Only the reviewed `sooti.click` and legacy `sooti.info` origins can be adopted.
An unreviewed redirect is reported for address review, never automatically trusted.
Manifest proof establishes the service identity, not working playback.

## Windows scheduling and bounds

The existing thirty-second play budget remains. When an enabled, eligible addon
fallback exists, native 4KHDHub gets at most eight seconds, then direct Archive
gets at most four. 111477 precedes Sootio; up to six seconds are reserved for
Sootio when its switch/P2P state and cooldown allow it. With both service switches
off, the native path retains its full budget. Native success still avoids addon
requests. The existing mobile fallback order is retained; mobile is not validated.

Each HTTP operation gets the remaining source deadline and its normal step cap.
A bounded waiter protects against socket/DNS calls outliving their timeout.
At most eight physical calls can remain in flight; expired/cancelled calls cannot
start a later pipeline step or promote their late replies. An in-flight socket
can finish after cancellation, but its result is discarded. Error responses to
file-range probes read only one byte, and other error pages are capped at 8 KiB.

Stop reaches checks, source resolution and file probes. Repair preserves existing
saved fields and old results on Stop. Existing server waits survive Repair; a
manifest refusal records a cooldown instead of immediately retrying the check.
No cookies, browser helper, accounts, external debrid keys or CAPTCHA handling
are introduced by the hosted repairs. The separately prepared Chrome catalogue
connector remains optional and is not used to fetch hosted media.

## Evidence and remaining work

The original 218 hosted tests passed before changes. New regressions failed on
the old fixed endpoint, missing address refresh, missing deadline clamp and late
response admission. Current focused suites cover repaired-origin memory, manifest
identity, unreviewed redirects, Stop, preserved records, cooldowns, bounded sockets,
Windows priority and native budget preservation. Existing fictional endpoint
fixtures were updated for the new canonical domain and explicit Windows order;
the earlier phone-order tests remain alongside the new Windows-order cases.

The broader combined suite includes the prepared catalogue/Chrome/Drive work.
The earlier checkpoint passed 661 tests on Python 3.8.10; the all-HTTP checkpoint
passed 694. The final runner also includes the additional gate, IMDb, persistence
and repair-history suites, in separate interpreters to prevent fixture pollution.
The separate private-release safety suite passes five tests. The changed-file
source check was clean at the earlier 67-file checkpoint; final findings and
changed-file coverage are recorded in the delivery's final scan report.
Evidence JSON/text and before/after results are delivered outside Git. Saved
answers contain timings/status/hosts, never signed playback links, account state
or raw error bodies. Public-domain film bytes were only probed in tiny ranges;
no complete media was downloaded or played.

Not established: actual Kodi picture/seek/subtitles, a newly packaged Windows
runtime, every title/file host, the owner's exact five plays, native mobile/iOS,
UIndex live handoff or real Google Drive sync. Host file validation is not playback.

The changed-file source scan is clean. The full repository still has 64 findings
in unchanged files. One earlier false positive was removed by constructing a fake
credential-URL test fixture without embedding a credential-shaped URL in source;
the runtime rejection test is unchanged. No scanner rules were disabled. The
Owner explicitly approved proceeding with the private test build while recording
these 64 unchanged findings. No scanner findings are suppressed. This scoped
exception permits the private branch commit/build, not a merge, public release or IPA.

## All thirteen HTTP sources: final Windows host review

Each source was requested in isolation, with all twelve other HTTP flags false.
No account, key or shared token was supplied. At most one file candidate was
tested per source. These observations prove only the sampled response here,
not the state of every title or the ability to play in Kodi.

| Source | Cause / evidence | Certainty | Integration and disposition |
| --- | --- | --- | --- |
| 4KHDHub | Six candidates; first sampled resolve timed out. Earlier native reader reached a file returning bounded-range 206 then open-range 403. | PROVEN responses; underlying refusal cause GUESS | Keep native and Sootio fallback; bounded waits, both range checks, failover. |
| HDHub4u | HTTP 200 with no streams for the sample. Coverage versus upstream extraction is unknown. | PROVEN empty answer; cause GUESS | Keep, individual switch/check; no-results does not prove changed site. |
| MoviesDrive | HTTP 200, no streams for the sample. | PROVEN empty answer; cause GUESS | Keep via Sootio. |
| MalluMv | HTTP 200, no streams for the sample. | PROVEN empty answer; cause GUESS | Keep via Sootio. |
| CineDoze | HTTP 200, no streams for the sample. | PROVEN empty answer; cause GUESS | Keep via Sootio. |
| VixSrc | One parsed candidate; sampled file refused with 403. | PROVEN refusal; cause GUESS | Keep via Sootio, move on after refusal. |
| AnimeFlix | HTTP 200, no Naruto S1E1 streams. | PROVEN empty answer; cause GUESS | Keep via Sootio; no broad availability claim. |
| 111477 | Fifteen candidates via Sootio. Documented same-service relay redirected correctly but did not answer within its twenty-second file allowance; final single-candidate check ended at 21.8 seconds. Native operator earlier returned candidates then a file-host 429. | PROVEN measured responses; remote cause GUESS | Keep both routes; operator first on Windows, documented relay permitted only after real range checks. No verified file yet. |
| Pixeldrain | One candidate verified with both file-range checks. | PROVEN protocol success | Keep via Sootio; real playback/seek untested. |
| MkvBase | HTTP 200, no streams for the sample. | PROVEN empty answer; cause GUESS | Keep via Sootio. |
| MkvDrama | HTTP 200, no Squid Game S1E1 streams. | PROVEN empty answer; cause GUESS | Keep via Sootio. |
| Vadapav | Metadata request timed out. Upstream relay source says the origin is dead and disabled by default; that global claim was not independently established. | PROVEN local timeout; broader cause GUESS | Registered via Sootio as requested; currently unverified/unavailable here. |
| Internet Archive | Twenty candidates; latest first candidate timed out. An earlier Windows Python 3.8 app-module scan verified another file in 3.31 seconds. | PROVEN differing sampled outcomes | Keep native and Sootio routes. |

The service control plus thirteen sources produce fourteen Hosted rows. Existing
4KHDHub, 111477 and Archive records are reused, so only ten new rows are added:
the overall Providers count moves from 53 to 63. Existing detail/check/repair
screens are reused. Source switches affect the real Sootio request configuration;
the master Sootio switch suppresses its child routes without erasing saved choices.

Sootio previously omitted most HTTP flags; upstream defaults enabled many of
them. The earlier Archive-only interpretation was incorrect. All thirteen flags
are now explicit. Up to 520 metadata rows are parsed, with at most 26 candidates
selected fairly across upstreams. Provenance is retained and duplicate final URLs
are combined. No claim is made that every registered source currently works.

Only reviewed Sootio origins and documented `/111477-relay/` and
`/vadapav-relay/` paths may supply same-origin media. A relay still needs valid
media/ranges, public HTTPS, Stop and the overall play deadline. Cookie/account
headers are rejected. A file-host limit rests its source and host; unrelated
sources can continue. A service-origin 429 rests the whole service.

Final review found concurrent source cooldown saves could share one temporary
file and overwrite unrelated records. All production hosted-record updates now
use a short cross-process transaction and unique atomic temporary file, preserving
saved switches and unknown fields. A concurrent thirteen-source regression covers
this. No network operation runs while that record lock is held.

Further regression findings were stale test expectations for the old domain,
Archive-only configuration, Sootio-first Windows order, and a LimeTorrents fixture
that accidentally inherited the newly working production origin. Fixtures now
explicitly model the intended endpoint/historical origin. Stop and persisted-wait
tests remain active; no included-provider checks were removed.

Additional source review:
[111477 relay](https://github.com/sooti/sootio-stremio-addon/blob/main/lib/http-streams/providers/111477/relay.js),
[Vadapav relay](https://github.com/sooti/sootio-stremio-addon/blob/main/lib/http-streams/providers/vadapav/relay.js).
No upstream implementation was copied into the app.
