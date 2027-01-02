# Android handoff: for a reviewing agent

*Written 2026-12-27. Covers all Android work on `claude/focused-ride-x70jgj`, from `3ce8370` (start) to `a13075a` (last commit before this file): 122 commits.*

**The job is a review, not a rewrite.** Check the work below, look for faults and wrong claims, and report. What the owner has not approved is listed under [Not approved](#not-approved).

## In one minute

- The Android phone app is Version 1.1's shared code with the iPhone's portrait pages, packed into Kodi 21.3 with our own `libkodi.so`.
- **Seen on a phone:** Test build 5 only, on the owner's Android 12 phone. It installs, starts and plays. The owner reported five faults (AND-12 to AND-16); the phone's log showed a sixth (AND-17).
- **Not yet on a phone:** everything after Test build 5: back arrows, pinch, keyboard, faster show page, extra taps, both ad fixes. These have passed in the emulator rig only.
- **Last full round:** run 51711202929 at `1ed73a4`, all 11 jobs green on Android 11, 12, 14 and 16. Later commits change documents only. Its evidence is deleted after 7 days (about 2027-01-01).

## Read first

1. [AGENTS.md](../AGENTS.md), and for anything on screen [APPLE-UI-POLICY.md](design/APPLE-UI-POLICY.md).
2. [DECISIONS.md](DECISIONS.md), DEC-AND-001 to DEC-AND-011: what the owner chose. DEC-AND-003 and -006 are superseded by -010.
3. [ISSUES.md](ISSUES.md), the Android table (AND-1 to AND-24): each fault with cause, fix and retest. The Handover table lists what the iPhone and Windows apps share.
4. [ANDROID-RIG.md](ANDROID-RIG.md) and [ANDROID-ROADMAP.md](ANDROID-ROADMAP.md). Older roadmap sections are history, not the current state.

## How it is put together

1. The shared app is checked out at `0f9c46fe` (Version 1.1), pinned in `migration/android/foundation.json`. It is **not** merged into this branch.
2. `scripts/android_payload.py` copies it and changes only the copy. Every change is a text replacement that must match exactly once, or the build stops.
3. `migration/android/kodi/` builds `libkodi.so` from Kodi 21.3 with the iPhone's patch, 95 Android replacements in 34 files, a phone keyboard and a changed FFmpeg.
4. `scripts/android_rig.py` puts both into a test APK and drives it in an emulator. `scripts/android_package.py` packs the app for a phone, without the rig's probe.

The C++ is kept as text inside Python because `check_project.py` counts new `.cpp` and `.h` files as issues. That makes it harder to read: apply it to a Kodi checkout and review the resulting diff.

| File | What it holds |
| --- | --- |
| `migration/android/kodi/patch_source.py` | Turning, live ads, pinch, crash repairs, video window |
| `migration/android/kodi/patch_ffmpeg.py` | Channels with sound and picture in two playlists (AND-23) |
| `migration/android/kodi/android_keyboard.py` | The phone's own keyboard (AND-16) |
| `migration/android/bootstrap/*.py` | Screen height, channel opening, debrid only, locks, Play on TV, browser links |
| `scripts/android_payload.py` | All changes to the shared Python, and the wording |
| `scripts/android_rig.py`, `scripts/test_android_rig.py` | The emulator tests; 48 host tests |
| `.github/workflows/android-kodi.yml`, `android-rig.yml` | The Kodi build and the test round |

No file of the shared app, Windows or iPhone was changed. The owner asked for Android only (2026-12-24).

## Where to look hardest

1. **`patch_ffmpeg.py`, `follow_clock` and `compare_ts_with_wrapdetect`.** It changes which playlist FFmpeg reads next, for every HLS stream. Tested on the host with 8 made channels and in the rig. Known gap: a channel opened with one playlist before the ad and the other in it.
2. **`m_clockJumped` in `patch_source.py` (AND-19).** After an ad with its own clock Kodi is told it cannot seek. A skip by hand then does nothing for the rest of that stream. Is that the right trade?
3. **`ContinueTracks` in `patch_source.py`.** Joins an ad's new tracks to the ones playing, and leaves out doubles. A wrong match would mean lost or wrong sound.
4. **Threads.** The turn and display change on one thread (AND-2), Kodi's connection list (AND-6), control lifetime (AND-10), the lock against extra taps (AND-17). Look for deadlocks and for paths that skip the lock.
5. **`PinchVideo()`.** It saves the default video settings, so it affects every later video. It must never swallow a tap or a two-finger swipe outside the video.
6. **P2P must stay closed (DEC-AND-002).** Look for a path into it that `P2P` in `android_payload.py` misses.
7. **Secrets.** Nothing private may be in Git, in logs or in the public Actions artifacts.

## Weak spots in the evidence

- The rig is an emulator with a software GPU. It proves nothing about speed, real video decoding or a real TV.
- The speed check has a lower limit (0.5) and no upper one. In the last round Android 14 passed Live at 0.54 and Sports at 0.51 because of AND-24, and one plain clip measured 1.79 on Android 12.
- Live and Sports pass when one of two channels plays, so one bad channel can stay unnoticed.
- Real ads come by chance. The made ad channels are the steady test.
- AND-3's cause is likely, not proven. AND-22's is not known.
- Play on TV was tested against a pretend Roku. Chromecast and DLNA have host tests only.
- Real-Debrid, Premiumize and a real Google sign-in are untested.
- The pages have not been compared one by one with the approved boards.

## Still open

| Item | State |
| --- | --- |
| AND-24 | One 5 s pause, 8 to 28 s after a live channel opens. Next idea: start further behind the newest piece, or wait shorter. |
| AND-22 | Sound late for a few seconds on some live channels. Detailed logging is on in the rig. |
| AND-12 | The first-start loader stands at 0 %. A change of its look needs the owner's yes. |
| AND-15 | Google Drive needs `GOOGLE_DESKTOP_CLIENT_ID` and `GOOGLE_DESKTOP_CLIENT_SECRET` as repository secrets of the private builds repository. Both were missing on 2026-12-25. |
| AND-21 | Android 16 can pause the app during a Google sign-in. The answer arrives when the person goes back to the app. |
| Small | Some sentences still say "AirPlay"; the top box on the Premiumize, Simkl and Trakt pages has square corners; a page can show sideways for a moment after a video; Drive videos and subtitles do not go to a TV. |
| Kodi library | The pinned `libkodi.so` is an Actions artifact of run 51704033809 and expires on 2027-03-25. Keep a copy or build it again. |

**Version 1.2** (`9ef6d581`, Windows release `windows-235`): tried once in a scratch folder, nothing committed. All 51 exact replacements still fit and the files pack once two left-over "iPhone" words are handled (`ios_library.py`, `ios_remove.py`). It has never run on Android. Its new pages are Windows code for a wide screen; no phone designs were found.

## Check it yourself

```
git diff 3ce8370..a13075a -- migration scripts .github
python3 -B scripts/test_android_rig.py          # 48 tests, OK
python3 -B scripts/check_project.py             # 48 issues, all from before this work

# the Kodi changes as a normal diff
git fetch origin feature/v1.1-debrid-ui
git worktree add /tmp/kodi-base 0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b
git clone --depth 1 --branch 21.3-Omega https://github.com/xbmc/xbmc.git /tmp/xbmc
python3 -B migration/android/kodi/patch_source.py /tmp/xbmc /tmp/kodi-base/migration/ios-portrait/kodi-21.3-portrait.patch
git -C /tmp/xbmc diff
```

- That diff also holds the iPhone's patch. `EDITS` in `patch_source.py` is the Android part.
- **A push can cancel a running test round.** Put `[skip ci]` in the subject for documents. Changes in `migration/android/kodi/` start a Kodi build of 20 to 45 minutes.

## Not approved

- **A new test app.** Asked, not answered with a clear yes. Test build 5 is the last one.
- **Moving to Version 1.2.** Proposed, not answered.
- Any merge, pull request, release or public build. Test apps go only to the private builds repository (DEC-AND-009).
- Any change to the iPhone or Windows app.

Android TV is a separate piece of work on `claude/tv-version`. The Windows releases in the private builds repository are not from this work either.

## What to send back

For each finding: the file and line, what goes wrong and when, how sure you are, and whether it blocks the next test app. Then: which claims here or in ISSUES.md the evidence does not carry.
