"""Own extractors (DEC-088): the MIT-licensed JetExtractors scrapers are vendored in migration/own-extractors and run
without the upstream remote config, whitelist check or scraper updater. Offline: Kodi modules are stubbed, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'migration/own-extractors'
sys.dont_write_bytecode = True


def stub_kodi():
    class Any:
        def __init__(self, *a, **k): pass
        def __getattr__(self, n): return lambda *a, **k: ''
    for name in ('xbmc', 'xbmcaddon', 'xbmcvfs', 'xbmcgui', 'xbmcplugin'):
        m = types.ModuleType(name)
        m.__getattr__ = lambda n: Any if n[:1].isupper() else (lambda *a, **k: '')
        for c in ('Addon', 'Monitor', 'Player', 'Dialog', 'ListItem'):
            setattr(m, c, Any)
        for lv in ('LOGDEBUG', 'LOGINFO', 'LOGWARNING', 'LOGERROR'):
            setattr(m, lv, 0)
        m.translatePath = lambda p: '/tmp/own-extractors-test'
        sys.modules[name] = m


# What the scrapers import from outside Python. Kodi ships them as add-ons; a PC may have none. Only a missing one gets an empty stand-in, enough for
# the modules to load and register (all these tests do): nothing here shows that a scraper works.
PACKAGES = {
    'bs4': (), 'cloudscraper': (), 'requests': ('adapters', 'sessions'), 'urllib3': ('util', 'util.ssl_'), 'six': ('moves',),
    'Crypto': ('Cipher', 'Util', 'Util.Padding', 'PublicKey'), 'Cryptodome': ('Cipher', 'Util', 'Util.Padding', 'PublicKey'),
    'cryptography': ('hazmat', 'hazmat.primitives', 'hazmat.primitives.ciphers', 'hazmat.primitives.ciphers.aead'),
}


class Empty:
    def __init__(self, *a, **k): pass
    def __getattr__(self, n): return Empty()
    def __call__(self, *a, **k): return Empty()


def stub_missing_packages():
    for top, inner in PACKAGES.items():
        if importlib.util.find_spec(top) is not None:
            continue
        for name in (top,) + tuple(top + '.' + part for part in inner):
            m = types.ModuleType(name)
            m.__path__ = []
            m.__getattr__ = lambda n: type(n, (Empty,), {}) if n[:1].isupper() else Empty()
            sys.modules[name] = m


class OwnExtractors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stub_kodi()
        stub_missing_packages()
        sys.path.insert(0, str(BASE))
        cls.pkg = importlib.import_module('ownextractors.extractor')
        cls.ex = importlib.import_module('ownextractors.extractors')

    def test_licence_kept(self):
        text = (BASE / 'LICENSE.md').read_text()
        self.assertIn('MIT License', text)
        self.assertIn('Permission is hereby granted', text)

    def test_no_obfuscated_or_remote_gate_files(self):
        for f in BASE.rglob('*.py'):
            t = f.read_text()
            self.assertNotIn('exec((_)', t, f)
            self.assertFalse(t.startswith('# obfuscated'), f)
        for gone in ('config.py', 'endpoints.py', 'scraper_updater.py'):
            self.assertFalse((BASE / 'ownextractors' / gone).exists(), gone)
        src = (BASE / 'ownextractors/extractor.py').read_text()
        for word in ('get_config', 'scraper_updater', 'check_for_updates'):
            self.assertNotIn(word, src)

    def test_extractors_register_without_remote_config(self):
        found = self.pkg.get_extractors()
        self.assertGreaterEqual(len(found), 50)
        self.assertEqual(len({e.__class__.__name__ for e in found}), len(found))

    def test_local_domains_override(self):
        domains = BASE / 'ownextractors/domains.json'
        self.assertEqual(json.loads(domains.read_text()), {})
        self.assertIsNotNone(self.pkg.get_extractor(self.pkg.get_extractors()[0].name))


if __name__ == '__main__':
    unittest.main()
