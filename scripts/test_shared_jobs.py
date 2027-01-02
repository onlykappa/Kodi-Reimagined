"""Every background job on every device, or a written reason (Sir, 2026-12-30: "24 missing pieces"). Both services are read as they are; the jobs a PC got run here with the shared modules."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import json
import os
import re
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files  # noqa: E402
WINDOWS = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.append(str(WINDOWS))
import shared_jobs as sj  # noqa: E402

SERVICE = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'


def starts():
    """{how the shared service starts it: the os.name test around it, ''} for every thread and every housekeeping step."""
    found = {}

    def look(node, guard):
        if isinstance(node, ast.If) and 'os.name' in ast.unparse(node.test):
            for child in node.body:
                look(child, ast.unparse(node.test))
            for child in node.orelse:
                look(child, guard)
            return
        if isinstance(node, ast.Call):
            called = ast.unparse(node.func)
            if called == 'threading.Thread':
                target = next(k.value for k in node.keywords if k.arg == 'target')
                if isinstance(target, ast.Call) and ast.unparse(target.func) == 'defer':
                    target = target.args[1]
                found[ast.unparse(target)] = guard
            elif called == 'housekeeping.add':
                found['step ' + node.args[0].value] = guard
        for child in ast.iter_child_nodes(node):
            look(child, guard)
    for node in ast.parse(SERVICE).body:
        if isinstance(node, ast.FunctionDef) and node.name in ('run', 'drive_uploads'):
            look(node, '')
    return found


class BothServices(unittest.TestCase):
    def test_every_job_of_the_phones_is_in_the_list(self):
        listed = [name for job in sj.JOBS for name in job.phones]
        self.assertEqual(len(listed), len(set(listed)), 'a job is listed twice')
        phones = {name for name, guard in starts().items() if "== 'nt'" not in guard}
        self.assertGreater(len(phones), 60)
        self.assertEqual(set(), phones - set(listed), 'started for phones, not in shared_jobs.JOBS: say there where a PC starts it, or why it does not')
        self.assertEqual(set(), set(listed) - phones, 'in shared_jobs.JOBS, but the shared service does not start it')

    def test_every_worker_of_the_pc_is_in_the_list(self):
        runtime = (WINDOWS / 'runtime.py').read_text(encoding='utf-8')
        named = set(re.findall(r"\('(\w+)',", runtime[runtime.index('for name,work in ['):]))
        text = ' '.join(where for job in sj.JOBS for where in job.windows)
        self.assertGreater(len(named), 14)
        self.assertEqual(set(), {name for name in named if "('%s'," % name not in text} - {'transfers', 'shared_jobs'})
        self.assertIn('jobs.run(workers.start,', runtime)

    def test_the_place_named_for_the_pc_is_there(self):
        for job in sj.JOBS:
            for where in job.windows:
                if where == 'shared_jobs':
                    self.assertTrue(callable(job.work), job.name)
                    continue
                name, words = where.split(': ', 1)
                self.assertIn(words, (WINDOWS / name).read_text(encoding='utf-8'), job.name)

    def test_one_side_only_has_a_reason(self):
        for job in sj.JOBS:
            self.assertTrue(job.what.endswith('.'), job.name)
            if not job.phones or not job.windows:
                self.assertGreater(len(job.why), 20, job.name)

    def test_nothing_runs_twice_on_a_pc(self):
        """A PC runs the shared drive_uploads() whole: what runtime.py starts as well has to stay out of it there (found 2026-12-30: Simkl, Trakt and the sound language ran twice)."""
        found = starts()
        tree = next(n for n in ast.parse(SERVICE).body if isinstance(n, ast.FunctionDef) and n.name == 'drive_uploads')
        inside = ast.unparse(tree)
        for job in sj.JOBS:
            if job.windows and sj.DRIVE not in job.windows:
                for name in job.phones:
                    if re.search(r'target=(defer\(\d+, )?%s\b' % re.escape(name), inside):
                        self.assertEqual("os.name != 'nt'", found[name], job.name)


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value

    def clearProperty(self, name):
        self.values.pop(name, None)


class Abort:
    """Kodi's monitor on a clock of its own: `lasts` seconds until Kodi closes."""
    def __init__(self, lasts=300, at=None):
        self.now, self.lasts, self.at = 0.0, lasts, dict(at or {})

    def clock(self):
        return self.now

    def abortRequested(self):
        return self.now >= self.lasts

    def waitForAbort(self, seconds=0):
        self.now += max(seconds, .01)
        for when in sorted(self.at):
            if when <= self.now:
                self.at.pop(when)()
        return self.abortRequested()


class Kodi:
    """xbmc, xbmcgui, xbmcvfs and xbmcaddon, enough for the jobs."""
    def __init__(self, folder):
        self.folder, self.home, self.true, self.ran, self.notes, self.labels = Path(folder), Home(), set(), [], [], {}
        kodi = self

        class Player:
            file, stopped = '', 0

            def isPlayingVideo(self):
                return bool(Player.file)
            isPlaying = isPlayingVideo

            def getPlayingFile(self):
                return Player.file

            def getTime(self):
                return 5.0

            def getTotalTime(self):
                return 5400.0

            def stop(self):
                Player.stopped += 1

        class Monitor:
            made = []

            def __init__(self):
                Monitor.made.append(self)

        class File:
            def __init__(self, path, mode='r'):
                self.path, self.mode = Path(kodi.translate(path)), mode

            def read(self):
                return self.path.read_text(encoding='utf-8') if self.path.is_file() else ''

            def write(self, text):
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(text, encoding='utf-8')

            def size(self):
                return self.path.stat().st_size if self.path.is_file() else 0

            def seek(self, *_):
                pass

            def readBytes(self):
                return self.path.read_bytes()

            def close(self):
                pass

        class Addon:
            def __init__(self, ident='x'):
                self.ident = ident

            def getAddonInfo(self, _):
                return str(WATCH)

            def getSetting(self, _):
                return ''

            def getSettingBool(self, _):
                return False

        class Dialog:
            def notification(self, *a):
                kodi.notes.append(a[:2])
        self.Player, self.Monitor = Player, Monitor
        self.xbmc = types.SimpleNamespace(Player=Player, Monitor=Monitor, LOGINFO=1, LOGWARNING=2, LOGERROR=4, LOGDEBUG=0, log=lambda *a: None,
                                          getCondVisibility=lambda rule: any(part.strip() in kodi.true for part in rule.split('|')), executebuiltin=lambda text, *a: kodi.ran.append(text),
                                          getInfoLabel=lambda name: kodi.labels.get(name, ''), getGlobalIdleTime=lambda: 100, executeJSONRPC=lambda text: '{"result":{}}',
                                          getRegion=lambda _: '%H:%M:%S', getSkinDir=lambda: 'skin')
        self.xbmcgui = types.SimpleNamespace(Window=lambda ident=0: kodi.home, Dialog=Dialog, NOTIFICATION_INFO='info', NOTIFICATION_WARNING='warning')
        self.xbmcvfs = types.SimpleNamespace(File=File, translatePath=self.translate, exists=lambda p: Path(kodi.translate(p)).exists(), mkdirs=lambda p: True)
        self.xbmcaddon = types.SimpleNamespace(Addon=Addon)

    def translate(self, path):
        return re.sub(r'^special://\w+/?', lambda _: str(self.folder) + _os.sep, str(path))

    def modules(self):
        return {'xbmc': self.xbmc, 'xbmcgui': self.xbmcgui, 'xbmcvfs': self.xbmcvfs, 'xbmcaddon': self.xbmcaddon}


class Jobs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kodi, self.lines = Kodi(folder.name), []
        patch = mock.patch.dict(sys.modules, self.kodi.modules())
        patch.start()
        self.addCleanup(patch.stop)
        for place in (shared_files.LIB, shared_files.BOOT):
            if str(place) not in sys.path:
                sys.path.append(str(place))

    def kit(self, monitor):
        k = self.kodi
        return sj.Kit(k.xbmc, k.xbmcgui, k.xbmcvfs, k.xbmcaddon, monitor, k.folder, self.lines.append)

    def begin(self, monitor, start, jobs=None):
        k = self.kodi
        sj.run(start, k.xbmc, k.xbmcgui, k.xbmcvfs, k.xbmcaddon, monitor, k.folder, self.lines.append, jobs=jobs or sj.JOBS, clock=monitor.clock)

    def test_the_heavy_ones_wait_and_come_one_by_one(self):
        monitor, at = Abort(), []
        self.begin(monitor, lambda name, work: at.append((name, monitor.now)))
        self.assertEqual({j.name for j in sj.JOBS if j.work}, {name for name, _ in at})
        first = [name for name, when in at if when < sj.FIRST]
        self.assertEqual(['subtitle check', 'continue guard', 'continue pictures', 'search ahead'], first)      # a page opened soon after the start is searched too
        self.assertLessEqual(dict(at)['search ahead'], 15)
        later = [when for _, when in at if when >= sj.FIRST]
        self.assertTrue(all(b - a >= sj.GAP for a, b in zip(later, later[1:])), at)

    def test_none_starts_while_a_film_opens(self):
        def asked():
            self.kodi.true.add('Player.HasMedia')

        def picture():
            self.kodi.true.add('Player.HasVideo')
        monitor, at = Abort(at={29: asked, 70: picture}), []
        self.begin(monitor, lambda name, work: at.append(monitor.now))
        self.assertFalse([when for when in at if 29 <= when < 70])
        self.assertTrue([when for when in at if when >= 70])

    def test_a_second_start_of_the_worker_does_not_double_them(self):
        def start(name, work):
            raise ValueError('Duplicate worker')
        self.begin(Abort(), start)

    def test_kodi_closing_ends_it(self):
        monitor, names = Abort(lasts=20), []
        self.begin(monitor, lambda name, work: names.append(name))
        self.assertEqual(['subtitle check', 'continue guard', 'continue pictures', 'search ahead'], names)

    def test_every_job_runs_with_the_shared_modules(self):
        """Each one from start to Kodi's end, with nothing playing: a wrong name or a missing argument shows here, not first on a PC."""
        import urllib.request
        with mock.patch.object(urllib.request, 'urlopen', side_effect=OSError('no network in a test')):
            for job in (j for j in sj.JOBS if j.work):
                with self.subTest(job.name):
                    monitor = Abort(lasts=400)
                    job.work(self.kit(monitor))
                    self.assertTrue(monitor.abortRequested(), 'it came back before Kodi closed')
        self.assertFalse([line for line in self.lines if 'Error' in line and 'OSError' not in line], self.lines)

    def test_a_wrong_subtitle_gives_way_to_one_of_the_same_language(self):
        """The settings name no language ('default'): nothing in another one may take its place, and the app's change is not taken for the viewer's."""
        import subtitle_memory
        tracks = [{'index': 0, 'language': 'eng', 'name': 'Show.S01E01.WEB.srt'}, {'index': 1, 'language': 'fre', 'name': 'Show.S01E02.srt'}, {'index': 2, 'language': 'fre', 'name': ''}]
        chosen = []

        def answer(text):
            asked = json.loads(text)
            if asked['method'] == 'Player.SetSubtitle':
                chosen.append(asked['params']['subtitle'])
                self.assertTrue(subtitle_memory.was_by_app(self.kodi.home))
            return json.dumps({'result': {
                'Player.GetActivePlayers': [{'playerid': 1, 'type': 'video'}],
                'Player.GetProperties': {'subtitles': tracks, 'currentsubtitle': tracks[1], 'subtitleenabled': True, 'audiostreams': [], 'currentaudiostream': {}},
                'Player.GetItem': {'item': {'file': 'Show.S01E01.mkv', 'season': 1, 'episode': 1}},
                'Settings.GetSettingValue': {'value': 'default'}}.get(asked['method'], {})})
        self.kodi.xbmc.executeJSONRPC, self.kodi.Player.file = answer, 'Show.S01E01.mkv'
        sj.subtitle_check(self.kit(Abort(lasts=20)))
        self.assertEqual([2], chosen)

    def test_a_dead_link_of_continue_watching_is_played_afresh(self):
        import continue_guard
        self.kodi.home.setProperty(continue_guard.MARK, continue_guard.note({'tmdb': '1', 'type': 'movie'}, url='http://127.0.0.1:9/gone', key='movie:1'))
        self.kodi.true.add('Window.IsActive(okdialog)')
        self.kodi.labels['Control.GetLabel(1)'] = 'words 16026'      # Kodi's "Playback failed"; another box is no failure (continue_watch.py)
        self.kodi.xbmc.getLocalizedString = lambda number: 'words %d' % number
        sj.continue_opens(self.kit(Abort(lasts=60)))
        self.assertTrue([text for text in self.kodi.ran if text.startswith('PlayMedia(')], self.kodi.ran)
        self.assertIn('Dialog.Close(okdialog,true)', self.kodi.ran)
        self.assertFalse(self.kodi.home.getProperty(continue_guard.OPENING), 'the mark behind the circle stayed')
        self.assertFalse([text for text in self.kodi.ran if 'busydialog' in text])

    def test_a_drive_film_gives_its_space_back_but_not_under_a_tv(self):
        import drive_proxy
        cleared = []

        def stop():
            for listener in self.kodi.Monitor.made:
                if hasattr(listener, 'onNotification'):
                    listener.onNotification('', 'Player.OnStop', '{}')
        with mock.patch.object(drive_proxy, 'clear_cache', lambda: cleared.append(1)):
            self.kodi.home.setProperty('kw.tv.beat', str(time.time()))
            sj.drive_cache(self.kit(Abort(lasts=20, at={5: stop})))
            self.assertEqual([], cleared)
            self.kodi.Monitor.made.clear()
            self.kodi.home.clearProperty('kw.tv.beat')
            sj.drive_cache(self.kit(Abort(lasts=20, at={5: stop})))
            self.assertEqual([1], cleared)

    @unittest.skipUnless(os.name == 'nt', 'this job is the PC\'s; the phones have their own in service.py')
    def test_a_game_reminder_arrives(self):
        import native_notify
        import sports_reminders

        def due(profile, provider, notify, *a, **k):
            notify('Game', 'A source is ready. Tap to play.', 'x')
            notify('Another game', 'Starts in 15 minutes.', 'x')
        sent = []
        with mock.patch.object(sports_reminders, 'load', lambda p: {'1': {}}), mock.patch.object(sports_reminders, 'check', due), \
                mock.patch.object(native_notify, 'send', lambda *a: sent.append(a[1])):
            sj.game_reminders(self.kit(Abort(lasts=130)))
        self.assertEqual([('Game', 'A source is ready. Tap to play.'), ('Another game', 'Starts in 15 minutes.')], self.kodi.notes)      # one card each
        self.assertEqual(['A source is ready. Tap to play.'], sent)      # the other one was handed to Windows when it was set
        saved = json.loads(next(self.kodi.folder.rglob('*notice*.json')).read_text(encoding='utf-8'))
        self.assertIn('Starts in 15 minutes.', json.dumps(saved))


if __name__ == '__main__':
    unittest.main()
