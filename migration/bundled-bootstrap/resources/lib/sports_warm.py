"""Load the game page's modules while the list is on screen, so the first tap on a game does not pay for the imports (owner log 092b390f, iPhone 16, build 1077: a tap on a
Live now game logged `Click` at 17:35:07.7 and the game page's skin loaded at 17:35:10.1; nothing else ran between them but `import sports_game` and the modules it pulls in).
One short background thread per script, once. Pure apart from the import call and the logger it is given."""
import importlib
import threading
import time

MODULES = ('sports_game_page', 'sports_game_detail', 'sports_game', 'sports_match', 'sports_opening')
DESK_MODULES = ('sports_espn', 'sports_logos', 'sports_leagues', 'sports_edit', 'sports_upcoming', 'sports_league_desk', 'sports_live')   # the Windows pages one tap from the home
_started = set()


def start(log=lambda text: None, modules=MODULES, importer=importlib.import_module):
    """Starts the import thread unless one already ran in this script. Returns the thread or None (already started, or the phone refused a thread)."""
    key = tuple(modules)
    if key in _started:
        return None
    _started.add(key)

    def work():
        began = time.monotonic()
        failed = 0
        for name in modules:
            try:
                importer(name)
            except Exception:
                failed += 1
        log('%s modules loaded ahead in %.0f ms%s' % ('desktop page' if modules is DESK_MODULES else 'game page', (time.monotonic() - began) * 1000, '' if not failed else ' (%d not loaded)' % failed))
    try:
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        return thread
    except RuntimeError:
        _started.discard(key)
        return None
