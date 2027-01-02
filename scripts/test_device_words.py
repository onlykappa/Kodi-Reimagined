"""The device a message names (owner, beta 12: 'Already downloaded ... on this iPhone' on Windows)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
from types import SimpleNamespace
from unittest import mock
import shared_files
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'import-overlays', 'plugin.video.kodi.ios.watch', 'resources', 'lib'))
sys.path.insert(0, str(shared_files.LIB))
import device_words
import elementum_download as dl
import ios_library, ios_remove, ios_watch_dialog as watch


class Words(unittest.TestCase):
    def test_a_message_names_this_pc_on_windows_and_the_phone_elsewhere(self):
        real = os.name
        try:
            for name, pc in (('nt', 'this PC'), ('posix', None)):
                os.name = name
                self.assertEqual(device_words.this_device(), pc or 'this iPhone')
                self.assertEqual(device_words.this_device('phone'), pc or 'this phone')
                self.assertEqual(dl.where({'source': 'local'}), 'on ' + (pc or 'this iPhone'))
                self.assertEqual(dl.where({'source': 'drive'}), 'on Google Drive')
        finally:
            os.name = real

    def on(self, name):
        return mock.patch.object(os, 'name', name)

    def test_the_library_rows_say_where_a_title_is(self):
        for name, local, both in (('posix', 'On this iPhone', 'iPhone and Google Drive'), ('nt', 'On this PC', 'This PC and Google Drive')):
            with self.on(name):
                self.assertEqual([ios_library.source_line(s) for s in ('local', 'both', 'drive', 'premiumize', 'multi')],
                                 [local, both, 'Google Drive', 'Premiumize cloud', 'In several places'])

    def sheet(self, signed):
        shown = []
        sheet = SimpleNamespace(HOME='', choose=lambda spec, path=None: shown.append(spec) or -1)
        kind = lambda item: item
        with mock.patch.dict(sys.modules, {'choice_sheet_loader': SimpleNamespace(load=lambda: sheet), 'debrid_token': SimpleNamespace(has=lambda: signed)}):
            watch.sheet_choice([('Downloaded copy', 'play', 'local'), ('Download \u2014 not available on iPhone yet', 'elementum', None), ('Download', 'play', 'elementum')], kind, {}, {}, 'Film')
        return [r['detail'] for r in shown[0]['rows']]

    def test_the_watch_sheet_names_the_device(self):
        for name, here in (('posix', 'this iPhone'), ('nt', 'this PC')):
            with self.on(name):
                self.assertEqual(self.sheet(True), ['Already on ' + here, 'Not available on %s yet' % here, 'Saved to Google Drive \u00b7 watch any time'])
                self.assertEqual(self.sheet(False)[2], 'Downloads to ' + here)

    def test_a_phone_s_own_download_says_where_it_goes(self):
        shown = []
        for signed in (True, False):
            with self.on('posix'), mock.patch.dict(sys.modules, {'choice_sheet_loader': SimpleNamespace(load=lambda: SimpleNamespace(HOME='', choose=lambda spec, path=None: shown.append(spec) or -1)),
                                                                 'debrid_token': SimpleNamespace(has=lambda: signed)}):
                watch.sheet_choice([('Download', 'elementum', None)], lambda item: item, {}, {}, 'Film')
        self.assertEqual([(s['rows'][0]['label'], s['rows'][0]['detail']) for s in shown], [('Download', 'Downloads to this iPhone')] * 2)

    def remove(self, fail):
        dialog = mock.Mock()
        dialog.yesno.return_value = fail          # answering Remove only matters for the failure message
        failing = mock.Mock(side_effect=OSError)
        mods = {'xbmc': mock.Mock(), 'xbmcgui': mock.Mock(), 'xbmcvfs': mock.Mock(translatePath=lambda p: p), 'drivelibrary': mock.Mock(),
                'card_dialog': SimpleNamespace(get=lambda: dialog), 'ios_downloaded': SimpleNamespace(completed_files=failing), 'ios_continue': mock.Mock()}
        with mock.patch.dict(sys.modules, mods), mock.patch.object(sys, 'path', list(sys.path)):
            ios_remove.run({'name': 'Film', 'file': '/x/Film.mkv'})
        return dialog

    def test_remove_names_the_device(self):
        for name, here, short in (('posix', 'this iPhone', 'iPhone'), ('nt', 'this PC', 'this PC')):
            with self.on(name):
                self.assertEqual(self.remove(False).yesno.call_args[0][1], 'Its files are deleted from %s. This cannot be undone here.' % here)
                self.assertEqual(self.remove(True).ok.call_args[0][1], '\u201cFilm\u201d could not be removed from %s. Try again in a moment.' % short)

    def test_the_providers_pages_name_the_device_in_six_languages(self):
        import json
        import re
        import device_words
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        base = shared_files.BOOT
        used = set()
        for name in ('providers_page.py', 'providers_board.py', 'providers_view.py', 'providers_clean.py'):
            source = (base / name).read_text(encoding='utf-8')
            self.assertNotRegex(source, r"[^_]\bt\('[^']*this PC", name)
            used |= set(re.findall(r"device_words\.here\('([^']*)'\)", source))
        self.assertEqual(len(used), 5)
        rows = {r[0]: r for r in json.loads((root / 'scripts/phone_strings.json').read_text(encoding='utf-8'))}
        for english in used:
            with self.on('nt'):
                self.assertEqual(device_words.here(english), english)
            with self.on('posix'):
                phone = device_words.here(english)
            self.assertIn('this phone', phone)
            self.assertTrue(all(rows[phone][1:6]), phone)
            self.assertFalse([w for w in rows[phone] if re.search(r'\bPC\b', w) or w.count('%s') != phone.count('%s')], phone)


    def test_saved_links_and_hosted_files_name_the_device(self):
        import re
        import device_words
        from pathlib import Path
        base = shared_files.LIB
        used = []
        for name in ('saved_links_view.py', 'hosted_view.py'):
            source = (base / name).read_text(encoding='utf-8')
            self.assertNotRegex(source, r"[^_]\bt\('[^']*this PC", name)
            used += re.findall(r"device_words\.here\('([^']*)'\)", source)
        self.assertEqual(len(used), 3)
        for english in used:       # the six languages of each: test_phone_downloads.test_every_iphone_line_is_in_six_languages
            with self.on('nt'):
                self.assertEqual(device_words.here(english), english)
            with self.on('posix'):
                self.assertEqual(device_words.here(english), english.replace('this PC', 'this phone'))


if __name__ == '__main__':
    unittest.main()
