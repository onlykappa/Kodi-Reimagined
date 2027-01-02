"""Library › Sports: the landing page (DEC-054, DEC-057; sports_page.py draws it, approved board 2).

The page opens at once (the tiles with "Checking…" lines), asks the provider for the overview in a thread and fills the tiles;
the refresh button asks again; no add-on answering shows "Can't load sports right now" with one Try again button. The tiles open
Live Now, Upcoming and Leagues. A page that is not built yet is never started: an unknown RunScript name would run the recovery
script, so the tile says it is coming instead.
"""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import sports_model as sm  # noqa: E402
import wide_page
import sports_page as sp  # noqa: E402
import sports_filter as sf  # noqa: E402
from sports_routes import available  # noqa: E402,F401  (the page tests and the tiles use it)
from reimagined_words import day_month, t, thousands

ROUTES = {sp.LIVE: 'sports_live', sp.UPCOMING: 'sports_upcoming', sp.LEAGUES: 'sports_leagues', sp.SEE_ALL: 'sports_upcoming'}
BACK_KEYS = (9, 10, 92, 110)
DESK_RELOAD_EVERY = 60   # Windows: seconds between real data reloads while the hub is open
REFRESH_EVERY = 15   # seconds between the hub's own refreshes while it is open
ERROR = {'state': 'error', 'sub': 'Not updated', 'err.title': 'Can’t load sports right now',
         'err.text': 'The sports add-ons didn’t answer. Check the connection, then try again.', 'err.button': 'Try again'}


def last_seen_day(at):
    """'Fri Nov 28' in English, 'Vie 28 nov' in another language."""
    day = day_month(at)
    if day.endswith(time.strftime(' %b', at)):
        return time.strftime('%a %b ', at) + str(at.tm_mday)
    return t(time.strftime('%a', at)) + ' ' + day


def sports_line(names):
    """'Football', 'Football and Hockey', 'Football, Basketball and 2 more' (sports in the app's order)."""
    names = sorted(set(names), key=lambda s: (sm.SPORT_ORDER.index(s) if s in sm.SPORT_ORDER else len(sm.SPORT_ORDER), s))
    if len(names) <= 1:
        return names[0] if names else ''
    if len(names) == 2:
        return t('%s and %s') % tuple(names)
    return t('%s, %s\nand %d more') % (names[0], names[1], len(names) - 2)   # explicit break: "1 / more" must not be split


def _lines(props, key, text, limit=0):
    """The tile's one detail line (the slim tiles of the owner's 2026-11-20 request have room for one; d2 stays empty)."""
    props[key + '.d1'] = str(text).replace('\n', ' ')
    props[key + '.d2'] = ''
    props[key + '.lines'] = '1'


def _next_game(start, now, offset):
    """('Next at 7:30 PM', '9 more today') or ('Next tomorrow', '8:15 PM') for the Upcoming tile's two lines."""
    day = sm.day_label(start, now, offset)
    if day == t('Today'):
        return t('Next at %s') % sm.clock_text(start, offset), ''
    return t('Next %s') % (day.lower() if day == t('Tomorrow') else day), sm.clock_text(start, offset)


def props_for(overview, now, offset):
    """Every window property of a loaded page, from the provider's overview."""
    props = {'state': 'ok', 'sub': sm.updated_text(overview['updated'], now, offset),
             'live.title': t('Live Now'), 'up.title': t('Upcoming'), 'lg.title': t('Leagues'),
             'edit.label': t('Edit'), 'edit.on': ''}   # the Edit button's plain state; the page's thread sets the filtered one
    if overview.get('live'):
        props['live.mode'] = 'live'
        props['live.badge'] = t('%d live') % overview['live']
        props['live.title'] = t('Live right now')
        props['live.detail'] = sports_line(overview.get('live_sports') or []).replace('\n', ' ')
    else:
        props['live.mode'] = 'idle'
        props['live.badge'] = ''
        props['live.title'] = t('Nothing live right now')
        text = ''
        if overview.get('starting'):   # kicked off, ESPN has not flipped them to live yet
            props['live.title'] = t('Games are starting')
            text = t('%s kicked off. Scores appear in a moment.') % sm.count_text(overview['starting'], 'game')
        if overview.get('next') is not None and not overview.get('starting'):
            day = sm.day_label(overview['next'], now, offset)
            when = '' if day == t('Today') else t(' tomorrow') if day == t('Tomorrow') else ' ' + day
            text = t('Next game starts%s at %s.') % (when, sm.clock_text(overview['next'], offset))
        props['live.detail'] = text
    if overview.get('next') is None:
        _lines(props, 'up', t('No games coming up'))
    else:
        total = overview.get('upcoming')
        if total:   # "59 games · 2 more today" (mockup A1)
            _lines(props, 'up', sm.count_text(total, 'game'))   # "157 games"; the day's count is on the page itself
        else:
            first, second = _next_game(overview['next'], now, offset)
            if not second and overview.get('more_today'):
                second = t('%d more today') % overview['more_today']
            _lines(props, 'up', first)   # one short line; the Live now card already says when the next game starts
    _lines(props, 'lg', sm.count_text(overview.get('leagues') or 0, 'league'))
    return props


DESK = wide_page.wide()   # the Windows desktop home (approved board round 3b): one Live Now box with the count, Leagues a plain tile, Refresh button, Finished today


def desk_props(props, overview, now, offset):
    """The desktop wording over the shared properties (the phone's stay as they are)."""
    out = dict(props)
    out['dim'] = ''
    for key in ('up.day', 'up.n', 'up.until'):
        out[key] = ''
    live = overview.get('live') or 0
    if live:
        out['live.title'] = t('%d game on' if live == 1 else '%d games on') % live
        out['live.detail'] = t('Tap to see them all')
    else:
        out['live.detail'] = (props.get('live.detail') or '').rstrip() + (' ' if props.get('live.detail') else '') + t('Tap to open anyway.')
    out['lg.d1'] = t('%s \u00b7 pick one to see only its games') % sm.count_text(overview.get('leagues') or 0, 'league')
    nxt = overview.get('next_game')
    if nxt:
        import sports_rows
        if nxt.get('home', {}).get('name'):
            who = '%s v %s' % (sports_rows.team_name(nxt['away']), sports_rows.team_name(nxt['home']))
        else:
            who = str(nxt['away'].get('name') or nxt.get('title') or '')
        out['up.d1'] = t('Next: %s \u00b7 %s') % (who, sm.clock_text(nxt['start'], offset))
        left = overview.get('today_left') or 0
        if left:
            until = sm.until_text(nxt['start'], now)
            out['up.d2'] = t('Today %s%s') % (sm.count_text(left, 'game'), ' \u00b7 ' + until if until else '')
            out['up.day'], out['up.n'], out['up.until'] = t('Today'), sm.count_text(left, 'game'), until
        else:
            out['up.d2'] = t('Next %s') % sm.day_label(nxt['start'], now, offset).lower()
            out['up.day'], out['up.n'], out['up.until'] = '', '', ''
    seen = overview.get('live') or overview.get('upcoming') or 0
    out['seen'] = t('Last seen %s \u00b7 %s') % (last_seen_day(time.gmtime(now + offset)), sm.count_text(seen, 'game')) if seen else ''
    finished = overview.get('finished_today')
    out['fin.count'] = sm.count_text(finished, 'game') if finished else ''
    return out


KICKOFF_GRACE = 600   # ESPN keeps a game "pre" for a few minutes after kickoff (rig, 2026-11-29: 2:54 after a 1 PM kickoff, four games still pre): it stays in the lists, not gone


def up_next(games, now, offset, count=sp.NEXT_ROWS):
    """The games for the hub's Up next: today's games that have not started, soonest first (owner, 2026-11-20: today's only, not every game)."""
    return sorted((g for g in games if g.get('state') == 'upcoming' and g['start'] >= now - KICKOFF_GRACE and sm.day_label(g['start'], now, offset) == t('Today')),
                  key=lambda g: g['start'])[:count]


def _badge_letters(team):
    code = str(team.get('code') or '').strip()
    if code and code != '???':
        return code[:4].upper()
    words = [w for w in str(team.get('short') or team.get('name') or '').replace('-', ' ').split() if w]
    return (''.join(w[0] for w in words[:3]) or '?').upper()


def next_props(games, now, offset, crests=None, count=sp.NEXT_ROWS):
    """The Up next rows (sports_rows: logos, short names, records, league tag, time) for today's games still to come. With none left today the
    section says so in one line (next.empty) instead of vanishing."""
    import sports_rows
    coming = up_next(games, now, offset, count)
    props = {'next.empty': '' if coming else t('No more games today')}
    for n in range(count):
        game = coming[n] if n < len(coming) else None
        pos = ('only' if len(coming) == 1 else 'first' if n == 0 else 'last' if n == len(coming) - 1 else 'mid') if game else ''
        row = sports_rows.row_props(game, now, offset, crests, pos)
        for key in sports_rows.KEYS:
            props['next.%d.%s' % (n, key)] = row.get(key, '')
        if DESK:   # the letters for a team whose crest has not come (a round badge, never an empty ring)
            props['next.%d.event.code' % n] = str(game.get('league') or '')[:4].upper() if game and row.get('lines') == '2' else ''
            for side in ('away', 'home'):
                props['next.%d.%s.code' % (n, side)] = _badge_letters(game[side]) if game and row.get('lines') == '1' else ''
    return props


def props_updating(last=None):
    """The same shape while the answer is on its way: the tiles stay, their small lines say so (approved board 7)."""
    props = dict(last or {})
    props.update({'state': 'ok', 'sub': t('Updating'), 'live.title': t('Live Now'), 'up.title': t('Upcoming'), 'lg.title': t('Leagues'),
                  'live.mode': props.get('live.mode') or 'idle', 'live.badge': '',
                  'live.title': props.get('live.title') or t('Checking what is on'), 'live.detail': props.get('live.detail', '')})
    _lines(props, 'up', t('Checking games'))
    _lines(props, 'lg', t('Checking leagues'))
    if DESK:   # the last seen data is not shown as live while the answer is on its way (board 3b)
        props.update({'sub': t('Updating\u2026'), 'live.mode': 'idle', 'live.title': t('Updating\u2026'), 'dim': 'true',
                      'live.detail': (props.get('seen') or t('The last answer is being replaced.'))})
    return props


def load(provider, now=None, offset=None, refresh=False, lap=None):
    """The properties for the page: refresh first when asked; no answer at all gives the can't-load state."""
    now = int(time.time()) if now is None else now
    offset = sm.device_offset(now) if offset is None else offset
    try:
        if refresh:
            provider.refresh()
        overview = provider.overview()
        if lap:lap('load: overview')   # ISSUE-626: "load" was 18.4 s on the owner's first tap (build 1041); which of these three steps it is was not logged
        try:
            games = provider.upcoming_games()
            if lap:lap('load: upcoming')
            overview['upcoming'] = len([g for g in games if g['start'] >= now - KICKOFF_GRACE])   # the tile says "59 games"
            overview['starting'] = len([g for g in games if now - KICKOFF_GRACE <= g['start'] < now])
            if DESK:   # board 3b: the Upcoming tile names the next game and counts today's, from the same list (no new request)
                coming = sorted((g for g in games if g.get('state') == 'upcoming' and g['start'] >= now - KICKOFF_GRACE), key=lambda g: g['start'])
                overview['next_game'] = coming[0] if coming else None
                overview['today_left'] = len([g for g in coming if sm.day_label(g['start'], now, offset) == t('Today')])
        except Exception:
            pass
        found = props_for(overview, now, offset)
        if DESK:
            found = desk_props(found, overview, now, offset)
        if lap:lap('load: props')
        return found
    except sm.SportsUnavailable:
        return {k: t(v) for k, v in ERROR.items()}


def draw_first(page, provider_module, laps=None):
    """Before the page opens: when an answer is on the phone, set the page's properties from it (no ESPN request, no thread), so the first frame the person
    sees is the real hub. Returns True when it did. Never raises. `laps` (a list) gets (step, ms) pairs: owner, build 659 (log 4a05fc8f): the hub's first
    frame took 5.4-5.8 s three times from the saved answer while the same work takes about 55 ms on a computer; the log now says which step it is."""
    began = time.monotonic()

    def lap(step):
        if laps is not None:
            laps.append((step, (time.monotonic() - began) * 1000))
    try:
        if getattr(provider_module, 'nothing_saved', lambda: False)():
            return False
        provider = provider_module.get()
        lap('provider')
        if not getattr(provider, 'has_answer', lambda: False)():
            return False
        import sports_provider
        with sports_provider.saved_only(provider):   # ISSUE-702: the first frame never waits for ESPN, whatever age the saved answer is
            lap('saved answer')
            now = time.time()
            props = load(provider, now=now, lap=lap)
            lap('load')
            if props.get('state') != 'ok':
                return False
            props.update(sf.edit_state(provider))
            if sf.none_selected(provider):
                props['fin.count'] = ''   # Windows: with every league off, 'Finished today' would count games the owner turned off
            lap('edit state')
            games = provider.upcoming_games()
            lap('upcoming')
            logos = {}
            try:      # the crests already saved on the device: the first frame shows them, never the teams' letters first (PC 2026-12-19)
                import sports_logos
                import sports_rows
                import xbmcvfs
                logos = sports_logos.saved_crests(xbmcvfs.translatePath('special://profile/'), sports_rows.crest_urls(up_next(games, now, sm.device_offset(now))))
            except Exception:   # noqa: BLE001
                logos = {}
            lap('saved crests')
            props.update(next_props(games, now, sm.device_offset(now), logos))
            page.logos = logos
            if props.get('edit.summary'):
                props['sub'] = '%s \u00b7 %s' % (props['edit.summary'], props.get('sub', ''))
            lap('next game')
            page.games = games
            page.last = props
            for key, value in props.items():
                page.setProperty(key, value)
            lap('properties')
            return True
    except Exception:
        return False


def run(args=()):
    import xbmc
    import xbmcgui
    import xbmcvfs
    import sports_provider
    log = lambda message: xbmc.log('Kodi iOS Sports: ' + message, xbmc.LOGINFO)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            import live_window
            if hasattr(self, 'stop') and not self.stop.is_set():
                return
            self.guard = live_window.Guard(self)   # controls only while this page is open
            try:
                import sports_warm
                sports_warm.start(lambda text: xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO))   # an Up next game opens without waiting for the game page's imports
                if DESK:   # the first open of Leagues took 2.4 s on a fresh start (a 78 ms reopen): that was the imports and the byte-code compile, so load them while the home is on screen
                    sports_warm.start(lambda text: xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO), modules=sports_warm.DESK_MODULES)
            except Exception:
                pass
            try:   # DEC-082: the Live channels row shows only when a playlist has sports channels
                import live_tv
                prof = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
                n = live_tv.sports_count(prof)
                self.setProperty('live.channels', t('%s channels') % thousands(n) if n else '')
            except Exception as error:
                log('live channels row (%s)' % type(error).__name__)
            self.stop = threading.Event()
            if not getattr(self, 'last', None):
                self.last = {}
                self.show(props_updating())   # nothing saved to draw: the tiles say so until ESPN answers
            home = xbmcgui.Window(10000)
            initial_owner = home.getProperty('KodiIOS.SportsNativeOwner')
            def watch_handoff():
                while not self.stop.wait(.1):
                    owner = home.getProperty('KodiIOS.SportsNativeOwner')
                    if owner and owner != initial_owner:
                        self.finish()
                        return
            threading.Thread(target=watch_handoff, daemon=True).start()
            import sports_fresh
            if sports_fresh.remembered(sports_provider.get()):
                self.fetch(False)   # last time's answer at once, the real one right behind it
            self.fetch(True)
            self.reloaded = time.monotonic()
            def refresh_loop():   # the hub keeps itself current: live count, next game, up next (owner: times must be live)
                import page_wait
                monitor = xbmc.Monitor()
                last = time.monotonic()
                while not page_wait.idle(self.stop, monitor, 1):
                    if time.monotonic() - last >= REFRESH_EVERY:
                        last = time.monotonic()
                        now = time.monotonic()
                        if DESK and now - self.reloaded >= DESK_RELOAD_EVERY:   # Windows: the data itself is re-read every minute while the hub is open, so "Updated N min ago" does not age on a page left open (PC test 2026-12-17: 14 min)
                            self.reloaded = now
                            self.fetch(True)
                        else:
                            self.fetch(False)
            threading.Thread(target=refresh_loop, daemon=True).start()
            if args and args[0] == 'scrolltest':   # started from Settings search ("scroll test"): the hub scrolls itself, part by part (ISSUE-429)
                def scroll_test():
                    import scroll_test as test
                    if not xbmc.Monitor().waitForAbort(3):   # the games are drawn first
                        test.start(self, xbmc, xbmcgui, log)
                threading.Thread(target=scroll_test, daemon=True).start()

        def show(self, props):
            for key, value in props.items():
                self.setProperty(key, value)

        def fetch(self, refresh):
            def work():
                try:
                    provider = sports_provider.get()
                    props = load(provider, refresh=refresh)
                    props.update(sf.edit_state(provider))
                    if sf.none_selected(provider):
                        props['fin.count'] = ''
                    if props.get('state') == 'ok':
                        self.games = provider.upcoming_games()
                        logos = getattr(self, 'logos', None)
                        if not logos:      # the first draw: the crests already saved on the device, so they never show as letters first
                            try:
                                import sports_logos
                                import sports_rows
                                logos = sports_logos.saved_crests(xbmcvfs.translatePath('special://profile/'),
                                                                  sports_rows.crest_urls(up_next(self.games, time.time(), sm.device_offset(time.time()))))
                            except Exception:   # noqa: BLE001
                                logos = {}
                        props.update(next_props(self.games, time.time(), sm.device_offset(time.time()), logos))
                    if props.get('state') == 'ok' and props.get('edit.summary'):   # "Showing NFL and NBA · Updated just now"
                        props['sub'] = '%s · %s' % (props['edit.summary'], props.get('sub', ''))
                except Exception as error:   # the page must never stay on "Updating"
                    log('could not load (%s)' % type(error).__name__)
                    props = {k: t(v) for k, v in ERROR.items()}
                if not self.stop.is_set():
                    if props.get('state') == 'ok':
                        self.last = props
                    self.show(props)
                    if props.get('state') == 'ok':   # the leagues' real logos: fetched once, kept on the phone; the rows draw first
                        try:
                            import sports_logos
                            import sports_rows
                            coming = up_next(self.games, time.time(), sm.device_offset(time.time()))
                            found = sports_logos.crests(xbmcvfs.translatePath('special://profile/'), sports_rows.crest_urls(coming))
                            if found and not self.stop.is_set():
                                self.logos = found
                                self.show(next_props(self.games, time.time(), sm.device_offset(time.time()), found))
                        except Exception as error:
                            log('crests (%s)' % type(error).__name__)
            if refresh and not self.last:   # with games already drawn the refresh is silent: no "Updating" over them (owner: the page must not look like it loads)
                self.show(props_updating(self.last))
            threading.Thread(target=work, daemon=True).start()

        def onAction(self, action):
            import gesture_note
            if not hasattr(self,'_gestures'):self._gestures=gesture_note.Tracker(lambda text:__import__('xbmc').log(text,__import__('xbmc').LOGINFO))
            self._gestures.feed(action)
            if action.getId() in BACK_KEYS:
                self.finish()
                if DESK:      # on the PC this page is a tab: Back goes to Home, as from the other tabs
                    xbmc.executebuiltin('ClearProperty(Portrait.Tab,home)')
                    xbmc.executebuiltin('ActivateWindow(Home)')

        def onClick(self, control):
            if control == sp.BACK:
                self.finish()
            elif control in (sp.REFRESH, sp.RETRY):
                self.show(props_updating(self.last))   # the person asked: say it is trying
                self.fetch(True)
            elif control == sp.edit_button.ID:
                import sports_edit
                if sports_edit.run():
                    self.fetch(False)
            elif control == sp.LIVE_CHANNELS:
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,live,sports)')
            elif control in ROUTES:
                route = ROUTES[control]
                if available(route):
                    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,%s)' % route)
                else:
                    log('%s is not built yet' % route)
                    xbmcgui.Dialog().notification('Sports', t('That page is coming in an update.'), xbmcgui.NOTIFICATION_INFO, 3000, False)
            elif sp.NEXT <= control < sp.NEXT + 4 * sp.NEXT_ROWS:   # an Up next row opens that game
                n = (control - sp.NEXT) // 4
                coming = up_next(getattr(self, 'games', []), time.time(), sm.device_offset(time.time()))
                if n < len(coming):
                    import sports_game
                    sports_game.run(coming[n], provider=sports_provider.get(), search=True)

        def finish(self):
            self.stop.set()
            self.guard.close()

    here = HERE
    skin = xbmcvfs.translatePath('special://skin/')
    began = time.monotonic()
    try:
        page = Page(sp.WINDOW, here, 'Default', '1080i')
    except RuntimeError:
        # Written while Kodi was running: its directory cache may not list it yet (build 173). Re-read and try once more.
        xbmcvfs.listdir(os.path.join(skin, 'portrait') + '/')
        page = Page(sp.WINDOW, here, 'Default', '1080i')
    made = (time.monotonic() - began) * 1000
    laps = []
    first = draw_first(page, sports_provider, laps)   # owner, build 623: "needs to be instant like every other page": the first frame already holds the games
    steps = ', '.join('%s %.0f' % (step, ms - (laps[n - 1][1] if n else 0)) for n, (step, ms) in enumerate(laps))
    log('hub: first frame %s (%.0f ms: window %.0f, %s)' % ('from the saved answer' if first else 'waits for ESPN', (time.monotonic() - began) * 1000, made, steps or 'no steps'))
    # No Crew window under the hub any more (owner, 2026-11-20: "no more Crew UI"): ESPN supplies the lists, and Crew's code runs only when a
    # game's page looks for its sources (sports_provider.crew_sources).
    try:
        import page_cover
        with page_cover.covering():   # the window under this opaque page stops drawing while it is open
            page.doModal()
    finally:
        if hasattr(page, 'stop'):
            page.stop.set()
    del page


if __name__ == '__main__':
    run(sys.argv[1:])
