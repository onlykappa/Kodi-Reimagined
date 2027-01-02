"""The quality card for P2P offers only what someone can send now (Sir, 2026-12-26). The count comes before the card, behind the gate, with a limit; what the card offers is what the
play itself would try (p2p_rules.startable). Fakes only: no Kodi, no network, no engine."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import os
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
sys.path.insert(0, str(LIB))
import dht_peers  # noqa: E402
import own_pipeline as op  # noqa: E402
import own_play  # noqa: E402
import p2p_offer  # noqa: E402
import p2p_rules  # noqa: E402
import p2p_switch  # noqa: E402
import source_contract  # noqa: E402
import stream_quality as q  # noqa: E402
import swarm_scan  # noqa: E402
import torrent_gate  # noqa: E402

FILM = {'media_type': 'movie', 'title': 'Example Film', 'year': 2024}
EPISODE = {'media_type': 'episode', 'title': 'Example Show', 'season': 1, 'episode': 2}
WINDOWS = unittest.skipUnless(os.name == 'nt', 'the P2P quality card is Windows only')


def row(letter, quality='1080p', name='Example.Film.2024', size=2, seeders=20):
    return {'torrent_hash': letter * 40, 'quality': quality, 'name': name, 'size': size, 'seeders': seeders}


class Scan(object):
    """The trackers: hash letter -> (seeders, leechers); a letter that is not there got no answer. `hold`: an event the answer waits for."""
    def __init__(self, counts, hold=None):
        self.counts, self.hold, self.asked = counts, hold, []

    def scan(self, rows, **more):
        self.asked.append([r['torrent_hash'][0] for r in rows])
        if self.hold:
            self.hold.wait(5)
        return {letter * 40: seen for letter, seen in self.counts.items()}

    apply = staticmethod(swarm_scan.apply)


class Dht(object):
    def __init__(self, people=None):
        self.people, self.asked = people or {}, []

    def __call__(self, hashes):
        self.asked.append([h[0] for h in hashes])
        return {h: self.people.get(h[0], 0) for h in hashes}


def count(rows, counts, people=None, request=FILM, may=lambda: True, limit=5, hold=None, cancel=None, **more):
    scan, dht = Scan(counts, hold), Dht(people)
    made = p2p_offer.counter(scan=scan, look=dht, may=may, limit=limit, **more)(rows, request, cancel)
    return made, scan, dht


def qualities(rows):
    return [c['key'] for c in q.model(rows) if c['found']]


@WINDOWS
class Offered(unittest.TestCase):
    def test_all_dead_offers_nothing(self):
        made, _scan, dht = count([row('a'), row('b', '720p')], {'a': (0, 0), 'b': (0, 0)})
        self.assertEqual(made.offered(), [])
        self.assertEqual(sorted(dht.asked[0]), ['a', 'b'])      # nobody on the trackers: the DHT is asked before it is called nobody

    def test_one_alive_offers_only_its_quality_with_its_count(self):
        made, _scan, _dht = count([row('a', '4k'), row('b'), row('c', '720p')], {'a': (0, 0), 'b': (0, 0), 'c': (12, 3)})
        offered = made.offered()
        self.assertEqual(qualities(offered), ['720p'])
        card = [c for c in q.model(offered) if c['found']][0]
        self.assertEqual((card['seeders'], card['tag']), ('12 seeders', 'BEST FIT'))

    def test_people_who_are_still_loading_it_are_not_senders(self):
        made, _scan, dht = count([row('a')], {'a': (0, 7)})
        self.assertEqual((made.offered(), dht.asked), ([], []))

    def test_the_dht_brings_a_quality_back_and_the_next_scan_does_not_take_it_away(self):
        rows = [row('a')]
        made, _scan, _dht = count(rows, {'a': (0, 0)}, people={'a': 6})
        self.assertEqual(qualities(made.offered()), ['1080p'])
        self.assertEqual(swarm_scan.apply(rows, {'a' * 40: (0, 0)}), (1, 0, 1))      # what the play does right after the pick
        self.assertFalse(rows[0]['dead'])

    def test_not_counted_is_offered_after_the_counted_ones(self):
        made, _scan, _dht = count([row('a', '4k'), row('b', '720p')], {'b': (8, 0)})
        cards = {c['key']: c for c in q.model(made.offered())}
        self.assertEqual((cards['4k']['found'], cards['4k']['seeders'], cards['4k']['tag']), (True, '', ''))
        self.assertEqual((cards['720p']['seeders'], cards['720p']['tag']), ('8 seeders', 'BEST FIT'))
        self.assertFalse(cards['1080p']['found'])

    def test_a_version_not_counted_is_not_shown_for_a_quality_that_has_a_sender(self):
        made, _scan, _dht = count([row('a'), row('b')], {'b': (8, 0)})
        self.assertEqual([r['torrent_hash'][0] for r in made.offered()], ['b'])

    def test_a_long_list_of_one_quality_does_not_take_all_the_places(self):
        rows = [row('%x' % (n % 10), '4k') for n in range(30)] + [row('f', '720p')]
        _made, scan, _dht = count(rows, {})
        self.assertEqual(scan.asked[0][1], 'f')


PACK = 'Example.Show.S01.1080p.x265'
ONE = 'Example.Show.S01E02.1080p.WEB'


@WINDOWS
class Packs(unittest.TestCase):
    def shown(self, rows, counts, **more):
        return qualities(count(rows, counts, request=EPISODE, **more)[0].offered())

    def test_only_a_pack_is_alive(self):
        self.assertEqual(self.shown([row('a', name=ONE), row('b', name=PACK, size=6e9)], {'a': (0, 0), 'b': (3, 1)}), ['1080p'])

    def test_a_pack_of_another_season_does_not_count(self):
        self.assertEqual(self.shown([row('a', name=ONE), row('b', name='Example.Show.S02.1080p', size=6e9)], {'a': (0, 0), 'b': (90, 1)}), [])

    def test_a_download_never_counts_a_pack(self):
        self.assertEqual(self.shown([row('a', name=ONE), row('b', name=PACK, size=6e9)], {'a': (0, 0), 'b': (90, 1)}, with_packs=False), [])


@WINDOWS
class SameRule(unittest.TestCase):
    """Whatever the card offers, the play has it to try at once; and the play tries it first."""
    def first_try(self, rows, request):
        tried = []

        class Stop(Exception):
            pass

        def stream(candidate, *a, **k):
            tried.append(candidate['torrent_hash'][0])
            raise Stop()
        home = types.SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda *a: None, getProperty=lambda k: '')
        with mock.patch.object(p2p_rules.direct_stream, 'stream', stream):
            try:
                p2p_rules.stream_best(rows, request, None, home, lambda: None, together=lambda group, **k: (None, [], True))
            except Stop:
                pass
            except source_contract.Outcome as outcome:
                return outcome.kind
        return tried[0]

    def test_a_small_pack_beside_dead_versions(self):
        rows = [row('a', name=ONE), row('b', name=PACK, size=6e9)]
        made, _s, _d = count(rows, {'a': (0, 0), 'b': (3, 1)}, request=EPISODE)
        self.assertEqual((qualities(made.offered()), self.first_try(rows, EPISODE)), (['1080p'], 'b'))

    def test_a_small_pack_with_a_sender_beside_a_version_that_was_not_counted(self):
        rows = [row('a', name=ONE), row('b', name=PACK, size=6e9)]
        made, _s, _d = count(rows, {'b': (3, 1)}, request=EPISODE)
        self.assertEqual(([r['torrent_hash'][0] for r in made.offered()], self.first_try(rows, EPISODE)), (['b'], 'b'))

    def test_only_a_pack_and_it_was_not_counted(self):
        rows = [row('b', name=PACK, size=6e9)]
        made, _s, _d = count(rows, {}, request=EPISODE)
        self.assertEqual((qualities(made.offered()), self.first_try(rows, EPISODE)), (['1080p'], 'b'))

    def test_a_version_at_rest_is_not_kept_out_by_dead_ones(self):
        health = types.SimpleNamespace(state=lambda key: 'cooldown' if key.endswith('b' * 40) else 'unknown')
        rows = [row('a'), row('b')]
        made, _s, _d = count(rows, {'a': (0, 0), 'b': (9, 1)}, health=health)
        self.assertEqual([r['torrent_hash'][0] for r in made.offered()], ['b'])
        self.assertIs(p2p_rules.startable(rows, FILM, health=health)[0][0], rows[1])

    def test_one_lonely_seeder_is_no_try_for_the_play_and_no_offer_on_the_card(self):
        rows = [row('a')]
        made, _s, _d = count(rows, {'a': (1, 0)})
        self.assertEqual((made.offered(), self.first_try(rows, FILM)), ([], source_contract.EMPTY))

    def test_card_and_play_use_one_function(self):
        for name in ('p2p_offer.py', 'p2p_rules.py'):
            tree = ast.parse((LIB / name).read_text(encoding='utf-8'), feature_version=(3, 8))
            called = [getattr(n.func, 'attr', getattr(n.func, 'id', '')) for n in ast.walk(tree) if isinstance(n, ast.Call)]
            self.assertIn('startable', called, name)


@WINDOWS
class Gate(unittest.TestCase):
    def test_a_closed_gate_asks_nobody(self):
        made, scan, dht = count([row('a')], {'a': (9, 0)}, may=lambda: False)
        self.assertEqual((scan.asked, dht.asked), ([], []))
        self.assertEqual((q.model(made.offered())[1]['found'], q.model(made.offered())[1]['seeders']), (True, ''))

    def test_the_gate_closing_during_the_count_stops_the_second_question(self):
        answers = [True, False]
        _made, scan, dht = count([row('a')], {'a': (0, 0)}, may=lambda: answers.pop(0))
        self.assertEqual((len(scan.asked), dht.asked), (1, []))

    def test_without_a_given_gate_the_real_one_decides_and_no_socket_is_made(self):
        for is_on, green in ((False, 'vpn'), (True, '')):
            with mock.patch.object(torrent_gate, 'needed', lambda profile=None: True), mock.patch.object(torrent_gate, 'green', lambda profile=None: green if is_on else ''), \
                    mock.patch('socket.socket', side_effect=AssertionError('a socket was made')), mock.patch('socket.gethostbyname', side_effect=AssertionError('a name was looked up')), \
                    mock.patch.object(swarm_scan, 'scan', side_effect=AssertionError('asked')), mock.patch.object(dht_peers, 'look', side_effect=AssertionError('asked')):
                made = p2p_offer.counter(limit=5)([row('a')], FILM, None)
            self.assertTrue(made.whole)
            self.assertIsNone(p2p_offer.senders(made.ranked[0]))


@WINDOWS
class Waiting(unittest.TestCase):
    def test_a_late_count_leaves_the_card_unknown_then_corrects_it(self):
        hold, told, came = threading.Event(), [], threading.Event()
        began = time.monotonic()
        made, _scan, _dht = count([row('a'), row('b', '720p')], {'a': (0, 0), 'b': (7, 0)}, limit=0.2, hold=hold)
        self.assertLess(time.monotonic() - began, 2)
        offered = made.offered()
        self.assertEqual(qualities(offered), ['1080p', '720p'])
        self.assertTrue(all(p2p_offer.senders(r) is None for r in offered))
        offered.later(lambda rows: (told.append(rows), came.set()))
        hold.set()
        self.assertTrue(came.wait(5))
        self.assertEqual(qualities(told[0]), ['720p'])
        self.assertEqual(q.seeders_text(told[0][0])[0], '7 seeders')

    def test_a_cancel_ends_the_wait_and_asks_nobody_else(self):
        hold, stop = threading.Event(), threading.Event()
        threading.Timer(0.2, stop.set).start()
        began = time.monotonic()
        rows = [row('a')]
        made, _scan, dht = count(rows, {'a': (0, 0)}, cancel=stop.is_set, hold=hold)
        self.assertLess(time.monotonic() - began, 2)
        hold.set()
        self.assertTrue(made.done.wait(5))
        self.assertEqual((dht.asked, 'live' in rows[0]), ([], False))

    def test_the_limit_is_eight_seconds(self):
        now = [0.0]
        made = p2p_offer.Count([], FILM, clock=lambda: now[0])
        self.assertFalse(made.wait(pause=lambda s: now.__setitem__(0, now[0] + s)))
        self.assertLess(now[0], 8.2)


@WINDOWS
class Pipeline(unittest.TestCase):
    def play(self, rows, counts, answer='1080p', cancel=None, **more):
        asked, lines = [], []

        def choose(shown):
            asked.append(shown)
            return answer(shown) if callable(answer) else answer
        with mock.patch.object(p2p_switch, 'peers', lambda profile=None: True):
            result = op.run(FILM, None, [], '', None, cancel=cancel, choose=choose, saved=rows,
                            count=p2p_offer.counter(scan=Scan(counts, more.get('hold')), look=Dht(), may=lambda: True, limit=more.get('limit', 5), say=lines.append))
        return result, asked, lines

    def test_nobody_ends_as_nothing_found_without_a_question(self):
        result, asked, _lines = self.play([row('a'), row('b', '720p')], {'a': (0, 0), 'b': (0, 0)})
        self.assertEqual((result.kind, result.why, asked), (op.NONE, 'no_peers', []))

    def test_the_card_is_asked_only_about_what_can_be_sent_and_the_pick_goes_on(self):
        result, asked, lines = self.play([row('a', '4k'), row('b'), row('c')], {'a': (0, 0), 'b': (0, 0), 'c': (9, 0)})
        self.assertEqual((qualities(asked[0]), result.kind, lines), (['1080p'], op.NO_SERVICE, ['Checking who can send it']))
        self.assertEqual(sorted(r['torrent_hash'][0] for r in result.candidates), ['b', 'c'])      # every version of the picked quality, as before

    def test_a_cancel_while_counting_asks_nothing(self):
        hold = threading.Event()
        result, asked, _lines = self.play([row('a')], {'a': (9, 0)}, cancel=lambda: True, hold=hold)
        hold.set()
        self.assertEqual((result.kind, asked), (op.CANCELED, []))

    def test_a_late_nobody_ends_the_question(self):
        hold = threading.Event()

        def answer(shown):
            card = types.SimpleNamespace(fill=lambda *a: None, state={}, refresh=lambda cards: None, said=threading.Event())
            card.nobody = card.said.set
            card.open = lambda: None
            card.wait = lambda: (hold.set(), op.NOBODY if card.said.wait(5) else None)[1]
            with mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')), mock.patch.object(own_play, 'art_later', lambda *a: None):
                choose, _closer, state = own_play.make_chooser({'title': 'T'}, None, {}, sheet_factory=lambda *a, **k: card, visible=lambda c: False)
                state['begin']()
                return choose(shown)
        result, _asked, _lines = self.play([row('a')], {'a': (0, 0)}, answer=answer, limit=0.1, hold=hold)
        self.assertEqual((result.kind, result.why), (op.NONE, 'no_peers'))

    def test_a_count_that_breaks_leaves_the_card_as_it_was(self):
        with mock.patch.object(p2p_offer.Count, 'start', side_effect=RuntimeError('no thread')):
            _result, asked, _lines = self.play([row('a')], {})
        self.assertEqual(qualities(asked[0]), ['1080p'])

    def test_with_a_debrid_service_nothing_is_counted(self):
        service = types.SimpleNamespace(name='alldebrid', check=lambda hashes: {})
        counted = []
        op.run(FILM, None, [service], 'k', lambda *a, **k: 'https://x.invalid/f', choose=lambda rows: op.CANCEL, saved=[dict(row('a'), cache=op.CACHED)], count=lambda *a: counted.append(1))
        self.assertEqual(counted, [])

    def test_the_real_play_counts_on_windows_only(self):
        self.assertIsNone(own_play.default_count({'windows': False}, {}, None))
        self.assertIsNotNone(own_play.default_count({'windows': True}, {}, None))


class Sheet(unittest.TestCase):
    def sheet(self, **state):
        sheet = q.Sheet.__new__(q.Sheet)
        sheet.state = dict({'answer': None, 'tapped': None}, **state)
        sheet.nobody()
        return sheet.state['answer']

    def test_nobody_never_overrules_a_tap(self):
        self.assertEqual((self.sheet(), self.sheet(tapped='720p')), (op.NOBODY, None))


@WINDOWS
class Download(unittest.TestCase):
    """The download card from peers: the same count, without packs."""
    def start(self, counts, answer='1080p'):
        import peer_download
        asked, told, started = [], [], []
        rows = [row('a', '4k'), row('b'), row('c')]

        def choose(shown):
            asked.append(shown)
            return answer
        deps = {'chooser': (choose, lambda: None, {'sheet': None}), 'request': FILM, 'closed': False, 'ok': lambda *a: told.append(a[1]), 'notice': lambda *a: None,
                'count': p2p_offer.counter(scan=Scan(counts), look=Dht(), may=lambda: True, with_packs=False)}
        import hosted_download
        import own_download
        # P2P is on: the peers are asked first, a free hosted file only after them (test_hosted_download.py has the order itself)
        with mock.patch.object(hosted_download, 'first', lambda *a: False), mock.patch.object(hosted_download, 'start', lambda *a: False), \
                mock.patch.object(own_download, '_closed', lambda d, pool: False), mock.patch.object(own_download, 'survey', lambda *a, **k: (rows, '')), \
                mock.patch.object(own_download, '_search', lambda d: None), mock.patch.object(peer_download, '_download', lambda order, *a: (started.append(order[0]['torrent_hash'][0]), ('canceled', ''))[1]):
            peer_download.start_one({'type': 'movie', 'title': 'T'}, deps)
        return asked, told, started

    def test_nobody_says_so_and_starts_nothing(self):
        self.assertEqual(self.start(dict.fromkeys('abc', (0, 0))), ([], ['Nobody is sharing this title right now'], []))

    def test_the_picked_quality_starts_with_a_version_that_has_a_sender(self):
        asked, _told, started = self.start({'a': (0, 0), 'b': (0, 0), 'c': (5, 0)})
        self.assertEqual((qualities(asked[0]), started), (['1080p'], ['c']))


if __name__ == '__main__':
    unittest.main()
