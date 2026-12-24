# TV roadmap

*Started 2026-12-24 on branch `claude/tv-version`. Base: Version 1.1 (release `windows-223`, commit `0f9c46fe1274c02e207b62fe4bb7e1534e2f6e3b`).*

**Goal (owner, 2026-12-24):** one interface for as many TVs as possible, not only Android TV, and above all "dpad usability everywhere for remotes".

**The rule for every page:** it works with Up, Down, Left, Right, OK and Back alone. Nothing needs a mouse or touch, focus is never lost, and you can see from the sofa what is selected.

**Evidence so far:** the desktop Kodi rig and an Android TV emulator. **Nothing has run on a real TV.** No app is merged, released or published without the owner's approval.

## In short

- **The biggest problem is seeing what is selected, not reaching it.** On 29 of 61 pages the selected thing only turned a slightly lighter grey. The four round buttons at the top of Home showed nothing at all. Every page now gets a clear outline.
- **Reaching things: 19 of 61 pages had no fault at first, 39 after the first fixes.** The worst were phone pages where the remote was stuck on the first row (Add-on Updates, Customise rows, AI Upscale). These work now; a full new count follows.
- **No Kodi build of our own is needed.** The wide pages run on the unchanged official Kodi 21.3, which exists for 32-bit and 64-bit Android. Most Fire TV devices need the 32-bit one. The official Kodi stops a live channel at some ad breaks; the app now works around that itself (see Risks).
- **One interface covers Android TV, Google TV, older Fire TV, Windows boxes and small PCs.** LG and Apple TV can follow with the same pages. Samsung, Roku and the newest Fire TV sticks cannot run Kodi at all.

## What the owner has asked for

| Date | Request | State |
| --- | --- | --- |
| 2026-12-24 | "a UI for all TVs, so main one being dpad usability everywhere for remotes", base 1.1 | In work |
| 2026-12-24 | "ensure rows pages fit properly instead of it saying "next page"" | Done on the rig: rows end on a real title, full pages grow by themselves, no poster is cut at the edge |
| 2026-12-24 | Android TV first ("we can focus andriod tv next, thats fine"), Roku later (DEC-TV-002) | Roku has its own section below; nothing is built for it |
| 2026-12-24 | "finish android tv first then make the apple tv file" (DEC-TV-005) | Android TV: every page passes with only a remote on the desktop; the emulator run is the last step. The Apple TV file is made by `scripts/tv_apple.py`, unsigned, and has never run on an Apple TV |
| Standing (DEC-AND-002) | Debrid, Live TV and Sports before P2P | P2P is not in the TV version yet and counts as in development |
| Standing (DEC-AND-003, 005, 006) | No Back button on the screen where the device has its own | Done. The X on six small windows is gone too |

## The remote audit

Desktop Kodi rig, 2026-12-24, Version 1.1 before any TV change, 61 pages, arrow keys, OK and Back only. "Reached" means the walker (`scripts/tv_walk.py`) selected it with the remote.

| Page | Works | Where it goes wrong | State |
| --- | --- | --- | --- |
| Home, Movies, TV | All tabs, buttons, Play, Info and rows, about 200 presses a page | Selection invisible on the round buttons, weak on tabs and posters. "Next page" at the end of every row. Last poster cut off. Back at the top level does nothing | First three fixed; Back open |
| Full list (See all) | Every poster | Hole where the first poster belongs, focus starts on it. "Next page". Selected poster only 4 % bigger | Fixed |
| Film page | All | Its X lay on top of Play and the titles. Selected people and trailers had no outline | Fixed |
| Show page | All seasons and episodes, about 200 presses | Without a Download button, Right from Play went nowhere and the star could not be reached. Several rows looked selected at once (my first outline). **Going down to the episodes threw the page to its end, with the selected episode out of sight.** On a slow start the page was swapped for one season with no way up | Fixed (see Failures). To pass a long season, hold Down |
| Library, Library Manager (3 views), Library Status, Notifications | All | Faint selection, except on Library itself | Fixed, re-test |
| Live | All | The selected tab looked like any other. Focus starts on an unseen stop, which draws a ring around the title | Tabs fixed; the start is open |
| Live, Sports view | All 113 controls | None left | Fine |
| Channel editor | All; two Backs, one per page | The third row was half and the fourth wholly under the screen, and nothing scrolled | Fixed: rows move into view |
| Bell of a show, sports reminder, message window, title in the library, playlist, end of the first start | All | Drawn for a phone 2090 high: partly or wholly under the screen | Fixed: they stand in the middle, made smaller where needed. Looked at mostly without real contents |
| Sports | All | "Tap to see them all" | Fixed: "Press OK to see them all", as everywhere |
| Leagues, Upcoming, Live now, League selection | All | The "unreached" ones are empty cells, seen on pictures | Fine |
| Search | Letters, results, tabs | Up from the search box went to Home, not to the Search tab | Fixed |
| Settings, Settings search | All | None found | Re-test |
| Settings sections (Player, System, skin settings), How it works | All | Faint selection. A gap at the top where the Back arrow was | Fixed |
| Kodi's own settings | All | None found | Fine |
| Files, add-ons, system information, event log | All. Add-ons needs two Backs, one per level | Faint selection | Fixed, re-test |
| Accounts, sign-in pages, profiles, playlist, watch history | All | "Open link" opened a browser a TV has not got | Fixed: a QR code to scan with the code under it, on every sign-in page and both key pages (DEC-TV-006). Real codes from Real-Debrid, AllDebrid, TorBox, Trakt and Simkl were shown and scanned on the desktop rig; nobody signed in. Google Drive: see "Google Drive on a TV" |
| Drive accounts, AI Upscale, Add-on Updates, Customise rows, Favourites import | All, since the fix | **Dead ends.** The phone's rows had no Up or Down, so the remote was stuck on the first one | Fixed: missing directions are worked out from where things are on the page |
| Favourites (empty), AI Upscale, Drive accounts, file browser, change log | Back works | Nothing selected when the page opens, or a hidden button | Fixed: something on the screen is always selected. The file browser and change log are to be re-tested |
| First start (Welcome, Set up Kodi) | All, on the rig and on the emulators | "Windows may ask to let Kodi use the network" | Fixed |
| Exit menu, More sign-ins (Real-Debrid, Premiumize, subtitle key) | All; Back leads home | "Open key page" and "Paste key" need a browser. Key pages now have one button, Enter key, and three steps for a phone or computer | Fixed |
| Tracks, picture, message, library item, AI Upscale copy, Play on TV (small windows) | All | They opened with their X selected, so the first OK closed them | X removed; the first real choice is selected |
| On-screen keyboard | All keys; Back closes it | It opened on "done", far from the letters | Fixed: it opens on G. Its heading says what to type where the page gives one ("Your Premiumize key"). Tried on every page where something is typed: search, settings search, add-ons, files, downloads, channels, area, playlist, both keys, favourites import. Search of add-ons asked twice after Back: fixed. Voice search: open |
| Player | Pause, 10 s back and forward, time bar, picture, speed, audio, subtitles, info. Back closes one thing at a time | The controls hid after 3 s, also while moving through them. Up jumped ten minutes. An arrow at the top left. | Fixed, with a clip of my own. The next-episode and "Still watching?" cards work by remote (the app's own cards, opened over that clip). Free live channels open, play and lead back. Not tested: a real next episode, and debrid streams, which need an account |

"Check by hand" is meant literally: the walker has reported things as unreachable before that could be reached (see Failures).

## Platforms

| Platform | Can it run? | How | Limits |
| --- | --- | --- | --- |
| **Android TV, Google TV** (first target) | Yes | Official Kodi 21.3 APK plus our pages | Google wants a 64-bit version next to 32-bit in its store from August 2026. We ship both |
| **Fire TV, Android models** | Yes | Same APK, 32-bit | 1 to 2.5 GB of memory, so speed needs a real device |
| **Fire TV, Vega OS models** (4K Select 2025, HD 2026, 4K 3rd generation 2026) | **No** | They do not run Android apps | None of our work can change this |
| **Windows boxes, small PCs** | Yes | The Windows edition of 1.1 with the TV keymap and pages | Smallest step after Android TV |
| **LG (webOS)** | Later | Kodi publishes packages for LG: 21.0 and 22 release candidates, but no 21.3 | Developer Mode, which reportedly has to be renewed every 50 hours. Our pages must first be tested on Kodi 22 |
| **Apple TV** | File can be made | `scripts/tv_apple.py`: official Kodi 21.3 for tvOS with our pages; no Mac needed to make it | Untested on a real box. A tool on a PC or Mac signs and installs it. With a free Apple ID it reportedly stops after 7 days |
| **Roku** | **Not Kodi** | See the next section | A separate app, or AirPlay |
| **Samsung (Tizen)** | **No** | Kodi has no version for it | An external box or stick is the answer |

From 30 September 2026 Android also asks for verified developers, so far only in four countries and in take-part stores; worldwide in 2027. TVs are not mentioned. Watch it, since it could affect sideloading.

## Google Drive on a TV

On a PC and a phone, Google's page opens in the browser of the same device and comes back to it. A TV has no browser, so Drive could not be signed in at all.
The TV version now uses Google's own sign-in for TVs (a code at google.com/device, <https://developers.google.com/identity/protocols/oauth2/limited-input-device>), which allows
the same limited Drive access as today. Tested with made-up answers only.

The owner added it on 2026-12-24: a client of the kind "TVs and Limited Input devices" in the Google Cloud project that the phone app uses, stored in the private builds repository as
variable `GOOGLE_TV_CLIENT_ID` and secret `GOOGLE_TV_CLIENT_SECRET`. A build without them says that Drive is not set up. The Library's films and shows are read from Drive
("Kodi Downloads"), so they come to the TV with this sign-in. Whether Google shows a TV client the files that the phone's client made has to be seen with the owner's account;
it should, inside one project. Watch history comes with Trakt or Simkl. Favourites that were imported from a list stay on the device they were imported on.

## Apple TV: the file and its limits

`python3 -B scripts/tv_apple.py --deb KODI.deb --source BASE --output NEW_FOLDER` makes `Kodi-Reimagined-AppleTV-unsigned.ipa` (about 470 MB) from the official Kodi 21.3 for tvOS. It needs no
Mac, holds no account, and is private like every test app (DEC-AND-009): not in Git, not published.

| | |
| --- | --- |
| Same as on Android TV | Every page, the advert relay for live channels, no "Next page", Home as chosen |
| Different | The skin's two generated files are ready-made, because an app may not change its own folder there; the Siri remote gets the keys of the other remotes; the exit page has no "Close"; Kodi's 3D screensavers and two small games are left out; no picture row on the Apple TV's own Home (that part needs a second signature) |
| Tested | Only an imitation on the desktop: the same files in a folder that cannot be written to, with an empty profile. First start, a second start, Quit and nine pages by remote pass |
| **Never tested** | A real Apple TV: whether it starts, the Siri remote, video, sound, HDR, memory |
| Installing | A signing tool on a computer (Sideloadly, for example) signs it with an Apple ID and sends it over the network. Sideloadly says it has tested Apple TV only from a Mac |
| How long it runs | 7 days with a free Apple ID, then sign again; a year with a paid developer account |
| Known risk | tvOS keeps Kodi's data in a cache folder and may empty it when storage is low: sign-ins and settings would be gone |

## Test apps

`scripts/tv_package.py` makes the Android TV app from the files the emulator tests, without the rig's probe, signed with the owner's test key: `arm64-v8a`, and `armeabi-v7a` for the many TV sticks
that run 32-bit apps only. The owner asked for it and for the Apple TV file on 2026-12-24. Both are made in the private repository `kodi-reimagined-builds` (branch `claude/tv-version`) as private
downloads of a workflow run. The app has Kodi's own id, so an installed Kodi has to be removed first.

## Roku, a later option

The owner cares about Roku devices, so this is the honest picture. **Kodi and our pages cannot run on a Roku.**

What Roku's own documentation says:

- Apps are written in Roku's own language, BrightScript. A newer kit also takes TypeScript. The pages read mention no way for ordinary developers to run native code, and Kodi is native code with Python add-ons.
- One app can be sideloaded at a time; a second one replaces the first. A beta app takes up to 20 testers and exists for 120 days.
- A store app has to be certified, again after every code update. It may not hold "nested content or applications", so add-ons are out.
- Video is the good news: MKV and MP4 with H.264 and HEVC, with Dolby Digital sound. DTS is only passed on to a receiver. AV1 only in one kind of stream (DASH). Subtitles inside an MKV are not mentioned.

| Option | What you get | What is lost | Effort |
| --- | --- | --- | --- |
| **a. A small Roku app as a screen** for a Kodi Reimagined that runs at home on a PC or Android box | Our pages and remote on the Roku; the box does debrid, Live TV and the add-ons | Works only while the box is on. Some sound and subtitles need converting on the box. Sideloading or 120-day betas; the store is doubtful | Large: a new app and a new service on the box |
| **b. Everything rewritten for Roku** | No box needed | All add-ons and P2P. Debrid and Live TV would have to be built again, and pass Roku's certification | Very large, and it may be refused |
| **c. AirPlay from the iPhone app** | Films from the phone on a Roku that supports AirPlay (most 4K models) | The phone is the remote; no pages on the TV | Smallest. It may already work: **not tested** |

Recommended when Roku's turn comes: try **c** first, since it costs one evening with a Roku, then decide about **a**. [TV-DESIGN.md](TV-DESIGN.md) keeps the design apart from the Kodi code so a Roku app could copy it.

## How it is built

- `scripts/tv_payload.py` takes the wide pages of 1.1, applies the TV changes and puts them on the official Kodi.
- `migration/tv/ui/apply.py` holds every page change. It stops the build when 1.1 changes underneath it.
- `migration/tv/keymaps/remote.xml` is the remote. `migration/tv/service/` fills a new profile and lets long lists grow.
- `scripts/tv_walk.py` is the key-only walker, `scripts/tv_rig.py` and `.github/workflows/tv-rig.yml` run it on Android TV 9 and 14 emulators.
- The phone track's own Kodi build (touch scrolling, turning the screen for videos) is not used, so none of it can act on a TV.
- **Shared files edited:** one line in `scripts/check_project.py`, which now knows `tv-rig.yml`.

## Home and navigation: the owner's choice

Three options were drawn on 2026-12-24 (mockups, sent to the owner in the session; they hold film posters, so they are not in Git):

- **A. Keep the row at the top.** Today's 1.1 look with a clear outline and posters that fit. Built and running on the rig.
- **B. The selected title fills the top.** The same row at the top, but whatever is selected shows its picture and story. Bigger posters and text.
- **C. A menu at the left** that opens with Left, as on many TV apps.

**The owner chose C** on 2026-12-24 (DEC-TV-004), with six whole posters beside the open menu. It is built in `migration/tv/ui/menu.py` and runs on Home, Movies, TV, Live, Library and Search in the desktop rig and on both Android TV emulators. Not yet seen on a real TV.

- Refresh and Exit were round buttons in the old top row. The approved picture does not show them, so they are not in the menu. Back on Home still leaves the app.
- With the menu open, the sixth poster ends 24 pixels from the right edge. A TV that cuts off its edges may trim it while the menu is open.

## Phases

| Phase | Done when | Evidence needed | Size |
| --- | --- | --- | --- |
| **1. Audit and rig** | Every page is in the table with nothing left on "check by hand". The emulator walks every page by itself and fails on lost focus, unreachable controls or a wrong Back | Desktop rig and both emulators | Mostly done |
| **2. Remote everywhere** | All "open" rows above are fixed. Keyboard, sign-in with a code on the phone and TV wording are done | Walker green on every page, pictures looked at | Medium: the Live, Sports and Customise pages are the bulk |
| **3. The look** ([rules](TV-DESIGN.md)) | The menu at the left (the owner's choice, C) is on every main page. Text readable at 3 m, nothing in the outer 5 % | Owner's choice, then pictures | Depends on the choice |
| **4. Player and streams** | Seek, pause, subtitles, audio and next episode by remote. Debrid, Live TV and Sports start | Free legal channels and own clips on the emulator | Medium, and the least known part |
| **5. Real TVs** | An installable test APK runs on the owner's Android TV or Fire TV, including a cheap one | **The owner's TV**, photos and log | Unknown until the first try |
| **6. More TVs** | Windows boxes, then LG and Apple TV | One real device each | Later |

Phases 1 and 2 do not wait for anyone. Phase 3 waits for the owner's choice and phase 5 for a real TV.

## Risks

- **Live channels stop at some ad breaks (BOTH-6): solved in the app, not yet seen on a real TV.** Cause: the advert comes with other track numbers, and the official Kodi goes on waiting for the old ones. The phone's own Kodi has a fix, but not for the 32-bit ARM of most Fire TV devices. The TV version therefore passes live channels through a small relay inside the app (`migration/tv/service/live_steady.py`), which gives the advert the show's track numbers and leaves out its extra tracks. Evidence, desktop rig, official Kodi 21.3, three test channels made here (`scripts/tv_ads.py`): without the relay picture and clock stop at the advert; with it they go on. About 50 real free channels opened as fast with it as without. Not covered: encrypted channels (Kodi reads those itself), and sports streams that already go through their own relay. The emulator run now does the same test.
- **Speed on cheap TVs.** Our Home holds many rows. An emulator says nothing about a stick with 1 GB of memory. This is the largest unknown.
- **Joining the branches.** The phone and TV tracks change the same base in different places. The TV changes stay in their own files for that reason.
- **Kodi 22.** LG has no 21.3 package, so LG means testing on Kodi 22.
- **Bluetooth keyboards.** Back on a remote and Backspace on a keyboard are the same key to Kodi. In the on-screen keyboard it now closes; letters are deleted with the delete key on the screen.

## Failures and corrections

| Date | What went wrong | Cause and fix |
| --- | --- | --- |
| 2026-12-24 | I reported that Home's tabs could not be reached by remote. **That was wrong** | I read only the last of several navigation rules in the page. The live test showed that Up reaches them. The unneeded fix was removed |
| 2026-12-24 | The walker reported controls as unreachable that could be reached | It read the selection too early and stopped at places it did not know. Fixed; doubtful pages are checked by hand |
| 2026-12-24 | Run 51506245976, Android TV 14: "adbd is not root" | That emulator gives no root access. The rig no longer needs it |
| 2026-12-24 | Run 51506245976, Android TV 9: "Getting Kodi ready" stayed at 81 % on Home, Movies, TV, Library, Search and Settings | My rig force-closed the Welcome page and then measured the cover behind it. The app was not stuck. The rig now goes through the first start with the remote |
| 2026-12-24 | Run 51511831574: both emulators stopped at the Welcome page | My script pressed "Return"; on the remote that key is "OK". Fixed, with a test for the key names |
| 2026-12-24 | Run 51513093713: both emulators stopped on "Set up Kodi" | My script only pressed Down; "Skip for now" is to the Left. Fixed |
| 2026-12-24 | Run 51513093713, Android TV 14: "Kodi Windows initialization failed: OSError at file_lock.py" | **A real fault.** Android 14 refuses file locks in the shared storage where Kodi keeps its data, so the background workers never started. Lock files now live in the app's own storage. The next run has to show it |
| 2026-12-24 | Found by reading: the search for sports sources would crash on a TV | My switch to the wide pages also chose a Windows-only lock. Fixed; not yet tried with a real game |
| 2026-12-24 | Run 51515100635, Android TV 14: the emulator refused the test computer | It booted before the computer had made its key. The key now comes first |
| 2026-12-24 | The TV app offered the PC's update ("Update available", Android 9 emulator, run 51519116208): the Windows installer | The PC's updater came along with the wide pages. The TV version has its own now, which says that it does not update itself yet. TV updates need TV releases first |
| 2026-12-24 | Back from a show put you at the top of Home, not on the poster you came from | Kodi fills the row again on return and cannot select it while it is empty. The watcher now waits up to 4 s for that row and selects it (3 tests) |
| 2026-12-24 | "Restart" on the Exit card would do nothing on Android | Kodi leaves that command out there. Removed from the card |
| 2026-12-24 | Run 51519116208, Android 14: copying a file to the emulator failed, so the app was not tested | The emulator's shared storage was not there yet. The rig waits for it now |
| 2026-12-24 | Live opened with nothing selected | Its script selects the old arrow, which the TV version hides. The watcher now moves on from hidden buttons too, and Live starts on its first tab |
| 2026-12-24 | Open: X buttons on six small windows (tracks, picture, notice, library item, upscale copy, Play on TV) | They can be reached and OK closes the window, but a remote has Back. Some of these windows have nothing else to select, so taking the X away needs care |
| 2026-12-24 | Run 51517893758: the app was not built | I had saved the list of starting places in a folder that is only made later, and had not run the full build before pushing. Fixed; the full build now comes before every push |
| 2026-12-24 | My outline showed on several rows at once | Kodi draws a row's last place as selected even when you are elsewhere. The outline now asks whether the row is in use |
| 2026-12-24 | Desktop Kodi crashed about every second start on a fresh profile, with and without the TV changes | In Kodi's clean-up after a script, with this computer's Python 3.13. Android's Kodi has 3.11. The rig was rebuilt with 3.11 and has not crashed since |
| 2026-12-24 | Back from a title sometimes chose the first poster of the row, not the one you left. My earlier note that this was fixed was too hopeful | The watcher did not know Home, and remembered only the row, not the place in it. It now knows both; tests added; seen working in the desktop rig |
| 2026-12-24 | While building the menu: Up and Down did nothing in it, Live's scroll bar ran through "Edit", and a title of three lines ran into the next heading | Kodi does not find the next item for groups in a list; the bar was moved twice; the row was too low. All fixed in `menu.py` |
| 2026-12-24 | Commit 90aacdcd: on the TV page the selection could land on Movies' Play button, which is out of sight. The walker found it, after the push | 1.1 keeps the other tabs drawn out of sight so that they open fast, and my watcher counted those as on the screen. Only the shown tab counts now; test added |
| 2026-12-24 | Run 51529738092 (c45bdec3, the menu): Android TV 9 and 14 passed on all 12 pages with 60 presses a page, so the long pages were walked only in part. Pictures looked at: the menu is as on the desktop. Titles that are not out yet were dark red italics | The title add-on paints them. They are plain white on the TV version now; checked in the desktop rig |
| 2026-12-24 | A live channel took 20 s to open through the new relay, and the whole screen stood still meanwhile | Kodi's screen thread asked the relay what the address was, while the page that was closing held Python and waited for the screen. The relay runs in Python too. The app now tells Kodi what it is, so Kodi does not ask; 5 to 6 s now, most of it Kodi reading the channel's ten qualities |
| 2026-12-24 | Channels with a short address (Plex, Samsung) went past the relay | It looked for ".m3u8" in the address. It now takes every live address, and sends Kodi on to the address itself when no playlist answers |
| 2026-12-24 | Back from a channel led to "For you" at the top of Live, whatever tab you came from | The page always opened on its first tab. It now returns to the tab and the channel. The outline of a channel also went round its name; it now fits the card, white as on every picture |
| 2026-12-24 | The desktop rig froze every video after 8 s, also without adverts | It had no sound device, so Kodi's sound never drained. It has a silent one now. Video results from before that do not count |
| 2026-12-24 | The small next-episode card (shown while the player's controls are up) had nothing selected, and Cancel could not be reached | The watcher waited 4 s for a row to fill, of the card's 20 s. It now switches at once there. Outlines round buttons on seven pages had square corners; now round |
| 2026-12-24 | When a channel's first source was dead, the app waited 12 to 16 s before the next one, and Kodi's own "Playback failed" window lay over it for 10 s and took the remote's keys | Kodi says no after half a second, but tells an app only that playback "stopped". The app now listens for that, closes Kodi's window and goes on at once: 16.5 s became 0.8 s (desktop rig, own test address). With every source dead its own "Try again" card is there in 2 s |
| 2026-12-24 | On a show page the selected episode was out of sight from the first Down. My walker had written it down ("hardly changed"), and I had not read that line | The rows below the episodes are not drawn while the title is selected, so the episodes were the last thing to select, and Kodi scrolls to the end for the last thing. Something unseen comes last now. The walker looks twice and counts a selection nobody can see as a fault, on the emulators too |
| 2026-12-24 | After a slow start a show opened as a bare list of season 1: Up did nothing, no Play, no other season | 1.1 swaps the page when no episodes came within 2 s, which is a rescue for fast PCs. It now waits while Kodi says it is still loading (up to 40 s). The bare page itself also works now: Kodi gives a list that stands directly in a scrolling page its neighbours as Up and Down, so it has a group around it, and a Seasons button opens the season menu |
| 2026-12-24 | About 25 small windows stood partly or wholly under the edge of the screen, and the channel editor did not scroll to its lower rows. The walker called them reachable, because Kodi selects things nobody can see | 1.1 draws them for a phone and never fitted them to a wide screen. They are fitted now, the build stops when a button would lie below a window's last line, and a selection nobody can see counts as a fault |
| 2026-12-24 | Run 51638521897 (0146816e): everything passed on Android TV 9 and 14, the free channel too, except one new strict finding on both: on the TV tab a press landed on something nobody can see | Home, Movies and TV each keep a list one point large behind the big picture, and it could be selected. It cannot now |
| 2026-12-24 | The strict walker found the selected row invisible on the Add-ons page, and three rows and Check Now of Add-on Updates under the edge of the screen | A row inside a group of its own was not outlined; a list drawn for a phone 2090 high. Both fixed |
| 2026-12-24 | Four pages seemed broken that were not: no visible selection, a Back arrow | My checker had restarted one of its two Kodis from an old copy of the app. It starts the right one now; the pages passed when repeated |
| 2026-12-24 | On the desktop Kodi itself ended twice in the middle of a page ("length_error") | **Cause found, remedy not proven.** Kodi 21.3 keeps all labels in one list; a script that asks for a new label can make it move in memory while the screen thread reads it, and any add-on can do that. A heavy load brought the same crash back, and the dumps point at that list. The TV version now makes room in it once at the start (`tv_room.py`). Under the load 4 of 5 runs with it passed; the fifth crashed, probably because that load asks for more labels than there was room for. Later rounds crashed neither with nor without it, so they decide nothing |
| 2026-12-24 | Run 51660142854 (e95e26fc): Android TV 9 passed, Quit included (ended after 8 s). Android TV 14 froze on the first start: the set-up page began to load, normally under a second, and the app stayed silent for the 14 s until the test gave up | **Open, not seen again.** Cause unknown; it may be the same fault as the crash above. Run 51663864015 (7230f0eb, with room for labels) passed on Android TV 9 and 14: first start, 12 pages, a free channel, Quit twice, no Python errors. Nine fresh first starts on the desktop went to Home. That is too few to call a rare freeze gone; the rig now records every thread when it happens |
| 2026-12-24 | The test apps were made and signed in the private repository, but GitHub had no room left there for downloads of workflow runs, and a Claude session may not make releases | The workflow "1.1 TV beta test" there makes the Apple TV and Android TV files from 7230f0eb. Only the owner's "Re-run all jobs" releases them, as "1.1 Apple TV beta test" and "1.1 Android TV beta test"; Claude must not press it |
| 2026-12-24 | Quit never ended Kodi: its window went, the program stayed for good. Found on the desktop while hunting for the crash above; 1.1 has the same threads | Seven helper threads of 1.1 (pictures, sports, the Drive cache) and the TV's own channel helper waited for ever, and Kodi waits for them. They end with Kodi now: 9 seconds at most on the desktop, and the emulator run presses Quit and checks it |
| 2026-12-24 | Run 51644847112 (b2ea58b7): **passed on Android TV 9 and 14**, with every selection in sight | Before the Quit fix below; the next run has it |
| 2026-12-24 | Run 51650235027 (3370e59c): passed on Android TV 9 and 14 with both fixes, but its Quit check was too weak: Kodi's window was gone after 1.2 s, its program still ran at that moment | The check stopped looking there, so it proved nothing about the end. It now waits until the program has ended and opens Kodi again |
| 2026-12-24 | Run 51655542894 (d2054eee): all pages passed, the strict Quit check failed on Android TV 9 and 14. My words "Quit really ends Kodi" held on the desktop only | One background picture request held Kodi 5 seconds, and after "Application stopped" the program still stayed; Android 14 froze it half way. On Android the program is now ended 4.5 seconds after Kodi says that it quits, when its settings are saved (`tv_quit.py`). The rig quits twice, early and at the end, and opens Kodi again each time |
| 2026-12-24 | Apple TV, tried on the desktop: after Welcome a black page stayed for ever | 1.1 opens Home while its own sheet is still on top, and Kodi refuses that; elsewhere a reload brought Home later. It asks again once the sheet is gone: Home is there 5 seconds after Welcome, on every TV |
| 2026-12-24 | Three pages still had a Back arrow on the screen, and "How it works" spoke of the phone | Arrow removed, sentences reworded, and the build stops when such a sentence comes back |
| 2026-12-24 | Apple TV, tried on the desktop from a folder that cannot be written to: the first start waited a minute for two files the skin wanted to make | They are put in ready-made. The first page is there after about 10 seconds |
| 2026-12-24 | Every face under Starring and Crew was cut flat at the top and bottom | Kodi cut the circle to the portrait's tall shape. A round mask lies on it now, as on the posters |
| 2026-12-24 | Pages and messages still spoke of an iPhone, the PC, AirDrop or a tap | Reworded; the build stops when such a sentence comes back |
| 2026-12-24 | Three sign-in faults found when the owner asked about the login pages; the row above said they were fixed, and that was wrong | The two Trakt pages still said "Open link opens trakt.tv/activate". TMDb Helper's Trakt sign-in kept a plain box whose text ran into its bar: the phone's build replaces it, the wide one never did. Google Drive's page took the selection back to Cancel every second. All fixed; the TV build now stops on sentences with "paste" or "this phone" |
| 2026-12-24 | Run 51676599767 (a7f762ce): Android TV 9 and 14 passed: first start, 12 pages, the QR sign-in pages of four services with real codes, a free channel, Quit twice, no Python errors | The owner made the Google client for TVs; the private build asked Google for a code and Google knew the client (run 51679084575). Nobody has signed in to Drive with it, so whether the Library's files show is still open. The beta 3 files are made and checked there and wait for the owner's press |
| 2026-12-24 | Run 51626697582 (dcd2e6c7): Android TV 9 and 14 passed on 12 pages; the four advert tests behave as on the desktop, with a freeze only when the app's relay is left out. The step with the free channel failed on both | My test's keys: Live opened where it had been left, and the test expected the top. It finds the tabs itself now |

## Sources

- Apple TV signing: <https://sideloadly.io/changelog> (tested on a Mac only), <https://kodi.wiki/view/HOW-TO:Install_Kodi_on_Apple_TV_4_and_5_(HD_and_4K)> (free account: every 7 days)
- Fire TV devices, memory and systems: <https://developer.amazon.com/docs/device-specs/device-specifications-fire-tv-streaming-media-player.html>
- 64-bit rule: <https://android-developers.googleblog.com/2025/08/64-bit-app-compatibility-for-google-tv-android-tv.html>
- Developer verification: <https://developer.android.com/developer-verification>
- Roku: [languages](https://developer.roku.com/docs/developer-program/getting-started/architecture/dev-environment.md), [sideloading](https://developer.roku.com/docs/developer-program/getting-started/developer-setup.md), [beta apps](https://developer.roku.com/docs/developer-program/publishing/channel-publishing-guide.md), [certification](https://developer.roku.com/docs/developer-program/certification/certification.md), [video formats](https://developer.roku.com/dev/docs/media), [TypeScript kit](https://forum.developer.roku.com/t/rsg-2-0-sdk-faqs/11453), [AirPlay models](https://support.roku.com/article/screen-mirror-your-apple-device-with-airplay)
- TV design (safe margins, focus, Back): <https://developer.android.com/design/ui/tv>
- Kodi for LG: <https://mirrors.kodi.tv/releases/webos/>, for Apple TV: <https://mirrors.kodi.tv/releases/darwin/tvos/>
- The 50 hours (LG) and 7 days (Apple) come from forums and guides, not from LG or Apple.
