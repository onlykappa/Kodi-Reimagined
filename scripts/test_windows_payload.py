"""Package input boundaries and Windows browser handoff."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import io
from pathlib import Path
import tempfile
import sqlite3
import unittest
import zipfile
import windows_payload
from windows_payload import extract, ROOT, provider_adapter, desktop_resolutions

spec=importlib.util.spec_from_file_location('windows_browser',ROOT/'migration/windows/native_open.py')
browser=importlib.util.module_from_spec(spec);spec.loader.exec_module(browser)


class PackageSafety(unittest.TestCase):
    def test_archive_cannot_escape_staging(self):
        for name in ('../outside','/absolute','addon/../../outside','C:/absolute','addon\\outside'):
            data=io.BytesIO()
            safe=name.replace('\\','/')
            with zipfile.ZipFile(data,'w') as z:z.writestr(safe,b'fixture')
            raw=data.getvalue().replace(safe.encode(),name.encode())
            with self.subTest(name=name),tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(ValueError):extract(raw,Path(folder))

    def test_source_symlink_is_rejected(self):
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z:
            entry=zipfile.ZipInfo('addon/link');entry.create_system=3;entry.external_attr=0o120777<<16
            z.writestr(entry,'../../outside')
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):extract(data.getvalue(),Path(folder))

    def test_provider_database_keeps_integrity_checks_and_closes_before_cleanup(self):
        import provider_addons
        provider_adapter(provider_addons)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.db'
            db=sqlite3.connect(path)
            db.execute('CREATE TABLE mappings(id INTEGER)');db.commit();db.close()
            data=path.read_bytes()
            provider_addons.validate_asset(data,{'format':'sqlite','tables':{'mappings':['id']},'bytes':len(data)})
            with self.assertRaises(ValueError):
                provider_addons.validate_asset(data,{'format':'sqlite','tables':{'other':['id']}})
        # Both success and failure paths must leave no locked temporary file.

    def test_only_web_urls_are_opened(self):
        for value in ('file:///C:/test','cmd:calc','https://example.com/\ncommand','https:///missing'):
            self.assertFalse(browser.allowed(value))
        self.assertTrue(browser.allowed('https://example.com/oauth?code=synthetic'))


class ScreenShape(unittest.TestCase):
    def test_only_one_1920_by_1080_shape_is_kept(self):
        import xml.etree.ElementTree as ET
        extension=ET.fromstring('<extension point="xbmc.gui.skin">'
            '<res aspect="9:16" default="false" folder="portrait" width="1080" height="1920"/>'
            '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080"/>'
            '<res aspect="3:2" default="false" folder="1080i" width="1620" height="1080"/>'
            '<res aspect="21:9" default="false" folder="1080i" width="2520" height="1080"/></extension>')
        kept=desktop_resolutions(extension)
        self.assertEqual(len(extension.findall('res')),1)
        self.assertEqual((kept.get('width'),kept.get('height'),kept.get('default')),('1920','1080','true'))

    def test_the_taller_canvases_of_screenshape_are_kept(self):
        """Owner 2026-12-20: the package removed the 3:2 and 16:10 canvases after screenshape added them, so a 3:2 laptop got a stretched 16:9 layout."""
        import xml.etree.ElementTree as ET
        extension=ET.fromstring('<extension point="xbmc.gui.skin">'
            '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080"/>'
            '<res aspect="16:10" default="false" folder="1080i" width="1920" height="1200"/>'
            '<res aspect="3:2" default="false" folder="1080i" width="1920" height="1280"/>'
            '<res aspect="3:2" default="false" folder="1080i" width="1620" height="1080"/></extension>')
        kept=desktop_resolutions(extension)
        shapes=[(r.get('width'),r.get('height'),r.get('default')) for r in extension.findall('res')]
        self.assertEqual(shapes,[('1920','1080','true'),('1920','1200','false'),('1920','1280','false')])
        self.assertEqual(kept.get('height'),'1080')

    def test_a_skin_without_that_shape_is_refused(self):
        import xml.etree.ElementTree as ET
        with self.assertRaises(ValueError):
            desktop_resolutions(ET.fromstring('<extension><res folder="1080i" width="1620" height="1080"/></extension>'))


class BurstShips(unittest.TestCase):
    def test_a_wrong_checksum_is_refused(self):
        real=windows_payload.review.fetch
        windows_payload.review.fetch=lambda url:b'not the pinned zip'
        try:
            with tempfile.TemporaryDirectory() as d,self.assertRaises(ValueError):
                windows_payload.add_burst(Path(d),[])
        finally:
            windows_payload.review.fetch=real

    def test_the_build_adds_burst_before_elementum_can_ask_for_it(self):
        text=(ROOT/'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn('add_burst(addons,receipts,output)',text)


class DeckPickerShips(unittest.TestCase):
    def test_the_windows_package_carries_the_deck_picker_the_download_fallback_loads(self):
        """Beta 5, live: every Windows download died with "No such file or directory ... resources/lib/deck_picker.py" (provider_fallback_hooks.download_follow loads it)."""
        text=(ROOT/'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn("boot/'resources/lib/deck_picker.py'",text)
        self.assertTrue((ROOT/'migration/deck-picker/deck_picker.py').is_file())

    def test_the_deck_page_gets_its_backdrop_and_close_pictures(self):
        text=(ROOT/'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn("'AddonWindow/white.png','Button/close.png'",text)

    def test_a_picker_that_cannot_load_does_not_stop_the_download(self):
        text=(ROOT/'migration/bundled-bootstrap/resources/lib/provider_fallback_hooks.py').read_text(encoding='utf-8')
        self.assertIn('except (ImportError,OSError):deck=None',text)


if __name__=='__main__':unittest.main()
