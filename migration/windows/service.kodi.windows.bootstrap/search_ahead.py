"""Windows: the sources of a title are looked for while its page is open, so that Play finds the list ready (own_prefetch.py, the phones' title_watch).

A page here is the film page, a focused episode on a show page, or the sheet that asks how to watch. A poster in a list is none: the mouse passes over many. The PC's own rules:
- with a debrid service signed in: next_ahead.allowed() keeps the rules for P2P and the VPN;
- with none signed in the hosted files are the route, and their sites are asked from an open page too (Sir allowed it on 2026-12-31, hosted_open_page.py): only after the page has stood
  still for QUIET seconds, one search per film in ten minutes, never 111477 (Play asks it, as before), and it ends when the page is left. The log counts them per hour;
- it begins once the page is there, nothing scrolls and no key or mouse was used for a moment; one search at a time, in a thread of its own;
- a press on Play does not stop it: the play waits for the search that is running (own_prefetch.take), or takes its hosted files over while it goes on. Nothing new starts then, the play searches by itself;
- it gives way to a page that scrolls (laptop, 2026-12-30: 31 pictures a second against 60): no request starts and no answer is read meanwhile, and Kodi is asked nothing;
- the debrid link is only asked for when the play takes that quality without a question, and no start of the file is read: a play on a PC never uses one (own_play.cached).
shared_jobs.py starts it. Python 3.8."""
import json
import threading
import time

clock = time.monotonic
QUIET = 1.5      # s without a key or the mouse
HELD = 10        # s it waits for that at most
CLOSING = .7     # s a page may be gone before that counts as left: Play closes it first, and Kodi's circle comes a moment later
PRESSED = 12     # s that circle stands for the press on Play, until our own note of it is there (the sheet takes 1 to 2 s, once 9.5)
ASKED = .5       # s an answer of Kodi holds: the search asks "go on?" 20 times a second, and each question to Kodi waits for its drawing


def services():
    """-> (AllDebrid's key, the services signed in)."""
    import debrid_pick
    import debrid_token
    token = debrid_token.get()
    return token, debrid_pick.services(alldebrid_token=token)


def allowed(pool):
    import next_ahead
    return next_ahead.allowed(pool)


def by_ids(info):
    """The film of an open film page by its TMDb number, or None. The page of a film from a TMDb Helper list does not always give the play address of its row (Laptop tester, 2026-12-31)."""
    tmdb = info('ListItem.Property(tmdb_id)') or info('ListItem.UniqueID(tmdb)')
    if not str(tmdb).isdigit() or (info('ListItem.Property(tmdb_type)') or info('ListItem.DBType')) != 'movie':
        return None
    imdb = str(info('ListItem.IMDBNumber'))
    return {'type': 'movie', 'tmdb': tmdb, 'title': info('ListItem.Title'), 'year': info('ListItem.Year'), 'imdb': imdb if imdb.startswith('tt') else ''}


def page_values(kit):
    """The title whose page is open, or None."""
    import own_prefetch
    film = kit.see('Window.IsActive(movieinformation)')
    values = own_prefetch.focused_values(kit.xbmc.getInfoLabel) if film or kit.see('Window.IsActive(videos)') else None
    if film and not values:
        values = by_ids(kit.xbmc.getInfoLabel)
    return values if values and (film or values.get('type') == 'episode') else None


PAGE_FILM = 'KodiIOS.PageFilm'      # Home: the film whose page is open, for the sheet that Play opens (ios_watch_dialog.early_sheet)


def note_page(kit, values, now=time.time):
    """Play closes the page, and TMDb Helper asks for these details anew: 0.7 s before the sheet, once 8 s (laptop, 2026-12-31)."""
    if values and values.get('type') == 'movie' and values.get('title') and kit.see('Window.IsActive(movieinformation)'):
        kit.home.setProperty(PAGE_FILM, json.dumps(dict({name: str(values.get(name) or '') for name in ('tmdb', 'title', 'year', 'imdb')},
                                                        poster=str(kit.xbmc.getInfoLabel('ListItem.Art(poster)')), at=now())))


def sheet_values(kit):
    """The title of the sheet that asks how to watch. A tap leaves a note without a name too; that play is searching already."""
    import own_prefetch
    values = own_prefetch.hint_values(lambda: kit.home.getProperty('KodiIOS.TitleHint'))
    return values if values and values.get('title') else None


def waiting(kit, opening):
    """opening(kit), but only until the film of that press has had its picture. The note of the press counts for 45 s: whoever stopped the film and opened the next page within that
    time got no search there (Laptop tester, 2026-12-31: 4 of 4 pages)."""
    spent = ['']

    def answer(kit):
        wanted = kit.home.getProperty('KodiIOS.OpenWanted')
        if wanted and kit.see('Player.HasVideo') and not kit.see('Player.Caching'):
            spent[0] = wanted
        return not (wanted and wanted == spent[0]) and opening(kit)
    return answer


def reader(kit, opening):
    last, gone = [None], [None]

    def closing():
        """The page has gone this moment, or Kodi waits for what was pressed on it: the play takes over what was found, and its sites are not asked twice (tester, 2026-12-31)."""
        gone[0] = clock() if gone[0] is None else gone[0]
        return clock() - gone[0] < CLOSING or (clock() - gone[0] < PRESSED and kit.see('Window.IsActive(busydialog)'))

    def read():
        pressed = opening(kit)
        if kit.see('Player.HasVideo'):
            last[0] = None
        elif pressed:      # Play was pressed: its card lies over the page. What runs goes on
            last[0] = sheet_values(kit) or last[0]
        else:
            values = page_values(kit) or sheet_values(kit)
            if values is None and last[0] and closing():
                return last[0]
            gone[0], last[0] = None, values
            note_page(kit, values)
        return last[0]
    return read


def unlock(store, key, request, rows, values, token, pool, cancel, log, kept=None, auto=None, fit=None):
    import integrated_stream
    import next_ahead
    import own_prefetch
    rows = next_ahead.wanted_first(rows, kept, auto) if pool else []
    if rows:
        own_prefetch.unlock_best(store, key, request, rows, token, integrated_stream.resolve, None, cancel, log=log, episode=values.get('type') == 'episode', fit=fit)


def give_way_to_scrolling(scrolling=None, wait=time.sleep):
    """The pace of a search nobody waits for: waits while a page scrolls, never longer than give_way.SCROLL_LIMIT at a time."""
    import give_way
    moves, began = scrolling or give_way.scrolling, clock()
    while moves() and clock() - began < give_way.SCROLL_LIMIT:
        wait(give_way.STEP)


def seldom(kit, rule):
    """kit.see(rule), asked at most every ASKED seconds and never while a page scrolls: the last answer counts until then."""
    import give_way
    last = [None, False]

    def answer():
        now = clock()
        if last[0] is None or (now - last[0] >= ASKED and not give_way.scrolling()):
            last[:] = [now, kit.see(rule)]
        return last[1]
    return answer


def title_of(values):
    import own_prefetch
    import source_match
    import web_name
    return own_prefetch.tmdb_title(values, source_match.tmdb_key(), lambda url: web_name.urlopen(url, timeout=6).read())


def look(kit, values, cancel, still=False, count=None):
    import independent_sites
    import own_pipeline
    import own_play
    import own_prefetch
    log = kit.log
    token, pool = services()
    if not pool:
        if still:      # not from the sheet, whose play searches already, nor on a page somebody is busy on
            look_hosted(kit, values, cancel, count)
        return
    why = allowed(pool)
    if why:
        log('search ahead: not run (%s)' % why)
        return
    episode = values.get('type') == 'episode'
    store = own_prefetch.Store(own_play.profile_dir() or str(kit.profile))

    def after(request, rows, key):
        import last_release
        import stream_quality
        kept, auto = own_play.kept_quality(values), stream_quality.auto_on()
        if kept or auto:
            fit = own_play.connection_fit(request, last=last_release.get(own_play.profile_dir(), values.get('tmdb')) if episode else '')
            unlock(store, key, request, rows, values, token, pool, cancel, log, kept=kept, auto=auto, fit=fit)

    own_prefetch.prefetch(values, store, lambda v: own_pipeline.request_from_params(v, enrich=own_play.tv_details if episode else None, offset=own_play.season_offset),
                          lambda request, cancel=None, timeout=0: independent_sites.search_all(request, cancel=cancel, timeout=timeout, pace=give_way_to_scrolling), pool, cancel, log=log, lookup=title_of, after=after)


def look_hosted(kit, values, cancel, count):
    """The hosted files of the open page (hosted_open_page.py)."""
    import free_http
    import hosted_open_page
    import hosted_sources
    import own_pipeline
    import own_play
    import own_prefetch
    import stream_quality
    import stream_spare
    log, key = kit.log, own_prefetch.key_of(values)
    if not free_http.eligible(has_debrid=False) or not hosted_sources.enabled(profile=own_play.profile_dir()):
        log('search ahead: not run (the hosted files are not the route)')
        return
    if not hosted_open_page.due(kit.home, key):
        log('search ahead: not run (this title was looked for in the last ten minutes)')
        return
    if not values.get('title'):
        values = dict(values, title=title_of(values) or '')
    request = own_pipeline.request_from_params(values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
    if request is None or cancel():
        return
    held = stream_spare.slow(kit.home)
    if held:
        request = dict(request, slow_hosts=held)

    def fetch(url, **options):
        give_way_to_scrolling()
        return hosted_sources.default_fetch(url, **options)
    if cancel() or not hosted_open_page.due(kit.home, key):      # Play was pressed during the look-ups above: it asks the sites itself
        return
    if not count.room():
        log('search ahead: not run (%d such searches in the last hour are enough; Play searches as always)' % hosted_open_page.AN_HOUR)
        return
    log('search ahead: hosted files, %d such searches in the last hour' % count.one())
    hosted_open_page.look(key, request, cancel, kit.home, lambda asked, stop: hosted_sources.start(asked, fetch=fetch, cancel=stop, log=log, has_debrid=False, part=hosted_sources.AHEAD, note=False),
                     kept=own_play.kept_quality(values), auto=stream_quality.auto_on(), log=log)


def run(kit):
    import hosted_open_page
    import own_prefetch
    import shared_jobs
    opening, one, count = waiting(kit, shared_jobs.opening), threading.Lock(), hosted_open_page.Count()

    def job(values, stop):
        video = seldom(kit, 'Player.HasVideo')
        cancel = lambda: stop.is_set() or kit.monitor.abortRequested() or video()
        try:
            sheet = values.get('_hint')
            began, still = clock(), False
            while not sheet and not cancel():      # the page first: it is there, it stands still, and nobody is busy on it
                if kit.gentle.waitForAbort(.25) or opening(kit):
                    return
                still = kit.xbmc.getGlobalIdleTime() >= QUIET
                if still or clock() - began >= HELD:
                    break
            while not one.acquire(False):      # the one before this lets go of its sites
                if kit.monitor.waitForAbort(.25) or cancel():
                    return
            try:
                if not cancel() and (sheet or not opening(kit)):
                    look(kit, values, cancel, still, count)
            finally:
                one.release()
        except Exception as error:      # noqa: BLE001 - Play searches by itself then
            kit.log('search ahead: stopped (%s)' % type(error).__name__)

    def start(values):
        stop = threading.Event()
        threading.Thread(target=job, args=(values, stop), daemon=True).start()
        return stop
    watcher = own_prefetch.Watcher(reader(kit, opening), start, clock=clock)
    while not kit.monitor.waitForAbort(.5):
        watcher.tick()
    watcher.stop()
