"""Checks what a torrent really contains once Elementum knows its name, and stops the wrong film.

Owner (build 156): Fall (2022) in 4K, "the best one", started Fall.2.Deadpoint.2026. The source list was filtered
(source_match), but some sites (YTS look-alikes) label a result from their own catalogue ("Fall 2022 2160p"); the
torrent's real name only arrives with its metadata, after it was chosen. This watches Elementum's torrent list and
checks a torrent against the title it was chosen for, once its real name is known. A clear mismatch (another title,
year, season or episode) is removed with its files and explained in Notifications; anything uncertain is left alone.

Which search a torrent belongs to must be known, never guessed from the clock (review H18, 2026-12-30: film A was
chosen, film B searched before the next look, and A was judged as B). It is known in two ways only: the version was
handed to Elementum with its hash and a label that fits one of the last searches (chosen()), or its label in
Elementum's list fits one. A torrent with neither is never touched.
"""
import json
import re
import time

import source_match
from reimagined_words import t

# Clear mismatches only. For shows, only another show: when several episodes are chosen, each one's search follows
# the last, so a season or episode mismatch may just be the previous episode's torrent.
DECISIVE = {'movie': ('wrong title', 'wrong year', 'an episode, not the film'),
            'show': ('wrong title', 'wrong show year', "another country's show")}
WATCH_FOR = 300        # seconds after it appears: a torrent's name changes from the site's label to its real name
FRESH = 1800           # a search older than this is not what a new torrent was for
CHOSEN = source_match.PROPERTY + '.Chosen'      # Home window: the last versions handed to Elementum, each with its search
KEEP = 12
YEAR = re.compile(r'(?<!\d)(?:19|20)\d\d(?!\d)')
HASH = re.compile(r'^(?:[0-9a-f]{40}|[a-z2-7]{32}|magnet:.*)$', re.I)


def _list(window, name):
    try:
        found = json.loads(window.getProperty(name) or '[]')
        return [x for x in found if isinstance(x, dict) and x.get('exp')] if isinstance(found, list) else []
    except Exception:
        return []


def searches(window):
    """The last source searches, newest first (Burst publishes them: source_match.publish)."""
    return sorted(_list(window, source_match.RECENT), key=lambda s: -float(s.get('time') or 0))


def belongs(label, found, now):
    """The search a label fits, or None: no label, no such search, or one whose hidden sources the owner chose to see."""
    label = (label or '').strip()
    if not label or HASH.match(label):
        return None
    for search in found:
        published = float(search.get('time') or 0)
        if published <= now + 5 and now - published < FRESH and source_match.check(label, search['exp'])[0]:
            return None if search.get('revealed') else {'exp': search['exp'], 'year': bool(YEAR.search(label))}
    return None


def chosen(window, info_hash, label, now=None):
    """A version is handed to Elementum: its hash, and the search its label fits, are noted. Never raises."""
    try:
        now = now or time.time()
        found = belongs(label, searches(window), now)
        before = _list(window, CHOSEN)
        rest = [x for x in before if x.get('hash') != info_hash]
        if found:
            rest.append(dict(found, hash=info_hash, time=now))
        if rest != before:
            window.setProperty(CHOSEN, json.dumps(rest[-KEEP:]))
    except Exception:
        pass


def picks(window, now=None):
    """hash -> its search, for the versions handed over lately."""
    now = now or time.time()
    return dict((x.get('hash'), x) for x in _list(window, CHOSEN) if now - float(x.get('time') or 0) < FRESH)


class Guard(object):
    def __init__(self, stop, notify, clock=time.time):
        self.stop, self.notify, self.clock = stop, notify, clock
        self.baseline = None          # torrents already there when Kodi started: never ours to judge
        self.first = {}
        self.search = {}              # the search a torrent was chosen from, when that is known
        self.done = set()

    def tick(self, torrents, found, picked=None):
        """torrents: Elementum's list ([{'id','name',...}]); found: searches(); picked: picks(). Returns the ids stopped."""
        now = self.clock()
        ids = set(str(x.get('id', '')) for x in torrents)
        if self.baseline is None:
            self.baseline = ids
            return []
        stopped = []
        for torrent in torrents:
            tid = str(torrent.get('id', ''))
            if not tid or tid in self.baseline or tid in self.done:
                continue
            if tid not in self.first:
                self.first[tid] = now
                mine = (picked or {}).get(tid.lower()) or belongs(torrent.get('name'), found or (), now)
                if mine:
                    self.search[tid] = mine
            first = self.first[tid]
            if now - first > WATCH_FOR:
                self.done.add(tid)
                continue
            if tid not in self.search:
                continue                # not known what it was chosen for: left alone
            exp = self.search[tid]['exp']
            name = (torrent.get('name') or '').strip()
            if not name or HASH.match(name):
                continue                # metadata not there yet
            ok, reason = source_match.check(name, exp)
            if ok or reason not in DECISIVE['movie' if exp.get('kind', 'movie') == 'movie' else 'show']:
                continue
            if 'year' in reason and not self.search[tid].get('year'):
                continue                # its label named no year either: it may be the one the person wanted
            self.done.add(tid)
            try:
                self.stop(tid)
            except Exception:
                pass
            wanted = exp.get('titles', [''])[0] + (' (%s)' % exp['year'] if exp.get('year') else '')
            self.notify(t('Wrong video stopped'), t('%s is not %s (%s). The download was stopped and removed; '
                        'choose another version.') % (name, wanted, reason))
            stopped.append(tid)
        for tid in list(self.first):
            if tid not in ids:
                self.first.pop(tid, None)
                self.search.pop(tid, None)
        return stopped


IDLE_INTERVAL = 6.0   # Roadmap 1E.7: with no torrent at all there is nothing to guard


def run(window, torrents, stop, notify, wait, interval=2.0, idle_interval=IDLE_INTERVAL):
    """Service loop: every `interval` s while a torrent exists, every `idle_interval` s while none does."""
    guard = Guard(stop, notify)
    idle = False
    while not wait(idle_interval if idle else interval):
        try:
            found = torrents() or []
            idle = not found
            if found:
                guard.tick(found, searches(window), picks(window))
            else:
                guard.tick(found, ())
        except Exception:
            pass
