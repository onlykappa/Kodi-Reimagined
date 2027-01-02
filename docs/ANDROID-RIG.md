# Android rig

The Android rig runs official Kodi 21.3 for Android in a throwaway emulator and tries this project's shared Version 1.1 source inside it.

**Evidence class: Android emulator rig.** An emulator is not a phone. It has no real GPU, no hardware video decoder, no VPN app and no touch feel. A rig pass never proves phone behaviour (AGENTS.md).

It has two modes. `run` tries the shared source inside stock Kodi (the probe). `pages` starts the 1.1 app itself and photographs its pages.

The plan this rig serves is in [ANDROID-ROADMAP.md](ANDROID-ROADMAP.md).

## The probe: `run`

`scripts/android_rig.py run ABI [--portrait] --source DIR` takes these steps:

1. **Fetch.** Downloads the pinned official APK named in [migration/android/foundation.json](../migration/android/foundation.json) and checks it against the SHA-256 recorded there. The hashes were checked against Kodi's published ones. `mirrors.kodi.tv` can redirect to mirrors a sandbox blocks; `mirrors.dotsrc.org/kodi` is the fallback.
2. **Portrait copy** (only with `--portrait`). Stock Kodi locks both activities to `sensorLandscape`. The rig rewrites those two values in the compiled manifest to `sensorPortrait`. The file stays the same length and nothing else moves. It then re-signs the APK with a throwaway key that is valid for 30 days. The copy is for the rig only and is never given to anyone.
3. **Install and first start.** Installs on a device with no Kodi, starts Kodi's `Splash` activity and waits until Kodi's JSON-RPC (port 9090, carried over `adb forward`) answers. It then times the start and takes `first-start.png`. The rig checks that the Kodi process appears. A start that Android loses is sent again and recorded as `*_launch_retries` in `result.json`; a Kodi that starts and then dies fails the run.
4. **Copy in the probe.** Copies `migration/android/probe` (as `script.kodi.android.probe`) and the pinned commit's `migration/bundled-bootstrap` (as `service.kodi.ios.bootstrap`) into Kodi's home.
   - Android 11 and later refuse `adb push` into `Android/data/org.xbmc.kodi` (run 51465350351: "Permission denied" on API 30 and 34).
   - The rig therefore runs `adb root`, copies into the same folder below the storage layer (`/data/media/0/Android/data/...`), and gives the files the owner of the folder Kodi made.
   - Installing also marks both activities as handling every configuration change, so Android does not restart them (see Findings).
   - `adb root` works on `google_apis` emulator images. It does not work on Play Store images or on a normal phone.
5. **Second start and probe.** Starts Kodi again, enables both add-ons over JSON-RPC and runs the probe. The probe writes `special://temp/android-probe.json` after every check, and the rig reads it back, so a stuck probe names the step it stopped at. If nothing appears within 30 s the rig asks once more and records `probe_requests: 2`. The rig then takes `after-probe.png` and pings Kodi to show that it survived the imports.
6. **Evidence.** Writes `kodi.log`, `logcat.txt` and `result.json` to `ANDROID_RIG_HOME/evidence`, plus `failure.png` if a step failed.

## What the probe tests

[migration/android/probe/probe.py](../migration/android/probe/probe.py) runs inside Kodi and is never shipped. It tests:

- Kodi's Python version, `os.name` and `sys.platform`.
- Which `System.Platform.*` conditions are true.
- Kodi's screen size.
- OpenSSL, SQLite and `fcntl`.
- An HTTPS request.
- Importing every module in the shared `resources/lib`. The add-on's root scripts are not imported, because they run actions when imported.
- Whether Android lets Kodi **execute a file it wrote itself**. Apps that target SDK 29 or later normally may not.
- Whether Android lets Kodi **load a library it copied itself**.

The last two decide how the P2P engine can run on Android.

## The app: `pages`

1. **Payload.** `scripts/android_payload.py --apk OFFICIAL.apk --output NEW_DIR` makes the app's files.
   - It copies this checkout and changes only the copy: every `System.Platform.IOS` condition asks for Android. The iPhone sources are not edited.
   - It then runs the iPhone build's own assembly (`build_import_review`, `build_customized_ipa.prepare`) over the official APK's `addons`, `system` and `media`. Only the steps that touch iOS itself (Info.plist, launch pictures) are replaced.
   - Left out: accounts, the glass bar, Elementum and the fallback providers. The debrid pages open, but streaming is not part of this payload yet (roadmap A4).
2. **Test APK.** `android_rig.py pages ABI --assets NEW_DIR/assets` puts those files in a portrait copy with the throwaway key and adds the rig's probe add-on.
3. **First start.** It follows the app's own first-run set-up with a picture every 15 s, and stops with the reason if set-up reports a failure.
4. **Pages.** It opens each page in `PAGES`, takes `page-<name>.png`, presses Android's Back key and records whether Home came back (`home after Back`; if not, `back-<name>.png` shows what did).
   On the pages in `SWIPES` it first drags a finger across the screen and photographs what moved (`swipe-<page>-<name>.png`).
5. **Links.** It opens a web address the way the sign-in pages do and records which app came to the front (`link_opened_in`), then returns to the app.

`result.json` also lists the distinct errors in Kodi's log.

## Playback (`play`)

`android_rig.py play` starts the app like `pages`, then plays video in it:

- Two test videos made on the runner (H.264 with AAC, 10-bit HEVC with AC-3, both 1080p), over HTTP with byte ranges, as a debrid link comes. Each must open, move and land a seek.
- A free news channel, opened with a tap on the Live page, and a free sports channel, opened with taps on Sports > Live channels. No accounts. A second channel is tried when the first is off the air.
- `result.json` has the time to open, the speed (1 is real time), the codecs and the decoder. Kodi's own clock is read twice, because a frozen first picture also looks like playback.

An emulator decodes in software. It shows that video gets through, not how smooth it is, and nothing about 4K, HDR or surround sound. That needs a phone.

## Our own Kodi library

`.github/workflows/android-kodi.yml` builds `libkodi.so` for arm64-v8a and x86 (DEC-AND-004) and keeps it as an Actions artifact for 90 days.

- `migration/android/kodi/patch_source.py` applies the iPhone's `kodi-21.3-portrait.patch` from the pinned 1.1 commit to Kodi 21.3's source, leaves out the Apple-only files, and switches two of its Apple-only conditions on for Android.
- `migration/android/kodi/build-kodi-android.sh` builds Kodi's libraries and then the core, with the NDK that Kodi's own releases use (r21e).
- Two shared changes needed an Android version (`EDITS` in `patch_source.py`): the bell's pop-up file is written without `std::ofstream` (first build, run 51480929213: it does not compile with this NDK), and a drag tells the lists how far the finger has moved, which the iPhone does in its own touch code.
- `android_rig.py pages ABI --assets DIR --library libkodi.so` swaps it into the test APK. `result.json` records which library ran (`kodi_library`).

## Findings that shape the Android app

| Finding | Run | What the project does |
| --- | --- | --- |
| Android can restart Kodi's unpacking screen (`Splash`) half way. The restarted one opens Kodi at once, because the unfinished folder already exists, and Kodi dies: "Unable to load settings definitions". | 51470831812 (Android 14), 51468162770 (landscape) | `upright` lets both activities handle every configuration change. The bigger the app, the longer the unpacking, so a real APK needs this too. |
| Android refuses to copy a file's security label onto shared storage. Kodi's Python then stops the whole copy with errno 13. | 51470831812 (Android 11) | The payload corrects one line in Kodi's `shutil.py`. |
| The unpacked app folder is writable, unlike the iPhone's. The skin wrote generated files into it before set-up had copied it, and the copy failed its check. | 51472991379 (Android 14) | `migration/android/bootstrap/android_skin.py` copies the skin from the APK itself. |
| Kodi's window is the screen less the camera strip (1080 x 2195 on the Pixel 5 emulator), not the iPhone's 1080 x 2090. | 51472991379 (Android 11) | `android_screen.py` gives the pages the phone's own height; they are written at first start, before Kodi loads the skin copy. |
| Kodi's version-check add-on starts `lsb_release` on Android. First-run set-up switched the add-on off, it did not stop within 5 s, and Kodi froze while ending it: no log line from any thread afterwards, and JSON-RPC timed out. That the outside program was what hung is likely, not proven. | 51474661336 (Android 14) | The payload leaves `service.xbmc.versioncheck` out. Kodi's manifest marks it optional. |
| Starting a program can hang under the emulator's ARM translation. | 51472991379 (Android 14) | The probe runs those two tests last, with a 20 s limit, and records `STUCK`. |

## Running it

**On GitHub Actions** (the normal way): [.github/workflows/android-rig.yml](../.github/workflows/android-rig.yml) runs on a push to `claude/**` or `feature/**` that touches the rig files, or by hand (`workflow_dispatch`). It runs two emulators, each with a second job (`android11-pages`, `android14-arm64-pages`) for the pages:

| Job | Image | Kodi APK | Screen |
| --- | --- | --- | --- |
| android11-portrait | API 30 google_apis x86 | x86 | Portrait copy |
| android14-arm64-portrait | API 34 google_apis x86_64 | arm64-v8a (run through the image's ARM translation) | Portrait copy |

**Why there is no landscape job.** Stock Kodi in landscape started twice (runs 51465350351 and 51466376635) and then crashed on first start in run 51468162770. Its log shows the order: Android turned the screen to landscape 0.7 s after launch, which restarted Kodi's unpacking screen (`Splash`); the restarted screen opened Kodi while its files were still being unpacked; Kodi could not open `system/settings/settings.xml` and crashed in `CXBMCApp::onNewIntent`. Run 51467127695 failed at the same point and probably for the same reason, but its saved log starts too late to show it. The portrait copy launches upright, so nothing turns. The app is portrait (DEC-AND-001), so the job was removed; `run` without `--portrait` still works by hand. Remember it for tablets and for landscape video: turning during the first unpacking can crash Kodi.

Each job uploads `android-rig-<job>` with the evidence and `emulator.txt`, kept for 7 days. The workflow builds nothing for people and publishes nothing.

**On a computer with the Android SDK and KVM:**

```
export ANDROID_RIG_HOME=~/android-rig
# start a google_apis emulator (not a Play Store image), then:
python3 -B scripts/android_rig.py run x86 --portrait --source .
```

`fetch` and `portrait` also work on their own. `portrait` needs `keytool`, `zipalign` and `apksigner`.

**On a test phone:** steps 1–3 work over USB debugging on a phone with no Kodi installed. Step 4 needs root. Without it, copy the probe by hand or wait for the Android start-up add-on (roadmap A2), which installs from inside Kodi.

## Limits

- The cloud sandbox used so far could not run the emulator: `dl.google.com` was blocked and there was no KVM. That is why the emulator runs on Actions.
- The arm64 job runs the ARM build through Google's translation on an x86_64 image. It shows that the arm64 APK starts and runs Python. It says nothing about speed on a real ARM phone.
- The emulator GPU is SwiftShader (software). Video decoding, HDR, refresh-rate switching and frame drops need a real phone.
- Rig screenshots are evidence files kept in Actions artifacts. They never go into Git (policy §9).

## Host tests

`python3 -B scripts/test_android_rig.py` checks, without an emulator:

- the manifest change, including that another attribute with the same value is left alone
- that every pin is complete
- that the payload replaces Kodi's folders, that only the copy asks for Android, and that the skin is copied from the APK even when the unpacked folder changed
- that the workflow checks out the pinned commit
- that the root copy targets the same Kodi home as the app sees

## The short round: a finger on a film, and Android's own downloads

`android11-film` or `android14-arm64-film` (workflow input `only`; "all" leaves them out). After the first start it does only this:

1. **Film:** taps, two quick taps, a long press and swipes on a test video, then Skip intro marked by hand. The same gestures again with the line for Skip intro taken out of the touch map: they must do the same. The play jobs do this part too, first of all.
2. **After an update:** Kodi is closed, its files are made like an older app's, and its next start must bring the line back. Then a tap, a second tap and the button again.
3. **Downloads:** the open questions of `android_downloads.py` (goes on without Kodi, rename, entry cleared, link gone, phone full). The way to Android is `migration/android/probe/door.py`, for the rig only. Late, because a mistake there can end Kodi.
4. **Our own notices about downloads** (`android_notices.py`, not in the app yet; the rig lays it beside the probe): none while Kodi is in front, one with progress that changes in place, one that ended, a tap that opens Transfers, all gone afterwards. Kodi's restart in step 3 is done as by a tapped notice, and Kodi is asked whether it knows. Ends by itself after 100 seconds; left out when the round is 30 minutes old. `result.json`: `notices`, `notices_say`; pictures `notices.png` and `notices-tapped.png`.
5. **Stop with a slow server** (`scripts/android_slow.py`), last because it may freeze Kodi: after a jump the film's server gives 50 bytes a second, then Stop. Once with the phone's Back button (`PlayerControl(Stop)`, also Kodi's own Stop) and once with the script stop of the 45-second rule (`Player.stop()`, which locks Python). Each first with a fast server, to compare. At most 60 seconds a freeze; Kodi is then ended by force. `result.json`, `slow_stop`, `says`: "closed after ...", "froze longer than the limit" or "not shown" (the server's own list does not prove that Kodi waited at the slow place). Never a fault of the round.

Needs an app that has the line (`navigation.touch`). `result.json`: `film_taps`, `downloads`, `after_an_update`, with the details in `film_seen` and `downloads_say`.
