# AirPlay and sports: iPhone against Windows (2026-12-19)

Compared: `main` at 8a7e452 and branch `claude/airplay-sports-1219` against `feature/windows-feel` at f591553f.
Evidence: the owner's build 1366 phone log of 2026-12-19, 18:03 to 18:09 (the 13:01 to 13:20 log holds no AirPlay send).
Nothing here was run on a phone. "From code" means read, not measured. Private values from the log are left out.
This note is written to be copied into the vault notes (`Compare · AirPlay`, `Compare · Sports`, `iOS · AirPlay`,
`Windows · AirPlay`, `AIRPLAY investigation`, `Windows vs iPhone merge plan`).

## 1. What the log shows (verified from the log)

1. Send 1 (18:04:09). The card sat on step 1 for about 25 s. Two costs are in the log: indexed inspection of the Drive
   source took 9.6 s, then segment 18 (the resume point, 109.3 s) took 6.9 s to build. The TV (an Apple TV, tvOS 26)
   asked at 18:04:34.9 and external playback began at 18:04:35.4. The phone's player then sat at 108.0 s with rate 0.0
   for about 25 s, with only 2 video and 2 audio segments served, and the TV closed the two segment requests with
   "Receiver write failed (32)". Position never advanced (a `position_slip` event shows 0.0 s advanced). The player closed
   at 108.0 s at 18:05:00. This is a TV that fetched the first segment and never played it, not a slow source.
2. Sends 2 to 4. The source was already warm (open 1 ms, inspection 13 ms, segment 18 in 14 ms). Only the phone's own
   player asked for the stream; no TV asked. Apple's player failed with CoreMediaErrorDomain -19601 after 1.5 s (send 2)
   and 5 to 6 s (send 3). The phone's own request for the video playlist was closed by the phone ("write failed (32)").
3. After the failure the timeline kept printing `stage waiting_tv; card Step 2 of 3; native canceled; TV at 108.0 s,
   error -19601` every second. The stage fact and the card text were stale: nothing replaced them.
4. Send 4: "airplay recover: the TV route ended at 0.0 s while playing; starting the stream on the TV again (try 1 of 2)".
   The TV positions in the log at that time were 108.0 s and 114.0 s, so "0.0 s" is not what the player said.

## 2. Fixes made (host tests only, from code)

| Commit | Change | Why | Proven on the phone |
| --- | --- | --- | --- |
| a50548d | `airplay_recover.Recover.observe`: the first look at a cast is not movement | A cast that never moved could count as "healthy" and then be reconnected as a drop | No. The new test also passes on the old code, so this is defensive. It does not explain the "0.0 s" line |
| d54fddc | `cast.airplay_outcome`: a player failure (state -1) wins over a native `canceled` | Native cancels its own stream while closing after a failure. The old order returned `aborted`, so the card closed with no message. Matches item 3 and "problem left to Kodi's card" | No. It matches the log's order of events but the log does not show which branch ran |

Not changed: `build-airplay.sh` and the C remuxer. They cannot be built or run here, so an edit would be untested.

## 3. Open questions the log cannot answer

1. Why the TV never asked on sends 2 to 4, and why Apple's player gives -19601. -19601 appears nowhere in this repository
   and nowhere on the Windows branch (Windows does not use Apple's player). From code it is a CoreMedia error that follows
   the phone's own player failing to open the playlist; the playlist request was closed from the phone's side. One thing
   differs from send 1: the phone's player asked first and the route did not become external. Whether the previous send's
   AirPlay route was still closing is a guess, not shown.
2. Why send 1's TV took the first segment and then did not play. The master says `VIDEO-RANGE=PQ`, HEVC 10-bit, `hvc1.2.4`.
   The log line says third-party receivers get H.264 and others get the HEVC copy; this TV identified as Apple TV, so it
   got the HEVC copy. Whether that copy was the problem needs one more log with the stream's init and segment bytes checked.
3. The recover line's "0.0 s". The code that prints it was not traced to the player's real position.

Next evidence needed from the owner: one fresh send after a full app restart (to test whether the leftover route from the
first send matters), and the same film sent to the same TV from Windows for a like-for-like result.

## 4. AirPlay: iPhone against Windows

| Area | iPhone (main) | Windows (f591553f) |
| --- | --- | --- |
| Sender | Apple's `AVPlayer` with external playback; the TV chosen in Apple's picker | pyatv in a separate Python 3.11 helper (`airplay_helper.py`, `airplay_client.py`); "play URL" |
| Start decision | `item.status == failed` for 3 ticks of 0.5 s sets native state -1 ("could not open the stream") | `airplay_tvos26.start_decision`: failed on a command error or a stopped state, playing on loading or playing, fallback after 15 s |
| Stream | Native `kr_remux` HLS fMP4, 6 s segments, built on request; cost does not depend on film length | `airplay_convert.py` remuxes the whole stream to one MP4 (prewarm starts 12 s in); `airplay_stream.py` HLS-while-watching is off unless `cast_live_remux.on` |
| Source reads | `drive_stream` / `remote_media` blocks | `airplay_fetch.py`: 8 connections of 8 MB; `airplay_relay.py` for the Drive proxy |
| H.264 copy | `kr_remux_third_party_receiver` decides per User-Agent; third-party TVs get `h264_videotoolbox` | Copies the picture with the `hvc1` tag; encodes only a picture the TV cannot decode |
| Priming | Builds segment N before the TV's first request | Background remux and prewarm |
| Retry and recover | `airplay_recover.py`: stall once (25 s), reconnect up to 2 (45 s gap) | None beyond the failure result and the 15 s fallback |
| -19601, write failed (32) | Not handled specially. Write failed (32) is the receiver closing a request | Not present |

What fits across: the Windows start decision (a clear 15 s answer instead of waiting for two failed ticks) has no
equivalent need on the phone, because Apple's player reports its own status. Windows' 8-connection reads would help send 1's
9.6 s inspection only if that time was Drive latency, which the log does not show (`source 4.0 MB/s`, 3 to 4 errors).
Nothing was ported: each needs a phone measurement first.

## 5. Sports: shared code that Windows changed (from code)

Windows changed these shared files; the rest of its sports work is in `migration/windows/` and `service.kodi.windows.bootstrap/`
(`sports_prefetch.py`, `sports_answer.py`, `sports_measure.py`, `sports_now.py`, `ui/sports*.py`).

| Behaviour | iPhone (main) | Windows | Shared? |
| --- | --- | --- | --- |
| Next search after one finishes | `AFTER_SEARCH` 3 s | 0 s, `os.name == 'nt'` | Gated, correct |
| Several searches at once | One at a time | Three loops, locked | Windows only, deliberate |
| A new live game | Searched in league order | Goes first for 600 s, retried every 45 s | Not on the phone. Candidate to share, needs a phone measurement |
| Pause while the person uses the screen | Only when Sports is closed | Also when `busy()` is true | Not on the phone. Candidate to share |
| Opening card crests | Crests already on the phone are used | Both fetched at once, result logged | Gated to Windows |
| Failed card buttons | Back | Look again, Back to the game | Gated to Windows |
| Worker counts (`own_sources`) | `WORKERS_MAX` 8 | 16 | Gated |
| Go-live logging in prefetch | None | `went live`, `search started`, `search took` lines | Not on the phone. Cheap to share |

Test files named as known failures:

- `scripts/test_sports_game.py`: 50 tests, all pass on Linux with `PYTHONUTF8=1`. The old 11 failures and 2 errors do not reproduce here.
- `scripts/test_sports_opening_card.py`: 18 tests pass in 3 s here. The hang past 180 s does not reproduce here.
  Both were seen failing on Windows only; the cause there (paths, console encoding or the Windows card gating) was not checked.

## 6. Host suite

All `scripts/test_*.py` run with `PYTHONUTF8=1` (150 s each). On Linux the baseline at 8a7e452 has 12 failing files:
`test_build193_pages`, `test_conversion_speed`, `test_debrid_token`, `test_drive_runtime`, `test_header_buttons`,
`test_library_tools`, `test_checks`, `test_repack_label`, `test_search_updates`, `test_source_offline_restore`,
`test_transfers`, `test_portrait`. The "about 68" figure is a Windows number. See section 7 for the branch result.

`check_project.py`: the same 21 `invalid-preserved` errors as main.

## 7. Branch suite result

434 test files run on `claude/airplay-sports-1219` (d54fddc). 10 fail, every one of them also fails on main: no new failure.
`test_debrid_token` and `test_portrait` failed in the main run and passed in the branch run. Neither touches AirPlay or cast;
the likely cause is load (four files at a time), not a fix. They were not re-run on main to confirm.
