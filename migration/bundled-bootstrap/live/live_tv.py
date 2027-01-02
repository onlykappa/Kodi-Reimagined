"""Live TV, part 2: the owner's playlists, their cache, favourites, hidden and dead channels, and the properties the Live page shows (DEC-082).
No Kodi imports: `request(url) -> bytes` and the clock are injected. Files live in the profile (never in Git): live_tv.json (the playlists and the person's
choices) and live_cache/ (the last playlist and guide fetched, so the page opens at once and works when the link is slow)."""
import hashlib
import json
import os
import contextlib
import threading
import time

import live_playlist as lp
from reimagined_words import t

STORE = 'live_tv.json'
CACHE = 'live_cache'
PLAYLIST_FRESH = 6 * 3600        # a playlist is fetched again after 6 hours
GUIDE_FRESH = 30 * 60            # the guide after 30 minutes
DEAD_AFTER = 3                   # a channel that failed this many times in a row is hidden until the playlist is refreshed
USER_AGENT = 'KodiIOS/1.0'
ROWS = 6                         # rows on the Live page
PER_ROW = 12                     # cards in a row
FULL = 300                       # channels in a group's "See all" list
TINTS = ('FF2F6FE0', 'FF8E5BE8', 'FFC4302B', 'FF1F9D55', 'FFE8A317', 'FF2B6F8A', 'FFB0357A', 'FF3A7D44')


def default_request(url, timeout=25):
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': USER_AGENT}), timeout=timeout) as response:
        return response.read()


def _path(profile, *parts):
    return os.path.join(profile, *parts)


def load(profile):
    try:
        with open(_path(profile, STORE), encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(profile, data):
    import file_lock
    os.makedirs(profile, exist_ok=True)
    tmp = _path(profile, '%s.%d-%d.tmp' % (STORE, os.getpid(), threading.get_ident()))
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        file_lock.replace(tmp, _path(profile, STORE))
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    try:
        os.chmod(_path(profile, STORE), 0o600)     # the links can carry a login: owner only
    except OSError:
        pass


@contextlib.contextmanager
def change(profile):
    """`with change(profile) as data:` read, change and save as one step. The page is open while lists still come in, and pages and the service are Pythons of their own, so the lock
    is a file: whoever saved an older copy took a favourite away again. Never one inside another."""
    import file_lock
    os.makedirs(profile, exist_ok=True)
    with file_lock.exclusive(_path(profile, STORE + '.lock')):
        data = load(profile)
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before or not os.path.isfile(_path(profile, STORE)):
            save(profile, data)


def playlists(profile):
    return [p for p in load(profile).get('playlists', []) if p.get('url')]


def sources(profile):
    """The person's own playlists first, then the built-in free providers (live_providers; each can be switched off). Account pages list only `playlists()`."""
    import live_providers
    return playlists(profile) + live_providers.entries(load(profile))


def has_provider(profile):
    return bool(playlists(profile))


def valid_link(url):
    url = str(url or '').strip()
    return url.lower().startswith(('http://', 'https://')) and ' ' not in url and len(url) > 12


def check(url, request=default_request):
    """For the Add a playlist sheet: (True, channel count, sports count) or (False, reason). Nothing is saved."""
    if not valid_link(url):
        return False, 'That does not look like a link. It should start with https://'
    try:
        raw = request(url)
    except Exception as error:
        return False, t('The link did not answer (%s).') % type(error).__name__
    channels = lp.parse_m3u(raw.decode('utf-8', 'replace') if isinstance(raw, (bytes, bytearray)) else str(raw))
    if not channels:
        return False, t('The link answered, but it is not a channel list.')
    return True, len(channels), len(lp.sports(channels))


def add(profile, name, url, guide='', request=default_request):
    """Check, then save. Returns (True, summary) or (False, reason). A playlist added twice (same link) is updated, not repeated."""
    ok, *info = check(url, request)
    if not ok:
        return False, info[0]
    with change(profile) as data:
        items = [p for p in data.get('playlists', []) if p.get('url') != url]
        items.append({'name': (name or '').strip() or t('My IPTV'), 'url': url.strip(), 'guide': (guide or '').strip(), 'channels': info[0], 'sports': info[1]})
        data['playlists'] = items
    return True, info


def remove(profile, url):
    with change(profile) as data:
        data['playlists'] = [p for p in data.get('playlists', []) if p.get('url') != url]


def sports_count(profile):
    """How many sports channels the saved copies of every source hold (no download). The Live channels row under Library > Sports shows only when it is above 0."""
    n = 0
    for pl in sources(profile):
        try:
            n += len(lp.sports(fetch(profile, pl, saved_ok=True)))
        except OSError:
            n += int(pl.get('sports') or 0)
    return n


def sports_available(profile):
    return sports_count(profile) > 0


def key_of(channel):
    return channel.get('id') or hashlib.sha1(channel.get('url', '').encode()).hexdigest()[:12]


def _cached(profile, name, fresh, now):
    path = _path(profile, CACHE, name)
    try:
        if now - os.path.getmtime(path) < fresh:
            with open(path, 'rb') as f:
                return f.read()
    except OSError:
        pass
    return None


def _stale(profile, name):
    try:
        with open(_path(profile, CACHE, name), 'rb') as f:
            return f.read()
    except OSError:
        return None


def _keep(profile, name, raw):
    os.makedirs(_path(profile, CACHE), exist_ok=True)
    with open(_path(profile, CACHE, name), 'wb') as f:
        f.write(raw)


def fetch(profile, playlist, request=default_request, now=None, saved_ok=False):
    """The playlist's channels (from the cache while fresh, else fetched; the old copy is used when the fetch fails). Every channel carries `src`: the provider id, or ''
    for the person's own playlists. Raises OSError when there is neither a fresh nor an old copy."""
    now = time.time() if now is None else now
    src = playlist.get('provider', '')
    if saved_ok:
        def request(url, *a, **k):          # noqa: F811 - the first draw never waits for a download: the saved copy (any age) is used, the stations fall back to their last address
            raise OSError('saved copies only')
    if playlist.get('kind') == 'stations':
        import live_providers
        chans = live_providers.station_channels(profile, request, now)
    else:
        name = hashlib.sha1(playlist['url'].encode()).hexdigest()[:16] + '.m3u'
        raw = _cached(profile, name, PLAYLIST_FRESH, now)
        if raw is None:
            try:
                raw = request(playlist['url'])
                _keep(profile, name, raw)
                with change(profile) as data:
                    data['fails'] = {}                # a fresh playlist gives every channel another chance
            except Exception:
                raw = _stale(profile, name)
                if raw is None:
                    raise OSError('playlist not reachable')
        chans = lp.parse_m3u(raw.decode('utf-8', 'replace'))
        if src:
            import live_providers
            chans = [c for c in chans if live_providers.usable(c)]
    for c in chans:
        c['src'] = src
    return chans


class Reader(object):
    """The channel lists of every source, read side by side; each one can be used as soon as it is there. A list that hangs keeps only itself waiting: the page draws what
    has come and takes the rest later from the same Reader, so no list is asked twice. `saved_ok`: the saved copy of any age will do; a list without one is fetched. `leave`: what silent() of the Reader before said: not asked again."""
    PATIENCE = 1.0      # seconds a page that shows part of the lists waits for more before it draws again
    WORKERS = 16 if os.name == 'nt' else 6

    def __init__(self, profile, request=default_request, now=None, saved_ok=False, leave=(), stopped=None):
        """`stopped()`: the page was left. No further list is asked then; one on its way ends by itself."""
        self.stopped = stopped or (lambda: False)
        self.lists = sources(profile)
        self.got, self.failed, self.told = {}, set(), 0      # list number -> channels
        self.turn = threading.Condition()
        self.began = time.monotonic()
        self.failed.update(n for n, pl in enumerate(self.lists) if (pl.get('url') or pl.get('provider')) in leave)
        jobs = [n for n in range(len(self.lists)) if n not in self.failed]

        def read(playlist):
            if saved_ok:
                try:
                    return fetch(profile, playlist, request, now, saved_ok=True)
                except OSError:
                    if self.stopped():      # nothing saved for this one yet, and nobody waits for it any more
                        raise
            return fetch(profile, playlist, request, now)

        def work():
            while True:
                with self.turn:
                    if not jobs or self.stopped():
                        return
                    number = jobs.pop(0)
                try:
                    channels = read(self.lists[number])
                except Exception:      # noqa: BLE001 - one list that cannot be read never takes the others with it
                    channels = None
                with self.turn:
                    if channels is None:
                        self.failed.add(number)
                    else:
                        self.got[number] = channels
                    self.turn.notify_all()
        started = 0
        for _ in range(min(self.WORKERS, len(jobs))):
            try:
                threading.Thread(target=work, name='kodi-live-list', daemon=True).start()
                started += 1
            except RuntimeError:      # a phone that gives no more threads
                break
        if not started:
            work()

    def silent(self):
        with self.turn:
            return tuple(self.lists[n].get('url') or self.lists[n].get('provider') for n in sorted(self.failed))

    @property
    def pending(self):
        return [pl for n, pl in enumerate(self.lists) if n not in self.got and n not in self.failed]

    def wait(self, some=False, stopped=None):
        """Until every list has ended; with `some`, until there is something new to show (and PATIENCE for others that come with it)."""
        since = time.monotonic()
        with self.turn:
            while self.pending and not self.stopped() and not (stopped and stopped()):
                if some and len(self.got) > self.told and time.monotonic() - since >= self.PATIENCE:
                    break
                self.turn.wait(0.1)
            self.told = len(self.got)
        return self

    def answers(self):
        """[(playlist, channels)] of the lists that answered so far, in the order of the sources: the person's own playlists rank first."""
        with self.turn:
            return [(self.lists[n], self.got[n]) for n in sorted(self.got)]

    def words(self, profile):
        """One line for the log: who answered, who failed, who is off."""
        import live_providers
        name = lambda pl: pl.get('provider') or 'own playlist'
        on = {pl.get('provider') for pl in self.lists}
        off = [p['id'] for p in live_providers.PROVIDERS if p['id'] not in on]
        with self.turn:
            failed = [name(self.lists[n]) for n in sorted(self.failed)]
            return 'lists: %d of %d answered%s%s' % (len(self.got), len(self.lists), ', failed: ' + ','.join(failed) if failed else '', ', off: ' + ','.join(off) if off else '')


def guides_fresh(profile, now=None):
    """True when every playlist and guide of every source is saved and still fresh: a second read with the network would change nothing."""
    now = time.time() if now is None else now
    for pl in sources(profile):
        url = pl.get('guide') or ''
        if url and _cached(profile, hashlib.sha1(url.encode()).hexdigest()[:16] + '.xml', GUIDE_FRESH, now) is None:
            return False
        if pl.get('url') and pl.get('kind') != 'stations' and _cached(profile, hashlib.sha1(pl['url'].encode()).hexdigest()[:16] + '.m3u', PLAYLIST_FRESH, now) is None:
            return False
    return True


def guide_for(profile, playlist, channels, request=default_request, now=None, network=True):
    """{guide id: {'now', 'next'}} for the channels that have a guide id. {} when there is no guide link or it cannot be read."""
    now = time.time() if now is None else now
    url = playlist.get('guide') or ''
    if not url:
        return {}
    name = hashlib.sha1(url.encode()).hexdigest()[:16] + '.xml'
    raw = _cached(profile, name, GUIDE_FRESH, now)
    if raw is None and not network:      # the first draw never waits for the guide: what is saved (even stale) or nothing
        raw = _stale(profile, name)
        if raw is None:
            return {}
    if raw is None:
        try:
            raw = request(url, 60) if request is default_request else request(url)
            _keep(profile, name, raw)
        except Exception:
            raw = _stale(profile, name)
            if raw is None:
                return {}
    ids = sorted({c['id'] for c in channels if c.get('id')})
    try:
        progs = _schedule(profile, name, raw, ids, now)
        return {cid: lp.pick(shows, now) for cid, shows in progs.items() if shows}
    except Exception:
        return {}


SCHEDULE_LIFE = 3600     # seconds a short schedule is reused before the guide file is read again


def _schedule(profile, name, raw, ids, now):
    """The next few shows of every wanted channel. Reading a 4 MB guide takes seconds on a phone and the Live page asked twice per opening, so the answer is kept in a small file next to
    the guide (same guide file, every wanted id already in it, less than SCHEDULE_LIFE old) and only read again when one of those no longer holds."""
    import json
    path = _path(profile, CACHE, name + '.sched.json')
    stamp = len(raw)
    try:
        with open(path, encoding='utf-8') as f:
            saved = json.load(f)
        if saved.get('size') == stamp and 0 <= now - saved.get('built', 0) < SCHEDULE_LIFE and set(ids) <= set(saved.get('ids', [])):
            return saved['progs']
    except (OSError, ValueError):
        pass
    progs = lp.upcoming(raw, ids, now)
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'size': stamp, 'built': now, 'ids': ids, 'progs': progs}, f)
    except OSError:
        pass
    return progs


def mark_failed(profile, channel):
    with change(profile) as data:
        fails = data.setdefault('fails', {})
        k = key_of(channel)
        fails[k] = int(fails.get(k, 0)) + 1


def mark_played(profile, channel):
    with change(profile) as data:
        data.get('fails', {}).pop(key_of(channel), None)


def toggle(profile, bucket, channel):
    """Add or remove a channel in 'fav' or 'hidden'. Returns True when it is in the list afterwards."""
    with change(profile) as data:
        items = data.setdefault(bucket, [])
        k = key_of(channel)
        if k in items:
            items.remove(k)
        else:
            items.append(k)
    return k in items


def initials(name):
    words = [w for w in str(name or '').replace('-', ' ').split() if w[:1].isalnum()]
    return (''.join(w[0] for w in words[:2]) if len(words) > 1 else str(name or '')[:2]).upper() or '?'


def tint(name):
    return TINTS[int(hashlib.sha1(str(name).encode()).hexdigest(), 16) % len(TINTS)]


def clock(epoch, tz_offset=0):
    t = time.gmtime(epoch + tz_offset)
    h = t.tm_hour % 12 or 12
    return '%d:%02d' % (h, t.tm_min)


def progress(show, now):
    """0-9: how far through the show it is, in tenths (the page draws ten bar widths)."""
    if not show or show['stop'] <= show['start']:
        return 0
    return max(0, min(9, int(10 * (now - show['start']) / float(show['stop'] - show['start']))))


def card(channel, show, now, tz_offset=0, fav=False, detail='', info=None):
    """One card's/row's fields. `detail` is the TMDb line ("2019 · ★ 7.2") when there is one, else the guide's title; no guide gives the quality."""
    title = (show or {}).get('title') or ''
    line = detail or title or channel.get('quality') or ''
    return {'label': channel['name'], 'show': line, 'logo': channel.get('logo', '') or __import__('live_stations').logo_for(channel['name']), 'initials': initials(channel['name']), 'tint': tint(channel['name']),
            'url': channel['url'], 'key': key_of(channel), 'bar': str(progress(show, now)) if show and 0 < show['stop'] - show['start'] < 20 * 3600 else '', 'fav': 'true' if fav else '',
            'times': ('%s – %s' % (clock(show['start'], tz_offset), clock(show['stop'], tz_offset))) if show and 0 < show['stop'] - show['start'] < 20 * 3600 else '',   # an all-day loop (12:00 – 12:00) says nothing
            'plot': (info or {}).get('plot', ''), 'poster': (info or {}).get('poster', ''), 'meta': (info or {}).get('meta', ''), 'title': title}


def page(profile, request=default_request, now=None, tz_offset=0, details=None, network=True):
    """What the Live tab shows: {'state': 'ok'|'none'|'error', 'title': playlist name, 'count': n, 'rows': [(title, [card...])], 'chips': [...]}.
    Favourites first, then one row per group (sports left out), the biggest first. `details(show) -> {'line': '2019 · ★ 7.2', 'meta', 'plot', 'poster'} | None` is what TMDb said about the show (live_tmdb)."""
    now = time.time() if now is None else now
    lists = playlists(profile)
    if not lists:
        return {'state': 'none', 'rows': [], 'chips': []}
    data = load(profile)
    fav, hidden, fails = set(data.get('fav', [])), set(data.get('hidden', [])), data.get('fails', {})
    channels, guide, name, errors = [], {}, lists[0].get('name') or t('My IPTV'), 0
    for pl in lists:
        try:
            got = fetch(profile, pl, request, now)
        except OSError:
            errors += 1
            continue
        channels += got
        guide.update(guide_for(profile, pl, got, request, now, network))
    if not channels:
        return {'state': 'error', 'title': name, 'rows': [], 'chips': [], 'name': name}
    live = [c for c in channels if key_of(c) not in hidden and int(fails.get(key_of(c), 0)) < DEAD_AFTER]

    def make(c):
        show = (guide.get(c.get('id')) or {}).get('now')
        info = details(show) if details and show else None
        return card(c, show, now, tz_offset, key_of(c) in fav, (info or {}).get('line', ''), info)
    rows = []
    hints = []
    favs = [make(c) for c in live if key_of(c) in fav]
    if favs:
        rows.append((t('Favourites'), favs[:PER_ROW], len(favs), favs[:FULL]))
    for group, members in lp.groups(live):
        # channels with a guide entry first: they show what is on now
        members = sorted(members, key=lambda c: 0 if (guide.get(c.get('id')) or {}).get('now') else 1)
        for c in members[:PER_ROW]:
            hints.append(lp.match_hint((guide.get(c.get('id')) or {}).get('now')))
        full = [make(c) for c in members[:FULL]]
        rows.append((group, full[:PER_ROW], len(members), full))
    return {'state': 'ok', 'name': name, 'count': len(live), 'rows': rows[:ROWS], 'hints': [h for h in hints if h], 'chips': [t('For you')] + [r[0] for r in rows[:ROWS]][:4]}


def tmdb_details(profile):
    """details(show) for page(): reads only the cache (fast); live_tmdb.fill puts answers there from a thread."""
    import live_tmdb
    cache = live_tmdb.load(profile)

    def details(show):
        hint = lp.match_hint(show)
        known, result = live_tmdb.cached(cache, hint) if hint else (False, None)
        if not result:
            return None
        return {'line': live_tmdb.line(result, hint), 'meta': live_tmdb.meta(result, hint), 'plot': result.get('plot', ''), 'poster': result.get('poster', '')}
    return details


def hints_of(page_data):
    """The guide hints of the cards a page shows, for live_tmdb.fill (cards carry the show's title; the hint needs the guide entry, so page() keeps it)."""
    return page_data.get('hints', [])


def sports_page(profile, request=default_request, now=None, tz_offset=0, network=True, reader=None):
    """Library > Sports > Live channels: the sports channels of every playlist as one list. `reader`: what it has read so far; without one, every list is waited for."""
    now = time.time() if now is None else now
    out, guide, name = [], {}, t('My IPTV')
    data = load(profile)
    fav, hidden, fails = set(data.get('fav', [])), set(data.get('hidden', [])), data.get('fails', {})
    if playlists(profile):
        name = playlists(profile)[0].get('name') or name
    for pl, got in (reader or Reader(profile, request, now).wait()).answers():
        guide.update(guide_for(profile, pl, got, request, now, network))
        out += lp.sports(got)
    out = [c for c in out if key_of(c) not in hidden and int(fails.get(key_of(c), 0)) < DEAD_AFTER]
    cards = [card(c, (guide.get(c.get('id')) or {}).get('now'), now, tz_offset, key_of(c) in fav) for c in out]
    cards.sort(key=lambda c: (0 if c['bar'] != '' else 1))
    cards = cards[:FULL]
    return {'state': 'ok' if cards else 'none', 'name': name, 'count': len(cards), 'cards': cards}
