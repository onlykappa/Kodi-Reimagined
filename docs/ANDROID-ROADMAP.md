# Android roadmap

*Started 2026-12-23 on branch `claude/focused-ride-x70jgj`, which is based on `claude/quirky-gates-ej8dnk`. Owner decisions: [DEC-AND-001](DECISIONS.md) (the iPhone portrait pages on Android, base Version 1.1). Rig guide: [ANDROID-RIG.md](ANDROID-RIG.md).*

**Goal:** an installable Android APK of Kodi Reimagined Version 1.1 that shows the iPhone's portrait pages. No page is redesigned for Android.

**Evidence so far: the Android emulator rig only.** Nothing has run on a real Android phone, and no customized APK exists. Never merge, release or publish an Android build without the owner's explicit approval (AGENTS.md).

## Where we are

### Base

| | |
| --- | --- |
| Shared source | Version 1.1, release `windows-223`, commit `0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b` (`feature/v1.1-debrid-ui`), pinned in [migration/android/foundation.json](../migration/android/foundation.json) |
| Kodi | Official Kodi 21.3 for Android: arm64-v8a, armeabi-v7a and x86 APKs, SHA-256 pinned and checked against Kodi's published hashes. Minimum SDK 21, target SDK 34. Package `org.xbmc.kodi`. |
| This branch | Sits on `main`'s code. 1.1 is **not** merged into it: the rig checks out the pinned commit separately. A trial merge of 1.1 into `main` conflicts in 10 files, including `default.py` and `own_play.py`. PR #129 (Version 1 to `main`) is still open. |

### Rig results (GitHub Actions run 51466376635, 2026-12-23)

| | Android 11, landscape | Android 11, portrait copy | Android 14, arm64, portrait copy |
| --- | --- | --- | --- |
| Official Kodi 21.3 installs and starts | Yes, 16.5 s (4.1 s the second time) | Yes, 20.2 s (8.1 s) | Yes, 16.3 s (8.1 s) |
| Kodi's window | 2204 x 1080 | **1080 x 2195, upright, full screen** | **1080 x 2204, upright, full screen** |
| Python | 3.11.7 | 3.11.7 | 3.11.7 |
| OpenSSL / SQLite / `fcntl` | 1.1.1w / 3.39.4 / yes | Same | Same |
| HTTPS from Kodi's Python | 200 | Connection refused (emulator network; not repeated yet) | 200 |
| **Shared 1.1 modules that import** | **382 of 382** | **382 of 382** | **382 of 382** |
| Run a program from Kodi's own files | No (Permission denied) | No | No |
| Load a library Kodi copied itself | Not tried: the probe found no library to copy. Fixed in `a5a8eeb`; see the next run. | Same | Same |

Notes:

- `System.Platform.Android` and `Linux` are true, and `IOS` is false. Kodi's home is `/storage/emulated/0/Android/data/org.xbmc.kodi/files/.kodi/`.
- On the portrait screen, Kodi draws a little less than the full 2340 pixels: it leaves out the top band (status bar and camera cut-out).
- Stock Estuary on the portrait copy is a 16:9 skin squeezed into an upright window, with narrow text. That is expected: the iPhone pages bring their own portrait canvas (see A1).
- Android 14 covered the first screenshots with its one-time "Viewing full screen" notice. The rig now turns that notice off.
- The arm64 job runs through the x86_64 image's ARM translation. It proves the arm64 APK starts and runs Python, not its speed.

### Findings from the source

- **Portrait.** Stock Kodi locks both activities to landscape, so a portrait app needs a repackaged APK; the rig's manifest change shows this works.
  - Kodi takes the window size at start, which is why the upright window works.
  - Kodi does not handle rotation later. `XBMCApp.cpp` `onResizeWindow` is "fixed in fullscreen landscape mode". So turning to landscape for video probably needs native work. See A4.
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
  - The rig shows that Android refuses to run a program Kodi wrote itself, as expected for target SDK 29 and later. So the program route is closed, and the `.so` route depends on the library-load result.
  - `vpn_check.py` is Windows-only, so Android needs its own VPN check.

## Phases

Each phase ends with evidence of the class it names. An emulator result never stands in for a phone result.

### A0. Foundation: done (rig)

- Pins: `foundation.json`.
- The rig: `scripts/android_rig.py` and the Actions workflow.
- The probe: `migration/android/probe`.
- Host tests: `scripts/test_android_rig.py`.
- Results above.

Left over: the library-load result, and a second HTTPS check on Android 11 portrait.

### A1. The iPhone pages on the Android rig

**Evidence: rig.**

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

- **Wording.** "this phone" on Android. Today `device_words.py` says "this iPhone" everywhere but Windows.
- **Back.** Android's Back gesture or key does what Back does on the iPhone pages.
- **Screen edges.** The status bar and cut-out band at the top, and the gesture bar at the bottom. Check the pages' top and bottom insets, which were made for the iPhone safe area.
- **Canvas.** If A1 shows a 5 % stretch, add an Android canvas label beside `1080:2090`, through the adapter.
- **Links out.** Google Drive sign-in and the debrid code pages open the Android browser.
- **Notifications.** Use Kodi's own notifications instead of iOS native ones.
- **Storage.** Downloads and caches stay inside Kodi's app folder. Nothing asks for broad file access.

### A3. First installable test APK

**Evidence: rig, then one test phone.**

- **Build.** `scripts/android_package.py` takes the pinned official APK and:
  - applies the portrait manifest change;
  - adds the payload (A1) so Kodi installs it on first start;
  - signs it with a project test key held as an Actions secret, never in Git.
- **Workflow.** An Android build workflow makes the APK as an Actions artifact only. No release without owner approval.
- **Package name: decision needed.** A repackaged official APK keeps `org.xbmc.kodi`. It cannot sit beside an installed Kodi and cannot update it. That is fine for test builds.
  - A real app with its own name means building Kodi for Android from source. The iPhone build already builds Kodi from source with a patch.
- **First phone test.** The owner's checklist: install, first start, setup, one stream with AllDebrid or TorBox, Library status, Live TV.

**Done when:** an APK built by the workflow installs on a test phone and the owner has reported the first start.

### A4. Video in landscape

**Evidence: rig, then phone.**

The pages are portrait. Video should fill the screen sideways, as on the iPhone. Kodi cannot change orientation after start, so there are three options:

- (a) Video plays upright and letterboxed. This works with stock Kodi but is worse than the iPhone.
- (b) Kodi built from source with a change that allows a fullscreen video to rotate (around `XBMCApp::onResizeWindow`). This needs A3's from-source build.
- (c) Start in landscape when a video opens, through an Android activity call. This is untested and probably restarts the window.

Spike (b) on the rig first. The owner chooses.

### A5. Version 1.1 features on Android

**Evidence: rig, then phone.**

- **Streaming and downloading with AllDebrid or TorBox.** Sign in, quality picker, own downloads to Drive, Library status.
- **Live TV and Sports.** Add the pinned Android builds of `inputstream.adaptive` 21.5.25 and `inputstream.ffmpegdirect` 21.3.8. Check one HLS stream and one MPEG-TS stream on the rig, then on the phone.
- **Updates.** An updater that reads the Android release tags, named like `android-N`, matching `build-N` and `windows-N`. Untested until a second test APK exists.

### A6. P2P on Android

**Evidence: rig, then phone.**

1. **Engine.** Use the library-load result from A0.
   - If a copied `.so` loads, try Elementum's Android `.so` the same way.
   - If not, the `.so` has to sit in the APK's own native library folder, which A3's packaging can do.
2. **VPN check.** Android's own check, from inside Kodi's Python. Find out what Android lets an app see (network interfaces, routes) before choosing. The Windows rule stays: the engine starts only while a VPN carries the traffic.
3. **Phone test** over a real VPN app.

### A7. Matching the iPhone app, and release

- Everything the iPhone has that Android can have: AirPlay stays Apple-only; Google Cast is a separate decision.
- Performance on a low-end phone.
- Store questions: sideload only, or a store.
- Release only with the owner's explicit approval.

## Estimate

From the previous session's look at the source:

- 4/10 difficulty for a first installable APK (A1–A3).
- 7/10 to match the iPhone app (A4–A6). Most of that is landscape video and P2P.

## Owner questions (no answer needed before A1)

1. For a real Android app: its own name (Kodi built from source) or a repackaged official Kodi that replaces Kodi on the phone?
2. Landscape video: is upright letterboxed video acceptable for a first test build?
3. The lowest Android version to support. Kodi allows Android 5, but the rig tests 11 and 14.
4. Android TV, Fire TV and Google TV are separate platforms in ROADMAP.md. Do they stay out of this plan?

## Next

1. Read the library-load result from the rerun of `a5a8eeb`, and repeat the Android 11 portrait HTTPS check.
2. Start A1: the rig payload and the Android start-up adapter.
