"""Started on one device, shown on the others, as a whole: two made-up devices and one made-up Simkl.

Each device has its own profile folder on disk, its own clock and its own copy of the simkl_* modules, and runs the real worker (simkl_worker.run), the real Continue Watching file
(ios_continue) and the real progress tracker (portrait). Only the edges are made up: Kodi, the network (urllib's urlopen) and the servers behind it. The made-up Simkl keeps the
rules Simkl's own pages give (api.simkl.org, read 2026-12-30: scrobble, playback, all-items, sync guide): it stamps a place with its own clock, keeps one place a title, drops it when
a start or a finish comes, does nothing for a title already watched, and gives a show's episodes only when they are asked for. An anime has a list of its own and other numbers
(guides/anime): each season is a title that counts from 1, and the numbers TMDb uses are given and taken only when asked for. No real address is ever reached."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import calendar
import contextlib
import email.message
import email.utils
import importlib
import importlib.machinery
import io
import json
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(WATCH / 'resources/lib'))
import drivelibrary                                  # noqa: E402,F401  loaded once, outside the devices
import ios_continue                                  # noqa: E402
import more_token                                    # noqa: E402
import portrait                                      # noqa: E402
import setup_state                                   # noqa: E402,F401
import simkl_page_ui                                 # noqa: E402
import source_match                                  # noqa: E402
import watch_history_choice                          # noqa: E402,F401

OWN = ('simkl_api', 'simkl_settings', 'simkl_sync', 'simkl_titles', 'simkl_worker')      # one copy a device: they keep state in the module
START = calendar.timegm((2026, 12, 30, 12, 0, 0))
MINUTE, HOUR, DAY = 60, 3600, 86400
NEVER = 10 ** 9

SINTEL = {'kind': 'movie', 'tmdb': 45745, 'title': 'Sintel', 'year': '2010', 'minutes': 15}
BUNNY = {'kind': 'movie', 'tmdb': 10378, 'title': 'Big Buck Bunny', 'year': '2008', 'minutes': 10}


def episode(number, season=1):
    return {'kind': 'episode', 'tmdb': 990001, 'title': 'Part %d' % number, 'show': 'A Made-up Show', 'year': '2020', 'season': season, 'episode': number, 'minutes': 40}


def anime(number, season=2):
    return dict(episode(number, season), tmdb=990002, show='A Made-up Anime')


def iso(when):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(when))


def epoch(text):
    return calendar.timegm(time.strptime(text[:19], '%Y-%m-%dT%H:%M:%S'))


def key(title):
    return ios_continue.key({'kind': title['kind'], 'tmdb_id': str(title['tmdb']), 'season': str(title.get('season') or ''), 'episode': str(title.get('episode') or '')})


def compiled(loader, name, _real=importlib.machinery.SourceFileLoader.get_code, _known={}):
    """A module's code, read and compiled once: every device loads its own copies."""
    if loader.path not in _known:
        _known[loader.path] = _real(loader, name)
    return _known[loader.path]


class Simkl(object):
    """The accounts at the made-up Simkl. An account: places {title: row}, films {tmdb: watched}, shows {tmdb: {(season, episode): watched}}, changed {(group, tmdb): when}."""
    def __init__(self, world):
        self.world, self.accounts, self.tokens, self.renewals, self.calls = world, {}, {}, {}, []
        self.keeps_old_places = False      # True: a place is still listed after the title was marked watched some other way
        self.down = False

    def sign_in(self, account):
        self.accounts.setdefault(account, {'places': {}, 'films': {}, 'shows': {}, 'anime': {}, 'changed': {}})
        number = len(self.tokens) + 1
        token, renew = 'made-up-%d' % number, 'made-up-renew-%d' % number
        self.tokens[token] = self.renewals[renew] = account
        return token, renew

    def revoke(self, account):
        for table in (self.tokens, self.renewals):
            for word in [w for w, a in table.items() if a == account]:
                del table[word]

    def answer(self, method, path, query, headers, body):
        self.calls.append((method, path))
        if self.down:
            return 503, None
        if not query.get('client_id') or not query.get('app-name'):
            return 412, None
        if path == '/oauth2/token':
            form = dict(urllib.parse.parse_qsl(body))
            if form.get('grant_type') != 'refresh_token' or form.get('refresh_token') not in self.renewals:
                return 400, {'error': 'invalid_grant'}
            token, renew = self.sign_in(self.renewals.pop(form['refresh_token']))
            return 200, {'access_token': token, 'refresh_token': renew, 'expires_in': 7 * DAY}
        account = self.accounts.get(self.tokens.get(str(headers.get('Authorization', ''))[len('Bearer '):]))
        if account is None:
            return 401, None
        sent = json.loads(body) if body else None
        if path.startswith('/scrobble/'):
            return self.scrobble(account, path.rsplit('/', 1)[1], sent)
        if path == '/users/settings':
            return 200, {'user': {'name': 'Same Name'}, 'account': {'id': 1 + sorted(self.accounts).index(self.tokens[headers['Authorization'][len('Bearer '):]])}}
        if path == '/sync/history':
            return self.history(account, sent)
        if path == '/sync/playback':
            return 200, self.places(account)
        if path == '/sync/activities':
            return 200, {'all': iso(max(list(account['changed'].values()) + [account.get('played', 0)])) if account['changed'] or account.get('played') else None}
        if path == '/sync/all-items/movies':
            return 200, {'movies': [{'status': 'completed', 'last_watched_at': iso(when), 'movie': {'ids': {'tmdb': str(tmdb)}}}
                                    for tmdb, when in account['films'].items() if self.wanted(account, 'films', tmdb, query)]}
        if path == '/sync/all-items/shows':
            return 200, {'shows': [self.show(tmdb, seen, query) for tmdb, seen in account['shows'].items() if self.wanted(account, 'shows', tmdb, query)]}
        if path == '/sync/all-items/anime':
            return 200, {'anime': [self.cour(tmdb, season, seen, query) for (tmdb, season), seen in account['anime'].items() if self.wanted(account, 'anime', (tmdb, season), query)]}
        return 404, None

    def cour(self, tmdb, season, seen, query):
        """One season of an anime: a title of its own that counts from 1, under the ids of the whole show (guides/anime.md, Attack on Titan)."""
        row = self.show(tmdb, {(1, number): when for number, when in seen.items()}, query)
        row['anime_type'] = 'tv'
        for block in row.get('seasons') or []:
            for one in block['episodes']:
                if 'full_seasons_tmdb' in query.get('extended', ''):
                    one['tmdb'] = {'season': season, 'episode': one['number']}
        return row

    def wanted(self, account, group, tmdb, query):
        """date_from: what changed (at Simkl, by Simkl's clock) strictly after that moment."""
        return not query.get('date_from') or account['changed'][(group, tmdb)] > epoch(query['date_from'])

    def show(self, tmdb, seen, query):
        row = {'status': 'watching', 'last_watched_at': iso(max(seen.values())), 'watched_episodes_count': len(seen), 'show': {'ids': {'tmdb': str(tmdb)}}}
        if 'full' in query.get('extended', ''):      # without it Simkl gives the show's summary alone
            seasons = {}
            for (season, number), when in sorted(seen.items()):
                one = {'number': number}
                if query.get('episode_watched_at') == 'yes':
                    one['watched_at'] = iso(when)
                seasons.setdefault(season, []).append(one)
            row['seasons'] = [{'number': season, 'episodes': found} for season, found in seasons.items()]
        return row

    def watched(self, account, group, tmdb, which, when):
        if group == 'anime':
            tmdb, which = (tmdb, which[0]), which[1]
        seen = account['films'] if group == 'films' else account[group].setdefault(tmdb, {})
        name = tmdb if group == 'films' else which
        if name not in seen:      # a title watched before: "changes nothing"
            seen[name] = when
            account['changed'][(group, tmdb)] = self.world.now

    def scrobble(self, account, action, sent):
        film = 'movie' in sent
        tmdb = sent['movie' if film else 'show']['ids']['tmdb']
        which = None if film else (sent['episode']['season'], sent['episode']['number'])
        name = ('films' if film else 'anime' if tmdb in self.world.anime else 'shows', tmdb)      # one place a film and a show; an anime is found by itself (guides/anime.md, 3)
        account['played'] = self.world.now      # "bumped on any scrobble/playback activity" (get-activities)
        if action == 'start' or sent['progress'] >= 80 and action == 'stop':
            account['places'].pop(name, None)
            if action == 'stop':
                self.watched(account, name[0], tmdb, which, self.world.now)
        else:
            account['places'][name] = {'progress': sent['progress'], 'paused_at': self.world.now, 'which': which}
        return 201, {'action': action}

    def history(self, account, sent):
        for item in sent.get('movies') or []:
            self.watched(account, 'films', item['ids']['tmdb'], None, epoch(item['watched_at']) if item.get('watched_at') else self.world.now)
        for item in sent.get('shows') or []:
            tmdb = item['ids']['tmdb']
            for season in item['seasons']:
                if tmdb in self.world.anime and not item.get('use_tmdb_seasons') and season['number'] != 1:      # "numbers are read as Simkl's own": it has no such season
                    continue
                for one in season['episodes']:
                    self.watched(account, 'anime' if tmdb in self.world.anime else 'shows', item['ids']['tmdb'], (season['number'], one['number']), epoch(one['watched_at']) if one.get('watched_at') else self.world.now)
        return 201, {'added': {}}

    def places(self, account):
        out = []
        for (group, tmdb), place in account['places'].items():
            seen = account['films'].get(tmdb) if group == 'films' else account['anime'].get((tmdb, place['which'][0]), {}).get(place['which'][1]) if group == 'anime' else account['shows'].get(tmdb, {}).get(place['which'])
            if seen and seen > place['paused_at'] and not self.keeps_old_places:      # hide_watched, on unless it is switched off
                continue
            row = {'id': 1, 'progress': place['progress'], 'paused_at': iso(place['paused_at']), 'type': 'movie' if group == 'films' else 'episode'}
            if group == 'films':
                row['movie'] = {'ids': {'tmdb': str(tmdb)}}
            elif group == 'anime':
                row.update(anime={'ids': {'tmdb': str(tmdb)}, 'anime_type': 'tv'},
                           episode={'season': 1, 'number': place['which'][1], 'tvdb_season': place['which'][0], 'tvdb_number': place['which'][1]})
            else:
                row.update(show={'ids': {'tmdb': str(tmdb)}}, episode={'season': place['which'][0], 'number': place['which'][1]})
            out.append(row)
        return out


class World(object):
    """The one true clock, the servers and the wire."""
    def __init__(self):
        self.anime = {990002}      # TMDb shows Simkl keeps as anime
        self.now = START
        self.simkl = Simkl(self)
        self.dated = True      # the answers carry the server's time, as every web server's do
        self.titles = {}

    def film_facts(self, path):
        title = self.titles.get(path)
        if title is None:
            return 404, None
        if path.startswith('/3/movie/'):
            return 200, {'id': title['tmdb'], 'title': title['title'], 'release_date': title['year'] + '-01-01', 'runtime': title['minutes'], 'poster_path': '/p.jpg'}
        if '/season/' in path:
            return 200, {'name': title['title'], 'runtime': title['minutes']}
        return 200, {'id': title['tmdb'], 'name': title['show'], 'first_air_date': title['year'] + '-01-01', 'poster_path': '/s.jpg'}

    def urlopen(self, device):
        def opened(request, timeout=None, **_other):
            if isinstance(request, str):
                request = urllib.request.Request(request)
            if device.offline:
                raise urllib.error.URLError('no network')
            parts = urllib.parse.urlsplit(request.full_url)
            query = dict(urllib.parse.parse_qsl(parts.query))
            if parts.hostname == 'api.simkl.com':
                status, data = self.simkl.answer(request.get_method(), parts.path, query, dict(request.header_items()), (request.data or b'').decode('utf-8'))
            elif parts.hostname == 'api.themoviedb.org':
                status, data = self.film_facts(parts.path)
            else:
                raise AssertionError('a request to somewhere this test does not know')
            headers = email.message.Message()
            if self.dated:
                headers['Date'] = email.utils.formatdate(self.now, usegmt=True)
            raw = json.dumps(data).encode('utf-8') if data is not None else b''
            if status >= 400:
                raise urllib.error.HTTPError('https://made.up', status, 'refused', headers, io.BytesIO(raw))
            return Answer(status, headers, raw)
        return opened


class Answer(io.BytesIO):
    def __init__(self, status, headers, raw):
        super().__init__(raw)
        self.status, self.headers = status, headers


class Player(object):
    def __init__(self):
        self.on, self.at, self.total = False, 0.0, 0.0

    def isPlayingVideo(self):
        return self.on

    def getTime(self):
        return self.at

    def getTotalTime(self):
        return self.total

    def getPlayingFile(self):
        return ''


class Device(object):
    def __init__(self, test, world, wrong_by=0):
        self.world, self.wrong_by, self.offline = world, wrong_by, False
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.state = self.home / 'profile/addon_data/service.kodi.ios.bootstrap'
        facts = self.home / 'home/addons' / source_match.HELPER / 'resources/tmdbhelper/lib/api/api_keys'
        facts.mkdir(parents=True)
        (facts / 'tmdb.py').write_text("API_KEY = '%s'\n" % ('0' * 32), encoding='utf-8')      # made up
        self.files, self.folders = {}, set()      # what goes through Kodi's own files; the simkl_* files are real ones
        self.player, self.properties, self.failures, self.notes, self.said = Player(), {}, [], [], []
        self.fresh()

    # ---- what the device is made of ----
    def clock(self):
        return self.world.now + self.wrong_by

    def fresh(self):
        """The app is started: nothing is remembered but the files."""
        clock = types.ModuleType('time')
        clock.__dict__.update({name: getattr(time, name) for name in dir(time) if not name.startswith('__')})
        clock.time = self.clock
        self.modules = dict(self.kodi(), time=clock)
        with self.inside(new=True):
            for name in OWN:
                self.modules[name] = importlib.import_module(name)
            self.store = self.modules['simkl_worker']._store(self.modules['xbmcvfs'], self.modules['xbmcaddon'])
        self.modules['simkl_worker'].threading = types.SimpleNamespace(Event=threading.Event, Thread=self.thread())
        self.modules['simkl_sync']._rest = lambda seconds: None
        self.write = self.store.write      # the one door (ios_continue.files), as portrait's
        self.tracker = portrait.progress_tracker(self.player, self.store.m, self.store.read, self.write, lambda: self.world.now)

    @contextlib.contextmanager
    def inside(self, new=False):
        with mock.patch.dict(sys.modules, self.modules), mock.patch.object(urllib.request, 'urlopen', self.world.urlopen(self)), \
                mock.patch.object(importlib.machinery.SourceFileLoader, 'get_code', compiled):
            if new:
                for name in OWN:
                    sys.modules.pop(name, None)
            yield

    def kodi(self):
        device = self

        class Monitor(object):
            def __init__(self):
                device.watchers.append(self)

        class File(object):
            """Kodi's: a file that cannot be opened reads as '' and a write into a folder that is not there says False."""
            def __init__(self, location, mode='r'):
                self.where = Path(device.path(location))

            def read(self):
                return device.files.get(self.where, '')

            def write(self, text):
                if self.where.parent not in device.folders:
                    return False
                device.files[self.where] = text
                return True

            def close(self):
                pass

        class Addon(object):
            def __init__(self, ident):
                if ident not in ('plugin.video.kodi.ios.watch', 'service.kodi.ios.bootstrap'):
                    raise RuntimeError('not installed')

            def getAddonInfo(self, name):
                return {'path': str(WATCH), 'version': '1.5'}[name]

        window = types.SimpleNamespace(setProperty=lambda name, value: device.properties.__setitem__(name, value), getProperty=lambda name: device.properties.get(name, ''),
                                       clearProperty=lambda name: device.properties.pop(name, None))
        return {'xbmc': types.SimpleNamespace(Monitor=Monitor, Player=lambda: device.player, executeJSONRPC=lambda text: '{"result": {}}', getCondVisibility=lambda text: False,
                                              getInfoLabel=lambda text: '', log=lambda *a: None, LOGINFO=1, LOGERROR=4),
                'xbmcvfs': types.SimpleNamespace(File=File, translatePath=device.path, mkdirs=lambda p: device.folders.add(Path(device.path(p)))),
                'xbmcaddon': types.SimpleNamespace(Addon=Addon), 'xbmcgui': types.SimpleNamespace(Window=lambda number: window)}

    def path(self, location):
        return str(self.home / location[len('special://'):]) if location.startswith('special://') else location

    def thread(self):
        device = self

        class Thread(object):
            """What the worker sends is sent at once; its 5-second look at the player is made when the test says so."""
            def __init__(self, target, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                if self.target.__name__ == 'ticks':
                    device.ticks = self.target
                else:
                    self.target(*self.args)
        return Thread

    # ---- what a person does ----
    def visit(self, *steps, **how):
        """The app is open: the real worker runs, `steps` happen one after the other, then it closes."""
        steps, idle = list(steps), how.get('turns', 1)
        self.watchers, self.ticks, device = [], None, self
        api = self.modules['simkl_api']

        class Closing(object):
            looks = None
            left = idle

            def waitForAbort(self, seconds):
                if self.looks is not None:      # asked by the 5-second look: once, then no more
                    self.looks -= 1
                    return self.looks < 0
                device.world.now += seconds
                if api.signed_in(str(device.state)) and not device.watchers:
                    return False      # the worker has yet to see the sign-in
                if steps:
                    steps.pop(0)()
                    return False
                self.left -= 1
                return self.left < 0
        self.monitor = Closing()
        with self.inside():
            self.modules['simkl_worker'].run(self.modules['xbmc'], self.modules['xbmcvfs'], self.modules['xbmcaddon'], self.monitor, str(self.state), self.said.append,
                                             lambda head, text: self.notes.append(text), self.failures.append, first=how.get('first', NEVER), clock=self.clock)
        self.watchers = []

    def tell(self, method):
        for watcher in self.watchers:
            watcher.onNotification('xbmc', method, '{}')

    def look(self):
        if self.ticks:
            self.monitor.looks = 1
            self.ticks()
            self.monitor.looks = None

    def playing(self, title, percent, start=None):
        """A step: the title is opened through the chooser at its resume place and watched until `percent`."""
        def step():
            details = types.SimpleNamespace(infolabels={'title': title['title'], 'tvshowtitle': title.get('show', ''), 'year': title['year']}, art={'poster': 'own.jpg'})
            chosen = types.SimpleNamespace(tmdb_type='movie' if title['kind'] == 'movie' else 'tv', tmdb_id=title['tmdb'], season=title.get('season'), episode=title.get('episode'), details=details)
            self.store.m.record(chosen, self.store.read, self.write, choice='own')
            total = title['minutes'] * 60.0
            begin = self.place(title) if start is None else total * start / 100
            self.player.on, self.player.at, self.player.total = True, begin, total
            self.tell('Player.OnAVStart')
            self.tracker()
            to = total * percent / 100
            self.world.now += max(30, to - begin)
            self.player.at = to
            self.look()
            self.tracker()
            self.player.on = False
            self.tracker()
            self.tell('Player.OnStop')
        return step

    def play(self, title, percent, start=None):
        self.visit(self.playing(title, percent, start))

    def sync(self):
        """Sync now is pressed."""
        self.visit(lambda: self.modules['simkl_settings'].sync_now(str(self.state)))

    def sign_in(self, account='one'):
        token, renew = self.world.simkl.sign_in(account)
        self.modules['simkl_api'].save_token(str(self.state), token, account, renew, self.clock() + 7 * DAY)

    def sign_out(self):
        with self.inside():
            return simkl_page_ui.sign_out(str(self.state), lambda *a: None, self.modules['simkl_api'])

    # ---- what a person sees ----
    def entry(self, title):
        return self.store.m.load(self.store.read)['items'].get(key(title)) or {}

    def place(self, title):
        """Where Continue would start it, in seconds."""
        return (self.store.m.resume_of(self.store.read, key(title)) or (0.0, 0.0))[0]

    def row(self):
        """The Continue Watching row, first card first: [(TMDb id, episode, minutes in)]."""
        return [(int(e['tmdb_id']), int(e.get('episode') or 0), int(round(e['position'] / 60.0))) for e in self.store.m.entries(self.store.m.load(self.store.read))]


class Two(unittest.TestCase):
    def setUp(self):
        # even a mistake in this file reaches nobody
        blocked = mock.patch('socket.socket.connect', side_effect=AssertionError('this test has no network'))
        blocked.start()
        self.addCleanup(blocked.stop)
        self.world = World()
        for title in [SINTEL, BUNNY] + [episode(n) for n in range(1, 6)] + [anime(n) for n in range(1, 6)]:
            if title['kind'] == 'movie':
                self.world.titles['/3/movie/%d' % title['tmdb']] = title
            else:
                self.world.titles['/3/tv/%d' % title['tmdb']] = title
                self.world.titles['/3/tv/%d/season/%d/episode/%d' % (title['tmdb'], title['season'], title['episode'])] = title
        self.a, self.b = self.device(), self.device()

    def device(self, wrong_by=0, account='one'):
        one = Device(self, self.world, wrong_by)
        one.sign_in(account)
        self.addCleanup(lambda: self.assertEqual(one.failures, []))      # nothing in the worker broke on the way
        return one

    def later(self, seconds=10 * MINUTE):
        self.world.now += seconds

    def account(self, name='one'):
        return self.world.simkl.accounts[name]


class BothWays(Two):
    def test_a_film_goes_there_and_back(self):
        for first, second in ((self.a, self.b), (self.b, self.a)):
            with self.subTest('from A' if first is self.a else 'from B'):
                title = SINTEL if first is self.a else BUNNY
                first.play(title, 40)
                self.later()
                second.sync()
                self.assertEqual(second.place(title), title['minutes'] * 60 * 0.4)
                self.assertEqual(second.row()[0], (title['tmdb'], 0, int(title['minutes'] * 0.4)))
                self.assertEqual((second.entry(title)['title'], bool(second.entry(title)['art'])), (title['title'], True))
                self.later()
                second.play(title, 60)      # goes on from there
                self.later()
                first.sync()
                self.assertEqual(first.place(title), title['minutes'] * 60 * 0.6)
                self.assertEqual(first.entry(title)['player'], 'own')      # its own choice of player stays

    def test_an_episode_goes_there_and_back_and_the_next_one_too(self):
        for first, second, one, two in ((self.a, self.b, 1, 2), (self.b, self.a, 3, 4)):
            with self.subTest('from A' if first is self.a else 'from B'):
                first.play(episode(one), 50)
                self.later()
                second.sync()
                self.assertEqual(second.row(), [(990001, one, 20)])
                self.assertEqual(second.entry(episode(one))['tvshowtitle'], 'A Made-up Show')
                self.later()
                second.play(episode(one), 100)
                second.play(episode(two), 25)
                self.later()
                first.sync()
                self.assertEqual(first.row(), [(990001, two, 10)])      # one card a show, the episode watched last
                self.later()

    def test_it_comes_by_itself_and_the_row_loads_again(self):
        self.a.play(SINTEL, 40)
        self.b.visit(first=45, turns=12)      # a minute after the app was opened, nothing pressed
        self.assertEqual(self.b.row(), [(45745, 0, 6)])
        self.assertIn(ios_continue.STAMP, self.b.properties)
        self.a.play(SINTEL, 60)
        self.b.visit(first=0, turns=10)
        self.assertEqual(self.b.row(), [(45745, 0, 6)])      # synced a moment ago
        self.later(14 * MINUTE)
        self.b.visit(first=0, turns=20)
        self.assertEqual(self.b.row(), [(45745, 0, 9)])      # 15 minutes later

    def test_nothing_goes_round_in_circles(self):
        self.a.play(SINTEL, 40)
        self.b.sync()
        before = (self.a.store.read(ios_continue.STORE), self.b.store.read(ios_continue.STORE))
        for _ in range(3):
            self.later()
            self.a.sync()
            self.b.sync()
        self.assertEqual((self.a.store.read(ios_continue.STORE), self.b.store.read(ios_continue.STORE)), before)


class WhatTheLogSays(Two):
    """Sir's iPhone, 2026-12-31: nothing of the other devices in Continue Watching, and no word in the log why. `a` is the PC, `b` the phone."""
    def line(self, device):
        return [text for text in device.said if text.startswith('Simkl: ')][-1]

    def test_synced_with_the_number_of_places(self):
        self.a.play(SINTEL, 40)
        self.later()
        self.b.sync()
        self.assertEqual(self.b.row(), [(45745, 0, 6)])
        self.assertEqual(self.line(self.b), 'Simkl: synced, 1 places at Simkl, 1 taken over here')
        self.later()
        self.b.visit(first=0, turns=3)      # the next one by itself
        self.later()
        self.b.visit(first=0, turns=3)
        self.assertEqual(self.line(self.b), 'Simkl: synced, nothing new')
        self.assertNotIn(SINTEL['title'], ' '.join(self.a.said + self.b.said))      # never a title

    def test_not_signed_in_and_resume_points_off(self):
        self.a.play(SINTEL, 40)
        self.b.sign_out()
        self.b.visit(turns=3)
        self.assertEqual((self.line(self.b), self.b.row()), ('Simkl: not signed in', []))
        self.b.sign_in()
        self.b.modules['simkl_settings'].set(str(self.b.state), 'resume', False)
        self.b.sync()
        self.assertEqual((self.line(self.b), self.b.row()), ('Simkl: synced, resume points are off', []))

    def test_trakt_is_in_use_on_the_phone(self):
        """Both signed in and nothing chosen: Trakt is the one in use. Simkl waits until the person turns it on, then the film comes."""
        self.a.play(SINTEL, 40)
        self.later()
        self.b.modules['simkl_sync'].trakt_signed = lambda: True
        self.b.sync()
        self.assertEqual((self.line(self.b), self.b.row()), ('Simkl: waits, it is not the one in use for Watch history', []))
        self.assertTrue(importlib.import_module('watch_history_choice').write(str(self.b.state), 'simkl'))
        self.b.sync()
        self.assertEqual(self.b.row(), [(45745, 0, 6)])


class FewQuestions(Two):
    """The free plan has 500 a day for one person on all devices together."""
    def questions(self, device, do):
        before = len(self.world.simkl.calls)
        do(device)
        return [path for _, path in self.world.simkl.calls[before:]]

    def test_a_quiet_turn_asks_once_and_the_next_change_still_comes(self):
        def quarter(device):
            self.later(15 * MINUTE)
            device.visit(first=0)
        self.a.play(SINTEL, 40)
        quarter(self.b)
        self.assertEqual(self.b.place(SINTEL), 360)
        self.assertEqual(self.questions(self.b, quarter), ['/sync/activities'])
        self.a.play(SINTEL, 60)
        self.assertGreater(len(self.questions(self.b, quarter)), 1)
        self.assertEqual(self.b.place(SINTEL), 540)
        self.a.play(SINTEL, 100)
        quarter(self.b)
        self.assertEqual(self.b.row(), [])


class NewerWins(Two):
    def both(self, title):
        self.a.play(title, 60)
        self.later()
        self.b.play(title, 20, start=0)      # started again from the beginning, later: a smaller place, but the newer one
        self.later()

    def test_the_later_place_wins_on_both_even_when_it_is_further_back(self):
        for title in (SINTEL, episode(1)):
            with self.subTest(title['kind']):
                self.both(title)
                self.a.sync()
                self.b.sync()
                self.assertEqual((self.a.place(title), self.b.place(title)), (title['minutes'] * 12, title['minutes'] * 12))

    def test_an_older_place_at_simkl_does_not_touch_a_newer_one_here(self):
        for title in (SINTEL, episode(1)):
            with self.subTest(title['kind']):
                self.a.play(title, 60)
                self.later()
                self.b.offline = True      # B's own place never reaches Simkl
                self.b.play(title, 30, start=0)
                self.b.offline = False
                self.later()
                self.b.sync()
                self.assertEqual(self.b.place(title), title['minutes'] * 18)


class Finished(Two):
    def test_a_finished_film_leaves_the_other_device_and_stays_away(self):
        for percent in (100, 85):      # 85: Simkl calls it watched, this app's own row only at 92
            for first, second in ((self.a, self.b), (self.b, self.a)):
                with self.subTest(percent=percent, first='A' if first is self.a else 'B'):
                    self.account().update(places={}, films={}, changed={})
                    first.play(BUNNY, 40, start=0)
                    self.later()
                    second.sync()
                    self.assertEqual(len(second.row()), 1)
                    self.later()
                    second.play(BUNNY, percent)
                    for _ in range(3):
                        self.later()
                        first.sync()
                        second.sync()
                        self.assertEqual((first.row(), second.row()), ([], []))
                    self.later(DAY)

    def test_not_even_when_simkl_still_lists_the_old_place(self):
        self.world.simkl.keeps_old_places = True
        self.a.play(SINTEL, 40)
        self.later()
        self.b.sync()
        self.b.offline = True
        self.b.play(SINTEL, 100)      # marked later through the queue, so the place at Simkl was never taken away
        self.b.offline = False
        self.later()
        for device in (self.b, self.a, self.b, self.a):
            device.sync()
            self.later()
        self.assertEqual(len(self.account()['places']), 1)
        self.assertEqual((self.a.row(), self.b.row()), ([], []))
        third = self.device()      # a device that never knew it
        third.sync()
        self.assertEqual(third.row(), [])

    def test_a_finished_episode_leaves_the_other_device(self):
        self.a.play(episode(1), 40)
        self.later()
        self.b.sync()
        self.later()
        self.b.play(episode(1), 100)
        for _ in range(2):
            self.later()
            self.a.sync()
            self.assertEqual(self.a.row(), [])

    def test_a_finished_anime_episode_leaves_the_other_device(self):
        self.a.play(anime(3), 40)
        self.later()
        self.b.sync()
        self.assertEqual(self.b.row(), [(990002, 3, 16)])      # its place comes over, as season 2 episode 3
        self.later()
        self.b.play(anime(3), 100)
        for _ in range(2):
            self.later()
            self.a.sync()
            self.assertEqual(self.a.row(), [])

    def test_an_anime_episode_finished_without_a_network_is_the_right_one(self):
        self.b.play(anime(3), 40)
        self.later()
        self.a.offline = True
        self.a.play(anime(3), 100)
        self.a.offline = False
        self.later()
        self.a.sync()
        self.assertEqual(list(self.account()['anime']), [(990002, 2)])
        self.later()
        self.b.sync()
        self.assertEqual(self.b.row(), [])

    def test_an_episode_finished_before_this_version_leaves_too(self):
        """The versions before this one never got the episodes, and wrote down only their own time of the last sync."""
        self.b.play(episode(1), 40)
        self.later()
        self.a.play(episode(1), 100)
        self.later()
        (self.b.state / 'simkl-sync.json').write_text(json.dumps({'last_sync': self.world.now}), encoding='utf-8')
        self.later(HOUR)
        self.b.sync()
        self.assertEqual(self.b.row(), [])

    def test_a_show_that_is_only_planned_is_not_taken_for_watched(self):
        answers = [{'movies': []}, {'shows': [{'status': 'plantowatch', 'show': {'ids': {'tmdb': 990001}}, 'seasons': [{'number': 1, 'episodes': [{'number': 1}]}]}]}]
        self.assertEqual(self.a.modules['simkl_api'].watched(str(self.a.state), request=lambda *call: (200, answers.pop(0) if answers else {})), [])

    def test_a_film_started_again_after_it_was_finished_keeps_its_new_place(self):
        for title in (SINTEL, episode(1)):
            with self.subTest(title['kind']):
                self.a.play(title, 100)
                self.later(2 * MINUTE)
                self.b.offline = True      # B's new place is only on B
                self.b.play(title, 30)
                self.b.offline = False
                self.b.sync()
                self.assertEqual(self.b.place(title), title['minutes'] * 18)
                self.assertEqual(self.b.entry(title)['player'], 'own')
                self.later()

    def twice(self, title=SINTEL):
        """Watched to the end long ago, and started again on A."""
        self.a.play(title, 100)
        for device in (self.a, self.b):
            device.sync()
        self.later(30 * DAY)
        for device in (self.a, self.b):
            device.sign_in()
        self.a.play(title, 40, start=0)
        self.later()
        self.b.sync()

    def test_a_second_time_finished_elsewhere_leaves_the_row_too(self):
        """Simkl does nothing for a film that was watched before, so its end goes over as a place at 100%."""
        self.twice()
        self.b.play(SINTEL, 100)
        for _ in range(2):
            self.later()
            self.a.sync()
            self.b.sync()
            self.assertEqual((self.a.row(), self.b.row()), ([], []))
        self.later()
        self.a.play(SINTEL, 30, start=0)      # a third time
        self.later()
        for device in (self.b, self.a):
            device.sync()
        self.assertEqual((self.a.place(SINTEL), self.b.place(SINTEL)), (270, 270))

    def test_a_second_time_finished_without_a_network(self):
        self.twice()
        self.b.offline = True
        self.b.play(SINTEL, 100)
        self.b.fresh()
        self.b.offline = False
        self.later()
        self.b.sync()
        self.later()
        self.a.sync()
        self.assertEqual((self.a.row(), self.b.row()), ([], []))

    def test_a_third_start_made_before_that_was_told_stays(self):
        self.twice()
        self.b.offline = True
        self.b.play(SINTEL, 100)
        self.b.offline = False
        self.later()
        self.a.play(SINTEL, 20, start=0)
        self.later()
        self.b.sync()
        self.a.sync()
        self.assertEqual((self.a.place(SINTEL), self.b.place(SINTEL)), (180, 180))

    def test_a_first_time_leaves_no_place_at_simkl(self):
        self.a.play(SINTEL, 100)
        self.assertEqual(self.account()['places'], {})


class NoNetwork(Two):
    def test_the_device_without_a_network_keeps_its_row_and_catches_up(self):
        self.b.play(BUNNY, 50)
        self.a.play(SINTEL, 40)
        self.later()
        self.b.offline = True
        self.b.sync()
        self.assertEqual(self.b.row(), [(10378, 0, 5)])
        self.assertEqual(self.b.modules['simkl_settings'].last_sync(str(self.b.state)), 0)
        self.b.offline = False
        self.later(20 * MINUTE)
        self.b.sync()
        self.assertEqual(sorted(self.b.row()), [(10378, 0, 5), (45745, 0, 6)])

    def test_what_was_finished_without_a_network_is_told_later(self):
        for title in (SINTEL, episode(1)):
            with self.subTest(title['kind']):
                self.a.play(title, 40)
                self.later()
                self.b.sync()
                self.later()
                self.b.offline = True
                self.b.play(title, 100)
                ended = self.world.now
                self.b.fresh()      # closed and opened again in between
                self.b.offline = False
                self.later(3 * HOUR)
                self.b.sync()
                self.later()
                self.a.sync()
                self.assertEqual((self.a.row(), self.b.row()), ([], []))
                seen = self.account()['films'].get(45745) if title is SINTEL else self.account()['shows'][990001][(1, 1)]
                self.assertLess(abs(seen - ended), MINUTE)      # when it was watched, not when it was told

    def test_simkl_itself_is_down(self):
        self.a.play(SINTEL, 40)
        self.world.simkl.down = True
        self.b.sync()
        self.assertEqual(self.b.row(), [])
        self.world.simkl.down = False
        self.later(20 * MINUTE)
        self.b.sync()
        self.assertEqual(len(self.b.row()), 1)

    def without(self, device, title, percent, **how):
        device.offline = True
        device.play(title, percent, **how)
        device.fresh()
        device.offline = False
        self.later()

    def test_a_place_made_without_a_network_is_told_later(self):
        for title in (SINTEL, episode(1), anime(3)):
            with self.subTest(title['title']):
                self.without(self.a, title, 40)
                self.a.sync()
                self.b.sync()
                self.assertEqual((self.a.place(title), self.b.place(title)), (title['minutes'] * 24, title['minutes'] * 24))
                told = [c for c in self.world.simkl.calls if c[1] == '/scrobble/pause']
                self.a.sync()
                self.assertEqual([c for c in self.world.simkl.calls if c[1] == '/scrobble/pause'], told)      # once

    def test_only_the_last_place_of_a_title_is_told(self):
        for percent in (20, 60, 30):
            self.without(self.a, SINTEL, percent, start=0)
        self.a.sync()
        self.b.sync()
        self.assertEqual(self.b.place(SINTEL), 270)
        self.assertEqual(sum(c[1] == '/scrobble/pause' for c in self.world.simkl.calls), 1)

    def test_a_kept_place_gives_way_to_a_newer_one_elsewhere(self):
        for title, other in ((SINTEL, SINTEL), (episode(1), episode(2))):
            with self.subTest(title['title']):
                self.without(self.a, title, 40)
                self.b.play(other, 60)
                self.later()
                self.a.sync()
                self.b.sync()
                self.assertEqual((self.a.place(other), self.b.place(other)), (other['minutes'] * 36, other['minutes'] * 36))
                self.assertEqual(self.b.place(title) if title is not other else 0, 0)

    def test_the_app_was_killed_after_it_went_on_a_kept_older_place_does_not_win(self):
        self.a.offline = True
        self.a.play(SINTEL, 20)
        self.later()
        with self.a.inside():      # it goes on to 70 % and is swiped away: no stop is ever told
            self.a.store.m.follow(self.a.store.read, self.a.write, key(SINTEL))
            self.a.store.m.update(self.a.store.read, self.a.write, 630, 900, now=self.a.clock)
        self.a.offline = False
        self.later()
        self.a.sync()
        self.a.sync()
        self.assertEqual(self.a.place(SINTEL), 630)

    def test_a_kept_place_does_not_bring_back_what_was_finished_elsewhere(self):
        for title in (SINTEL, episode(1)):
            with self.subTest(title['title']):
                self.without(self.a, title, 40)
                self.b.play(title, 100)
                self.later()
                self.a.sync()
                self.b.sync()
                self.assertEqual((self.a.row(), self.b.row()), ([], []))
                self.later()

    def test_a_kept_place_is_not_told_after_a_later_one_was(self):
        self.without(self.a, SINTEL, 60)
        self.a.play(SINTEL, 20, start=0)
        self.later()
        self.a.sync()
        self.b.sync()
        self.assertEqual((self.a.place(SINTEL), self.b.place(SINTEL)), (180, 180))

    def test_a_kept_place_is_not_told_once_it_was_finished_there(self):
        self.without(self.a, SINTEL, 40)
        self.without(self.a, SINTEL, 100)
        self.a.sync()
        self.b.sync()
        self.assertEqual((self.a.row(), self.b.row(), self.account()['places']), ([], [], {}))


class SignedOut(Two):
    def test_nothing_goes_or_comes_while_signed_out_and_it_goes_on_after(self):
        self.a.play(SINTEL, 40)
        self.later()
        self.b.sync()
        self.assertTrue(self.b.sign_out())
        asked = len(self.world.simkl.calls)
        self.later()
        self.b.play(BUNNY, 50)
        self.b.sync()
        self.assertEqual(len(self.world.simkl.calls), asked)
        self.assertEqual(len(self.b.row()), 2)      # the row itself stays
        self.a.play(SINTEL, 60)
        self.later()
        self.b.sign_in()
        self.b.sync()
        self.assertEqual(self.b.place(SINTEL), 540)
        self.assertEqual(self.b.place(BUNNY), 300)
        self.a.sync()
        self.assertEqual(self.a.place(BUNNY), 0)      # today: what was watched signed out is not sent afterwards

    def test_a_newer_place_made_signed_out_is_not_overwritten(self):
        self.a.play(SINTEL, 60)
        self.later()
        self.b.sign_out()
        self.b.play(SINTEL, 20)
        self.later()
        self.b.sign_in()
        self.b.sync()
        self.assertEqual(self.b.place(SINTEL), 180)

    def test_a_film_finished_elsewhere_in_the_meantime_is_noticed_after_signing_in(self):
        self.a.play(SINTEL, 40)
        self.b.sync()
        self.b.sign_out()
        self.later()
        self.a.play(SINTEL, 100)
        self.later(3 * DAY)
        self.b.sign_in()
        self.b.sync()
        self.assertEqual(self.b.row(), [])

    def test_signed_out_while_it_plays(self):
        self.a.visit(lambda: (self.a.playing(SINTEL, 40)()), self.a.sign_out, self.a.playing(BUNNY, 40))
        self.b.sync()
        self.assertEqual(self.b.row(), [(45745, 0, 6)])

    def test_simkl_ends_the_sign_in(self):
        self.a.play(SINTEL, 40)
        self.world.simkl.revoke('one')
        self.b.sync()
        self.assertEqual(self.b.row(), [])
        self.assertEqual(len(self.b.notes), 1)      # it is said
        self.later()
        self.b.sign_in()
        self.b.sync()
        self.assertEqual(self.b.row(), [(45745, 0, 6)])

    def test_what_was_finished_while_simkl_had_ended_the_sign_in_is_told_after(self):
        self.a.sync()
        self.world.simkl.revoke('one')
        self.a.play(SINTEL, 100)
        self.a.play(episode(2), 40)
        self.later()
        self.a.sync()
        self.assertEqual((self.account()['films'], self.account()['places']), ({}, {}))
        self.a.sign_in()
        self.later()
        self.a.sync()
        self.assertIn(45745, self.account()['films'])
        self.assertIn(('shows', 990001), self.account()['places'])

    def test_another_account_gets_nothing_of_the_first(self):
        other = self.device(account='two')
        other.play(BUNNY, 100)
        other.play(episode(1), 100)
        self.later(DAY)
        self.a.play(BUNNY, 40)
        self.a.sync()
        self.a.offline = True
        self.a.play(SINTEL, 100)
        self.a.play(episode(2), 40)
        self.a.offline = False
        self.a.sign_out()
        self.a.sign_in('two')
        self.later()
        self.a.sync()
        two = self.account('two')
        self.assertEqual((list(two['films']), list(two['places']), list(two['shows'][990001])), ([10378], [], [(1, 1)]))
        self.a.sign_out()
        self.a.sign_in('one')      # and the first gets its own when it is back
        self.later()
        self.a.sync()
        self.assertIn(45745, self.account('one')['films'])
        self.assertIn(('shows', 990001), self.account('one')['places'])

    def test_another_accounts_own_history_comes_whole(self):
        other = self.device(account='two')
        self.a.play(SINTEL, 40)
        self.later()
        other.play(SINTEL, 100)
        self.later(DAY)
        self.a.sync()
        self.later(DAY)
        self.a.sign_out()
        self.a.sign_in('two')
        self.a.sync()
        self.assertEqual(self.a.row(), [])      # finished in this account, before the last sync of the other one

    def test_another_account_while_it_plays(self):
        def swap():
            self.a.sign_out()
            self.a.sign_in('two')
        step, tell = self.a.playing(SINTEL, 40), self.a.tell

        def told(method):
            if method == 'Player.OnStop':
                swap()
            tell(method)
        self.a.tell = told
        self.a.visit(step)
        self.assertEqual(self.account('two')['places'], {})

    def test_what_an_older_version_kept_still_goes(self):
        self.a.sync()
        with self.a.inside():
            record = more_token.read('simkl', str(self.a.state))
            for name in ('sign', 'account_id'):
                record.pop(name, None)
            more_token.save('simkl', record, str(self.a.state))
        (self.a.state / 'simkl-queue.json').write_text(json.dumps([{'item': {'kind': 'movie', 'tmdb': '45745'}, 'at': self.world.now}]), encoding='utf-8')
        self.a.fresh()
        self.a.sync()
        self.assertIn(45745, self.account()['films'])


class WrongClock(Two):
    """One device's clock is wrong by hours or days, the other's and Simkl's are right."""
    WRONG = (-3 * DAY, 2 * HOUR, 3 * DAY)

    def each(self, scene):
        for wrong_by in self.WRONG:
            with self.subTest(hours=wrong_by // HOUR):
                self.world.simkl.accounts.clear()
                self.a, self.b = self.device(), self.device(wrong_by)
                scene()
                self.later()

    def test_places_go_both_ways_and_the_newer_one_wins(self):
        def scene():
            self.a.play(SINTEL, 40)
            self.later()
            self.b.sync()
            self.assertEqual(self.b.place(SINTEL), 360)
            self.b.play(SINTEL, 60)
            self.later()
            self.a.sync()
            self.assertEqual(self.a.place(SINTEL), 540)
            self.a.play(SINTEL, 20, start=0)
            self.later()
            self.b.sync()
            self.assertEqual(self.b.place(SINTEL), 180)
        self.each(scene)

    def test_an_older_place_does_not_win(self):
        def scene():
            self.a.play(episode(1), 60)
            self.later()
            self.b.offline = True
            self.b.play(episode(1), 30, start=0)
            self.b.offline = False
            self.later()
            self.b.sync()
            self.assertEqual(self.b.place(episode(1)), 720)
        self.each(scene)

    def test_what_is_finished_elsewhere_is_noticed(self):
        def scene():
            for title in (SINTEL, episode(1)):
                self.a.play(title, 40)
            self.later()
            self.b.sync()
            self.assertEqual(len(self.b.row()), 2)
            self.later(20 * MINUTE)
            for title in (SINTEL, episode(1)):
                self.a.play(title, 100)
            self.later(20 * MINUTE)
            self.b.sync()
            self.assertEqual(self.b.row(), [])
            self.b.sync()
            self.assertEqual(self.b.row(), [])
        self.each(scene)

    def test_finished_here_without_a_network_carries_the_right_time(self):
        def scene():
            self.b.offline = True
            self.b.play(SINTEL, 100)
            ended = self.world.now
            self.b.fresh()
            self.b.offline = False
            self.later(HOUR)
            self.b.sync()
            self.assertLess(abs(self.account()['films'][45745] - ended), 2 * MINUTE)
            self.a.play(SINTEL, 30)      # started again on the other device since
            self.later()
            self.b.sync()
            self.assertEqual(self.b.place(SINTEL), 270)
        self.each(scene)

    def test_a_clock_that_was_put_right_does_not_stop_the_syncs(self):
        def scene():
            self.b.sync()
            self.b.wrong_by = 0
            self.b.fresh()
            self.later(20 * MINUTE)
            self.a.play(SINTEL, 40)
            self.b.visit(first=0, turns=3)      # by itself, nothing pressed
            self.assertEqual(self.b.place(SINTEL), 360)
        self.each(scene)

    def ahead(self, synced):
        self.b.wrong_by = 3 * DAY
        self.b.fresh()
        if synced:
            self.b.sync()

    def right(self):
        self.b.wrong_by = 0
        self.b.fresh()

    def test_a_place_played_while_the_clock_was_ahead_blocks_nothing(self):
        for synced in (True, False):
            for title in (SINTEL, episode(1)):
                with self.subTest(title['title'], synced=synced):
                    self.ahead(synced)
                    self.b.play(title, 40, start=0)
                    self.later()
                    self.a.sync()
                    self.a.play(title, 60)
                    self.later()
                    self.right()
                    self.b.sync()
                    self.assertEqual(self.b.place(title), title['minutes'] * 36)
                    self.later(4 * DAY)
                    for device in (self.a, self.b):
                        device.sign_in()

    def test_finished_while_the_clock_was_ahead_and_started_again_elsewhere(self):
        for title, following in ((SINTEL, SINTEL), (episode(1), episode(2))):
            with self.subTest(title['title']):
                self.ahead(True)
                self.b.play(title, 100)
                self.later()
                self.a.sync()
                self.a.play(following, 30, start=0)
                self.later()
                self.right()
                self.b.sync()
                self.assertEqual(self.b.place(following), following['minutes'] * 18)

    def test_a_newer_place_here_still_wins_after_the_clock_was_put_right(self):
        self.a.play(SINTEL, 60)
        self.later()
        self.ahead(True)
        self.b.offline = True
        self.b.play(SINTEL, 20, start=0)
        self.b.offline = False
        self.later()
        self.right()
        self.b.sync()
        self.a.sync()
        self.assertEqual((self.a.place(SINTEL), self.b.place(SINTEL)), (180, 180))

    def test_finished_without_a_network_while_the_clock_was_ahead(self):
        self.ahead(True)
        self.b.offline = True
        self.b.play(SINTEL, 100)
        ended = self.world.now
        self.b.offline = False
        self.later()
        self.right()
        self.b.sync()
        self.assertLess(abs(self.account()['films'][45745] - ended), 2 * MINUTE)

    def test_answers_without_a_time_are_taken_as_before(self):
        self.world.dated = False
        self.a.play(SINTEL, 40)
        self.b.sync()
        self.assertEqual(self.b.place(SINTEL), 360)


if __name__ == '__main__':
    unittest.main()
