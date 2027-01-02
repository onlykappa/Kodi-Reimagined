"""Quit closes Kodi at once (Sir, 2026-12-23): what is saved first, what is ended with it, and a real run with stand-in programs."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(BOOT))
import quitter
import shared_files


class Home(dict):
    def getProperty(self, key):
        return self.get(key, '')

    def setProperty(self, key, value):
        self[key] = value


class Rules(unittest.TestCase):
    def test_kodi_is_ended_only_when_everything_is_saved(self):
        self.assertFalse(quitter.safe(1.9, 0, None, False, False, False))          # Kodi's settings are not on disk yet
        self.assertFalse(quitter.safe(0.2, 0, 0.1, False, False, False))
        self.assertTrue(quitter.safe(0.5, 0, 0.1, False, False, False))
        self.assertFalse(quitter.safe(0.9, 0, 0.1, True, False, False))            # a film: its place goes to the database after the settings
        self.assertTrue(quitter.safe(1.2, 0, 0.1, True, False, False))
        self.assertFalse(quitter.safe(1.0, 0, 0.1, False, False, True))            # Elementum is still closing
        self.assertTrue(quitter.safe(1.3, 0, 0.1, False, False, True))
        self.assertFalse(quitter.safe(1.5, 0, 0.1, False, True, False))            # the TV is being told to stop
        self.assertTrue(quitter.safe(1.9, 0, 0.1, False, True, False))

    def test_only_this_kodis_own_programs_end_with_it(self):
        rows = [(21, 11, r'C:\Kodi\addons\x\bin\ffmpeg.exe'), (11, 5, r'C:\Kodi\portable_data\userdata\addon_data\plugin.video.elementum\bin\elementum.exe'), (12, 5, r'c:\kodi\addons\x\bin\ffmpeg.exe'),
                (13, 5, r'C:\Program Files\Browser\browser.exe'), (14, 5, r'C:\Kodi\portable_data\userdata\addon_data\b\Kodi-Reimagined-Setup.exe'),
                (15, 9, r'C:\Kodi\addons\x\bin\ffmpeg.exe'), (16, 5, ''), (17, 5, r'C:\Kodi2\elementum.exe')]
        self.assertEqual(quitter.ours(rows, 5, (r'C:\Kodi',)), [21, 11, 12])

    def test_the_command(self):
        self.assertEqual(quitter.command(5, (11, 12), 2), 'cmd /d /s /c "ping -n 3 127.0.0.1 >nul & taskkill /F /T /PID 11 /PID 12 >nul 2>&1 & taskkill /F /PID 5 >nul 2>&1"')
        self.assertTrue(quitter.command(5, (), 0, (r'C:\My Kodi\kodi.exe', ['-p'])).endswith('taskkill /F /PID 5 >nul 2>&1 && ping -n 2 127.0.0.1 >nul && start "" "C:\\My Kodi\\kodi.exe" -p"'))
        self.assertEqual(quitter.flags('"C:\\a -x b\\kodi.exe"  -p --debug & calc'), ['-p', '--debug'])
        self.assertEqual(quitter.flags('./kodi.exe'), [])


class Engine(unittest.TestCase):
    def test_it_is_paused_and_then_closed_also_when_the_pause_is_not_answered(self):
        asked = []

        def opener(url, timeout):
            asked.append(url.split('/', 3)[3])
            raise OSError
        quitter.shut_engine(5, opener)
        self.assertEqual(asked, ['torrents/pause', 'shutdown'])

    def test_from_the_quit_on_the_engine_is_off_and_not_wanted(self):
        sys.path.insert(0, str(shared_files.LIB))
        import engine_want
        self.assertEqual(quitter.QUITTING, engine_want.QUITTING)
        home = Home({engine_want.STATE: engine_want.UP, engine_want.ASKED: '99999999999'})
        if os.name == 'nt':
            self.assertFalse(engine_want.off(home))
            home.setProperty(quitter.QUITTING, '1')
            self.assertTrue(engine_want.off(home))
            self.assertFalse(engine_want.wanted(home=home))


class Fake(object):
    """Windows, with one window; `reopened`: after how many looks a new Kodi shows the old window again."""
    def __init__(self, engine_ends=0, reopened=None):
        self.look, self.hidden, self.looks, self.engine_ends, self.reopened = self, [], 0, engine_ends, reopened
        self.visible = True

    def long(self, path):
        return path

    def windows(self):
        self.looks += 1
        if self.looks == self.reopened:
            self.visible = True
        return [7] if self.visible else []

    def show(self, handles, on):
        if handles:
            self.hidden.append(on)
            self.visible = on

    def processes(self):
        return []

    def end(self, children):
        self.ended = self.clock()

    def running(self, pid):
        return False

    def command_line(self):
        return '"C:\\Kodi\\kodi.exe" -p'


class Finish(unittest.TestCase):
    def go(self, system=None, restart=False, film=False, save_at=0.05, home=None):
        with tempfile.TemporaryDirectory() as folder:
            clock, lines, home = [time.time()], [], Home() if home is None else home
            start, settings = clock[0], Path(folder, 'guisettings.xml')
            settings.write_text('x')
            os.utime(settings, (start - 90, start - 90))

            def sleep(seconds):
                clock[0] += seconds
                if save_at is not None and clock[0] - start >= save_at and settings.stat().st_mtime < start - 1:
                    os.utime(settings, (clock[0], clock[0]))
            system = system or Fake()
            system.clock = lambda: round(clock[0] - start, 1)
            quitter.finish(home, folder, folder, restart, film, lambda text: None, system=system, popen=lambda line, **kw: lines.append((round(clock[0] - start, 1), line)),
                           clock=lambda: clock[0], sleep=sleep)
            return lines, system.ended

    def test_a_quit_ends_within_a_second_and_the_second_process_is_set_first(self):
        lines, ended = self.go()
        self.assertEqual((len(lines), lines[0][0]), (1, 0.0))
        self.assertIn('ping -n 3 ', lines[0][1])
        self.assertLess(ended, 0.6)
        self.assertLess(self.go(film=True)[1], 1.3)

    def test_a_quit_marks_the_engine_as_not_wanted(self):
        home = Home()
        self.go(home=home)
        self.assertEqual(home.getProperty(quitter.QUITTING), '1')

    def test_settings_never_seen_waits_for_the_limit(self):
        self.assertGreaterEqual(self.go(save_at=None)[1], quitter.LIMIT)

    def test_a_press_on_the_exit_card_sets_no_second_guard(self):
        self.assertEqual(self.go(home=Home({quitter.QUIT: 'quit'}))[0], [])

    def test_kodi_opened_again_while_the_old_one_closes_opens(self):
        system = Fake(reopened=5)
        lines = self.go(system)[0]
        self.assertIn('kodi.exe" -p"', lines[1][1])
        self.assertEqual(system.hidden, [False, False])
        self.assertIn('kodi.exe" -p"', self.go(restart=True)[0][1][1])


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Real(unittest.TestCase):
    def test_a_stand_in_kodi_and_its_program_are_gone_within_two_seconds_but_a_strangers_program_stays(self):
        self.quit(True, 1.7)

    def test_a_slow_quit_spares_the_same_programs(self):
        """The settings are never seen saved: the second process (taskkill) and this one end Kodi at the limit."""
        self.quit(False, quitter.LIMIT + 2.5)

    def quit(self, saved, most):
        """Beside the engine and a stranger: an update's Setup (in the profile) and Try again (in the program's folder), both started by Kodi, both needed after it."""
        import shutil
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            root = Path(folder, 'My Kodi')
            root.mkdir()
            ping = Path(os.environ['SystemRoot'], 'System32', 'PING.EXE')
            for name in ('engine.exe', 'Kodi-Reimagined-Setup-x64.exe', 'again.exe'):
                shutil.copy(ping, root / name)
            code = textwrap.dedent('''
                import os, subprocess, sys, time
                sys.path.insert(0, %r)
                import quitter
                class Home(dict):
                    getProperty = lambda s, k: s.get(k, '')
                    setProperty = dict.__setitem__
                own = subprocess.Popen([r'%s', '-n', '60', '127.0.0.1'], stdout=subprocess.DEVNULL)
                other = subprocess.Popen([r'%s', '-n', '20', '127.0.0.1'], stdout=subprocess.DEVNULL)
                setup, again = [subprocess.Popen([os.path.join(r'%s', name), '-n', '20', '127.0.0.1'], stdout=subprocess.DEVNULL) for name in ('Kodi-Reimagined-Setup-x64.exe', 'again.exe')]
                time.sleep(0.3)
                print(own.pid, other.pid, setup.pid, again.pid, flush=True)
                if %r: open(r'%s', 'w').write('x')
                quitter.finish(Home({quitter.KEEP: str(again.pid)}), r'%s', r'%s', False, False, lambda text: print(text, flush=True))
                time.sleep(30)
            ''') % (str(BOOT), root / 'engine.exe', ping, root, saved, root / 'guisettings.xml', root, root)
            kodi = subprocess.Popen([sys.executable, '-B', '-c', code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            own, *others = [int(x) for x in kodi.stdout.readline().split()]
            began = time.monotonic()
            kodi.wait(10)
            took, said = time.monotonic() - began, kodi.stdout.readline()
            if not saved:
                time.sleep(1.5)      # the second process has had its turn too
            system = quitter.Windows()
            try:
                self.assertLess(took, most, said)
                self.assertFalse(self.alive(own))
                self.assertEqual([self.alive(x) for x in others], [True] * 3)
            finally:
                for other in others:
                    subprocess.run(['taskkill', '/F', '/PID', str(other)], capture_output=True)
                kodi.stdout.close()

    @staticmethod
    def alive(pid):
        return str(pid) in subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'], capture_output=True, text=True).stdout


if __name__ == '__main__':
    unittest.main()
