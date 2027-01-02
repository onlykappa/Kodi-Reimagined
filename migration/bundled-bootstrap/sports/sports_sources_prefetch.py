"""Find sources for live games before anyone asks (owner, 2026-11-20: "it should find sources as soon as games are live and have it ready so you
dont have to press check").

A service loop: every `every` seconds, if nothing else is using The Crew (a video is not playing, no game page is searching), take the live
games the owner follows (the provider already applies the league filter) that have no source yet, and search for the soonest-started one the same way a game
page does (provider.request_game). Sources found stay with the game (sports_hybrid.found), so its page opens with them listed; a game with none is
tried again after RETRY seconds while it is live. One search at a time, so Crew's collector is never asked twice.
"""
import os
import threading
import time

EVERY = 60          # seconds between looks at the live games
RETRY = 300         # seconds before a live game that had no source is searched again (a walk is 15-66 s of Crew's pages: scanning again and again is heat and battery)
MAX_SEARCH = 175    # the longest one search is waited for (a game page's own limit is 150)
AFTER_SEARCH = 0 if os.name == 'nt' else 3    # (Windows: no wait, the next game is searched at once; the loop's own 1 s step remains)
_AFTER_SEARCH_PHONE = 3    # seconds before the next game is searched when one search has just finished (owner, build 659 log 4a05fc8f: one search a minute left the NBA game with "no
                    # source yet" two minutes after launch, and the owner wants streams in 5-10 s: the games are now searched back to back)
LEAGUE_FIRST = {'NFL': 0, 'NBA': 1, 'NHL': 2, 'MLB': 3, 'NCAAF': 4, 'NCAAB': 5, 'WNBA': 6, 'MLS': 7, 'EPL': 8, 'UCL': 9}   # the leagues people open first are searched first


NEW_LIVE_FOR = 600  # a game that has just gone live is a "new" game for this many seconds (owner, 2026-12-17, 4b: "once a game registers as live it should immediately look for sources"; Windows first, shared with the phone 2026-12-20)
WINDOWS = os.name == 'nt'   # Windows keeps its Version 1 first-look rule (every game seen live is new)
NEW_LIVE_RETRY = 45  # and while it is new and has no source yet it is searched again after this many seconds, ahead of every other game

WARM_AFTER = 25     # seconds after launch before sources are looked for without Sports having been opened (build 653 log 5ee55982: at 8 s the search's Crew start-up shared the phone with the app's own start-up and a tap on Live Now took 6.5 s to open its page, so it was tapped three times)
SEEN_FOR = 3 * 3600  # hours after Sports was opened (or after launch, for the warm-up) that sources are kept looked for


def idle_for_search(seen, started, now, on_wifi):
    """False when the search may go ahead. `seen` is when Sports was last opened ('' or 0 when not this session). Owner, build 639 log fd1d028c: on a cold start
    the first game's Play button waited about 30 s for Crew's first scan, because nothing looked for sources until Sports was opened. The look now begins
    WARM_AFTER seconds after launch, on Wi-Fi, so the scan is done (or well on its way) when the owner gets to a game. The service's own checks (a video is
    playing, a game page is searching) still apply on top of this."""
    try:
        seen = float(seen or 0)
    except (TypeError, ValueError):
        seen = 0.0
    if seen:
        return now - seen > SEEN_FOR
    if now - started < WARM_AFTER or now - started > SEEN_FOR:
        return True
    return not on_wifi


class Prefetch:
    def __init__(self, get_provider, busy=lambda: False, log=lambda text: None, clock=time.time, sleep=time.sleep, paused=lambda: False, after=None, priority=lambda: ''):
        self.get_provider, self.busy, self.log, self.clock, self.sleep, self.paused = get_provider, busy, log, clock, sleep, paused
        self.measured = set()   # game ids already handed to `after`
        self.priority = priority   # Windows: the id of the game the person is looking at (a focused Live Now row); it is searched before every other game
        self.after = after   # Windows only: called with the game id once its search has found sources (sizes and speeds are measured behind it); the phone passes nothing
        self.attempts = {}   # game id -> when it was last searched
        self.first_seen = {}  # game id -> when this prefetch first saw it live
        self.looked = False  # the first look has been made
        self.fresh = False   # the game the last tick searched had never been searched before (the first pass over the live games)
        self.lock = threading.Lock()   # several loops may share one Prefetch (the PC searches 3 games at once): each takes a different game

    def tick(self):
        """One look. Returns the game id searched, or None."""
        if self.busy():
            return None
        provider = self.get_provider()
        try:
            games = provider.live_games()
        except Exception as error:
            self.log('prefetch: live games unavailable (%s)' % type(error).__name__)
            return None
        now = self.clock()
        live = {g['id'] for g in games}
        for gone in [gid for gid in self.attempts if gid not in live]:
            del self.attempts[gone]   # it ended: forget it
        for gone in [gid for gid in self.first_seen if gid not in live]:
            del self.first_seen[gone]
        for game in games:
            if game['id'] not in self.first_seen:
                # Phone: the first look after launch sees every live game at once, so only a game seen live AFTER that is new.
                # Windows keeps its Version 1 rule: every game seen live counts as new, at launch too (asked again within a minute).
                self.first_seen[game['id']] = now if (self.looked or WINDOWS) else now - NEW_LIVE_FOR
                self.log('prefetch: %s %s went live (seen at tick; start %s s ago; %s)' % (game.get('league'), game['id'], int(now - (game.get('start') or now)), 'has sources' if game.get('sources') else 'no source yet'))
        self.looked = True
        chosen = None
        with self.lock:
            def new(g):
                return now - self.first_seen.get(g['id'], now) < NEW_LIVE_FOR   # a game that has only just gone live goes first, whatever its league

            try:
                wanted = self.priority() or ''
            except Exception:
                wanted = ''
            if self.after:   # Windows: a live game that already has sources (found earlier, or by its page) is measured once as well
                for game in games:
                    if game.get('sources') and game['id'] not in self.measured:
                        self.measured.add(game['id'])
                        self.after(game['id'])
            for game in sorted(games, key=lambda g: (0 if g['id'] == wanted else 1, 0 if new(g) else 1, LEAGUE_FIRST.get(g.get('league'), 99), g.get('start') or 0)):
                if game.get('sources'):
                    continue
                last = self.attempts.get(game['id'])
                if last is not None and now - last < (NEW_LIVE_RETRY if new(game) else RETRY):
                    continue
                self.fresh = game['id'] not in self.attempts
                self.attempts[game['id']] = now
                chosen = game
                break
        if chosen is None:
            return None
        self._search(provider, chosen)
        return chosen['id']

    def _search(self, provider, game):
        gid = game['id']
        began = self.clock()
        seen = self.first_seen.get(gid)
        self.log('prefetch: %s search started (%s s after it went live)' % (gid, int(began - seen) if seen else '?'))
        try:
            token = provider.request_game(gid)
            while provider.searching_game(gid, token) and self.clock() - began < MAX_SEARCH:
                if self.paused() or self.busy():   # the last Sports page closed, or a video plays / a game page searches / the person is using the screen: stop here, look again later
                    provider.cancel_game_search(token)
                    self.attempts.pop(gid, None)
                    self.log('prefetch: %s paused, %s' % (gid, 'Sports was closed' if self.paused() else 'the person is using the screen'))
                    return
                self.sleep(1)
            if provider.searching_game(gid, token):
                provider.cancel_game_search(token)
            found = provider.game(gid)
            count = len((found or {}).get('sources') or [])
            self.log('prefetch: %s %s: %s (search took %d s, %s s after it went live)' % (game.get('league'), gid, ('%d source(s) ready' % count) if count else 'no source yet', self.clock() - began, int(self.clock() - seen) if seen else '?'))
            if count and self.after:
                self.measured.add(gid)
                self.after(gid)
        except Exception as error:
            self.log('prefetch: %s failed (%s)' % (gid, type(error).__name__))


def watch(get_provider, busy, wait, log=lambda text: None, every=EVERY, first=20, poke=lambda: False, paused=lambda: False, prefetch=None):
    """The service loop; `wait(seconds)` returns True when Kodi is quitting. `poke()` is True once when a Sports page has just been opened: the look
    then happens at once instead of at the next minute (owner, build 618: tapping a live game said "Searching for sources" for a minute)."""
    prefetch = prefetch or Prefetch(get_provider, busy, log, paused=paused)
    waited, limit = 0, first
    while True:
        if wait(1):
            return
        waited += 1
        try:
            poked = bool(poke())
        except Exception:
            poked = False
        if waited < limit and not poked:
            continue
        waited, limit = 0, every
        try:
            if prefetch.tick() and prefetch.fresh:
                limit = AFTER_SEARCH   # the first pass over the live games runs back to back; a game searched again (no source last time) keeps the minute, so the phone does not scan all day
        except Exception as error:
            log('prefetch: tick failed (%s)' % type(error).__name__)
