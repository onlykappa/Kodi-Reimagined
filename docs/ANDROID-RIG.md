# Android rig

The Android rig runs official Kodi 21.3 for Android in a throwaway emulator and tries this project's shared Version 1.1 source inside it.

**Evidence class: Android emulator rig.** An emulator is not a phone. It has no real GPU, no hardware video decoder, no VPN app and no touch feel. A rig pass never proves phone behaviour (AGENTS.md).

The plan this rig serves is in [ANDROID-ROADMAP.md](ANDROID-ROADMAP.md).

## What it does

`scripts/android_rig.py run ABI [--portrait] --source DIR` takes these steps:

1. **Fetch.** Downloads the pinned official APK named in [migration/android/foundation.json](../migration/android/foundation.json) and checks it against the SHA-256 recorded there. The hashes were checked against Kodi's published ones. `mirrors.kodi.tv` can redirect to mirrors a sandbox blocks; `mirrors.dotsrc.org/kodi` is the fallback.
2. **Portrait copy** (only with `--portrait`). Stock Kodi locks both activities to `sensorLandscape`. The rig rewrites those two values in the compiled manifest to `sensorPortrait`. The file stays the same length and nothing else moves. It then re-signs the APK with a throwaway key that is valid for 30 days. The copy is for the rig only and is never given to anyone.
3. **Install and first start.** Installs on a device with no Kodi, starts Kodi's `Splash` activity and waits until Kodi's JSON-RPC (port 9090, carried over `adb forward`) answers. It then times the start and takes `first-start.png`. The rig checks that the Kodi process appears. A start that Android loses is sent again and recorded as `*_launch_retries` in `result.json`; a Kodi that starts and then dies fails the run.
4. **Copy in the probe.** Copies `migration/android/probe` (as `script.kodi.android.probe`) and the pinned commit's `migration/bundled-bootstrap` (as `service.kodi.ios.bootstrap`) into Kodi's home.
   - Android 11 and later refuse `adb push` into `Android/data/org.xbmc.kodi` (run 51465350351: "Permission denied" on API 30 and 34).
   - The rig therefore runs `adb root`, copies into the same folder below the storage layer (`/data/media/0/Android/data/...`), and gives the files the owner of the folder Kodi made.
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

## Running it

**On GitHub Actions** (the normal way): [.github/workflows/android-rig.yml](../.github/workflows/android-rig.yml) runs on a push to `claude/**` or `feature/**` that touches the rig files, or by hand (`workflow_dispatch`). It runs two emulators:

| Job | Image | Kodi APK | Screen |
| --- | --- | --- | --- |
| android11-portrait | API 30 google_apis x86 | x86 | Portrait copy |
| android14-arm64-portrait | API 34 google_apis x86_64 | arm64-v8a (run through the image's ARM translation) | Portrait copy |

**Why there is no landscape job.** Stock Kodi in landscape started twice (runs 51465350351 and 51466376635) and then crashed on first start in run 51468162770. Its log shows the order: Android turned the screen to landscape 0.7 s after launch, which restarted Kodi's unpacking screen (`Splash`); the restarted screen opened Kodi while its files were still being unpacked; Kodi could not open `system/settings/settings.xml` and crashed in `CXBMCApp::onNewIntent`. Run 51467127695 failed at the same point and probably for the same reason, but its saved log starts too late to show it. The portrait copy launches upright, so nothing turns. The app is portrait (DEC-AND-001), so the job was removed; `run` without `--portrait` still works by hand. Remember it for tablets and for landscape video: turning during the first unpacking can crash Kodi.

Each job uploads `android-rig-<job>` with the evidence and `emulator.txt`, kept for 7 days. The workflow builds nothing for people and publishes nothing.

**On a computer with the Android SDK and KVM:**

```
export ANDROID_RIG_HOME=~/android-rig
git worktree add /tmp/kodi-base 0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b
# start a google_apis emulator (not a Play Store image), then:
python3 -B scripts/android_rig.py run x86 --portrait --source /tmp/kodi-base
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
- that the workflow checks out the pinned commit
- that the root copy targets the same Kodi home as the app sees
