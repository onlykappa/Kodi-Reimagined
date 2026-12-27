# Windows PC test list (package #119)

Tick each as PASS, FAIL or SKIP. For a FAIL note the page and what you did, then export the diagnostic log (Tools and help). Nothing here is proven until it is ticked from the PC. Context and status are in WINDOWS-STATUS.md.

## A. Install, start, exit

- [ ] T001 Unzip the portable zip twice into an empty folder; kodi.exe starts (More info > Run anyway)
- [ ] T002 Log shows 'Installed build: 119'
- [ ] T003 Run Kodi-Reimagined-Setup installer on a clean folder; app starts from the Start menu shortcut
- [ ] T004 Uninstall leaves no broken shortcut
- [ ] T005 First launch: loading screen shows, then setup sheet
- [ ] T006 Setup sheet: Skip for now leaves Home with hero and rows (no empty Home)
- [ ] T007 Setup sheet: finishing it each step works (accounts, Drive, providers)
- [ ] T008 Second launch: no setup sheet again
- [ ] T009 Time from double-click to hero (seconds)
- [ ] T010 Time from double-click to all rows (seconds)
- [ ] T011 Launch with no internet: Home still shows cached rows
- [ ] T012 Launch at Windows 100%, 150% and 200% scaling: layout not cut off
- [ ] T013 Resize the window; maximise; fullscreen toggle (F11 or Alt+Enter)
- [ ] T014 Close with the X button: time to fully exit (target under 15 s)
- [ ] T015 Close from the Exit card: time to fully exit
- [ ] T016 After exit, no kodi.exe left in Task Manager
- [ ] T017 Check for updates: shows current build; (with a newer package) updates in place
- [ ] T018 Export diagnostic log works and the file opens

## B. Mouse and keyboard on Home, Movies, TV

- [ ] T019 Hover highlights the poster under the pointer on each page
- [ ] T020 Move pointer fast across a row: highlight keeps up
- [ ] T021 Left click on a poster opens its page
- [ ] T022 Left click on the first, middle and rightmost poster of a row
- [ ] T023 Right click on a highlighted poster opens its menu
- [ ] T024 Right click on a NOT highlighted poster opens that poster's menu, not the old one
- [ ] T025 Right click on empty space does nothing bad
- [ ] T026 Wheel scrolls rows down and up on Home
- [ ] T027 Wheel never highlights a tab pill (Home, Movies, TV)
- [ ] T028 Wheel at top of page stays on page
- [ ] T029 Wheel at bottom of page stops cleanly
- [ ] T030 Click a tab pill (Home/Movies/TV/Search/Library) switches page
- [ ] T031 Arrow keys move through rows; no wrap at the ends
- [ ] T032 Up from first row goes to hero Play; Up from hero stays
- [ ] T033 Home key jumps to the top; Esc/Backspace goes back sensibly
- [ ] T034 Enter plays/open on the highlighted item
- [ ] T035 Header Settings gear click opens Settings every time (try 10 times)
- [ ] T036 Header Search click opens Search every time
- [ ] T037 Touchpad tap without moving: select and right click work
- [ ] T038 Slim scrollbar on Home draws and follows the wheel
- [ ] T039 Hero buttons: Play, More info, favourite all clickable
- [ ] T040 Hero changes/rotates without freezing input

## C. Search

- [ ] T041 Open Search; keyboard focus is in the search box
- [ ] T042 Type a title; results appear (time it)
- [ ] T043 Results highlight follows the pointer after the list reloads
- [ ] T044 Click a movie result opens the movie page
- [ ] T045 Click a show result opens the show page; episodes fill
- [ ] T046 Back from a result returns to Search with the text kept
- [ ] T047 Esc closes the keyboard/search (known broken: record result)
- [ ] T048 Cancel button closes it
- [ ] T049 Genre tiles: pictures show at once for 7 of 12; note which 5 stay blank
- [ ] T050 Click a genre tile opens that genre list
- [ ] T051 Wheel scrolls results and genre tiles
- [ ] T052 Search with no result shows an empty message
- [ ] T053 Search for a show and a movie with accents or symbols

## D. Movie page

- [ ] T054 Open a movie from Home: poster, title, details present
- [ ] T055 Play button starts playback
- [ ] T056 Watched, Favourite, Source buttons respond to click
- [ ] T057 Trailer plays
- [ ] T058 Cast row scrolls with wheel; click a cast member
- [ ] T059 More Like This row scrolls and opens a title
- [ ] T060 Quality picker opens and closes
- [ ] T061 'How would you like to get it' card opens
- [ ] T062 Download button on the movie page (see section I)
- [ ] T063 Back returns to the page you came from

## E. Show page

- [ ] T064 Open NCIS from Home: chips and episodes appear
- [ ] T065 Open Naruto: episodes appear
- [ ] T066 Open Star Wars: Visions: episodes appear
- [ ] T067 Open a show from Search; from Movies/TV page; from Favourites
- [ ] T068 Season chips switch seasons; white chips with a menu open
- [ ] T069 Season sheet: quality, ready, episodes, menu
- [ ] T070 Click an episode plays it
- [ ] T071 Episode right click menu
- [ ] T072 Mark watched / unwatched an episode and a season
- [ ] T073 Wheel scrolls episodes; never selects a chip by scrolling
- [ ] T074 Click on the rightmost items of the page works
- [ ] T075 Back keeps the TV page and position
- [ ] T076 Log 'show page state' line present after 10 s

## F. Playback

- [ ] T077 Play a debrid (AllDebrid/TorBox) title: start time
- [ ] T078 Play an H.264 file; play an AV1 file: note stutter/buffering
- [ ] T079 Play an HEVC file
- [ ] T080 Play a Google Drive stored title: opens fast, no buffering
- [ ] T081 Play a downloaded (local) file
- [ ] T082 Pause, resume, seek by click on the bar, seek with arrows
- [ ] T083 10 s skip buttons
- [ ] T084 Space = pause, F = fullscreen, Esc/Backspace = back
- [ ] T085 Wheel in video changes volume; M mutes
- [ ] T086 Volume bar disappears after muting (2.5 s)
- [ ] T087 Controls hide after a few seconds and return on mouse move
- [ ] T088 Gear icon (Video settings) visible; opens sheet
- [ ] T089 Video settings: saturation, brightness, contrast steppers with mouse and Left/Right
- [ ] T090 Audio button opens the new Audio sheet: stream, delay, volume slider
- [ ] T091 Subtitles button opens the new Subtitles sheet: switch, stream, delay
- [ ] T092 Subtitles 'Download and apply' fetches and shows a subtitle
- [ ] T093 Playback speed sheet (no board yet)
- [ ] T094 Resume point: stop midway, play again resumes
- [ ] T095 Continue Watching row updates after stopping
- [ ] T096 Next episode / Up Next appears at the end
- [ ] T097 Stop returns to the page you started from
- [ ] T098 Hardware decoding on (check log) for H.264 and HEVC
- [ ] T099 Play with multiple monitors / move window across monitors

## G. Downloads

- [ ] T100 Press Download on a movie: sheet/quality card appears
- [ ] T101 Pick a quality: download starts (log 'windows download')
- [ ] T102 Download queue page shows the item and progress
- [ ] T103 Download finishes; file appears in the chosen place
- [ ] T104 Cancel a download
- [ ] T105 Pause/resume a download
- [ ] T106 Download an episode and a whole season
- [ ] T107 Failed download shows a clear problem message
- [ ] T108 Downloads history and problems pages open
- [ ] T109 Downloaded Movies page: posters show (needs TMDb key)
- [ ] T110 Downloaded Shows page: posters show
- [ ] T111 Open a downloaded title and play it
- [ ] T112 Delete a downloaded title
- [ ] T113 Save downloads to Google Drive: upload completes
- [ ] T114 Disk space low message
- [ ] T115 Elementum's own download of a torrent

## H. P2P (Elementum) streaming

- [ ] T116 Elementum add-on is enabled and the daemon is running (log)
- [ ] T117 Pick a torrent source for a movie and play it
- [ ] T118 Time to first frame and any buffering
- [ ] T119 Pause and seek in a torrent stream
- [ ] T120 Stop: temporary data is cleaned up
- [ ] T121 Windows Firewall prompt for Elementum: allow and retry
- [ ] T122 Stream with a slow/no seeders title: error message is clear

## I. Accounts, providers, Drive, Trakt, TMDb

- [ ] T123 Accounts page opens; every row clickable by mouse
- [ ] T124 AllDebrid sign-in sheet; Backspace stays on Accounts
- [ ] T125 TorBox sign-in end to end
- [ ] T126 Trakt sign-in; Backspace lands where? (known issue)
- [ ] T127 TMDb key entry and 'TMDb key found' in log
- [ ] T128 Google Drive sign-in; Drive accounts page; add and remove an account
- [ ] T129 Providers page: wheel scrolls past row 2
- [ ] T130 Providers: Check all; open a provider detail page
- [ ] T131 Provider tile 'TO' initials readable
- [ ] T132 Profiles page: switch profile; Add Profile form
- [ ] T133 Profile settings form usable with mouse and keyboard
- [ ] T134 Setup checklist sheet

## J. Library, Favourites, activity

- [ ] T135 Library hub page opens; wheel and click on each section
- [ ] T136 Library status page
- [ ] T137 Favourites page: wheel, click, remove a favourite
- [ ] T138 Notifications page
- [ ] T139 Library activity / Queue page
- [ ] T140 Live TV and Sports pages open without errors
- [ ] T141 Activity pill/sheet shows a running download

## K. Settings and Kodi's own windows

- [ ] T142 Settings home: wheel and click every tile
- [ ] T143 Tools and help page
- [ ] T144 Player, System, Skin, Interface, Media, Services settings: black page, one card
- [ ] T145 Switch toggles work with click and Enter
- [ ] T146 Slider rows adjust with mouse and arrows
- [ ] T147 Small dialogs (Yes/No, OK): buttons under text, both work
- [ ] T148 Volume/progress dialogs look right
- [ ] T149 Add-ons window: root rows, sub-folders, Back, update count
- [ ] T150 Add-on settings dialog
- [ ] T151 Add-on information page (crashed the rig: check carefully)
- [ ] T152 File manager: click folder, Backspace up, copy a file between panes
- [ ] T153 Event log opens and scrolls
- [ ] T154 Information page chips visible (not clipped)
- [ ] T155 Keyboard dialog: type with PC keyboard, Enter confirms
- [ ] T156 Context menu is opaque and readable on every page

## L. AirPlay and casting

- [ ] T157 Tools > AirPlay test opens with no ImportError
- [ ] T158 Scan finds your AirPlay TV/speaker on Wi-Fi
- [ ] T159 PIN pairing works and is remembered after restart
- [ ] T160 Play the sample stream on the TV
- [ ] T161 Play a local file on the TV (seek, pause, stop)
- [ ] T162 Stop returns control to the PC
- [ ] T163 Settings > Services > AirPlay: iPhone can send to Kodi
- [ ] T164 Windows Firewall / Bonjour prompts

## M. Stability, logs, misc

- [ ] T165 Leave Kodi open 1 hour idle: still responsive
- [ ] T166 Open and back out of 20 pages quickly: no freeze
- [ ] T167 Watch memory in Task Manager over a long session
- [ ] T168 Log has 'trail', 'skin includes', 'library watch', 'Library artwork', 'genre pictures', 'pointer nudge' lines
- [ ] T169 No crash dialogs at any point; if one, note the page
- [ ] T170 Unplug network mid-playback: message and recovery
- [ ] T171 Sleep/wake the PC while Kodi is open
- [ ] T172 Windows 10 and Windows 11 if both available
