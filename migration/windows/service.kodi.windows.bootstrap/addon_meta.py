"""Posters and facts from TMDb for films and shows in outside add-ons (Sir, 2026-12-23: "we need meta data from tmdb at all times"). Compatible with Python 3.8.

What an add-on gives itself is always shown; TMDb fills only what is missing. Two places (skin: ui/addonbrowse.py and ui/title.py):
  * a folder of films or shows: the rows on the screen get a place each on the Videos window, AB.N<n> the row's own label and AB.L<n> its own year (that is how the row
    finds its place), AB.P<n> the poster, AB.F<n> the wide picture, AB.Y<n> the year;
  * the page about one title: AB.T.Poster, .Fanart, .Plot, .Year, .Rating, .Genre, .Length on Home, taken away as soon as that page closes.
A title counts as found only when the name agrees exactly (capitals and signs apart) and the years are at most one apart; with a TMDb or IMDb number from the add-on that number
decides. No match: the symbol stays, never the wrong film. Asking is done by three threads of its own, so the page never waits; answers are kept on this PC, a "not found" for a week.
Logs no title and no address.
"""
import json
import os
import re
import threading
import time
import unicodedata

import addon_browse
from shared import words

SLOTS = 40                              # rows that can have a place at once: the three rows of six on the screen, and some above and below
BEFORE, AFTER = 12, 24                  # looked at around the chosen row
VIEWS = (55, 58, 56)                    # addonbrowse.py: posters, posters, tiles
FIELDS = ('Label', 'Title', 'Year', 'DBType', 'Art(poster)', 'Art(tvshow.poster)', 'UniqueID(tmdb)', 'IMDBNumber')
FACTS = ('Poster', 'Fanart', 'Plot', 'Year', 'Rating', 'Genre', 'Length')
POLL, WEEK, KEEP = .4, 7 * 86400, 4000
TMDB, IMAGE = 'https://api.themoviedb.org/3', 'https://image.tmdb.org/t/p/'
CACHE = 'addon_titles.json'
YEAR = re.compile(r'[\(\[]((?:19|20)\d\d)[\)\]]')
NOISE = re.compile(r'\[[^\]]*\]|\((?:4K|UHD|HD|SD|CAM|HDR|\d{3,4}p)\)', re.I)
NUMBER = re.compile(r'^\s*\d{1,3}\.\s+')


def norm(text):
    """A name to compare: no accents, capitals or signs. A name in another alphabet keeps its letters."""
    plain = ''.join(c for c in unicodedata.normalize('NFKD', (text or '').replace('&', ' and ')) if not unicodedata.combining(c)).lower()
    return ' '.join(re.sub(r"[^\w]+", ' ', plain.replace("'", '').replace('\u2019', ''), flags=re.U).split())


def hint(kind, title, year='', tmdb='', imdb=''):
    """What to look up, as a tuple of texts, or None when the row does not name a film or show."""
    name = addon_browse.one_line(title)
    inside = YEAR.search(name)
    year = str(year or '')[:4]
    if not re.match(r'(19|20)\d\d$', year):
        year = inside.group(1) if inside else ''
    name = ' '.join(NUMBER.sub('', NOISE.sub(' ', YEAR.sub(' ', name))).split())
    tmdb = tmdb if (tmdb or '').isdigit() else ''
    imdb = imdb if re.match(r'tt\d+$', imdb or '') else ''
    if kind not in ('movie', 'tv') or not (norm(name) or tmdb or imdb):
        return None
    return kind, name, year, tmdb, imdb


def pick(results, kind, name, year):
    """The result that is this title, or None."""
    names, day = (('title', 'original_title'), 'release_date') if kind == 'movie' else (('name', 'original_name'), 'first_air_date')
    for r in results:
        if norm(name) not in [norm(r.get(k)) for k in names]:
            continue
        found = (r.get(day) or '')[:4]
        if year and (not found or abs(int(found) - int(year)) > 1):
            continue
        return r
    return None


def facts(r, kind):
    """TMDb's answer in the page's words, all texts."""
    picture = lambda size, path: IMAGE + size + path if path else ''
    runtime = r.get('runtime') or (r.get('episode_run_time') or [0])[0] or 0
    rating = r.get('vote_average') or 0
    return {'id': str(r.get('id') or ''), 'Poster': picture('w500', r.get('poster_path')), 'Fanart': picture('w1280', r.get('backdrop_path')), 'Plot': (r.get('overview') or '').strip(),
            'Year': (r.get('release_date' if kind == 'movie' else 'first_air_date') or '')[:4], 'Rating': '%.1f' % rating if rating else '',
            'Genre': ' / '.join(g.get('name') or '' for g in (r.get('genres') or [])[:3]), 'Length': str(runtime) if runtime else ''}


def look_up(what, full, get):
    """{} when TMDb does not have it. get(path, query) -> the answer; it raises when there is none (then nothing is remembered). full: also the length and the genres."""
    kind, name, year, tmdb, imdb = what
    found = None
    if tmdb:
        found = get('/%s/%s' % (kind, tmdb), {})
        return facts(found, kind) if found.get('id') else {}
    if imdb:
        found = ((get('/find/' + imdb, {'external_source': 'imdb_id'}) or {}).get('movie_results' if kind == 'movie' else 'tv_results') or [None])[0]
    if not found and name:
        found = pick(get('/search/' + kind, {'query': name}).get('results') or [], kind, name, year)
        if not found and year:                  # a common name: ask for that year only
            found = pick(get('/search/' + kind, {'query': name, 'year' if kind == 'movie' else 'first_air_date_year': year}).get('results') or [], kind, name, year)
    if not found:
        return {}
    if full or language():                      # a search answers in English: the title's own page has the chosen language
        found = get('/%s/%s' % (kind, found['id']), {}) or found
    return facts(found, kind)


class Store:
    """The answers: asked for by the page's loop, fetched by the threads, kept in a file."""

    def __init__(self, path, get, now=time.time):
        self.path, self.get, self.now = path, get, now
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.wanted, self.busy, self.later, self.changed = [], set(), {}, False
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
            self.known = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.known = {}

    @staticmethod
    def name(what, full):
        code = language()
        return '|'.join(what) + ('|full' if full else '') + ('|' + code if code else '')

    def find(self, what, full=False):
        """The facts, {} when TMDb does not have it, or None when it must still be asked."""
        entry = self.known.get(self.name(what, full))
        if not isinstance(entry, dict) or (not entry.get('id') and self.now() - entry.get('at', 0) > WEEK):
            return None
        return entry if entry.get('id') else {}

    def want(self, items):
        """What the page needs now, the most important first. What it no longer shows is not asked any more."""
        with self.lock:
            self.wanted = [i for i in items if self.name(*i) not in self.busy and self.later.get(self.name(*i), 0) <= self.now()]
        if self.wanted:
            self.wake.set()

    def one(self):
        """Fetch one. False when there is nothing to do."""
        with self.lock:
            if not self.wanted:
                self.wake.clear()
                return False
            what, full = self.wanted.pop(0)
            name = self.name(what, full)
            self.busy.add(name)
        try:
            found = look_up(what, full, self.get)
            with self.lock:
                self.known[name] = found if found.get('id') else {'at': int(self.now())}
                self.changed = True
        except Exception:
            self.later[name] = self.now() + 30           # no internet or TMDb busy: again in half a minute
        finally:
            with self.lock:
                self.busy.discard(name)
        return True

    def save(self):
        with self.lock:
            if not self.changed:
                return
            self.changed = False
            if len(self.known) > KEEP:
                self.known = dict(list(self.known.items())[-KEEP:])
            data = json.dumps(self.known)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + '.tmp', 'w', encoding='utf-8') as handle:
                handle.write(data)
            os.replace(self.path + '.tmp', self.path)
        except OSError:
            pass


class Folder:
    """The rows on the screen and their places."""

    def __init__(self):
        self.slots, self.order = {}, []                  # (label, year) -> place; the longest unused first

    def place(self, window, key, found):
        """Put a row's facts in its place; a new row takes the place that was unused the longest."""
        if key in self.slots:
            self.order.remove(key)
            self.order.append(key)
            return
        n = len(self.slots)
        if n >= SLOTS:
            n = self.slots.pop(self.order.pop(0))
            window.clearProperty('AB.P%d' % n)           # first the pictures, so no row shows another row's
            window.clearProperty('AB.F%d' % n)
        self.slots[key] = n
        self.order.append(key)
        for letter, value in (('N', key[0]), ('L', key[1]), ('Y', found.get('Year')), ('F', found.get('Fanart')), ('P', found.get('Poster'))):
            if value:
                window.setProperty('AB.%s%d' % (letter, n), value)
            else:
                window.clearProperty('AB.%s%d' % (letter, n))


class Watcher:
    def __init__(self, xbmc, store):
        self.xbmc, self.store, self.folder = xbmc, store, Folder()
        self.shown, self.settled = None, None            # the title page's facts now on Home; the folder and row that need nothing more

    def labels(self, names):
        answer = json.loads(self.xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'XBMC.GetInfoLabels', 'params': {'labels': names}})))
        return answer.get('result') or {}

    def view(self):
        """The view of an outside add-on's folder that shows pictures, or None."""
        seen = self.xbmc.getCondVisibility
        if not seen('Window.IsActive(videos)') or not addon_browse.outside(self.xbmc.getInfoLabel('Container.PluginName') or ''):
            return None
        return next((v for v in VIEWS if seen('Control.IsVisible(%d)' % v)), None)

    def rows(self, view):
        """[(key, hint)] of the rows on the screen that miss a poster or a year, the chosen row first."""
        seen = self.xbmc.getCondVisibility
        folder = 'movie' if seen('Container.Content(movies)') else 'tv' if seen('Container.Content(tvshows)') else ''
        offsets = sorted(range(-BEFORE, AFTER + 1), key=abs)
        name = lambda n, field: 'Container(%d).ListItemNoWrap(%d).%s' % (view, n, field)
        got = self.labels([name(n, f) for n in offsets for f in FIELDS])
        out = []
        for n in offsets:
            label, title, year, kind, poster, show_poster, tmdb, imdb = [got.get(name(n, f)) or '' for f in FIELDS]
            kind = {'movie': 'movie', 'tvshow': 'tv', '': folder}.get(kind, '')
            if not label or label == '..' or ((poster or show_poster) and year):
                continue
            what = hint(kind, title or label, year, tmdb, imdb)
            if what:
                out.append(((label, year), what))
        return out

    def title(self):
        """(what to look up or None, the kind of entry) of the page about one title."""
        if not self.xbmc.getCondVisibility('Window.IsVisible(movieinformation)'):
            return None, ''
        fields = ('DBID', 'FolderPath', 'Label', 'Title', 'TVShowTitle', 'Year', 'DBType', 'UniqueID(tmdb)', 'IMDBNumber')
        got = self.labels(['ListItem.' + f for f in fields] + ['Container.PluginName'])
        dbid, path, label, title, show, year, kind, tmdb, imdb = [got.get('ListItem.' + f) or '' for f in fields]
        owner = re.match(r'plugin://([^/?]+)', path)
        if (dbid and dbid != '-1') or not addon_browse.outside(owner.group(1) if owner else got.get('Container.PluginName') or ''):
            return None, ''
        if kind in ('season', 'episode'):
            return hint('tv', show), 'part'                # the show's pictures; its number and year on an episode are the episode's
        return hint('tv' if kind == 'tvshow' else 'movie' if kind == 'movie' or year else '', title or label, year, tmdb, imdb), kind

    def step(self, window, home):
        want = []
        about, kind = self.title()
        found = self.store.find(about, True) if about else {}
        if found is None:
            want.append((about, True))
        now = (about, kind) if found else None
        if now != self.shown:
            self.shown = now
            for name in FACTS:
                value = (found or {}).get(name) if kind != 'part' or name in ('Poster', 'Fanart') else ''
                if value:
                    home.setProperty('AB.T.' + name, value)
                else:
                    home.clearProperty('AB.T.' + name)
        view = self.view()
        where = [view] + [self.xbmc.getInfoLabel('Container.' + part) for part in ('FolderPath', 'CurrentItem', 'NumItems')] if view else None
        if where == self.settled:
            self.store.want(want)
            return
        waiting = len(want)
        for key, what in self.rows(view) if view else ():
            facts_now = self.store.find(what)
            if facts_now is None:
                want.append((what, False))
            elif facts_now:
                self.folder.place(window, key, facts_now)
        self.settled = where if len(want) == waiting and not self.xbmc.getCondVisibility('Container.IsUpdating') else None
        self.store.want(want)


def language():
    found = words()
    return found.tmdb_language() if found else ''


def web(key):
    import urllib.parse
    import urllib.request

    def get(path, query):
        address = '%s%s?%s' % (TMDB, path, urllib.parse.urlencode(dict(query, api_key=key())))

        def read(url):
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KodiReimagined'}), timeout=8) as answer:
                return answer.read().decode('utf-8')
        found = words()
        if found is None or path.startswith('/search/'):      # the add-on's own name is matched against English titles
            return json.loads(read(address))
        return found.tmdb(read, address)
    return get


def tmdb_key():
    """TMDb Helper's own key, read once."""
    kept = []

    def key():
        if not kept:
            import source_match
            found = source_match.tmdb_key()
            if not found:
                raise ValueError('no key')
            kept.append(found)
        return kept[0]
    return key


def run(xbmc, xbmcgui, monitor, log, folder, get=None):
    """For the life of Kodi, on its own thread."""
    store = Store(os.path.join(str(folder), CACHE), get or web(tmdb_key()))

    def fetch():
        while not monitor.abortRequested():
            if store.wake.wait(1):
                store.one()
    for n in range(3):
        threading.Thread(target=fetch, name='kodi-windows-tmdb-%d' % n, daemon=True).start()
    watcher, window, home, failed, saved = Watcher(xbmc, store), xbmcgui.Window(10025), xbmcgui.Window(10000), False, 0
    while not monitor.waitForAbort(POLL):
        try:
            watcher.step(window, home)
        except Exception as error:
            if not failed:
                failed = True
                log('Kodi Windows add-on titles: ' + type(error).__name__)
            if monitor.waitForAbort(5):
                break
        saved += 1
        if saved >= 25:
            saved = 0
            store.save()
    store.save()
