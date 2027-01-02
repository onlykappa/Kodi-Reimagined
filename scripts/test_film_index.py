"""An MP4 with its index at the end from a slow free host (film_index.py): the index comes over two connections while the film opens, everything else goes to the film's own server."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.client
import http.server
import socketserver
import struct
import sys
import threading
import time
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files  # noqa: E402
sys.path[:0] = [str(shared_files.BOOT), str(shared_files.LIB)]
import film_index as fi  # noqa: E402
import hosted_length  # noqa: E402
import hosted_shelf  # noqa: E402
import hosted_sources  # noqa: E402
import own_play  # noqa: E402
import remote_media  # noqa: E402

INDEX = 600 * 1024
AT = 3 * 1024 * 1024
FTYP = struct.pack('>I4s', 32, b'ftyp') + b'isom' + bytes(20)
FILM = FTYP + struct.pack('>I4s', 8, b'free') + struct.pack('>I4s', AT - 40, b'mdat') + bytes(i % 251 for i in range(AT - 48)) + struct.pack('>I4s', INDEX, b'moov') + bytes(i % 241 for i in range(INDEX - 8))
TO = 32 + 1024 * 1024      # the other kind: its index at the front, and where that ends
LEADS = FTYP + struct.pack('>I4s', TO - 32, b'moov') + bytes(i % 241 for i in range(TO - 40)) + struct.pack('>I4s', AT, b'mdat') + bytes(i % 251 for i in range(AT - 8))
AGENT = 'Mozilla/5.0 made up'


class Host(object):
    """The film's own server: `rate` bytes a second for each connection."""
    def __init__(self, rate=0, refuse=lambda asked: 0, cut=None, film=FILM):
        self.asked, self.live, self.most, self.lock, host = [], 0, 0, threading.Lock(), self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                a, _, b = self.headers['Range'][6:].partition('-')
                a, b = int(a), int(b or len(film) - 1)
                with host.lock:
                    host.asked.append((a, b, self.headers.get('Referer'), self.headers.get('User-Agent')))
                    host.live += 1
                    host.most = max(host.most, host.live)
                over = False
                try:
                    status = refuse((a, b))
                    if status:
                        self.send_error(status)
                        return
                    self.send_response(206)
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, len(film)))
                    self.send_header('Content-Length', str(b - a + 1))
                    self.end_headers()
                    stop = cut((a, b)) if cut else b + 1
                    for at in range(a, min(stop, b + 1), 16384):
                        if rate:
                            time.sleep(16384.0 / rate)
                        if at + 16384 >= min(stop, b + 1):      # its last bytes: over, before the other side can ask for more
                            with host.lock:
                                host.live, over = host.live - 1, True
                        self.wfile.write(film[at:min(at + 16384, stop, b + 1)])
                except OSError:
                    pass
                finally:
                    with host.lock:
                        host.live -= not over

        class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True
        self.server = Server(('127.0.0.1', 0), Handler)
        self.url = 'http://127.0.0.1:%d/film.mp4' % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Home(object):
    def __init__(self):
        self.p = {}

    def getProperty(self, name):
        return self.p.get(name, '')

    def setProperty(self, name, value):
        self.p[name] = value

    def clearProperty(self, name):
        self.p.pop(name, None)


def get(address, start, end='', agent=AGENT, method='GET', most=None):
    """-> (status, headers, body): one connection, no redirect followed."""
    parts = urllib.parse.urlsplit(address.partition('|')[0])
    call = http.client.HTTPConnection(parts.hostname, parts.port, timeout=30)
    try:
        call.request(method, parts.path, headers={'Range': 'bytes=%s-%s' % (start, end), 'User-Agent': agent})
        reply = call.getresponse()
        try:
            body = reply.read(most) if most else reply.read()
        except http.client.IncompleteRead as error:
            body = error.partial
        return reply.status, reply.headers, body
    finally:
        call.close()


class Rig(unittest.TestCase):
    def setUp(self):
        self.home, self.said = Home(), []
        self.door = fi.Door(log=self.said.append)
        self.addCleanup(self.door.close)
        self.home.p[fi.PROPERTY] = self.door.url

    def host(self, **how):
        host = Host(**how)
        self.addCleanup(host.close)
        return host

    def file(self, host, **more):
        return dict({'url': host.url, 'size': len(FILM), 'index_at': AT, 'type': 'video/mp4', 'headers': {'Referer': 'https://page.example/a b', 'User-Agent': AGENT}}, **more)

    def film(self):
        return list(self.door.films.values())[-1]


class Reader(Rig):
    def test_kodi_gets_the_front_and_the_index_from_here_and_the_film_from_its_own_server(self):
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        self.assertTrue(address.endswith('/film.mp4|Referer=https%3A%2F%2Fpage.example%2Fa%20b&User-Agent=Mozilla%2F5.0%20made%20up'), address)
        status, headers, body = get(address, 0, most=32768)
        self.assertEqual((status, headers['Content-Range'], headers['Content-Type'], body), (206, 'bytes 0-%d/%d' % (len(FILM) - 1, len(FILM)), 'video/mp4', FILM[:32768]))
        self.assertEqual(get(address, AT)[2], FILM[AT:])
        self.assertEqual(get(address, AT + 400000)[2], FILM[AT + 400000:])
        status, headers, _ = get(address, 500000)
        self.assertEqual((status, headers['Location']), (302, host.url))
        self.assertEqual(len(host.asked), 3)
        self.assertEqual({one[2:] for one in host.asked}, {('https://page.example/a b', AGENT)})
        self.assertEqual(len([line for line in self.said if 'given to Kodi' in line]), 1)
        self.assertNotIn('127.0.0.1', ''.join(self.said))

    def test_a_jump_goes_to_the_films_own_address_and_not_to_the_signed_one_it_led_to(self):
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        get(address, AT)
        self.film().direct = 'https://signed.example/runs-out'
        self.assertEqual(get(address, 500000)[1]['Location'], host.url)

    def test_a_slow_host_gives_the_index_in_about_half_the_time_over_two_connections_at_most(self):
        host = self.host(rate=300 * 1024)      # one connection: 2 s for the index
        began = time.monotonic()
        address = fi.begin(self.file(host), self.home)
        self.assertEqual(get(address, AT)[2], FILM[AT:])
        took = time.monotonic() - began
        self.assertEqual(host.most, 2)
        self.assertGreater(took, .9)      # it was slow
        halves = sorted(one[:2] for one in host.asked)[1:]
        self.assertEqual([halves[0][0], halves[1][1]], [AT, len(FILM) - 1])
        self.assertEqual(halves[0][1] + 1, halves[1][0])

    def test_a_film_that_is_still_looked_at_gets_the_second_connection_later(self):
        gate = threading.Event()
        host = self.host(refuse=lambda asked: 0 if asked[0] or gate.wait(20) else 500)
        fi.begin(self.file(host), self.home, slowly=True)
        time.sleep(.3)
        self.assertEqual(len(host.asked), 1)
        gate.set()
        self.film().settled(20)
        self.assertEqual(len(host.asked), 3)

    def test_the_same_film_is_read_once_and_only_two_are_kept(self):
        host = self.host()
        first = fi.begin(self.file(host), self.home)
        self.assertEqual(fi.begin(self.file(host), self.home), first)
        self.film().settled(20)
        self.assertEqual(len(host.asked), 3)
        for n in range(2):
            fi.begin(self.file(host, url=host.url + '?%d' % n), self.home)
        self.assertEqual(len(self.door.films), 2)
        self.assertEqual(get(first, 0)[0], 404)

    def test_a_reader_that_goes_on_from_the_front_gets_the_whole_film(self):
        """Play on TV's relay follows no redirect."""
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        self.assertEqual(get(address, 0, agent='KodiReimagined')[2], FILM)
        self.assertEqual(get(address, 700000, 800000, agent='KodiReimagined')[2], FILM[700000:800001])
        self.assertLessEqual(host.most, 2)
        status, headers, body = get(address, 0, method='HEAD')
        self.assertEqual((status, headers['Content-Length'], body), (206, str(len(FILM)), b''))
        self.assertEqual(get(address, len(FILM))[0], 416)

    def test_a_host_that_refuses_is_asked_nothing_more_and_kodi_goes_there_itself(self):
        host = self.host(refuse=lambda asked: 429)
        address = fi.begin(self.file(host), self.home, slowly=True)
        self.film().settled(20)
        self.assertEqual(len(host.asked), 1)
        for place in (0, AT, 500000):
            self.assertEqual(get(address, place)[0], 302)
        self.assertEqual(len(host.asked), 1)

    def test_half_an_index_is_given_and_the_rest_is_asked_there(self):
        host = self.host(cut=lambda asked: asked[0] + 100000 if asked[0] > AT else asked[1] + 1)
        address = fi.begin(self.file(host), self.home)
        got = len(get(address, AT)[2])
        self.assertEqual(got, INDEX // 2 + 100000)
        self.assertEqual(get(address, AT + got)[0], 302)

    def test_an_index_nobody_reads_is_let_go_and_the_address_still_works(self):
        now = [0.0]
        self.door.clock = lambda: now[0]
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        self.film().settled(20)
        self.door.tidy()
        self.assertFalse(self.film().closed)
        now[0] = fi.UNUSED + 1
        self.door.tidy()
        self.assertEqual([len(p.data) for p in [self.film().front] + self.film().tail], [0, 0, 0])
        self.assertEqual(get(address, AT)[0], 302)
        self.assertEqual(get(address, AT, AT + 99, agent='KodiReimagined')[2], FILM[AT:AT + 100])

    def test_servers_with_few_requests(self):
        for link, few in (('https://a-712b.bg02.workers.dev/x/Film.mp4', True), ('https://a.workers.dev/x|User-Agent=Kodi', True), ('https://p.111477.xyz/x', True),
                          ('https://sooti.click/111477-relay/x', True), ('https://workers.dev.example/x', False), ('https://cdn.example.com/x', False), ('', False), (None, False)):
            self.assertEqual(fi.few_requests(link), few, link)

    def test_the_site_is_saved_for_continue_with_the_link_that_plays(self):
        import portrait
        import stream_recovery
        link, home, saved = 'https://cdn.example.com/Film.mkv', Home(), []
        player = types.SimpleNamespace(isPlayingVideo=lambda: True, getTime=lambda: 600.0, getTotalTime=lambda: 3000.0, getPlayingFile=lambda: link + '|User-Agent=x')
        store = types.SimpleNamespace(load=lambda read: {'current': 'movie:1'}, update=lambda *a, **more: saved.append(more))
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda _id: home)}):
            for site, more in (('111477', {'site': '111477'}), ('', {})):
                stream_recovery.note_link(home, link + '|User-Agent=x', {'type': 'movie', 'tmdb': '1'}, {'source': 'hosted', 'checked': {'url': link, 'site': site}}, '1080p')
                portrait.progress_tracker(player, store, None, None, lambda: 0.0)()
                self.assertEqual({k: v for k, v in saved[-1].items() if k != 'which'}, dict({'stream': link + '|User-Agent=x'}, **more))
            self.assertEqual(portrait.playing_from('https://other.example/Film.mkv'), {})      # a note about another film

    def test_where_the_file_came_from_decides(self):
        theirs, other = 'https://a-712b.bg02.workers.dev/x/Film.mp4', 'https://cdn.example.com/x.mp4'
        for link, site, few in ((other, '111477', True), (theirs, '111477', True), (theirs, '4khdhub', False), (theirs, 'archive', False), (theirs, 'sootio', True), (other, 'sootio', False), (theirs, '', True),
                                (theirs, None, True)):
            self.assertEqual(fi.few_requests(link, site), few, (link, site))

    def test_no_index_ahead_from_an_address_like_the_real_ones(self):
        asked = []
        file = {'url': 'https://a-712b.bg02.workers.dev/x/Film.mp4', 'size': len(FILM), 'index_at': AT, 'type': 'video/mp4'}
        with mock.patch.object(fi, '_call', lambda home, request: asked.append(request['action']) or {'url': 'http://127.0.0.1:1/x'}):
            for site, count in (('111477', 0), ('sootio', 0), ('', 0), ('4khdhub', 1)):
                for slowly in (False, True):      # the play itself, and while the sheet is open
                    fi.begin(dict(file, site=site), self.home, slowly=slowly)
                self.assertEqual(len(asked), 2 * count, site)

    def test_only_a_file_that_gains_by_it(self):
        host = self.host()
        for more in ({'index_at': 0}, {'index_at': len(FILM) - 1000}, {'size': AT + fi.MOST + 1}, {'url': 'https://111477.example/a.mp4'}, {'url': 'plugin://x'}, {'headers': {'Cookie': 'a'}}, {'size': None}):
            with self.subTest(more):
                self.assertEqual(fi.begin(self.file(host, **more), self.home), '')
        self.assertEqual(fi.begin(self.file(host, site='111477'), self.home), '')      # its films have addresses without its name
        with mock.patch.object(fi, '_call') as call:      # still being checked: no site is named, the address says enough
            for link in ('https://a-712b.bg02.workers.dev/x/Film.mp4', 'https://p.111477.xyz/x/Film.mp4'):
                self.assertEqual(fi.begin(dict(self.file(host), url=link), self.home), '')
            call.assert_not_called()
            fi.begin(dict(self.file(host), url='https://cdn.example.com/x/Film.mp4'), self.home)
            call.assert_called()
        self.assertEqual(fi.begin(None, self.home), '')
        self.assertEqual(fi.begin(self.file(host), Home()), '')      # no server: a phone, or Kodi has just started
        self.assertEqual((host.asked, self.door.films), ([], {}))

    def test_nobody_else_gets_in(self):
        address = fi.begin(self.file(self.host()), self.home).partition('|')[0]
        self.assertEqual(get(address.replace(self.door.secret, 'x' * 24), 0)[0], 404)
        self.assertEqual(self.door.server.server_address[0], '127.0.0.1')

    def test_the_sheet_begins_it_and_only_stream_lets_it_go_on(self):
        import hosted_open_page
        host = self.host(rate=100 * 1024)
        file = self.file(host, quality='1080p', name='Film 1080p', at=time.time())
        small = dict(file, url='https://other.example/small.mkv', quality='480p', name='Film 480p', index_at=0)
        hosted_open_page._put(self.home, 'movie:5', {'at': time.time(), 'files': [small, file]})
        self.assertEqual(hosted_open_page.first_choice(self.home, 'movie:5')['url'], host.url)
        self.assertIsNone(hosted_open_page.first_choice(self.home, 'movie:6'))
        self.assertIsNone(hosted_open_page.first_choice(self.home, 'movie:5', clock=lambda: time.time() + hosted_open_page.FRESH + 1))
        fi.at_the_sheet(lambda: hosted_open_page.first_choice(self.home, 'movie:5'), self.home)(False)      # closed, or Download
        self.assertTrue(self.film().closed)
        end = time.monotonic() + 20
        while host.live and time.monotonic() < end:
            time.sleep(.05)
        asked = len(host.asked)
        self.assertLess(asked, 3)      # it was far from done
        time.sleep(.3)
        self.assertEqual(len(host.asked), asked)
        done = fi.at_the_sheet(lambda: hosted_open_page.first_choice(self.home, 'movie:5'), self.home)
        while len(self.door.films) < 2 and time.monotonic() < end:
            time.sleep(.02)
        done(True)
        self.assertFalse(self.film().closed)
        self.assertIn(self.film(), [self.door.film(urllib.parse.urlsplit(fi.begin(file, self.home)).path)])      # the tap on Stream finds the same reader
        fi.at_the_sheet(lambda: None, self.home)(False)
        fi.at_the_sheet(lambda: 1 / 0, self.home)(False)

    def test_another_film_ends_a_reader_that_is_not_done(self):
        host = self.host(rate=100 * 1024)
        fi.begin(self.file(host), self.home)
        first = self.film()
        fi.begin(self.file(host, url=host.url + '?2'), self.home)
        self.assertTrue(first.closed)
        self.assertFalse(self.film().closed)

    def test_the_films_own_address_is_known_behind_it(self):
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        self.assertEqual(remote_media.original(address, self.home), host.url)
        self.assertEqual(remote_media.original(address, Home()), address)

    def test_its_own_address_is_kept_for_the_next_play(self):
        """Laptop, 2026-12-31: a film that came through here kept no link, so each Play of it searched again and asked the free host once more."""
        import importlib.util
        import portrait
        spec = importlib.util.spec_from_file_location('ios_continue', str(shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_continue.py'))
        ios_continue = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ios_continue)
        host = self.host()
        address = fi.begin(self.file(host), self.home)
        player = types.SimpleNamespace(getPlayingFile=lambda: address)
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda _: self.home)}), mock.patch('os.name', 'nt'):
            link = portrait.playing_link(player)
            self.assertEqual(link, host.url + '|Referer=https%3A%2F%2Fpage.example%2Fa%20b&User-Agent=Mozilla%2F5.0%20made%20up')
            self.assertIn('/film-index/', fi.MARK)
            entry = {'player': 'own'}
            ios_continue._moved(entry, 12, 5000, lambda: 7, link.replace('http://127.0.0.1', 'https://files.example'), '')
            self.assertTrue(entry['stream']['url'].startswith('https://files.example'))
            self.home.p.clear()      # the service does not answer: nothing is kept, as before
            self.assertEqual(portrait.playing_link(player), address)
            ios_continue._moved(entry, 13, 5000, lambda: 8, address, '')
            self.assertTrue(entry['stream']['url'].startswith('https://files.example'))

    def test_a_film_that_hangs_is_cut_at_both_ends(self):
        import stuck_close
        self.assertEqual(stuck_close.INDEX, fi.MARK)
        address = fi.begin(self.file(self.host()), self.home)
        self.film().settled(20)
        self.film().direct = 'https://real.example/f.mp4'
        now, state, cuts = [0.0], {'on': True, 'answers': True}, []
        with mock.patch.object(fi, 'DOORS', [self.door]):
            watch = stuck_close.Watch(lambda: (state['on'], address if state['on'] else ''), lambda: state['answers'], lambda known, every: cuts.append((set(known), every)) or 1,
                                      find=lambda host: {'198.51.100.7'} if host == 'real.example' else set(), clock=lambda: now[0], side=lambda work: work())
            watch.look()
            state.update(on=False, answers=False)
            watch.look()
            now[0] = stuck_close.STUCK + .1
            watch.look()
        self.assertEqual(cuts, [({'198.51.100.7', '127.0.0.1:%d' % self.door.server.server_address[1]}, False)])
        self.assertEqual(stuck_close.beyond('http://127.0.0.1:5/other'), '')
        self.assertEqual(stuck_close.beyond(address), '')      # that Kodi's server is gone

    def test_the_worker_ends_with_kodi(self):
        home, turns = Home(), []
        monitor = types.SimpleNamespace(waitForAbort=lambda s: turns.append(home.getProperty(fi.PROPERTY)) or len(turns) > 2)
        fi.run(monitor, home, self.said.append)
        self.assertTrue(turns[0].startswith('http://127.0.0.1:'))
        self.assertEqual(home.p, {})


class Front(Rig):
    """Laptop, 2026-12-31: 28 s to the picture, 21 of them for 4 MB of index at the FRONT of the file over one slow connection."""
    def leads(self, **how):
        host = self.host(film=LEADS, **how)
        return host, {'url': host.url, 'size': len(LEADS), 'index_to': TO, 'type': 'video/mp4', 'headers': {'User-Agent': AGENT}}

    def test_it_comes_over_four_connections_and_the_film_goes_on_behind_it(self):
        host, file = self.leads(rate=300 * 1024)
        began = time.monotonic()
        address = fi.begin(file, self.home)
        self.assertEqual(get(address, 0, most=TO)[2], LEADS[:TO])
        took = time.monotonic() - began
        self.assertEqual(host.most, 4)
        self.assertLess(took, 3)      # one connection: 3.4 s and more
        self.assertEqual(sum(one[1] - one[0] + 1 for one in host.asked), TO + fi.BEHIND)      # nothing twice
        end = time.monotonic() + 5
        while not self.said and time.monotonic() < end:
            time.sleep(.02)
        self.assertIn('1.0 MB', self.said[0])
        self.assertIn('at the front', self.said[0])

    def test_kodi_reads_on_without_an_end_in_between(self):
        """An early end would be the end of the film for Kodi when it has nothing in hand: the same connection gives all of it. After a jump the film's own server does."""
        host, file = self.leads()
        address = fi.begin(file, self.home)
        status, headers, body = get(address, 0)
        self.assertEqual((status, headers['Content-Range'], body), (206, 'bytes 0-%d/%d' % (len(LEADS) - 1, len(LEADS)), LEADS))
        self.assertEqual(len(host.asked), 5)
        self.assertEqual(host.asked[-1][0], TO + fi.BEHIND)
        self.assertEqual(get(address, 3000000)[0], 302)

    def test_a_host_that_allows_one_connection_gives_the_film_all_the_same(self):
        host, file = self.leads(rate=3 << 20, refuse=lambda asked: 503 if host.live > 1 else 0)
        address = fi.begin(file, self.home)
        self.assertEqual(get(address, 0)[2], LEADS)

    def test_a_host_that_gives_nothing_is_asked_once_and_kodi_goes_there_itself(self):
        host, file = self.leads(refuse=lambda asked: 429)
        address = fi.begin(file, self.home)
        self.film().settled(20)
        self.assertEqual(len(host.asked), 1)
        self.assertEqual(get(address, 0)[0], 302)
        self.assertEqual(len(host.asked), 1)

    def test_a_connection_that_breaks_does_not_end_the_film(self):
        host, file = self.leads(cut=lambda asked: asked[0] + 50000 if 0 < asked[0] < TO // 2 and len(host.asked) < 5 else asked[1] + 1)
        address = fi.begin(file, self.home)
        self.assertEqual(get(address, 0)[2], LEADS)

    def test_while_the_film_is_looked_at_it_begins_with_one(self):
        gate = threading.Event()
        host, file = self.leads(refuse=lambda asked: 0 if asked[0] or gate.wait(20) else 500)
        fi.begin(file, self.home, slowly=True)
        time.sleep(.3)
        self.assertEqual(len(host.asked), 1)
        gate.set()
        self.film().settled(20)
        self.assertEqual(len(host.asked), 4)

    def test_only_a_file_that_gains_by_it(self):
        host, file = self.leads()
        for more in ({'index_to': 1000}, {'index_to': fi.MOST + 1, 'size': 5 << 30}, {'size': fi.PASSED + 1}, {'index_to': len(LEADS)}, {'url': 'https://111477.example/a.mp4'}, {'size': None}, {'index_to': None}):
            with self.subTest(more):
                self.assertEqual(fi.begin(dict(file, **more), self.home), '')
        self.assertEqual(host.asked, [])


class Known(unittest.TestCase):
    def test_an_index_at_the_front_is_known_by_the_same_bytes(self):
        self.assertEqual(hosted_length.index_of(LEADS[:16384], len(LEADS)), {'index_to': TO})
        self.assertEqual(hosted_length.index_of(FILM[:16384], len(FILM)), {'index_at': AT})
        for head, size in ((LEADS[:16384], TO), (b'\x1a\x45\xdf\xa3' + bytes(99), 9999), (FTYP, 9999), (b'', 9999), (FTYP + bytes(99), 9999)):
            self.assertEqual(hosted_length.index_of(head, size), {})
        self.assertEqual(hosted_sources.checked({'url': 'u', 'index_to': 7, 'x': 1}), {'url': 'u', 'index_to': 7})
        shelf = hosted_shelf.Shelf()
        shelf.offer('look', {'url': 'u', 'quality': '720p', 'size': 1, 'index_to': 7, 'headers': {'Referer': 'r'}})
        self.assertEqual((shelf.boxes()['720p']['index_to'], shelf.boxes()['720p']['headers']), (7, {'Referer': 'r'}))

    def test_the_first_bytes_say_where_the_index_is(self):
        at = hosted_length.index_at
        self.assertEqual(at(FILM[:16384], len(FILM)), AT)
        big = FTYP + struct.pack('>I4sQ', 1, b'mdat', 5 << 30) + bytes(99)
        self.assertEqual(at(big, 6 << 30), 32 + (5 << 30))
        for head, size in ((FTYP + struct.pack('>I4s', 900, b'moov') + big[32:], 6 << 30), (big, 5 << 30), (FTYP + struct.pack('>I4s', 0, b'mdat') + bytes(99), 6 << 30), (b'\x1a\x45\xdf\xa3' + bytes(99), 9999),
                           (FTYP, 9999), (b'', 9999), (FTYP + bytes(99), 9999)):
            self.assertEqual(at(head, size), 0)

    def test_it_travels_with_the_checked_file(self):
        self.assertEqual(hosted_sources.checked({'url': 'u', 'index_at': 7, 'x': 1}), {'url': 'u', 'index_at': 7})
        shelf, size = hosted_shelf.Shelf(), 3477407424 + 2772001
        shelf.offer('look', {'url': 'u', 'quality': '720p', 'size': size / hosted_shelf.GIB, 'index_at': 7, 'headers': {'Referer': 'r'}, 'type': 'video/mp4'})
        box = shelf.boxes()['720p']
        self.assertEqual((int(box['size']), box['index_at'], box['headers'], box['type']), (size, 7, {'Referer': 'r'}, 'video/mp4'))
        shelf.offer('plain', {'url': 'v', 'quality': '1080p', 'size': 2, 'headers': {'a': 'b'}})
        self.assertNotIn('headers', shelf.boxes()['1080p'])


class Play(Rig):
    def hand_over(self, item, url):
        said, gui = [], types.SimpleNamespace(Window=lambda _: self.home)
        with mock.patch.dict(sys.modules, {'xbmcgui': gui}), mock.patch.object(own_play._os_name, 'name', 'nt'):
            return own_play.open_hosted(types.SimpleNamespace(item=item, url=url), said.append), said

    def test_windows_hands_over_the_reader_for_such_a_film_and_the_link_for_any_other(self):
        host = self.host()
        file = self.file(host)
        link = host.url + '|Referer=x'
        address, said = self.hand_over({'checked': file}, link)
        self.assertIn(fi.MARK, address)
        self.assertTrue(any('fetched ahead' in line for line in said))
        said = self.hand_over({'checked': dict({k: v for k, v in file.items() if k != 'index_at'}, index_to=900000)}, link)[1]
        self.assertTrue(any('at the front of the file' in line for line in said), said)
        for item in ({'checked': dict(file, index_at=0)}, {'checked': dict(file, url='https://other.example/a')}, {}, {'checked': None}):
            self.assertEqual(self.hand_over(item, link)[0], link)


if __name__ == '__main__':
    unittest.main()
