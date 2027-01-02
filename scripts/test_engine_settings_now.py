"""A reload gives the engine what is written now, and settings its log shows it did not take are never noted as taken. Stand-ins only: no request, no Kodi, no engine."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.LIB)]
import engine_ready  # noqa: E402
import engine_reload  # noqa: E402
import windows_payload  # noqa: E402

BODY = b'''    def GetAllSettings(self):
        settings = []
        settingsFile = os.path.join(ADDON_PATH, "resources", "settings.xml")
        with open(settingsFile, 'r') as settingsStr:
            fileContent = settingsStr.read()
            keyType = re.findall(r".*id=\\"(\\w+)\\".*type=\\"(\\w+)\\"(.*option=\\"(\\w+)\\")?", fileContent)
        for key, _type, optgroup, option in keyType:
            settings.append({
                "key": key,
                "type": _type,
                "option": option,
                "value": ADDON.getSetting(key)
            })
        return settings
'''


class Written(unittest.TestCase):
    def test_the_engine_gets_the_written_values_from_an_addon_that_keeps_old_ones(self):
        pairs, = [p for _, name, p in windows_payload.HOLD_PATCHES if name.endswith('/rpc.py')]
        code = BODY
        for old, new in pairs:
            self.assertEqual(code.count(old), 1)
            code = code.replace(old, new)
        store = {'disable_dht': 'true', 'port': '1'}

        class Addon:
            def __init__(self, ident=None):
                self.kept = dict(store)

            def getSetting(self, key):
                return self.kept[key]
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, 'resources'))
            Path(folder, 'resources', 'settings.xml').write_text('<setting id="disable_dht" type="bool"/>\n<setting id="port" type="number"/>\n')
            log = types.SimpleNamespace(warning=lambda text: None)
            space = {'os': os, 're': __import__('re'), 'ADDON': Addon(), 'ADDON_ID': 'x', 'ADDON_PATH': folder, 'log': log, 'translatePath': lambda path: os.path.join(folder, 'mine.xml')}
            exec(b'class R:\n' + code, space)
            kodi = types.ModuleType('kodi_six')
            kodi.xbmcaddon = types.SimpleNamespace(Addon=Addon)
            read = lambda: {row['key']: row['value'] for row in space['R']().GetAllSettings()}
            with mock.patch.dict(sys.modules, {'kodi_six': kodi}):
                store['port'] = '2'      # written, and the file cannot be read: the fresh Addon alone
                self.assertEqual(read(), {'disable_dht': 'true', 'port': '2'})
                Path(folder, 'mine.xml').write_text('<settings><setting id="disable_dht">false</setting></settings>')
                self.assertEqual(read(), {'disable_dht': 'false', 'port': '2'})


class Shut(unittest.TestCase):
    def shut(self, *answers):
        kept, told, answers = {}, [], list(answers)
        home = types.SimpleNamespace(getProperty=lambda k: kept.get(k, ''), setProperty=kept.__setitem__, clearProperty=lambda k: kept.pop(k, None))
        net = types.SimpleNamespace(lock=lambda get, put: ['disable_dht'])
        want = types.SimpleNamespace(off=lambda: False, starting=lambda: False)
        with mock.patch.dict(sys.modules, {'engine_net': net, 'engine_want': want}), mock.patch.object(engine_reload, 'signature', lambda path=None: 'now'), \
                mock.patch.object(engine_reload, 'AGAIN', 0), mock.patch.object(engine_ready, 'mark', lambda: {'log': 0}), mock.patch.object(engine_ready, 'locked', lambda sizes: answers.pop(0)):
            engine_reload.shut(None, None, home=home, send=told.append)
            return len(told), engine_reload.has(home)

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_it_is_told_once_more_and_never_noted_when_the_log_shows_the_old_settings(self):
        self.assertEqual(self.shut(True), (1, True))
        self.assertEqual(self.shut(False, True), (2, True))
        self.assertEqual(self.shut(False, False), (2, False))

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_a_lock_the_log_says_nothing_about_is_not_noted(self):
        self.assertEqual(self.shut(None), (1, False))

    def opened(self, *proofs):
        kept, told, proofs = {}, [], list(proofs)
        home = types.SimpleNamespace(getProperty=lambda k: kept.get(k, ''), setProperty=kept.__setitem__, clearProperty=lambda k: kept.pop(k, None))
        with mock.patch.object(engine_reload, 'signature', lambda path=None: 'now'), mock.patch.object(engine_reload, 'AGAIN', 0), \
                mock.patch.object(engine_ready, 'mark', lambda: {'log': 0}), mock.patch.object(engine_ready, 'proof', lambda *a, **k: proofs.pop(0)):
            missing = engine_reload.opened({}, '5', True, lambda seconds: False, home=home, send=told.append)
            return len(told), missing, engine_reload.has(home)

    def test_an_opening_is_noted_only_when_the_log_shows_all_of_it(self):
        self.assertEqual(self.opened([]), (1, [], True))
        self.assertEqual(self.opened(['DHT allowed'], []), (2, [], True))
        self.assertEqual(self.opened(['the forwarded port open'], ['the forwarded port open']), (2, ['the forwarded port open'], False))
        self.assertEqual(self.opened(['DHT started']), (1, ['DHT started'], False))

    def test_no_answer_is_no_proof(self):
        def refuse(url):
            raise OSError
        with mock.patch.object(engine_reload, 'signature', lambda path=None: 'now'):
            home = types.SimpleNamespace(getProperty=lambda k: '', setProperty=lambda k, v: None, clearProperty=lambda k: None)
            self.assertIsNone(engine_reload.opened({}, '', True, lambda s: False, home=home, send=refuse))

    def test_the_log_is_read_after_the_last_reload(self):
        text = 'Reloading configuration...\n DisableDHT: true,\nReloading configuration...\n DisableDHT: %s,\n'
        for said, answer in (('true', True), ('false', False), ('', None)):
            with mock.patch.object(engine_ready, '_since', lambda sizes: [text % said]):
                self.assertIs(engine_ready.locked({}, limit=0), answer)


@unittest.skipUnless((Path(os.environ.get('PROVIDER_FIXTURES') or '.') / 'plugin.video.elementum.zip').is_file(), 'needs the published Elementum')
class Published(unittest.TestCase):
    """The published Elementum with our lines in it, run with a stand-in Kodi. Its engine is not started."""
    def setUp(self):
        import zipfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        with zipfile.ZipFile(Path(os.environ['PROVIDER_FIXTURES']) / 'plugin.video.elementum.zip') as z:
            for name in z.namelist():
                if name.endswith(('.py', '.po', 'settings.xml')) and '..' not in name:
                    z.extract(name, self.root)
        windows_payload.patch_file_pick(self.root)
        self.assertEqual(len(windows_payload.patch_engine_hold(self.root)), 7)
        self.site = self.root / 'plugin.video.elementum/resources/site-packages/elementum'

    def module(self, name, **known):
        """One of its files on its own: every import it makes is a stand-in unless given."""
        fakes = {'elementum.' + n: mock.MagicMock() for n in ('addon', 'logger', 'osarch', 'util', 'config', 'daemon', 'provider', 'rpc', 'settings_file')}
        fakes.update({'elementum': mock.MagicMock(), 'kodi_six': mock.MagicMock(), 'six': mock.MagicMock(), 'six.moves': mock.MagicMock()})
        fakes.update(known)
        space = {'__name__': 'elementum.' + name, '__file__': str(self.site / (name + '.py'))}
        patcher = mock.patch.dict(sys.modules, fakes)
        patcher.start()
        self.addCleanup(patcher.stop)
        exec(compile((self.site / (name + '.py')).read_text(encoding='utf-8'), name, 'exec'), space)
        return space

    def test_the_engine_is_never_started_from_a_settings_file(self):
        space = self.module('settings_file')
        self.assertIsNone(space['write_settings_file']())
        text = (self.site / 'daemon.py').read_text(encoding='utf-8')
        self.assertIn('if config_file and force_library', text)      # without a file: neither -configPath nor its environment name
        self.assertIn('if config_file and library_supports_config_path', text)
        for path in self.site.glob('*.py'):
            if path.name != 'settings_file.py':
                self.assertNotIn('_write_settings_file', path.read_text(encoding='utf-8'))

    def test_a_changed_setting_goes_through_our_part(self):
        class Kodi:
            Monitor = object
            log = staticmethod(lambda *a: None)
        settings, hold = {'disable_dht': 'false'}, mock.MagicMock()
        six = mock.MagicMock(xbmc=Kodi)
        space = self.module('monitor', kodi_six=six, xbmc=Kodi, engine_hold=hold)
        reads, calls = [], []
        monitor = object.__new__(space['ElementumMonitor'])
        monitor.read_settings = lambda: reads.append(1) or dict(settings)
        monitor.current_settings = dict(settings)
        space['call_elementum'] = lambda url, timeout=None: calls.append(url)
        hold.off.return_value, hold.settings_changed.return_value = False, True
        settings['disable_dht'] = 'true'
        monitor.onSettingsChanged()
        self.assertEqual((calls, monitor.current_settings), ([], {'disable_dht': 'true'}))      # ours saw to it
        hold.off.return_value = True
        monitor.onSettingsChanged()
        self.assertEqual(hold.settings_changed.call_count, 1)
        hold.off.return_value, hold.settings_changed.return_value = False, False      # ours could not: Elementum's own way
        settings['disable_dht'] = 'false'
        monitor.onSettingsChanged()
        self.assertEqual(len(calls), 2)
        monitor.batch = True
        hold.settings_changed.reset_mock()
        monitor.onSettingsChanged()
        hold.settings_changed.assert_not_called()

    def test_its_own_words_are_all_known(self):
        sys.path.insert(0, str(ROOT / 'migration/windows'))
        import file_pick
        self.addCleanup(setattr, file_pick, '_texts', None)
        words = file_pick.texts(self.root / 'plugin.video.elementum/resources/language')
        self.assertGreater(min(len(rows) for rows in words.values()), 14)
        self.assertTrue(all('%s' in row for number, rows in words.items() if number != file_pick.PAUSED for row in rows))


if __name__ == '__main__':
    unittest.main()
