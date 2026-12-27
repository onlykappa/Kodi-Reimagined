#!/usr/bin/env python3
"""The fake repository builds a well-formed Kodi repository (scripts/fake_repo.py), made of local dummy add-ons only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import importlib.util
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('fake_repo', ROOT / 'scripts/fake_repo.py')
fake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fake)


class FakeRepo(unittest.TestCase):
    def build(self, update=False):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        fake.build(folder.name, update)
        return Path(folder.name)

    def test_listing_checksum_and_zips_agree(self):
        folder = self.build()
        listing = (folder / 'addons.xml').read_text(encoding='utf-8')
        self.assertEqual((folder / 'addons.xml.md5').read_text(encoding='ascii'), hashlib.md5(listing.encode('utf-8')).hexdigest())
        ids = {a.get('id'): a.get('version') for a in ET.fromstring(listing.split('?>', 1)[1]).findall('addon')}
        self.assertEqual(set(ids), {s[0] for s in fake.SPECS} | {fake.REPO_ID})
        for ident, version in ids.items():
            with zipfile.ZipFile(folder / ident / ('%s-%s.zip' % (ident, version))) as z:
                inner = ET.fromstring(z.read('%s/addon.xml' % ident).decode('utf-8').split('?>', 1)[1])
                self.assertEqual((inner.get('id'), inner.get('version')), (ident, version))

    def test_python_files_compile_and_settings_parse(self):
        folder = self.build()
        for ident, *_ in fake.SPECS:
            with zipfile.ZipFile(folder / ident / ('%s-1.0.0.zip' % ident)) as z:
                for name in z.namelist():
                    text = z.read(name)
                    if name.endswith('.py'):
                        compile(text.decode('utf-8'), name, 'exec')
                    if name.endswith('settings.xml'):
                        ET.fromstring(text.decode('utf-8').split('?>', 1)[1])

    def test_films_a_show_and_a_title_only_item(self):
        """The three kinds the page about a title is tried with; Play resolves to the clip inside the add-on."""
        import types
        rows, resolved = [], []

        class Tag:
            def __init__(self):
                self.facts = {}

            def __getattr__(self, name):
                return lambda value: self.facts.__setitem__(name[3:], value)

        class Item:
            def __init__(self, label='', path=''):
                self.label, self.path, self.tag, self.art = label, path, None, {}

            def getVideoInfoTag(self):
                self.tag = self.tag or Tag()
                return self.tag

            def setArt(self, art):
                self.art = art

            def setProperty(self, *pair):
                pass

        gui = types.SimpleNamespace(Dialog=lambda: None, ListItem=Item)
        plugin = types.SimpleNamespace(addDirectoryItem=lambda h, url, item, folder=False: rows.append((url, item, folder)), setContent=lambda *a: None,
                                       endOfDirectory=lambda *a, **k: None, setResolvedUrl=lambda h, ok, item: resolved.append(item.path))
        fakes = {'xbmc': types.SimpleNamespace(Actor=lambda *a: a), 'xbmcgui': gui, 'xbmcplugin': plugin}
        with mock.patch.dict(sys.modules, fakes), mock.patch.object(sys, 'argv', ['plugin://plugin.video.fake.dialogs/', '1', '']):
            space = {'__name__': 'fake_default'}
            exec(compile(fake.DIALOGS, 'default.py', 'exec'), space)
            rows.clear()
            space['run']('films')
            self.assertEqual([(i.label, folder, i.tag.facts['MediaType'] if i.tag else '') for _, i, folder in rows],
                             [('Fake film', False, 'movie'), ('Fake show', True, 'tvshow'), ('Only a title', False, '')])
            self.assertEqual(rows[2][1].art, {})
            rows.clear()
            space['run']('season')
            self.assertEqual([i.tag.facts['Episode'] for _, i, _ in rows], [1, 2, 3, 4])
            space['run']('play')
        folder = self.build()
        with zipfile.ZipFile(folder / 'plugin.video.fake.dialogs' / 'plugin.video.fake.dialogs-1.0.0.zip') as z:
            self.assertIn(resolved[0].replace('special://home/addons/', ''), z.namelist())
            data = z.read('plugin.video.fake.dialogs/resources/clip.avi')
        self.assertEqual((data[:4], int.from_bytes(data[4:8], 'little'), data[8:12]), (b'RIFF', len(data) - 8, b'AVI '))

    def test_update_offers_a_newer_version_and_keeps_the_old_zip(self):
        folder = self.build(update=True)
        listing = (folder / 'addons.xml').read_text(encoding='utf-8')
        self.assertIn('id="plugin.video.fake.dialogs" name="Fake dialogs" version="1.0.1"', listing)
        self.assertTrue((folder / 'plugin.video.fake.dialogs' / 'plugin.video.fake.dialogs-1.0.0.zip').is_file())

    def test_dependency_is_in_the_same_repository_and_the_address_is_this_pc(self):
        folder = self.build()
        listing = (folder / 'addons.xml').read_text(encoding='utf-8')
        self.assertIn('<import addon="script.module.fake.lib" version="1.0.0"/>', listing)
        self.assertTrue(fake.URL.startswith('http://127.0.0.1:'))
        self.assertNotIn('0.0.0.0', (ROOT / 'scripts/fake_repo.py').read_text(encoding='utf-8').split('def serve')[1].split('def main')[0].replace("never 0.0.0.0", ''))


if __name__ == '__main__':
    unittest.main()
