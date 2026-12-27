"""A reload gives the engine what is written now, and settings its log shows it did not take are never noted as taken. Stand-ins only: no request, no Kodi, no engine."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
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


if __name__ == '__main__':
    unittest.main()
