"""The Sports provider on the phone (owner, 2026-11-20): ESPN supplies every list, start time, score, clock and league (UFC, F1, golf and the
rest), and our own scrapers (own_sources.py) are asked only for the sources of the one game whose page is open. The Crew and The Loop were
retired on 2026-12-06 and are not asked any more.

A search runs on a thread: request_game returns a token, searching_game says whether it is still looking, and game_search_failed says whether
nothing could answer (the page then says so in plain words). Sources found for a game stay with it for the rest of the session; a game with no
source found is simply "None yet" (not an error).
"""
import json
import threading
import time

import sports_model as sm

FOUND_KEY = 'KodiIOS.SportsFound'   # Home window property: sources found for games, shared by every Kodi script (the prefetch service, each game page)
FOUND_TTL = 30 * 60                  # seconds a found source list is trusted; the link is made again when it is played anyway
FOUND_MAX = 12                       # games kept in the shared list


def window_store(key=FOUND_KEY):
    """(read, write) of a shared text on the Home window (default: the found sources); (None, None) outside Kodi."""
    try:
        import xbmcgui
        home = xbmcgui.Window(10000)
        return (lambda: home.getProperty(key)), (lambda text: home.setProperty(key, text))
    except Exception:
        return None, None


TTL = 8   # seconds an ESPN answer is reused: scores and clocks must be live (the pages ask every few seconds while a game is live)


def log(text):
    try:
        import xbmc
        xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO)
    except ImportError:
        pass


class HybridProvider:
    """The contract the pages use (sports_model.py), backed by ESPN for the games and by `own_sources(game, emit=)` for sources."""

    def __init__(self, espn, clock=time.time, store=None, own_sources=None, asked_store=None):
        self.espn, self.clock = espn, clock
        self.own_sources = own_sources       # our own scrapers (own_sources.py): their sources join the game's as they arrive
        self.asked_own = set()
        self.read, self.write = store if store is not None else window_store()
        import sports_asked   # which scrapers already looked at a game, shared with every other Kodi script (tests pass their own text, so they never share one)
        if asked_store is None:
            if store is None:
                asked_store = window_store(sports_asked.KEY)
            else:
                memory = {'v': ''}
                asked_store = (lambda: memory['v'], lambda text: memory.__setitem__('v', text))
        self.asked = sports_asked.Asked(asked_store[0], asked_store[1], clock)
        self.lock = threading.Lock()
        self.found = {}      # game id -> sources found for it
        self.searches = {}   # token -> {'game', 'state': 'searching' | 'done' | 'error'}
        self.done_games = set()    # game ids whose search has finished

    # -- games and leagues: ESPN only
    def refresh(self, block=False):
        code = getattr(getattr(self.espn.refresh, '__func__', self.espn.refresh), '__code__', None)
        if code is not None and 'block' in code.co_varnames[:code.co_argcount]:
            self.espn.refresh(block=block)
        else:   # a provider without the block argument (tests, the sample)
            self.espn.refresh()

    def serve_saved(self, on=True):
        getattr(self.espn, 'serve_saved', lambda on: None)(on)

    def has_answer(self):
        return bool(getattr(self.espn, 'has_answer', lambda: False)())

    def remembered(self):
        return bool(getattr(self.espn, 'remembered', lambda: False)())

    def live_games(self, league=None):
        return self._with(self.espn.live_games(league))

    def upcoming_games(self, league=None):
        return self._with(self.espn.upcoming_games(league))

    def leagues(self):
        return self.espn.leagues()

    def overview(self):
        return self.espn.overview()

    def game(self, gid):
        game = self.espn.game(gid)
        return self._with([game])[0] if game else None

    def _adopt(self):
        """Sources another script found (the service's prefetch finds them before anyone opens the page) join this one's. Owner, build 618: a live game's
        page said "Searching for sources" for a minute although the prefetch had found them; each Kodi script has its own provider and saw nothing."""
        if not self.read:
            return
        try:
            shared = json.loads(self.read() or '{}')
        except (ValueError, TypeError):
            return
        now = self.clock()
        for gid, entry in (shared if isinstance(shared, dict) else {}).items():
            try:
                if now - float(entry.get('at') or 0) <= FOUND_TTL and entry.get('sources') and gid not in self.found:
                    self.found[gid] = list(entry['sources'])
            except (AttributeError, TypeError, ValueError):
                continue

    def _publish(self, game_id, sources):
        """Leave a game's sources where every Kodi script can read them (newest FOUND_MAX games)."""
        if not self.write:
            return
        try:
            try:
                shared = json.loads(self.read() or '{}') if self.read else {}
            except (ValueError, TypeError):
                shared = {}
            shared = shared if isinstance(shared, dict) else {}
            now = self.clock()
            shared[game_id] = {'at': now, 'sources': sources}
            keep = sorted(shared, key=lambda g: -float((shared[g] or {}).get('at') or 0))[:FOUND_MAX]
            self.write(json.dumps({g: shared[g] for g in keep if now - float((shared[g] or {}).get('at') or 0) <= FOUND_TTL}, separators=(',', ':')))
        except Exception:
            pass

    def _with(self, games):
        with self.lock:
            self._adopt()
            return [dict(g, sources=list(self.found.get(g['id'], []))) for g in games if g]

    def search_progress(self, game_id):
        """(done, total) of the search for one game's sources: nothing to say once it has finished, (0, 1) while it runs."""
        with self.lock:
            finished = game_id in self.done_games
        return None if finished else (0, 1)

    # -- sources: asked for one game at a time
    def request_game(self, game_id, fresh=False):
        game = self.espn.game(game_id)
        if game is None:
            raise sm.SportsUnavailable('this game is no longer listed')
        import uuid
        token = uuid.uuid4().hex
        with self.lock:
            self._adopt()
            known = bool(self.found.get(game_id))
            if known:
                self.done_games.add(game_id)
            self.searches[token] = {'game': game_id, 'state': 'done' if known else 'searching'}   # sources already found for it: nothing to look for
        if known:   # the service's prefetch found them: ours still join them, once per game
            self._ask_own(game_id, game)
            return token
        if not self.own_sources:
            self._finish(token, game_id, False)
            return token
        with self.lock:
            first = game_id not in self.asked_own
            self.asked_own.add(game_id)
        if not first and not fresh and not self.asked.due(game_id):   # already asked for this game: nothing more to wait for ("Check now" asks again: PC #132, a repeat open or Check now never searched)
            self._finish(token, game_id, True)
            return token

        action, skip = ('run', set()) if fresh else self.asked.plan(game_id)
        if action == 'wait':   # another script is searching this game right now: its answers reach this page through the shared list
            self._watch(token, game_id)
            return token

        def add(sources):
            with self.lock:
                have = list(sources) + [x for x in self.found.get(game_id, []) if x.get('id') not in {y.get('id') for y in sources}]   # a resumed search adds to what is there
                if have:
                    self.found[game_id] = have
                    search = self.searches.get(token)
                    if search and search['state'] == 'error':
                        search['state'] = 'done'
            if sources:
                self._publish(game_id, have)

        def work():
            ok = False
            try:
                add(list(self._search(game_id, game, add, skip) or []))
                ok = True
            except Exception as error:   # a scan that never answered: the page says so (only when nothing found any)
                log('sources for %s (own): %s (%d threads alive)' % (game_id, type(error).__name__, threading.active_count()))
            self._finish(token, game_id, ok)
        try:
            threading.Thread(target=work, daemon=True).start()
        except RuntimeError:
            with self.lock:self.asked_own.discard(game_id)
            log('sources for %s: own worker unavailable; search can be retried' % game_id)
            self._finish(token, game_id, False)
        return token

    def _search(self, game_id, game, emit, skip):
        """One own search, remembered: the scrapers that answer are written to the shared record, so another page (or this one opened again) continues with the rest."""
        self.asked.start(game_id)
        try:
            import inspect
            takes = inspect.signature(self.own_sources).parameters
        except (TypeError, ValueError):
            takes = ()
        wants, more = 'skip' in takes, {'failed': lambda key: self.asked.failed(game_id, key)} if 'failed' in takes else {}
        try:
            if wants:
                return self.own_sources(game, emit=emit, skip=skip, checked=lambda key: self.asked.checked(game_id, key), **more)
            return self.own_sources(game, emit=emit)
        finally:
            self.asked.finish(game_id)

    def _watch(self, token, game_id):
        """The page waits for a search another script is running; one sleeping thread ends the wait when that search stops showing signs of life."""
        def watch():
            end = time.time() + 60
            while self.asked.running(game_id) and time.time() < end:
                time.sleep(.5)
            self._finish(token, game_id, True)
        try:
            threading.Thread(target=watch, daemon=True).start()
        except RuntimeError:
            self._finish(token, game_id, True)

    def _finish(self, token, game_id, ok):
        with self.lock:
            self.done_games.add(game_id)
            if token in self.searches:
                self.searches[token]['state'] = 'done' if (ok or self.found.get(game_id)) else 'error'

    def _ask_own(self, game_id, game):
        """Our own scrapers' sources join a game whose sources were already found (once per game until Kodi restarts). Never raises; a failure is a log line."""
        if not self.own_sources:
            return
        with self.lock:
            if game_id in self.asked_own:
                return
            self.asked_own.add(game_id)

        action, skip = self.asked.plan(game_id)
        if action == 'wait':
            return

        def merge(own):
            with self.lock:
                seen = {x.get('id') for x in self.found.get(game_id, [])}
                self.found[game_id] = list(self.found.get(game_id, [])) + [x for x in own if x.get('id') not in seen]
                joined = self.found[game_id]
            self._publish(game_id, joined)

        def late():
            try:
                merge(list(self._search(game_id, game, merge, skip) or []))
            except Exception as error:
                log('sources for %s (own): %s (%d threads alive)' % (game_id, type(error).__name__, threading.active_count()))
        try:
            threading.Thread(target=late, daemon=True).start()
        except RuntimeError:
            with self.lock:self.asked_own.discard(game_id)

    def searching_game(self, game_id, token):
        with self.lock:
            search = self.searches.get(token)
        return bool(search and search['game'] == game_id and search['state'] == 'searching')

    def game_search_failed(self, token):
        with self.lock:
            search = self.searches.get(token)
        return bool(search and search['state'] == 'error')

    def cancel_game_search(self, token):
        with self.lock:
            search = self.searches.pop(token, None)
            if search and search['state'] == 'searching' and not self.found.get(search['game']):
                self.asked_own.discard(search['game'])   # stopped before it found anything: the next page for this game must search (it said "No streams yet, checked just now" without looking)
