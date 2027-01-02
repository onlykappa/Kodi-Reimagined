"""continue.json has one door (ios_continue.files): every page of Kodi and the service is a Python of its own in one process, so the read, the change and the save are done under one
lock that is a file; the file is written beside itself and swapped; the last good one is kept and read when the file is broken; a broken file is never replaced by an empty one."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import re
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
import shared_files  # noqa: E402
LIB = shared_files.LIB
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(WATCH / 'resources/lib'))
import file_lock                                     # noqa: E402
import simkl_sync                                    # noqa: E402


def own_copy():
    """The module as another Python has it: nothing in memory is shared, only the file."""
    spec = importlib.util.spec_from_file_location('ios_continue', str(WATCH / 'resources/lib/ios_continue.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def film(number, position=300, played=1000, **more):
    return dict({'kind': 'movie', 'tmdb_id': str(number), 'title': 'Film %d' % number, 'year': '2010', 'art': {}, 'position': position, 'total': 6000, 'played': played}, **more)


class Door(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.vfs = types.SimpleNamespace(translatePath=lambda p: str(self.home / p[len('special://'):]))
        self.m = own_copy()
        self.where = Path(self.vfs.translatePath(self.m.STORE))
        self.read, self.write = self.m.files(self.vfs)

    def seed(self, *films, **more):
        data = dict({'items': {self.m.key(f): f for f in films}}, **more)
        self.m.save(data, self.write)

    def items(self):
        return self.m.load(self.read)['items']


class Lock(Door):
    def test_many_pythons_write_at_once_and_nothing_is_lost(self):
        self.seed()
        def one(number):
            m = own_copy()
            read, write = m.files(self.vfs)
            for step in range(5):
                who = types.SimpleNamespace(tmdb_type='movie', tmdb_id=number * 10 + step, details=types.SimpleNamespace(infolabels={'title': 'x'}, art={}))
                m.record(who, read, write, choice='own')
        threads = [threading.Thread(target=one, args=(n,)) for n in range(1, 7)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(40)
        self.assertEqual(len(self.items()), 30)

    def test_a_save_does_not_wait_for_ever(self):
        """H18, 5: whoever holds the lock and hangs must not hold up the player or the end of Kodi."""
        self.seed(film(1), current='movie:1::')
        other = own_copy()
        other.WAIT = 0.3
        read, write = other.files(self.vfs)
        said = []
        def late():
            try:
                other.update(read, write, 900, 6000)
            except OSError as error:
                said.append(type(error).__name__)
        with self.write.__self__.alone():
            thread = threading.Thread(target=late, daemon=True)
            thread.start()
            thread.join(5)
            self.assertFalse(thread.is_alive())
        self.assertEqual((said, self.items()['movie:1::']['position']), (['TimeoutError'], 300))      # given up, and nothing written past the lock
        other.update(read, write, 900, 6000)
        self.assertEqual(self.items()['movie:1::']['position'], 900)

    def test_two_doors_in_one_thread_do_not_wait_for_each_other(self):
        """H18, 6."""
        self.seed(film(1))
        other = own_copy()
        other.WAIT = 2
        read, write = other.files(self.vfs)
        done = []
        def nested():
            with self.write.__self__.alone():
                with other.changing(read, write) as data:
                    data['items']['movie:1::']['position'] = 700
                done.append(1)
        thread = threading.Thread(target=nested, daemon=True)
        thread.start()
        thread.join(8)
        self.assertEqual((done, self.items()['movie:1::']['position']), ([1], 700))

    def test_a_save_waits_for_the_change_another_python_is_making(self):
        self.seed(film(1), film(2), current='movie:2::')
        other = own_copy()
        read, write = other.files(self.vfs)
        inside, go = threading.Event(), threading.Event()
        def slow():
            with other.changing(read, write) as data:
                inside.set()
                go.wait(5)
                data['items']['movie:1::']['position'] = 999
        thread = threading.Thread(target=slow)
        thread.start()
        inside.wait(5)
        second = threading.Thread(target=lambda: self.m.update(self.read, self.write, 777, 6000))
        second.start()
        second.join(.2)
        self.assertTrue(second.is_alive())
        go.set()
        thread.join(5)
        second.join(5)
        self.assertEqual([self.items()[k]['position'] for k in ('movie:1::', 'movie:2::')], [999, 777])

    def test_simkls_changes_go_through_it_too(self):
        self.seed(film(1), film(2), current='movie:2::')
        store = simkl_sync.ContinueStore(self.m, self.read, self.write)
        loaded, real = [], self.m.load
        def between(read):      # the player saves a place after the sync read the file
            data = real(read)
            if not loaded:
                loaded.append(1)
                self.other = threading.Thread(target=lambda: (lambda m: m.update(*m.files(self.vfs), 4000, 6000))(own_copy()))
                self.other.start()
                self.other.join(.2)
            return data
        with mock.patch.object(self.m, 'load', between):
            store.mark_watched([{'kind': 'movie', 'ids': {'tmdb': 1}, 'watched_at': '2026-12-01T10:00:00Z'}])
        self.other.join(5)
        self.assertEqual({k: v['position'] for k, v in self.items().items()}, {'movie:2::': 4000})

    def test_nothing_changed_writes_nothing(self):
        self.seed(film(1))
        before = self.where.stat().st_mtime_ns
        self.assertFalse(self.m.forget_choice(self.read, self.write, 'movie:9::'))
        with self.m.changing(self.read, self.write):
            pass
        self.assertEqual(self.where.stat().st_mtime_ns, before)

    def test_an_error_inside_saves_nothing_and_lets_go(self):
        self.seed(film(1))
        with self.assertRaises(ZeroDivisionError):
            with self.m.changing(self.read, self.write) as data:
                data['items'].clear()
                1 / 0
        self.assertEqual(len(self.items()), 1)
        with file_lock.exclusive(str(self.where) + '.lock', blocking=False):
            pass

    def test_plain_helpers_of_a_test_or_an_older_caller_still_work(self):
        text = {}
        read, write = (lambda p: text.get(p, '')), (lambda p, t: text.__setitem__(p, t))
        self.m.save({'items': {'movie:1::': film(1)}, 'current': 'movie:1::'}, write)
        self.m.update(read, write, 50, 100)
        self.assertEqual(self.m.load(read)['items']['movie:1::']['position'], 50)


class Broken(Door):
    def test_killed_in_the_middle_of_a_save_keeps_everything(self):
        self.seed(film(1), film(2), current='movie:1::')
        with mock.patch.object(file_lock, 'replace', side_effect=OSError('killed')):
            with self.assertRaises(OSError):
                self.m.update(self.read, self.write, 555, 6000)
        self.assertEqual(len(own_copy().load(self.m.files(self.vfs)[0])['items']), 2)

    def test_a_broken_file_is_read_from_the_last_good_one_and_repaired_by_the_next_save(self):
        for bad in ('', '{"items": {"movie:1::": {"kind"', '[]', '{"items": 5}', '\x00' * 200):
            with self.subTest(bad[:12]):
                self.seed(film(1), film(2), current='movie:1::')
                self.where.write_text(bad, encoding='utf-8')
                self.assertEqual(len(self.items()), 2)
                self.m.update(self.read, self.write, 555, 6000)
                kept = json.loads(self.where.read_text(encoding='utf-8'))['items']
                self.assertEqual((len(kept), kept['movie:1::']['position']), (2, 555))

    def test_both_broken_starts_anew_but_puts_the_broken_one_aside(self):
        self.seed(film(1))
        self.where.write_text('{"items": {"movie:1::', encoding='utf-8')
        Path(str(self.where) + '.last').write_text('', encoding='utf-8')
        self.assertEqual(self.items(), {})
        with self.m.changing(self.read, self.write) as data:
            data['items']['movie:2::'] = film(2)
        self.assertEqual(list(self.items()), ['movie:2::'])
        self.assertEqual(Path(str(self.where) + '.broken').read_text(encoding='utf-8'), '{"items": {"movie:1::')

    def test_a_file_that_cannot_be_read_now_is_not_written_over(self):
        self.seed(film(1), current='movie:1::')
        kept = self.where.read_bytes()
        real = open
        def busy(name, mode='r', *a, **k):
            if str(name) == str(self.where) and 'w' not in mode:
                raise PermissionError(13, 'in use')
            return real(name, mode, *a, **k)
        with mock.patch('builtins.open', busy), self.assertRaises(OSError):
            self.m.update(self.read, self.write, 555, 6000)
        self.assertEqual(self.where.read_bytes(), kept)

    def test_a_device_that_played_nothing_yet(self):
        self.assertEqual(self.items(), {})
        self.assertFalse(self.where.parent.exists())
        self.seed(film(1))
        self.assertEqual(len(self.items()), 1)


def _sources():
    """Our own Python files, without the flat copies the tests make of them (shared_files)."""
    return [path for path in (ROOT / 'migration').rglob('*.py') if not any(part.startswith(shared_files.FLAT) for part in path.parts)]


class Player(object):
    """What Kodi's player says: `now` = (file, position, length) or None."""
    now = None

    def isPlayingVideo(self):
        return self.now is not None

    def getPlayingFile(self):
        return self.now[0]

    def getTime(self):
        return self.now[1]

    def getTotalTime(self):
        return self.now[2]


class OneFilmIsNotTheOther(Door):
    """The next title is written down before the one on the screen has ended (Next Episode, another film from the menu): each keeps its own place (H18, 4)."""
    def setUp(self):
        Door.setUp(self)
        import portrait
        self.player, self.at, self.tv, self.ended = Player(), 1000.0, {}, []
        self.tick = portrait.progress_tracker(self.player, self.m, self.read, self.write, lambda: self.at, external=lambda: self.tv, on_stop=lambda entry: self.ended.append(entry['title']))

    def look(self, now, later=30):
        self.player.now = now
        self.at += later
        self.tick()

    def place(self, number):
        return self.items().get('movie:%d::' % number, {}).get('position')

    def start(self):
        self.seed(film(1), film(2, position=1200), current='movie:1::')
        self.look(('one', 300, 6000))
        self.look(('one', 3000, 6000))
        self.assertEqual(self.place(1), 3000)

    def test_the_first_plays_on_while_the_next_is_opening(self):
        self.start()
        self.m.follow(self.read, self.write, 'movie:2::')
        self.look(('one', 3100, 6000))
        self.assertEqual((self.place(1), self.place(2)), (3100, 1200))
        self.look(None)
        self.assertEqual((self.place(1), self.place(2)), (3100, 1200))
        self.look(('two', 1200, 6000))
        self.look(('two', 1500, 6000))
        self.assertEqual((self.place(1), self.place(2)), (3100, 1500))      # and the next one is followed

    def locked(self, name, times):
        """The store's `name` finds the file locked for `times` calls (another one holds it), then works."""
        real, left = getattr(self.m, name), [times]

        def busy(*a, **k):
            if left[0]:
                left[0] -= 1
                raise TimeoutError('locked')
            return real(*a, **k)
        return mock.patch.object(self.m, name, busy)

    def play_from_zero(self, *looks):
        """Film 1 has a place at 3651 s; it is opened and the picture begins at 0."""
        self.seed(film(1, position=3651), current='movie:1::')
        for now, later in looks:
            self.look(now, later)

    def named(self, plays, later=0, url='https://host/film.mkv', number=1):
        """Film `number` is named as own_play does it (the title, then the link); then the video `plays` begins, `later` seconds after."""
        import time
        self.seed()
        player = types.SimpleNamespace(tmdb_type='movie', tmdb_id=str(number), details=types.SimpleNamespace(infolabels={'title': 'Film'}, art={}))
        self.m.record(player, self.read, self.write, choice='own')
        link = json.dumps({'url': url, 'values': {'type': 'movie', 'tmdb': '1'}, 'handed': time.time()})
        window = types.SimpleNamespace(getProperty=lambda name: link if name == 'KodiIOS.Own.Link' else '')
        begin = time.time() + later
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda n: window)}), mock.patch.object(time, 'time', lambda: begin):
            self.look((plays, 900, 9000))
            self.look((plays, 1000, 9000))
            self.look(None)
        return self.place(number)

    def test_a_film_that_never_began_leaves_no_title_for_the_next_video(self):      # HOME PC, 2026-12-31: a film nobody had played said "3h 0m left"
        self.assertEqual(self.named('D:/films/other.mkv'), 0)
        self.assertEqual(self.named('https://trailers/one.mp4'), 0)
        self.assertNotIn('current', self.m.load(self.read))
        self.assertEqual(self.named('https://host/film.mkv', later=3600), 0)      # named an hour ago

    def test_the_film_that_was_named_is_followed(self):
        self.assertEqual(self.named('https://host/film.mkv|User-Agent=x'), 1000)
        self.assertEqual(self.named('https://host/film.mkv', later=300), 1000)      # a slow start
        self.assertEqual(self.named('http://127.0.0.1:8080/x'), 1000)      # our own cache, or peers
        self.assertEqual(self.named('D:/films/other.mkv', number=2), 1000)      # named by another way than the link: a downloaded copy

    def test_a_start_at_0_that_nobody_asked_for_keeps_the_place(self):      # tester, 2026-12-30: 3651 s became 15 s
        self.play_from_zero((('one', 0, 6000), 1), (('one', 11, 6000), 11), (('one', 25, 6000), 14), (('one', 70, 6000), 45), (None, 1))
        self.assertEqual(self.place(1), 3651)
        self.assertEqual(len(self.ended), 1)

    def test_a_picture_that_stays_at_0_never_takes_the_place(self):
        self.play_from_zero(*[(('one', 0, 6000), 30)] * 40, (None, 1))
        self.assertEqual(self.place(1), 3651)

    def test_it_counts_again_when_the_person_goes_somewhere(self):
        self.play_from_zero((('one', 0, 6000), 1), (('one', 25, 6000), 25), (('one', 1500, 6000), 10), (('one', 1530, 6000), 30), (None, 1))
        self.assertEqual(self.place(1), 1530)

    def test_it_counts_again_when_the_person_simply_watches(self):
        looks = [(('one', 0, 6000), 1)] + [(('one', n * 30, 6000), 30) for n in range(1, 12)]
        self.play_from_zero(*looks)
        self.assertEqual(self.place(1), 330)

    def test_a_start_that_was_asked_for_from_the_beginning_counts_at_once(self):
        import from_start
        asked = []
        with mock.patch.object(from_start, 'kodi_wants', lambda key, clear=False: asked.append((key, clear)) or key == 'movie:1::'):
            self.play_from_zero((('one', 0, 6000), 1), (('one', 25, 6000), 25), (None, 1))
        self.assertEqual(self.place(1), 25)
        self.assertEqual(asked, [('movie:1::', True)])

    def test_a_slow_jump_to_the_place_is_no_new_place(self):
        self.play_from_zero((('one', 0, 6000), 1), (('one', 3640, 6000), 8), (('one', 3700, 6000), 60), (None, 1))
        self.assertEqual(self.place(1), 3700)

    def test_a_locked_file_at_the_end_is_tried_again(self):
        for name in ('update', 'stopped'):
            self.start()
            self.at += 1
            self.player.now = ('one', 3300, 6000)
            self.tick()      # seen, too soon after the last save to be written
            with self.locked(name, 2):
                for _ in range(3):
                    self.look(None, 1)
            self.assertEqual(self.place(1), 3300, name)
            self.assertNotIn('current', json.loads(self.where.read_text(encoding='utf-8')), name)
            self.assertEqual(len(self.ended), 1, name)      # told once
            self.ended[:] = []

    def test_a_film_seen_to_its_end_leaves_the_row_after_a_locked_save(self):
        self.start()
        self.look(('one', 5990, 6000))
        with self.locked('update', 1):
            self.look(None, 1)
            self.look(None, 1)
        self.assertIsNone(self.place(1))

    def test_the_place_waits_through_the_start_of_the_next_film(self):
        self.start()
        self.at += 1
        self.player.now = ('one', 3300, 6000)
        self.tick()
        self.m.follow(self.read, self.write, 'movie:2::')
        with self.locked('update', 1):
            self.look(None, 1)
        self.look(('two', 1200, 6000), 1)
        self.assertEqual((self.place(1), self.place(2)), (3300, 1200))
        self.look(('two', 1500, 6000))
        self.assertEqual((self.place(1), self.place(2)), (3300, 1500))

    def test_the_same_film_started_again_is_not_ended_by_the_old_save(self):
        self.start()
        with self.locked('stopped', 1):
            self.look(None, 1)
        self.look(('one', 3000, 6000), 1)
        self.look(('one', 4000, 6000))
        self.look(None, 1)
        self.assertEqual(self.place(1), 4000)

    def test_the_end_of_one_does_not_finish_the_next(self):
        self.start()
        self.m.follow(self.read, self.write, 'movie:2::')
        self.look(('one', 5900, 6000))
        self.look(None)
        self.assertEqual((self.place(1), self.place(2)), (None, 1200))      # the first is seen, the second still waits at its place
        self.assertEqual(self.ended, ['Film 1'])

    def test_from_one_to_the_next_without_a_pause_in_between(self):
        self.start()
        self.look(('one', 5900, 6000))
        self.m.follow(self.read, self.write, 'movie:2::')
        self.look(('two', 1210, 6000))
        self.look(('two', 1300, 6000))
        self.look(('two', 1400, 6000))
        self.assertEqual((self.place(1), self.place(2), self.ended), (None, 1400, ['Film 1']))

    def test_a_fresh_link_of_the_same_film_goes_on(self):
        self.start()
        self.look(('one-again', 3200, 6000))
        self.assertEqual((self.place(1), self.ended), (3200, []))

    def test_a_channel_does_not_move_the_film_that_is_opening(self):
        self.seed(film(2, position=1200))
        self.look(('channel', 50, 6000))
        self.m.follow(self.read, self.write, 'movie:2::')
        self.look(('channel', 80, 6000))
        self.look(None)
        self.assertEqual(self.place(2), 1200)
        self.look(('two', 1200, 6000))
        self.look(('two', 1300, 6000))
        self.assertEqual(self.place(2), 1300)

    def test_the_next_one_on_the_tv(self):
        self.seed(film(1), film(2, position=1200), current='movie:1::')
        def tv(generation, position):
            self.tv = {'active': True, 'state': 1, 'sample_age_s': 0, 'generation': generation, 'position': position, 'duration': 6000, 'item_status': 1}
            self.look(None)
        tv(1, 300)
        tv(1, 3000)
        self.m.follow(self.read, self.write, 'movie:2::')
        tv(1, 3100)
        self.assertEqual((self.place(1), self.place(2)), (3100, 1200))
        tv(2, 1250)
        tv(2, 1300)
        tv(2, 1400)
        self.assertEqual((self.place(1), self.place(2)), (3100, 1400))


class TheRow(Door):
    def test_a_broken_file_does_not_empty_the_row(self):
        """H18: the row read the file by hand, past the door that knows the last good one."""
        self.seed(film(1))
        shown = []
        item = mock.MagicMock()
        fakes = {'xbmc': mock.MagicMock(executeJSONRPC=lambda text: '{}'), 'xbmcgui': mock.MagicMock(ListItem=lambda label='', **k: shown.append(label) or item), 'xbmcplugin': mock.MagicMock(),
                 'xbmcvfs': mock.MagicMock(translatePath=self.vfs.translatePath, exists=lambda path: Path(self.vfs.translatePath(path)).exists(),
                                           File=lambda path, *a: open(self.vfs.translatePath(path), encoding='utf-8'))}
        for broken in ('{"items": {"mov', None):
            del shown[:]
            if broken is None:
                self.where.unlink()
            else:
                self.where.write_text(broken, encoding='utf-8')
            with mock.patch.dict(sys.modules, fakes), mock.patch.object(self.m, 'filler', lambda vfs, missing=None: lambda entry: entry):
                self.m.directory(1, 'all')
            self.assertEqual(shown, ['Film 1'], broken)
            fakes['xbmcgui'].Window.return_value.setProperty.assert_called_with(self.m.LISTED, '1')      # Home may let the row in now (tab_rows.first_answer)


class Everyone(unittest.TestCase):
    """No code writes the file past the door. The list is empty and stays so."""
    LEFT = set()

    def test_every_writer_uses_the_door(self):
        seen = set()
        for path in _sources():
            text = path.read_text(encoding='utf-8', errors='replace')
            if not re.search(r'\bios_continue\b', text) or path.name == 'ios_continue.py':
                continue
            if re.search(r"File\(\s*(?:location|path|p)\s*,\s*'w'\)", text):
                for block in re.split(r'\n(?=\s*def )', text):
                    if re.search(r"def write\((?:location|path|p)\s*,\s*text\)", block):
                        seen.add(path.name)
        self.assertLessEqual(seen, self.LEFT)

    def test_nobody_loads_and_saves_by_hand(self):
        found = []
        for path in _sources():
            if path.name == 'ios_continue.py':
                continue
            if re.search(r'(?:ios_continue|self\.m|continue_module)\.save\(', path.read_text(encoding='utf-8', errors='replace')):
                found.append(path.name)
        self.assertEqual(found, [])


class Cards(unittest.TestCase):
    """One film, one card (H09, 10)."""
    def setUp(self):
        self.m = own_copy()

    def cards(self, data, library):
        return [(e['title'], e['position']) for e in self.m.entries(dict({'items': {}}, **data), library=library)]

    def library(self, **more):
        return dict({'kind': 'movie', 'title': 'Film 1', 'year': '2010', 'art': {}, 'position': 600, 'total': 6000, 'played': 2000, 'file': '/x/film.mkv', 'source': 'library'}, **more)

    def test_a_film_in_the_library_and_on_the_phone_is_one_card_at_the_newer_place(self):
        phone = {'items': {'movie:1::': film(1)}}
        self.assertEqual(self.cards(phone, [self.library(tmdb_id='1')]), [('Film 1', 600)])
        self.assertEqual(self.cards(phone, [self.library()]), [('Film 1', 600)])      # no number: by its name and year
        self.assertEqual(self.cards(phone, [self.library(played=500)]), [('Film 1', 300)])

    def test_a_downloaded_film_that_got_its_number_later_is_one_card(self):
        old = film(1, position=100, played=500, tmdb_id='', download_key='downloaded:abc', download_path='/x')
        self.assertEqual(self.cards({'items': {'downloaded:abc': old, 'movie:1::': film(1)}}, []), [('Film 1', 300)])

    def test_two_films_of_one_name_stay_two(self):
        self.assertEqual(len(self.cards({'items': {'movie:1::': film(1), 'movie:2::': film(2, title='Film 1')}}, [])), 2)
        self.assertEqual(len(self.cards({'items': {'movie:1::': film(1)}}, [self.library(year='1980')])), 2)

    def test_the_removed_card_does_not_uncover_its_twin(self):
        data = {'items': {'movie:1::': film(1, played=2000)}, 'hidden': {'movie:1::': 2100}}
        self.assertEqual(self.cards(data, [self.library(played=1500)]), [])
        self.assertEqual(self.cards(data, [self.library(played=2500)]), [('Film 1', 600)])      # watched again since

    def test_the_library_tells_a_films_number(self):
        movie = {'title': 'Film 1', 'year': 2010, 'art': {}, 'resume': {'position': 5, 'total': 9}, 'lastplayed': '', 'file': '/x', 'uniqueid': {'tmdb': '1', 'imdb': 'tt1'}}
        found = self.m.library_items(lambda method, params: {'movies': [movie]} if 'Movies' in method and 'uniqueid' in params['properties'] else {})
        self.assertEqual(found[0]['tmdb_id'], '1')


class Specials(unittest.TestCase):
    def test_season_nought_is_one_key_however_it_is_written(self):
        m = own_copy()
        store = simkl_sync.ContinueStore(m, None, None)
        keys = {store._key('episode', 123, 0, 1), store._key('episode', 123, '0', '1'), m.key({'kind': 'episode', 'tmdb_id': '123', 'season': 0, 'episode': 1}),
                m.player_key(types.SimpleNamespace(tmdb_type='tv', tmdb_id=123, season=0, episode=1))}
        self.assertEqual(keys, {'episode:123:0:1'})
        self.assertEqual(store._key('movie', 123, None, None), 'movie:123::')


if __name__ == '__main__':
    unittest.main()
