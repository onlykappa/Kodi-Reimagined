"""The engine's start buffer on the PC is small (Sir, 2026-12-25: "grab first peer, begin playing and then build the rest"): 1 MB at each end, and no download text over the picture,
set at the service start; a value the person chose stays. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import p2p_files  # noqa: E402

SERVICE = ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py'


class Retry(unittest.TestCase):
    def test_the_retry_numbers_are_written_only_when_there_is_no_file_or_an_empty_one(self):
        import tempfile
        import bootstrap
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'libtorrent.config'
            self.assertTrue(bootstrap.elementum_pc_retry(folder))
            self.assertEqual(file.read_text().split(), ['min_reconnect_time=5', 'peer_connect_timeout=7', 'max_failcount=6', 'close_redundant_connections=false', 'active_downloads=10', 'active_seeds=10'])
            file.write_text(bootstrap.ENGINE_RETRY_FIRST)      # written by the version before
            self.assertTrue(bootstrap.elementum_pc_retry(folder))
            self.assertIn('close_redundant_connections=false', file.read_text())
            self.assertFalse(bootstrap.elementum_pc_retry(folder))
            file.write_text(bootstrap.ENGINE_RETRY_SECOND)
            self.assertTrue(bootstrap.elementum_pc_retry(folder))
            self.assertIn('active_seeds=10', file.read_text())
            file.write_text('')
            self.assertTrue(bootstrap.elementum_pc_retry(folder))
            file.write_text('min_reconnect_time=30\n')
            self.assertFalse(bootstrap.elementum_pc_retry(folder))
            self.assertEqual(file.read_text(), 'min_reconnect_time=30\n')


class Buffer(unittest.TestCase):
    def start(self, value, end='4', overlay='true'):
        settings = {'buffer_size': value, 'end_buffer_size': end, 'enable_overlay_status': overlay}
        tree = ast.parse(SERVICE.read_text(encoding='utf-8'))
        code = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'shut_engine'], type_ignores=[])
        names = {}
        exec(compile(code, 'service', 'exec'), names)
        xbmc = types.SimpleNamespace(getCondVisibility=lambda c: True, log=lambda *a: None, LOGINFO=1, LOGWARNING=2)
        engine = types.SimpleNamespace(getSetting=lambda k: settings.get(k, ''), setSetting=settings.__setitem__)
        home = {}
        gui = types.SimpleNamespace(Window=lambda ident: types.SimpleNamespace(setProperty=lambda key, value: home.__setitem__((ident, key), value)))
        fake = {'xbmcaddon': types.SimpleNamespace(Addon=lambda *a: engine), 'xbmcvfs': types.SimpleNamespace()}
        with patch.dict(sys.modules, fake), patch.object(p2p_files, 'at_start', lambda *a: None), patch.object(sys, 'path', list(sys.path)):
            names['shut_engine'](xbmc, gui, ROOT, None, watch=False)
        self.assertEqual(home, {(10000, 'KodiIOS.EngineLocked'): '1'})      # the engine may start only after all of this
        self.overlay = settings['enable_overlay_status']
        return settings['buffer_size'], settings['end_buffer_size']

    def test_the_untouched_defaults_and_our_old_values_become_1_and_1(self):
        for value in ('20', '12', '4', ''):
            with self.subTest(value=value):
                self.assertEqual(self.start(value), ('1', '1'))

    def test_the_download_text_over_the_picture_is_off(self):
        self.start('20')
        self.assertEqual(self.overlay, 'false')

    def test_a_value_the_person_chose_stays(self):
        self.assertEqual(self.start('50', '10'), ('50', '10'))
        self.assertEqual(self.start('50'), ('50', '1'))


if __name__ == '__main__':
    unittest.main()
