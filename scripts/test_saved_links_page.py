"""The Saved links page (board v1.2/settings-34-saved-links-mockups.html): what each state says, what each press does, the window the build draws.
The backend is a fake with the shapes of saved_links_backend.get_state() and its actions; nothing is sent anywhere."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import os
import re
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import dpad
import links_data
import saved_links_page as page
import saved_links_view as view
import savedlinkspage

NOW = time.mktime((2026, 12, 29, 15, 0, 0, 0, 0, -1))


def state(**changes):
    """get_state()'s dictionary."""
    value = {'unique_links': 9857, 'catalogue_available': True, 'last_successful_save': NOW - 3300, 'state': 'up-to-date', 'status_text': 'Up to date',
             'progress': None, 'has_google_drive_account': True, 'last_import_at': NOW - 2 * 86400, 'last_import_added': 9857,
             'save_to_drive': True, 'save_automatically': True, 'automatic_active': True}
    value.update(changes)
    return value


class Words(unittest.TestCase):
    def said(self, **changes):
        return view.view(state(**changes), NOW)

    def test_saved(self):
        p = self.said()
        self.assertEqual((p['sl.count'], p['sl.tone'], p['sl.button'], p['sl.where'], p['sl.auto']), ('9,857', 'green', 'Save now', 'drive', 'on'))
        self.assertEqual(p['sl.status'], 'Last saved to Google Drive[CR][B]today, 2:05 PM[/B]')
        self.assertEqual(p['sl.auto.sub'], 'About every 5 minutes while Kodi is open \u00b7 last saved today, 2:05 PM')
        self.assertEqual(p['sl.import'], '[B]Last import:[/B] 9,857 links \u00b7 2 days ago')
        self.assertEqual(p['sl.error'], '')

    def test_nothing_yet(self):
        p = self.said(unique_links=0, save_to_drive=False, last_successful_save=0, last_import_at=0, state='not-saved-yet')
        self.assertEqual((p['sl.count'], p['sl.button.k'], p['sl.main'], p['sl.import']), ('0', 'off', '', 'No import yet.'))
        self.assertEqual(p['sl.status'], 'Nothing saved yet.[CR]Links are added as you search and check.')
        self.assertEqual(p['sl.auto.sub'], 'Off. Turn on \u201cThis device and Google Drive\u201d first.')
        self.assertEqual(p['sl.auto.on'], '')

    def test_this_device_only_and_no_account(self):
        p = self.said(save_to_drive=False)
        self.assertEqual((p['sl.status'], p['sl.button'], p['sl.where'], p['sl.auto.on']), ('Saved on this device only.', '', 'device', ''))
        self.assertEqual(p['sl.auto.sub'], 'Only for Google Drive. This device keeps the list as you search.')
        p = self.said(has_google_drive_account=False, save_to_drive=True)      # the choice is kept, but without an account nothing goes to Drive
        self.assertEqual((p['sl.account'], p['sl.where'], p['sl.button']), ('no', 'device', ''))
        self.assertEqual((p['sl.drive.sub'], p['sl.auto.sub']), ('No Google Drive account yet.', 'Off. Needs a Google Drive account.'))

    def test_the_line_under_google_drive_fits_in_one_look(self):
        """Laptop tester, 2026-12-31: only "...share with your other" or "devices." was seen; it stands in one line, in every language."""
        import reimagined_words as words
        import reimagined_wordsui as wordsui
        import savedlinkspage
        from notifications_skin import text_width
        english = view.view({'has_google_drive_account': True})['sl.drive.sub']
        said = [row[3] or row[2] for code in words.NATIVE for row in words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po') if row[2] == english and not row[1]]
        self.assertEqual(len(said), 6)
        for line in said:
            self.assertLess(text_width(line, 24), savedlinkspage.MW - 64 - 160 - 24, line)

    def test_saving_and_asked(self):
        p = self.said(state='saving', progress={'stage': 'Reading', 'done': 40, 'total': 100})
        self.assertEqual((p['sl.button'], p['sl.button.k'], p['sl.bar'], p['sl.auto.sub']), ('Stop', 'stop', '40', 'Saving now \u00b7 40%'))
        p = view.view(state(), NOW, asked=True)
        self.assertEqual((p['sl.status'], p['sl.button'], p['sl.bar'], p['sl.auto.sub']), ('Saving to Google Drive\u2026', 'Stop', '0', 'Saving now'))

    def test_automatic_off_and_stopped(self):
        p = self.said(save_automatically=False, last_successful_save=NOW - 86400 + 3600)
        self.assertEqual(p['sl.auto.sub'], 'Off. Saved to Google Drive only when you press Save now.')
        self.assertIn('yesterday, 4:00 PM', p['sl.status'])
        self.assertEqual(self.said(state='stopped')['sl.status'], 'Stopped. Links already saved stay saved.')

    def test_every_trouble_has_its_words(self):
        for code, words in view.TROUBLE.items():
            p = self.said(state=code)
            self.assertEqual((p['sl.tone'], p['sl.button']), ('amber', 'Try again'), code)
            self.assertTrue(p['sl.status'].endswith('[B]%s[/B]' % words), code)
            self.assertIn('still on this PC' if os.name == 'nt' else 'still on this phone', p['sl.error'])
        self.assertNotIn('5 minutes', self.said(state='drive-unavailable', save_automatically=False)['sl.error'])
        p = self.said(state='sync-unavailable', catalogue_available=False, unique_links=0)
        self.assertEqual((p['sl.status'], p['sl.button']), ('Saving needs attention.', ''))


class Fake:
    def __init__(self, **changes):
        self.now, self.calls, self.existing = state(**changes), [], set()
        self.source, self.folder, self.result = 'C:/in/list.json', 'C:/out/', {'added': 12, 'new_links': 12}

    def state(self):
        return dict(self.now)

    def configure(self, **choices):
        self.calls.append(('configure', choices))
        self.now.update(choices)

    def save_now(self):
        self.calls.append('save_now')

    def stop(self):
        self.calls.append('stop')

    def accounts(self):
        self.calls.append('accounts')

    def pick_import(self):
        return self.source

    def pick_folder(self):
        return self.folder

    def target(self, folder):
        return folder + links_data.EXPORT_NAME

    def exists(self, path):
        return path in self.existing

    def import_file(self, source):
        self.calls.append(('import', source))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    def export_file(self, target):
        self.calls.append(('export', target))
        return {'count': 3, 'path': target}


class Presses(unittest.TestCase):
    def open(self, **changes):
        self.ops, self.painted, self.time = Fake(**changes), [], [NOW]
        logic = page.Page(self.ops, self.painted.append, lambda: self.time[0])
        logic.draw()
        return logic

    def test_save_now_shows_saving_until_the_service_answers_or_time_runs_out(self):
        logic = self.open()
        logic.press('main')
        self.assertEqual((self.ops.calls, logic.props['sl.button']), (['save_now'], 'Stop'))
        self.ops.now['last_successful_save'] = NOW + 5      # the service finished
        logic.draw()
        self.assertEqual(logic.props['sl.button'], 'Save now')
        logic.press('main')
        self.time[0] = NOW + 100
        logic.draw()
        self.assertEqual(logic.props['sl.button'], 'Save now')

    def test_stop(self):
        logic = self.open(state='saving')
        logic.press('main')
        self.assertEqual(self.ops.calls, ['stop'])

    def test_where_and_automatic(self):
        logic = self.open(save_to_drive=False)
        logic.press('auto')      # greyed: nothing
        logic.press('drive')
        logic.press('auto')
        logic.press('device')
        self.assertEqual(self.ops.calls, [('configure', {'save_to_drive': True}), ('configure', {'save_automatically': False}), ('configure', {'save_to_drive': False})])

    def test_drive_without_an_account_opens_the_accounts_page(self):
        logic = self.open(has_google_drive_account=False)
        logic.press('drive')
        self.assertEqual(self.ops.calls, ['accounts'])

    def test_import_says_how_many_were_added(self):
        logic = self.open()
        logic.press('import')
        self.assertEqual((logic.props['sl.sheet'], logic.props['sl.sheet.title']), ('done', 'Import finished'))
        self.assertEqual(logic.props['sl.sheet.body'], '[B]12 new links added.[/B] Links you already had were not added twice.')
        self.assertTrue(logic.press('back'))      # Back closes the sheet, not the page
        self.assertEqual(logic.props['sl.sheet'], '')
        self.assertFalse(logic.press('back'))

    def test_a_bad_file_and_a_cancelled_window(self):
        logic = self.open()
        self.ops.result = ValueError('not a list')
        logic.press('import')
        self.assertEqual(logic.props['sl.sheet.body'], 'That file could not be read. Nothing was added.')
        logic.press('left')
        self.ops.source = self.ops.folder = ''
        logic.press('import')
        logic.press('export')
        self.assertEqual((logic.props['sl.sheet'], self.ops.calls), ('', [('import', 'C:/in/list.json')]))

    def test_export_asks_before_replacing(self):
        logic = self.open()
        target = 'C:/out/' + links_data.EXPORT_NAME
        logic.press('export')
        self.assertEqual(self.ops.calls, [('export', target)])
        self.assertEqual(logic.props['sl.import'], 'Saved as %s' % target)
        self.ops.existing.add(target)
        for keep in ('left', 'back'):
            logic.press('export')
            self.assertEqual(logic.props['sl.sheet'], 'replace')
            logic.press('main')      # nothing under the sheet answers
            logic.press(keep)
        self.assertEqual(self.ops.calls, [('export', target)])
        logic.press('export')
        logic.press('right')
        self.assertEqual(self.ops.calls, [('export', target), ('export', target)])

    def test_a_backend_that_fails_leaves_a_page_that_says_so(self):
        logic = page.Page(mock.Mock(state=mock.Mock(side_effect=ImportError('saved_links_backend'))), lambda props: None)
        logic.draw()
        self.assertEqual(logic.props['sl.status'], 'Saving needs attention.')

    def test_focus_stays_or_moves_to_what_can_be_chosen(self):
        self.assertEqual(page.focus_for({'sl.main': '1'}, page.AUTO), page.MAIN)
        self.assertEqual(page.focus_for({}, page.MAIN), page.DEVICE)
        self.assertEqual(page.focus_for({'sl.auto.on': '1'}, page.AUTO), page.AUTO)
        self.assertEqual(page.focus_for({'sl.sheet': 'done'}, page.IMPORT), page.OK)
        self.assertEqual(page.focus_for({'sl.sheet': 'replace'}, page.EXPORT), page.LEFT)


class Data(unittest.TestCase):
    def test_each_call_reaches_the_backend_with_the_profile(self):
        fake = types.SimpleNamespace(**{name: mock.Mock(return_value=name) for name in ('get_state', 'configure', 'save_now', 'stop_save', 'import_links', 'export_links')})
        with mock.patch.dict(sys.modules, {'saved_links_backend': fake}):
            links_data.saved_state('P')
            links_data.saved_configure('P', save_to_drive=True)
            links_data.saved_save_now('P')
            links_data.saved_stop('P')
            links_data.saved_import('P', 'f')
            links_data.saved_export('P', 'f')
        fake.get_state.assert_called_once_with('P')
        fake.configure.assert_called_once_with('P', save_to_drive=True)
        for name in ('save_now', 'stop_save'):
            getattr(fake, name).assert_called_once_with('P')
        for name in ('import_links', 'export_links'):
            getattr(fake, name).assert_called_once_with('P', 'f')


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = savedlinkspage.xml()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1].split('-->', 1)[1])

    def test_every_property_the_window_reads_is_filled(self):
        read = set(re.findall(r'Window\.Property\(([a-z0-9_.]+)\)', self.text))
        self.assertEqual(read - set(view.KEYS) - set(page.SHEET_KEYS), set())

    def test_ids_are_single_and_the_arrows_reach_every_control(self):
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for way in ('onup', 'ondown', 'onleft', 'onright'):
            for node in self.root.iter(way):
                self.assertIn(node.text, ids)
        self.assertEqual(dpad.unreachable(self.text), [])
        for ident in page.ACTIONS:
            self.assertIn(str(ident), ids)

    def test_install_writes_the_page_and_every_picture_it_names(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            (Path(skin) / '1080i/Font.xml').write_text('<fonts><fontset id="Default"></fontset></fonts>', encoding='utf-8')
            self.assertIn(savedlinkspage.NAME, savedlinkspage.install(skin))
            written = (Path(skin) / '1080i' / savedlinkspage.NAME).read_text(encoding='utf-8')
            for name in set(re.findall(r'extras/portrait/(sl_[a-z0-9_]+\.png)', written)):
                self.assertTrue((Path(skin) / 'extras/portrait' / name).is_file(), name)
            fonts = (Path(skin) / '1080i/Font.xml').read_text(encoding='utf-8')
            for name in set(re.findall(r'<font>([a-z0-9_]+)</font>', written)):
                self.assertIn('<name>%s</name>' % name, fonts)

    def test_google_drive_has_its_own_mark(self):
        import struct
        data = savedlinkspage.drive_mark()
        self.assertEqual(struct.unpack('>II', data[16:24]), (88, 80))


if __name__ == '__main__':
    unittest.main()
