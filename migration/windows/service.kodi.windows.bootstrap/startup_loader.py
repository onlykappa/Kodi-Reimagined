"""The first-open "Getting Kodi ready" screen on Windows, driven by what actually happens (compatible with Kodi's embedded Python 3.8).

The phone's service drives the shared screen (getting_ready.Screen) from its own set-up stages; Windows does not run that service.
This does the same from the Windows stages: the app files are checked, the add-ons and TMDb Helper players are set up, then the
loader waits until Home has really loaded its first row (hero art and details come from TMDb Helper) and the next rows have items.
Every wait has a limit, so a slow or offline start never keeps the screen up for good. The cover is taken off at the end."""
import os
import stream_wait
import time

STAGES = {   # percent, words: the shared screen's own words, in the order Windows does the work
    'win_check': (10, 'Checking the app files'),
    'win_addons': (30, 'Setting up add-ons'),
    'win_rows': (45, 'Loading your first rows'),
    'win_art': (80, 'Loading posters and details'),
    'win_final': (95, 'Finishing up'),   # after the first-run sheet: the skin reloads behind the screen; it must not step back to 45 / 80 again
}
HERO = 4000                  # Windows Home: the hero list (home.py)
ROWS = tuple(range(5001, 5010))   # its rows, numbered after the Trakt rows are left out. Row 5002 is NOT always the same list (the owner's PC: Recently Added Movies, empty with an empty library), so "has the first row loaded" means any row has items (ISSUE-WIN-24)
GRACE = 4                    # seconds the rows get behind the screen before it closes (was 8: PC log 2026-12-11, two fixed 4 s waits)
ROWS_LIMIT, ART_LIMIT = 45, 20     # an offline start must not keep the first-run page waiting for minutes


def wanted(xbmc, lists):
    """The listing cache's lists without Trakt's two "For You" ones while Trakt is not signed in: until then both only fail and log an error."""
    try:
        import setup_state
        import trakt_rows
        import xbmcaddon
        if not setup_state.trakt_state(xbmc, xbmcaddon)[0]:
            return [(key, path) for key, path in lists if not trakt_rows.needs_trakt({'path': path})]
    except Exception:
        pass
    return lists


def _quit_guard():
    """quit_guard.py beside this file (also when this module is loaded by its path, as the host tests do)."""
    try:
        import quit_guard
    except ImportError:
        import sys
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        import quit_guard
    return quit_guard


def wait_until(check, monitor, limit, clock=time.monotonic, pause=0.5):
    """True when check() becomes true; False after `limit` seconds or when Kodi is closing. A failing check counts as not yet."""
    end = clock() + limit
    while not monitor.abortRequested():
        try:
            if check():return True
        except Exception:
            pass
        if clock() >= end or monitor.waitForAbort(pause):break
    return False


def items(xbmc, control):
    try:return int(xbmc.getInfoLabel('Container(%d).NumItems' % control) or 0) > 0
    except ValueError:return False


def any_row(xbmc):
    return any(items(xbmc, number) for number in ROWS)


def start(xbmc, xbmcgui, root, skin, log, force=False):
    """The running screen on a first open (the shared Startup.xml set Portrait.FirstCover), else None. `force` is a launch that has to check a new
    install (the package check reads every file and took 2.5 minutes on the owner's PC with nothing on screen: "no getting Kodi ready page appeared"):
    the screen is shown then whatever the skin setting says, because the service may look before Startup.xml has set it."""
    if not force and not xbmc.getCondVisibility('Skin.HasSetting(Portrait.FirstCover)'):return None
    import sys
    shared = root / 'addons/service.kodi.ios.bootstrap'
    sys.path.insert(0, str(shared / 'resources/lib'))
    import getting_ready, tool_windows
    from reimagined_words import t
    getting_ready.STAGES.update({key: (percent, t(words)) for key, (percent, words) in STAGES.items()})       # this process only: the phone's table is never edited
    def open_ready(name):
        class Ready(xbmcgui.WindowXMLDialog):
            def onAction(self, action):pass     # no back/close while set-up runs
        shown = tool_windows.build(Ready, name);shown.show();return shown
    def ready():
        return xbmc.getSkinDir() == skin and bool(xbmc.getInfoLabel('System.CurrentWindow')) and not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)')
    screen = getting_ready.Screen(xbmc, xbmcgui, open_ready, ready, log)
    screen.start(False)
    return screen


def stage(screen, name, log):
    log('Kodi Windows startup: ' + name)
    if screen is not None:screen.set_stage(name)


def load_rows(xbmc, monitor, screen, log, grace=GRACE, again=False):
    """Stages 3 and 4 while the Getting ready screen is up. The screen is a dialog, and with a dialog on top Kodi answers every Container(id) question with
    an empty string, so the rows cannot be counted until it is closed (rig, 2026-12-10: the old wait for items could only run out its limit). The rows' skin
    setting is already off, so they load behind the screen; this gives them `grace` seconds, then the caller closes the screen and `observe_rows` counts."""
    if again:   # the same wait after the first-run sheet, on the reloaded Home: one honest "Finishing up" step instead of replaying the first two (PC #125 photo: stuck at 81 % every time)
        stage(screen, 'win_final', log)
        monitor.waitForAbort(grace)
        return
    stage(screen, 'win_rows', log)
    monitor.waitForAbort(grace / 2.0)
    stage(screen, 'win_art', log)
    monitor.waitForAbort(grace / 2.0)


def observe_rows(xbmc, monitor, log):
    """After the screen is closed, Home is the window Kodi answers for: say in the log whether the hero and the first poster row got their items."""
    first = wait_until(lambda: items(xbmc, HERO), monitor, ROWS_LIMIT)
    second = wait_until(lambda: any_row(xbmc), monitor, ART_LIMIT) if first else False
    result = {'hero': first, 'row': second}
    log('Kodi Windows startup rows: %s' % result)
    return result


def finish(screen, log):
    if screen is None:return
    try:screen.set_stage('complete')
    except Exception:pass
    screen.finish()


def probe_rows(xbmc, log):
    """Log what TMDb Helper answers for the Popular Movies list, as Home would ask it (owner log dffb9f9e: Home empty and nothing in the log said why).
    Two reads (Popular Movies and the first TV row, Netflix); the log gets the count, the time, or the error. Never raises."""
    for path in ('plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=movie&sort_by=popularity.desc',
                 'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=tv&with_id=True&with_networks=213&first_air_date.gte=2013-01-01&sort_by=popularity.desc&hide_unaired=true'):
        probe_path(xbmc, log, path)


def probe_path(xbmc, log, path):
    import json
    began = time.monotonic()
    try:
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                            'params': {'directory': path, 'media': 'video', 'limits': {'start': 0, 'end': 5}}})))
        if 'error' in answer:
            log('Kodi Windows rows probe %s: error %s in %.1fs' % (path[-40:], str(answer['error'].get('message'))[:80], time.monotonic() - began))
        else:
            log('Kodi Windows rows probe %s: %d items in %.1fs' % (path[-40:], len(answer.get('result', {}).get('files', [])), time.monotonic() - began))
    except Exception as error:
        log('Kodi Windows rows probe %s failed: %s %s' % (path[-40:], type(error).__name__, str(error)[:80]))


HOME_LABELS = ('Container(4000).NumItems',) + tuple('Container(%d).NumItems' % n for n in range(5001, 5010))
HOME_VISIBLE = tuple(range(5001, 5010)) + (9000, 4001)   # rows, the column and the Play button: is the control shown at all (ISSUE-WIN-24)
ROW_SOURCE = '$VAR[Portrait_Cache_Row_home_1]'


def home_state(xbmc):
    """One line of facts about Home's lists, read with Home on top and no dialog (only then does Kodi answer for Home's lists)."""
    parts = ['%s=%s' % (label.split('(')[1].split(')')[0], xbmc.getInfoLabel(label) or '-') for label in HOME_LABELS]
    parts.append('visible=' + ','.join('%d:%s' % (n, 'y' if xbmc.getCondVisibility('Control.IsVisible(%d)' % n) else 'n') for n in HOME_VISIBLE))
    parts.append('firstcover=%s' % xbmc.getCondVisibility('Skin.HasSetting(Portrait.FirstCover)'))
    parts.append('page=%s' % (xbmc.getInfoLabel('Skin.String(Portrait.Page.home)') or '-'))
    parts.append('watch_addon=%s' % xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.kodi.ios.watch)'))
    parts.append('row_source=%s' % (xbmc.getInfoLabel(ROW_SOURCE) or '-')[:150])
    return ' '.join(parts)


def watch_home(xbmc, monitor, log, wait=600):
    """Owner logs e681ee55 and 9e76ca0e: the hero has items, the first row never does, and the earlier count was taken behind the first-run page. Waits until Home is
    on top with no dialog, logs what the lists and the first row's source are, and again 15 s later. If the hero has items and the first row still has none, the skin is
    reloaded once (a reload makes every list ask for its content again) and the result is logged. Never raises."""
    try:
        if not wait_until(lambda: xbmc.getCondVisibility('Window.IsActive(home)') and not xbmc.getCondVisibility('System.HasModalDialog'), monitor, wait):
            log('Kodi Windows home watch: Home never came to the front')
            return
        monitor.waitForAbort(3)
        log('Kodi Windows home state: ' + home_state(xbmc))
        monitor.waitForAbort(15)
        log('Kodi Windows home state later: ' + home_state(xbmc))
        if items(xbmc, HERO) and not any_row(xbmc):
            log('Kodi Windows home watch: the hero has items and the first row has none; reloading the skin once')
            xbmc.executebuiltin('ReloadSkin()')
            monitor.waitForAbort(20)
            log('Kodi Windows home state after reload: ' + home_state(xbmc))
    except Exception as error:
        log('Kodi Windows home watch failed: %s %s' % (type(error).__name__, str(error)[:80]))


# ---- Search page: the typed text, the live results and the genre photos (ISSUE-WIN-32) ----
SEARCH_PAGE = 'Window.IsActive(1105) + !Player.HasVideo'
TAB_PAGES = 'Window.IsActive(home) | Window.IsActive(1103)'     # the pages the tab bar leads to besides Search
SEARCH_BOX_ID = 5101
TITLE_OR_PLAYER = 'Window.IsActive(videos) | Player.HasVideo | Window.IsActive(fullscreenvideo) | Window.IsActive(videoosd) | Window.IsActive(10138) | System.HasActiveModalDialog'    # a title page, playback or Kodi's busy spinner: coming back keeps the results
SEARCH_WINDOW = 1105
OVER_SEARCH = 'System.HasActiveModalDialog | System.HasVisibleModalDialog | Window.IsVisible(contextmenu)'   # something over the Search page: its box is not read
PHOTO_DELAY = 3.0       # seconds after start before the genre tile pictures are fetched (Home's rows come from copies now, so they hardly compete); a visit to Search skips the wait
SEARCH_BOX = 'Control.GetLabel(5101).index(1)'      # an edit control's typed text is label index 1; Control.GetLabel(5101) alone is empty (rig, 2026-12-11: the search never ran on the PC)
SEARCH_DELAY = 0.3      # seconds of quiet after the last key before the search runs, as the phone's native field


def typed_text(xbmc):
    """What is typed in the Search box. The text is `Control.GetLabel(id).index(1)` (as Fuse's own keyboard reads it); the plain label is empty."""
    return (xbmc.getInfoLabel(SEARCH_BOX) or '').replace('[CR]', '\n').split('\n')[-1].strip()


class SearchWatch:
    """The Search box is an edit control the PC keyboard types into. This notices what was typed, waits for a pause (so each letter is not a TMDb search) and then sets
    Skin.String(Windows.Search.Text) (the chips read it), Portrait.Search.Query and Portrait.Search.Path (the results grid listens to it), exactly the properties the phone's
    native field sets. An empty box clears them, so the genre tiles come back. `send(text)` does the setting; tick() is called a few times a second with the clock."""
    def __init__(self, send, delay=SEARCH_DELAY):
        self.send, self.delay = send, delay
        self.seen = self.sent = ''
        self.at = None

    def tick(self, now, text):
        text = ' '.join((text or '').split())
        if text != self.seen:
            self.seen, self.at = text, now
            return False
        if text != self.sent and self.at is not None and now - self.at >= self.delay:
            self.sent = text
            self.send(text)
            return True
        return False


EXTRA_PHOTOS = 'portrait-genre-photos-extra.json'
EXTRA_TILES = ((37, 'tv'), (10749, 'movie'), (53, 'movie'))    # Western, Romance, Thriller: the Windows Search page's extra tiles (hubs.EXTRA_GENRES); the phone's list has none of them
GENRE_PHOTO = 'Portrait.GenrePhoto.'


def extra_genre_photos(rpc, set_property, read, write, pick, busy=lambda: False, wait=lambda seconds: False):
    """A backdrop for each extra Search tile (owner, 2026-12-11: Western, Romance and Thriller had no picture), the most popular title of the genre as the phone's tiles do.
    Kept in a file, so a later start has them at once. `pick` is the shared `portrait.pick_photo`. Never raises."""
    import json
    try:
        photos = json.loads(read() or '{}')
    except ValueError:
        photos = {}
    for gid, url in photos.items():
        if url:set_property(GENRE_PHOTO + gid, url)
    used = set(photos.values())
    for gid, kind in EXTRA_TILES:
        if photos.get(str(gid)):continue
        while busy():
            if wait(2):return photos
        path = 'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=%s&with_id=True&with_genres=%d&sort_by=popularity.desc' % (kind, gid)
        try:
            files = (rpc('Files.GetDirectory', {'directory': path, 'media': 'video', 'properties': ['art'], 'limits': {'start': 0, 'end': 6}}) or {}).get('files')
        except Exception:
            files = None
        url = pick(files, used)
        if url:
            photos[str(gid)] = url
            used.add(url)
            set_property(GENRE_PHOTO + str(gid), url)
        if wait(0.2):return photos
    if any(photos.values()):write(json.dumps(photos))
    return photos


def search_results_path(text, kind, results_path):
    return results_path(text, kind) if text else ''


PHOTO_FOLDER = 'genre_photos'


def small_photo_url(url):
    """TMDb's original-size image address as the 780 wide one: a tile never needs more, and 24 originals are tens of megabytes."""
    return url.replace('/t/p/original/', '/t/p/w780/') if '/t/p/original/' in url else url


def photo_file(folder, url):
    """The local file a genre picture is kept in (a fixed name from its address, so the same picture is never fetched twice)."""
    import hashlib
    from pathlib import Path
    return Path(folder) / (hashlib.sha1(url.encode('utf-8')).hexdigest()[:20] + '.jpg')


class DaemonPool(object):
    """A few daemon worker threads taking jobs from a queue. ThreadPoolExecutor's workers are joined when Python shuts down, so a picture still downloading (15 s limit) held Kodi's
    exit (PC build 96: "service.py did not stop in 5 s", one hang after "Application stopped"). Daemon threads are simply dropped."""
    def __init__(self, workers):
        import queue
        import threading
        self.jobs = queue.Queue()
        for _ in range(workers):
            threading.Thread(target=self._work, name='kodi-windows-photo', daemon=True).start()

    def _work(self):
        quit_guard = _quit_guard()
        while True:
            item = quit_guard.next_job(self.jobs)      # never a wait without a time limit: Kodi could not close while one hung here (1.2 beta 1)
            if item is None:
                return
            job, args = item
            try:job(*args)
            except Exception:pass

    def submit(self, job, *args):
        self.jobs.put((job, args))


def localize_photos(folder, set_property, fetch=None, workers=6, log=lambda text: None):
    """A set_property that points a genre tile at a file on disk (instant) instead of a TMDb address (a download every time Search is opened, 5 to 40 s on the PC: owner,
    2026-12-12 "search photos should be instant"). A picture already on disk is used at once; one that is not is shown from its address while a few threads save it, then the
    property switches to the file. `fetch(url, path)` saves one picture (default: urllib, 15 s limit); a failure leaves the address in place."""
    import threading
    from pathlib import Path
    folder = Path(folder)
    pool = DaemonPool(workers)
    pending = set()
    seen = {}
    lock = threading.Lock()

    def download(url, path):
        import urllib.request
        tmp = path.with_suffix('.part')
        with urllib.request.urlopen(urllib.request.Request(small_photo_url(url), headers={'User-Agent': 'KodiReimagined'}), timeout=15) as response, open(str(tmp), 'wb') as out:
            out.write(response.read())
        tmp.replace(path)

    def save(name, url, path):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            (fetch or download)(url, path)
            if path.is_file() and path.stat().st_size > 1000:
                set_property(name, str(path))
                if not seen.get('saved'):
                    seen['saved'] = True;log('Kodi Windows genre pictures: first one saved in %s' % folder)
            else:
                log('Kodi Windows genre picture too small or missing: %s' % path.name)
        except Exception as error:   # PC build 88: no folder appeared and nothing said why
            if seen.get('failed', 0) < 3:
                seen['failed'] = seen.get('failed', 0) + 1;log('Kodi Windows genre picture not saved: %s %s (%s)' % (type(error).__name__, str(error)[:100], str(url)[:60]))
        finally:
            with lock:pending.discard(name)

    def put(name, url):
        if url and str(url).startswith('image://'):   # PC build 90: the lists hand over image://<quoted address>/ ; the real address is inside
            from urllib.parse import unquote
            url = unquote(str(url)[len('image://'):]).rstrip('/')
        if not url or not str(url).startswith(('http://', 'https://')):
            if url and not seen.get('odd'):
                seen['odd'] = True;log('Kodi Windows genre picture address is not http: %s' % str(url)[:60])
            set_property(name, url);return
        path = photo_file(folder, url)
        if path.is_file() and path.stat().st_size > 1000:
            set_property(name, str(path));return
        set_property(name, url)
        with lock:
            if name in pending:return
            pending.add(name)
        pool.submit(save, name, url, path)
    return put


def daemon_map(job, items, workers, wait=lambda seconds: False):
    """job(item) for every item, a few at a time on daemon threads, results in order; None as soon as wait(0.2) says Kodi is closing. (ThreadPoolExecutor's workers and its `with` block are
    joined at exit, which kept a slow lookup holding Kodi's shutdown.)"""
    import queue
    import threading
    todo = queue.Queue()
    for index, item in enumerate(items):todo.put((index, item))
    results = [None] * len(items)
    done = threading.Semaphore(0)

    def work():
        while True:
            try:index, item = todo.get_nowait()
            except queue.Empty:return
            try:results[index] = job(item)
            except Exception:results[index] = None
            done.release()
    for _ in range(max(1, min(workers, len(items)))):
        threading.Thread(target=work, name='kodi-windows-lookup', daemon=True).start()
    for _ in items:
        while not done.acquire(timeout=0.2):
            if wait(0.01):return None      # never 0: Kodi's waitForAbort(0) waits until Kodi closes, so the pictures were never saved and were fetched at every start
    return results


GENRE_NAMES = ((9648, ('Mystery', 'Thriller', 'Crime')), (99, ('Documentary', 'History')), (10764, ('Reality', 'Talk', 'Documentary')),
               (10762, ('Kids', 'Animation', 'Family')), (10768, ('War & Politics', 'War', 'History', 'Drama')), (37, ('Western', 'Action', 'Adventure')),
               (10749, ('Romance', 'Drama', 'Comedy')), (53, ('Thriller', 'Mystery', 'Crime')))   # a tile's genre id: its own TMDb genre name first, then the nearest ones


def seed_genre_photos(portrait, seeds):
    """One picture per genre from the lists that ship with the app (the listing cache's seeds: the same TMDb Helper discover paths the lookups use, with each title's art), so the Search
    tiles have pictures at once, with no request. Genres with no shipped list are left out (the live lookup fills them). Returns {genre id as text: address}."""
    lists = (seeds or {}).get('lists') or {}
    found, used = {}, set()
    for _, gid, _, _ in portrait.CATEGORIES:
        for key in (portrait.genre_photo_path(gid), portrait.genre_photo_path(gid).replace('with_genres=%d&' % gid, 'with_genres=%d&with_original_language=ja&' % gid)):
            items = lists.get(key)
            if items:
                url = portrait.pick_photo(items, used)
                if url:
                    found[str(gid)] = url
                    used.add(url)
                    break
    # PC #139: 8 of 15 tiles (Mystery, Documentary, Reality, Kids, War & Politics, Western, Romance, Thriller) stayed plain gradients: no shipped list is theirs and the
    # live lookup never finishes on the PC. Any shipped title tagged with the genre gives its backdrop; with none, the nearest genre does (a stand-in until the lookup).
    titles = [item for items in lists.values() for item in (items or []) if isinstance(item, dict)]
    def tagged(name):
        return [item for item in titles if name in ((item.get('info') or {}).get('genre') or [])]
    for strict in (True, False):
        for gid, names in GENRE_NAMES:
            if str(gid) in found:
                continue
            for name in (names[:1] if strict else names[1:]):
                url = portrait.pick_photo(tagged(name), used)
                if url:
                    found[str(gid)] = url
                    used.add(url)
                    break
    return found


def fast_genre_photos(portrait, rpc, set_property, read, write, now, busy=lambda: False, wait=lambda seconds: False, workers=6, log=lambda text: None, seeds=None):
    """portrait.genre_photos, with the 24 TMDb Helper lookups run a few at a time instead of one after another (first launch: the sequential run took 15 to 30 s before a
    single tile had a picture; owner 2026-12-12 "search photos should be instant"). The saved set is applied at once, as before; the choice of one picture per genre
    (never the same one twice) is made in order afterwards, exactly as the shared function does."""
    import json
    try:cache = json.loads(read() or '{}')
    except ValueError:cache = {}
    categories = [(name, gid) for name, gid, _, _ in portrait.CATEGORIES]
    fresh = now() - cache.get('time', 0) < portrait.WEEK and all(str(gid) in cache.get('photos', {}) for _, gid in categories)
    photos = dict(cache.get('photos', {}))
    for gid, url in seed_genre_photos(portrait, seeds).items():     # nothing saved yet (a first launch): the shipped lists give the tiles a picture before any request
        if not photos.get(gid):
            photos[gid] = url
    for gid, url in photos.items():
        if url:set_property(portrait.GENRE_PHOTO + gid, url)
    if fresh:return photos
    waited = 0
    while busy():
        if waited % 5 == 0:
            log('Kodi Windows genre pictures: waiting, Kodi is busy (a video, a dialog or a Search in progress), %d s so far' % (waited * 2))
        waited += 1
        if wait(2):return photos
    stats = {'ok': 0, 'empty': 0, 'error': 0, 'slowest': 0.0, 'errors': {}}
    def look(gid):
        began = time.monotonic()
        try:
            files = (rpc('Files.GetDirectory', {'directory': portrait.genre_photo_path(gid), 'media': 'video', 'properties': ['art'], 'limits': {'start': 0, 'end': 6}}) or {}).get('files')
            stats['ok' if files else 'empty'] += 1
            return files
        except Exception as error:
            stats['error'] += 1
            stats['errors'][type(error).__name__] = stats['errors'].get(type(error).__name__, 0) + 1
            return None
        finally:
            stats['slowest'] = max(stats['slowest'], time.monotonic() - began)
    log('Kodi Windows genre pictures: asking TMDb Helper for %d genres, %d at a time' % (len(categories), workers))
    found = daemon_map(look, [gid for _, gid in categories], workers, wait)
    log('Kodi Windows genre pictures: lookups done: %(ok)d with pictures, %(empty)d empty, %(error)d failed %(errors)s, slowest %(slowest).1f s' % stats)
    if found is None:return photos        # Kodi is closing: nothing is waited for
    used = set()
    for (_, gid), files in zip(categories, found):
        photos[str(gid)] = portrait.pick_photo(files, used) or photos.get(str(gid), '');used.add(photos[str(gid)])      # no answer: the tile keeps the picture it has
    if any(found):write(json.dumps({'time': now(), 'photos': photos}))
    for gid, url in photos.items():
        if url:set_property(portrait.GENRE_PHOTO + gid, url)
    return photos


def watch_search(xbmc, xbmcgui, monitor, root, profile, log, clock=time.monotonic):
    """Runs on its own thread for the life of Kodi: while the Search page is up, feeds typing into the page and, once, loads the genre photos behind the tiles
    (the phone's service does both; without the second the tiles were colour only: owner, 2026-12-11). Never raises."""
    import json
    import sys
    from pathlib import Path
    try:
        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import searchbar
        import portrait
        home = xbmcgui.Window(10000)

        def send(text):
            query = text.replace('"', '')
            xbmc.executebuiltin('Skin.SetString(Windows.Search.Text,"%s")' % query)
            kind = home.getProperty('Portrait.Search.Type')
            home.setProperty('Portrait.Search.Query', query)
            path = search_results_path(query, kind, searchbar.results_path)
            home.setProperty('Portrait.Search.Path', path)
            if path:   # WIN-155: the PC's search took 25-30 s and no line said when the request started; its log lines now bracket it (no query text)
                log('Kodi Windows search: results path set (%d letters, kind %s, window %s)' % (len(query), kind or '-', xbmc.getInfoLabel('System.CurrentWindow') or '-'))

        import threading
        watch = SearchWatch(send)
        photos = {'started': False, 'go': threading.Event()}

        put_photo = localize_photos(Path(profile) / 'addon_data' / 'service.kodi.windows.bootstrap' / PHOTO_FOLDER, home.setProperty, log=lambda text: xbmc.log(text, xbmc.LOGINFO))

        def start_photos():
            store = str(Path(profile) / portrait.GENRE_PHOTOS)
            def read():
                try:
                    with open(store, encoding='utf-8') as f:return f.read()
                except OSError:return ''
            def write(text):
                try:
                    with open(store, 'w', encoding='utf-8') as f:f.write(text)
                except OSError:pass
            def rpc(method, params):
                return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
            busy = lambda: stream_wait.waiting(xbmc) or xbmc.getCondVisibility('!String.IsEmpty(Window(Home).Property(Portrait.Search.Query))')
            def both():
                try:   # the tiles get their pictures from the shipped lists straight away, before the first-launch wait and before any request
                    with open(str(Path(root) / 'addons/plugin.video.kodi.ios.watch/resources/seeds/listings.json'), encoding='utf-8') as handle:
                        for gid, url in seed_genre_photos(portrait, json.load(handle)).items():put_photo(portrait.GENRE_PHOTO + gid, url)
                except (OSError, ValueError):pass
                if not os.path.isfile(store):photos['go'].wait(PHOTO_DELAY)      # a saved set is applied at once; the first ever fetch waits a moment for Home, or until Search is opened
                began = clock()
                say = lambda text: log(text)   # PC #102: no line at all, so nothing showed whether this thread ran
                say('Kodi Windows genre pictures: started (saved set %s)' % ('found' if os.path.isfile(store) else 'none'))
                seeds = None
                try:
                    with open(str(Path(root) / 'addons/plugin.video.kodi.ios.watch/resources/seeds/listings.json'), encoding='utf-8') as handle:seeds = json.load(handle)
                except (OSError, ValueError):pass
                found = fast_genre_photos(portrait, rpc, put_photo, read, write, time.time, busy, monitor.waitForAbort, log=say, seeds=seeds)
                try:
                    say('Kodi Windows genre pictures: %d of %d tiles have an address after %.1f s' % (sum(1 for v in (found or {}).values() if v), len(found or {}), clock() - began))
                except Exception:
                    pass
                extra = str(Path(profile) / EXTRA_PHOTOS)
                def read_extra():
                    try:
                        with open(extra, encoding='utf-8') as f:return f.read()
                    except OSError:return ''
                def write_extra(text):
                    try:
                        with open(extra, 'w', encoding='utf-8') as f:f.write(text)
                    except OSError:pass
                extra_genre_photos(rpc, put_photo, read_extra, write_extra, portrait.pick_photo, busy, monitor.waitForAbort)
            threading.Thread(target=both, name='kodi-windows-genre-photos', daemon=True).start()

        state = {'was_open': False, 'left_for_tab': False, 'stale': '', 'until': 0.0, 'tries': 0, 'error': '', 'away': 0}

        def clear_box():
            """Empties the edit box. Returns the error's name, or '' (the PC 2026-12-12 round 2: the box kept its text and nothing was logged, so a failure is named in the log now)."""
            try:
                xbmcgui.Window(SEARCH_WINDOW).getControl(SEARCH_BOX_ID).setText('')
                return ''
            except Exception as error:
                return type(error).__name__

        def backspaces(text):
            """The second way: focus the box and press Backspace once per letter (a text box takes it like a key from the keyboard)."""
            xbmc.executebuiltin('SetFocus(%d)' % SEARCH_BOX_ID)
            for _ in range(len(text) + 2):
                xbmc.executebuiltin('Action(Backspace)')

        def forget():
            """A fresh Search page, as on the phone: the box, the chips' text and the results are cleared. The page may still be building when this runs, so for the next
            few seconds the old text is cleared again if it is still showing (PC 2026-12-12: "simpsons" was still in the box after Library, Movies and Settings); from the
            third look on the Backspace way is used as well."""
            state['stale'] = watch.sent or watch.seen
            state['until'] = clock() + 4.0
            state['tries'] = 0
            state['error'] = clear_box()
            watch.seen = watch.sent = ''
            watch.at = None
            home.setProperty('Portrait.Search.Type', '')       # the Movies / TV Shows chip goes back to All with the box (tester, package #82)
            send('')

        photos['started'] = True
        start_photos()      # the tiles' pictures are fetched in the background from start-up (PHOTO_DELAY), not when Search is first opened: the first visit had colour-only tiles (owner, 2026-12-12)
        while not monitor.waitForAbort(0.1 if (state.get('entered') is not None and clock() - state['entered'] < 3.0) or not state['was_open'] else 0.3):   # quick while the page has just opened: the first letters of a fast typist (tester, #85: "ava" gave "va")
            if not xbmc.getCondVisibility(SEARCH_PAGE):
                if state['was_open']:
                    state['entered'] = None
                    if xbmc.getCondVisibility(TAB_PAGES):
                        state['left_for_tab'] = True     # went to Home, Library ...: the next visit starts empty. Back from a title page keeps the results.
                    elif not xbmc.getCondVisibility(TITLE_OR_PLAYER):
                        # Anywhere else (Settings, Accounts, a sign-in page ...) for two looks in a row: also a fresh start (PC 2026-12-12: after the AllDebrid sheet, Settings
                        # and Home the box still held "simpsons movie" and typing was appended). Two looks, so the moment between Search and a title page is not taken for leaving.
                        state['away'] += 1
                        if state['away'] >= 2:state['left_for_tab'] = True
                continue
            state['away'] = 0
            if state['left_for_tab']:
                state['left_for_tab'] = False
                forget()
            if not state['was_open'] or state.get('entered') is None:
                state['entered'] = clock()
            state['was_open'] = True
            if clock() - state['entered'] < 3.0 and not xbmc.getCondVisibility('Control.HasFocus(%d)' % SEARCH_BOX_ID):
                xbmc.executebuiltin('SetFocus(%d)' % SEARCH_BOX_ID)     # typed letters acted as hotkeys when the box had no focus (tester, package #82)
            if state['stale']:
                shown = typed_text(xbmc)
                if shown and shown == state['stale'] and clock() < state['until']:
                    state['tries'] += 1
                    state['error'] = clear_box() or state['error']
                    if state['tries'] >= 3:
                        backspaces(shown)
                    watch.seen = watch.sent = ''
                elif clock() >= state['until'] or not shown:
                    log('Kodi Windows search box: %s after %d look(s)%s' % ('cleared' if not shown else 'still shows the old text', state['tries'],
                                                                          (' (setText error %s)' % state['error']) if state['error'] else ''))
                    state['stale'] = ''
            photos['go'].set()
            if xbmc.getCondVisibility(OVER_SEARCH):
                continue    # owner 2026-12-21: a menu or the Stream card over the page read as an empty box, so the results were cleared and searched again
            watch.tick(clock(), typed_text(xbmc))
    except Exception as error:
        log('Kodi Windows search watch stopped: %s %s' % (type(error).__name__, str(error)[:100]))


# ---- Home rows kept on disk, as on the phone (ISSUE-WIN-33) ----
WATCH_ADDON = 'plugin.video.kodi.ios.watch'
FUSE = 'skin.arctic.fuse.3'


def with_unaired(seeds):
    """The shared row loader adds `hide_unaired=true` to a row's path, so a shipped list (made without it) never matched a row and only the heroes were seeded (PC: hero 10 s, rows
    14 s). The same list is offered under both spellings."""
    out = dict(seeds)
    for url, items in seeds.items():
        out.setdefault(url + ('&' if '?' in url else '?') + 'hide_unaired=true', items)
    return out


LANGUAGE_STAMP = 'KodiReimagined.HelperLanguage'      # reimagined_language.STAMP: new at every language change


def shipped_rows(xbmc, load):
    """The starter rows shipped in the app are English: with another language the rows ask TMDb Helper instead."""
    return {} if xbmc.getLanguage(xbmc.ISO_639_1) in ('es', 'fr', 'de', 'it', 'pt') else load()


def run_listing_cache(xbmc, xbmcgui, monitor, root, profile, log):
    """The phone's listing cache, run from the Windows service (the shared `portrait.listing_cache` and the watch add-on's `ios_cache`, used here, never edited). Every Home /
    Movies / TV row is kept as a small file in the profile; the skin's `$VAR[Portrait_Cache_Row_*]` reads the copy at once (the flag `PortraitCache.<key>` says one exists) and the
    copies are refreshed from TMDb Helper in the background, one row at a time, never while a video plays. The first open is filled from the lists shipped in the app. Without it
    every row asked TMDb Helper live on every start: 39 s to the first rows on the owner's PC on the second launch. Blocks for the life of Kodi: run it on a thread. Never raises."""
    import importlib.util
    import json
    import sys
    from pathlib import Path
    try:
        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import portrait
        watch = Path(root) / 'addons' / WATCH_ADDON
        spec = importlib.util.spec_from_file_location('ios_cache', str(watch / 'resources/lib/ios_cache.py'))
        cache = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cache)

        def fetch(url):
            for _ in range(2):      # a language change while TMDb Helper answers: that list is in the old language, so it is asked for again and never saved
                asked = home.getProperty(LANGUAGE_STAMP)
                answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                                                                   'params': {'directory': url, 'media': 'video', 'properties': cache.PROPERTIES}})))
                if home.getProperty(LANGUAGE_STAMP) == asked:
                    break
            if 'error' in answer:
                # PC #122: two Home rows failed with "Invalid params" at every launch and the log could not say which; the kind of list (info=...) and the address length are added (no ids).
                import re
                kind = re.search(r'info=(\w+)', url or '')
                raise RuntimeError('%s [%s, %d chars]' % (str(answer['error'].get('message') or answer['error'])[:90], kind.group(0) if kind else 'no info', len(url or '')))
            return answer.get('result')

        copies = cache.Store(str(Path(profile) / 'addon_data' / WATCH_ADDON / 'listings'))
        flags = cache.Flags(xbmc.getCondVisibility, xbmc.getInfoLabel, xbmc.executebuiltin)
        home = xbmcgui.Window(10000)
        log('Kodi Windows listing cache: %d copies in the profile at start, %d of them with their skin flag on' % (
            len(copies.keys()), sum(1 for key in copies.keys() if flags.any_on(key))))
        state = {'quick': not copies.keys()}     # an empty store is a first open: copies are made at once, not after the usual wait

        def first():
            home.setProperty('KodiIOS.RowsReady', '1')
            state['quick'] = False

        def warm(current):
            # TMDb Helper fetches the details of the hero titles in the background, so a title page opens with its cast and crew ready (the PC's first open took 7.7 s).
            import details_warm
            heroes = [(copies.load(key) or {}).get('items') for key, _ in current if key.startswith('hero.')]
            details_warm.run(details_warm.collect(heroes, []), str(profile), lambda url: xbmc.executebuiltin('RunPlugin(%s)' % url), monitor.waitForAbort,
                             lambda: xbmc.getSkinDir() != FUSE or stream_wait.waiting(xbmc), log=lambda text: log('Kodi Windows ' + text))
            rows = [(copies.load(key) or {}).get('items') for key, _ in current if not key.startswith('hero.')]
            warm_shows(heroes + rows)

        def warm_shows(rows):
            # PC #119 / #122: the show pages' seasons and first-season episodes too. TMDb Helper's own call both builds them and (showcache.py) saves the listing, so the first click draws at once.
            import json
            import show_warm
            show_warm.run(show_warm.shows(rows), str(profile), lambda path: (json.loads(xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': path, 'media': 'video', 'properties': ['season', 'episode'], 'limits': {'start': 0, 'end': 60}}}))).get('result') or {}).get('files') or [],
                          monitor.waitForAbort, lambda: xbmc.getSkinDir() != FUSE or xbmc.getCondVisibility('Player.HasVideo'), log=lambda text: log('Kodi Windows ' + text))

        def warm_at_launch():
            # PC #122 (log): `warm` above runs only when the listing cache MADE copies, so with copies already saved it never ran. This runs once a launch, after the rows have settled.
            if monitor.waitForAbort(45):
                return
            try:
                warm_shows([(copies.load(key) or {}).get('items') for key in copies.keys()])
            except Exception as error:
                log('Kodi Windows show warm: not run (%s)' % type(error).__name__)
        import threading
        threading.Thread(target=warm_at_launch, name='kodi-windows-show-warm', daemon=True).start()

        import net_wait         # after an internet drop the rows fill again by themselves (there is no refresh button)
        net = net_wait.Net(portrait.bounded(fetch), monitor.waitForAbort, lambda answer: bool(cache.from_rpc(answer)), log=lambda text: log('Kodi Windows listing cache: ' + text))
        portrait.listing_cache(
            after=warm, cache=cache, store=copies, flags=flags, log=lambda text: log('Kodi Windows listing cache: ' + text),
            seed=lambda current: cache.seed(current, copies, flags, shipped_rows(xbmc, lambda: with_unaired(cache.load_seeds(str(watch))))),
            lists=lambda: wanted(xbmc, cache.targets(*portrait.cache_lists(profile, lambda s: xbmc.getInfoLabel(portrait.spotlight_path(s)),
                                                                     lambda tab: xbmc.getInfoLabel(portrait.page_of(tab))))),
            fetch=net.fetch, wait=net.wait,
            busy=lambda: xbmc.getSkinDir() != FUSE or xbmc.getCondVisibility('Player.HasVideo'),
            quick=lambda: state['quick'], first=first)
    except Exception as error:
        log('Kodi Windows listing cache not running: %s %s' % (type(error).__name__, str(error)[:100]))


MENU_ROWS = tuple(range(5001, 5014)) + tuple(range(15001, 15013)) + tuple(range(25001, 25013))


def watch_menu_slot(xbmc, xbmcgui, monitor, pause=0.2):
    """The long-press menu is a dialog, and with a dialog open Kodi answers no Container(id) question, so the menu cannot ask the page where the pressed poster is. While Home
    is on top this notes the focused row item's place across the screen (Container(id).Position, 0 = leftmost) in Window(Home).Property(Portrait.MenuSlot); the menu reads it and
    opens beside that poster. Skips while a dialog or a video is up. Blocks: run on a thread."""
    home = xbmcgui.Window(10000)
    last = None
    while not monitor.waitForAbort(pause):
        try:
            if not xbmc.getCondVisibility('Window.IsActive(home) + !Window.IsVisible(contextmenu) + !Player.HasVideo'):
                continue
            control = xbmc.getInfoLabel('System.CurrentControlId')
            if not control.isdigit() or int(control) not in MENU_ROWS:
                continue
            slot = xbmc.getInfoLabel('Container(%s).Position' % control)
            if slot.isdigit() and slot != last:
                home.setProperty('Portrait.MenuSlot', slot)
                last = slot
        except Exception:
            pass
