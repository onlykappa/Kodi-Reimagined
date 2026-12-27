# Windows: opening a fragmented MP4 (local test, build 142, 2026-12-14)

Item G of the PC engineer brief. No Drive, no private data: a generated test video served from 127.0.0.1 with 0.3 s added to every request (Drive's first-byte cost).

## Setup
- Video: 10 minutes, 1080p, H.264 + AAC, 310 MB, a keyframe every 4 s, so 150 fragments of about 2 MB. Made with the packaged ffmpeg (`+frag_keyframe+empty_moov+default_base_moof`, the same container flags Fall uses; ffmpeg writes the `mfra` index at the end).
- A copy of the same video remuxed with `-c copy -movflags +faststart` (a progressive MP4, moov at the front).
- Windows Kodi 21.3 build 142 (official binary, no `use_mfra_for`), `Player.Open` over JSON-RPC, picture = playback time advancing.

## Result
| File | Time to picture | HTTP requests to open | Pattern |
|---|---|---|---|
| Fragmented MP4 | 32.0 s | 99 GET (+4 HEAD) | 96 forward steps of about 2.1 MB (one fragment each), serial, one request per 0.31 s |
| Progressive faststart | 2.3 s | 2 GET (+3 HEAD) | head read, then play |

## What it shows
1. The `moof` walk is real and measured: stock Kodi opens a fragmented MP4 by reading fragment after fragment, a new request each time, up to 64 % of the file (offset 199 of 310 MB) before the first picture, then jumps back to the start. 96 of the 99 requests are the walk; 96 x 0.31 s is 30 of the 32 s.
2. It is latency, not bandwidth: 0.3 s per request, bytes are local. On Drive each hop costs 0.15 to 0.7 s, which matches the Fall log (about 129 hops).
3. The log has no `fragment index` line (that line exists only in the patched iPhone Kodi), so Windows never opens by `mfra`.
4. Option B of IOS-SPEED-PATH section 6 works on this file: the same video as a faststart MP4 opens in 2.3 s with 2 requests. The cost is one full read of the film (the remux), so it fits "Download" (prepare once), not a first stream.

## Next options (advisor decides)
- B (remux on download, `windows_convert.py` and the packaged ffmpeg already exist): proven here, 14x faster open.
- D (proxy answers the walk): each step is an open-ended range request at the next fragment start, so a proxy that prefetches ahead of the walk, or answers from the `mfra` map, removes the per-step latency. Not tried here.
- C (patched Kodi with `use_mfra_for=pts`): highest payoff, needs a Windows source build.
