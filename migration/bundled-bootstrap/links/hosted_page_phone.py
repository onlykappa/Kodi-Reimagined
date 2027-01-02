"""Phones: the free hosted files of a film or episode are looked for while its page is open, on Wi-Fi only (Sir's yes, 2026-12-31: "Wi-Fi only"). Never on mobile data.

service.py's title_watch asks here when no debrid service is signed in. The search and its take-over by Play are hosted_open_page.py's, shared with the PC; the PC begins its own in
search_ahead.py, so nothing runs here on Windows. The same limits as there: the page stood still, the hosted files are the route, once per film in ten minutes, never 111477 (Play asks
that one itself), and it ends when the page is left.
Wi-Fi is cache_tune.link_kind() == 'wifi' and nothing else: unknown means no, and behind a VPN it is unknown. It is asked again every LINK_EVERY seconds: a phone that leaves Wi-Fi ends
the search, and so does one that is locked or shows another app, a film that plays, and a film on a TV. Whatever ended it once, it does not go on. No title goes into the log.
Once Play is pressed the search is the play's own: it has taken these sources over and asks none of them itself, so the connection and another app in front end it no more."""
import os
import threading
import time

import hosted_open_page

LINK_EVERY = 3       # seconds between two looks at the connection while it searches
KODI_EVERY = .5      # and between two questions to Kodi: the search asks "go on?" many times a second
FINGER = 2.0         # a request waits this long at most while a finger moves the page
OPENING = 45         # seconds a press on Play counts: then nobody scrolls, and the play waits for these files
NOT = 'prefetch: hosted files not looked for (%s)'
COUNT = hosted_open_page.Count()
_one = threading.Lock()


def on_wifi():
    try:
        import cache_tune
        return cache_tune.link_kind() == 'wifi'
    except Exception:      # noqa: BLE001 - not known
        return False


def in_front():
    try:
        import app_state
        return app_state.foreground()
    except Exception:      # noqa: BLE001
        return False


def on_tv(home):
    import stream_recovery
    return any(home.getProperty(name) for name in stream_recovery.TV)


class Guard(object):
    """The search's "stop?". left(): the page's own (left, Kodi closes, a film plays)."""
    def __init__(self, left, home, wifi=on_wifi, front=in_front, clock=time.monotonic):
        self.left, self.home, self.wifi, self.front, self.clock = left, home, wifi, front, clock
        self.why, self.link_at, self.kodi_at, self.since = '', None, None, time.time()

    def played(self):
        """Was Play pressed since this search began?"""
        try:
            return float(self.home.getProperty('KodiIOS.OpenWanted') or 0) >= self.since
        except ValueError:
            return False

    def __call__(self):
        if not self.why:
            now = self.clock()
            if self.kodi_at is None or now - self.kodi_at >= KODI_EVERY:
                self.kodi_at = now
                self.why = 'the page was left' if self.left() else 'on a TV' if on_tv(self.home) else '' if self.played() or self.front() else 'not in front'
            if not self.why and (self.link_at is None or now - self.link_at >= LINK_EVERY):
                self.link_at = now
                self.why = '' if self.played() or self.wifi() else 'not on Wi-Fi'
        return bool(self.why)


def pressed(home, seconds, clock=time.time):
    try:
        return 0 <= clock() - float(home.getProperty('KodiIOS.OpenWanted') or 0) < seconds
    except ValueError:
        return False


def gentle(fetch, home, idle, cancel, sleep=time.sleep, clock=time.monotonic):
    """fetch, but a request waits while a finger moves the page (Build 1081: 16-24 pictures a second while sources were being looked for)."""
    def asked(url, **options):
        end = clock() + FINGER
        while clock() < end and idle() < 1 and not pressed(home, OPENING) and not cancel():
            sleep(.1)
        return fetch(url, **options)
    return asked


def look(values, home, left, log, still, film_page, idle=lambda: 9, title=lambda values: '', wifi=on_wifi, front=in_front, start=None):
    """Blocking, on the page's own thread. -> True when the hosted files are the route here (nothing else is to be looked for then), whether or not a search was made."""
    if os.name == 'nt':      # the PC has its own (search_ahead.py)
        return False
    import free_http
    import hosted_sources
    import own_pipeline
    import own_play
    if not free_http.eligible(has_debrid=False) or not hosted_sources.enabled(profile=own_play.profile_dir()):
        return False
    say = lambda text: own_pipeline.line(log, text)
    if values.get('_hint') or pressed(home, 10):
        say(NOT % 'Play searches already')
        return True
    if values.get('type') != 'episode' and not film_page:      # a poster that has the focus in a list is no open page
        return True
    if not still:
        say(NOT % 'the page did not stand still')
        return True
    stop = Guard(left, home, wifi, front)
    if stop():
        say(NOT % stop.why)
        return True
    with _one:      # the one before this lets go of its sites first; its page was left
        _search(values, home, stop, say, idle, title, start or hosted_sources.start)
    return True


def _search(values, home, stop, say, idle, title, start):
    import hosted_sources
    import own_pipeline
    import own_play
    import own_prefetch
    import stream_quality
    import stream_spare
    key = own_prefetch.key_of(values)
    if stop():
        return
    if not hosted_open_page.due(home, key):
        say(NOT % 'looked for in the last ten minutes')
        return
    if not COUNT.room():      # the limit of searches an hour, as on a PC; the film is not marked as looked for, and Play searches as ever
        say(NOT % 'enough such searches in the last hour')
        return
    if not values.get('title'):
        values = dict(values, title=title(values) or '')
    request = own_pipeline.request_from_params(values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
    if request is None or stop() or pressed(home, 10) or not hosted_open_page.due(home, key):      # asked again: Play may have begun meanwhile
        return
    held = stream_spare.slow(home)
    if held:
        request = dict(request, slow_hosts=held)
    say('prefetch: hosted files on Wi-Fi, %d such searches in the last hour' % COUNT.one())
    hosted_open_page.look(key, request, stop, home,
                          lambda asked, cancel: start(asked, fetch=gentle(hosted_sources.default_fetch, home, idle, cancel), cancel=cancel, log=say, has_debrid=False, part='rest', note=False),
                          kept=own_play.kept_quality(values), auto=stream_quality.auto_on(), log=say)
    if stop.why and stop.why != 'the page was left':
        say('prefetch: hosted files, ended (%s)' % stop.why)
