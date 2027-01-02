"""The folder for downloads is tried before anything is searched or fetched (folder_check.py). HOME PC, 2026-12-30: Windows guards Videos and says "not found" (2) for every new file, and the
app took that for a lost line, tried again for half a minute and blamed the source. Made-up folders, no internet. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import download_route  # noqa: E402
import folder_check as fc  # noqa: E402
import own_download as od  # noqa: E402
import pc_downloads as pc  # noqa: E402

FILM = {'type': 'movie', 'title': 'Example Film', 'tmdb': '1'}


def guarded(path, *more, **named):
    """What Windows' Controlled folder access says although the folder above is there."""
    raise FileNotFoundError(2, 'The system cannot find the file specified', str(path))


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.videos, self.profile = os.path.join(folder.name, 'Videos'), os.path.join(folder.name, 'profile')
        self.folder = os.path.join(self.videos, 'Kodi Downloads')
        os.makedirs(self.videos)
        os.makedirs(self.profile)
        self.second, self.chosen = os.path.join(folder.name, 'Downloads', 'Kodi Downloads'), ''
        fc.forget()
        self.addCleanup(fc.forget)
        for what in (mock.patch.object(pc, 'default_root', lambda videos=None: self.folder), mock.patch.object(pc, 'second_root', lambda: self.second)):      # never this PC's own folders
            what.start()
            self.addCleanup(what.stop)


class Fence(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'the PC only')
    def test_no_test_writes_in_the_real_folders(self):
        for folder in ('Videos', 'Downloads'):
            place = os.path.join(os.path.expanduser('~'), folder, 'Kodi Downloads')
            self.assertRaises(RuntimeError, os.mkdir, place)
            self.assertRaises(RuntimeError, open, os.path.join(place, 'x.tmp'), 'wb')


class Look(Case):
    def test_a_good_folder_is_made_and_nothing_is_left_in_it(self):
        self.assertEqual(fc.look(self.folder), fc.FINE)
        self.assertEqual(os.listdir(self.folder), [])

    def test_a_guarded_folder_is_told_from_one_that_is_not_there(self):
        with mock.patch('os.mkdir', guarded):
            self.assertEqual(fc.look(self.folder), fc.REFUSED)
            self.assertEqual(fc.look(os.path.join(self.videos, 'gone', 'Kodi')), fc.MISSING)
        os.makedirs(self.folder)      # it is there from before, only the file is refused
        self.assertEqual(fc.look(self.folder, make=guarded), fc.REFUSED)
        self.assertEqual(fc.look(self.folder, make=mock.Mock(side_effect=PermissionError(13, 'no', self.folder))), fc.REFUSED)

    def test_a_drive_that_is_gone_a_file_in_its_place_and_no_name(self):
        if os.name == 'nt':
            free = next(letter for letter in 'QRSTUVWXYZ' if not os.path.exists(letter + ':\\'))
            self.assertEqual(fc.look(free + ':\\Films'), fc.MISSING)
        with open(self.folder, 'wb'):
            pass
        self.assertEqual((fc.look(self.folder), fc.look('')), (fc.MISSING, fc.MISSING))

    def test_a_full_disk_is_another_matter(self):
        self.assertEqual(fc.look(self.folder, make=mock.Mock(side_effect=OSError(errno.ENOSPC, 'full', self.folder))), fc.FINE)      # the download pauses and says how much is missing

    def test_the_words(self):
        self.assertEqual(fc.words(fc.FINE, self.folder), '')
        for pc_ in (True, False):
            with mock.patch.object(fc, 'on_pc', lambda: pc_):
                refused, missing = fc.words(fc.REFUSED, self.folder), fc.words(fc.MISSING, self.folder)
                self.assertEqual('Windows Security' in refused and 'Videos \u203a Kodi Downloads' in refused, pc_)
                self.assertEqual('Where downloads go' in missing, pc_)
                self.assertNotIn(os.path.dirname(self.videos), refused + missing)
                self.assertTrue(refused and missing)


class Press(Case):
    """own_download: said when Download is pressed, before a card opens or anything is searched."""
    def press(self, state, start=None, destination='pc', free=False):
        self.said, self.opened = [], []
        deps = {'profile': self.profile, 'folder': lambda: state and (state, self.folder), 'say': lambda *a: self.said.append(a), 'log': lambda text: None}
        with mock.patch.object(od, '_destination', lambda *a, **k: destination), mock.patch.object(od, '_free_route', lambda profile: free), \
                mock.patch.object(od, '_chooser', side_effect=lambda *a, **k: self.opened.append(1) or 1 / 0), mock.patch.object(od.own_pipeline, 'request_from_params', lambda *a, **k: None), \
                mock.patch.object(od, 'season_requests', side_effect=RuntimeError):
            return (start or (lambda d: od.start_one(FILM, d)))(deps)

    def test_a_film_an_episode_and_a_season(self):
        for start in (None, lambda deps: od.start_season(dict(FILM, type='episode', season='1'), [1, 2], deps=deps)):
            for state in (fc.REFUSED, fc.MISSING):
                self.assertTrue(self.press(state, start))
                self.assertEqual((len(self.said), self.opened), (1, []))
                self.assertIn(fc.words(state, self.folder), self.said[0][1])
            self.press(fc.FINE, start)
            self.assertEqual((self.said, self.opened), ([], [1]))

    def test_only_what_is_saved_on_this_device(self):
        self.press(fc.REFUSED, destination='drive')
        self.assertEqual((self.said, self.opened), ([], [1]))
        self.assertTrue(self.press(fc.REFUSED, destination='drive', free=True))      # a free hosted file is always saved here
        self.assertEqual(len(self.said), 1)


class Queue(Case):
    def test_no_site_is_asked_and_try_again_works_after_another_folder(self):
        asked, told, lines = [], [], []
        pc.add(self.profile, {'torrent_hash': 'a' * 40, 'name': 'x', 'alternates': [{'torrent_hash': 'b' * 40}]}, {'media_type': 'movie', 'title': 'Example Film', 'tmdb': '1'}, 'movie', 'Example Film')
        body = b'\0' * 5000

        class Answer(object):
            status, headers = 200, {'Content-Length': str(len(body)), 'Content-Type': 'video/mp4'}

            def __init__(self):
                self.left = body

            def read(self, count=-1):
                out, self.left = self.left, b''
                return out

        def turn():
            return pc.run_one(self.profile, pc.next_job(self.profile), lambda item, request: asked.append(1) or 'https://cdn.example/x.mp4', open_url=lambda *a: Answer(),
                              notify=lambda *a: told.append(a), log=lines.append)
        chosen = ['']
        with mock.patch.object(download_route, 'saved_pc_folder', lambda profile=None: chosen[0]):
            with mock.patch('os.mkdir', guarded):
                self.assertEqual(turn(), 'failed')
            job = pc.load(self.profile)['jobs'][-1]
            self.assertEqual((asked, len(told), len(lines), job['source'], len(job['alternates'])), ([], 1, 1, 1, 1))
            self.assertIn(fc.words(fc.REFUSED, self.folder), told[0][1])
            self.assertIn('refused', lines[0])
            chosen[0] = os.path.join(self.profile, 'elsewhere')
            self.assertTrue(pc.retry(self.profile, job['id']))
            self.assertEqual(turn(), 'done')
        self.assertTrue(pc.load(self.profile)['jobs'][-1]['path'].startswith(chosen[0]))

    def test_a_folder_that_goes_away_in_the_middle_is_said_too(self):
        told = []
        pc.add(self.profile, {'torrent_hash': 'a' * 40, 'name': 'x', 'alternates': []}, {'media_type': 'movie', 'title': 'Example Film', 'tmdb': '1'}, 'movie', 'Example Film')
        states = iter((fc.FINE, fc.MISSING))
        with mock.patch.object(fc, 'look', lambda folder: next(states)):
            pc.run_one(self.profile, pc.next_job(self.profile), lambda *a: 'https://cdn.example/x.mp4', open_url=mock.Mock(side_effect=FileNotFoundError(2, 'x', 'D:/x')),
                       notify=lambda *a: told.append(a), base=self.folder)
        self.assertIn(fc.words(fc.MISSING, self.folder), told[0][1])


class SecondPlace(Case):
    """Windows guards Videos: downloads go to Downloads \u203a Kodi Downloads by themselves (Advisor 2026-12-30). A folder the person chose is never replaced."""
    def setUp(self):
        Case.setUp(self)
        os.makedirs(os.path.dirname(self.second))
        self.refuse, self.tried = [self.videos], []
        real = os.mkdir

        def mkdir(path, *more, **named):
            self.tried.append(str(path))
            if any(str(path).startswith(folder) for folder in self.refuse):
                guarded(path)
            return real(path, *more, **named)
        for what in (mock.patch('os.mkdir', mkdir),
                     mock.patch.object(download_route, 'saved_pc_folder', lambda profile=None: self.chosen), mock.patch.object(pc, 'on_pc', lambda: True), mock.patch.object(fc, 'on_pc', lambda: True)):
            what.start()
            self.addCleanup(what.stop)

    def videos_tried(self):
        found, self.tried = [path for path in self.tried if path.startswith(self.videos)], []
        return len(found)

    def test_videos_first_then_downloads_and_windows_is_not_asked_at_every_look(self):
        self.assertEqual(pc.root(), self.folder)      # nothing was tried yet, and asking for the name tries nothing
        self.assertEqual(self.tried, [])
        self.assertEqual(pc.usable_folder(), (self.second, fc.FINE))
        self.assertEqual((self.videos_tried(), pc.root()), (1, self.second))
        self.assertEqual((pc.usable_folder(), self.videos_tried()), ((self.second, fc.FINE), 0))      # remembered for this run of Kodi
        self.refuse = []
        self.assertEqual((pc.usable_folder(ask=True)[0], pc.root()), (self.folder, self.folder))      # Download is pressed: Kodi was allowed meanwhile

    def test_both_refused_and_a_chosen_folder(self):
        self.refuse.append(self.second)
        self.assertEqual(pc.usable_folder(), (self.folder, fc.REFUSED))
        self.chosen = os.path.join(self.videos, 'mine')
        self.assertEqual((pc.usable_folder(), pc.root()), ((self.chosen, fc.REFUSED), self.chosen))

    def test_a_folder_that_is_gone_is_said_and_not_replaced(self):
        with mock.patch.object(fc, 'look', lambda folder: fc.MISSING):
            self.assertEqual(pc.usable_folder(), (self.folder, fc.MISSING))

    def test_every_place_is_listed_for_the_library(self):
        self.assertEqual(pc.roots(), [self.folder, self.second])
        self.chosen = 'D:\\Films'
        self.assertEqual(pc.roots(), ['D:\\Films', self.folder, self.second])
        with mock.patch.object(pc, 'on_pc', lambda: False):
            self.assertEqual(len(pc.roots()), 1)

    def test_a_look_can_leave_nothing_behind(self):
        self.refuse = []
        self.assertEqual(pc.usable_folder(leave=False), (self.folder, fc.FINE))
        self.assertFalse(os.path.exists(self.folder))
        os.makedirs(self.folder)
        pc.usable_folder(leave=False)
        self.assertTrue(os.path.isdir(self.folder))      # it was there before

    def turn(self, told, cut=False):
        body = b'\0' * 5000

        class Answer(object):
            status, headers = 200, {'Content-Length': str(len(body)), 'Content-Type': 'video/mp4'}

            def __init__(self):
                self.left = [body]

            def read(self, count=-1):
                return self.left.pop() if self.left else b''
        return pc.run_one(self.profile, pc.next_job(self.profile), lambda item, request: 'https://cdn.example/x.mp4', open_url=lambda *a: Answer(), notify=lambda *a: told.append(a))

    def add(self):
        return pc.add(self.profile, {'torrent_hash': 'a' * 40, 'name': 'x', 'alternates': []}, {'media_type': 'movie', 'title': 'Example Film', 'tmdb': '1'}, 'movie', 'Example Film')

    def test_the_download_goes_there_and_the_notice_names_the_folder(self):
        told = []
        self.add()
        self.assertEqual(self.turn(told), 'done')
        self.assertTrue(pc.load(self.profile)['jobs'][-1]['path'].startswith(self.second))
        self.assertIn('Downloads \u203a Kodi Downloads', told[-1][1])

    def test_a_film_saved_in_the_other_place_is_not_fetched_again(self):
        held, told = os.path.join(self.videos, 'Kodi Downloads', 'Movies', 'Example Film.mp4'), []
        self.refuse = []
        os.makedirs(os.path.dirname(held))
        with open(held, 'wb') as handle:
            handle.write(b'x' * 100)
        self.refuse = [self.videos]
        with mock.patch.object(fc, '_make', side_effect=lambda path: guarded(path) if path.startswith(self.videos) else None) as made, mock.patch.object(fc.look, '__defaults__', (made,)):
            self.add()
            self.assertEqual(self.turn(told), 'done')
        self.assertEqual((pc.load(self.profile)['jobs'][-1]['path'], told[-1][0]), (held, 'Already on this %s' % ('PC' if os.name == 'nt' else 'iPhone')))
        self.assertFalse(os.path.exists(os.path.join(self.second, 'Movies', 'Example Film.mp4')))

    def test_a_half_file_stays_in_its_folder_while_that_one_can_be_used(self):
        job, told = self.add(), []
        part = os.path.join(self.second, 'Movies', 'Example Film.mp4.part')
        os.makedirs(os.path.dirname(part))
        with open(part, 'wb') as handle:
            handle.write(b'\0' * 100)
        pc.update(self.profile, job['id'], part=part)
        self.refuse = []      # Videos would do now
        self.assertEqual(self.turn(told), 'done')
        self.assertEqual(pc.load(self.profile)['jobs'][-1]['path'], part[:-5])

    def test_a_half_episode_too(self):
        part = pc.target('episode', 'Example Show', 1, 2, '.mkv', self.second) + '.part'
        os.makedirs(os.path.dirname(part))
        with open(part, 'wb') as handle:
            handle.write(b'x')
        self.assertEqual(pc._base_of({'kind': 'episode', 'part': part}), self.second)
        self.refuse.append(self.second)
        self.assertEqual((pc._base_of({'part': part + '.gone'}), pc._base_of({})), ('', ''))

    def test_try_again_asks_windows_again(self):
        self.refuse.append(self.second)
        job, told = self.add(), []
        self.assertEqual(self.turn(told), 'failed')
        self.refuse = []      # allowed in Windows Security
        pc.retry(self.profile, job['id'])
        self.assertEqual(self.turn(told), 'done')
        self.assertTrue(pc.load(self.profile)['jobs'][-1]['path'].startswith(self.folder))

    def test_the_library_side_reads_every_place(self):
        text = shared_files.path('migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py')
        with open(text, encoding='utf-8') as handle:
            self.assertEqual(handle.read().count('pc_downloads.roots()'), 2)


class Route(Case):
    def test_a_folder_picked_on_the_page_is_tried_at_once(self):
        import download_route_ui as ui
        said = []
        ops = mock.Mock(pc=True, profile=self.profile, browse=lambda folder: 'D:\\Films', look=lambda folder: fc.REFUSED, say=lambda *a: said.append(a))
        self.assertEqual(ui.Page(ops).change_folder(), '')
        self.assertEqual((len(said), download_route.saved_pc_folder(self.profile)), (1, ''))
        ops.look = lambda folder: fc.FINE
        self.assertEqual(ui.Page(ops).change_folder(), 'D:\\Films')

    def test_a_mark_at_the_start_of_the_file_does_not_lose_the_choice(self):
        """Windows' own tools write one; the chosen folder was then silently forgotten (HOME PC, 2026-12-30)."""
        where = download_route._path(self.profile)
        os.makedirs(os.path.dirname(where), exist_ok=True)
        with open(where, 'w', encoding='utf-8-sig') as handle:
            handle.write('{"pc_folder": "D:\\\\Films"}')
        self.assertEqual(download_route.saved_pc_folder(self.profile), 'D:\\Films')


if __name__ == '__main__':
    unittest.main()
