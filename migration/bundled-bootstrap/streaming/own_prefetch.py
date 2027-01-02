"""Sources looked for while a title's page is open (owner, 2026-12-06: "start the search once I enter the page, end it when I leave").

Breaking Bad, build 1074 log: after Play the app spent 3.2 s finding sites, checking the debrid cache and ranking, plus about 1.7 s in TMDb Helper's player step.
While a movie or episode page is on screen and one item has been focused for a moment, the service does the find and the cache check ahead of the tap and saves the
checked list in one small file in the profile. own_play reads it (or waits for it when it is still running) and goes straight to ranking and resolving. The work stops
when the page closes, the focus moves, a video starts or Kodi quits, so a search never runs in the background of anything else. A saved list is good for FRESH seconds.

Pure apart from the profile file: the search, the debrid pool and the clock are injected. Never stores links, tokens or magnets: only what the search returned."""
from file_lock import replace as atomic_replace
import json
import os
import threading
import time
from urllib.parse import parse_qsl, urlparse

FILE = 'own-prefetch.json'
KEEP = 48 * 3600     # a saved source list is used for this long (Umbrella's was two days); a failed link falls to the next source anyway
RECHECK = 600        # older than this, the page-entry search runs again to refresh it, and a play that takes it treats every row's cache answer as unchecked
PARTIAL = 30         # an incomplete answer is only for a play already waiting for this search
COPY_FRESH = 600     # a Drive/phone copy answer is trusted this long (a copy can be deleted)
MAX_TITLES = 60
UNLOCK_WAIT = 2.5      # the longest a play waits for the unlock the page already started
LINK_FRESH = 2 * 3600    # an unlocked link of a cached source is handed to the player for this long after it was unlocked
NOTHING = 120        # "no source at all" is an answer for the one play that comes this soon after it; the next one looks again
RUNNING = 40         # a search marked running for longer than this died with its process; ignore the mark
DWELL = 1.0          # one item focused this long before anything starts: scrolling a list does not search every row
HELPER = 'plugin.video.themoviedb.helper'


def hint_values(read, now=time.time, fresh=30):
    """The title the choice sheet is about to play (ios_watch_dialog sets Window(10000).Property(KodiIOS.TitleHint) as it opens): a touch list has no focused row for
    focused_values() to read. `read()` -> the property's text. None when absent, old or unreadable."""
    try:
        data = json.loads(read() or 'null')
        if isinstance(data, dict) and 0 <= now() - float(data.get('time') or 0) < fresh and data.get('tmdb'):
            return dict(data, _hint=True)
    except (TypeError, ValueError):
        pass
    return None


def key_of(values):
    """'episode:1396:1:3' / 'movie:603' from the play URL's values, or '' when the title is not identified."""
    tmdb = str(values.get('tmdb') or '')
    kind = values.get('type') or 'movie'
    if not tmdb or kind not in ('movie', 'episode'):
        return ''
    return ':'.join((kind, tmdb, str(values.get('season') or '') if kind == 'episode' else '', str(values.get('episode') or '') if kind == 'episode' else ''))


def this_build():
    """The number of the build that runs, '' for a copy without one (a rig, a test)."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'build.json'), encoding='utf-8') as handle:
            return str(json.load(handle).get('build') or '')
    except (OSError, ValueError, AttributeError):
        return ''


class Store(object):
    """One entry per title, {'state': 'running'|'done', 'time', 'found': [...], 'copy', 'copy_time'}, newest MAX_TITLES kept, each for KEEP seconds
    (Umbrella kept its source list for two days; the owner asked for the same). `build` is the build that searched: another build's list was made by other rules and is not used. The file holds {'entries': {key: entry}}; the old one-entry file is still read."""
    def __init__(self, profile, clock=time.time, build=None):
        self.profile, self.clock, self.build = profile, clock, this_build() if build is None else build

    def path(self):
        return os.path.join(str(self.profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE) if self.profile else ''

    def _all(self):
        try:
            with open(self.path(), encoding='utf-8') as handle:
                data = json.load(handle)
        except (OSError, ValueError, TypeError):
            return {}
        if not isinstance(data, dict):
            return {}
        if isinstance(data.get('entries'), dict):
            entries = {k: v for k, v in data['entries'].items() if isinstance(v, dict)}
        else:
            entries = {data['key']: data} if data.get('key') else {}
        for key, entry in list(entries.items()):
            if not entry.get('incomplete'):
                continue
            try:
                if -60 < self.clock() - float(entry.get('time') or 0) < PARTIAL:
                    continue
            except (TypeError, ValueError):
                pass
            # Discard the short list on reading and on the next write. A separate copy answer keeps its own lifetime.
            for field in ('state', 'time', 'found', 'with_imdb', 'incomplete'):
                entry.pop(field, None)
            if not entry:
                del entries[key]
        return entries

    def entry(self, key):
        return self._all().get(key) or {}

    def _write(self, entries):
        target = self.path()
        if not target:
            return False
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump({'entries': entries}, handle, default=str)
            atomic_replace(target + '.tmp', target)
            return True
        except (OSError, TypeError, ValueError):
            return False

    _lock = threading.Lock()

    def merge(self, key, **fields):
        """Set fields on the entry for `key` (a field given as None is removed). Old titles fall away past KEEP seconds or MAX_TITLES. Only the service writes, from two threads."""
        with self._lock:
            entries = self._all()
            entry = entries.get(key) or {}
            if 'found' in fields:
                fields.setdefault('incomplete', None)     # replacing or dropping a list also replaces its completeness
                fields.setdefault('build', self.build if fields['found'] else None)
            for name, value in fields.items():
                if value is None:
                    entry.pop(name, None)
                else:
                    entry[name] = value
            if entry:
                entries[key] = entry
            else:
                entries.pop(key, None)
            now = self.clock()

            def stamp(item):
                try:
                    return max(float(item.get('time') or 0), float(item.get('copy_time') or 0))
                except (TypeError, ValueError):
                    return 0.0
            live = [(k, v) for k, v in entries.items() if k == key or now - stamp(v) < KEEP]
            live.sort(key=lambda kv: -stamp(kv[1]))
            return self._write(dict(live[:MAX_TITLES]))

    def begin(self, key):
        """A search starts. A complete list stays usable, with its own time, until a better one replaces it."""
        if self.fresh(key):
            self.merge(key, refresh=self.clock())
        else:
            self.merge(key, state='running', time=self.clock(), found=None)

    def save(self, key, rows, incomplete=False, took=None):
        """The list of a finished search. One that is incomplete never replaces a complete one. took: the seconds it took, for the log line of the play that uses it."""
        if incomplete and self.fresh(key):
            return self.merge(key, refresh=None)
        return self.merge(key, state='done', time=self.clock(), found=rows, with_imdb=True, incomplete=incomplete or None, refresh=None, took=None if took is None else round(took, 1))

    def drop(self, key):
        """Forget a search that was stopped or found nothing (a saved Drive/phone copy answer stays, and so does the complete list it was to refresh)."""
        if self.fresh(key):
            self.merge(key, refresh=None)
        else:
            self.merge(key, state=None, found=None, time=None, refresh=None)

    def nothing(self, key):
        """The sites were asked and none has a source: the press that comes now does not search a second time (laptop, 2026-12-30: 11.6 s ahead, then 10.9 s again)."""
        if self.fresh(key):
            self.merge(key, refresh=None)
        else:
            self.merge(key, state='nothing', found=None, time=self.clock(), refresh=None, build=self.build)

    def has_nothing(self, key):
        """That answer is there, new enough and of this build."""
        entry = self.entry(key)
        if entry.get('state') != 'nothing':
            return False
        try:
            age = self.clock() - float(entry.get('time') or 0)
        except (TypeError, ValueError):
            age = NOTHING
        return entry.get('build') == self.build and -60 < age < NOTHING

    def take_nothing(self, key):
        """True once: has_nothing, and it is gone afterwards."""
        there = self.has_nothing(key)
        if self.entry(key).get('state') == 'nothing':
            self.merge(key, state=None, found=None, time=None)
        return there

    def copy(self, key):
        """The saved completed-copy answer for this title: {} for 'no copy', {'path', 'source'} for one, None when nothing fresh is saved."""
        entry = self.entry(key)
        try:
            age = self.clock() - float(entry.get('copy_time') or 0)
        except (TypeError, ValueError):
            return None
        return entry.get('copy') if isinstance(entry.get('copy'), dict) and -60 < age < COPY_FRESH else None

    def fresh(self, key, within=None, allow_incomplete=False):
        """The saved checked list for `key` (not older than `within` seconds, default KEEP), or None. Only a list made with the title's IMDb number counts (`with_imdb`): without
        it several P2P sites are not asked at all, and the short list would be reused for two days (Sir's round 10, 2026-12-26)."""
        entry = self.entry(key)
        if entry.get('incomplete') and not allow_incomplete:
            return None
        if entry.get('build') != self.build:      # no number: made before the number was kept
            return None
        try:
            age = self.clock() - float(entry.get('time') or 0)
        except (TypeError, ValueError):
            return None
        if entry.get('state') == 'done' and entry.get('found') and entry.get('with_imdb') and -60 < age < (KEEP if within is None else within):
            return entry
        return None

    def running(self, key):
        entry = self.entry(key)
        try:
            age = self.clock() - float((entry.get('time') if entry.get('state') == 'running' else entry.get('refresh')) or 0)
        except (TypeError, ValueError):
            return False
        return -60 < age < RUNNING


def unlock_best(store, key, request, rows, token, resolve_fn, keep, cancel, log=None, episode=False, fit=None):
    """While the page is open: the best source that the service already holds (cached) is unlocked now, its link saved for the play, and `keep(link)` (the service's
    opening cache, Wi-Fi only) reads the start of the file. Nothing is unlocked for a source the service would have to fetch first: that would fill the account's
    30 active slots by merely looking at a page. -> the link or ''."""
    import own_pipeline
    ranked = own_pipeline.rank([dict(r) for r in rows], episode=episode, fit=fit, titles=own_pipeline.titles_of(request))
    best = ranked[0] if ranked else None
    if best is None or best.get('cache') != own_pipeline.CACHED:
        own_pipeline.line(log, 'prefetch: link not unlocked (%s)' % ('no sources' if best is None else 'the best source is not cached'))
        return ''
    name = str(own_pipeline._key(best))
    entry = store.entry(key)
    known = (entry.get('links') or {}).get(name) if isinstance(entry.get('links'), dict) else None
    if known and store.clock() - float(known.get('time') or 0) < LINK_FRESH:
        return known.get('url') or ''
    started = time.monotonic()
    store.merge(key, unlocking=store.clock())     # a play that starts now waits for this link (take) instead of unlocking the same file a second time
    try:
        url = resolve_fn(best, request, token, cancel=cancel, timeout=15)
    except Exception as error:
        store.merge(key, unlocking=None)
        own_pipeline.line(log, 'prefetch: link not unlocked (%s)' % type(error).__name__)
        return ''
    if not url or cancel():
        store.merge(key, unlocking=None)
        return ''
    links = {name: {'url': url, 'time': store.clock()}}      # one link per title: the newest
    store.merge(key, links=links, unlocking=None)
    own_pipeline.line(log, 'prefetch: link unlocked in %.1f s for the best cached source' % (time.monotonic() - started))
    try:
        kept = keep(url) if keep else None
        if kept is not None:
            own_pipeline.line(log, 'prefetch: opening of the file kept (%s blocks)' % kept)
    except Exception as error:
        own_pipeline.line(log, 'prefetch: opening not kept (%s)' % type(error).__name__)
    return url


def tmdb_title(values, key, fetch):
    """The show's or movie's title from TMDb for a page that does not carry it (Breaking Bad, build 1075 log 193eb631: the episode page's list items gave no show title, so no
    search was ever made and every Play searched from scratch). `fetch(url)` -> bytes. '' when it cannot be found."""
    import json
    tmdb = str(values.get('tmdb') or '')
    if not tmdb or not key:
        return ''
    kind = 'movie' if values.get('type') == 'movie' else 'tv'
    try:
        data = json.loads(fetch('https://api.themoviedb.org/3/%s/%s?api_key=%s' % (kind, tmdb, key)))
        return str(data.get('title' if kind == 'movie' else 'name') or '')
    except Exception:
        return ''


def prefetch(values, store, request_for, search, pool, cancel, log=None, refused=None, lookup=None, after=None):
    """Find and check the sources for one title now and save them. True when a list was saved. `request_for(values)` is own_pipeline.request_from_params
    with the phone's TMDb helpers; `search(request, cancel=, timeout=)` and `pool` are the ones a play uses."""
    import own_pipeline
    key = key_of(values)
    if not key or cancel() or store.fresh(key, RECHECK) or store.running(key):
        return False
    if values.get('_hint') and store.has_nothing(key):      # Play closes the page for a moment and its sheet asks again: that play would wait for a second look (8.9 s, 2026-12-31)
        return False
    store.begin(key)
    began = time.monotonic()
    try:
        if not values.get('title') and lookup is not None:
            values = dict(values, title=lookup(values) or '')
        request = request_for(values)
        if request is None:
            own_pipeline.line(log, 'prefetch: %s not searched (the title could not be identified%s)' % (key, '' if values.get('title') else ': no title'))
            store.drop(key)
            return False
        if not request.get('imdb'):
            own_pipeline.line(log, 'prefetch: %s not searched ahead (no IMDb number yet, so the list would not be saved)' % key)
            store.drop(key)
            return False
        outcome = []

        def asked(*args, **more):
            answer = search(*args, **more)
            outcome[:] = [answer[0]]
            return answer
        found, report = own_pipeline.find(request, asked, cancel=cancel, log=log)
        import source_contract
        if not cancel() and not found and outcome == [source_contract.EMPTY]:      # an answer, and not sites that failed or no network
            store.nothing(key)
            return False
        if cancel() or not found:
            store.drop(key)
            return False
        import pack_rule
        import independent_sites
        incomplete = independent_sites.incomplete(report, found, request)
        request = dict(request, streaming=True)      # integrated_stream: a play, not a download
        ask = lambda rows: own_pipeline.check(rows, pool, log=log, refused=refused if refused is not None else own_pipeline.Refusals()) if pool else rows
        say = lambda text: own_pipeline.line(log, 'prefetch: ' + text)
        checked = ask(pack_rule.streamable(found, request, say))
        if not any(i.get('cache') == own_pipeline.CACHED for i in checked):
            checked = checked + pack_rule.stored_packs(found, request, pool, ask, say)
        if not checked:
            store.drop(key)
            return False
        if cancel():
            store.drop(key)
            return False
        ok = store.save(key, checked, incomplete, took=time.monotonic() - began)
        own_pipeline.line(log, 'prefetch: %d sources %s%s' % (len(checked), 'saved' if ok else 'not saved', ' (incomplete)' if incomplete else ''))
        if ok and after is not None and not cancel():
            after(request, checked, key)
        if ok and not cancel() and any(i.get('cache') != own_pipeline.CACHED and i.get('torrent_hash') for i in checked):
            # Sources that are not stored in a debrid service: a play will ask the trackers who is sharing what, and the quality card shows the seeders of those boxes (owner log 0aebe8f1:
            # one stored row meant no check, so the other boxes had no count). Ask now, while the person is still on the "how would you like to get it?" card; the answers are
            # remembered (swarm_scan) and the check before the quality sheet then takes no time.
            try:
                import swarm_scan
                asked = [i for i in checked if i.get('torrent_hash') and i.get('cache') != own_pipeline.CACHED]
                swarm_scan.scan(asked)
                own_pipeline.line(log, 'prefetch: peers checked for %d sources' % len(asked))
            except Exception as error:
                own_pipeline.line(log, 'prefetch: peer check stopped (%s)' % type(error).__name__)
        return ok
    except Exception as error:
        own_pipeline.line(log, 'prefetch: stopped (%s)' % type(error).__name__)
        store.drop(key)
        return False


def warm_copy(values, store, find_copy, cancel, log=None):
    """The completed-copy answer (a finished download on the phone, or a copy on Drive: the saved listing only) for the title, kept beside its sources so the player step
    does not look again (0.7 s in the Breaking Bad log). `find_copy(kind, title, year, season, episode)` -> {'path','source'} or None."""
    import own_pipeline
    key = key_of(values)
    if not key or store.copy(key) is not None:
        return False
    try:
        answer = find_copy(values.get('type') or 'movie', values.get('title') or '', values.get('year') or '', values.get('season') or '', values.get('episode') or '')
    except Exception as error:
        own_pipeline.line(log, 'prefetch: copy check stopped (%s)' % type(error).__name__)
        return False
    if cancel():
        return False
    return store.merge(key, copy=dict(answer) if answer else {}, copy_time=store.clock())


def _holds_up(entry, store, request):
    """Whether a play may start from this saved list. One older than RECHECK only when it still has a single source that was stored when it was saved: a phone's play from an old list
    of packs and unstored rows waited 30 s for a fetch while the new search, done a moment later, had 12 stored ones (iPhone log 59ac4a3a, 2026-12-29)."""
    import own_pipeline
    import pack_rule
    if store.clock() - float(entry['time']) <= RECHECK:
        return True
    rows = [r for r in entry['found'] if not r.get('file')]
    if not pack_rule.phone() and all((r.get('cache') or own_pipeline.UNKNOWN) == own_pipeline.UNKNOWN for r in rows):
        return True      # Windows, peers only: no service was asked, so "stored" says nothing
    return any(r.get('cache') == own_pipeline.CACHED for r in (pack_rule.streamable(rows, request) if request else rows))


def take(values, store, cancel=lambda: False, sleep=time.sleep, log=None, limit=15.0, clock=time.monotonic, request=None):
    """The list saved for this play, or None; [] when the search just made found no source at all (once: Store.take_nothing). A search still running for it is waited for (up to `limit` s): that is never slower than starting again."""
    import own_pipeline
    key = key_of(values)
    if not key:
        return None
    waited = 0.0
    entry = store.fresh(key)          # an older complete list is used at once, also while a refresh is on its way, when it still holds up
    if entry is not None and not _holds_up(entry, store, request):
        own_pipeline.line(log, 'find: the saved search is old and has no stored single source: not used')
        entry = None
    if entry is None and store.running(key):
        began = clock()
        while clock() - began < limit and not cancel():
            sleep(0.1)
            if cancel():
                return None
            running = store.running(key)      # asked first: a search that ends between the two looks is still read
            entry = store.fresh(key, allow_incomplete=True)     # this play was already waiting; a later tap needs a complete search
            if entry is not None and not _holds_up(entry, store, request):
                entry = None
            if entry is not None or not running:
                break
        waited = clock() - began
    if entry is None and not cancel() and store.take_nothing(key):
        own_pipeline.line(log, 'find: the search made on the page found no source, not searched again')
        return []
    if entry is None or cancel():
        return None
    age = max(0, int(store.clock() - float(entry['time'])))
    rows = entry['found']
    links = entry.get('links') if isinstance(entry.get('links'), dict) else {}
    if links:            # a source unlocked while the page was open: its link is used, so the play does not ask the service again
        rows = [dict(row, prelink=links[str(own_pipeline._key(row))]['url']) if str(own_pipeline._key(row)) in links
                and store.clock() - float(links[str(own_pipeline._key(row))].get('time') or 0) < LINK_FRESH else row for row in rows]
    if age > RECHECK:        # a cache answer from long ago is not trusted: every row is `unchecked` (resolved and tried), none is skipped as uncached
        rows = [dict(row, cache=own_pipeline.UNCHECKED, cache_service='') for row in rows]
    saved = float(entry.get('took') or 0) - waited
    own_pipeline.line(log, 'find: used the saved search (%d sources, %d s old%s%s)' % (len(rows), age, ', incomplete' if entry.get('incomplete') else '', ', %.1f s saved' % saved if saved > 0 else ''))
    return rows


def wait_link(values, store, item, cancel=lambda: False, sleep=time.sleep, clock=time.monotonic, limit=UNLOCK_WAIT):
    """The link the title's page already unlocked for this source, or '' (then the play unlocks it itself). When that unlock is still running, up to `limit` s are waited for it: it is
    already under way, and asking the service for the same file twice costs a second (build 1087 logs 73ca10a2 and 6eb3f37a: the play resolved 1.0 s after the page's own unlock finished).
    Asked at the resolve step, after the quality sheet, so the sheet itself is never held back."""
    import own_pipeline
    key = key_of(values)
    if not key:
        return ''
    name = str(own_pipeline._key(item))
    began = clock()
    while True:
        entry = store.entry(key)
        links = entry.get('links') if isinstance(entry.get('links'), dict) else {}
        known = links.get(name)
        if known and 0 <= store.clock() - float(known.get('time') or 0) < LINK_FRESH:
            return known.get('url') or ''
        try:
            running = 0 <= store.clock() - float(entry.get('unlocking') or 0) < limit + 12
        except (TypeError, ValueError):
            running = False
        if not running or clock() - began >= limit or cancel():
            return ''
        sleep(0.1)


def saved_copy(store, tmdb_type, tmdb, season='', episode=''):
    """For the player step: the saved completed-copy answer for the title TMDb Helper is playing ({} = none, a dict with 'path' = a copy, None = not known)."""
    kind = 'movie' if tmdb_type == 'movie' else 'episode'
    return store.copy(key_of({'type': kind, 'tmdb': tmdb, 'season': season, 'episode': episode}))


def focused_values(info):
    """The play URL's values of the focused list item on a TMDb Helper movie or episode list, or None. `info(label)` is xbmc.getInfoLabel.
    The year is left blank for an episode (its own year is not the show's; TMDb fills it in)."""
    path = info('ListItem.FileNameAndPath') or info('ListItem.Path')
    try:
        parsed = urlparse(path)
    except ValueError:
        return None
    if parsed.scheme != 'plugin' or parsed.netloc != HELPER:
        return None
    query = dict(parse_qsl(parsed.query))
    if query.get('info') != 'play' or not query.get('tmdb_id'):
        return None
    imdb = info('ListItem.IMDBNumber')
    imdb = imdb if str(imdb).startswith('tt') else ''
    if query.get('tmdb_type') == 'movie':
        return {'type': 'movie', 'tmdb': query['tmdb_id'], 'title': info('ListItem.Title'), 'year': info('ListItem.Year'), 'imdb': imdb}
    if query.get('tmdb_type') == 'tv' and query.get('season') and query.get('episode'):
        # a blank show title is filled in from TMDb by prefetch(lookup=): the page's own labels differ between list views
        title = info('ListItem.TVShowTitle') or info('ListItem.Property(tvshow.title)') or ''
        return {'type': 'episode', 'tmdb': query['tmdb_id'], 'title': title, 'year': info('ListItem.Property(tvshow.year)'), 'imdb': imdb,
                'season': query['season'], 'episode': query['episode']}
    return None


class Watcher(object):
    """tick() every half second. `read()` -> values of the focused title or None (not on a title page); `start(values)` begins a prefetch and returns a
    threading.Event that stops it. One search at a time; the focus moving, the page closing or a video starting stops it; a title is searched once per visit."""
    def __init__(self, read, start, clock=time.monotonic, dwell=DWELL):
        self.read, self.start, self.clock, self.dwell = read, start, clock, dwell
        self.item, self.since, self.stop_event, self.started = '', 0.0, None, set()

    def stop(self):
        if self.stop_event is not None:
            self.stop_event.set()
            self.stop_event = None

    def tick(self):
        try:
            values = self.read()
        except Exception:
            values = None
        key = key_of(values) if values else ''
        if not key:
            self.stop()
            self.item = ''
            self.started.clear()          # the page was left: the next visit searches again
            return
        if key != self.item:
            self.stop()
            self.item, self.since = key, self.clock()
            return
        if key not in self.started and self.clock() - self.since >= (0 if values.get('_hint') else self.dwell):
            self.started.add(key)
            self.stop_event = self.start(values)


def run(monitor_wait, visible, info, make_job, playing, every=0.5, hint=None):
    """The service thread: while a title page is open and nothing plays, keep a Watcher ticking. `make_job(values, stop_event)` runs one prefetch (blocking)."""
    def read():
        if playing():
            return None
        values = focused_values(info) if visible() else None
        return values or (hint() if hint else None)

    def start(values):
        event = threading.Event()
        threading.Thread(target=make_job, args=(values, event), daemon=True).start()
        return event

    watcher = Watcher(read, start)
    while not monitor_wait(every):
        watcher.tick()
    watcher.stop()
