"""Sports Upcoming (approved board 10). Only sports_provider supplies data; other pages follow in separate commits."""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import choice_sheet
import page_wait
import sports_model as sm
import sports_provider
import sports_rows
import sports_upcoming_page as page
import sports_filter as sf
import wide_page
from reimagined_words import t

_CACHE = None
BACK_KEYS = (9, 10, 92, 110)
DESK = wide_page.wide()   # the Windows desktop page (approved Upcoming board, round 3): the next 7 days, a day then a league at a time, 3 games a league and a "View all" row
DESK_DAYS, DESK_PER_LEAGUE = 7, 3
DESK_TAP = 47000   # the desktop page's tap areas: 47000 + 2 x the row's slot for a game row, one more for its "View all" row
DESK_KEYS = ('lg', 'vtext', 'vleague', 'vday', 'away.code', 'home.code')   # properties only the desktop page draws


def _badge(team):
    code = str(team.get('code') or '').strip()
    if code and code != '???':
        return code[:4].upper()
    words = [w for w in str(team.get('short') or team.get('name') or '').replace('-', ' ').split() if w]
    return (''.join(w[0] for w in words[:3]) or '?').upper()


def _league_name(game):
    name, code = str(game.get('league_name') or ''), str(game.get('league') or '')
    return name if name and len(name) <= 22 else code


def desk_rows(shown, now, offset, logos, view=None):
    """The desktop list: [(day, [games])] cut to the next 7 days, each day split by league (the league with the soonest game first), 3 games a league then one
    "View all N games" row; no day totals, no sources. view = (league code, day label) lists that league's games that day in full (what "View all" opens)."""
    rows = []
    soon = [g for g in shown if now < g['start'] < now + DESK_DAYS * 86400]
    for day, entries in sm.group_by_day(soon, now, offset):
        if view and view[1] != day:
            continue
        by = {}
        for game in entries:
            by.setdefault(game['league'], []).append(game)
        first = True
        for code, games in by.items():
            if view and view[0] != code:
                continue
            for n, game in enumerate(games if view else games[:DESK_PER_LEAGUE]):
                row = sports_rows.row_props(game, now, offset, logos, '')
                row.update({'game': game, 'day': day if first else '', 'day.count': '', 'firstday': 'true' if not rows else '',
                            'lg': _league_name(game) if n == 0 else '',
                            'away.code': _badge(game['away']), 'home.code': _badge(game['home'])})
                rows.append(row)
                first = False
            if not view and len(games) > DESK_PER_LEAGUE:
                rows.append({'lines': '3', 'game': None, 'vleague': code, 'vday': day, 'vtext': t('View all %d games') % len(games), 'day': '', 'firstday': ''})
    return rows


def model(games, updated, now, offset, league='All', state='ready', logos=None, slots=None, desk=False, view=None):
    """Pure window projection. All wording/grouping/filter choices come from the Sports contract."""
    future = [g for g in games if g['state'] == 'upcoming' and g['start'] >= (now if desk else now - 600)]   # a kicked-off game ESPN still calls pre stays on the phone (sports.KICKOFF_GRACE); on the PC it is in Live Now from its start time
    codes = sm.league_codes(future)
    league = league if league in codes else 'All'
    shown = sm.filter_league(future, None if league == 'All' else league)
    props = {'state': state, 'subtitle': t('%s coming up · %s') % (sm.count_text(len(shown), 'game'),
             sm.updated_text(updated, now, offset).lower()) if updated else t('Updating'),
             'empty.title': '', 'empty.text': '', 'empty.text.0':'', 'empty.text.1':''}
    chipline, chipwidth = 0, 0
    for n in range(page.CHIP_LINES): props['chipline.%d' % n] = ''
    for n in range(page.CHIPS):
        code = codes[n] if n < len(codes) and future else ''
        on = code == league
        size = 2 if code == 'All' else max(2,len(code))
        width = 126+(size-2)*24
        if code:
            props['chipline.%d' % chipline] = 'true'
            chipwidth += width+(21 if chipwidth else 0)
        props.update({'chip.%d.label' % n: code, 'chip.%d.on' % n: 'true' if on else '',
                      'chip.%d.size' % n: str(size) if code else '',
                      'chip.%d.line' % n: str(chipline) if code else '',
                      'chip.%d.fill' % n: 'FFFFFFFF' if on else 'FF1C1C1E',
                      'chip.%d.textcolor' % n: 'FF000000' if on else 'FFFFFFFF'})
    for n in range(page.CHIP_LINES): props['chipline.%d' % n] = ''   # no chip row: the Edit filter already chooses leagues for every page (owner, 2026-11-19)
    if league != 'All' and props['subtitle'] != t('Updating'): props['subtitle'] = league + ' · ' + props['subtitle']   # a league's own list says which
    rows = []
    for day, entries in ([] if desk else sm.group_by_day(shown, now, offset)):
        for n, game in enumerate(entries):
            pos = 'only' if len(entries) == 1 else 'first' if n == 0 else 'last' if n == len(entries)-1 else 'mid'
            row = sports_rows.row_props(game, now, offset, logos, pos)
            row.update({'game': game, 'day': day if n == 0 else '', 'day.count': sm.count_text(len(entries), 'game') if n == 0 else '',
                        'firstday': 'true' if not rows else ''})
            rows.append(row)
    if desk:
        rows = desk_rows(shown, now, offset, logos, view)
        props['subtitle'] = ('%s · %s · %s' % (_league_name(rows[0]['game']), view[1], sm.count_text(len(rows), 'game'))) if view and rows else \
            (t('Next 7 days · ') + sm.updated_text(updated, now, offset).lower() if updated else t('Updating'))
    for n in range(page.SLOTS if slots is None else slots):
        row = rows[n] if n < len(rows) else {}
        for key in ('day', 'day.count', 'firstday') + sports_rows.KEYS + (DESK_KEYS if desk else ()):
            props['row.%d.%s' % (n,key)] = row.get(key, '')
    if state == 'loading' and not rows:
        # Preserve the list's shape while the first result is pending.
        for n in range(3):
            props['row.%d.lines' % n] = '1'
            props['row.%d.pos' % n] = 'only' if n else 'first'
    elif state == 'error':
        props.update(subtitle=t('Not updated'), **{'empty.title': t('Can’t load games right now'),
                     'empty.text': t('The sports add-ons didn’t answer. Check the connection, then try again.'),
                     'empty.text.0':t('The sports add-ons didn’t answer.'),
                     'empty.text.1':t('Check the connection, then try again.')})
    elif not rows:
        props.update(state='empty',subtitle=sm.updated_text(updated,now,offset) if updated else t('Not updated'),
                     **{'empty.title': t('No games coming up'),'empty.text': t('Nothing is scheduled yet.'),
                        'empty.text.0':t('Nothing is scheduled yet.')})
    return props, rows, codes, league


def open_game(game, log, provider=None, clock=time.time):
    """Keep the same provider and game identity when opening boards 12–13."""
    log('sports: game %s' % game['id'])
    import sports_game
    sports_game.run(game,provider=provider,clock=clock,search=True)   # opening a game looks for its sources (Crew, for this game only)


def run(args=(), provider=None, clock=time.time, on_game=None):
    import xbmc
    import xbmcgui
    import xbmcvfs
    global _CACHE
    import page_clock
    clock_now = page_clock.Clock('upcoming', lambda text: xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO))
    provider = provider or sports_provider.get()
    clock_now.lap('provider')
    on_game = on_game or (lambda game,log:open_game(game,log,provider,clock))
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)

    class Upcoming(xbmcgui.WindowXMLDialog):
        def onInit(self):
            if hasattr(self,'stop'):
                return  # Kodi re-enters this window after the game's page closes.
            self.stop = threading.Event()
            self.lock = threading.Lock()
            self.fetching = False
            self.failed = False
            self.slots, self.bigger = slots, False
            self.league = args[0] if args else 'All'   # a league page starts on its chip (an unknown code shows All)
            self.view = None   # the desktop's "View all": (league code, day label) while one league's day is open
            self.data = _CACHE
            self.draw()
            clock_now.lap('rows drawn')
            clock_now.done('first frame' if _CACHE is not None else 'opened empty (nothing saved to draw)')
            self.refresh(reload=False)
            import sports_fresh
            sports_fresh.start(provider,self.stop,lambda:self.refresh(reload=False))   # redraw when the real answer replaces the remembered one
            def tick():
                monitor=xbmc.Monitor()
                last=clock()
                while not page_wait.idle(self.stop,monitor,1):
                    if clock()-last >= 30:
                        self.poll()
                        last=clock()
            threading.Thread(target=tick,daemon=True).start()

        def poll(self):
            # A scan can finish after the first bounded wait. Recover without
            # requiring a tap; refresh already guards against concurrent fetches.
            with self.lock:
                if self.stop.is_set(): return
                self.draw()
                retry = self.failed or self.data is None
            self.refresh(reload=retry)

        def draw(self, error=None):
            if error is not None:self.failed=error
            games, updated = self.data if self.data is not None else ([], 0)
            if games and not getattr(self,'logos',None):   # saved crests are on the first frame: no letter badge that turns into a crest 1-4 s later (tester 2026-12-17)
                try:
                    import sports_logos,xbmcvfs
                    profile = xbmcvfs.translatePath('special://profile/')
                    seeded = {u:sports_logos.cached_crest(profile,u) for u in sports_rows.crest_urls([g for g in games if g['state'] == 'upcoming'][:60])}
                    self.logos = {u:f for u,f in seeded.items() if f}
                except Exception:
                    pass
            props, self.rows, self.codes, self.league = model(games,updated,clock(),sm.device_offset(clock()),self.league,
                'error' if self.failed and not self.data else 'ready' if self.data is not None else 'loading', logos=getattr(self,'logos',{}),slots=self.slots,
                desk=DESK, view=getattr(self,'view',None))
            if len(self.rows) > self.slots and self.slots < page.SLOTS and not self.bigger:
                # More games than the short window has rows for (first open with nothing remembered): reopen into the long one, once.
                self.bigger = True
                threading.Thread(target=self.finish,daemon=True).start()
            props.update(sf.edit_state(provider))
            if props.get('state') == 'empty' and sf.none_selected(provider):   # Windows: every league switched off
                props.update({'empty.title': sf.NONE_TITLE, 'empty.text': sf.NONE_TEXT, 'empty.text.0': sf.NONE_TEXT, 'empty.text.1': ''})
            for key,value in props.items():
                if getattr(self,'_shown',{}).get(key)!=value:self.setProperty(key,value)
            self._shown = props.copy()

        def refresh(self, reload=True):
            with self.lock:
                if self.fetching: return
                self.fetching = True
            def fetch():
                global _CACHE
                try:
                    if reload: provider.refresh()
                    data = (provider.upcoming_games(), provider.overview()['updated'])
                    try:      # the crests already saved on the device go into the first draw: no team letters first
                        import sports_logos,xbmcvfs
                        saved = sports_logos.saved_crests(xbmcvfs.translatePath('special://profile/'),sports_rows.crest_urls([g for g in data[0] if g['state'] == 'upcoming'][:60]))
                    except Exception:
                        saved = {}
                    with self.lock:
                        if self.stop.is_set(): return
                        self.data = _CACHE = data
                        self.logos = {**saved,**getattr(self,'logos',{})}
                        self.draw(error=False)
                    # Real league logos: fetched once, kept on the phone; the rows draw first and gain them a moment later.
                    try:
                        import sports_logos,xbmcvfs
                        found = sports_logos.crests(xbmcvfs.translatePath('special://profile/'),sports_rows.crest_urls([g for g in data[0] if g['state'] == 'upcoming'][:60]))
                        with self.lock:
                            if not self.stop.is_set():
                                self.logos = {**getattr(self,'logos',{}),**found}
                                self.draw()
                    except Exception as error:
                        log('sports: upcoming crests: %s' % type(error).__name__)
                except Exception as error:
                    import diagnostics
                    log('sports: upcoming refresh: %s: %s' % (type(error).__name__,diagnostics.error_text(error)))
                    with self.lock:
                        if not self.stop.is_set(): self.draw(error=True)
                finally:
                    with self.lock: self.fetching = False
            threading.Thread(target=fetch,daemon=True).start()

        def onClick(self, ident):
            if ident == page.BACK: self.back()
            elif ident in (page.REFRESH,page.RETRY): self.refresh()
            elif DESK and DESK_TAP <= ident < DESK_TAP+2*page.SLOTS:
                n = (ident-DESK_TAP)//2
                with self.lock:
                    row = self.rows[n] if n < len(self.rows) else {}
                    if row.get('vleague'):
                        self.view = (row['vleague'],row['vday'])   # "View all N games": that league for that day, in place
                        self.draw()
                        self.to_top()
                        row = {}
                if row.get('game') is not None: on_game(row['game'],log)
            elif ident == page.edit_button.ID:
                import sports_edit
                if sports_edit.run(): self.refresh(reload=False)
            elif page.CHIP <= ident < page.CHIP+page.CHIP_LINES*page.CHIPS*7:
                n = ((ident-page.CHIP) % (page.CHIPS*7))//7
                with self.lock:
                    if n < len(self.codes):
                        self.league = self.codes[n]
                        self.draw()
            elif page.ROW <= ident < page.ROW+page.SLOTS*len(page.FORMS):
                n = (ident-page.ROW)//len(page.FORMS)
                with self.lock:
                    game = self.rows[n]['game'] if n < len(self.rows) else None
                if game is not None: on_game(game,log)
            elif ident == page.LEAGUES:
                log('sports: leagues')
                import sports_leagues
                sports_leagues.run(provider=provider,clock=clock)

        def onAction(self, action):
            import gesture_note
            if not hasattr(self,'_gestures'):self._gestures=gesture_note.Tracker(lambda text:__import__('xbmc').log(text,__import__('xbmc').LOGINFO))
            self._gestures.feed(action)
            if action.getId() in BACK_KEYS: self.back()

        def back(self):
            if getattr(self,'view',None):
                with self.lock:
                    self.view = None
                    self.draw()
                    self.to_top()
            else:
                self.finish()

        def to_top(self):
            """The rows were redrawn in place: put focus (and with it the list's scroll offset) back on the first row, so the header and the first row show whole (owner 2026-12-17: View all opened scrolled)."""
            try:
                self.setFocusId(DESK_TAP)
            except Exception:
                pass

        def finish(self):
            with self.lock:
                self.stop.set()
                self.close()

    # Build 623 log f5848994: a fresh start had no list in memory, opened the short window, found more games than it has rows and reopened the long one (a second
    # window load, 0.2 s, and a flash). The answer saved on the phone is read first (no ESPN request) so the right window opens and its first frame holds the games.
    if _CACHE is None:
        try:
            if getattr(provider, 'has_answer', lambda: False)():
                with sports_provider.saved_only(provider):   # ISSUE-702: never waits for ESPN here
                    _CACHE = (provider.upcoming_games(), provider.overview()['updated'])
        except Exception:
            _CACHE = None
    # The window with room for the games already known (remembered from the last open); a bigger list reopens into the long one.
    slots = page.SLOTS_SHORT
    if _CACHE is not None:
        try:
            now = clock()
            slots = page.SLOTS_SHORT if len(model(_CACHE[0],_CACHE[1],now,sm.device_offset(now),args[0] if args else 'All',desk=DESK)[1]) <= page.SLOTS_SHORT else page.SLOTS
        except Exception:
            slots = page.SLOTS_SHORT
    clock_now.lap('saved answer and rows')
    while True:
        name = page.WINDOW if slots <= page.SLOTS_SHORT else page.WINDOW_LONG
        try:
            window = Upcoming(name,HERE,'Default','1080i')
        except RuntimeError:
            xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'portrait')+'/')
            window = Upcoming(name,HERE,'Default','1080i')
        import page_cover
        with page_cover.covering():   # the window under this opaque page stops drawing while it is open
            window.doModal()
        if hasattr(window,'stop'): window.stop.set()
        again = getattr(window,'bigger',False) and slots < page.SLOTS
        del window
        if not again:
            break
        slots = page.SLOTS


if __name__ == '__main__':
    run(sys.argv[1:])
