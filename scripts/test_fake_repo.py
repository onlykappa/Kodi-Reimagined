#!/usr/bin/env python3
"""The fake repository builds a well-formed Kodi repository (scripts/fake_repo.py), made of local dummy add-ons only."""
import hashlib
import importlib.util
import sys
import tempfile
import unittest
import zipfile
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
