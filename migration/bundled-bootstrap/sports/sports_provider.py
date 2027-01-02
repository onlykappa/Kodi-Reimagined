"""The one door the Sports pages use to reach sports data (DEC-057).

Pages call get() and play(); they never talk to an add-on. get() returns a provider with the methods listed in sports_model.py.
Real data only: with no setting, get() is the real provider (ESPN's public scoreboard feed, sports_espn.py); when nothing answers, every call raises
SportsUnavailable and the pages say "Can't load ... right now" (the sample games must never reach a phone as if they were real).
For building and looking at pages in the desktop Kodi rig and in tests, set KODI_IOS_SPORTS=sample (the approved boards' sample
data), =quiet (nothing live: the grey Live Now tile) or =down (every call fails).
"""
import os
import time

import sports_model

_provider = [None]
_real = [None]


def get():
    """The provider with the owner's league filter applied (sports_filter, board B of the Sports redesign)."""
    import sports_filter
    return sports_filter.wrap(_get())


def _get():
    mode = os.environ.get('KODI_IOS_SPORTS', '')
    if mode == 'down':
        return sports_model.Sample(fail=True)
    if mode == 'events':
        return sports_model.Sample(offset=sports_model.device_offset(), events=True)
    if mode == 'quiet':
        return sports_model.Sample(offset=sports_model.device_offset(), quiet=True)
    if mode == 'sample':
        if _provider[0] is None:
            _provider[0] = sports_model.Sample(offset=sports_model.device_offset())
        return _provider[0]
    return real()


def _snapshot_path():
    """Where the last ESPN answer is kept on the phone (None outside Kodi): pages draw it at once after a restart while the new answer loads."""
    try:
        import xbmcvfs
        return os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'), 'sports-snapshot.json')
    except Exception:
        return None


def nothing_saved():
    """True when no answer was ever kept here (a new person): a page then opens its window at once and loads the provider behind it."""
    path = _snapshot_path()
    return _real[0] is None and not os.environ.get('KODI_IOS_SPORTS', '') and bool(path) and not os.path.isfile(path)


def real():
    """The phone's provider (owner, 2026-11-20): ESPN for every game, league, time and score; our own scrapers for the sources of the game whose page is
    open (sports_hybrid.py). KODI_IOS_SPORTS=espn is the same provider without any source search. The Crew and The Loop were retired on 2026-12-06."""
    if _real[0] is None:
        import sports_espn
        espn = sports_espn.EspnProvider(snapshot_path=_snapshot_path())
        if os.environ.get('KODI_IOS_SPORTS', '') == 'espn':
            _real[0] = espn
        else:
            import sports_hybrid
            espn.ttl = sports_hybrid.TTL
            hybrid = sports_hybrid.HybridProvider(espn)
            if own_sources_on():       # our own scrapers (docs/SCRAPERS.md), imported only when a game's page asks for sources (ISSUE-700: the import was ~0.4 s of the hub's first frame on an iPhone 7)
                hybrid.own_sources = own_sources_for_game
            _real[0] = hybrid
    return _real[0]


class saved_only:
    """`with saved_only(provider):` the provider answers every read from what it already holds, never from ESPN (a page's first frame; ISSUE-702). Providers without
    serve_saved are left alone."""

    def __init__(self, provider):
        self.provider = provider

    def __enter__(self):
        serving = getattr(self.provider, 'serve_saved', None)
        if serving:
            serving(True)
        return self.provider

    def __exit__(self, *exc):
        serving = getattr(self.provider, 'serve_saved', None)
        if serving:
            try:
                serving(False)
            except Exception:
                pass
        return False


def own_sources_on(env=None):
    """own_sources.enabled() without importing own_sources (same env switch, KODIIOS_OWN_SOURCES; the provider never passed the setting)."""
    env = os.environ if env is None else env
    return str(env.get('KODIIOS_OWN_SOURCES') or '').strip().lower() not in ('0', 'false', 'off', 'no')


def own_sources_for_game(game, emit=None, skip=(), checked=None, failed=None):
    """own_sources.sources_for_game, imported on first use (the hybrid reads this signature for `skip`)."""
    import own_sources
    return own_sources.sources_for_game(game, emit=emit, skip=skip, checked=checked, failed=failed)


def _log(text):
    try:
        import xbmc
        xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO)
    except ImportError:
        pass


def _page_open():
    """True while a Sports page is open (sports_presence); always True where there is no Kodi (the host tests)."""
    try:
        import xbmcgui
        import sports_presence
        return sports_presence.is_open(xbmcgui.Window(10000))
    except Exception:
        return True


def sm_unavailable():
    return sports_model.SportsUnavailable


def reset():
    """Forget the cached provider (tests)."""
    _provider[0] = None
    _real[0] = None


def play(source, log=lambda message: None, launch=None):
    """Play a source at once (what a tap on a source line does). The sample provider only logs; the real one hands source['play'] to
    Kodi's player."""
    log('sports: play %s from %s (%s, %s)' % (source.get('id'), source.get('addon'), source.get('quality'), source.get('language')))
    if os.environ.get('KODI_IOS_SPORTS', '') in ('', 'jet') and str(source.get('play') or '').startswith('{'):
        import sports_jet
        return sports_jet.play_request(source, log, launch=launch) if launch is not None else sports_jet.play_request(source, log)
    return source.get('play')
