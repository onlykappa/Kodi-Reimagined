"""Sports › Leagues › one league, Windows desktop (approved board windows-sports-league-page-round-3.html, owner 2026-12-17).

One full-width list: the league's live games first (the desktop Live Now row: score, clock, progress bar, "N sources", chevron), then every game of the next 7 days
under day headers (the desktop Upcoming row: names, records, both logos, start time and "in 6 h 37 min", chevron; no sources, no "View all", no 3-a-league limit).
A game moves from the day list to the live section by itself at its start time (sports_espn.parse, 4c). The title is the league's logo (a round badge with its letters
when it has none) and name; the second line counts what is on. The page opens at once from the saved answer and never blocks Back.
Properties: title, sub, lg.logo, lg.code, state (ok | loading | error), sec.live, none.live (text), none.up (text); l.N.* the live rows (sports_live.game_props, prefix l.),
row.N.* the day rows (sports_upcoming's desk row keys, tag = "in 6 h 37 min", day = the header on a day's first row).
"""
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import sports_model as sm  # noqa: E402
import sports_rows  # noqa: E402
from reimagined_words import t

WINDOW = 'IOSSportsLeague.xml'
BACK, REFRESH, RETRY, LIST = 9001, 9002, 9003, 9300
LIVE_SLOTS, UP_SLOTS = 12, 60
LIVE_TAP, PG0 = 9740, 9800          # sports_live_page.CARD0 / PG0: the live row's tap area and progress bar (ids are per window)
UP_TAP = 47000                      # sports_upcoming.DESK_TAP: 47000 + 2 x slot
DAYS = 7
EVERY = 15
WEEKDAYS = ('MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY')
MONTHS = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')


def day_header(start, now, offset):
    """'TODAY · THURSDAY 17 DEC', 'TOMORROW · FRIDAY 18 DEC', 'SATURDAY 19 DEC'."""
    at = sm._local(start, offset)
    full = '%s %d %s' % (t(WEEKDAYS[at.tm_wday]), at.tm_mday, t(MONTHS[at.tm_mon - 1]))
    label = sm.day_label(start, now, offset)
    return (t('TODAY · ') if label == t('Today') else t('TOMORROW · ') if label == t('Tomorrow') else '') + full


def in_text(start, now):
    """'in 6 h 37 min', 'in 45 min', 'in 2 days' (the start time itself is drawn beside it)."""
    minutes = int((start - now) // 60)
    if minutes < 1:
        return t('starting')
    if minutes < 60:
        return t('in %d min') % minutes
    if minutes < 24 * 60:
        return t('in %d h %d min') % divmod(minutes, 60)
    days = minutes // (24 * 60)
    return t('in %d day' if days == 1 else 'in %d days') % days


def _badge(team):
    code = str(team.get('code') or '').strip()
    if code and code != '???':
        return code[:4].upper()
    words = [w for w in str(team.get('short') or team.get('name') or '').replace('-', ' ').split() if w]
    return (''.join(w[0] for w in words[:3]) or '?').upper()


def league_badge(code, name=''):
    """The letters of the round badge when the league has no logo yet."""
    code = str(code or '').strip()
    return (code if code and len(code) <= 5 else ''.join(w[0] for w in str(name).split()[:3]) or '?').upper()[:5]


def build(live, upcoming, code, name, now, offset, updated, logos=None, state='ok'):
    """(properties, live games shown, day rows shown) for the league `code` from the provider's live and upcoming games (any league: filtered here)."""
    import sports_live
    logos = logos or {}
    mine = sm.filter_league(live, code)
    coming = sorted((g for g in sm.filter_league(upcoming, code) if now < g['start'] < now + DAYS * 86400), key=lambda g: g['start'])
    name = name or (mine[0].get('league_name') if mine else '') or (coming[0].get('league_name') if coming else '') or code
    props = {'state': state, 'title': name, 'lg.code': league_badge(code, name), 'lg.logo': '', 'sec.live': '', 'none.live': '', 'none.live.text': '', 'none.up': ''}
    today = [g for g in coming if sm.day_label(g['start'], now, offset) == t('Today')]
    when = sm.updated_text(updated, now, offset).lower() if updated else t('updating')
    if mine:
        more = t(' · %d more today') % len(today) if today else ''
        props['sub'] = t('%d live now%s · %s') % (len(mine), more, when)
        props['sec.live'] = t('LIVE NOW')
    else:
        props['sub'] = t('Nothing live · %s') % (t('%s today') % sm.count_text(len(today), 'game') if today else t('nothing today'))
        if state == 'ok':
            props['none.live'] = t('No live games right now') if coming else ''
        if coming:
            props['none.live.text'] = t('Games appear here as soon as they start. The next one is below.')
    if state == 'ok' and not mine and not coming:
        props['none.up'] = t('No games coming up for %s') % name
        props['none.live'] = ''
    shown_live = mine[:LIVE_SLOTS]
    for n in range(1, LIVE_SLOTS + 1):
        row = sports_live.game_props(n, shown_live[n - 1]) if n <= len(shown_live) else sports_live._empty_game(n)
        for key, value in row.items():
            props['l.' + key[2:]] = value
        game = shown_live[n - 1] if n <= len(shown_live) else None
        if game:
            for side, team in (('a', game['away']), ('h', game['home'])):
                props['l.%d.%s.crest' % (n, side)] = logos.get(sports_rows.crest_url(team), '')
    rows = []
    for day, entries in sm.group_by_day(coming, now, offset):
        for index, game in enumerate(entries):
            row = sports_rows.row_props(game, now, offset, logos, '')
            row.update({'game': game, 'day': day_header(game['start'], now, offset) if index == 0 else '', 'day.count': '', 'firstday': 'true' if not rows else '',
                        'lg': '', 'tag': in_text(game['start'], now), 'away.code': _badge(game['away']), 'home.code': _badge(game['home'])})
            rows.append(row)
    for n in range(UP_SLOTS):
        row = rows[n] if n < len(rows) else {}
        for key in ('day', 'day.count', 'firstday', 'lg', 'away.code', 'home.code') + sports_rows.KEYS:
            props['row.%d.%s' % (n, key)] = row.get(key, '')
    return props, shown_live, rows


def run(args=(), provider=None, clock=time.time, on_game=None):
    code = args[0] if args else ''
    if not re.fullmatch(r'[A-Za-z0-9_-]+', code):
        return
    import xbmc
    import xbmcgui
    import xbmcvfs
    import sports_provider
    import page_clock
    log = lambda text: xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO)
    lap = page_clock.Clock('league page', log)
    provider = provider or sports_provider.get()

    def open_game(game):
        import sports_game
        sports_game.run(game, provider=provider, clock=clock, search=True)
    on_game = on_game or open_game

    class League(xbmcgui.WindowXMLDialog):
        def onInit(self):
            if hasattr(self, 'stop'):
                return
            self.stop = threading.Event()
            self.lock = threading.Lock()
            self.fetching = False
            self.data, self.logos, self.name = None, {}, ''
            self.live_rows, self.rows = [], []
            self.profile = xbmcvfs.translatePath('special://profile/')
            self.draw(state='loading')   # title, logo and any saved games at once; Back is never waiting on anything
            lap.done('first frame')
            self.fetch(False)
            import sports_fresh
            sports_fresh.start(provider, self.stop, lambda: self.fetch(False))
            threading.Thread(target=self.loop, daemon=True).start()

        def loop(self):
            import page_wait
            monitor = xbmc.Monitor()
            last = clock()
            while not page_wait.idle(self.stop, monitor, 1):
                if clock() - last >= EVERY:
                    last = clock()
                    self.fetch(False)

        def saved(self):
            try:
                with sports_provider.saved_only(provider):
                    return provider.live_games(), provider.upcoming_games(), provider.overview()['updated']
            except Exception:
                return None

        def draw(self, state='ok'):
            with self.lock:
                if self.data is None:
                    self.data = self.saved()
                live, upcoming, updated = self.data if self.data else ([], [], 0)
                props, self.live_rows, self.rows = build(live, upcoming, code, self.name, clock(), sm.device_offset(clock()), updated, self.logos,
                                                         'ok' if self.data and state == 'ok' else state)
                props['lg.logo'] = self.logos.get(self.logo_url(), '')
                for key, value in props.items():
                    if getattr(self, '_shown', {}).get(key) != value:
                        self.setProperty(key, value)
                self._shown = props.copy()
                for n in range(1, LIVE_SLOTS + 1):
                    try:
                        value = props.get('l.%d.pg' % n)
                        self.getControl(PG0 + n).setPercent(float(value) if value else 0.0)
                    except Exception:
                        pass

        def logo_url(self):
            import sports_logos
            return sports_logos.small(sports_logos.url_for(code)) or ''

        def fetch(self, reload):
            with self.lock:
                if self.fetching:
                    return
                self.fetching = True

            def work():
                try:
                    if reload:
                        provider.refresh()
                    data = (provider.live_games(), provider.upcoming_games(), provider.overview()['updated'])
                    with self.lock:
                        if self.stop.is_set():
                            return
                        self.data = data
                    self.draw('ok')
                    try:
                        import sports_logos
                        games = sm.filter_league(data[0], code) + sm.filter_league(data[1], code)
                        urls = sports_rows.crest_urls(games[:80]) + [self.logo_url()]
                        found = sports_logos.crests(self.profile, [u for u in urls if u])
                        if not self.stop.is_set():
                            self.logos = found
                            self.draw('ok')
                    except Exception as error:
                        log('league page logos: %s' % type(error).__name__)
                except Exception as error:
                    log('league page refresh: %s' % type(error).__name__)
                    if not self.stop.is_set():
                        self.draw('ok' if self.data else 'error')
                finally:
                    with self.lock:
                        self.fetching = False
            threading.Thread(target=work, daemon=True).start()

        def onClick(self, ident):
            log('league page: click on control %s' % ident)   # first-tap-ignored check (PC test 2026-12-17)
            if ident == BACK:
                self.finish()
            elif ident in (REFRESH, RETRY):
                self.setProperty('sub', t('Updating…'))
                self.fetch(True)
            elif LIVE_TAP <= ident < LIVE_TAP + LIVE_SLOTS:
                n = ident - LIVE_TAP
                game = self.live_rows[n] if n < len(self.live_rows) else None
                if game is not None:
                    on_game(provider.game(game['id']) or game)
            elif UP_TAP <= ident < UP_TAP + 2 * UP_SLOTS:
                n = (ident - UP_TAP) // 2
                row = self.rows[n] if n < len(self.rows) else None
                if row and row.get('game') is not None:
                    on_game(row['game'])

        def onAction(self, action):
            if action.getId() in (9, 10, 92, 110):
                self.finish()

        def finish(self):
            self.stop.set()
            self.close()

    try:
        window = League(WINDOW, HERE, 'Default', '1080i')
    except RuntimeError:
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), '1080i') + '/')
        window = League(WINDOW, HERE, 'Default', '1080i')
    import page_cover
    with page_cover.covering():
        window.doModal()
    if hasattr(window, 'stop'):
        window.stop.set()
    del window


if __name__ == '__main__':
    run(sys.argv[1:])
