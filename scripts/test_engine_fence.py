"""No test may reach the torrent engine on this PC, however it is started. Nothing here sends a byte there: a connect is refused before it leaves the process."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'migration/bundled-bootstrap/resources/lib'
WORDS = 'a test may not reach the engine'
# Tries the engine's port and says what happened. Nothing is sent even where it is not refused.
TRY = ("import socket\n"
       "s = socket.socket(); s.settimeout(1)\n"
       "try:\n    s.connect(('127.0.0.1', 18220)); print('CONNECTED')\n"
       "except OSError as error:\n    print(error)\n")


class Fence(unittest.TestCase):
    def refused(self, work):
        with self.assertRaises(OSError) as caught:
            work()
        self.assertIn(WORDS, str(caught.exception))

    def test_a_socket_by_address_or_name(self):
        for host in ('127.0.0.1', 'localhost'):
            self.refused(lambda: socket.create_connection((host, 18220), 1))
        with socket.socket() as s:
            self.refused(lambda: s.connect_ex(('127.0.0.1', 18220)))

    def test_urllib_and_another_thread(self):
        self.refused(lambda: urllib.request.urlopen('http://127.0.0.1:18220/torrents/pause', timeout=1))
        import threading
        seen = []

        def work():
            try:
                socket.create_connection(('127.0.0.1', 18220), 1)
            except OSError as error:
                seen.append(str(error))
        thread = threading.Thread(target=work)
        thread.start()
        thread.join(5)
        self.assertIn(WORDS, seen[0])

    def test_other_ports_are_left_alone(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen(1)
            socket.create_connection(server.getsockname(), 2).close()

    def run_python(self, *args, cwd=None):
        return subprocess.run([sys.executable, '-B'] + list(args), cwd=cwd, capture_output=True, text=True, timeout=60)

    def test_the_engine_modules_bring_the_guard_without_the_line(self):
        for name in ('p2p_engine_rest', 'engine_reload', 'engine_net', 'p2p_test', 'peer_download', 'elementum_engine'):
            code = 'import sys\nsys.path.insert(0, %r)\nimport %s\n%s' % (str(LIB), name, TRY)
            for flags in ([], ['-I'], ['-S']):
                done = self.run_python(*flags, '-c', code)
                self.assertIn(WORDS, done.stdout, (name, flags, done.stderr))

    def test_however_a_test_file_is_started(self):
        with tempfile.TemporaryDirectory() as folder:
            scripts = Path(folder) / 'scripts'
            scripts.mkdir()
            shutil.copy(ROOT / 'scripts/engine_fence.py', scripts)
            line = Path(__file__).read_text(encoding='utf-8').splitlines()[1]
            probe = scripts / 'test_probe.py'
            probe.write_text(line + '\nimport unittest\n' + TRY + '\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        pass\n', encoding='utf-8')
            for args, cwd in (([str(probe)], None), (['test_probe.py'], scripts), (['-m', 'unittest', 'scripts.test_probe'], folder),
                              (['-m', 'unittest', 'test_probe'], scripts), (['-I', str(probe)], None)):
                done = self.run_python(*args, cwd=cwd)
                self.assertIn(WORDS, done.stdout, (args, done.stderr))

    def test_every_test_file_has_the_line(self):
        missing = [p.name for p in sorted((ROOT / 'scripts').glob('test_*.py')) if b'; import engine_fence  #' not in p.read_bytes()]
        self.assertEqual(missing, [], 'add the engine_fence line of test_engine_fence.py to these')

    def test_a_built_kodi_has_no_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'addons/service.kodi.ios.bootstrap/resources/lib'
            lib.mkdir(parents=True)
            shutil.copy(LIB / 'source_fence.py', lib)
            done = self.run_python('-c', 'import sys\nsys.path.insert(0, %r)\nimport source_fence\nprint(getattr(sys, "_engine_fence", False))' % str(lib))
            self.assertEqual(done.stdout.strip(), 'False', done.stderr)


if __name__ == '__main__':
    unittest.main()
