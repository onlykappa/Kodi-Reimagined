"""Report a problem on the PC (approved board v1.2/settings-31, choice A). The board's own rule: a report made from a run with a key and a title in its log has neither of them in the file.
Every key, title and name here is made up. Nothing is sent, no site is asked, the real Documents folder is never written to."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import json
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT, OWN = shared_files.BOOT, ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT), str(OWN), str(ROOT / 'migration/windows/ui')]
import report_page
import report_win as win
import reportpage as drawn

rules, privacy = report_page.rules, report_page.privacy
KEY, TITLE, OTHER = 'Q7W2MADEUPKEY9X4ZT81LLK0', 'The Paper Lighthouse', 'Zanzibar Umbrella Club'
PHRASES = privacy.Phrases.read([str(BOOT), str(OWN)])      # the sentences the PC's own code writes


def log(*messages):
    return ''.join('2026-12-30 10:03:%02d.123 T:123    info <general>: %s\n' % (n % 60, m) for n, m in enumerate(messages))


RUN = log('Starting Kodi (21.2). Platform: Windows NT x86 64-bit', 'Running on DESKTOP-MADEUP with Windows 11, user Jo Bloggs', 'Kodi iOS Real-Debrid: request https://api.example.com/1.0/x?auth_token=' + KEY,
          'Kodi Windows page: person %s not opened: it is still opening' % TITLE, 'CCurlFile::Open - <https://cdn.example.net/%s.mkv> failed with code 403' % TITLE.replace(' ', '.'),
          'Kodi iOS AllDebrid check: no key saved', 'Authorization: Bearer ' + KEY, r'C:\Users\Jo Bloggs\Videos\%s (2026).mkv: Failed to open' % TITLE, OTHER + ' failed with code 404',
          'token=%s failed with code 401' % KEY, 'Kodi iOS diagnostic ' + json.dumps({'event': 'open', 'title': TITLE, 'key': KEY, 'seconds': 2}))


class Ops:
    android, width = False, win.TEXT_W

    def __init__(self, folder):
        self.other = _os.path.join(__file__, 'Kodi reports')      # no folder can be made there
        self.where, self.said, self.shown, self.answer, self.bad = folder, [], [], True, []

    def log(self, text): self.said.append(text)
    def logs(self): return RUN, RUN
    def about(self): return win.facts('245', '10', '10.0.26300', 4, 16 * 2 ** 30)
    def providers(self): return self.bad
    def failing(self): return bool(self.bad)
    def titles(self): return (TITLE,)
    def phrases(self): return PHRASES
    def folder(self): return self.where
    def second_folder(self): return self.other
    def size(self, path): return _os.path.getsize(path)

    def share(self, path):
        self.shown.append(path)
        return self.answer


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ops, self.props, self.rows, self.closed, self.words, self.work = Ops(folder.name), {}, [], [], [], []
        page, _ = win.pages(report_page)
        self.page = page(self.ops, lambda p: setattr(self, 'props', p), lambda r: setattr(self, 'rows', r), lambda: self.closed.append(1), lambda *a: self.words.append(a), self.work.append)
        self.page.draw()

    def made(self):
        self.page.press(win.MAIN)
        self.work.pop()()
        self.page.draw()


class TheFile(Case):
    def test_neither_the_key_nor_the_title_is_in_the_file(self):
        """The board's test. The whole zip is searched, not only the text in it; the PC's and the person's name are looked for as well."""
        self.made()
        self.assertEqual(self.props['rp.state'], 'saved', self.props)
        path, = Path(self.ops.where).iterdir()
        with zipfile.ZipFile(path) as pack:
            self.assertEqual(pack.namelist(), ['kodi-report.txt'])
            text = pack.read('kodi-report.txt').decode('utf-8')
        for secret in (KEY, TITLE, OTHER, 'Lighthouse', 'Zanzibar', 'Jo Bloggs', 'Bloggs', 'MADEUP', 'example'):
            for said in {secret, secret.replace(' ', '.'), secret.replace(' ', '%20'), secret.replace(' ', '')}:
                self.assertNotIn(said.casefold(), text.casefold())
                self.assertNotIn(said.casefold().encode(), path.read_bytes().lower())
        self.assertIn('failed with code 403', text)      # what helps is still there
        self.assertIn('Kodi Windows page: not opened', text)

    def test_the_pc_and_its_providers(self):
        self.ops.bad = [{'name': 'Torlock', 'state': 'blocked'}, {'name': 'Rutor', 'state': 'broken'}]
        self.made()
        text = rules.inside(self.page.work.path)
        self.assertIn('Kodi Reimagined 1.5 \u00b7 build 245\n  Windows 11 \u00b7 4 cores \u00b7 16 GB', text)
        self.assertIn('Torlock: Refused this PC', text)
        self.assertIn('Rutor: No source for the test title', text)
        self.assertNotIn('phone', text)

    def test_facts(self):
        self.assertEqual(win.facts('', '10', '10.0.19045', None, 0), ['Kodi Reimagined 1.5', 'Windows 10'])
        self.assertEqual(win.facts('unknown', '11', '10.0.26300', 8, 0)[0], 'Kodi Reimagined 1.5')
        self.assertEqual(win.documents(lambda ident: r'D:\Mine' if ident == win.DOCUMENTS_ID else ''), r'D:\Mine')
        self.assertTrue(win.documents(lambda ident: 1 / 0).endswith('Documents'))
        self.assertEqual(win.downloads(lambda ident: r'D:\Got' if ident == win.DOWNLOADS_ID else ''), r'D:\Got')
        self.assertTrue(win.downloads(lambda ident: '').endswith('Downloads'))

    def test_real_code_has_no_private_word_in_its_sentences(self):
        rows = [phrase for group in PHRASES.first.values() for phrase, _ in group]
        self.assertGreater(len(rows), 800)
        self.assertEqual([p for p in rows if privacy.risky(p)], [])


class AGuardedFolder(Case):
    def test_windows_says_not_found_for_a_folder_it_guards(self):
        """Controlled folder access: error 2 for a new file or folder although its parent is there. The page names the folder and the way out, not "something went wrong"."""
        real = _os.mkdir
        self.ops.where = _os.path.join(self.ops.where, 'Documents')
        real(self.ops.where)
        documents, self.ops.where = self.ops.where, _os.path.join(self.ops.where, 'Kodi reports')

        def guarded(path, *more, **named):
            raise FileNotFoundError(2, 'The system cannot find the file specified', path)
        with mock.patch('os.mkdir', guarded):      # the folder Kodi reports cannot be made, not in Downloads either
            self.made()
        self.assertEqual((self.props['rp.state'], self.props['rp.line'], self.props['rp.todo']),
                         ('failed', 'Windows does not let Kodi save in Documents.', 'Allow Kodi in Windows Security, then try again.'))
        real(self.ops.where)
        with mock.patch('zipfile.ZipFile', guarded):      # it is there from before, the file cannot be made
            self.made()
        self.assertEqual(self.props['rp.line'], 'Windows does not let Kodi save in Documents.')
        self.made()
        self.assertEqual(self.props['rp.state'], 'saved')
        self.assertEqual(rules.trouble(FileNotFoundError(2, 'no', _os.path.join(documents, 'no such', 'folder', 'a.zip'))), 'other')      # a drive or folder that really is not there
        self.assertEqual(rules.trouble(FileNotFoundError(2, 'no')), 'other')

    def test_downloads_is_used_when_windows_refuses_documents(self):
        real = _os.mkdir
        home = self.ops.where
        documents, downloads = _os.path.join(home, 'Documents'), _os.path.join(home, 'Downloads')
        real(documents), real(downloads)
        self.ops.where, self.ops.other = _os.path.join(documents, 'Kodi reports'), _os.path.join(downloads, 'Kodi reports')

        def guarded(path, *more, **named):
            if str(path).startswith(documents):
                raise FileNotFoundError(2, 'not found', path)
            return real(path, *more, **named)
        with mock.patch('os.mkdir', guarded):
            self.made()
        self.assertEqual((self.props['rp.state'], self.props['rp.place']), ('saved', 'Downloads \u203a Kodi reports'))
        self.page.press(win.MAIN)
        self.assertEqual([_os.path.dirname(p) for p in self.ops.shown], [self.ops.other])      # Show in folder opens where it really is
        self.assertEqual(_os.listdir(documents), [])
        self.assertTrue([s for s in self.ops.said if 'Documents is refused' in s])

    def test_a_full_disk_does_not_try_the_second_folder(self):
        self.ops.second_folder = lambda: self.fail('asked for the second folder')
        with mock.patch.object(rules.zipfile.ZipFile, 'writestr', side_effect=OSError(errno.ENOSPC, 'full')):
            self.made()
        self.assertEqual(self.props['rp.line'], 'There is no room left on this PC.')


class ThePage(Case):
    def test_the_page_stands_at_once_and_the_providers_line_follows(self):
        """Seen in Kodi 2026-12-30: only the back arrow for 2-3 s, while the providers' files were read."""
        self.page.drawn = self.page.fails = None
        self.ops.failing = lambda: self.fail('the providers are read before the page stands')
        self.page.open()
        self.assertEqual((self.props['rp.state'], self.props['rp.title'], self.props['rp.main'], self.props['rp.l2']), ('start', 'Report a problem', 'Make the file', ''))
        asked = []
        self.ops.failing = lambda: asked.append(1) or True
        self.assertTrue(self.page.draw())
        self.assertIn('Refused this PC', self.props['rp.l2'])
        self.page.draw()
        self.assertEqual(asked, [1])

    def test_no_fixed_word_of_the_page_stays_english(self):
        import reimagined_wordsui
        import reportpage
        text = reimagined_wordsui.translate_page(reportpage.xml())
        text = text[0] if isinstance(text, tuple) else text
        self.assertEqual([x for x in re.findall('<label>([^<]*)</label>', text) if re.search('[A-Za-z]{3}', re.sub(r'\$(?:INFO|ADDON)\[(?:[^\[\]]|\[[^\]]*\])*\]|\[/?[A-Z]+[^\]]*\]', '', x))], [])

    def test_from_the_page_to_the_folder(self):
        self.assertEqual((self.props['rp.title'], self.props['rp.main'], self.props['rp.l1'], self.props['rp.l2']),
                         ('Report a problem', 'Make the file', 'Kodi Reimagined 1.5 and this PC', 'None are failing right now'))
        self.page.press(win.MAIN)
        self.assertEqual((self.props['rp.state'], self.props['rp.step'], self.page.first()), ('making', '0', win.BACK))
        self.assertEqual(_os.listdir(self.ops.where), [])
        self.work.pop()()
        self.assertTrue(self.page.draw())
        self.assertRegex(self.props['rp.line'], r'^kodi-report-\d{4}-\d\d-\d\d\.zip \u00b7 \d+ KB$')
        self.assertEqual((self.props['rp.place'], self.props['rp.main'], self.props['rp.second'], self.props['rp.third']), ('Documents \u203a Kodi reports', 'Show in folder', 'See what is in it', 'Done'))
        self.assertEqual(self.ops.shown, [])                 # nothing opens by itself
        self.page.press(win.SECOND)
        self.assertEqual((self.props['rp.state'], self.props['rp.title'], self.page.first(), bool(self.rows)), ('inside', 'In the file', win.LIST, True))
        self.page.back()
        self.assertEqual((self.props['rp.state'], self.page.first()), ('saved', win.MAIN))
        self.page.press(win.MAIN)
        self.assertEqual((len(self.ops.shown), self.words, self.closed), (1, [], []))
        self.page.press(win.THIRD)
        self.assertEqual(self.closed, [1])

    def test_explorer_does_not_open(self):
        self.made()
        self.ops.answer = False
        self.page.press(win.MAIN)
        self.assertEqual(self.words[0][0], 'Documents \u203a Kodi reports')

    def test_the_file_is_looked_at_again_before_it_is_shown(self):
        self.made()
        with zipfile.ZipFile(self.page.work.path, 'w') as pack:
            pack.writestr('kodi-report.txt', 'opened ' + TITLE)
        self.page.press(win.MAIN)
        self.assertEqual((self.ops.shown, self.props['rp.state'], self.props['rp.line']), ([], 'failed', 'Something private could not be taken out.'))

    def test_a_full_disk_then_again(self):
        full = OSError(errno.EIO, 'full')
        full.winerror = 112
        for error, line in ((OSError(errno.ENOSPC, 'full'), 'There is no room left on this PC.'), (full, 'There is no room left on this PC.'),
                            (PermissionError(13, 'no'), 'Windows does not let Kodi save in Documents.'), (ValueError('x'), 'Something went wrong on this PC.')):
            with mock.patch.object(rules.zipfile.ZipFile, 'writestr', side_effect=error):
                self.made()
            self.assertEqual((self.props['rp.state'], self.props['rp.line'], self.props['rp.main'], self.props['rp.second'], _os.listdir(self.ops.where)), ('failed', line, 'Try again', 'Close', []))
        self.made()
        self.assertEqual(self.props['rp.state'], 'saved')

    def test_leaving_does_not_stop_it(self):
        self.page.press(win.MAIN)
        self.page.back()
        self.work.pop()()
        self.assertEqual((self.closed, len(_os.listdir(self.ops.where))), ([1], 1))

    def test_explorer_gets_the_file(self):
        asked = []
        self.assertTrue(win.show_in_folder(__file__, asked.append))
        self.assertEqual(asked, ['explorer.exe /select,"%s"' % _os.path.normpath(__file__)])
        self.assertFalse(win.show_in_folder(__file__ + '.gone', asked.append))
        self.assertEqual(len(asked), 1)

    def test_no_word_of_a_phone(self):
        for state in (win.START, win.MAKING, win.SAVED, win.FAILED, win.INSIDE):
            for kind in ('room', 'folder', 'private', 'other'):
                self.assertNotRegex(' '.join(win.words(state, why=win.why(kind)).values()), r'(?i)phone|share')
        self.assertNotRegex(drawn.xml(), r'(?i)phone|share the')


class TheDrawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = drawn.xml()
        cls.root = ET.fromstring(cls.text)

    def test_the_two_halves_agree(self):
        self.assertEqual((drawn.NAME, drawn.BACK, drawn.MAIN, drawn.SECOND, drawn.THIRD, drawn.LIST), (win.WINDOW, win.BACK, win.MAIN, win.SECOND, win.THIRD, win.LIST))
        for key in win.KEYS:
            self.assertIn('Property(%s)' % key, self.text)
        self.assertEqual(set(re.findall(r'Property\((rp\.\w+)\)', self.text)), set(win.KEYS))
        for state in (win.START, win.MAKING, win.SAVED, win.FAILED, win.INSIDE):
            self.assertLessEqual(set(win.words(state)), set(win.KEYS))
        self.assertEqual(win.TEXT_W, drawn.W - 64)

    def test_every_picture_is_made_or_there(self):
        import portrait
        for name in re.findall(r'extras/portrait/(rp_\w+\.png)', self.text):
            self.assertIn(name, drawn.PICTURES)
        self.assertEqual(len(re.findall(r'<control type="button" id="(\d+)"', self.text)), 4)
        self.assertNotIn('!(', self.text)

    def test_the_arrows_reach_every_button_and_the_foot_is_on_the_screen(self):
        buttons = {c.get('id'): c for c in self.root.iter('control') if c.get('id')}
        steps = lambda ident: {n.text for n in buttons[str(ident)] if n.tag in ('onup', 'ondown', 'onleft', 'onright')}
        self.assertLessEqual({str(win.MAIN), str(win.LIST)}, steps(win.BACK))
        self.assertIn(str(win.SECOND), steps(win.MAIN))
        self.assertLessEqual({str(win.THIRD), str(win.MAIN)}, steps(win.SECOND))
        self.assertIn(str(win.SECOND), steps(win.THIRD))
        for ident in (win.MAIN, win.SECOND, win.THIRD, win.LIST):
            self.assertIn(str(win.BACK), steps(ident) | ({str(win.BACK)} if ident == win.THIRD else set()))
        holder = next(c for c in self.root.iter('control') if any(b.get('id') == str(win.MAIN) for b in c.findall('control')))
        first = int(holder.findtext('top'))
        places = {win.START: first, win.SAVED: first, win.FAILED: first}
        for slide in holder.findall('animation'):
            places[next(s for s in places if ',%s)' % s in slide.get('condition'))] = first + int(slide.get('end').split(',')[1])
        self.assertEqual(places, {win.START: drawn._start()[1], win.SAVED: drawn._saved()[1], win.FAILED: drawn._failed()[1]})      # where the board has them
        self.assertLess(max(places.values()) + drawn.BTN_H, 1080 - 30)

    def test_the_rings_of_its_buttons_are_whole_on_the_screen(self):
        import dpad
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            page = Path(folder) / '1080i' / drawn.NAME
            page.write_text(self.text, encoding='utf-8')
            dpad.install(folder)
            dpad.install_focus(folder)
            self.assertIn('focusout_34.png', page.read_text(encoding='utf-8'))
            self.assertEqual(dpad.offscreen(folder), [])

    def test_every_word_fits_in_six_languages(self):
        """The buttons, one line each."""
        import reimagined_words as words
        from notifications_skin import text_width
        folder = OWN / 'resources/language'
        numbers = words.index(folder / words.ENGLISH / 'strings.po')
        rooms = {'Make the file': 440, 'Show in folder': 440, 'Try again': 440, 'See what is in it': 460, 'Close': 460, 'Done': 280}
        for code in words.NATIVE:
            said = {number: there or english for number, _, english, there in words.entries(folder / code / 'strings.po')}
            for english, room in rooms.items():
                self.assertLessEqual(text_width(said[numbers[(english, '')]], 30) * 1.08, room - 24, (code, english))      # bold is a little wider

    def test_it_is_placed(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            with mock.patch.object(drawn, 'PICTURES', {}):
                self.assertEqual(drawn.install(folder), ['IOSWinReport.xml'])
        self.assertIn('reportpage.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class TheRow(unittest.TestCase):
    def test_help_has_it_above_the_log(self):
        import page_guard
        import reimagined_settings as rs
        self.assertEqual(dict(rs.rows('win'))['Help'][:2], ['report', 'export'])
        self.assertEqual(rs.WINDOWS_ACTION['report'], 'RunScript(service.kodi.windows.bootstrap,report)')
        self.assertEqual(page_guard.page_of(rs.WINDOWS_ACTION['report']), 'report')


if __name__ == '__main__':
    unittest.main()
