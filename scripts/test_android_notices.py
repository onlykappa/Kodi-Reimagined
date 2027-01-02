"""Notices about downloads in Android's own notification area (android_notices.py), with a made-up Android: no Android, no network, made-up titles."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT), str(ROOT / 'migration/android/bootstrap')]
import android_notices as an  # noqa: E402
import device_words  # noqa: E402
import pc_downloads as pc  # noqa: E402
import work_state  # noqa: E402
from test_android_rig import FakeJava  # noqa: E402

MB = 1 << 20
FILM = {'kind': 'down', 'id': 'pc:1', 'title': 'Example Film', 'state': 'running', 'pct': 29, 'sent': 412 * MB, 'total': 1430 * MB, 'rate': 15 * MB, 'eta_s': 69, 'dest': 'pc', 'line': 'x'}


def here(words):
    """The app's words on a phone ('this iPhone', which the packer makes 'this phone'), also when the test runs on a PC."""
    return device_words.PHONE.get(words, words)


def film(**more):
    return dict(FILM, **more)


class Android:
    """Its notification area."""
    def __init__(self):
        self.is_front, self.may, self.deaf, self.there, self.posts, self.used, self.asked = False, True, False, {}, [], set(), ''

    def _hear(self):
        if self.deaf:
            raise RuntimeError('Example Film: no answer')

    def front(self):
        self._hear()
        return self.is_front

    def allowed(self):
        self._hear()
        return self.may

    def show(self, tag, icon, title, text, percent, page, seconds):
        self._hear()
        self.there[tag] = {'icon': icon, 'title': title, 'text': text, 'percent': percent, 'page': page, 'seconds': seconds}
        self.posts.append(tag)

    def shown(self):
        self._hear()
        return set(self.there)

    def hide(self, tag):
        self._hear()
        self.there.pop(tag, None)

    def hide_all(self):
        self._hear()
        self.there.clear()

    def tapped(self, tag):
        self._hear()
        return tag in self.used

    def opened_by(self):
        self._hear()
        return self.asked

    # a person
    def tap(self, tag):
        self.used.add(tag)
        self.there.pop(tag)
        self.is_front = True


class Notices(unittest.TestCase):
    def setUp(self):
        self.phone, self.now, self.log, self.theirs = Android(), 100.0, [], {}
        words = mock.patch.object(device_words, 'here', here)
        words.start()
        self.addCleanup(words.stop)
        self.shade = self.kodi()

    def kodi(self):
        return an.Shade(self.phone, theirs=lambda: self.theirs, clock=lambda: self.now, log=self.log.append)

    def round(self, *jobs, after=3):
        self.now += after
        self.shade.round(list(jobs))
        return list(self.phone.there.values())

    def one(self, *jobs, **more):
        found = self.round(*jobs, **more)
        self.assertEqual(len(found), 1, found)
        return found[0]

    # --- what it says

    def test_a_download_that_runs(self):
        said = self.one(film())
        self.assertEqual((said['icon'], said['title'], said['percent'], said['page'], said['seconds']), ('moving', 'Example Film', 29, 'running', an.GONE))
        self.assertEqual(said['text'], '29% \u00b7 412 / 1,430 MB \u00b7 1 min 9 s left')

    def test_drive_and_premiumize(self):
        drive = {'kind': 'copy', 'hash': 'a', 'title': 'Example Show \u00b7 S01E02', 'state': 'running', 'pct': 12, 'sent': 12 * MB, 'total': 100 * MB, 'rate': MB, 'eta_s': 180}
        cloud = {'kind': 'down', 'id': 'pm:7', 'title': 'Other Film', 'state': 'running', 'pct': 64, 'dest': 'premiumize', 'cloud': True}
        found = {said['title']: said for said in self.round(film(), drive, cloud)}
        self.assertEqual(len(found), 3)
        self.assertIn('Google Drive', found['Example Show \u00b7 S01E02']['text'])
        self.assertEqual((found['Other Film']['text'], found['Other Film']['percent']), ('64% \u00b7 Premiumize is fetching it', 64))

    def test_before_the_size_is_known_the_bar_promises_nothing(self):
        said = self.one(film(pct=0, sent=0, total=0, rate=0, eta_s=0, line='Finding the file\u2026'))
        self.assertEqual((said['text'], said['percent']), ('Finding the file\u2026', -1))

    def test_a_pause_that_nobody_asked_for(self):
        said = self.one(film(state='paused_by_you', hold='room', pct=64))
        self.assertEqual((said['icon'], said['title'], said['text'], said['percent'], said['seconds']),
                         ('full', 'Paused: not enough room', 'Example Film is at 64%. Free some space to go on.', None, 0))
        said = self.one(film(state='queued', hold='connection', line='Waiting for a connection', pct=64))
        self.assertEqual((said['title'], said['text'], said['seconds']), ('Example Film', 'Waiting for a connection \u00b7 64%', an.GONE))
        self.assertEqual(self.one(film(state='queued', hold='wifi', line='Paused \u00b7 waiting for Wi-Fi', pct=0), after=an.PACE)['text'], 'Paused \u00b7 waiting for Wi-Fi')

    def test_what_needs_no_notice(self):
        self.assertEqual(self.round(film(state='paused_by_you'), film(id='pc:2', state='queued'), film(id='pc:3', kind='conv'), film(id='pc:4', title='')), [])

    def test_the_real_list_of_downloads(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pc, '_phone', lambda: True), mock.patch.object(pc, 'on_mobile', lambda: False), \
                mock.patch.object(pc, 'root', lambda *_: folder):
            ident = pc.add(folder, {'name': 'Example Film', 'torrent_hash': 'a' * 40}, {}, 'movie', 'Example Film')['id']
            jobs = lambda: [job for job in work_state.build({'torrents': pc.active_rows(folder)}, 1)['jobs']]
            self.assertEqual(self.round(*jobs()), [])      # in line
            pc.update(folder, ident, status='working', percent=29, sent=412 * MB, total=1430 * MB, rate=15 * MB)
            self.assertIn('29% \u00b7 412 / 1,430 MB', self.one(*jobs())['text'])
            pc.update(folder, ident, status='paused', error=pc.ROOM, rate=0)
            self.assertEqual(self.one(*jobs())['title'], 'Paused: not enough room')
            pc.update(folder, ident, status='queued', error='', drops=1)
            self.assertIn('Waiting for a connection', self.one(*jobs())['text'])
            pc.pause(folder, ident)
            self.assertEqual(self.round(*jobs()), [])

    def test_no_link_and_no_key_in_a_notice(self):
        self.shade.send(here("Couldn't save to this PC"), 'Example Film: 403 at https://files.example/film.mkv?key=SECRET today')
        said = next(iter(self.phone.there.values()))
        self.assertEqual((said['icon'], said['text']), ('failed', 'Example Film: 403 at  today'))

    # --- one for each, changed in place

    def test_one_notice_that_changes_and_goes(self):
        self.round(film())
        self.round(film(pct=30))
        self.assertEqual(len(self.phone.posts), 1)      # not at every look
        self.assertEqual(self.one(film(pct=31))['percent'], 31)
        self.assertEqual((len(self.phone.posts), len(set(self.phone.posts))), (2, 1))
        for _ in range(4):
            self.round(film(pct=31))
        self.assertEqual(len(self.phone.posts), 2)
        self.round(film(pct=31), after=10)      # the same words, so that Android does not take it away
        self.assertEqual(len(self.phone.posts), 3)
        self.assertEqual(self.one(film(pct=31, state='queued', hold='connection', line='Waiting'), after=1)['icon'], 'waiting')      # another state: at once
        self.assertEqual(self.round(), [])

    def test_one_that_a_person_took_away_stays_away(self):
        self.round(film())
        self.phone.there.clear()
        self.assertEqual(self.round(film(pct=30), after=9), [])
        self.assertEqual(self.round(film(pct=50), after=90), [])
        self.assertEqual(self.one(film(pct=50, state='paused_by_you', hold='room'))['icon'], 'full')
        self.phone.there.clear()
        self.assertEqual(self.round(film(pct=50, state='paused_by_you', hold='room'), after=900), [])

    def test_one_that_android_took_away_while_kodi_slept_comes_again(self):
        self.round(film())
        self.phone.there.clear()
        self.assertEqual(self.one(film(), after=an.GONE + 5)['percent'], 29)

    # --- what ended

    def test_what_ended(self):
        self.assertTrue(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library', 0, 'one'))
        self.assertTrue(self.shade.send("Couldn't download this", 'Other Film: Choose another source.', 0, 'two'))
        self.assertTrue(self.shade.send('Saved to Google Drive', 'Third Film', 0, 'three'))
        self.assertEqual([(said['icon'], said['page'], said['seconds']) for said in self.phone.there.values()], [('done', 'history', 0), ('failed', 'history', 0), ('done', 'history', 0)])
        self.assertEqual(len(self.round()), 3)      # they stay when nothing runs any more
        self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library', 0, 'one')
        self.assertEqual(len(self.phone.there), 3)
        self.assertFalse(self.shade.send('', ''))
        self.assertFalse(self.shade.send('Game', 'Starts in 15 minutes.', 9e12))      # Kodi cannot leave one for later

    def test_a_full_phone_is_said_once(self):
        self.assertFalse(self.shade.send(here("Couldn't save to this PC"), 'Example Film: ' + here('Not enough free space on this PC.')))
        self.assertEqual(len(self.round(film(state='paused_by_you', hold='room'))), 1)

    def test_the_notices_that_the_app_already_sends_come_here(self):
        import download_notice
        with mock.patch.object(an, 'SHADE', [self.shade]):
            for episode in ('01', '02'):
                download_notice.ended('pc', here('Saved to this PC'), 'Example Show \u00b7 S01 E%s \u00b7 in Library' % episode, 'show|1', send=an.send, front=lambda: False)
            self.assertEqual(self.phone.there, {})
            download_notice.settle('pc', lambda: [], send=an.send, front=lambda: False)
        self.assertEqual([said['text'] for said in self.phone.there.values()], ['Example Show \u00b7 2 episodes \u00b7 in Library'])
        with mock.patch.object(an, 'SHADE', []):
            self.assertFalse(an.send(here('Saved to this PC'), 'x'))

    # --- Kodi in front

    def test_none_while_kodi_is_in_front(self):
        self.phone.is_front = True
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))
        self.watch(lambda: None, lambda: None)
        self.assertEqual(self.phone.posts, [])

    def watch(self, *steps):
        """What happens between two looks of the service's thread."""
        steps, self.opened = list(steps), []

        def wait(seconds):
            self.now += seconds
            if not steps:
                return True
            step = steps.pop(0)
            if step:
                step()
            return False
        self.addCleanup(an.SHADE.clear)
        an.watch(self.shade, wait, lambda: self.jobs, self.opened.append)

    jobs = [FILM]

    def test_a_tap_opens_transfers_and_the_rest_goes(self):
        def away():
            self.phone.is_front = False

        def ended():
            an.send("Couldn't download this", 'Other Film: Choose another source.', 0, 'two')

        def tapped():
            self.assertEqual(len(self.phone.there), 2)
            self.phone.tap('end:two')
        self.phone.is_front = True
        self.watch(None, away, None, ended, None, tapped, None)
        self.assertEqual((self.opened, self.phone.there), (['history'], {}))
        self.assertEqual([an.page_command(page) for page in ('history', 'running')], ['RunScript(service.kodi.ios.bootstrap,transfers,history)', 'RunScript(service.kodi.ios.bootstrap,transfers)'])

    def test_kodi_opened_by_its_icon_opens_no_page(self):
        def front():
            self.phone.there.clear()      # swiped away first
            self.phone.is_front = True
        self.watch(None, None, front, None)
        self.assertEqual((self.opened, self.phone.there), ([], {}))

    def test_a_tap_that_starts_kodi(self):
        self.phone.there['job:old'] = {}      # an ended Kodi left it
        self.phone.asked, self.phone.is_front = 'history', True
        self.watch(None)
        self.assertEqual((self.opened, self.phone.there), (['history'], {}))
        self.phone.asked = 'Quit()'      # only our own two words count
        self.watch(None)
        self.assertEqual(self.opened, [])

    def test_kodi_closes(self):
        self.jobs = [FILM, film(id='pc:2', title='Other Film', state='paused_by_you', hold='room')]
        self.watch(None, None)
        self.assertEqual([said['icon'] for said in self.phone.there.values()], ['full'])

    # --- with Android's own download service

    def test_what_android_fetches_has_androids_own_notice(self):
        self.theirs = {'pc:1': 'Example Film', 'pc:5': 'Example Show \u00b7 S01 E01'}
        self.assertEqual(self.round(film()), [])
        self.assertEqual(self.round(film(state='queued', hold='connection')), [])
        self.assertEqual(self.one(film(), film(id='pc:2', title='Other Film'))['title'], 'Other Film')
        self.theirs = {}      # done: its number is not kept
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Show \u00b7 2 episodes \u00b7 in Library'))
        self.assertTrue(self.shade.send(here('Saved to this PC'), 'Example Show \u00b7 S01 E03 \u00b7 in Library'))
        self.assertTrue(self.shade.send("Couldn't download this", 'Example Film: Choose another source.'))      # Android does not know why

    def test_done_while_kodi_was_closed_is_not_told_again(self):
        self.theirs = {'pc:1': 'Example Film'}
        self.shade = self.kodi()      # the next start
        self.theirs = {}              # settled before the first look
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))
        self.round(film())            # the same film again, this time fetched by Kodi
        self.assertTrue(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))

    def test_the_names_come_from_the_list_of_downloads(self):
        import android_downloads
        with tempfile.TemporaryDirectory() as folder:
            ident = pc.add(folder, {'name': 'Example Film', 'torrent_hash': 'a' * 40}, {}, 'movie', 'Example Film')['id']
            pc.update(folder, ident, part='x.part')
            Path(folder, android_downloads.NAME).write_text(json.dumps({'x.part': {'id': 4, 'source': '', 'size': 1, 'wifi': False}, 'y.part': {'id': 5, 'source': '', 'size': 1, 'wifi': False}}))
            self.assertEqual(android_downloads.Hands(folder, None).names(), {'pc:' + ident: 'Example Film'})

    # --- Android says no, or nothing

    def test_notices_that_are_not_allowed(self):
        self.phone.may = False
        self.assertEqual(self.round(film()), [])
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))
        self.assertEqual((self.phone.posts, self.log), ([], []))

    def test_android_that_does_not_answer(self):
        self.phone.deaf = True
        self.watch(*[None] * 30)
        self.assertFalse(self.shade.send(here('Saved to this PC'), 'Example Film \u00b7 in Library'))
        self.assertEqual(self.log, ['Android notices: off, RuntimeError'])      # said once, and no title
        self.phone.deaf = False
        self.assertEqual(self.round(film()), [])      # until Kodi starts again

    def test_a_phone_that_refuses_only_to_show(self):
        self.phone.show = mock.Mock(side_effect=RuntimeError('Example Film'))
        self.watch(*[None] * 60)
        self.assertEqual((self.phone.show.call_count, self.log), (an.TRIES, ['Android notices: off, RuntimeError']))

    def test_a_list_that_cannot_be_read(self):
        class Broken:
            def __iter__(self):
                raise OSError('Example Film')
        self.jobs = Broken()
        self.watch(None, None)
        self.assertEqual(self.log, ['Android notices: OSError'])

    def test_it_is_in_the_app_and_plugged_in(self):
        """Each place is there once in the app's shared files, and still Python afterwards."""
        import android_payload
        for name in ('android_notices.py', 'android_java.py'):
            self.assertIn(name, android_payload.OWN)
        for name in {swap[0] for swap in android_payload.NOTICES}:
            text = (shared_files.BOOT / name).read_text(encoding='utf-8')
            for _, old, new in [swap for swap in android_payload.NOTICES if swap[0] == name]:
                self.assertEqual(text.count(old), 1, (name, old))
                text = text.replace(old, new)
            compile(text, name, 'exec')
            self.assertIn('android_notices', text)


class Question(unittest.TestCase):
    """Android's "Allow notifications?": once, at the first download a person starts (Sir, 2026-12-31)."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.now, self.may, self.video, self.library, self.ran, self.log, self.home = folder.name, 0.0, False, False, 'asked', [], [], {}
        window = mock.Mock(getProperty=lambda name: self.home.get(name, ''), setProperty=self.home.__setitem__, clearProperty=lambda name: self.home.pop(name, None))
        gui = mock.patch.dict(sys.modules, {'xbmcgui': mock.Mock(Window=lambda number: window)})
        gui.start()
        self.addCleanup(gui.stop)
        self.window = window
        self.question = self.kodi()

    def kodi(self):
        def command(text):
            self.ran.append(text)
            if self.library:
                self.home[an.ANSWER] = self.library
        return an.Question(lambda: self.may, self.window, command, lambda: self.video, self.folder, clock=lambda: self.now, log=self.log.append)

    def seconds(self, count, front=True):
        for _ in range(count):
            self.now += 1
            self.question.look(front)

    def test_once_and_never_again(self):
        self.seconds(5)
        self.assertEqual(self.ran, [])      # no download, no question
        an.wanted({'title': 'Example Film'})
        self.seconds(5)
        self.assertEqual(self.ran, ['ReimaginedNotices'])
        an.wanted({})
        self.seconds(200)
        self.question = self.kodi()         # Kodi starts anew; the person had said no
        an.wanted({})
        self.seconds(200)
        self.assertEqual(self.ran, ['ReimaginedNotices'])

    def test_a_download_that_began_by_itself_asks_nothing(self):
        an.wanted({'auto': True})
        self.seconds(5)
        self.assertEqual((self.ran, self.home), ([], {}))

    def test_allowed_before_or_an_older_android(self):
        self.may = True
        an.wanted()
        self.seconds(3)
        self.assertEqual(self.ran, [])
        self.may = False                    # switched off later in Android's settings: that is a no
        an.wanted()
        self.seconds(9)
        self.assertEqual(self.ran, [])

    def test_not_over_a_film_and_not_long_afterwards(self):
        self.video = True
        an.wanted()
        self.seconds(20)
        self.video = False
        self.seconds(1, front=False)
        self.assertEqual(self.ran, [])
        self.seconds(1)
        self.assertEqual(len(self.ran), 1)
        self.setUp()
        self.video = True
        an.wanted()
        self.seconds(an.STALE + 5)
        self.video = False
        self.seconds(5)
        self.assertEqual(self.ran, [])
        an.wanted()                         # the next download
        self.seconds(2)
        self.assertEqual(len(self.ran), 1)

    def test_a_library_that_does_not_know_it_or_fails(self):
        for answer in ('', 'failed'):
            self.setUp()
            self.library = answer
            an.wanted()
            self.seconds(30)
            self.assertEqual((len(self.ran), self.home.get(an.WISH)), (1, None))      # not again for this download
            self.library = 'asked'
            an.wanted()
            self.seconds(30)
            an.wanted()
            self.seconds(30)
            self.assertEqual(len(self.ran), 2)

    def test_the_library_and_this_file_use_the_same_words(self):
        sys.path.append(str(ROOT / 'migration/android/kodi'))
        import android_ask
        import patch_source
        code = android_ask.FILES['AndroidAsk.cpp']
        self.assertIn('"%s"' % an.ANSWER, code)
        for answer in an.ANSWERS + ('failed',):
            self.assertIn('"%s"' % answer, code)
        self.assertIn('{"%s", {' % an.BUILTIN.lower(), str(patch_source.EDITS))

    def test_the_services_thread(self):
        """run(): a tap that started Kodi opens its page once the set-up is over, and a download brings the question."""
        phone, ran, ready = Android(), [], [False, False, True]
        phone.is_front, phone.asked, phone.may, steps = True, 'history', False, []

        def wait(seconds):
            steps.append(seconds)
            if len(steps) == 5:
                an.wanted({})
            return len(steps) > 12
        kodi = mock.Mock(executebuiltin=ran.append, getCondVisibility=lambda what: False)
        with mock.patch.object(an, 'Phone', lambda: phone):
            an.run(kodi, sys.modules['xbmcgui'], self.folder, self.folder, wait, lambda: ready.pop(0) if ready else True, self.log.append)
        self.assertEqual(ran, ['RunScript(service.kodi.ios.bootstrap,transfers,history)', 'ReimaginedNotices'])
        self.assertEqual(self.log[0], 'Android notices: a tap opens history')


class RigScript(unittest.TestCase):
    """What the rig runs inside Kodi (migration/android/probe/probe.py), with a made-up Kodi: a mistake in it would cost a round."""

    def script(self, *args, steps=()):
        phone, steps, ran = Android(), list(steps), []
        phone.is_front = True
        with tempfile.TemporaryDirectory() as folder:
            clock = [1000.0]

            def wait(seconds):
                clock[0] += seconds
                if steps:
                    steps.pop(0)(phone)
                return False
            place = lambda path: path.replace('special://temp', folder).replace('special://xbmc/addons/service.kodi.ios.bootstrap/', str(shared_files.LIB) + '/' if 'lib' in path else str(shared_files.BOOT) + '/')
            fakes = {'xbmc': mock.Mock(Monitor=lambda: mock.Mock(waitForAbort=wait), executebuiltin=ran.append), 'xbmcgui': mock.Mock(), 'xbmcvfs': mock.Mock(translatePath=place)}
            with mock.patch.dict(sys.modules, fakes), mock.patch.object(an, 'Phone', lambda: phone), mock.patch.object(sys, 'argv', ['probe.py', *args]), \
                    mock.patch('time.time', lambda: clock[0]), mock.patch('time.monotonic', lambda: clock[0]), mock.patch.object(sys, 'path', list(sys.path)), self.assertRaises(SystemExit):
                runpy.run_path(str(ROOT / 'migration/android/probe/probe.py'), run_name='__main__')
            return phone, ran, {path.name: json.loads(path.read_text(encoding='utf-8')) for path in Path(folder).iterdir()}

    def test_the_notices(self):
        def away(phone):
            phone.is_front = False
        shade_clock = an.Shade.__init__.__defaults__
        self.addCleanup(setattr, an.Shade.__init__, '__defaults__', shade_clock)
        an.Shade.__init__.__defaults__ = tuple(value if value is not shade_clock[1] else (lambda: __import__('time').monotonic()) for value in shade_clock)
        phone, ran, files = self.script('notices', '100', steps=[lambda phone: None, away] + [lambda phone: None] * 25 + [lambda phone: phone.tap('end:rig')])
        said = files['rig-notices.json']
        self.assertEqual({name: said.get(name) for name in ('front', 'allowed', 'sent', 'opened', 'ended', 'error', 'log')},
                         {'front': True, 'allowed': True, 'sent': True, 'opened': ['history'], 'ended': True, 'error': None, 'log': []})
        self.assertEqual((ran, phone.there), (['RunScript(service.kodi.ios.bootstrap,transfers,history)'], {}))
        self.assertGreater(len(phone.posts), 3)

    def test_what_opened_kodi(self):
        with mock.patch.object(Android, 'opened_by', lambda self: 'history'):
            asked = base64.urlsafe_b64encode(json.dumps(['opened_by']).encode()).decode().rstrip('=')
            sys.path.append(str(ROOT / 'migration/android/probe'))
            self.assertEqual(self.script('door', asked)[2], {'android-door.json': {'answer': 'history'}})


class Java(FakeJava):
    """The made-up Java of the rig's tests, with the few more functions the notices need."""
    STATIC = FakeJava.STATIC | {
        ('android/app/ActivityManager', 'getMyMemoryState', '(Landroid/app/ActivityManager$RunningAppProcessInfo;)V'),
        ('android/app/PendingIntent', 'getActivity', '(Landroid/content/Context;ILandroid/content/Intent;I)Landroid/app/PendingIntent;')}
    ANSWERS = {'getPackageName': 'org.xbmc.kodi', 'getStringExtra': 'history', 'getTag': 'job:1', 'getActiveNotifications': ['row']}

    def __init__(self, refuse=''):
        super().__init__(refuse)
        c, self.importance, self.enabled, self.used, self.flags, self.global_refs = self.c, 100, 1, False, 0, 0
        P, I, S = c.c_void_p, c.c_int32, c.c_char_p
        for number, gives, takes, does in (
                (21, P, (P,), lambda thing: self.count(1) and self.give(self.things[thing])), (22, None, (P,), lambda thing: self.count(-1)),
                (94, P, (P, S, S), lambda owner, name, kind: self.give((name.decode(), kind.decode()))), (100, I, (P, P), lambda thing, field: self.importance),
                (143, None, (P, P, P), self.does), (144, P, (P, S, S), lambda owner, name, kind: self.give((name.decode(), kind.decode()))),
                (145, P, (P, P), lambda owner, field: self.give(self.things[field][0])), (171, I, (P,), lambda array: len(self.things[array])),
                (173, P, (P, I), lambda array, at: self.give(self.things[array][at]))):
            function = c.CFUNCTYPE(gives, P, *takes)(lambda env, *args, does=does: does(*args))
            self.kept.append(function)
            self.table[number] = c.cast(function, P).value

    def count(self, by):
        self.global_refs += by
        return True

    def does(self, thing, method, values):
        name, signature = self.things[method]
        answer = super().does(thing, method, values)
        if name == 'getActivity' and self.calls[-1][1][3] & an.Phone.ONLY_LOOK:
            return 0 if self.used else answer
        if self.error or signature.endswith(')V'):
            return 0
        return {'areNotificationsEnabled': self.enabled, 'getFlags': self.flags}.get(name, answer) if name not in self.ANSWERS else self.give(self.ANSWERS[name])

    def said(self, name):
        return [args for called, args in self.calls if called == name]


class Door(unittest.TestCase):
    """The way to Android's notification area, call by call. That Android takes them is for the trial."""

    def setUp(self):
        self.java = Java()
        self.phone = an.Phone(lambda: self.java.env)

    def tearDown(self):
        self.assertEqual((self.java.error, self.java.depth), (0, 0))      # nothing of Java's stays open

    def test_in_front_or_not(self):
        self.assertTrue(self.phone.front())
        self.java.importance = 325      # the screen is locked
        self.assertFalse(self.phone.front())

    def test_the_channel_is_quiet_and_made_once(self):
        self.assertTrue(self.phone.allowed())
        self.java.enabled = 0
        self.assertFalse(self.phone.allowed())
        self.assertEqual([args for args in self.java.said('<init>') if len(args) == 3], [['downloads', 'Downloads', 2]])
        self.assertEqual(len(self.java.said('createNotificationChannel')), 1)

    def test_an_android_without_channels(self):
        self.java.refuse = 'createNotificationChannel'
        with self.assertRaises(RuntimeError):
            self.phone.allowed()

    def test_a_notice_with_a_bar(self):
        self.phone.show('job:1', 'moving', 'Fünf \U0001f3ac', '29%', 29, 'running', 60)
        self.assertEqual([self.java.said(name) for name in ('setContentTitle', 'setContentText', 'setProgress', 'setTimeoutAfter', 'setOngoing', 'setAutoCancel', 'setStyle')],
                         [[['Fünf ']], [['29%']], [[100, 29, 0]], [[60000]], [[1]], [[1]], []])
        self.assertEqual(self.java.said('notify')[0][:2], ['job:1', 1])
        self.assertEqual(self.java.said('putExtra'), [['reimagined.notice', 'running']])
        flags = self.java.said('getActivity')[0][3]
        self.assertTrue(flags & self.phone.FIXED and flags & self.phone.ONCE and flags & self.phone.ANEW)      # Android 12 refuses one that can be changed
        self.phone.show('job:1', 'moving', 'x', '30%', -1, 'running', 60)
        self.assertEqual((self.java.said('setProgress')[1], len(self.java.said('getActivity')), self.java.global_refs), ([100, 0, 1], 1, 1))
        self.phone.hide('job:1')
        self.assertEqual((self.java.said('cancel'), self.java.global_refs), ([['job:1', 1]], 0))

    def test_a_notice_that_stays(self):
        self.phone.show('end:1', 'done', 'Saved', 'A long line', None, 'history', 0)
        self.assertEqual([self.java.said(name) for name in ('setProgress', 'setTimeoutAfter', 'setOngoing', 'bigText')], [[], [], [[0]], [['A long line']]])

    def test_a_tap_is_known(self):
        self.assertFalse(self.phone.tapped('job:1'))      # never shown
        self.phone.show('job:1', 'moving', 'x', '', 1, 'running', 60)
        self.assertFalse(self.phone.tapped('job:1'))
        self.java.used = True
        self.assertTrue(self.phone.tapped('job:1'))
        first, last = self.java.said('getActivity')[0], self.java.said('getActivity')[-1]
        self.assertEqual((first[1], first[3] & ~self.phone.ANEW), (last[1], last[3] & ~self.phone.ONLY_LOOK))      # the same one, or Android would not find it

    def test_what_stands_there_and_all_away(self):
        self.assertEqual(self.phone.shown(), {'job:1'})
        self.phone.show('job:1', 'moving', 'x', '', 1, 'running', 60)
        self.phone.hide_all()
        self.assertEqual((len(self.java.said('cancelAll')), self.java.global_refs, self.phone.held), (1, 0, {}))

    def test_what_opened_kodi(self):
        self.assertEqual(self.phone.opened_by(), 'history')
        self.assertEqual((self.java.said('loadClass'), self.java.said('removeExtra')), ([['org.xbmc.kodi.Main']], [['reimagined.notice']]))
        self.java.flags = self.phone.FROM_RECENTS      # the list of open apps brings an old tap again
        self.assertEqual(self.phone.opened_by(), '')

    def test_an_error_in_the_middle_leaves_nothing_open(self):
        self.java.refuse = 'notify'
        with self.assertRaises(RuntimeError):
            self.phone.show('job:1', 'moving', 'x', '', 1, 'running', 60)

    def test_all_through_the_shade(self):
        shade = an.Shade(self.phone, clock=lambda: 1.0)
        shade.round([FILM])
        self.assertEqual(len(self.java.said('notify')), 1)


if __name__ == '__main__':
    unittest.main()
