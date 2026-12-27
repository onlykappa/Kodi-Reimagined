"""The five numbered subtitle fonts: the pins, the download (checked bytes, no network here), the install into the app and the short names Kodi's font list gets."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import build_customized_ipa as build  # noqa: E402
import fetch_subtitle_fonts as fetch  # noqa: E402
import settings_catalog as cat  # noqa: E402
import subtitle_style as st  # noqa: E402

LOCK = json.loads((ROOT / 'migration/subtitle-fonts/source-lock.json').read_text())


class Lock(unittest.TestCase):
    def test_five_numbered_fonts_with_pins_and_licences(self):
        fonts = LOCK['fonts']
        self.assertEqual([f['number'] for f in fonts], [1, 2, 3, 4, 5])
        for f in fonts:
            self.assertTrue(f['file'].startswith('%d-' % f['number']) and f['file'].endswith('.ttf'))
            self.assertEqual(len(f['sha256']), 64)
            self.assertEqual(len(f['license_sha256']), 64)
            self.assertRegex(f['url'], r'^https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/')   # pinned by commit, never a branch
            self.assertEqual(st.FONT_LABELS[f['file']], f['label'])
            self.assertLessEqual(len(f['label']), st.VALUE_CHARS)    # fits the Test subtitles panel

    def test_the_download_is_checked_against_the_pins_and_a_changed_byte_is_refused(self):
        bodies = {}
        for f in LOCK['fonts']:
            bodies[f['url']] = b'font-' + f['file'].encode()
            bodies[f['license_url']] = b'licence-' + f['file'].encode()
        lock = json.loads(json.dumps(LOCK))
        for f in lock['fonts']:
            f['sha256'] = hashlib.sha256(bodies[f['url']]).hexdigest()
            f['license_sha256'] = hashlib.sha256(bodies[f['license_url']]).hexdigest()
        with tempfile.TemporaryDirectory() as out:
            result = fetch.run(Path(out), lock=lock, get=lambda url: bodies[url], mirror=None)
            self.assertEqual(result['fonts'], [f['file'] for f in lock['fonts']])
            self.assertEqual(len(list((Path(out) / 'Fonts').glob('*.ttf'))), 5)
            self.assertEqual(len(list((Path(out) / 'licenses').glob('*.txt'))), 5)
        tampered = dict(bodies)
        tampered[lock['fonts'][0]['url']] = b'changed'
        with tempfile.TemporaryDirectory() as out, self.assertRaises(AssertionError):
            fetch.run(Path(out), lock=lock, get=lambda url: tampered[url], mirror=None)


class Install(unittest.TestCase):
    def test_the_fonts_and_licences_go_into_the_apps_media_folder(self):
        with tempfile.TemporaryDirectory() as t:
            src, base = Path(t) / 'in', Path(t) / 'AppHome'
            (src / 'Fonts').mkdir(parents=True)
            (src / 'licenses').mkdir()
            for f in LOCK['fonts']:
                (src / 'Fonts' / f['file']).write_bytes(b'x')
                (src / 'licenses' / (f['file'][:-4] + '-OFL.txt')).write_bytes(b'l')
            base.mkdir()
            names = build.install_fonts(src, base)
            self.assertEqual(names, sorted(f['file'] for f in LOCK['fonts']))
            self.assertTrue((base / 'media/Fonts/1-Inter.ttf').is_file())
            self.assertTrue((base / 'media/Fonts-licenses/1-Inter-OFL.txt').is_file())
            self.assertEqual(build.install_fonts(None, base), [])

    def test_the_picker_and_the_test_show_the_short_numbered_names(self):
        self.assertEqual(st.fit('3-OpenSans.ttf'), '3 Open Sans')
        self.assertEqual(cat.option_rows({'options': [{'label': '2-Roboto.ttf', 'value': '2-Roboto.ttf'}, {'label': 'Default', 'value': 'Default'}]}),
                         [('2 Roboto', '2-Roboto.ttf'), ('Default', 'Default')])


class RuntimeCopy(unittest.TestCase):
    def test_the_service_copies_the_fonts_where_kodi_lists_them_once(self):
        import subtitle_fonts as sf
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / 'xbmc', Path(t) / 'home'
            src.mkdir()
            for f in LOCK['fonts']:
                (src / f['file']).write_bytes(b'font')
            (src / 'readme.txt').write_bytes(b'x')
            self.assertEqual(sf.install(str(src), str(dst)), sorted(f['file'] for f in LOCK['fonts']))
            self.assertEqual(sf.install(str(src), str(dst)), [])   # already there: nothing copied again
            (src / '1-Inter.ttf').write_bytes(b'a longer font')
            self.assertEqual(sf.install(str(src), str(dst)), ['1-Inter.ttf'])
            self.assertEqual(sf.install(str(Path(t) / 'missing'), str(dst)), [])

    def test_the_picker_numbers_a_font_by_its_family_name_too(self):
        self.assertEqual(cat.option_rows({'options': [{'label': 'Atkinson Hyperlegible', 'value': 'x'}, {'label': 'Open Sans', 'value': 'y'}]}),
                         [('5 Atkinson', 'x'), ('3 Open Sans', 'y')])


if __name__ == '__main__':
    unittest.main()
