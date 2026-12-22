# Windows Home UI — first landscape iteration

Owner request: apply the current application UI, not the generic Fuse file browser.
This checkpoint adapts Home only. It is a real Kodi skin render, not a browser
mockup, installer, or feature-parity claim. Windows runtime rendering remains pending.

## Design and implementation

Windows-only generator: migration/windows/ui/home.py. Installer/stager:
scripts/windows_apply_ui.py. Existing portrait.py is imported unchanged for palette,
image/label/glyph helpers, capsule buttons, surface masks, and texture generation.
Existing Inter fonts and the approved black/surface/white/grey/two-blue palette
are retained. There is no native Liquid Glass claim; surfaces are Kodi textures.

Home keeps the artwork-led hero, title/genre/year/rating, Play and Info capsules,
Continue Watching cards with progress, Popular Movies posters, notification/account
buttons and shared tab identities/order. The compact floating tab treatment is
moved to a single top capsule for desktop. Font names are Windows-specific: a
1920x1080 desktop canvas needs smaller sizes than the 1080x2090 phone safe-area
canvas. This preserves Inter and text hierarchy without shrinking the entire
portrait screen. Cards, hero and rows are laid out independently for landscape.
The page scrolls vertically while the header remains visible.

The default generator emits shared watch and TMDb Helper routes. Fixture routes
require explicit --fixture; no account, streaming, provider or download backend
is reimplemented. The small preview add-on only publishes supplied test metadata
and forwards item selection to the existing title-details route. Preview progress
and metadata are fixtures. Runtime artwork and screenshots stay outside Git.

The stager refuses a destination inside the checkout, backs up the staged Home,
and writes only the isolated skin's 1080i Home/font definitions and Windows fade.
Its portrait folder is unchanged. Fuse's existing separate top-menu overlay is
excluded on Home in this copy to prevent two simultaneous navigation headers.

## Render findings and fixes

- First render showed Fuse's old date/navigation overlay on top of Windows Home.
  Root cause: the overlay is a separate auto-visible dialog, not part of Home.xml.
  Exclude it on Home in the Windows skin copy; rerender confirms one header.
- Initial rig metadata reused one backdrop for all Continue Watching entries.
  Fixed the external fixture bindings; titles now have separate backdrops.
- No-content hero actions are hidden until metadata exists; the page offers a
  browse prompt. Native focus and remote-error behavior for this state need a
  further acceptance pass with the real backend.

Inspected actual Linux Kodi 21.3 captures at 1920x1080 and 1280x720 using supplied
movie metadata and downloaded TMDb artwork. Embedded Kodi reports hero Interstellar,
three Continue Watching entries and five Popular Movies entries. Arrow navigation
reaches the poster row and scrolls the page. The captured fixture titles and labels
fit at both sizes. Maximum-length labels, localized layouts, DPI, actual Windows
rendering and live account-backed data remain pending before acceptance.

## Test scope

New Windows tests cover explicit fixture isolation/default real routes, unique
control IDs and valid focus destinations, idempotent staging, preserving the
portrait file and preserving the original staged Home. Existing UI guidance and
project scanner are required. A first attempt to run the entire legacy portrait
suite was interrupted by the test wrapper's 120-second limit; this is not a
passing full portrait regression result. The selected original XML-generation
smoke and the other relevant UI suites are recorded in the progress checkpoint.

## Try it in the existing rig

Use an already prepared generated application skin outside this checkout:

`python3 -B scripts/windows_apply_ui.py --skin /path/to/rig/home/.kodi/addons/skin.arctic.fuse.3`

Optional rig-only metadata: `--fixture /outside/repo/fixtures.json`. Each item
contains title, year, tmdb, poster and optionally genre, mpaa, plot, backdrop.
Paths point to runtime artwork outside Git. Enable the generated preview add-on
in the isolated profile, reload the skin and open Home. Omit --fixture to use the
shared real content routes.

Other navigation destinations still use their existing routes and layouts. Live,
Library status, Search, title details and account dialogs have not been adapted
or accepted for Windows by this change. This is the first Home visual iteration,
not a complete Windows skin distribution. All source changes stay Windows-only.

## Final checkpoint

CI run 48412731219 passes on Windows and Linux: 322 checks per OS (the existing
319 plus three Windows UI staging tests), and Linux project scanner. This is host
staging/fixture evidence, not Windows Kodi rendering. The native-runtime job is
not run by this pull-request event and its earlier integration blockers remain.

Additional real rig empty-data check at 720p: hero count is zero; Kodi reports
both Play (4001) and Info (4002) invisible. Screenshot inspected: browse prompt
shown with the same navigation/header. Metadata restored afterwards. This verifies
rendering and hidden actions, not empty-state focus or remote-provider failure.


## Library Status in landscape (interim column) — 2026-12-10

Cause of "XML File for Window is missing": every custom page (Library Status, Settings, Search and the rest) is generated only into the skin's `portrait` resolution folder, along with its `p_*` fonts. Kodi in landscape reads `1080i`.

`migration/windows/ui/column.py` (Windows only, shared generators and portrait folder unchanged) copies a generated page into `1080i` inside one group centred on the 1920x1080 canvas at the page's own 1080-unit width, over a black full-canvas backdrop, and appends the `p_*` fonts to the landscape `Font.xml`. Control IDs and geometry are the shared page's, so the shared script that moves and sizes controls by absolute number (for example the summary-bar segments, relative to their group) keeps working without edits. Nothing is scaled or stretched.

This is an **interim placement, not a desktop design**: the page is a phone-width column. A two-column layout comes later if the owner wants it. Page list: `column.PAGES` (Library Status only for now). `scripts/windows_apply_ui.py` runs it after Home.

Evidence: fixture only (`test_windows_ui.py` `DesktopColumn`: ids preserved, one centred group, fonts added, portrait file untouched, idempotent). **Rig render and visual inspection: pending** (policy section 7 step 5); the item sheet `IOSLibraryItem.xml` is not placed yet because it is laid out for the 2090-unit portrait height.

## Page 1: title details (landscape) — 2026-12-10

Owner's order of work: title details, then the stream/download choice, Library Status, Home rows, Library page, Sports page; one at a time, each rendered and checked before the next.

**Before:** opening a title in landscape showed Fuse's stock Video info dialog, which has no opaque background, so its text lay over the Home page behind it and overlapped (Linux rig, 1920x1080). It was not the application's design.

**Now:** `migration/windows/ui/title.py` (Windows only; shared generators and the portrait folder untouched) writes `1080i/DialogVideoInfo.xml` in the skin copy, with the original saved as `windows-original-DialogVideoInfo.xml`. Layout: opaque black base, the title's fanart with the Home hero's left fade and a bottom fade, a close circle (control 9001), then one vertical list (5100): clear logo or title, meta line (rating, year, genre, minutes, rating class), the white Play capsule (control 8) or Episodes for shows (9010), the full description (control 4) and the shared Info Page rows (lists 5101-5106: Starring, Crew, Seasons, Collection, More Like This, Videos and Trailers). Tokens and helpers: `portrait.py` colours, `image`, `circle_button`, `pill_button` via Home's capsule, and Home's `wd_*` Inter sizes. No new colour, radius or button. The shared `Portrait_Info_*` variables live only in the portrait includes, so they are copied into `1080i/Includes_Windows.xml`, included once.

**Render findings (desktop Kodi rig, Linux; not Windows):** first render fine for a short title. The long-label check (80 characters) overlapped the meta line and Play button because the title sat in a fixed box (ISSUE-WIN-5). Fixed by putting title, meta, buttons and plot in one vertical list with auto-height text. Re-rendered at 1920x1080 and 1280x720: the whole title wraps, nothing overlaps, the whole description shows. Screenshots are outside Git. The Info Page rows (cast and others) came back empty because the rig has no TMDb access; their layout is not visually verified. The TV variant (Episodes) is covered by XML tests only, not rendered. Focus dimming of the white Play capsule is Home's existing behaviour.

**Not verified:** Windows rendering, DPI scaling, the stream/download choice that follows Play (next page), real artwork and clear logos.

### Page 1 revision (owner feedback: "looks awful, nothing like what we got")

The first version was only checked for overlaps, against synthetic art, and never compared with the application's own page. Method from now on, for every page: (1) render the **iOS version in the portrait desktop rig** (`kodi_rig.py start` at the default 603x1167, real TMDb data loads there) and keep it as the reference; (2) render the Windows page in the same rig at 1920x1080 and 1280x720 with the **same real title**; (3) compare side by side before calling it done. Fixture art is only for the long-label stress test.

Changes after comparing with the iOS page: the art is full-bleed and bright (the extra 55 % black overlay removed), only a left fade (two passes) and a bottom fade keep text readable; the clear logo, green rating line, white Play capsule, plot and the Starring row follow the iOS order; the text block starts below the top third so the art leads (`TOP = 300`); the text column is 780 wide so the plot stays over the dark fade. Evidence: desktop Kodi rig (Linux) side by side, iOS portrait left, Windows landscape right, real title "Between 2 Families", 1920x1080. Screenshots stay outside Git. Not verified: the 720p re-render after this revision, a show (Episodes), Windows rendering.

## Page 1 and 2 correction: the tap targets, drawn wide (2026-12-10)

The owner showed what the app does: a tap on a **movie** opens the Stream / Download page ("How would you like to get it?",
`IOSWatchGet.xml`), a tap on a **show** opens the show page (`MyVideoNav.xml`). The Info dialog I had redrawn first is neither
(it stays as the page the Info button opens). The owner then said the phone column placed on the wide screen "looks bad", so
both are drawn for the wide display, keeping the shared control ids, properties, actions and variables:

- `migration/windows/ui/watch.py`: one card over the poster's glow: poster at the left; title and year, the question,
  Stream (white), Download and Cancel, then the "N sources ready" line. Ids 9821/9822/9811, outside tap 9812.
- `migration/windows/ui/show.py`: art across the top with the clear logo, rating line, Play Season N and Download Season N
  (the shared buttons' actions and visibility are copied, not rewritten), the plot, the Episodes heading with the season link
  (9005, same menu actions), then wide episode rows (thumbnail, title, length and date, description) in the shared lists
  50/60/52. Back sits at the left edge. The page opens at its top (Play takes focus one second after it opens; asked sooner
  it raced Kodi's own first focus). The row highlight shows only while the list has focus.
- `column.py` still places Library Status as the interim phone column; the generic list and grid of `MyVideoNav.xml` stay
  that way until their pages (Movies, TV, Library) are drawn.

Evidence: desktop Kodi rig (Linux) at 1920x1080, real TMDb data for The Simpsons, fixed data for the Stream page; not Windows
Kodi, not the owner's PC; 1280x720 not yet rendered. Not yet exercised: mouse wheel, click, right-click on these pages; a
season with a long name ("Specials", "Season 10") on the buttons; a title with no clear logo.

## Quality picker, drawn wide (2026-12-10)

`migration/windows/ui/quality.py` draws `IOSStreamQuality.xml` (after Stream or Download of a movie or an episode) in the
same card as the wide Stream / Download page: poster at the left; title, year, "Tap a quality to play" and the hint; the
four boxes 9801-9804 in two rows (best fit green with its BEST FIT pill, "Not found" dimmed, seeder counts green / amber /
red); Cancel 9811 (red 9813 while one opens, with the spinner and "Opening..." in the tapped box); the "Always pick for me"
note. Same ids and properties as the shared card (test compares them). Evidence: desktop Kodi rig (Linux) 1920x1080, the rig's
fixed data (`rig_watch picker|opening`); not Windows Kodi, not the owner's PC. Not yet drawn: the season quality card
(`IOSSeasonQuality.xml`), the season-ready sheet, the "ended" and "searching" states were not rendered.

## Season download sheets and the quality spinner (2026-12-10)

`migration/windows/ui/sheets.py` places the four season sheets (`IOSSeasonQuality`, `IOSSeasonReady`, `IOSSeasonEpisodes`,
`IOSSeasonMenu`) as centred cards over a dimmed page: the shared sheet is drawn unchanged (ids, properties, actions, navigation),
scaled to fit the screen height about its own centre, with a click outside it closing the page (control 9098). Unlike the phone
column this is a modal card; the episodes sheet is tall and so comes out narrow (about half size), a candidate for its own wide
layout later. Evidence: desktop Kodi rig (Linux) 1920x1080 with fixed data from a scratch script (not committed); Build, Cancel,
the filter buttons and the season rows were not clicked; the checking and building states were not rendered.

Quality picker spinner (owner, 2026-12-10): the spinner and the quality name are now one centred row in the tapped box, so the
pair sits in the middle for 4K, 1080p, 720p and SD alike (rig renders of all four). It takes its place at once and fades in after
1.5 s, so the name no longer slides.

Season quality, best fit (owner, 2026-12-10): the phone page drew RECOMMENDED as a squashed oval behind the word. The Windows
placement (`sheets.best_fit`, applied to `IOSSeasonQuality.xml` only) gives the recommended row the quality picker's look: soft
green fill, green outline and a green tag on its top edge. A chosen row keeps its blue tick; a chosen row that is not the
recommended one keeps the blue outline. Rig render (Linux, fixed data) with 1080p recommended and chosen; the other combinations
(4K or 720p chosen, nothing recommended, unchecked) were not rendered. The iOS page is unchanged.

The tag reads BEST FIT (owner, 2026-12-10: to match the quality picker); the Windows placement draws that word itself. The shared page still
sets the property to RECOMMENDED, so the iPhone page still says RECOMMENDED until a separate iOS change (one string in season_sheet.py and four test lines) is approved.

Close buttons (owner, 2026-12-10: "there is no place to click"): on the phone Cancel and Done are bare text. In the Windows season cards `sheets.closers` gives them a visible pill (Cancel under Build, Done on the season menu) and the every-episode card, which had no close at all, a Close pill at its top right (control 9097, `Close`). Clicking outside and Esc still close. Rig render (Linux); not clicked.

## Start-up: Fuse's splash is gone (2026-12-10)
Windows read `1080i`, which still held Fuse's own `Custom_1198_Dialog_Startup.xml` and `Startup.xml`, so "Arctic Fuse - Reticulating Splines" showed at launch and after every skin reload. `migration/windows/ui/startup.py` places the shared files there instead: the same empty splash window and the same `Startup.xml` the phone uses (straight to Home after the first open, the "Getting Kodi ready" cover on the first open, centred by `column.wrap`). The initializer also writes `system/advancedsettings.xml` with `<splash>false</splash>` so Kodi's own "KODI 21.3" picture is off, as on the phone. The loader's stages (add-ons, Home, "Loading your first rows") are the shared service's, so Windows shows the same words as the phone. Evidence: desktop Kodi rig (Linux): no splash seen over three skin reloads; the first-open cover itself was not captured, and nothing is proven on Windows Kodi or the owner's PC.

Checked afterwards (2026-12-10): Windows does **not** run the phone's start-up service (its `xbmc.service` entry is removed on purpose), so the stage-driven "Getting Kodi ready" screen, the "Loading your first rows" stage and the stage words never run there, and nothing took the first-open cover off. The Windows service now does the two small parts that matter: it clears the cover (`Portrait.FirstCover`) after set-up and copies the TMDb Helper player files (`bootstrap.install_players`). Art and metadata from TMDb Helper load on the pages, not in a start-up step. The stage-driven loader is built (below).

### The Windows loader (stages are the real work)
`service.kodi.windows.bootstrap/startup_loader.py` drives the shared `getting_ready.Screen` on a first open only (`Portrait.FirstCover` set by Startup.xml): **Checking the app files** (10 %, `initialize()`), **Setting up add-ons** (30 %, TMDb Helper players), **Loading your first rows** (45 %, waits until Home's hero list has items, up to 90 s), **Loading posters and details** (80 %, waits for the next row, up to 40 s), then 100 % and the cover comes off. The rows wait runs in a thread beside the workers; a failure or a timeout never keeps the screen up. The stage table is added to the module in the Windows process only; the phone's table is untouched. The screen and the Startup cover are placed centred, with the K lifted above the title (`ui/startup.py`). Evidence: host tests (loader waits, stages, no first open), desktop Kodi rig (Linux) render of the screen with hand-set progress; the live stages were **not** run in Kodi, and nothing is proven on Windows Kodi or the owner's PC.

## Library status, desktop layout (2026-12-10)
`ui/status.py` draws `IOSLibraryStatus.xml` as a desktop page in the desktop fonts (first attempt, the phone's cards in two columns, was rejected: "looks awful"). A title bar with a Check now button; one full-width summary strip (headline, time to go, the coloured bar, four count tiles); below it two columns of compact rows: left WORKING NOW (with the needs-you and live-check cards when they apply), right UP NEXT and KEPT AS IT IS (list ids 9300 and 9299, Right/Left move between them). Control ids and window properties are the shared page's (a test compares them), so the page script fills it unchanged. The script sizes the bar's coloured segments and counts text lines from `library_page.BAR_*` and `SLIM_TEXT_W`, so `status.patch_constants` rewrites those two lines in the **installed Windows copy** of `library_page.py` (the rig apply script does it; the phone's source is untouched). `windows_payload.py` does not stage these pages yet, only Home; they are staged by `windows_apply_ui.py` for now. `IOSLibraryItem.xml` (a video's details sheet) is in the interim centred column. Evidence: desktop Kodi rig (Linux), synthetic "running" scenario. Not tried: clicks, Right/Left focus, long titles, the needs-you and check cards, 1280x720; nothing on Windows Kodi or the owner's PC.

## Home rows, real TMDb data (2026-12-10)
The rig's bubbly posters were the rig-only fixture metadata (`--fixture`); without it Home reads the shared TMDb Helper routes, so hero, rows, posters and details are real (checked in the rig by running `windows_apply_ui.py` without `--fixture`). Changes to `ui/home.py`: Continue Watching (and the empty gap it left) goes while it has no items, and Down/Up skip it by condition; a Popular TV Shows row is added (id 5003); card and poster titles are textboxes, so a long title wraps to two or three whole lines instead of ending in "..."; the hero plot is a wider textbox (900) that shows whole lines. Evidence: desktop Kodi rig (Linux) with real TMDb data over the network and no watch history. Not tried: Continue Watching with items, 1280x720, mouse. Some TMDb titles come back with their own red italic formatting (an unreleased title); that is TMDb Helper's label, not drawn by this page. Nothing proven on Windows Kodi or the owner's PC.

## Poster grid: Movies, TV, Library (2026-12-10)
`ui/grid.py` (after `show.place`) turns the shared page's movie / TV grid (panel 53) into a seven-wide desktop grid: the same poster items, indicators and conditions scaled to 3/4, a title under each poster in the desktop font (up to three whole lines, no "..."), the heading in the desktop title font and the refresh / bell buttons at the right edge. Library ("Downloaded Movies") uses the same grid. Evidence: desktop Kodi rig (Linux) with real TMDb popular movies and TV; the rig has no Google Drive library, so the Library page showed only its empty placeholder card. Not tried: mouse and wheel, 1280x720, the generic list (51) and the search results page.

## Settings home and account pages (2026-12-10)

`ui/settings.py` replaces the landscape skin's own Settings window (original kept as `windows-original-Settings.xml`) with a two-column desktop page: KODI (skin, interface, player, media, providers, Library status, system, services, profiles) and ACCOUNTS AND TOOLS (Google Drive, favourites, updates, how it works, add-ons, file manager, event log, diagnostic export, information). Rows tied to a platform capability are dropped when `capabilities.py` says unsupported (AI upscale and the converter, notices while Kodi is closed; AirPlay has no row), and the bottom line names what is missing, built from the same table. Rows open Kodi's own settings windows or the shared pages; `column.ACCOUNT_PAGES` places the Drive accounts, providers, favourites and how-it-works pages in the interim centred column so they open on Windows. Evidence: host tests (rows follow the table, ids unique, original kept) and desktop Kodi rig (Linux) renders of the home page and of the Drive accounts page. Not tried: every row's target, the sign-in pages, the Providers/Favourites pages, 1280x720, mouse. Nothing is proven on Windows Kodi or the owner's PC.

CI note: import review completed with success on `8964814` (ISSUE-WIN-7 did not recur); it is still unexplained, so the issue stays open.

## Every app page opens on Windows (2026-12-10)

`column.install` now also places every generated `IOS*.xml` page (Live, Sports, sign-in, notices, queue, bell lists, upscale and the rest) in the interim centred column when it runs with its default list, so none of them says "XML File for Window is missing" in landscape. Pages with their own desktop redraw (Library status, stream and download, season sheets, start-up loader, settings home) run afterwards and replace the interim copy. Evidence: host test, and one desktop Kodi rig (Linux) render of the Sports page, which opens as a phone column that scrolls (Live now, Upcoming, Leagues, Up next); it is not a desktop layout yet. Not tried: Live, the other Sports pages, sign-in pages, 1280x720. Nothing is proven on Windows Kodi or the owner's PC.

## Sports and Live headings (2026-12-10)

`ui/headers.py` (after the interim placement) puts the page title beside the back arrow on one centre line, the grey line under it, keeps Edit / Refresh at the right and lifts everything below by 150 units, so a 1080-high screen shows more of the page. The body is wrapped in a group that only offsets it: control ids, window properties, actions and focus order are unchanged. Applied to `IOSSports.xml` and `IOSLive.xml`. Evidence: host tests and desktop Kodi rig (Linux) renders of both pages. The bodies are still the phone's single column in the middle of the screen: a wide layout (live games and channel rails as a grid) needs a design choice and is not done. Not tried: the other Sports pages, Search, 1280x720, mouse and wheel. Nothing is proven on Windows Kodi or the owner's PC.

## Sports home, wide layout (2026-12-10)

`ui/sports.py` redraws `IOSSports.xml` for 1920x1080: title bar (arrow, "Sports" and the sub line on one centre line, Edit at the right), the Live Now card across the width (220 high, corners keep the phone's radius through nine-slice textures), Upcoming and Leagues side by side, the Live channels row, then "Up next" as two columns of game cards. The cards are the shared `game_row` drawing at half width on their own rounded card (the phone's first/mid/last corner rule is dropped), so the page script fills it unchanged; the shared control ids are the same (test). Keyboard: Kodi does not move focus between buttons inside a scrolling list on its own, so Up/Down/Left/Right are written out (with conditions for the two game forms); a focused card gets a light overlay and the page scrolls with focus. Evidence: host tests and desktop Kodi rig (Linux) at 1920x1080 with live ESPN data (two games shown); Down/Right focus path checked by control id (9101, 9102, 9109, 9106, 9120, 9124). Not tried: more than two games, the live-channels-off case, the error state, mouse and wheel, 1280x720, the sub pages (Upcoming, Leagues, game detail). Nothing is proven on Windows Kodi or the owner's PC. The iPhone page is untouched.

## Live, wide (2026-12-10)

`ui/wide.py` (after the interim placement and `headers.py`) stretches the Live page's frame across 1920x1080: content 972 wide becomes 1776 (margin 72), buttons that ended at the right margin keep to it (See all), Refresh and Edit go to the right edge, the full-width rule becomes 1920. Lists and panels keep their own item layouts, so they show more cards. Control ids, properties and actions are unchanged. Kodi does not move focus between the lists, panels and buttons of a scrolling page, so Up/Down (and the header and tab rows' Left/Right) are written out in page order with each section's on-screen condition, which skips sections that are hidden. Evidence: host tests (synthetic page) and desktop Kodi rig (Linux): header, tabs, empty "Local news" card, the News rail; Down path 9200, 9401, 9124, 9410, 9510 checked by control id. Not tried: other tabs (Local, More), the playlist-error and empty states, the sub pages (Live edit, See all lists), many channels, mouse and wheel, 1280x720. The channel cards keep their phone size (458 wide), so a rail with few channels leaves space at the right. Nothing is proven on Windows Kodi or the owner's PC.

## Sports sub pages: Upcoming, Leagues, the game page (2026-12-10)

`ui/wide.py` now also stretches `IOSSportsUpcoming(.Long).xml`, `IOSSportsLeagues.xml`, `IOSSportsGame.xml`, `IOSSportsGameFacts.xml` and `IOSSportsLive.xml` (`stretch=True`): the card and its background widen to 1776; centred things (team blocks, the time, the hero's crests and names) keep their proportional centre; right-aligned things (counts, chevrons) keep the right margin; left-aligned things (logos, league names) stay at the left margin. On Upcoming and Leagues the back arrow, "Upcoming" / "Leagues" and the grey line share one centre line and Edit sits at the right edge. A tap on a game card on the Sports home opens the game page (rig, 2026-12-10: Lamar v Portland: hero across the screen, crests and names under their crests, the time in the middle, Remind me centred). The skin's own tab bar stays a centred column. Every id, property and action is the shared page's. Evidence: host tests (stretch rules on a synthetic row) and desktop Kodi rig (Linux) renders of Upcoming, Leagues and the game page with live ESPN data. Not tried: Upcoming with a filter, the game page of a live game (score, plays, stat bars), the Facts page, Live games (IOSSportsLive), Edit, 1280x720, mouse, keyboard order on these pages (the shared pages have none written out yet). The game hero is 637 high, so on a 1080 screen the Remind me button sits low (the rig's Kodi-drawn tab bar covers it). Nothing is proven on Windows Kodi or the owner's PC.

## Tab bar hides until the mouse reaches the bottom

The Kodi-drawn tab bar (group 9200, "tab bar") floated over content on every desktop page that carries it. `migration/windows/ui/tabbar.py`
(last adapter step) shows it only while one of its buttons or a transparent 40 px strip along the bottom edge (button id 9899) has focus, with a
slide and fade. Mouse: moving down to the edge focuses the strip, the bar slides up; hovering page content moves focus away and it hides. Keyboard:
the shared pages already send Down to the bar; Up from the strip returns to the page's default control. Kodi keeps focus on the last control when the
mouse leaves into empty space, so the bar can stay up until another control is hovered. Evidence: desktop Kodi rig (Linux) only; not proven on
Windows Kodi or the owner's PC. Pages without a "tab bar" group are untouched; the portrait folder is never edited.

## Library and Search pages

The Windows nav's Library tab now opens window 1103: the app's own Library page (Movies, TV Shows, Sports, Favourites, plus Live when a playlist
exists) instead of the stock Kodi video lists, and Search (1105) is the app's Search page. `migration/windows/ui/hubs.py` places the shared portrait
pages (centred column for now, same ids and scripts) and removes windows 1103/1104/1105 from the conditions of the stock top-menu dialogs 1181 and
1182, which otherwise draw "Search / Home / TV Shows / Movies / Downloaded ..." over them. Originals are kept as `windows-original-*` in the skin
root. These pages carry the floating tab bar, so it auto-hides on them too.

Wide layout (owner, 2026-12-10: "major help", no bell, the bell is only on Home). Library is a 2x2 grid of large cards (same list id 5000, same
items and actions; Live joins when a playlist exists). Search keeps the shared page's ids and scripts with the margin at 72, the search box and results
across the screen and the genre tiles drawn six across. Both: title at the left margin, settings button at the right margin, no bell (button 9207
and its ring are removed; 9206 loses its link to it). Evidence: desktop Kodi rig (Linux), seen with real data; not Windows or the owner's PC. Still to
do: the Search results list is one wide column, and the Movies and TV list pages the Library cards open.

## Home top bar and tab switches

The desktop Home header now has the phone's three ring buttons at the right edge: refresh (9208), the bell with its progress ring and count badge
(9207) and settings with its red dot (9206), copied from the generated portrait Home (`migration/windows/ui/header.py`, same ids and scripts). The
plain bell and person circles are gone (accounts live under Settings). The tab pill follows the phone's switches: Live shows only with a playlist
(`Portrait.HasLive`) and not when switched off; Movies, Live and TV also hide with `Portrait.TabOff.<key>`. Tabs sit in a horizontal grouplist so a
hidden tab leaves no gap, and the pill is drawn at the width of the tabs shown. The Library page shows its Live card under the same setting. Evidence:
desktop Kodi rig (Linux), Live setting on and off; badge, ring and dot need real notices and were not seen with data.

## Search typing and results (Windows)

There is no native iOS search field on Windows, so the Search box (5101) opens Kodi's keyboard (`Skin.SetString(Windows.Search.Text)`), then sets the
shared page's own properties: `Portrait.Search.Query` and `Portrait.Search.Path` (the watch add-on's grouped search; an empty box gives an empty path
and the genre tiles return). The All / Movies / TV Shows chips sit under the box while results show and re-run the search for their kind (TMDb Helper
for Movies and TV, the watch add-on for All), same as `searchbar.results_path`. Results rows run the full screen width, to the bottom edge. Keyboard:
box -> chips -> results by arrows. Known limits: the keyboard's heading reads "Enter the new label" (Kodi's text for this builtin); a query containing `&` is
not escaped (`$INFO` cannot URL-encode); results are one wide column per row, not a grid. Evidence: desktop Kodi rig (Linux) with real TMDb data ("dune"), All
and TV Shows chips; not Windows or the owner's PC.

## Movies and TV Shows list pages (Library cards)

The Library cards open the shared list page (`MyVideoNav`) already drawn as the desktop poster grid (seven across). Two fixes here: a ".." row is hidden in the grid
(Kodi shows it alone in an empty folder whatever the "show parent folder" setting says), and an empty list says "Nothing here yet / Titles you download or add to
your library appear here." instead of a blank page (shown only when the list has no items and is not updating). The Windows service also switches off Kodi's
"show parent folder items" setting once at first start (`hide_parent_rows`, marker `parent_rows.json`), as the phone's start-up does; the owner can turn it back
on and it is not set again. Evidence: desktop Kodi rig (Linux): the empty Downloaded Movies list and TMDb Popular Movies; Downloaded TV Shows and a populated
downloaded list were not seen (the rig has no downloads).

## Favourites page (wide)

`migration/windows/ui/favourites.py` redraws the shared `IOSFavourites.xml` for the 1920x1080 window. Control ids, `fav.N.*` window
properties and actions are unchanged; only layout moves. The title sits beside the back arrow, Edit / Done sit at the right edge, the
All / Movies / Shows pill keeps its own drawing centred, with Import a List and the sort button as matching pill buttons either side of it, and posters run six across (pairs of the
shared three-poster rows are merged; each poster keeps its id 9701-9790). Up / Down / Left / Right are written out because Kodi does not
move focus inside a scrolling list by itself. The empty state is centred with Import a List (9032) reachable from the chips.

Evidence: desktop Kodi rig (Linux) with synthetic window properties (empty state, eight posters, arrow walk 9702 -> 9703 -> 9020 -> 9001).
Not proven on Windows Kodi or the owner's PC. Not yet tried: edit mode with real favourites, sub pages (`IOSFavManage`, `IOSFavPick`).

## Show page spacing and the movie sheet

The wide show page (`show.py`) now starts its content at x=200 so the back arrow no longer sits on the episode pictures. The empty-list
message from `grid.py` shows only while the poster grid (control 53) is the visible view; before this it also appeared over the episode list.

Owner decision (2026-12-10): a separate movie item sheet (`IOSLibraryItem.xml`) is not needed on Windows. Tapping a movie goes to the
Stream or Download choice, then the quality choice, then plays. No wide redraw of that sheet is planned.

## Season picker and centred sheets

The season picker (`IOSSeasonMenu.xml`) is one of the shared bottom sheets that `sheets.py` turns into a centred card. The phone's sheet is
rounded at the top and flat at the foot; the centred card now uses the fully rounded background so all four corners match
(season quality, season ready, episodes and season menu all use it). Rig walk (Linux, real TV data): the Season 1 link opens the card,
Down + Select on Season 2 closes it and the page shows Season 2's plot, Play / Download Season 2 and its episodes. Not proven on Windows Kodi
or the owner's PC.

## Live Now page (wide)

`wide.live_now` finishes the Live Now list (`IOSSportsLive.xml`) after the generic wide placement: the card pictures, divider lines and event line
now span the 1776-wide content instead of staying at the phone's 992 width, and the title and sub line sit beside the back arrow like the other
Sports pages. Rig (Linux, real ESPN data, one live golf event): the card fills the row and "LIVE · Round 1" is centred under the name.
Not yet seen: a live two-team game card with scores, half time and the progress bar. Not proven on Windows Kodi or the owner's PC.

## Game page hero size

The hero on the game page (crests, time, names) was drawn for a phone and filled a whole desktop window. `wide.game_hero` draws it at 78% (a zoom
effect plus a slide back up, with the group's height cut to match) so the Remind me line and the Stats / Play-By-Play / Standings tabs come
into view. Only the hero changes; the buttons keep their size. The colour glow behind each crest shows a faint edge where the zoom clips it.
Evidence: desktop Kodi rig (Linux), an upcoming NCAAB game with no sources. With no sources the Down key stays on Remind me, as on the phone,
so the tabs below were seen but not reached. Not proven on Windows Kodi or the owner's PC.

## Live page tabs, Edit and Refresh (wide)

Owner (2026-12-10): no More tab, tabs go all the way across, a proper Edit button, no Refresh. `migration/windows/ui/livetabs.py` redraws the Live
header: For you, Local and News keep ids 9200-9202; one tab per other category sits after them (9211-9216, `live_page.TAB_X` + the category's place in
`CATS`), shown while the For you page says that category has channels, so a playlist without Kids shows no Kids tab. Left / Right walk the shown tabs.
Edit (9003) is the blue Sports-style pill and Refresh (9002) is gone (the page refreshes itself and the sub line says when). The Local "pick your
area" state is centred and fully on screen.

This needed two small additions to shared files, both harmless on the phone: `live_page.TAB_X` (a constant nothing there draws) and in `live.py` the
window property `tabc` (the chosen category, read only by the Windows tab row) plus a click branch for ids 9211-9216, which the phone page does not
have. The phone's More sheet code is untouched. These two files are inside the IPA's source, so the owner should know about them at review time.

Evidence: desktop Kodi rig (Linux), real playlist data: Right x4 from For you reaches Kids, Select opens Kids (2 channels) and Documentary
(9 channels, three across); Local without an area. Not proven on Windows Kodi or the owner's PC. Not yet seen: a playlist where a category is missing
(tab hidden) and the Edit page itself.

## Facts page (IOSSportsGameFacts) is no longer reachable

Since ISSUE-510 the phone's game page carries Stats / Play-By-Play / Standings as three text tabs on the game page itself, and the "Game info" card that opened `IOSSportsGameFacts.xml` is gone (nothing calls `sports_game_facts.run`). The wide adapter still stretches that page (harmless), but there is nothing to review on it. The tabs that replaced it live on the game page and need a game with data; they are part of the deferred data test. Rig (Linux, 2026-12-10): a game with no source shows the hero, Remind me and the tab row at the foot; the tabs take no focus until the game has feed data. Not proven on Windows Kodi or the owner's PC.

## Favourites manager and poster picker (wide)

`IOSFavManage.xml` (the landing with the counts, Needs your answer, Not found, Duplicates, a list's titles) and `IOSFavPick.xml` (the poster picker) were the phone's centred 1080 column. `ui/wide.py` now draws them across the screen (`fav_manage`, `fav_pages`); ids, properties, scripts and actions are the shared pages'.

- Header: the title beside the arrow (`wd_page`), the blue "where back goes" line under it, the grey line under that. The page below moves up 100.
- Rows: the card, its tap area and its rules span 72 to 1848; the icon, words and thumbnail keep the left edge (the words get the extra room); the chevron and the count pill keep the right edge; the three or four count tiles spread evenly; the big "Answer One by One" pill is 600 wide in the middle; notes stay readable at 1600. The Not found switch keeps its width, centred.
- Picker: the poster row, then "Search Another Name" as a pill at the foot (the picker fits one 1080 screen); "Skip This One" sits at the right of the title. The cells keep their size, so more fit across.
- Keyboard: Down from the arrow reaches the switch or the first tappable row; Down and Up step through the rows (written out, as the shared page has none; a slot's tap buttons share one id per row kind, so the entries go on all of them); Up from the first row returns to the arrow.

Evidence: host tests (the shared generator's own pages, transformed; ids unchanged, tap areas, right edge, keyboard entries, picker fits 1080) and desktop Kodi rig (Linux, 1920x1080) renders of the landing, Needs your answer, Not found, and the picker, with synthetic favourites and an import report written into the rig profile only (never in Git). Not tried: Duplicates and a list's titles pages in the new layout, Not checked tab, the picker's search mode, populated landing with many lists, posters with real artwork, mouse. Nothing is proven on Windows Kodi or the owner's PC.

## Live Edit (Channels) page (wide)

`ui/liveedit.py` (step "Live edit" in `windows_apply_ui.py`) draws `IOSLiveEdit.xml` for the desktop. The title and the "N of T shown on the Live page" line sit beside the arrow, Reset is a blue-tinted pill at the right edge, the search box and the three tabs (Quick picks, Categories, All channels) come straight under, and the content is a 1200 wide card column in the middle of the screen: the pack and category rows keep their words at the left (with room to spare) and their switches at the right edge, and the channel list is one wide column with its logo, name, category and tick. The first rows show without scrolling. Ids, properties and scripts are the shared page's (nothing in `live_edit.py` or `live_edit_page.py` changed).

Keyboard (the shared page has none): arrow and Reset side by side, Down to the search box, then to the chosen tab, then the rows of that tab (text area, Right to its switch), "Hide channels that don't work" and "Show what's on" after the categories, the channel list last; Up comes back the same way. Each target is conditional on the tab shown.

Evidence: host tests (shared generator output, no data: ids unchanged, header, card geometry, switch right edge, tab positions, keyboard entries) and desktop Kodi rig (Linux, 1920x1080) renders of all three tabs and key presses through the order, with the rig's real playlist (1,607 channels). Not tried: typing in the search box (results and the "no results" note), a single pack ("Choose individually"), Reset, switching a pack or category (it changes the Live page), mouse. Nothing is proven on Windows Kodi or the owner's PC.

## Video controls, seek bar and the player menus (desktop)

`ui/player.py` (step "Video controls" in `windows_apply_ui.py`) asks the shared generator (`player_osd.window()`, unchanged) for the phone's controls with one change, the margin: 90 instead of the 150 the phone keeps clear of the rounded corners and the Dynamic Island. Then:

- **Play on TV (AirPlay) is taken out** (not available on Windows, DEC-WIN-003); Picture, Speed, Audio and Subtitles slide to the right edge, and Up / Left / Right still lead somewhere (forward 10 now goes Up to Subtitles).
- **Volume** (a desktop has no volume keys under the glass): at the right end of the row under the seek bar, level with Info and Continue Watching: a speaker that mutes (it turns into a crossed speaker), quieter, the level bar (Kodi's `Player.Volume`), louder. A tap moves five of Kodi's one-percent steps. Right from Continue Watching reaches it; Left from it comes back; Up reaches the seek bar. Each tap re-arms the controls' hide timer like the shared buttons.
- Everything else is the shared page: back (stops), Next Episode for shows, back 10 / play-pause / forward 10, the title and logo, the seek bar (a click or a drag seeks; Left and Right on it seek), elapsed and time left (or "Ends at"), Info, Continue Watching.
- **Subtitles / Audio sheet** keeps the same 90 margin at the right; **the Picture sheet** (drawn 560 from the right for the phone's wider screen) is centred.

Mouse (Linux rig, `xdotool`): moving the mouse opens the controls (Kodi's own behaviour); a click on the seek bar jumped the position to the clicked place (53 s to 1:52 on a 4 minute clip); the buttons take clicks and keyboard focus (Down from play reaches the bar, Info, Continue Watching, the speaker).

Evidence: host tests (the shared generator's page: Play on TV gone, ids wired, margin, icons at the edge, volume controls and their clicks, the two menus) and desktop Kodi rig (Linux, 1920x1080) renders over a synthetic test clip (ffmpeg test pattern, made locally, never in Git): the controls, mute and the volume bar at 60 %, the Subtitles sheet and the Picture sheet. Volume and mute were read back through JSON-RPC (volume 100 to 99 on a tap before the five-step change; muted true). Not tried: Next Episode and Info on a real show, the Continue Watching sheet with items, the scrub card with a thumbnail (the phone's frame strip does not exist on Windows, so the card shows the time only), the Speed sheet position, Up Next, Still Watching, buffering, subtitles with a file, the speed buttons, hiding after the timeout with the mouse still, mouse wheel for volume, window mode, 1280x720. Nothing is proven on Windows Kodi or the owner's PC.

## Up Next and Still Watching cards (desktop)

Looked at in the Linux desktop Kodi rig at 1920x1080, over a synthetic test clip, with made-up show and episode text.
The three cards are drawn from the shared phone-landscape files and need **no change** on desktop: they are anchored
to the right and bottom edges (or centred) in fixed pixel sizes, so they keep their proportions on a 1920x1080 canvas.

- Up Next, full card: bottom-right corner, 94 px from the edges, thumbnail, show, S02 - E04, countdown bar, Play Now and Cancel.
- Up Next, slim row (shown while the controls are up): sits above the controls, right side, Play Now and Cancel.
- Still Watching: centred card over a dimmed picture, Keep Watching and Stop.

Not tried: a real show (thumbnail art, real countdown to the end of an episode), keyboard or mouse use of these cards, 1280x720,
the Info card and buffering screen, and the Fuse info overlays. Not proven on Windows Kodi or on the owner's PC.

## Info card and buffering (desktop)

- **Info card** (`Custom_1193_VideoOSDInfo.xml`): the phone draws it from x 150 with a 1505 wide card. `player.info()` moves it to the
  controls' 90 margin and widens it so it ends where the seek bar ends (x 1830); the close cross, title and plot column and the tag row move
  with it. Ids and actions are unchanged. Looked at in the Linux desktop Kodi rig (1920x1080) over a synthetic clip with no show data
  (placeholder still, "No description for this video yet", runtime and "Ends at" tags); Back closed it and playback went on.
- **Buffering pill** (`Custom_1156`): the shared file is switched off (it froze Kodi on the phone, build 210); the percentage shows in the controls.
  Nothing to adapt.
- Not tried: the card on a real episode (show, season, episode, long plot tiers), Fuse's own info overlays (`VideoFullScreen`, `Custom_1152`,
  `Custom_1153`) which keep the phone's 140 safe-area inset. Not proven on Windows Kodi or on the owner's PC.

## First-run checklist and sign-in sheets (desktop)

The phone's pages are drawn for a 2090-high canvas. In a 1080-high window the checklist's white button landed on top of the rows, and the sign-in
sheets rose from the bottom with their tile, title and first lines cut off. Both are now drawn for the window by Windows-only adapters; the shared
files are untouched and the phone is unchanged.

- **"Set up Kodi"** (`migration/windows/ui/onboarding.py`): drawn across the whole window in two panes (owner: the centred phone column looked generic
  with black bars either side). Left: the Kodi mark, title, line, no-streaming note, main button and Skip. Right: one wide card with the four steps
  (Google Drive, Streaming, Trakt, Notifications), 175 high rows, desktop fonts. Same ids (9100-9103, 9200, 9201) and window properties
  (`done.N`, `sub.N`, `primary`). Keyboard: Up and Down walk the steps, and the main button and Skip; Left from a step goes to the main button,
  Right from a button to the first step (Kodi did not move between them on its own).
- **Sign-in sheets** (`migration/windows/ui/signin.py`): Google Drive, Trakt, AllDebrid, TorBox and TMDb's Trakt link are an 800 wide card in the middle
  of the window, from the same specs as the phone (same ids, the same Open link / Cancel / Remind me later / Get a new code actions and the
  `KodiIOS.*` properties). "Safari" reads "your browser" and "link this phone" reads "link this PC".
- Evidence: Linux desktop Kodi rig, 1920x1080, with the code, time left and Drive's/AllDebrid's own specs fed as made-up window properties (code
  "7K2 9QF"). No real sign-in was attempted. Not tried: the "Finish signing in" state after Open link, Trakt's and TorBox's sheets on screen, the
  Remind me later hold, a tap or the keyboard on the sheets, 1280x720, and the real browser opening on Windows. Not proven on Windows Kodi or on
  the owner's PC.
- Not done: the other pages that still use the interim centred 1080 column (black bars either side, phone proportions) need the same
  treatment; owner asked (2026-12-10) for every page to fill the window, so these go through one by one.

## Accounts page (desktop, one centred list)

`migration/windows/ui/accountspage.py`. Two earlier tries failed with the owner: moving the phone's list sideways left half the window empty, and two
side-by-side columns were "awful" ("have a list"). Now: the back arrow and title top left, the profile (picture, name, "0 of 4 services signed in")
fixed at the top in the middle, and one list under it, 1740 wide from margin to margin (the shared row builders at that width): Streaming, Your sources, Storage &
History, Profiles & Login Screen. It scrolls under the profile when there is more than fits. Same ids, properties, states and actions as the phone.
Keyboard: Down/Up walk the rows; Up from the first row goes to the back arrow.
Evidence: Linux desktop Kodi rig, 1920x1080, profile "Master user" and nothing signed in; the keyboard walk and the scrolled view were looked at. Not tried:
signed-in rows (AllDebrid / TorBox pills, "Sign in required", Drive "needs attention"), three playlists, a profile picture, mouse, 1280x720. Not proven on
Windows Kodi or on the owner's PC.
