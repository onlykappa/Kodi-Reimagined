"""A script of ours never stops a P2P film with a call that waits inside Kodi (59 s frozen, measured 2026-12-26)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap'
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

    def test_anything_else_is_left_to_the_caller(self):
        for playing, prefix in (('http://host/live.m3u8', FILM), ('', FILM), ('http://host/live.m3u8', '')):
            home = Home(**{p2p_direct.FILE: prefix})
            kodi = Kodi(playing, home)
            self.assertFalse(p2p_leave.first(kodi, home))
            self.assertEqual(kodi.posted, [])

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
            text = (self.MIGRATION / name).read_text(encoding='utf-8')
            self.assertGreaterEqual(text.count("__import__('p2p_leave')"), count, name)

    def test_every_yes_to_kodi_from_our_plugin_lets_go_first(self):
        watch = self.MIGRATION / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib'
        for path in (watch / 'ios_library.py', watch / 'ios_onepace.py', ROOT / 'resources/lib/own_play.py'):
            lines = path.read_text(encoding='utf-8').splitlines()
            for number, line in enumerate(lines):
                if 'setResolvedUrl(handle, True' in line or 'setResolvedUrl(handle,True' in line:
                    self.assertRegex(lines[number - 2] + lines[number - 1], r'let_go\(xbmc\)|leaving\(xbmc\)', '%s:%d' % (path.name, number + 1))

if __name__ == '__main__':
    unittest.main()
