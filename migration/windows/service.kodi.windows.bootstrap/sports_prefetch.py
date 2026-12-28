"""Windows: find sources for the live games before anyone opens one (owner 2026-12-14: sports streams must populate in about 5 s; measured on build 148: 11.7 to 18.2 s).

The phone's service has a loop for this (service.py sports_prefetch_loop, sports_sources_prefetch.py): while a Sports page is open, the live games without a source are
searched one after another and their sources stay with the game, so its page opens with them listed. The PC runs its own service (this add-on's service.py), which
never started that loop, so every game page began its search from nothing. This starts the same loop here, with the same rules: not while a video plays, not
until a Sports page is open, not while the mouse is moving (System.IdleTime). The phone's "screen is moving" check (System.FPS at 15 or more) is left out: Windows
draws at the display's rate even when nothing moves, so that check would always say busy.
"""
import os
import sys

PARALLEL = 1      # one game at a time, as on the phone. Owner 2026-12-15 (build 153): three games at once, each with up to 16 providers, put 100+ threads in Kodi's one interpreter: Sports pages drew their first frame after 9 to 55 s and queued clicks opened three pages at once.
QUIET = 20         # seconds without mouse or key before a prefetch search may run, and it stops the moment the person acts: a game page they open has the interpreter to itself for its first 20 s (owner 2026-12-15: sources should be found faster; first sources came after 6 to 25 s beside the prefetch)
LOOK_EVERY = 15   # seconds between looks at the live games (4b, owner 2026-12-17: a game that has just gone live is searched at once; the look is a cached read, only a search costs)
YIELD_IDLE = 2     # seconds without input before the background source search goes full speed again
OPEN, CREW_ONLY, POKE, SEEN = 'KodiIOS.SportsPagesOpen', 'KodiIOS.SportsCrewOnlyLeague', 'KodiIOS.SportsPoke', 'KodiIOS.SportsSeen'


def parallel_searches(xbmc, log):
    """How many games are searched at once: PARALLEL (1) unless the file addon_data/service.kodi.ios.bootstrap/sports-parallel.txt says 2 (a measurement switch, 2026-12-17: more than 2 is never allowed;
    build 153 put 100+ threads in the one interpreter with 3). The file is read once at start."""
    try:
        import xbmcvfs
        path = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'), 'sports-parallel.txt')
        with open(path, encoding='utf-8') as stream:
            value = max(1, min(2, int(stream.read().strip() or 1)))
        if value != PARALLEL:
            log('Kodi Windows sports prefetch: %d games searched at once (sports-parallel.txt)' % value)
        return value
    except (OSError, ValueError, ImportError):
        return PARALLEL


def blocked(playing, crew_only, pages_open, modal, idle5):
    """True when no search may start now: a video plays, a one-league search owns the engine, neither a Sports page nor Home is shown (`pages_open`, see where()),
    a dialog asks for a choice, or the mouse moved in the last QUIET seconds."""
    return bool(playing or crew_only or not pages_open or modal or not idle5)


def run(xbmc, xbmcgui, monitor, root, log):
    try:
        shared = os.path.join(str(root), 'addons', 'service.kodi.ios.bootstrap', 'resources', 'lib')
        if shared not in sys.path:
            sys.path.insert(0, shared)
        import sports_presence
        import sports_provider
        import stream_wait
        import sports_sources_prefetch
        home = xbmcgui.Window(10000)

        def where():
            """Owner 2026-12-18: sources must be found ('everything fixed including the finding sources'). A game's sites take 8-18 s to give a first stream, and the
            search ran only while a Sports page was open, one game a minute: the game the owner opened was rarely done. It now also runs while Home is shown (the
            person idle QUIET seconds, no video, no dialog, one game at a time, stopping the moment they act), so the live games are searched before Sports is opened."""
            return bool(sports_presence.is_open(home) or xbmc.getCondVisibility('Window.IsActive(home) + !Skin.HasSetting(Portrait.TabOff.sports)'))      # the tab switched off: nothing until a Sports page is opened

        def busy():
            # The finger drives the column directly, so Kodi's mouse idle timer alone is insufficient.
            if home.getProperty('Windows.TouchScroll') or stream_wait.waiting(xbmc, home):
                return True
            return blocked(xbmc.Player().isPlayingVideo(), home.getProperty(CREW_ONLY), where(),
                           xbmc.getCondVisibility('System.HasModalDialog'), xbmc.getCondVisibility('System.IdleTime(%d)' % QUIET))

        def poke():
            if home.getProperty(POKE):
                try:
                    opened = __import__('time').time() - float(home.getProperty(SEEN) or 0)
                except ValueError:
                    opened = 99
                if opened < 3:
                    return False         # a Sports page is opening: it draws first
                home.clearProperty(POKE)
                return True
            return False

        import sports_live_page as lp

        def focused_game():
            """The game under the cursor on Live Now (its search goes first), '' anywhere else."""
            try:
                control = int(xbmc.getInfoLabel('System.CurrentControlID') or 0)
            except ValueError:
                return ''
            for first in (lp.SEARCH0, lp.CARD0):
                if first <= control < first + lp.GAMES:
                    return xbmc.getInfoLabel('Window.Property(g.%d.id)' % (control - first + 1))
            return ''

        import own_sources

        def using_screen():
            """The person touched the keyboard or mouse in the last 2 s: the background search waits a moment between requests."""
            return bool(home.getProperty('Windows.TouchScroll')) or not xbmc.getCondVisibility('System.IdleTime(%d)' % YIELD_IDLE)
        own_sources.YIELD_WHEN = using_screen      # this service's copy only: the game page's own search (its own script) is never slowed
        log('Kodi Windows sports prefetch: started')
        import threading
        import sports_measure
        import xbmcvfs
        measurer = sports_measure.Measurer(xbmc, xbmcgui, xbmcvfs, sports_provider.get, busy, lambda text: log('Kodi Windows ' + text))
        shared = sports_sources_prefetch.Prefetch(sports_provider.get, busy, lambda text: log('Kodi Windows sports ' + text), paused=lambda: not where(), after=measurer.submit, priority=focused_game)
        parallel = parallel_searches(xbmc, log)
        for number in range(1, parallel):      # the extra loops start a few seconds apart so each finds a different game
            threading.Thread(target=sports_sources_prefetch.watch, name='kodi-windows-sports-prefetch-%d' % (number + 1), daemon=True,
                             args=(sports_provider.get, busy, monitor.waitForAbort, lambda text: log('Kodi Windows sports ' + text)),
                             kwargs={'poke': lambda: False, 'paused': lambda: not where(), 'first': sports_sources_prefetch.WARM_AFTER + 4 * number, 'prefetch': shared}).start()
        sports_sources_prefetch.watch(sports_provider.get, busy, monitor.waitForAbort, log=lambda text: log('Kodi Windows sports ' + text), poke=poke,
                                      paused=lambda: not where(), first=sports_sources_prefetch.WARM_AFTER, every=LOOK_EVERY, prefetch=shared)
    except Exception as error:
        log('Kodi Windows sports prefetch: not started (%s)' % type(error).__name__)
