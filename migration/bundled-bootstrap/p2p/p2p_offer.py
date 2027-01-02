"""Windows, P2P only: which qualities the quality card may offer (Sir, 2026-12-26: "it needs to wait for qualities to show and be available ... if it doesnt have one it shouldnt show up").

The card used to be filled from the names the search sites gave; who can send was only looked at afterwards, for the small number in a box. Now the count comes first:

* a quality is offered when a version the play itself could use (p2p_rules.startable, the very function the play orders its versions with) has someone who can send it now: a
  seeder a tracker sees, or people the DHT names. A pack that holds the episode counts, as it does in the play;
* counted, and nobody: not offered. Trackers that see only people who are still loading it count as nobody: there is no complete copy to send;
* not counted (no tracker answered, or the time was up): unknown is not nobody. The quality is offered, after the counted ones.
  A count that comes in later corrects the open card.

The count is a torrent request, so it is made only behind the gate: torrent_gate.may_search() here, and swarm_scan.scan and dht_peers.lookup ask the gate again themselves. A closed
gate means nothing is asked and everything is "not known"; picking one then meets the usual P2P or VPN question. Nothing is added to the engine here.
Plain Python 3.8; the scan, the DHT look, the gate and the clock can be given by tests."""
import threading
import time

LIMIT = 8.0          # seconds the card waits for the count at most (trackers: 3 s, up to 6 with slow names; then the DHT: 3)
DHT_ROWS = 6         # versions the DHT is asked about at most (dht_peers.look takes no more)
LINE = 'Checking who can send it'


def senders(row):
    """True: someone can send this version now. False: it was counted and nobody can. None: it was not counted."""
    live = row.get('live')
    if row.get('dead'):
        return False
    if row.get('dht') or (live and int(live[0]) > 0):
        return True
    return None if live is None else False


class Rows(list):
    """The rows the card may show, best first. `later(callback)`: callback(new rows) once, when a count that was not ready in time comes in."""
    later = None


class Count(object):
    def __init__(self, ranked, request, health=None, packs=(), with_packs=True, scan=None, look=None, may=None, log=None, clock=time.monotonic):
        self.ranked, self.request, self.health, self.packs, self.with_packs = list(ranked), request, health, packs, with_packs
        self.scan, self.look, self.may, self.log, self.clock = scan, look, may, log, clock
        self.done, self.stopped, self.lock, self.callback = threading.Event(), threading.Event(), threading.Lock(), None

    def start(self):
        threading.Thread(target=self._work, name='p2p-offer', daemon=True).start()
        return self

    def stop(self):
        """The person picked or left: a count still going asks nobody new and changes nothing any more."""
        with self.lock:
            self.stopped.set()
            self.callback = None

    def wait(self, cancel=None, limit=LIMIT, pause=None):
        """-> True when the count is in, False when it was cancelled or the time was up."""
        end = self.clock() + limit
        pause = pause or self.done.wait
        while not self.done.is_set():
            if cancel and cancel():
                self.stop()
                return False
            if self.clock() >= end:
                return False
            pause(0.1)
        return True

    # ---- what may be shown -----------------------------------------------------------------------------------------------------------------------

    def _groups(self):
        """[(quality, what the play would try for it, best first)], in the order of the automatic ranking."""
        import own_pipeline
        import p2p_rules
        groups = {}
        for row in self.ranked:
            groups.setdefault(own_pipeline.bucket_of(row.get('quality')), []).append(row)
        return [(key, p2p_rules.startable(rows, self.request, health=self.health, with_packs=self.with_packs, packs=self.packs)[0]) for key, rows in groups.items()]

    def offered(self):
        """The rows the card may show: the qualities with a sender first, then those that could not be counted. Empty: nobody can send any of it."""
        sure, unsure = [], []
        with self.lock:
            for _key, rows in self._groups():
                known = [r for r in rows if senders(r)]
                sure += known
                if not known:
                    unsure += [r for r in rows if senders(r) is None]
        out = Rows(sure + unsure)
        out.later = self.later
        return out

    def later(self, callback):
        """The card is open: tell it when the count comes in after all. Nothing when the count was in already, or every shown row is counted."""
        with self.lock:
            if self.stopped.is_set() or getattr(self, 'whole', False):
                return
            if not self.done.is_set():
                self.callback = callback
                return
        callback(self.offered())      # it came in between the wait and the card

    # ---- the count -------------------------------------------------------------------------------------------------------------------------------

    def _note(self, text):
        try:
            import own_pipeline
            own_pipeline.line(self.log, text)
        except Exception:
            pass

    def _work(self):
        began = self.clock()
        try:
            self._count()
        except Exception as error:      # noqa: BLE001 - not counted: the rows stay "not known"
            self._note('p2p count: stopped (%s)' % type(error).__name__)
        with self.lock:
            self.done.set()
            callback, self.callback = self.callback, None
        told = [senders(r) for r in self.ranked]
        self._note('p2p count: %d versions, %d with a sender, %d with nobody, %d not known, %.1fs%s' % (
            len(told), sum(t is True for t in told), sum(t is False for t in told), sum(t is None for t in told), self.clock() - began, ' (after the card)' if callback else ''))
        if callback:
            try:
                callback(self.offered())
            except Exception as error:      # noqa: BLE001
                self._note('p2p count: card not changed (%s)' % type(error).__name__)

    def _spread(self, groups, most=None):
        """One version of each quality in turn, so a long list of one quality never takes all the places."""
        out = [rows[n] for n in range(max([len(rows) for rows in groups] or [0])) for rows in groups if n < len(rows)]
        return out if most is None else out[:most]

    def _count(self):
        may = self.may
        if may is None:
            import torrent_gate
            may = torrent_gate.may_search
        if not may() or self.stopped.is_set():      # P2P off or the VPN not confirmed: no tracker and no DHT is asked
            self._note('p2p count: not made (P2P off or the VPN not confirmed)')
            return
        import own_pipeline
        import swarm_scan
        scan = self.scan or swarm_scan
        by_quality = {}
        for row in self.ranked:
            if row.get('torrent_hash'):
                by_quality.setdefault(own_pipeline.bucket_of(row.get('quality')), []).append(row)
        found = scan.scan(self._spread(list(by_quality.values())))
        with self.lock:
            if self.stopped.is_set():
                return
            scan.apply(self.ranked, found)
        # A quality the trackers give nobody for: its best versions are asked of the DHT, as the play does for them. Not those with people but no seeder: the DHT cannot tell the two apart.
        open_ones = [[r for r in rows if r.get('dead') or senders(r) is None] for _key, rows in self._groups() if not any(senders(r) for r in rows)]
        asked = self._spread([rows for rows in open_ones if rows], DHT_ROWS)
        if not asked or self.stopped.is_set() or not may():
            return
        look = self.look
        if look is None:
            import dht_peers
            look = dht_peers.look
        people = look([str(r['torrent_hash']).lower() for r in asked])
        with self.lock:
            if self.stopped.is_set():
                return
            for row in asked:
                n = int(people.get(str(row['torrent_hash']).lower(), 0) or 0)
                if n:
                    row.update(dead=False, live=(n, 0), dht=n)      # as dht_peers.apply


def counter(health=None, packs=(), with_packs=True, log=None, say=None, limit=LIMIT, **more):
    """-> count(ranked, request, cancel) for own_pipeline.run: waits for the count and gives the Count, or None when it could not be made at all. say(text): the card's line."""
    def count(ranked, request, cancel=None):
        try:
            if say:
                say(LINE)
            made = Count(ranked, request, health=health, packs=packs, with_packs=with_packs, log=log, **more).start()
            made.whole = made.wait(cancel, limit)
            return made
        except Exception as error:      # noqa: BLE001 - never a reason to end the play: the card then shows what the search found, as before
            import own_pipeline
            own_pipeline.line(log, 'p2p count: not made (%s)' % type(error).__name__)
            return None
    return count


def for_play(log=None, say=None, download=False):
    """The counter of a real play, with the memory the play itself uses (versions at rest, torrents seen to be packs). download: a download uses neither, and never takes a season
    pack for one episode (peer_download)."""
    if download:
        return counter(with_packs=False, log=log, say=say)
    health, packs = None, ()
    try:
        import debrid_account
        health = debrid_account.shared_health()
    except Exception:
        pass
    try:
        import p2p_race
        import xbmcvfs
        packs = p2p_race.packs(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap'))
    except Exception:
        pass
    return counter(health=health, packs=packs, log=log, say=say)
