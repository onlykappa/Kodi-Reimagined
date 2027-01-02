"""Peer-to-peer start-up, seeder and health rules (roadmap step 19). Plain Python.

rank() orders verified torrent candidates for direct streaming (seeders first, a size a phone can start quickly, the quality the person asked
for); stream_best() tries them one at a time, each with a bounded wait and a visible "Waiting for peers" state, records each swarm in the shared
source health so a dead one is not retried until its cooldown ends, stops on cancel, and gives a typed outcome when nothing starts.
"""
import os
import re
import threading
import time

import direct_stream
import source_contract
from reimagined_words import t

MIN_SEEDERS = 2            # one lonely seeder rarely sustains a stream start
MAX_STREAM_BYTES = 30 << 30
FIRST_WAIT = 90
NEXT_WAIT = 60
TOTAL_WAIT = 240           # the whole direct attempt, however many swarms
NO_CONNECT_WAIT = 22        # no seed or data this long after the start and another swarm is waiting: move on. Was 30, and 15 before that (too short over a VPN: about 9 s just to list peers). PC 2026-12-25: the one try that got seeds had them 19 s in; four dead ones each held 30 s.
STRONG_PEERS = 30          # a swarm this big has enough people who accept a connection even when the phone cannot take incoming ones (a VPN without a forwarded port)
MAX_TRIES = 7              # stalled swarms now give up quickly (see Patience), so more of them fit in TOTAL_WAIT
SLOW_START = 15            # seconds of data before the speed is judged (swarm too slow to fill the start buffer soon: dropped when another swarm waits)
SLOW_PROJECTED = 90        # a buffer that would need more than this many more seconds at its pace so far is too slow
DEAD_WAIT = 12             # a swarm no tracker saw a single peer in (swarm_scan) gets this long to show metadata: the DHT can still find it, but rarely does
NO_DATA_WAIT = 30          # a swarm that has delivered nothing is dropped after this, even when it is the only one (owner, 2026-12-07: "what happened to 30")
CONNECTED_WAIT = 30       # peers are connected but no data yet (a VPN without inbound ports is slow to the first piece): this long after the first connection, not after the start
HANDOFF_WAIT = 45          # Windows: the buffer is full (100 %) but the player has not shown a picture; this long after it filled the hand-over gets to finish (PC log 2026-12-19, NCIS try 4: full at ~15 s, dropped as a 'stall' at ~35 s with the player never opened)
STALL_WAIT = 20            # a swarm whose buffer stopped growing this long ago is dropped (owner log de77f70f: 52 % then no peers for 40 s)
STALL_CAP, LIVELY = 60, 150      # ... but not while it still receives LIVELY kB/s or more, until STALL_CAP: the figure moves only when a whole piece is done (Sir, 2026-12-26)
HEALTHY_SEEDERS = 5
HEAVY = re.compile(r'remux|hevc|x265|h\.?265|10[ ._-]?bit|2160p|\b4k\b|\buhd\b', re.I)   # costly for a phone and a VPN without inbound ports
BIG_BYTES = 8 << 30
MORE_WAIT = 30             # seconds a swarm may take while another one is waiting its turn
QUALITY_ORDER = {'4k': 0, '2160p': 0, '1080p': 1, '720p': 2, '480p': 3, 'sd': 4}
STATUS = 'KodiIOS.DirectStream.Status'
DAMAGED_PIECES = 2           # a version that delivered this many wrong pieces and did not play is put aside
LONE_WAIT, LONE_SPEED = 100, 50      # see Patience._one_slow_sender
TRICKLE_READINGS = 3
RECENT_REST = 120           # a version that played in the last day and failed once
SWARM_REST = 30 * 60        # a version with no seed or a stalled buffer rests this long (the two minutes of other sources had ended before the next try)
PACK_WAIT = 30      # seconds a strong pack gets by itself when it could not race
DAMAGED_REST = 24 * 3600     # for this long, also after a restart (PC 2026-12-25: one piece fell back to 0 three times; the two-minute rest had ended by the next evening try)


def key(candidate):
    return 'swarm:' + str(candidate.get('torrent_hash') or '').lower()


def running(request):
    """Seconds the film or the episode runs (45 min an episode, 110 a film, when the request does not say)."""
    request = request or {}
    try:
        minutes = float(request.get('runtime') or 0)
    except (TypeError, ValueError):
        minutes = 0
    return 60 * (minutes or (45 if str(request.get('media_type') or '') == 'episode' else 110))


def _needed(candidate, request):
    """kB a second a single episode or film needs to keep playing: its size over its running time."""
    return int(float(candidate.get('size') or 0) / 1024 / running(request))


def viable(candidate):
    size = float(candidate.get('size') or 0)
    seeders = int(candidate.get('seeders') or 0)
    # 0 means the site did not say (several of our search sites list hashes without a count): tried last, after every source with a known count. 1 is a known lonely seeder: out.
    return (seeders >= MIN_SEEDERS or seeders == 0) and (size <= MAX_STREAM_BYTES or not size) and bool(candidate.get('torrent_hash'))


def _lonely(candidate):
    return not (int(candidate.get('seeders') or 0) >= MIN_SEEDERS or int(candidate.get('seeders') or 0) == 0)


def _swarm_tier(candidate):
    live = candidate.get('live')
    people = int(live[0]) if live and not candidate.get('dead') else 0
    return 0 if people >= STRONG_PEERS else 1 if people >= HEALTHY_SEEDERS else 2


def rank(candidates, wanted_quality='', health=None):
    """Viable candidates, swarms in cooldown left out, best first: asked-for quality, then seeders (capped so a huge count does not beat a sane size), then smaller.
    When every row is only too big (season and series packs, the usual answer for an anime episode) the smallest of those are tried rather than nothing: the engine
    fetches only the pieces of the one episode, so a pack's size is not what the phone downloads (owner log 62675475: Naruto, 11 sources, 0 worth trying)."""
    cooling = lambda c: health is not None and health.state(key(c)) == 'cooldown'
    out = [c for c in candidates if viable(c) and not cooling(c)]
    resting = False
    if not out and any(viable(c) for c in candidates):
        out, resting = [c for c in candidates if viable(c)], True      # everything is resting: the best one of them is still tried, never an empty list
    elif not out:
        out = sorted((c for c in candidates if c.get('torrent_hash') and not _lonely(c) and not cooling(c)), key=lambda c: float(c.get('size') or 0))
    import burnt_subs
    import release_kind
    out = release_kind.without_3d(out)
    out = burnt_subs.without(out)             # burned-in subtitles last resort only (owner log d4104513)
    asked = str(wanted_quality or '').lower()
    ordered = sorted(out, key=lambda c: (bool(c.get('dead')), bool(c.get('doubt')),                                         # swarms the trackers saw nobody in go last (swarm_scan), whatever their quality
                                      str(c.get('quality') or '').lower() != asked if wanted_quality else 0,
                                      str(c.get('quality') or '').lower() in ('4k', '2160p') and asked not in ('4k', '2160p'),   # 4K over peers only when asked for (iPhone 7 log 9457e17e: a 12 GB file went first)
                                      _swarm_tier(c),                                                     # a big swarm seen right now first, then a healthy one, then the rest (small ones rarely have anyone reachable)
                                      QUALITY_ORDER.get(str(c.get('quality') or '').lower(), 5),
                                      int(c.get('seeders') or 0) < HEALTHY_SEEDERS,                       # a swarm with a known healthy count first, then the small and the unknown
                                      bool(HEAVY.search(str(c.get('name') or ''))),                       # x264 before remux / HEVC / 10-bit at the same quality
                                      float(c.get('size') or 0) > BIG_BYTES,
                                      -min(int(c.get('seeders') or 0), 200), float(c.get('size') or 0)))
    if health is not None:
        # One that played in the last day goes first among its own quality only, so a 720p pick never turns into yesterday's 1080p, and a dead one is never moved up.
        for row in reversed([c for c in ordered if not c.get('dead') and health.state(key(c)) == 'recent']):
            was = ordered.index(row)
            ordered.remove(row)
            first = next((n for n, c in enumerate(ordered) if str(c.get('quality') or '').lower() == str(row.get('quality') or '').lower()), was)
            ordered.insert(first, row)
    return ordered[:1] if resting else ordered


def explain(candidates, health=None):
    """Why rows are out, as counts for the log: 'no_hash', 'lonely' (one seeder), 'cooling' (a swarm resting after failing), 'big' (over the size cap), 'ok'."""
    counts = {'no_hash': 0, 'lonely': 0, 'cooling': 0, 'big': 0, 'ok': 0}
    for c in candidates:
        if not c.get('torrent_hash'):
            counts['no_hash'] += 1
        elif _lonely(c):
            counts['lonely'] += 1
        elif health is not None and health.state(key(c)) == 'cooldown':
            counts['cooling'] += 1
        elif not viable(c):
            counts['big'] += 1
        else:
            counts['ok'] += 1
    return counts


def filling(home):
    """True while Elementum's buffer for the swarm being tried has started to fill (the app's torrent card publishes its percentage as IOSTorrent.Pct)."""
    try:
        return int(home.getProperty('IOSTorrent.Pct') or 0) > 0
    except Exception:
        return False


SWITCH_AFTER = 8           # seconds a swarm may show no data before a clearly healthier waiting swarm is taken instead (the re-check below)
RECHECK_EVERY = 5          # seconds between tracker re-scrapes while a swarm is waited for


class Recheck:
    """While one swarm is waited for, ask the trackers again every few seconds about the swarms still to try (swarm_scan, fresh), so a swarm that has gained people is noticed live
    (owner, 2026-12-08: "not just looking for quality, also for a seeder available"). `better()` is True when the swarm being tried has no healthy count and one still waiting has."""
    def __init__(self, scan, current, waiting, every=RECHECK_EVERY):
        self.scan, self.current, self.waiting, self.every = scan, current, list(waiting), every
        self.stop = threading.Event()
        self.rounds = 0

    def start(self):
        if self.waiting and self.scan is not None:
            threading.Thread(target=self._run, daemon=True).start()
        return self

    def _run(self):
        while not self.stop.wait(self.every):
            try:
                found = self.scan.scan([self.current] + self.waiting, fresh=True)
                self.scan.apply([self.current] + self.waiting, found)
                self.rounds += 1
            except Exception:
                pass

    @staticmethod
    def _people(candidate):
        live = candidate.get('live')
        return live[0] if live else 0

    def best_waiting(self):
        healthy = [c for c in self.waiting if not c.get('dead') and self._people(c) >= HEALTHY_SEEDERS]
        return max(healthy, key=self._people) if healthy else None

    def better(self):
        return self._people(self.current) < HEALTHY_SEEDERS and self.best_waiting() is not None

    def much_better(self):
        """A waiting swarm has at least twice this one's live peers (and is healthy): the only reason to leave a swarm that is still receiving data."""
        other = self.best_waiting()
        return other is not None and self._people(other) >= 2 * max(1, self._people(self.current))

    def close(self):
        self.stop.set()


def _files_list_open():
    """Windows: True while Kodi shows a list to pick a file from (Elementum's 'Files:' list for a torrent with several videos); the list is closed so it does not stay on screen."""
    import xbmc
    if xbmc.getCondVisibility('Window.IsActive(selectdialog)'):
        xbmc.executebuiltin('Dialog.Close(selectdialog,true)')
        return True
    return False


class Patience:
    """The wait for one swarm, read on every poll (backup_playback passes elapsed seconds against this limit).
    Data arriving keeps it going; nothing after NO_DATA_WAIT, or a buffer that stopped growing for STALL_WAIT, ends it at once so the next swarm gets its turn."""
    def __init__(self, home, full, clock=time.monotonic, dead=False, spare=False, better=None, faster=None, ceiling=None, files_open=None, engine=None, damaged=None, senders=None, recent=False):
        self.engine, self.lost = engine, False      # engine: p2p_engine_rest.Gone for this try (PC), else None
        self.removed = False
        self.home, self.full, self.clock, self.dead, self.spare, self.better = home, full, clock, dead, spare, better
        self.files_open = files_open if files_open is not None else (_files_list_open if os.name == 'nt' else None)
        self.files_seen = False
        self.faster, self.ceiling = faster, ceiling
        self.recent = recent      # this version played in the last day: LONE_WAIT before any drop
        self.base, self.fed, self.fed_at, self.looked_at = None, 0, None, None      # base: the percentage already there when this try began
        self.lively_at = None
        self.senders, self.deferred = senders, False      # senders: -> (seeds connected, kB/s) as the engine says, or None
        self.damaged, self.damaged_at, self.spoiled = damaged, None, 0      # damaged: pieces thrown away so far in this try
        self.began = self.last_pct = self.moved_at = self.connected_at = self.data_at = self.full_at = None
        self.pct = self.last_read = 0

    def _connected(self):
        try:
            if self.home.getProperty('IOSTorrent.Owner'):   # the peer card (peer_card.py) says so itself; its line 2 is "Picked a version", ticked from the first second (log 69da5afd: "connected 0 s in")
                return self.home.getProperty('IOSTorrent.Connected') == '1'
            return self.home.getProperty('IOSTorrent.Line.2.State') == 'ok'    # the older card's "Connected to peers" tick (torrent_card.py)
        except Exception:
            return False

    def reason(self):
        """Why the last answer ended the wait, for one log line."""
        if self.began is None:
            return 'not started'
        if self.lost:
            return 'the torrent engine stopped'
        if self.removed:
            return 'its torrent is gone from the engine'
        if self.spoiled:
            return '%d damaged pieces while another version waits' % self.spoiled
        if self.deferred:
            return 'too slow: one sender, %d %% in %d s, goes to the back of the line' % (self.pct, self.clock() - self.began)
        if self.files_seen:
            return 'opened a file list (a season pack), not one video'
        now = self.clock()
        if self.pct > 0:
            if self._handing_over():
                return 'buffer full, the player did not open in %d s' % (now - self.full_at)
            if now - self.moved_at >= STALL_WAIT:
                return 'buffer stalled at %d %% for %d s' % (self.pct, now - self.moved_at)
            return 'too slow: %d %% in %d s' % (self.pct, now - self.data_at) if self._leave_slow(now) else 'time ran out at %d %%' % self.pct
        if self.better is not None and self.pct <= 0 and now - self.began >= SWITCH_AFTER and self.better():
            return 'no data after %d s while another swarm now has peers' % (now - self.began)
        if self.connected_at is not None:
            return 'connected to peers %d s in but no data after %d s' % (self.connected_at - self.began, now - self.began)
        if self.spare and now - self.began >= NO_CONNECT_WAIT:
            return 'no peers connected after %d s' % (now - self.began)
        return 'no peers or metadata after %d s' % (now - self.began)

    def _files(self):
        try:
            self.files_seen = bool(self.files_open())
        except Exception:
            self.files_seen = False
        return self.files_seen

    def _pct(self):
        """The buffer, or 0 while it has not risen above what was already there when the try began (PC 2026-12-25: 66 % left from an earlier play was read as a try that
        had filled to 66 % and then stalled). A full buffer counts whenever it is seen."""
        try:
            pct = int(self.home.getProperty('IOSTorrent.Pct') or 0)
        except Exception:
            return 0
        return pct if pct >= 100 or pct > (self.base or 0) else 0

    def _look(self, now):
        """The engine's own line, every 2 s: the percentage the try began with, and whether someone is sending (a seed connected and a speed above nothing)."""
        if self.senders is None or (self.looked_at is not None and now - self.looked_at < 2):
            return
        self.looked_at = now
        try:
            seen = self.senders()
        except Exception:
            return
        if not seen:
            return
        if self.base is None:
            self.base = seen[2]
        if seen[0] >= 1 and seen[1] > 0:
            self.fed, self.fed_at = self.fed + 1, now
        if seen[1] >= LIVELY:
            self.lively_at = now

    def _still_coming(self, now):
        return self.lively_at is not None and now - self.lively_at <= 5 and now - self.moved_at < STALL_CAP

    def _trickling(self, now):
        """Data is arriving though not 1 % of the buffer yet: several readings with someone sending, the last one not long ago."""
        return self.fed >= TRICKLE_READINGS and now - self.fed_at < STALL_WAIT

    def restart(self):
        """The engine takes this try over (not from its first pieces): its buffer starts from nothing, so what the card showed until now is not its progress. Round 9
        (2026-12-26): a figure left from the first way read as a buffer stalled at 99 %, and the only version was dropped 5 s after the player started."""
        self.base, self.fed, self.fed_at, self.looked_at, self.lively_at = None, 0, None, None, None
        self.pct = self.last_read = 0
        self.data_at = self.full_at = None
        if self.began is not None:
            self.moved_at = self.clock()

    def __call__(self):
        limit = self._limit()
        if limit == 0.001 and self.recent and not (self.lost or self.spoiled or self.files_seen) and self.clock() - self.began < LONE_WAIT:
            return LONE_WAIT
        return max(limit, LONE_WAIT) if self.recent and limit > 0.001 else limit

    def _limit(self):
        now = self.clock()
        if self.began is None:
            self.began = self.moved_at = now
        if self.engine is not None and self.engine.gone():
            self.lost = True
            return 0.001                      # the engine died: nothing will ever come
        gone = getattr(self.engine, 'removed', None)
        if gone is not None and gone.is_set():
            self.removed = True
            return 0.001                      # this try's torrent left the engine
        if self.files_open is not None and self._files():
            return 0.001                      # a pack: Elementum asks which file; that question is not progress, so the next version gets its turn. Checked even when the engine
                                              # already shows data (a film with 11 files showed 81 % while its Files list sat on screen for 20 s, PC 2026-12-20, build 7f0811ea)
        self._look(now)
        pct = self._pct()
        if self.spare and self.damaged is not None and pct < 100 and (self.damaged_at is None or now - self.damaged_at >= 2):      # the log is read every 2 s, not every poll
            self.damaged_at = now
            count = self.damaged()
            if count >= DAMAGED_PIECES:
                self.spoiled = count
                return 0.001      # a version that keeps delivering wrong data can fall and climb for ever (PC 2026-12-25: one piece, three times)
        if pct > self.last_read:      # any rise since the last reading: the engine's figure can fall (75 to 52 %, PC 2026-12-25) while data still comes in
            self.moved_at = now
        self.last_read = pct
        if pct > self.pct:
            self.pct = pct
            if self.data_at is None:
                self.data_at = now
        if os.name == 'nt' and self.pct >= 100 and self.full_at is None:
            self.full_at = now
        if self._handing_over_open():
            # A full buffer is not a stall: Windows gives the hand-over to the player HANDOFF_WAIT seconds, also past the time left for all versions (PC 2026-12-25: a version
            # reached 100 % as the four minutes ended and was thrown away instead of played).
            return self.full_at - self.began + HANDOFF_WAIT
        elapsed = now - self.began
        if self.pct <= 0:
            if self.better is not None and elapsed >= SWITCH_AFTER and self.better():
                return 0.001                  # another swarm still to try now shows healthy peers and this one shows no data: move on
            if self.connected_at is None and self._connected():
                self.connected_at = now
            if self._trickling(now):
                if self._one_slow_sender(now, elapsed):
                    self.deferred = True
                    return 0.001
                return max(self.full, LONE_WAIT, elapsed + STALL_WAIT)      # then the 100 s rule above decides, not the wait for a first percent
            if self.spare and self.connected_at is None and elapsed >= NO_CONNECT_WAIT:
                return 0.001                  # nobody connected and another swarm is waiting
            if self.connected_at is not None:
                return min(self.full, max(NO_DATA_WAIT, self.connected_at - self.began + CONNECTED_WAIT))
            return min(DEAD_WAIT if self.dead else NO_DATA_WAIT, self.full)
        if now - self.moved_at >= STALL_WAIT and not self._still_coming(now):
            return 0.001                      # stalled: any elapsed time is past it
        if self._one_slow_sender(now, elapsed):
            self.deferred = True
            return 0.001
        if self._leave_slow(now):
            return 0.001
        # Data is arriving: the try keeps its turn, past its own first wait and past the time for all versions; the stall rule above is its end (PC 2026-12-25: a buffer
        # reached 100 % as the four minutes ended and was thrown away). Back, Cancel and the VPN stop are separate and stay as quick as before.
        return max(self.full, elapsed + STALL_WAIT)

    def _one_slow_sender(self, now, elapsed):
        """After LONE_WAIT still one sender at most, under LONE_SPEED kB/s and far from full, while another version waits (PC 2026-12-25: such a version woke up at about 70 s twice, so it gets 100)."""
        if not (self.spare and self.senders is not None and elapsed >= LONE_WAIT and (self.pct <= 0 or self.slow(now))):
            return False
        try:
            seen = self.senders()
        except Exception:
            return False
        return bool(seen) and seen[0] <= 1 and seen[1] < LONE_SPEED

    def _handing_over_open(self):
        return os.name == 'nt' and self.full_at is not None

    def _handing_over(self):
        """True when the buffer filled and the hand-over time has run out."""
        return self._handing_over_open() and self.clock() - self.full_at >= HANDOFF_WAIT

    def _leave_slow(self, now):
        """A slow swarm is left only for one with clearly more people; data that is arriving is never thrown away for a guess (owner, 2026-12-08: "don't have it drop if it's working")."""
        return bool(self.spare and self.faster is not None and self.slow(now) and self.faster())

    def slow(self, now):
        """True when the buffer fills so slowly (one weak peer: owner log 8b99f0e2 reached 20 % in 60 s) that it would need more than SLOW_PROJECTED more seconds."""
        if self.data_at is None or now - self.data_at < SLOW_START or self.pct <= 0:
            return False
        rate = self.pct / max(1.0, now - self.data_at)
        return (100 - self.pct) / rate > SLOW_PROJECTED


def _senders(card):
    try:
        if getattr(card, 'numbers', None) is not None:      # p2p_direct gives them itself
            engine = card.s['engine']
            return engine['seeds'][0], engine['speed'], engine['pct']
        seen = card.engine_read.read()
        return (seen['seeds'][0], seen['speed'], seen['pct']) if seen else None
    except Exception:
        return None


def _damaged(card):
    try:
        return int(card.engine_read.damaged())
    except Exception:
        return 0


def status_text(elapsed, wait):
    wait = wait() if callable(wait) else wait
    left = max(0, int(wait - elapsed))
    return t('Waiting for peers · %d s') % left


def startable(candidates, request, wanted_quality='', health=None, with_packs=False, packs=(), note=None):
    """-> (the versions a stream would try, best first, the pack among them or None: it races beside the single versions). The one rule for what can be used: stream_best plays by it, and on Windows
    the quality card offers by it (p2p_offer), so a quality on the card always has something to try. with_packs: a season pack that holds the episode may be used, loading only that
    episode (Windows). packs: hashes seen to hold several videos before."""
    packed = []
    everyone = list(candidates or ())
    if os.name == 'nt' and str((request or {}).get('media_type') or '') == 'episode':
        # PC 2026-12-19: 3 of 4 versions of an episode were season packs; Elementum opened its raw "Files:" list for them and the loop counted that as waiting until time ran out.
        import peer_download
        candidates, _limit = peer_download.for_one_episode(everyone, log=lambda text: note and note(text))
        # A stream (not a download) may still take one pack with far more people, when its name fits the season: only the episode's own file is picked from it (file_pick)
        if with_packs:
            import p2p_race
            packed = [c for c in everyone if (not any(c is s for s in candidates) or str(c.get('torrent_hash') or '').lower() in packs)
                      and p2p_race.pack_fits(c.get('name'), (request or {}).get('season'), (request or {}).get('episode'))]
            candidates = [c for c in candidates if str(c.get('torrent_hash') or '').lower() not in packs]
    else:
        candidates = everyone
    ranked = rank(candidates, wanted_quality, health)
    if os.name == 'nt' and ranked and all(c.get('dead') for c in ranked):
        # Versions nobody shares must not keep out one that has people but was set aside for less (it rests after a failed try, or is very big)
        ranked = rank([c for c in candidates if not c.get('dead')], wanted_quality, health) + ranked
    ranked = ranked[:MAX_TRIES]
    pack_first = None
    if packed:
        import own_pipeline
        import p2p_race
        picked = own_pipeline.bucket_of(wanted_quality or (ranked[0] if ranked else packed[0]).get('quality'))
        usable = rank([c for c in packed if own_pipeline.bucket_of(c.get('quality')) == picked and not c.get('dead')], '', health)
        pack_first = p2p_race.strong_pack(ranked, usable)
        if pack_first is None and usable and all(c.get('dead') for c in ranked):
            pack_first = usable[0]      # nothing but dead single versions, or none: a pack that could not be counted is better than nothing
        if pack_first is not None:
            ranked = [pack_first] + ranked[:MAX_TRIES - 1]
    return ranked, pack_first


def stream_best(candidates, request, playback, home, gate, health=None, force=False, cancel=None, wanted_quality='', clock=time.monotonic, show=None, started=None, dropped=None, note=None, card=None, engine_ok=None, scan=None, engine_watch=None, together=None, packs=(), files=None):
    """-> (candidate, 'playing'). Raises Outcome: empty (nothing viable), canceled, refused (prompt declined), timeout/offline (every try failed)."""
    import flow_trace as trace
    if os.name == 'nt':
        try:   # the Files: question Elementum asks for a torrent with several videos is answered from this (file_pick, Windows)
            import file_pick
            file_pick.publish(home, request)
        except Exception:
            pass
    ranked, pack_first = startable(candidates, request, wanted_quality, health, with_packs=together is not None, packs=packs, note=note)
    trace.mark('p2p', 'ranked', tries=len(ranked), of=len(candidates), wanted=wanted_quality or '-')
    if not ranked:
        raise source_contract.Outcome(source_contract.EMPTY)
    began, last, asked = clock(), None, False
    if card:
        card.open(len(candidates), len(ranked))
    queue, number = list(ranked), -1
    raced = waiting = None      # waiting: the race's winner, loading in the engine until its own try begins
    def run_race(queue):
        nonlocal raced, waiting, asked
        import p2p_race
        single = [c for c in ranked if c is not pack_first]
        group = p2p_race.eligible(single, request or {}, str(single[0].get('quality') or '').lower()) if single else []
        if pack_first is not None:      # far more people than any single version: it is one of those side by side, and goes straight to the engine also when it is the only one
            trace.mark('p2p', 'strong pack in the race', hash=str(pack_first.get('torrent_hash') or '')[:8], beside=len(group))
            group = [pack_first] + group
        if len(group) >= 2 or pack_first is not None:
            try:
                gate()
            except Exception as error:
                if type(error).__name__ in ('Canceled', 'Cancelled'):
                    raise source_contract.Outcome(source_contract.REFUSED)
                raise
            if show:
                show(t('Streaming from peers'))
            group = [c for c in group if any(c is q for q in queue)]
            winner, silent, safe = together(group, health=health, cancel=cancel, time_left=lambda: TOTAL_WAIT - (clock() - began), **({'pack': pack_first} if pack_first is not None else {}))
            asked = safe      # a VPN that was lost meanwhile: the next try asks again and shows the card
            queue = [c for c in queue if c is not winner and not any(c is s for s in silent)]
            if winner is not None:
                raced, waiting = key(winner), winner
                queue.insert(0, winner)
            elif not queue and silent:
                queue = [silent[0]]      # all silent and nothing else left: the best of them still gets one normal try (PC 2026-12-25: a version woke after longer than 20 s)
            if not queue:
                raise source_contract.Outcome(source_contract.TIMEOUT)
        return queue
    if together is not None:      # Windows: the best of the picked quality start at once (p2p_race); the winner's try comes first
        queue = run_race(queue)
    later, set_back = [], set()      # versions sent to the back of the line: each once, with no rest period
    try:
        while queue or later:
            if not queue:
                queue, later = later, []
            number += 1
            if number:
                raced = None
                # The swarms still to try are asked about again (the live counts moved while the last one was waited for) and put in order again before the next is taken.
                again = rank([c for c in queue if key(c) not in set_back], wanted_quality, health)
                queue = (again + [c for c in queue if key(c) in set_back]) if again else queue
            candidate = queue.pop(0)
            left = TOTAL_WAIT - (clock() - began)
            trace.mark('p2p', 'loop top', number=number + 1, left_s=int(left))
            if left <= 5:
                trace.mark('p2p', 'loop stops: total time used', number=number + 1)
                break
            if cancel and cancel():
                trace.mark('p2p', 'loop stops: cancel is set', number=number + 1)
                raise source_contract.Outcome(source_contract.CANCELED)
            if engine_ok is not None and not engine_ok():
                trace.mark('p2p', 'loop stops: the engine does not answer', number=number + 1)
                if note:
                    try:
                        note('p2p: the torrent engine stopped answering; no more tries')
                    except Exception:
                        pass
                raise source_contract.Outcome(source_contract.OFFLINE)
            # Owner log e7fb2f19 (iPhone 16): one swarm sat on "Waiting for peers" with no metadata for 58 s of its 90 until Cancel. While other swarms are still to try, a swarm gets MORE_WAIT
            # seconds to show any metadata; the last one keeps the long wait.
            more = bool(queue)
            full = PACK_WAIT if candidate is pack_first and raced != key(candidate) else FIRST_WAIT if number == 0 else NEXT_WAIT      # TOTAL_WAIT only says whether another try may start (above)
            # Owner log 092b390f (build 1077, iPhone 16): at 30 s the first swarm was 25 % into its buffer; it was dropped for the next one and finished 9 s later with nobody to play it, and the
            # screen froze on "Connecting to peers". A swarm that is filling its buffer keeps the long wait; only one that shows nothing is left after MORE_WAIT.
            recheck = Recheck(scan, candidate, queue).start() if scan is not None and queue else None
            watch = engine_watch() if engine_watch else None
            if watch:
                watch.ident = str(candidate.get('torrent_hash') or '').lower()
            played_lately = health is not None and health.state(key(candidate)) == 'recent'
            wait = Patience(home, full, clock, dead=bool(candidate.get('dead')), spare=more, better=recheck.better if recheck else None, faster=recheck.much_better if recheck else None, ceiling=left, engine=watch, damaged=lambda: _damaged(card), senders=(lambda: _senders(card)) if os.name == 'nt' else None, recent=played_lately)

            if raced == key(candidate):
                wait.base = 0      # what is already there was loaded a moment ago for this very play: it counts as this try's own progress

            def tick_for(wait):
                def tick(elapsed):
                    if show:
                        show(status_text(elapsed, wait), int(min(100, 100 * elapsed / max(1, wait() if callable(wait) else wait))))
                    if card:
                        card.tick(elapsed, wait() if callable(wait) else wait)
                return tick
            if show:
                show(status_text(0, wait), 0)
            if together is not None:
                import p2p_race
                p2p_race.settle(candidate.get('torrent_hash') or '')      # one the race is still removing is not added again under its feet
            if raced == key(candidate):
                waiting = None      # its own try: from here the usual clean-up has it
            if started and raced != key(candidate):      # the race noted it before it was added
                started(candidate)           # its hash is noted before the engine adds it, so a stream that is cut short is still cleaned up
            if card:
                card.start_try(number + 1, candidate)
            trace.mark('p2p', 'try start', number=number + 1, quality=candidate.get('quality') or '?', seeders=candidate.get('seeders') or '?', pack=int(candidate is pack_first), needed_kbps=_needed(candidate, request) if candidate is not pack_first else '?', size_gb=round(float(candidate.get('size') or 0) / 1e9, 1),
                       hash=str(candidate.get('torrent_hash') or '')[:8], wait_s=int(full), live=candidate.get('live') or '-', dead=int(bool(candidate.get('dead'))))
            try:
                result = direct_stream.stream(candidate, request, playback, home, (lambda: None) if asked else gate, health=health, force=force, cancel=cancel, wait=wait,
                                              tick=tick_for(wait) if (show or card) else None, **({'files': files} if files is not None else {}))
                asked = True
                if recheck:
                    recheck.close()
                if watch:
                    watch.close()
            except source_contract.Outcome as outcome:
                if recheck:
                    recheck.close()
                if watch:
                    watch.close()
                if wait.lost and outcome.kind == source_contract.TIMEOUT:
                    outcome = source_contract.Outcome(source_contract.OFFLINE)      # not the swarm's doing
                trace.mark('p2p', 'try ended', number=number + 1, kind=outcome.kind, why=wait.reason())
                if card and not wait.lost and outcome.kind not in (source_contract.CANCELED, source_contract.REFUSED):
                    try:
                        import peer_card
                        card.end_try(*peer_card.classify(wait.reason()))
                    except Exception:
                        pass
                if note:
                    try:
                        note('p2p: try %d of %d (%s %s seeders) ended: %s, %s' % (number + 1, len(ranked), candidate.get('quality') or '?', candidate.get('seeders') or '?', outcome.kind, wait.reason()))
                    except Exception:
                        pass
                if dropped and outcome.kind != source_contract.REFUSED:
                    trace.mark('p2p', 'dropping the swarm', number=number + 1)
                    dropped(candidate)               # a swarm that did not play, or one the person cancelled, is not kept as a download
                    trace.mark('p2p', 'swarm dropped', number=number + 1)
                if outcome.kind in (source_contract.CANCELED, source_contract.REFUSED):
                    raise                               # the person said no: never advance on a cancel or a declined prompt
                if wait.lost:
                    raise outcome                       # the engine died: the attempt ends, and the swarm gets no rest period for it
                asked = asked or outcome.kind == source_contract.TIMEOUT
                last = outcome
                if wait.deferred and key(candidate) not in set_back:
                    set_back.add(key(candidate))
                    later.append(candidate)
                    trace.mark('p2p', 'next version', after=number + 1, of=len(ranked), back_of_line=1)
                    continue
                if health is not None and outcome.kind != source_contract.UNSUPPORTED:
                    bad = _damaged(card)
                    health.record(key(candidate), outcome.kind, wait=DAMAGED_REST if bad >= DAMAGED_PIECES else RECENT_REST if played_lately else SWARM_REST)
                    if bad >= DAMAGED_PIECES:
                        trace.mark('p2p', 'version put aside: damaged pieces', number=number + 1, pieces=bad)
                trace.mark('p2p', 'next version', after=number + 1, of=len(ranked))
                continue
            if health is not None:
                health.record(key(candidate), source_contract.OK)
            trace.mark('p2p', 'playing', number=number + 1)
            if show:
                show('')
            return candidate, result
    finally:
        if waiting is not None and dropped:      # left before its try began (cancel, a silent engine, no time, an error): it is not left loading
            dropped(waiting)
    trace.mark('p2p', 'no version played', tried=len(ranked), last=getattr(last, 'kind', '-'))
    if show:
        show('')
    raise last or source_contract.Outcome(source_contract.TIMEOUT)
