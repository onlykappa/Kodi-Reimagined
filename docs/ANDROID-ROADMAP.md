# Android roadmap

*Started 2026-12-23 on branch `claude/focused-ride-x70jgj`, which is based on `claude/quirky-gates-ej8dnk`. Owner decisions: [DEC-AND-001](DECISIONS.md) (the iPhone portrait pages on Android, base Version 1.1). Rig guide: [ANDROID-RIG.md](ANDROID-RIG.md).*

**Goal:** an installable Android APK of Kodi Reimagined Version 1.1 that shows the iPhone's portrait pages. No page is redesigned for Android.

**Order of work (owner, 2026-12-23, DEC-AND-002):** debrid streaming and downloading, Live TV and Sports work first. P2P is separate, later development and shows as "in development" until then.

**Evidence so far (2026-12-27):** the emulator rig, and Test build 5 on the owner's Android 12 phone. What came after that build has passed in the rig only. Overview for a reviewer: [ANDROID-HANDOFF.md](ANDROID-HANDOFF.md). Never merge, release or publish an Android build without the owner's explicit approval (AGENTS.md).

## Where we are

### Base

| | |
| --- | --- |
| Shared source | Version 1.1, release `windows-223`, commit `0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b` (`feature/v1.1-debrid-ui`), pinned in [migration/android/foundation.json](../migration/android/foundation.json) |
| Kodi | Official Kodi 21.3 for Android: arm64-v8a, armeabi-v7a and x86 APKs, SHA-256 pinned and checked against Kodi's published hashes. Minimum SDK 21, target SDK 34. Package `org.xbmc.kodi`. |
| This branch | Sits on `main`'s code. 1.1 is **not** merged into it: the rig checks out the pinned commit separately. A trial merge of 1.1 into `main` conflicts in 10 files, including `default.py` and `own_play.py`. PR #129 (Version 1 to `main`) is still open. |

### Rig results (GitHub Actions runs 51466376635 and 51467127695, 2026-12-23)

| | Android 11, landscape | Android 11, portrait copy | Android 14, arm64, portrait copy |
| --- | --- | --- | --- |
| Official Kodi 21.3 installs and starts | Yes, 16.5 s (4.1 s the second time) | Yes, 20.2 s (8.1 s) | Yes, 16.3 s (8.1 s) |
| Kodi's window | 2204 x 1080 | **1080 x 2195, upright, full screen** | **1080 x 2204, upright, full screen** |
| Python | 3.11.7 | 3.11.7 | 3.11.7 |
| OpenSSL / SQLite / `fcntl` | 1.1.1w / 3.39.4 / yes | Same | Same |
| HTTPS from Kodi's Python | 200 | Refused once, 200 on the rerun | 200 |
| **Shared 1.1 modules that import** | **382 of 382** | **382 of 382** | **382 of 382** |
| Run a program from Kodi's own files | No (Permission denied) | No | No |
| Load a library Kodi copied itself | Not tested: Kodi was never launched in the rerun | Yes | Yes |

Notes:

- `System.Platform.Android` and `Linux` are true, and `IOS` is false. Kodi's home is `/storage/emulated/0/Android/data/org.xbmc.kodi/files/.kodi/`.
- On the portrait screen, Kodi draws a little less than the full 2340 pixels: it leaves out the top band (status bar and camera cut-out).
- Stock Estuary on the portrait copy is a 16:9 skin squeezed into an upright window, with narrow text. That is expected: the iPhone pages bring their own portrait canvas (see A1).
- Android 14 covered the first screenshots with its one-time "Viewing full screen" notice. The rig now turns that notice off.
- Start times are from the first run. In the rerun the two portrait jobs passed (first start 10.1 s and 10.3 s) and the landscape job failed. Run 51468162770 showed why landscape fails: the turn to landscape restarts Kodi's unpacking screen, and Kodi opens before its files are there and crashes. The portrait copy starts upright and does not turn. Detail: [ANDROID-RIG.md](ANDROID-RIG.md).
- In run 51468162770 the Android 14 job started Kodi, but the probe left no result and no trace. It passed again in run 51469338083 with nothing changed that would explain it, so the cause is still unknown (one failure in four runs). The probe now saves after every check and Kodi's debug log is on, so a repeat will show where it stops.
- The library test copied `libc++_shared.so`, which Kodi had already loaded. The probe now also checks that the copy itself is what got mapped; that passes on Android 11 and 14 (run 51469338083).
- The arm64 job runs through the x86_64 image's ARM translation. It proves the arm64 APK starts and runs Python, not its speed.

### Findings from the source

- **Portrait.** Stock Kodi locks both activities to landscape, so a portrait app needs a repackaged APK; the rig's manifest change shows this works.
  - Kodi takes the window size at start, which is why the upright window works.
  - Kodi does not handle rotation later. `XBMCApp.cpp` `onResizeWindow` is "fixed in fullscreen landscape mode". So turning to landscape for video probably needs native work. See A5.
- **The portrait canvas.** The pages are drawn on 1080 x 2090, labelled `1080:2090`, with a `9:16` fallback (`portrait.py`). Kodi picks the canvas by that label's ratio.
  - The Android emulators give 0.49 (1080 / 2204). The iPhone 16 Pro's safe area gives 0.517.
  - So Android would draw the pages about 5 % taller unless it gets its own canvas label. Check this in A1 before changing anything.
- **The iOS Kodi patch.** `migration/ios-portrait/kodi-21.3-portrait.patch` mixes iOS-only code with shared Kodi changes (scrolling, sliders, `Application.cpp`). Stock Android Kodi has none of them.
  - Which pages need which part is unknown. A1 finds out with the stock APK first.
- **Start-up is iOS-gated.** `service.py` returns at once unless `System.Platform.IOS` is true, and so does `navigation_menu.py`.
  - `navigation.py` writes `System.Platform.IOS` into skin conditions in eight places: the frame, the home switcher, the player button and the `onload` actions.
  - A skin condition cannot be faked from Python. Android needs these conditions widened, or a skin setting in their place.
- **Platform splits.** About 70 files in `migration/bundled-bootstrap` (65 by one search) branch on Windows versus everything else (`os.name == 'nt'` and the like). So Android takes the iPhone side, which is mostly right, including the "this iPhone" wording in `device_words.py`, which is wrong for Android.
- **Apple-only parts.** AirPlay, the native tab bar and search field (`glassbar.py`, `searchbar.py`, `native_ui.py`, `ios_tabs.py`) and native notifications (`native_notify.py`).
  - The pages already draw their own floating tab bar when the native one is absent (`portrait.py`, `Portrait.NativeTabBar`). Android uses that one.
- **Video add-ons.** `inputstream.adaptive` 21.5.25 and `inputstream.ffmpegdirect` 21.3.8 exist for Android on Kodi's mirror. The APK does not include them.
- **P2P.**
  - Elementum 0.1.119 has Android builds for arm64, arm, x86 and x64, each with a program and a `.so`.
  - The rig shows that Android refuses to run a program Kodi wrote itself, as expected for target SDK 29 and later. So the program route is closed. The `.so` route looks open (a copied library loads), but no Elementum file has been tried.
  - `vpn_check.py` is Windows-only, so Android needs its own VPN check.

## Phases

Each phase ends with evidence of the class it names. An emulator result never stands in for a phone result.

### A0. Foundation: done (rig)

- Pins: `foundation.json`.
- The rig: `scripts/android_rig.py` and the Actions workflow.
- The probe: `migration/android/probe`.
- Host tests: `scripts/test_android_rig.py`.
- Results above.

Run 51469338083: both portrait jobs green, including the stricter library test (the copy itself is mapped).

### A1. The iPhone pages on the Android rig: pages show on Android 11 (rig)

**Evidence: rig.**

**Result (run 51472991379, Android 11, 2026-12-24):** the 1.1 app finished its own first-run set-up in 83 s and all 13 pages opened: Home, Movies, TV, a show, Library, Search, Settings, Library status, Notifications, Accounts, Sports, Leagues and Live. Rows, artwork, sports scores and channels came from the internet. Android's Back returned to Home from the four pages where the rig tried it (show, Library, Search, Settings). Android 14 stopped in set-up; its fix is in the next run.

Steps 1 to 3 below were done more simply than planned. The app runs the iPhone's own start-up service from an Android copy of the source, so there is no separate start-up add-on, and the condition is swapped for Android while that copy is made. See [ANDROID-RIG.md](ANDROID-RIG.md).

**Second look (run 51476101445, Android 11, commit `d737323`):** all 13 pages again. The stretch is gone (the round Accounts picture measures 300 x 300 pixels). Android's Back key returned to Home from all 10 pages that are not Home itself. A web address opened Chrome, and the app was on Home when it was opened again. Settings showed 10 add-on updates; where they come from is not checked.

**Seen in the pictures (A2):**

- Everything is about 5 % too tall: the round Accounts picture measures 150 x 158. Kodi's window is 1080 x 2195 there and the pages were drawn 2090 tall. Changed: the pages now take their height from the phone's screen (`migration/android/bootstrap/android_screen.py`); fixed in run 51476101445.
- A wide black band at the top: Android's cut-out strip plus the iPhone's own top margin.
- The show page opened already scrolled to the first episode, with the back arrow on top of its picture.
- The Debrid services icon on the Settings set-up card is an empty orange square. The shared 1.1 source asks for `extras/icons/special://skin/extras/portrait/play.png` (`setup_items.py`), so the iPhone app has probably the same fault; not checked on a phone.

**Android 14 (same run, arm64):** set-up finished in 185 s, all 13 pages opened, Back and the link worked, nothing froze. Movies, TV and the show page were photographed while their first lists were still loading, so the show page there is not proven.

**What the iPhone's own Kodi changes do that official Android Kodi does not** (read in `kodi-21.3-portrait.patch`):

- The show page: header and episodes move as one, and focus on an episode does not push the header off the screen. This is why the page opened scrolled down.
- Rows of posters: a drag up or down that starts on a poster is handed to the page. Without it the page does not move (measured, below).
- Long pages keep gliding after the finger lifts, and half-visible rows take taps.

**Finger drags (run 51478295096, Android 11):**

| Drag | Result |
| --- | --- |
| Settings, up | Scrolls |
| Sports, up | Scrolls |
| Show page, up | The episodes scroll |
| Show page, down from the first episode | Nothing: the title, picture and season choice above the episodes cannot be reached |
| Home, up, starting on a poster | Nothing: the page stays where it is |
| Live, up, starting on a channel | Nothing |
| Home and Live, sideways along a row | Nothing. The cause is not known: on Home this was the first touch of the run, which may only have brought up Android's buttons |

Android's three navigation buttons came up with the first touch and stayed, on top of the app's own tab bar.

So the choice is between building Kodi for Android from source with these shared parts of the patch, and working around them in the skin. The show page and the poster rows cannot be redrawn (DEC-AND-001), which speaks for building from source.

**Decided (owner, 2026-12-24):** build it from source, DEC-AND-004. On Android 14 (same run) a sideways drag moves a row on Home and Android's buttons do not cover the tab bar; the rest is as in the table.

Not compared yet: the approved boards side by side, and the quality picker (board G, needs a source).

1. **Payload for the rig.** Install the pinned skin (Arctic Fuse 3 and its dependencies) and the 1.1 add-ons on the emulator, taken from the same pinned public sources the Windows payload uses (`scripts/windows_payload.py`, `build_import_review`). Leave out the Apple-only add-ons.
2. **Android start-up adapter.** Add `migration/android/service.kodi.android.bootstrap`, the counterpart of `migration/windows/service.kodi.windows.bootstrap`. It runs the same set-up the iPhone runs (generate, navigation upgrade, `portrait.run_service`) with the native UI off.
3. **The iOS-only skin conditions.** Decide between two options:
   - (a) The adapter rewrites `System.Platform.IOS` to `[System.Platform.IOS | System.Platform.Android]` in the generated skin.
   - (b) A reviewed shared change to a skin setting (for example `Skin.HasSetting(Portrait.Phone)`), checked on the iPhone before it ships.

   Option (a) keeps iOS untouched, so try it first.
4. **Screenshots on the portrait emulator:** Home, a show page, the quality picker (board G), Library status, Settings, Sports and Live. Compare each with its approved board, following the visual review process (APPLE-UI-POLICY §7) and labelled "Android emulator rig".
5. **Record what breaks without the iOS Kodi patch.** Scrolling, sliders and anything else. Each break becomes a decision: an Android Kodi build with that part of the patch, or a skin-side workaround.

**Done when:** every approved iPhone board has an Android rig screenshot next to it, and the list of breaks is written down.

### A2. Android adapter features

**Evidence: host tests and rig.**

- **Wording (written; no page with these words photographed yet).** The Android copy says "this phone" and "your browser" where the iPhone says "this iPhone" and "Safari" (`WORDS` in `android_payload.py`). The name "Kodi iOS Reimagined" is still to change. The start-up check for new iPhone builds is off.
- **Back (DEC-AND-010).** The pages keep the iPhone's back arrows, and Android's own Back works too. The points below are from the time the arrows were removed (DEC-AND-003, superseded).
  - The portrait pages draw the arrow with one helper, `portrait.nav_button` with `chevron-left.png` (about 34 places, including `pages.back_header`). The adapter can hide them in one place, on Android only.
  - First prove Back on the rig (done for the 10 pages of the `pages` run on Android 11, run 51476101445; not yet for the pages behind them): send Android's Back key on every page and compare it with the arrow. Some arrows do more than close the page: Library closes only when no filter is on, the file browser presses its own Cancel, and several Sports, queue and upscale pages handle the arrow in Python.
  - Then check what is left behind: the empty space at the top left, titles that sit to the right of the arrow, and focus, since page lists point "up" to the arrow's control.
  - Back on Home must not close the app by surprise.
- **Screen edges.** The status bar and cut-out band at the top, and the gesture bar at the bottom. Check the pages' top and bottom insets, which were made for the iPhone safe area.
- **Canvas (done on the Android 11 rig, see A1).** The pages take their height from the phone's screen.
- **Links out (opens Chrome on the Android 11 rig, run 51476101445; no real sign-in tried).** `migration/android/bootstrap/native_open.py`: Google Drive sign-in and the debrid code pages open the Android browser.
- **Notifications.** Use Kodi's own notifications instead of iOS native ones.
- **Storage.** Downloads and caches stay inside Kodi's app folder. Nothing asks for broad file access.

**Back arrows removed (DEC-AND-003), run 51486743403, Android 11 and 14:** Back left all 31 pages. The run says "failed" for one, the channel chooser behind Live > Edit: there Back goes to the Live page first, as its arrow did, and the rig did not expect that. Seen in the pictures:

- The titles of Skin Settings, Player and System were scrolled off. First diagnosis (the hidden arrow lost the selection) was **wrong**: with the arrow kept beside the screen the titles were still off (run 51490182240). Cause: these pages open with the first row of their card selected before the rows are filled, and Kodi scrolls until the end of the whole card (1,960 tall) is in view, 100 units on this screen. Fix: they open on the arrow beside the screen (`AT_TOP` in `android_top.py`). The code is shared, so the iPhone may do the same; not checked. Retest: next `pages` run after 51493682735.
- An empty strip was left at the top of pages where only the arrow stood. **Decided (owner):** move them up (DEC-AND-006, `android_top.py`). Undone when the arrows returned (DEC-AND-010).
- Premiumize cloud says "Signed in" with no account, and two texts overlap in its "Where downloads go" row. Shared 1.1 page, so probably the iPhone too; not checked.

### A3. First installable test APK

**Evidence: rig, then one test phone.**

- **Status (2026-12-27):** Test build 5 runs on the owner's phone; its faults are AND-12 to AND-17 in [ISSUES.md](ISSUES.md). The next test app waits for the owner's yes.
- **Build.** `scripts/android_package.py` takes the pinned official APK and:
  - applies the portrait manifest change;
  - adds the payload (A1) so Kodi installs it on first start;
  - signs it with a project test key held as a secret of the private build repository, never in Git.
- **Workflow.** It runs by hand in the private repository `onlykappa/kodi-reimagined-builds` and leaves the APK in that repository's releases (DEC-AND-009). Each app needs the owner's go-ahead.
- **Our Kodi library** is an Actions artifact that expires on 2027-03-24; rebuild it or keep a copy before then.
- **Package name: decision needed.** A repackaged official APK keeps `org.xbmc.kodi`. It cannot sit beside an installed Kodi and cannot update it. That is fine for test builds.
  - A real app with its own name means building Kodi for Android from source. The iPhone build already builds Kodi from source with a patch.
- **First phone test.** The owner's checklist: install, first start, setup, one stream with AllDebrid or TorBox, Library status, Live TV.

**Done when:** an APK built by the workflow installs on a test phone and the owner has reported the first start.

### A4. Debrid, Live TV and Sports: the first real milestone

**Evidence: rig, then phone.**

In this order:

1. **Streaming with AllDebrid or TorBox:** sign in, the quality picker, play, resume. The rig uses fixtures, never a real account; the real account test is the owner's, on a phone.
2. **Live TV:** the built-in channels and the owner's own playlist. No account needed, so the rig can test it for real. Add the pinned Android builds of `inputstream.adaptive` 21.5.25 and `inputstream.ffmpegdirect` 21.3.8, and check one HLS and one MPEG-TS stream.
3. **Sports:** schedule, scores, opening a game.
4. **Downloading** to Google Drive, and Library status.
5. **Updates:** an updater that reads Android release tags (named like `android-N`). Untested until a second test APK exists.

**P2P stays off.** Version 1.1 can fall back to peers when no debrid service is signed in (DEC-106). On Android that path is closed, and the app says P2P is in development.

**Done when:** the owner has streamed one title through a debrid service, watched one Live TV channel and opened one game on an Android phone.

**Play on TV on the rig (run 51515274318, 2026-12-24).** Android 11 and 16: the sheet listed the pretend Roku, one tap gave it the video's address, and the phone stopped playing. Android 14: the sheet never opened (AND-1 in ISSUES.md, fixed, not retested). Live TV and sports played on all three.

**Run 51519026460 (2026-12-24, first with Android 12): all page and start jobs passed, all four play jobs failed.**

- Android 14: Play on TV works after the lock fix (AND-1).
- Debrid was not tested: the rig's helper waited for the plugin while holding Python, so all add-ons stood still. Helper fixed.
- Android 12: the Play on TV sheet took 7 s to open and the rig tapped too early. The rig now waits for the sheet.
- Live channels froze at ad breaks (BOTH-6). Fixed in our Kodi, not retested.

**Run 51523374699 (2026-12-24, still the Kodi without the ad-break fix).**

- Debrid with a pretend service passed on Android 11, 14 and 16: asks for the sign-in, signs in with a code, plays the film.
- The new ad-break test failed on all three, as it should with that Kodi: it shows BOTH-6.
- Play on TV passed on 14 and 16, found no TV on 11 (AND-3).
- Android 12 crashed as the first video turned the screen (AND-2), so nothing else was tested there.

**Run 51526814575 (2026-12-24, with the ad-break fix).**

- Android 12, 14 and 16: every playback test passed (test videos, ad break, Play on TV, Live, sports, pretend debrid).
- Android 11: the same, except Play on TV, which found no TV (AND-3).
- `android11-portrait` failed: that job runs the official Kodi, which still opens before its files are unpacked. Our own Kodi waits for them (since run 51502330512).

**Run 51530226562 (2026-12-24, with the crash fix and the lighter TV search): all ten jobs passed on Android 11, 12, 14 and 16.**

- The logs still showed a fault the rig did not test for: after real ads on AWSN the sound fell behind the picture (AND-4). Fixed in `patch_source.py`, retested in run 51542281064.
- Its Android 14 pictures also show AND-5 (small text and a second menu over Home after a video). The rig did not look for it.

**Run 51542281064 (2026-12-24, the Kodi with every ad fix): nine of ten jobs passed, but not clean.**

- All three kinds of ad, Play on TV, Live, sports and the pretend debrid played on Android 11, 12, 14 and 16.
- Android 12 stopped turning the screen for the last two videos (AND-6).
- Android 12 and 16 kept sideways fonts and a second menu after a video (AND-5). Found by eye, not by the rig.
- Both are fixed in `patch_source.py` and the rig now provokes both.

**Run 51550916295 (2026-12-24, the Kodi with every fix so far): all ten jobs passed on Android 11, 12, 14 and 16, and the pictures were looked at.**

- The same tests on the Kodi before it (control run 51550913190) failed on Android 11, 12 and 14 with AND-5 and AND-6. On 16 the rig stopped too early: it took one empty answer for a dead Kodi (`alive()` now asks three times).

**Run 51555068538 (2026-12-24, the same Kodi again): all ten jobs passed again, 72 more turns without a crash.** ABC News Live took 30 s to open on Android 16 (about 10 s elsewhere).

**P2P switched off (2026-12-24).** Every way 1.1 has into P2P ends in `android_debrid.py` (list: `P2P` in `scripts/android_payload.py`): signed out, Stream and Download ask for a sign-in before anything is searched; signed in, the app says what happened. Both say P2P is in development.

**Debrid on the rig.** The `play` jobs ask for Big Buck Bunny (an open film), first signed out, then with a pretend AllDebrid whose film is the rig's test video. The search result and the service's address are the rig's; the quality card, unlock and player are the app's. Not run on Android yet. It signs in with a code, as a person does. TorBox, Real-Debrid, Premiumize and a real account are not covered.

**First playback results (rig run 51481708471, official Kodi, 2026-12-24).** No accounts. An emulator says nothing about smoothness on a phone.

| | Android 11 | Android 14 (ARM translation) |
|---|---|---|
| H.264 1080p test video over HTTP | opens in 2.1 s, plays, seeks | same |
| 10-bit HEVC 1080p test video | opens in 2.2 s, plays, seeks (software decoder) | same |
| Live TV, tapped on the Live page | BBC News played, 24 s to open | ABC News Live played, 26 s to open |
| Sports > Live channels, tapped | AWSN played, 8.5 s to open | **failed** (below) |

- **Android 14 sports, first channel (AWSN):** the app's 30 s limit ran out in the same second the stream was ready. Cause: these channels are a menu of eight playlists (5 qualities, 2 sound tracks, subtitles) and Kodi opens them one after another. The Windows app already plays a copy cut to one quality and its sound track; the phone version does not. First fix (run 51484134192): the Android copy did the same and got slower, 27 to 46 s, because Kodi on Android takes the local playlist file for a list of songs and never opens it, so the app waited 12 s and fell back. Second fix: the copy reaches Kodi over an address on the phone itself (`android_channel.py`); with ffprobe on the build machine it opens in 0.8 to 1.6 s against 4.1 to 5.9 s for the whole menu. Retest (run 51486743403): all four channels that opened played their first source, 14 to 19 s from the tap to the picture on the emulators by the app's own clock (AWSN took 27 s before, ABC News Live about 50 s).
- **Taps counted as missed in that run:** the rig judged by whether the list was still on screen, and the list stays until the channel opens. By the app's log only one tap was really lost: the first after a video, Android 11 again. On Android 14 every tap was heard in about a second. The rig now goes by the app's log.
- **Android 14, AWSN "did not open":** the sports list was still loading. The first one took 43 s, with the TV guide; the rig tapped an empty page. The rig now waits for the list and records the time. Whether that is slow on a phone too is not known.
- **Android 14 sports, second channel (Bellator MMA):** opened in 12 s, then half speed and a black picture. Cause not known; the app was searching for sports streams at the same time. Watch it in the next run.
- **Android 11, first channel tried (ABC News Live):** the tap did nothing. It was the first touch after a video, and Android's buttons came up instead (the same as the first drag in A1). The rig now taps again and counts the taps. Real fix in A2, with the buttons.
- **Back while a video plays** went to Home and the video went on behind it. Fixed in the Android copy: Back stops the video (DEC-AND-005). Retest: next `play` run.
- **Run 51490182240, all three Androids passed `play`, 16 for the first time:** both test videos, ABC News Live and AWSN played on 11, 14 and 16. 14 to 19 s from the tap to a channel's picture; the sports list took 6, 25 and 31 s to appear the first time. One tap lost again, the first after a video on Android 11 only. Still the official Kodi, so upright.
- **Not tried:** debrid, sports streams from the person's own sources, sound (the clock runs; nobody has heard it).

### A5. Video in landscape

**Evidence: rig, then phone.**

**Decided (owner, 2026-12-24):** all videos play sideways (DEC-AND-005).

Stock Kodi ignores a turn of the screen ("we are fixed in fullscreen landscape mode"). Our own library (DEC-AND-004) now asks Android to turn when a video's stream opens and to turn back when it stops, and lays Kodi out again at the new size. Built for arm64-v8a and x86 (run 51486906770) and pinned in `foundation.json`, so the rig's `pages` and `play` runs now use it; the `play` run checks that each picture is wider than tall and that the pages stand upright again afterwards.

The iPhone app hides the turn behind a black cover. Android has none yet; look at the turn on a phone first.

**First run with our own Kodi (run 51493682735, Android 11, 14, 16): 5 of 8 jobs passed, 3 failed.** Kept here with the causes:

- **Works:** both test videos turned the screen sideways on 11 and 14 and the pages stood upright again after; ABC News Live played sideways on 14. Home, the show page, Sports and Settings follow a swipe now (they did not on the official Kodi). The moved-up pages show their whole titles.
- **Crash 1, a channel opens and the app closes** (ABC News Live on 11, AWSN on 14). The iPhone change checks a network stream with short limits and, if no picture size was found, checks it a second time; FFmpeg has already freed what that check reads (null pointer in `avformat_find_stream_info`). Android now checks once with FFmpeg's own limits, as the official Kodi does. The iPhone app has the same code and could crash the same way; not seen or checked there.
- **Crash 2, leaving the leagues page on 16.** A background part of the app read a property from a window that had just closed; the official Kodi has the same weakness. The script now gets Kodi's ordinary error instead.
- **Crash 3, at the very start on 16** (SIGBUS while Android loaded Kodi's library). Android had installed the app "incrementally" and the file could not be read. First judged to be the rig's incremental install; **wrong**, see run 51502330512 below.
- **Home in the sideways layout after a video.** Kodi loads Home again as a video closes, while the phone is still sideways. Pages now always load their upright layout; only the player's windows and dialogs follow the screen.
- **Live did not scroll when the finger started on a channel.** Its channels are grids inside the page, and a grid with nothing to scroll kept the drag. It now leaves the drag to the page. Probably the same on the iPhone; not checked.
- **Rig mistakes:** `transfers` is not a page that can be opened by name (it started the app's recovery instead, which also spoiled the next page); the sideways check looked once, too early for a slow emulator, and now waits up to 30 s.

Retest: next Kodi build, then `pages` and `play` on all three.

**Run 51497732150 (page and rig fixes, Kodi still the first build): 7 of 8 jobs passed.** The three `pages` jobs passed, every section page with its whole title. `play` passed on 11 and, for the first time sideways, on 16: both test videos, ABC News Live and AWSN. On 14 Kodi crashed as the screen turned upright after the second video. The thread that crashed was the app's background script, jumping to an address that is not code, as happens when an object has been freed. Probably Crash 2 again; the report does not name the function, so this is not proven. The crash fixes are in build 51497732155.

**Run 51502330512 (Kodi build 51497732155 with the crash fixes): two `pages` jobs died at the very start.**

- **Android 11:** Android restarted Kodi's unpacking screen half way. The restarted one took the unfinished folder for done and opened Kodi, which found no settings files. Seen once before (run 51470831812) and thought fixed by the manifest's `configChanges`; that does not cover every restart. It could happen on a phone at the first start. Our Kodi now waits until the files are unpacked.
- **Android 16:** the same instruction as "Crash 3" (static start-up code of talloc, a library Kodi uses, reading the 16 random bytes the system provides). The address comes from Android 16's ARM translation on the emulator. Reading: an emulator fault, 2 of 6 starts; a real ARM phone does not use that translation. Not proven on a phone. The rig starts Kodi again for this one crash only and counts it (`emulator_load_crashes`).

- **The three `play` jobs passed (11, 14, 16) with no crash:** both test videos, ABC News Live and AWSN, all sideways, and Home upright afterwards. Pictures looked at.
- **One of those passes was wrong:** ABC News Live on Android 11 was black with only its sound. Kodi had found no picture size; the crash fix of build 51497732155 had taken the second check away. Kodi now looks further and, if the size is still missing, opens the stream again. The rig now fails on a video without a picture. Opened 30 times from the cloud container with FFmpeg 5 MB / 5 s, the channel gave its size every time, so the fault is rare and its trigger is not proven.
- **Channels lose 8 s before they open** (all six in this run): Kodi asks the phone's own playlist address what kind of file it is and gets no answer in time. The app now says what it is, so Kodi does not ask (`CHANNEL` in `scripts/android_payload.py`).
- **The Android 14 `pages` job passed.** Two fixes of build 51497732155 seen working there: Live scrolls when the swipe starts on a channel card, and the Leagues page opens. Not confirmed on 11 and 16, whose `pages` jobs died at the start.
- **The black strip at the top stays** (DEC-AND-007): Android keeps the app out of the camera area (136 to 145 of 2340 pixels), and the owner's iPhone has the same plain strip.
- **Android 11: the first touch is lost and the phone's buttons stay over the tab bar.** One fault, not two, and not caused by videos as first written: in the pictures the buttons are away on Home and there from the first swipe on (runs 51497732150 and 51502330512). Reading: Android 11 goes back to "show the buttons on a touch". Kodi now asks for "only by a swipe" each time the app comes to the front. Works in run 51511979648.

**Run 51508788945 (Kodi build 51505133513, first-start and channel fixes): `play` passed on 11 and 16, failed on 14; the other jobs passed: `pages` on 11, 14 and 16, `portrait` on 11 and 14.**

- **The first start on 11 worked** in all three of its jobs; one run, and the fault did not come every time.

- **Channels open sooner:** first picture 8.4 and 9.4 s after the tap (ABC News Live) and 3.6 and 2.7 s (AWSN) by the app's own clock, on 11 and 16. The run before needed 12 to 19 s by the test's clock, which reads 10.3, 10.5, 5.1 and 3.3 s here. Kodi no longer waits for the channel's type before it starts.
- **Live scrolls from a channel card and the Leagues page shows its list on 11 and 16 too** (seen in the rig's screenshots). The phone's buttons still lay over the tab bar on 11: its fix came after this build.
- **ABC News Live shows its picture on 11** (seen in the rig's screenshots). One run; the fault did not come every time.
- **Crash 4, on 14:** Kodi died 0.13 s after a tap on a channel, while the page redrew itself with new logos. Cause and fix: BOTH-5 in ISSUES.md. The rig's crash report has no function names, so the link rests on the timing, the thread and the reproduction on desktop Kodi.

**Run 51511979648 (Kodi build 51506503696, the buttons fix, and the lock for Crash 4): all 8 jobs passed, for the first time.** No crash of Kodi on 11, 14 or 16.

- **Android 11's buttons stay away from the tab bar**, on Home, after videos and on the pages, and the first tap after a video worked (one tap each for both channels).
- **Crash 4 did not come back on 14.** One run; it needs a tap and a redraw at the same moment.
- **First start and ABC News Live on 11 worked a second time.**
- **To watch:** AWSN ran at 0.55 of its speed on 11 (1.0 the run before, 0.94 and 0.99 on 16 and 14). The limit for a pass is 0.5.

**Runs 51620462900, 51626327344 and 51626325006 (2026-12-24, the three faults the owner wanted fixed first, then the decoder crash).**

- **AND-7 fixed:** the Debrid services icon, the Premiumize cloud page and the words that said iOS are right on Android 11, 12, 14 and 16.
- **AND-8 found and fixed:** Kodi closed when Android's video decoder stopped. The rig now kills the decoder during a video. The old Kodi closed on all four Androids, the new one (build 51622824407) stayed and played again on all four.
- All eight jobs with our own Kodi passed in run 51626327344. `android11-portrait` failed: it runs the official Kodi, which can open before its files are unpacked.
- **AND-9 found, open:** one live channel stayed black on Android 16 after its data stood still, and the rig had passed it. It looks at the screen now.

**Test build 4 (2026-12-24):** the owner's first private test app, made in `onlykappa/kodi-reimagined-builds` from commit 94ed435, after the owner's go-ahead for that one build. It has AND-9 and AND-10. The owner's phone results are pending.

**Test build 5 (2026-12-24):** the owner's second private test app, from commit db5986d, after the owner's go-ahead for that one build. Compared file by file with Test build 4: only the Kodi library (AND-9 and AND-10 repaired), the build stamp and the signature's own files differ; same signing key and same version. **First phone result (owner, 2026-12-24):** it starts and its first set-up runs, "so far so good"; the loader sat at 0 % for a while first (AND-12). It reached Home and a Stranger Things episode played, sideways. Reported: the arrows must return (DEC-AND-010), black for about 15 s after tapping a show (AND-13), videos do not fill the screen (AND-14), Google Drive is not set up in the build (AND-15). Channels and Play on TV on the phone are pending.

**AND-9 and AND-10 repaired (2026-12-24, Kodi build 51641376182; rig evidence).**

- **Black channel (AND-9):** the repaired Kodi showed 193 videos on Android 11, 12, 14 and 16, none black or frozen, and put a wrong video window right on all four (run 51643837443). The old one left the window wrong on 12, 14 and 16 (run 51638839589).
- **Closing (AND-10):** the repaired Kodi stayed open on all four in the label test (run 51650166279); the old one closed on 12, 14 and 16 (run 51650189826).
- **Full rounds:** all ten jobs passed in run 51643827113. In run 51647916947 only `android11-portrait` failed, which runs the official Kodi.
- **Live channels:** in run 51643827113 three channels stumbled on the first try (two in or near an ad break) and the next try played. With both Kodis on the same channels (runs 51647916947 repaired, 51647937856 old) each played 8 of 8 at once. So 3 of 16 first tries for the repaired Kodi and 0 of 8 for the old: too few to rule out a difference, and nothing in the logs points to one. To watch.

### A6. Matching the iPhone app, and release

- Everything the iPhone has that Android can have: Play on TV instead of AirPlay, in beta 1 (DEC-AND-008).
  - 1.1's `cast.py` can find and play on Roku, Chromecast / Google TV and DLNA smart TVs in plain Python, but the search is switched off there (all through AirPlay). The Android copy switches it on (`TV` in `scripts/android_payload.py`): the approved sheet lists the TVs, with a TV icon in place of Apple's.
  - The TV opens the video's own address, so debrid links and free channels can go (`android_tv.py`). A video that only the phone can read (Google Drive) cannot yet; the app says so. Subtitles do not go with it.
  - Rig: the `play` jobs use a pretend Roku (found, tapped, given the address). First run pending. A real TV is the owner's test; Chromecast and smart TVs have host tests only.
  - The TV must be able to play the file itself: the iPhone converts with an Apple framework, and Android has nothing for that.
  - AirPlay (Apple TV) is dropped for now. If it returns: the Windows version is separate and experimental (`migration/windows/service.kodi.windows.bootstrap/airplay_client.py`, on pyatv), and its compiled parts would have to be built for Android.
- Performance on a low-end phone.
- Store questions: sideload only, or a store.
- Release only with the owner's explicit approval.

## Separate track: P2P on Android (in development, after A4)

**Evidence: rig, then phone.**

1. **Engine.** Start from the library-load result in A0.
   - If a copied `.so` loads, try Elementum's Android `.so` the same way.
   - If not, the `.so` has to sit in the APK's own native library folder, which A3's packaging can do.
2. **VPN check.** Android's own check, from inside Kodi's Python. Find out what Android lets an app see (network interfaces, routes) before choosing. The Windows rule stays: the engine starts only while a VPN carries the traffic.
3. **Phone test** over a real VPN app.

## Estimate

From the previous session's look at the source:

- 4/10 difficulty for a first installable APK (A1–A3).
- 7/10 to match the iPhone app. Most of that is landscape video and P2P, which now come after debrid, Live TV and Sports.

## Owner questions (no answer needed before A1)

1. For a real Android app: its own name (Kodi built from source) or a repackaged official Kodi that replaces Kodi on the phone?
2. Landscape video: is upright letterboxed video acceptable for a first test build?
3. The lowest Android version to support. Kodi allows Android 5, but the rig tests 11 and 14.
4. Android TV, Fire TV and Google TV are separate platforms in ROADMAP.md. Do they stay out of this plan?

## Next

1. The next private test app, after the owner's yes: back arrows, pinch, keyboard, show page, both ad fixes.
2. AND-24, the pause of 5 s on live channels.
3. Google Drive on the phone, once both secrets are in the private builds repository (AND-15).
4. Version 1.2's shared code, if the owner wants it. Its new pages have no phone designs.
5. The side-by-side with the approved boards (A1).
