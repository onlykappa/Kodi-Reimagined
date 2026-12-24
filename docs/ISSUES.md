# Issues

*Reset on 2026-12-21, when Version 1 shipped. Only open issues are listed here. Every older entry, fixed or not, is kept unchanged in the archive: [part 1](archive/ISSUES-HISTORY-1.md), [part 2](archive/ISSUES-HISTORY-2.md), [Windows branch entries](archive/ISSUES-HISTORY-WINDOWS.md).*

Add new issues at the bottom: what happened, the build, how to reproduce it, the cause once known, the fix and how it was retested. Move an issue to **Fixed since Version 1** once it's fixed and checked on a device. Don't delete it.

## Open

### Windows

| ID | Issue | Next step |
| --- | --- | --- |
| WIN-156 | Escape on a title page opened from Search goes to Home instead of back to Search. | Fix the Back path from Search. |
| WIN-157 | Slow first screens: start about 45 s, first search about 15 s, cast about 10 s, Library Movies about 8 s. | Speed pass. |
| WIN-158 | The very first start after a fresh install sometimes closes (about 2 of 11 first starts, `_ssl`). Opening it again works. | An untested start-up stagger exists. Test it, then commit. |
| WIN-159 | P2P: first picture can take over a minute. A full buffer should count as a pending handoff, and stopping after an Elementum `socket.timeout` is not safe yet. | Fix the handoff and the stop path, then a VPN-bound live run. |
| WIN-160 | If an older build is still running in the background (window gone), a new version hands over to it and quits. | Close the old instance, or take over from it, when a newer version starts. |
| WIN-161 | The power menu's Restart doesn't reopen Kodi. The Windows key acts as Back (on Home it opens "Exit Kodi"). | Fix both. |
| WIN-162 | Library > Movies header reads "Kodi iOS Watch Options", and a running download is missing from that list. | Fix the header and the list. |
| WIN-163 | Settings search results spill past the panel. | Clip the results to the panel. |
| WIN-164 | Trackpad scrolling is jumpy: the wheel is mapped to Up/Down, so every trackpad event moves a whole row. | Choose a fix and test on a real trackpad. |
| WIN-165 | Windows Firewall asks again in every new build folder. | A one-time firewall rule needs an administrator prompt and the owner's yes. |
| WIN-166 | On a 3:2 screen, the keyboard and the Audio and Subtitle sheets are not yet confirmed to sit correctly in a fresh install. | Check on Version 1. |
| WIN-167 | The Live page doesn't match the approved round-4 mockup yet. | Build round 4. |
| WIN-168 | AirPlay (experimental): not yet tested with a movie downloaded to the PC, or with several streams in a row. | Test both. |

### iPhone

| ID | Issue | Next step |
| --- | --- | --- |
| IOS-1 | AirPlay: an HEVC 10-bit HDR film fails (the phone player reports -19601). The failure card now shows. | Make an H.264 SDR copy for HDR films and offer "Find another version" on failure. |
| IOS-2 | Stream opening and Continue: the fix is merged but not retested on a phone. | Run the 5-step phone check; measure first and second opens. |
| IOS-3 | Continue: remembered links don't use the speed-fit choice, and the proxy URL is saved instead of the source URL after cache playback. | Fix both. |
| IOS-4 | Own downloads to Drive: not retested on a phone. | Test movie, episode, season, cancel and restart. |
| IOS-5 | A channel or stream could close the app: when the short stream check finds no picture size, it is run a second time on a stream FFmpeg has already cleaned up. Seen on Android with the same code (run 51493682735); not seen on an iPhone. | Take over Android's fix (`migration/android/kodi/patch_source.py`: one check with FFmpeg's limits) at the next iPhone build. |
| IOS-6 | Live may not scroll when the finger starts on a channel card, seen on Android with the same code; not checked on an iPhone. | Owner tries it on the phone; the fix is in the same file. |

### Both

| ID | Issue | Next step |
| --- | --- | --- |
| BOTH-1 | AllDebrid refuses VPN addresses until the VPN is allowed in the AllDebrid account. | Explained in the app. Nothing to fix in the app. |
| BOTH-2 | A show with one huge TMDb season (for example C.I.D., 1,547 episodes) finds no sources by episode code. | Also search by plain episode number. |
| BOTH-3 | Host tests: 68 known failing files, including `test_windows_airplay` (3 tests), `test_own_cache_route` and `test_own_sources` (timing). `check_project` reports 54 known issues. | Clean up: iPhone tests, then Windows, then shared files. |
| BOTH-4 | `main` doesn't have the Version 1 code yet: Windows is on `feature/windows-feel`, iPhone on `claude/airplay-sports-1219`. | iPhone review of shared files, then merge both, with the owner's yes. |
| BOTH-5 | Tapping a channel at the moment the Live page redraws its list (new logos, a new guide) can crash Kodi. Seen once, on the Android 14 rig (run 51508788945). Cause: Kodi's `getSelectedItem` returns the card without holding on to it while `reset` on another thread deletes it; reproduced in stock desktop Kodi 20.5 in under a second. The Version 1.1 `live.py` that iPhone and Windows use has the same code; no crash report from either is linked to it. | Android: a lock in `scripts/android_payload.py` (`CHANNEL`); did not come back in rig run 51511979648. iPhone and Windows: the same lock in `live.py`, with the owner's yes. |
| BOTH-6 | A live channel can freeze when its ads start. Seen on the rig: ABC News Live (Android 12), AWSN (14, 16; slow on 11 in run 51511979648); every one had a "stream change" in the log, no good play had one. Cause: the ads come as new tracks and Kodi reopens its old ones, which get nothing more. Shown in stock desktop Kodi 20.5 with a self-made channel: same tracks play, new tracks lose the whole ad. iPhone and Windows use the same Kodi code, so they probably do it too; not tested on either. | Android: new tracks go on as the playing ones (`patch_source.py`), with an ad-break test in the rig. Retested: that test failed with the old Kodi (run 51523374699) and passed with the fix on Android 11, 12, 14 and 16 (run 51526814575), as did a live and a sports channel. No real ad break was seen in that run. iPhone and Windows: later, by the main team (see Handover). |
| AND-4 | After real ads on AWSN the sound fell behind the picture, 1 s at first and 3 s some 12 s later (Android 11 and 16, run 51530226562, which the rig had passed). Caused by the first fix for BOTH-6: these ads bring their sound twice, and both went into the player. | Only the track from the playlist that is playing goes on, and only one of several (`patch_source.py`, `ContinueTracks`). The code run on three self-made layouts lets one picture and one sound track through. The rig now fails when sound and picture drift apart, and has a channel whose ads bring their sound twice. The new test failed with the first fix on Android 11, 14 and 16 (run 51534720593), as it should. AWSN's ads at 07:29 UTC were made differently: a new picture track and a data track, sound on the old track; the data track is now left out too, and the rig has such an ad. Retested: no drift with the ad that has its sound twice on Android 11, 12, 14 and 16 (run 51538424790); the ad with a data track failed there, as that Kodi was built before its fix. All three kinds of ad play on Android 11, 12, 14 and 16 with the newest Kodi, no sound drift and no "stream change" (run 51542281064). A real ad with it has not been watched. |

### Android

| ID | Issue | Next step |
| --- | --- | --- |
| AND-1 | On Android 14, Play on TV did not open: "[Errno 38] Function not implemented" (rig run 51515274318; 11 and 16 passed). Cause: Android 14's shared storage, where Kodi keeps the profile, refuses `flock`. The same lock guards Drive saves, watched episodes and the sports collection. Fix: Android's lock files go to the app's internal storage (`android_lock.py`), and the Android copy refuses to build with a lock left on shared storage. Host test passes. The iPhone is not affected. | Retested: Play on TV passed on Android 14 (run 51519026460). Drive saves and watched episodes not tried on Android yet. |
| AND-2 | Kodi can crash as a video turns the screen: once on Android 12 (run 51523374699, "Scudo ERROR: invalid chunk state", a double free). Cause: Android's main thread ("the display changed") and Kodi's own thread (the turn) rebuilt the list of screen sizes in the same millisecond. | On phones both now run on Kodi's own thread (`patch_source.py`, search `ApplyDisplayModes`). Retested once: no crash in 56 turns on Android 11, 12, 14 and 16, and only one thread did that work (run 51530226562). Since then four more full runs, up to 51555068538: 340 turns in all without a crash. |
| AND-3 | Play on TV said "No TV found" on Android 11 though the pretend TV was there (runs 51523374699 and 51526814575; there also in a second search right after). It worked on 12, 14 and 16. Likely cause, not proven: the search used 128 threads at once, and on the slow Android 11 emulator the answer came after the 2 seconds allowed. | A lighter search (`android_tv.py`, `find`): one thread knocks on all addresses at once and talks only to those that answer; found the TV on a pretend network on the desktop. Retested: found on Android 11, 12, 14 and 16 in the first search, 6 to 9 s (run 51530226562). |
| AND-5 | After a video every page could show small thin text, and a second, sideways menu lay over Home, until the app was started again. 5 of 15 rig runs (Android 12, 14 and 16; runs 51530226562 to 51542281064). The rig passed them; seen by eye only on 2026-12-24. Cause: the app reloads its skin when its menus are built, and a reload during a video takes the sideways fonts and top menu. All 5 bad runs reloaded sideways, none of the 10 good ones did. | A reload during a video waits until the phone is upright (`patch_source.py`, search `ReloadWhenUpright`). The rig now asks for a reload during a video and looks for sideways fonts. Retested on Android 11, 12, 14 and 16 (run 51550916295): the reload waited, the video played on, the pages looked right. Control: the old Kodi fails the test on Android 11 with the same small text and double menu (run 51550913190). |
| AND-6 | On Android 12 the screen no longer turned for the last two videos (run 51542281064). Cause: a fault in Kodi itself. Its remote-control server (port 9090) deletes a closed connection while the thread that sends out "a video started" may still use it. In that run this thread did nothing more after a connection that opened and closed within 30 ms of such a message. The fault itself is proven: stock desktop Kodi 20.5 crashed in 2 of 2 tries, after 35 and 18 quick connections. The rig makes such connections all the time; on a phone it takes a remote-control app or the like. | The list of connections is locked (`patch_source.py`, search `m_connectionsSection`). The rig now makes quick connections first, and checks at the end that Kodi still sends messages. Its first try (run 51547072118) was too harsh and says nothing: 500 connections a second piled up, and the old Kodi died of having more than 1024 open. At 40 a second (400 in all) the old Kodi stopped sending messages on Android 12 and 14 and then did not turn for a video, as seen here (run 51550913190); on 11 it survived. The new Kodi passed on all four, screen turns included (run 51550916295). |
| AND-7 | Three faults of 1.1 seen in the Android 12 pictures (run 51555068538; owner, 2026-12-24: fix them before the first test app). (a) Settings, Finish setting up: the Debrid services icon was a blank orange tile. Cause: `setup_items.py` gives a full address and the card puts the icons folder in front of it. (b) Premiumize cloud: "Where downloads go" ran into its value, four grey lines and a real account line did not fit, and it said "Signed in" without an account. Cause: fixed label widths; and "Signed in" is what `premiumize_account.line` says while nothing is known. In the app the page is reached only when signed in; the rig opened it directly. (c) Some 50 sentences said iOS, iPhone, Files app or AirDrop. Two were wrong as well: Check for updates offered iPhone files, and the saved log lay in a folder Android does not let people open. | Android copy only: `FIXES` and `WORDS` in `scripts/android_payload.py`, `android_files.py`. The place downloads go stands on the second line; signed out, the page opens the sign-in; the log goes to Download, Kodi Logs. The build stops when a sentence names iOS or an iPhone (`leftovers`). The rig opens the page with a made-up sign-in and looks for the log. Seen right on the rig on Android 11, 12, 14 and 16 (run 51620462900). Left as they are: about 60 sentences about AirPlay (videos prepared for it), and the square corners of the top card on Premiumize cloud, Simkl and Trakt. |
| AND-8 | Kodi closed during Play on TV on Android 14 (run 51620462900; the other nine jobs passed). The emulator's own video decoder (`libcodec2_goldfish_avcdec`) crashed first; that is not ours. As the video closed, Kodi wrote "queueInputBuffer failed" to its log. That message asks for a value it is not given, which ends the app ("format_error: argument not found"). Kodi 21.3's own mistake, so a phone whose decoder stops could meet it too. In run 51538424790 (Android 12) the decoder also crashed, and Kodi lived. | The value is given (`patch_source.py`, `DVDVideoCodecAndroidMediaCodec.cpp`). A scan of all of Kodi's messages found no other one like it in code used on Android. The rig now kills the decoder during a video: Kodi must stay and play again (`decoder_dies`). Retest: pending. |

### Handover: found on Android, for the main team later

The owner (2026-12-24): only Android is worked on for now; iPhone and Windows are not touched, and the main team takes these over later. The iPhone app is not at Version 1.1 yet. Check each one there before and after.

| Issue | Where the Android fix is | iPhone | Windows |
| --- | --- | --- | --- |
| BOTH-6, live freezes at ads | `migration/android/kodi/patch_source.py`, search `ContinueTracks` | Same change in `kodi-21.3-portrait.patch`; needs a new Kodi build | Uses the official Kodi (`migration/windows/foundation.json`): needs an own Kodi build, or a way around it in the app |
| BOTH-5, crash on a tap while Live redraws | `scripts/android_payload.py`, the lock in `CHANNEL` | Same change in `live.py` | Same change in `live.py` |
| IOS-5, crash when a stream has no picture size | `migration/android/kodi/patch_source.py`, search `m_sizeTries` | Same change in the patch | Not looked at |
| IOS-6, Live does not scroll from a card | `migration/android/kodi/patch_source.py`, "Live's channels stand in grids" | Same change in the patch | Not looked at |
| AND-5, sideways fonts and menu after a video | `migration/android/kodi/patch_source.py`, search `ReloadWhenUpright` | Not looked at; the iPhone turns for videos too | Does not turn |
| AND-6, Kodi crashes or stops sending messages | `migration/android/kodi/patch_source.py`, search `m_connectionsSection` | Kodi's own fault, so likely there too; not looked at | Same |
| AND-7, blank Debrid icon; Premiumize cloud text and "Signed in" | `scripts/android_payload.py`, `FIXES` | Same code in `setup_items.py`, `settings_page.py`, `premiumize_cloud_ui.py` | The icon address is shared; its Premiumize page has its own layout, not looked at |
| AND-8, Kodi closes when the video decoder stops | `migration/android/kodi/patch_source.py`, search `queueInputBuffer failed` | Not used there | Not used there |

## Fixed since Version 1

*None yet.*
