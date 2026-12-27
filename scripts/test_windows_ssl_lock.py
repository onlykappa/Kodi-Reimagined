"""Python 3.8 sets `_ssl` up twice when two add-ons load it first at the same moment, and a later secure-connection error then reads freed memory (the 1.3 start crash).
The build puts a process-wide lock around that first load in the ssl.py we ship. No Kodi; the race itself is run with test-tools/ssl_race.py."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_initialize as wi  # noqa: E402

SHIPPED = 'import os\nimport sys\nimport _ssl             # if we can\'t import it, let the error propagate\nloaded = _ssl\n'


class Lock(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.install = Path(temp.name)
        self.path = self.install / 'system/python/Lib/ssl.py'
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(SHIPPED.replace('\n', '\r\n').encode())

    def test_the_bare_import_is_replaced_once_and_the_result_runs(self):
        wi.lock_first_ssl_load(self.install)
        text = self.path.read_text(encoding='utf-8')
        self.assertNotIn('\nimport _ssl ', text)
        wi.lock_first_ssl_load(self.install)
        self.assertEqual(self.path.read_text(encoding='utf-8'), text)
        space = {}
        exec(compile(text, 'ssl.py', 'exec'), space)
        self.assertEqual(space['loaded'].__name__, '_ssl')
        self.assertEqual([p for p in Path(os.environ.get('TEMP', '.')).glob('kodi-ssl-%d.lock' % os.getpid())], [])

    def test_a_later_add_on_gets_the_first_set_up_again_not_a_new_one(self):
        """What Python 3.8 does when the first add-on ends: it forgets `_ssl`, and the next load must not set it up again."""
        import gc
        wi.lock_first_ssl_load(self.install)
        code = compile(self.path.read_text(encoding='utf-8'), 'ssl.py', 'exec')
        shared = gc.get_referents(type(sys).__dict__)[0]
        before = sys.modules.pop('_ssl', None)

        def restore():
            shared.pop('_kodi_ssl_kept', None)
            if before is not None:
                sys.modules['_ssl'] = before
        self.addCleanup(restore)
        first, later = {}, {}
        exec(code, first)
        del sys.modules['_ssl']
        exec(code, later)
        self.assertIs(later['loaded'].SSLError, first['loaded'].SSLError)
        self.assertIs(sys.modules['_ssl'], later['loaded'])

    def test_an_unexpected_ssl_py_stops_the_build(self):
        self.path.write_text('import os\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            wi.lock_first_ssl_load(self.install)

    def test_the_stage_step_uses_it(self):
        source = Path(wi.__file__).read_text(encoding='utf-8')
        self.assertIn('lock_first_ssl_load(install)', source[source.index('def _stage('):source.index('def stage(')])


if __name__ == '__main__':
    unittest.main()
