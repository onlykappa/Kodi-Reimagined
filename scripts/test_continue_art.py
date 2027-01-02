import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
"""Continue Watching shows all its cards at once on a PC and gets the pictures it lacks afterwards; a phone asks in the listing as before. TMDb is a function here: nothing goes out."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import continue_art  # noqa: E402
import source_match  # noqa: E402

spec = importlib.util.spec_from_file_location('ios_continue', str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_continue.py'))
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)
DETAILS = json.dumps({'id': 1, 'title': 'Film', 'name': 'Show', 'poster_path': '/p.jpg', 'backdrop_path': '/b.jpg'})


def film(number, **more):
    return dict({'kind': 'movie', 'title': 'Made Up %d' % number, 'year': '2001', 'tmdb_id': str(900 + number), 'position': 60, 'total': 6000, 'played': 1000 - number}, **more)


class Home(dict):
    def getProperty(self, name):
        return self.get(name, '')

    def setProperty(self, name, value):
        self[name] = value

    def clearProperty(self, name):
        self.pop(name, None)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.root), True)
        lib = self.root / 'xbmc/addons/service.kodi.ios.bootstrap/resources/lib'
        lib.mkdir(parents=True)
        for name in ('drivelibrary.py', 'reimagined_words.py'):
            shutil.copy(str(shared_files.LIB / name), str(lib))
        self.vfs = types.SimpleNamespace(translatePath=lambda text: str(self.root / text.replace('special://', '')))
        self.home, self.asked = Home(), []
        for patch in (mock.patch.object(source_match, 'tmdb_key', lambda *a, **k: 'made-up'), mock.patch.object(sys, 'path', list(sys.path))):
            patch.start()
            self.addCleanup(patch.stop)

    def silent(self, url):
        self.asked.append(url)
        raise OSError('made up: no answer')

    def answers(self, url):
        self.asked.append(url)
        return DETAILS

    def unknown(self, url):
        self.asked.append(url)
        raise urllib.error.HTTPError(url, 404, 'made up', {}, None)


class Listing(Base):
    def listed(self, cards, system):
        """directory() itself with a made-up Kodi. -> the titles handed over, in order."""
        handed = []

        class Item:
            def __init__(self, label='', offscreen=True):
                self.label, self.art = label, {}

            def setArt(self, art):
                self.art = art

            def getVideoInfoTag(self):
                return mock.MagicMock()

            def setProperty(self, *_):
                pass

            def addContextMenuItems(self, _):
                pass
        plugin = types.SimpleNamespace(addDirectoryItem=lambda handle, path, item, isFolder: handed.append((item.label, bool(item.art))), setContent=mock.Mock(),
                                       setPluginCategory=mock.Mock(), endOfDirectory=lambda handle: self.home.setProperty('asked before the end', str(len(self.asked))))
        modules = {'xbmc': types.SimpleNamespace(executeJSONRPC=lambda _: '{}'), 'xbmcgui': types.SimpleNamespace(ListItem=Item, Window=lambda _: self.home), 'xbmcplugin': plugin, 'xbmcvfs': self.vfs}
        data = {'items': {str(n): card for n, card in enumerate(cards)}}
        with mock.patch.dict(sys.modules, modules), mock.patch.object(store, 'load', lambda read: data), mock.patch.object(store, 'files', lambda vfs: (None, None)), \
                mock.patch.object(store, 'os', types.SimpleNamespace(name=system, path=os.path)), mock.patch('urllib.request.urlopen', lambda request, timeout=0: self.silent(request.full_url)):
            store.directory(1, 'all')
        return handed

    def test_a_pc_hands_over_every_card_at_once_and_asks_nobody(self):
        cards = [film(n) for n in range(5)] + [film(5, art={'poster': 'p.jpg'})]
        handed = self.listed(cards, 'nt')
        self.assertEqual(handed, [('Made Up %d' % n, n == 5) for n in range(6)])
        self.assertEqual(self.asked, [])
        self.assertEqual(self.home[store.LISTED], '6')
        self.assertEqual([card['title'] for card in json.loads(self.home[store.MISSING])], ['Made Up %d' % n for n in range(5)])

    def test_a_row_with_all_its_pictures_leaves_no_note(self):
        self.listed([film(1, art={'poster': 'p.jpg'})], 'nt')
        self.assertNotIn(store.MISSING, self.home)

    def test_a_phone_asks_in_the_listing_as_before(self):
        handed = self.listed([film(n) for n in range(5)], 'posix')
        self.assertEqual(len(handed), 5)
        self.assertEqual(len(self.asked), store.NET_FILLS)
        self.assertEqual(self.home['asked before the end'], str(store.NET_FILLS))
        self.assertNotIn(store.MISSING, self.home)


class LookUp(Base):
    def look(self, entry, fetch):
        return continue_art.look_up(store, self.vfs, entry, fetch)

    def test_found_once_and_the_next_listing_has_it(self):
        self.assertEqual(self.look(film(1), self.answers), 'found')
        missing = []
        card = store.filler(self.vfs, missing=missing)(film(1))
        self.assertEqual(missing, [])
        self.assertTrue(card['art']['poster'].endswith('/p.jpg'))
        show = {'kind': 'episode', 'title': 'Pilot', 'tvshowtitle': 'Show', 'season': '1', 'episode': '1', 'tmdb_id': '5'}
        self.assertEqual(self.look(show, self.answers), 'found')

    def test_no_answer_and_not_known_are_two_things(self):
        self.assertEqual(self.look(film(1), self.silent), 'no answer')
        self.assertEqual(self.look(film(1), self.unknown), 'nothing')

    def test_a_downloaded_file_by_its_name_is_asked_again_when_its_day_is_over(self):
        entry = {'kind': 'movie', 'title': 'Made.Up.2001.mkv'}
        empty = lambda url: self.asked.append(url) or json.dumps({'results': []})
        self.assertEqual(self.look(entry, empty), 'nothing')
        before = len(self.asked)
        self.assertEqual(self.look(entry, empty), 'nothing')
        self.assertGreater(len(self.asked), before)


class Rounds(unittest.TestCase):
    def test_a_title_without_an_answer_ends_the_round_for_ten_minutes(self):
        asked, tried = [], {}
        ask = lambda entry: asked.append(entry) or 'no answer'
        self.assertEqual(continue_art.round_of([film(n) for n in range(5)], tried, ask, lambda: 1000), 0)
        self.assertEqual(len(asked), 1)
        continue_art.round_of([film(n) for n in range(5)], tried, ask, lambda: 1000 + continue_art.NO_ANSWER - 1)
        self.assertEqual(len(asked), 1)
        continue_art.round_of([film(n) for n in range(5)], tried, ask, lambda: 1000 + continue_art.NO_ANSWER)
        self.assertEqual(len(asked), 2)

    def test_an_unknown_title_rests_a_day_and_the_others_are_asked(self):
        asked, tried = [], {}
        ask = lambda entry: asked.append(entry['title']) or ('nothing' if entry['title'].endswith('0') else 'found')
        self.assertEqual(continue_art.round_of([film(0), film(1)], tried, ask, lambda: 0), 1)
        continue_art.round_of([film(0)], tried, ask, lambda: continue_art.NOT_FOUND - 1)
        self.assertEqual(asked, ['Made Up 0', 'Made Up 1'])

    def test_it_is_kept_over_a_restart_and_old_ones_go(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'new', continue_art.FILE)
            self.assertEqual(continue_art.read(path), {})
            continue_art.write(path, {'a': 50.0, 'b': 5.0}, 10)
            self.assertEqual(continue_art.read(path), {'a': 50.0})


class Worker(Base):
    def go(self, notes, seen=lambda rule, now: False, fetch=None, until=60):
        """Runs the worker. notes: {second: the listing's note}. -> the seconds at which the rows were told to load again."""
        clock, stamps = [0.0], []
        test = self

        class Gentle:
            def waitForAbort(self, seconds):
                clock[0] += seconds
                for when in [w for w in notes if w <= clock[0]]:
                    test.home.setProperty(store.MISSING, json.dumps(notes.pop(when)))
                if test.home.getProperty(store.STAMP) != (stamps[-1][1] if stamps else ''):
                    stamps.append((clock[0], test.home.getProperty(store.STAMP)))
                return clock[0] >= until
        kit = types.SimpleNamespace(home=self.home, gentle=Gentle(), state=str(self.root / 'state'), xbmc=None, xbmcvfs=self.vfs, log=lambda text: None,
                                    see=lambda rule: seen(rule, clock[0]), continue_store=lambda: (store, None, None))
        with mock.patch('tab_rows.home_rows', lambda xbmc: [5001, 15001]):
            continue_art.run(kit, fetch or self.answers, lambda: 5000 + clock[0])
        return [int(when) for when, _ in stamps]

    def test_one_refresh_for_all_that_was_found(self):
        self.assertEqual(len(self.go({1: [film(n) for n in range(4)]})), 1)
        self.assertEqual(len(self.asked), 4)
        self.assertNotIn(store.MISSING, self.home)

    def test_nothing_found_no_refresh_and_no_second_question(self):
        cards = [film(n) for n in range(4)]
        self.assertEqual(self.go({1: cards, 10: cards, 20: cards}, fetch=self.silent), [])
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.go({1: cards}, fetch=self.silent), [])      # and not after a restart either
        self.assertEqual(len(self.asked), 1)

    def test_the_ring_in_the_row_holds_the_refresh_back(self):
        refreshed = self.go({1: [film(1)]}, lambda rule, now: rule == 'Control.HasFocus(5001)' and now < 30)
        self.assertEqual(len(refreshed), 1)
        self.assertGreaterEqual(refreshed[0], 30)

    def test_a_film_that_opens_or_plays_holds_everything_back(self):
        when = []
        refreshed = self.go({1: [film(1)]}, lambda rule, now: when.append(len(self.asked)) or rule == 'Player.HasMedia' and now < 30)
        self.assertGreaterEqual(refreshed[0], 30)
        self.assertEqual(when[:10], [0] * 10)

    def test_without_a_note_kodi_is_asked_nothing(self):
        rules = []
        self.go({}, lambda rule, now: rules.append(rule))
        self.assertEqual(rules, [])


if __name__ == '__main__':
    unittest.main()
