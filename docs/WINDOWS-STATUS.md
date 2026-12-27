# Windows edition: full status (read this first)

Branch `feature/windows-desktop`, draft PR #102. One page for the owner, the coder and the tester. Last updated 2026-12-13 with the PC results for package **#119** (tester run up to T172, `from-pc.md`) and the coder's fixes after it (ISSUE-WIN-100, -101; not yet in a package).
Detail lives in `docs/ISSUES.md` (one entry per problem, ISSUE-WIN-n, newest at the bottom), `docs/DECISIONS.md` (DEC-WIN-001 to 004), `migration/windows/README.md` and the mockups in `migration/windows/mockups/`.

## How to read the status
| Mark | Meaning |
|---|---|
| **PROVEN** | Seen working on the owner's PC (tester report, owner photo or log) |
| **BUILT** | In the package, checked only on the Linux rig or by unit tests. Not proven. |
| **UNTESTED** | Exists in the app, nobody has reported on it from the PC |
| **BROKEN** | Reported failing on the PC, with the ISSUE it is tracked in |
| **NO** | Not supported on Windows by design (`capabilities.py`, DEC-WIN-003) |

"PROVEN" needs PC evidence. Rig screenshots and passing unit tests never count (APPLE-UI-POLICY section 9). If you are not sure, it is UNTESTED.

## Who does what
- **Owner**: decides, approves mockups, tests on their own PC.
- **Coder**: edits Windows-side files (`migration/windows/**`, `scripts/windows_*`, `scripts/test_windows_*`, `docs/ISSUES.md`); a shared iPhone file only for a clearly phone-safe fix, guarded (`sys.platform.startswith('win')`) and flagged. Never merges to main, never releases, never signs.
- **Tester** (a separate Claude session on the PC, or the owner): installs a package, checks it, reports in `from-pc.md` on the orphan branch `windows-test-comms`. No screenshots, logs or accounts in Git.
- A new page needs an owner-approved mockup before code.

## Get and test a build
1. Start a package: `gh api -X POST repos/onlykappa/Kodi-Ios/actions/workflows/windows-package.yml/dispatches -f ref=feature/windows-desktop` (workflow "Windows portable test package"; run number = package number). A new run cancels one still running.
2. Download the artifact `kodi-reimagined-windows-portable-zip` from the run page (GitHub sign-in; artifacts last 7 days). Unzip twice into an empty folder, run `kodi.exe`, "More info > Run anyway" (unsigned). `Kodi-Reimagined-Setup` is the installer, only for testing an install.
3. Logs: Settings > Tools and help > Export diagnostic log. Useful lines: `Kodi Windows trail`, `show page`, `skin includes`, `library watch`, `Library artwork`, `genre pictures`, `pointer nudge`, `airplay spike`, `windows download`, `exit`, `timing`. Debug logging is off by default.
4. Current package: **#119**. Each package contains everything before it.

## Package #119: ready, what it holds
Built green (run 49039892589, commit 6606510). Contains everything since #114: build the skin views early so show pages fill; Up and the wheel never reach the tab pills; rows reach the screen edge; right click uses the poster under the pointer; pointer nudge after Search reloads; library artwork watch (posters for downloaded titles); Audio and Subtitles buttons open the board 9 sheets; AirPlay spike packed for Python 3.11 and 3.8; Search genre pictures at once for 7 of 12 genres; fuller exit and trail logging. None of it is proven until the PC says so.

## Test checklist for #119 (short version; the full list is WINDOWS-TEST-LIST.md)
Mark each PASS/FAIL with a log line if it fails.
1. First launch, Skip for now: Home hero and rows appear, no empty Home.
2. Normal launch: time to hero and rows.
3. Home mouse: hover follows the pointer; left click opens the title.
4. Right click on a poster that is not highlighted opens that poster's menu.
5. Wheel on Home, Movies, TV scrolls and never selects a tab pill; rightmost poster is clickable.
6. Open a show from Home: chips and episodes fill (NCIS, Naruto, Star Wars: Visions).
7. Open a show from Search; Back returns to Search.
8. Search: type, wait for results, leave the pointer on a poster, results highlight follows it.
9. Search genre tiles show pictures at once (7 of 12); note the other 5.
10. Play a title: start time, buffering (note AV1 or H.264).
11. Player: gear icon visible; Audio and Subtitles buttons open the new sheets; sheet actions work with a real video.
12. Volume bar fades after muting.
13. Press Download on a title; then open Downloaded Movies and wait a minute: posters present?
14. Play a Drive-stored title: opens fast, no buffering.
15. P2P: play a torrent source through Elementum.
16. Tools > AirPlay test with an AirPlay TV on the network.
17. Close Kodi and time it (target under 15 s).
18. Wheel and click on Providers (stops at row 2?), Library hub, Add-ons, File manager, Event log, Information, Favourites, Profiles.
19. Trakt sign-in Backspace; header gear and Search clicks.
20. Installer and Check for updates (needs a newer package).
After the run: Export diagnostic log.

## Status by area

### Install, start-up, exit
| Item | Status | Notes |
|---|---|---|
| Portable zip runs, build id in the log ("Installed build: N") | PROVEN | |
| Installer (`Kodi-Reimagined-Setup`) | UNTESTED | built by CI; nobody has reported installing it on the PC |
| In-app "Check for updates" (updates in place) | UNTESTED | `updater.py`; needs a newer package to update to |
| First launch: loading screen, setup sheet, no empty Home | PROVEN | ISSUE-WIN-64, -69; #95 first launch passed |
| First launch after "Skip for now": hero and rows present | BUILT | reload moved behind the loading screen (ISSUE-WIN-75); #95 PASS, recheck on #119 |
| Normal launch is instant | BROKEN | hero at about 4 s, rows about 5 s; about 1.6 s is Kodi itself before our service runs, cause not found (open item 1) |
| Close time under 15 s | BUILT (#119 not timed) | exit guard now 6 s (ISSUE-WIN-90); #105 measured 21 s |
| Skin views built before the first library window opens | BUILT | ISSUE-WIN-95; this was why show pages broke (skin reloaded under them) |
| Windows 200 % scaling (2880 x 1920 tester PC) | UNTESTED beyond layout looking right | |
| Code signing / SmartScreen warning | NO | unsigned test build; options discussed, nothing set up |

### Mouse, pointer, scrolling (all pages)
| Item | Status | Notes |
|---|---|---|
| Hover highlight follows the pointer (Home rows, Movies, TV) | BROKEN/BUILT | works on movement; stays on the old item when the pointer does not move (touchpad tap, reloaded grid). ISSUE-WIN-92, -94 |
| Right click opens the menu of the poster under the pointer | BUILT | Home, Videos, Library hub, Search use Kodi's own right click now (ISSUE-WIN-92); a tap without movement needs two right clicks |
| Left click on poster tiles | rightmost poster PROVEN (T022 recheck, #119); other | reported "sometimes does nothing until hovered" (ISSUE-WIN-43, #105 note); rightmost poster could not be hit, rows now reach the screen edge (ISSUE-WIN-95) |
| Search results: highlight under the pointer after a reload | BUILT | pointer nudge works (log lines seen); the highlight effect itself not rechecked |
| Mouse wheel on Home, Movies, TV | PROVEN scrolls; BUILT no longer selects the tab pills | ISSUE-WIN-45, -95. The wheel is mapped to Up/Down; Up no longer leaves the page for the pills (Home key or a click does) |
| Wheel on Settings | PROVEN | #105 |
| Wheel on Providers | BROKEN (#119 still) | list stays on row 2 (needs the slot properties from the PC) |
| Wheel on Search, Library hub, show pages, Add-ons, File manager, Event log, Information, Downloaded pages, Favourites, Profiles, Drive accounts | UNTESTED | |
| Wheel in a video = volume | PROVEN | #105 (the muted volume bar then stayed on screen; fix BUILT, ISSUE-WIN-90) |
| Arrow keys on Home, Movies, TV (no wrap at the ends) | PROVEN | #105 |
| Up never dead-ends on a hidden hero button | BUILT | ISSUE-WIN-93, -95 |
| Header (Settings gear, Search tab) clicks | PROVEN working (#119): the earlier failures were the tester's chat window over Kodi (N4 closed) | sometimes ignored; `trail` log lines added to explain it (ISSUE-WIN-90 follow-up) |
| Click opens a folder in File manager, Backspace goes up | BUILT | keymap `FileManager` (ISSUE-WIN-90) |
| Scrollbars (Home slim bar, lists) | PROVEN on Home | other pages UNTESTED |

### Home, Movies, TV, Library, Search
| Item | Status | Notes |
|---|---|---|
| Home hero and rows (from the listing cache) | PROVEN | row cache answers in about 16 ms |
| Long-press / right-click menu content | PROVEN (board 07 menu) | ISSUE-WIN-28/29/47 |
| Library hub page (sectioned list) | PROVEN opens Movies, TV Shows, Favourites, Sports (T135); one wheel tick drops focus until a click | ISSUE-WIN-37, -39 |
| Downloaded Movies / Shows page | BROKEN | cards with no posters; the poster job was never started on Windows (ISSUE-WIN-96), fixed in #116+ (BUILT); needs a TMDb key in TMDb Helper |
| Library status page (desktop) | BUILT | compared with board 2 (ISSUE-WIN-80), no PC check |
| Favourites page (stretched phone page) | UNTESTED | manager pages not redrawn |
| Search: typing, results, first search about 10 s | PROVEN | typing PASS (#94); results timing still slow |
| Search genre tiles with pictures | BUILT (7 of 12) | 7 genres get a picture at once from the shipped lists (ISSUE-WIN-99); the live lookup for the other 5 never returns, cause unknown |
| Search keyboard: Esc cancels | BROKEN | does not close; Cancel does |
| Live TV, Sports (Windows adapters) | UNTESTED | |
| Notifications / Library activity / Queue pages | Notifications PROVEN opens (T138); a running download shows no percent or bar (T102 FAIL) | |

### Title pages
| Item | Status | Notes |
|---|---|---|
| Movie details page (board 1 to 3) | PROVEN (layout) | ISSUE-WIN-48, -50 |
| Show page: chips and episodes appear | BROKEN (#119: they appear but slowly: 32 s cold, 15-20 s later; TMDb Helper builds a 200-episode season in 19.7 s; `show_warm` BUILT after #119, ISSUE-WIN-101) | episodes missing on NCIS, Naruto, Star Wars: Visions in #105/#114; skin reload under the page was the cause in the #114 log; fix BUILT (ISSUE-WIN-95), retest on #119. The "show page state" log line is now written every 10 s |
| Back from a show page keeps the TV page | PROVEN, but #119 N1: Back first lands on a raw "TMDb Helper" menu; one kodi.exe crash (0xc0000409) 25 s after two Backs on a loading show page (T169, ISSUE-WIN-101) | |
| Quality picker, "How would you like to get it" card | UNTESTED recently | ISSUE-WIN-55 |
| Season sheets (quality, ready, episodes, menu), chips white with menu open | BUILT | chips fix (ISSUE-WIN-90); FAIL on #90, not rechecked |
| Cast, crew, More Like This, trailers (Details) | PROVEN stepped wheel | collection lookup logs a harmless error |
| Watched/Favourite/Source buttons | UNTESTED on the PC | |

### Playback
| Item | Status | Notes |
|---|---|---|
| Back / Esc in a full-screen video stops it | BUILT after #119 | #119: it left the video playing in the background (T097 FAIL); keymap hot fix retested by the tester on the PC, in the repo now (ISSUE-WIN-101) |
| Play a link through the app's own source search (own_play, debrid link) | PROVEN plays | a test episode played; start took about 12 s (5 s to find the link) |
| Slow start / "Buffering" with an AV1 file | BROKEN | Kodi decodes AV1 in software (log "timeout waiting for buffer"). Try Microsoft's AV1 Video Extension; the app does not yet prefer H.264 on the PC (ISSUE-WIN-97) |
| Drive-stored ("downloaded") title opens instantly | BROKEN | measured #119: a front-moov MP4 (Ava) opens in about 5 s with one read; the iPhone-prepared fragmented MP4 episodes and an MKV take 32-40 s (Kodi reads the file at 50+ offsets over Drive). A Windows converter writing a plain MP4 with the index at the front (ffmpeg `-c copy -movflags +faststart`) is needed; not built |
| **P2P streaming (Elementum, torrents)** | daemon PROVEN to start; firewall rules exist (T116, T121); a public-domain film streamed and seeked, about 22 s tap to picture (T117-T119), not shown to be the torrent path; cleanup untested | the Elementum daemon starts and listens on the PC (log), but no torrent stream has been tested; no router port map (UPnP "no router found") |
| Debrid streaming (AllDebrid, TorBox) | UNTESTED for playback | sign-in PROVEN, cached-link playback not reported |
| Google Drive playback | UNTESTED | |
| Resume points, Continue Watching, Up Next, Still watching | UNTESTED | |
| Player controls (desktop layout), seek bar, back, 10 s skips | PROVEN layout | |
| Gear icon (Video settings) | see #119 report; own Video settings sheet BUILT after #119 (ISSUE-WIN-84) | tester could not find it in #105; layout puts it left of the speed icon; `trail` logs "player controls visible ... 7124" |
| Video settings sheet (F8), Saturation | PROVEN opens, saturation steps | #105; the +/- steppers with Left/Right fixed in BUILT (ISSUE-WIN-90) |
| Audio and Subtitle sheets (board 9) from the player buttons | PROVEN opens (#119); Audio sheet ignores Back and Esc (focus on the volume slider), NOT fixed | #118/#119 route the buttons to them; Download and apply = the app's own subtitle download |
| Playback speed sheet | UNTESTED | phone sheet, no Windows board |
| Subtitle delay, audio delay, volume slider in the new sheets | BUILT | |
| Hardware decoding of H.264/HEVC | UNTESTED | |
| Volume bar fades after muting | BUILT | ISSUE-WIN-90 |

### Downloads and the library
| Item | Status | Notes |
|---|---|---|
| **Own downloads** (search, quality card, queue, Drive upload) | PROVEN: AllDebrid to Drive copy finished (T113) and uploads show speed and time left (T141); "Running now" in Notifications showed no percent (T102) | no download attempt has ever been in a PC log; the log will show "windows download: own route ..." |
| Download from the movie page, from the get-it card, from the context menu | UNTESTED | guarded Windows route in `ios_watch_dialog.windows_download` |
| Elementum's own downloads | UNTESTED | |
| Download queue / history / problems pages | Library status PROVEN lists working downloads with progress (T139); download sheet Pause / Cancel / Delete were off screen (T103-T108 FAIL), fit placement BUILT after #119 (ISSUE-WIN-102); Transfers page has no pause / cancel | |
| Convert / prepare downloads (ffmpeg) | NO | DEC-WIN-003 says unsupported; DEC-WIN-004 allows bundling ffmpeg later, not done |
| AI Upscale | NO | removed from the Windows rows (capability `preparation_conversion`) |
| Downloaded library refresh when a download finishes | BUILT | library watch started on Windows (ISSUE-WIN-96) |
| Poster art for downloaded titles | BUILT; grey boxes on new Drive titles until the page had been open 15 s: the tester's background prefetch worked on the PC (log "Library posters fetched ahead") but is a diff to the shared iPhone `service.py`, NOT applied yet | needs a TMDb key; log "TMDb key found|missing" |
| Notifications when the app is closed | NO | |

### Accounts, providers, profiles
| Item | Status | Notes |
|---|---|---|
| Accounts page (board) | PROVEN | |
| AllDebrid sign-in sheet; Backspace stays on Accounts | PROVEN | ISSUE-WIN-70 |
| Trakt sign-in sheet; Backspace | BROKEN | lands on Settings (the sheet is script.trakt's own dialog); needs a log around the key press |
| TorBox, TMDb, Google Drive sign-in | UNTESTED end to end | sheets built; Drive account rows and "Save downloads to" untested |
| Providers page (tiles, rows, Check all) | PROVEN | list scrolling BROKEN (stops at row 2); "TO" initials white on white BROKEN |
| Provider detail page | BUILT | centred column; #96 PASS for layout |
| Profiles page | PROVEN | "Add Profile" opens Kodi's old form |
| Profile settings form (board 7) | NO restyle | Kodi's own dialog code; flat card only |
| Setup checklist sheet | PROVEN | |

### Settings and Kodi's own windows
| Item | Status | Notes |
|---|---|---|
| Settings home, Tools and help | PROVEN | |
| Player, System, Skin, Interface, Media, Services settings (black page, one card, switches) | BUILT | ISSUE-WIN-87; rig only |
| Small dialogs (Yes/No, OK, progress) with buttons under the text | BUILT | no red destructive button (Kodi gives no hint) |
| Add-on settings dialog (board 8) | BUILT as flat card only | chips layout not built |
| Add-on information (board 10) | NOT BUILT | crashed the Linux rig while loading; check with a real add-on on the PC |
| Add-ons window | PROVEN lists, sub-folders, Back | root rows and update count BUILT |
| File manager, Event log, Information | BUILT | File manager PASS #96; Event log and Information chips unseen |
| Keyboard dialog (PC keyboard typing) | PROVEN | |

### AirPlay and casting
| Item | Status | Notes |
|---|---|---|
| **AirPlay sending** (Play on TV, like the phone) | NO natively | Kodi has no AirPlay sender; spike BUILT: Tools > "AirPlay test" (pyatv for Kodi's Python 3.11 and 3.8). First PC try failed with an ImportError (wrong Python version packed); fixed in #118, retest needs an AirPlay TV on the same network |
| AirPlay receiving (iPhone sends to Kodi) | UNTESTED | Kodi's own Services > AirPlay; needs Bonjour and a firewall allowance |
| Chromecast / Google Cast / DLNA sending | NO | not started |

### Diagnostics and tooling
| Item | Status | Notes |
|---|---|---|
| Diagnostic log export, build and commit in the log | PROVEN | |
| `trail` log (window and focus changes), genre, exit, show page, pointer nudge lines | BUILT | |
| Debug logging | off | the tester can switch it on if a plugin call must be seen |

## Open work, in the owner's order
0. **Show-page speed (owner: MAJOR)**: `show_warm` (BUILT, unmeasured) must bring episodes to 1-2 s; measure on the next package. Also open from #119: Home key on Movies/TV tabs (script BUILT), wheel on Drama/genre tiles (focus rescue BUILT), AirPlay test needs a rebuild of the compiled part (T157), download progress not shown (T102), Audio sheet Back.
1. **Instant launch**: find what Kodi does between loading Home and starting its first plugin (about 1.6 s), then load rows in parallel and refresh visible rows first.
2. **Show pages** retest (#119) with the new skin-build timing; **right click, wheel and Up** retest.
3. **Downloads**: run one on the PC and read the "windows download" lines; then Elementum/P2P and debrid playback tests.
4. **Playback speed for Drive titles and AV1**: install the AV1 extension; decide whether to prefer H.264 on the PC.
5. **AirPlay sending**: retest the spike; if it works, mockup of Play on TV for Windows, then build it with the phone's converter.
6. **Genre tiles** (5 genres) and why the live lookup never returns; **Providers list** scroll; **Trakt Backspace**; **header clicks**.
7. Boards not matched: Profile settings form, Add-on information, red destructive button, 68 px rows, Favourites desktop page.

## Test lists
The last full lists are in the conversation history and in `from-pc.md`. For a new package the minimum pass is: first launch and Skip; Home mouse and wheel and Up; right click on a poster that is not highlighted; open a show from Home and from Search; play a title and open the Audio and Subtitles sheets; press Download once; open Downloaded Movies and wait a minute; Search with the pointer left on a poster; close Kodi and time it; Tools > AirPlay test if an AirPlay TV is on the network.

## Rules that keep biting
- Run `cd scripts; for t in test_windows_*.py; do python3 -B $t; done` before every push. The package probe also runs the real install, which the unit tests do not. No `__pycache__` in the tree (the package audit rejects it).
- Dispatching a package cancels one that is still running.
- Never put private data in Git or chat. Never merge, release or sign without the owner.
