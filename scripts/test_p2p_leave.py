"""A script of ours never stops a P2P film with a call that waits inside Kodi (59 s frozen, measured 2026-12-26)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import shared_files

ROOT = shared_files.BOOT
sys.path[:0] = [str(ROOT / 'resources' / 'lib'), str(ROOT)]

import p2p_direct  # noqa: E402
import p2p_leave  # noqa: E402


class Home:
    def __init__(self, **props):
        self.props = dict(props)

    def getProperty(self, name):
        return self.props.get(name, '')

    def setProperty(self, name, value):
        self.props[name] = value


class Kodi:
    """A pretend xbmc: what is posted is done later by the 'main thread'; stop() and playnext() are the calls that froze the real one."""
    def __init__(self, playing, home):
        self.playing, self.home, self.posted = playing, home, []

    def Player(self):
        kodi = self

        class Player:
            def isPlaying(self):
                return bool(kodi.playing)

            def getPlayingFile(self):
                return kodi.playing

            def stop(self):
                raise AssertionError('Player.stop() waits inside Kodi with Python locked')

            playnext = stop
        return Player()

    def executebuiltin(self, line, *wait):
        assert not wait or not wait[0], 'a waiting builtin locks Python too'
        self.posted.append(line)
        if line == 'PlayerControl(Stop)':
            self.playing = ''
        elif line.startswith('SetProperty(KodiIOS.P2PPulse.'):
            self.home.props[line.split('(')[1].split(',')[0]] = '1'


FILM = 'http://127.0.0.1:50000/abc'


class Leave(unittest.TestCase):
    def test_our_film_is_stopped_by_a_builtin_and_the_close_waited_out(self):
        home = Home(**{p2p_direct.FILE: FILM})
        kodi = Kodi(FILM + '/film.mkv', home)
        self.assertTrue(p2p_leave.first(kodi, home))
        self.assertEqual(kodi.posted[0], 'PlayerControl(Stop)')
        self.assertTrue(kodi.posted[1].startswith('SetProperty(KodiIOS.P2PPulse.'))
        self.assertFalse(kodi.playing)

    def test_no_stop_loads_the_film_server(self):
        """The film was gone after 1.7 s, but the stop came back after 6 s: it loaded p2p_direct for one small function (Android test device, 2026-12-31)."""
        code = ("import os, sys, time; sys.path[:0] = %r; had = set(sys.modules); import p2p_leave, test_p2p_leave_kodi as k; k.run(p2p_leave); "
                "print(sorted(set(sys.modules) - had - {'p2p_leave', 'test_p2p_leave_kodi'}))")
        source = Path(__file__).read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as folder:
            pretend = source[source.index('class Home:'):source.index('class Leave(')]
            Path(folder, 'test_p2p_leave_kodi.py').write_text(pretend + '''
def run(leave):
    home = Home(**{leave.FILE: FILM})
    assert leave.first(Kodi(FILM + '/film.mkv', home), home)
    assert leave.leaving(Kodi(FILM + '/film.mkv', home), home)
    leave.stop(Kodi('', Home()), None, home)
''', encoding='utf-8')
            done = subprocess.run([sys.executable, '-S', '-B', '-c', code % [folder, str(Path(p2p_leave.__file__).parent)]], capture_output=True, text=True, timeout=60)
        self.assertEqual((done.stdout.strip(), done.stderr), ('[]', ''))

    @unittest.skipUnless(os.name == 'nt', 'stuck_close.py works with Windows itself')
    def test_a_film_from_the_web_is_stopped_the_same_way_on_windows(self):
        for system, stopped in (('nt', True), ('posix', False)):
            home = Home()
            kodi = Kodi('https://host/film.mkv|User-Agent=x', home)
            with mock.patch.object(p2p_leave.os, 'name', system):
                self.assertEqual(p2p_leave.first(kodi, home), stopped, system)
            self.assertEqual(kodi.posted[:1], ['PlayerControl(Stop)'] if stopped else [])

    def test_anything_else_is_left_to_the_caller(self):
        for playing, prefix in (('http://127.0.0.1:18220/play', FILM), ('', FILM), ('C:\\film.mkv', '')):
            home = Home(**{p2p_direct.FILE: prefix})
            kodi = Kodi(playing, home)
            self.assertFalse(p2p_leave.first(kodi, home))
            self.assertEqual(kodi.posted, [])

    @unittest.skipUnless(os.name == 'nt', 'stuck_close.py works with Windows itself')
    def test_a_film_through_our_own_server_is_closed_first_when_asked_for(self):
        home = Home()
        for system in ('nt', 'posix'):
            kodi = Kodi('http://127.0.0.1:18220/play', home)
            with mock.patch.object(p2p_leave.os, 'name', system):
                self.assertEqual(p2p_leave.first(kodi, home, own=True), system == 'nt')
            self.assertEqual(any('Stop' in str(line) for line in kodi.posted), system == 'nt')

    @unittest.skipUnless(os.name == 'nt', 'stuck_close.py works with Windows itself')
    def test_the_watch_add_on_closes_a_film_still_on_before_its_own(self):
        """Laptop, 2026-12-31: Jaws from its kept link over a silent film: Kodi waited 14 s, then the end of that film took Jaws with it."""
        import types
        sys.path.insert(0, str((ROOT.parent) / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
        import ios_library
        window = types.SimpleNamespace(Window=lambda number: home)
        for system, playing in (('nt', 'https://host/film.mkv'), ('nt', ''), ('posix', 'https://host/film.mkv')):
            home = Home()
            kodi = Kodi(playing, home)
            with mock.patch.object(ios_library, 'boot_path', lambda vfs: None), mock.patch.dict(sys.modules, {'xbmcgui': window, 'xbmcvfs': types.ModuleType('xbmcvfs')}), \
                    mock.patch.object(p2p_leave.os, 'name', system):
                ios_library.let_go(kodi)
            self.assertEqual(kodi.posted[:1], ['PlayerControl(Stop)'] if system == 'nt' and playing else [], (system, playing))
        text = ((ROOT.parent) / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8')
        self.assertLess(text.index('ios_library.let_go(xbmc)'), text.index('   _watched(entry,url,remembered)'))      # the note of the new link comes after the old film

    def test_a_switch_kodi_does_itself_makes_the_film_server_let_go(self):
        home = Home(**{p2p_direct.FILE: FILM})
        playing = p2p_direct.watched(lambda: True, home, FILM)      # Kodi still reports the old film while it closes it
        self.assertTrue(playing())
        self.assertTrue(p2p_leave.leaving(Kodi(FILM + '/film.mkv', home), home))
        self.assertFalse(playing())
        self.assertTrue(p2p_direct.watched(lambda: True, home, 'http://127.0.0.1:50001/next')())      # the next film is not touched
        other = Home(**{p2p_direct.FILE: FILM})
        self.assertFalse(p2p_leave.leaving(Kodi('http://host/live.m3u8', other), other))
        self.assertNotIn(p2p_direct.LEAVE, other.props)

    def test_it_never_raises_and_gives_up_on_a_kodi_that_answers_nothing(self):
        home = Home(**{p2p_direct.FILE: FILM})
        kodi = Kodi(FILM + '/film.mkv', home)
        kodi.executebuiltin = lambda line, *wait: None
        self.assertTrue(p2p_leave.first(kodi, home, limit=0.2))
        self.assertFalse(p2p_leave.first(object(), home))


class EveryStart(unittest.TestCase):
    """Every script of ours that starts a video stops or lets go of a P2P film first (a new one belongs in this list)."""
    MIGRATION = ROOT.parent
    BEFORE = {      # file: how many places must have p2p_leave just above them
        'bundled-bootstrap/files_browser.py': 1, 'bundled-bootstrap/library_manager.py': 1, 'bundled-bootstrap/library_status.py': 1,
        'bundled-bootstrap/anticipated_bell.py': 1, 'bundled-bootstrap/favourites_import_page.py': 1, 'bundled-bootstrap/resources/lib/elementum_cloud.py': 1,
        'bundled-bootstrap/p2p_page.py': 1, 'bundled-bootstrap/sports_live.py': 1, 'bundled-bootstrap/resources/lib/sports_jet.py': 1,
        'bundled-bootstrap/live.py': 1, 'bundled-bootstrap/transfers.py': 1, 'bundled-bootstrap/resources/lib/own_play.py': 3,
        'import-overlays/plugin.video.kodi.ios.watch/default.py': 1,
    }

    def test_each_of_them(self):
        for name, count in self.BEFORE.items():
            text = shared_files.path(name).read_text(encoding='utf-8')
            self.assertGreaterEqual(text.count("__import__('p2p_leave')"), count, name)

    MAY = {      # a Player.stop() that stays, and why
        'p2p_leave.py': 'the shared stop itself: a window that is not there',
        'backup_playback.py': 'phones; on Windows its stop() hands over the builtin',
        'subtitle_test.py': 'the sample is a file on the device',
    }

    def test_no_script_of_ours_stops_the_player_by_itself(self):
        """Player.stop() keeps Python locked for as long as Kodi waits for a server: use p2p_leave.stop(xbmc), or p2p_leave.first(xbmc) before it."""
        found, may = [], set()
        for path in sorted(self.MIGRATION.rglob('*.py')):
            inside = path.relative_to(self.MIGRATION)
            if str(inside).startswith('shared-flat') or {'preserved', 'own-extractors', 'tests', 'probe'} & set(inside.parts):      # android/probe: the test rig's own script, never in an app
                continue
            text = path.read_text(encoding='utf-8', errors='replace')
            if '.stop' not in text:
                continue
            tree = ast.parse(text)
            guarded = set()
            for node in ast.walk(tree):      # `first(xbmc) or player.stop()` and `if not first(xbmc): player.stop()`
                head = node.test if isinstance(node, ast.If) else node if isinstance(node, ast.BoolOp) else None
                if head is not None and re.search(r"p2p_leave.*first\(|_leave_p2p\(", ast.unparse(head)):
                    guarded |= {id(one) for one in ast.walk(node)}
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr == 'stop' and id(node) not in guarded and re.search(r'(^|\.)[pP]layer(\(\))?$', ast.unparse(node.value)):
                    if path.name in self.MAY:
                        may.add(path.name)
                    else:
                        found.append('%s:%d' % (inside.as_posix(), node.lineno))
        self.assertEqual(found, [])
        self.assertEqual(may, set(self.MAY))      # nothing in the list that is no longer true

    def test_the_shared_stop(self):
        """Also with a film Kodi is still opening (it does not play yet) and with one from our own server, and on the phones too: nothing there waits with Python locked."""
        for file, playing in (('http://127.0.0.1:50001/live.m3u8', True), ('', False)):
            for system in ('nt', 'posix'):
                home = Home()
                kodi = Kodi(file, home)
                player = mock.Mock(isPlaying=lambda: playing, getPlayingFile=lambda: file)
                with mock.patch.object(p2p_leave.os, 'name', system):
                    p2p_leave.stop(kodi, player, home, limit=0.2)
                self.assertEqual((player.stop.call_count, kodi.posted[0]), (0, 'PlayerControl(Stop)'), (file, system))

    def test_every_yes_to_kodi_from_our_plugin_lets_go_first(self):
        watch = self.MIGRATION / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib'
        for path in (watch / 'ios_library.py', watch / 'ios_onepace.py', ROOT / 'resources/lib/own_play.py'):
            lines = path.read_text(encoding='utf-8').splitlines()
            for number, line in enumerate(lines):
                if 'setResolvedUrl(handle, True' in line or 'setResolvedUrl(handle,True' in line:
                    self.assertRegex(lines[number - 2] + lines[number - 1], r'let_go\(xbmc\)|leaving\(xbmc\)', '%s:%d' % (path.name, number + 1))

if __name__ == '__main__':
    unittest.main()
