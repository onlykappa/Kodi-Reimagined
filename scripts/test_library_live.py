"""Library status: the live check card, posters and "Next" on Up next (approved mockups library-status-live / library-status-upnext). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import library_page  # noqa: E402
import library_rows  # noqa: E402
import portrait  # noqa: E402


class Live(unittest.TestCase):
    def xml(self):
        text = library_page.page(types.SimpleNamespace(**{k: getattr(portrait, k) for k in dir(portrait)}))
        ET.fromstring(text)
        return text

    def test_the_page_has_the_check_card_and_its_bar(self):
        text = self.xml()
        self.assertIn('id="%d"' % library_page.CHECK_BAR, text)
        for key in ('check.title', 'check.count', 'check.line', 'check.wait', 'check.left'):
            self.assertIn('Property(%s)' % key, text)

    def test_up_next_rows_carry_a_poster_and_a_place(self):
        text = self.xml()
        self.assertIn('Property(next.0.poster)', text)
        self.assertIn('Property(next.0.number)', text)

    def test_the_first_row_says_next_and_the_rest_are_numbered(self):
        item = lambda n: {'kind': 'row', 'props': {'state': 'waiting'}, 'label': 'T%d' % n, 'row': {}}
        out = library_rows.pools([item(n) for n in range(3)])
        self.assertEqual([r['props']['number'] for r in out['next']], ['Next', '2', '3'])

    def test_the_scan_saves_every_third_video(self):
        source = (BOOT / 'resources/lib/prepare_downloads.py').read_text()
        self.assertIn('number%3==2', source)


class Needs(unittest.TestCase):
    def test_videos_that_need_the_owner_are_named_next_to_the_headline(self):
        index = {'videos': [dict(key='a%d' % n, kind='movie', state=st, hidden=False, show='', show_key='', season=0, episode=0, title='T', year='') for n, st in enumerate(['ready', 'ready', 'converting', 'problem', 'problem'])]}
        view = {'rows': {'preparing': [], 'downloading': [], 'waiting': [], 'kept': []}, 'ready': 2, 'total': 5, 'kept': 0, 'pct': 40, 'checked': 'checked just now'}
        props = library_rows.page_properties(view, False, index)
        self.assertEqual(props['remaining'], '2 need you')


class Refresh(unittest.TestCase):
    def test_the_service_refresh_never_makes_urllib_a_local_name(self):
        """ISSUE-562: `import urllib.error` inside refresh() made `urllib` local, so a refresh branch raised UnboundLocalError."""
        import ast
        tree = ast.parse((BOOT / 'service.py').read_text())
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef) and fn.name == 'refresh':
                names = [a.asname or a.name.split('.')[0] for n in ast.walk(fn) if isinstance(n, ast.Import) for a in n.names]
                uses = [n for n in ast.walk(fn) if isinstance(n, ast.Name) and n.id == 'urllib']
                self.assertFalse('urllib' in names and uses, 'service.refresh imports urllib locally')


class Wording(unittest.TestCase):
    def test_a_refresh_that_waits_behind_the_queue_says_so(self):
        view = {'rows': {'preparing': [], 'downloading': [], 'waiting': [], 'kept': []}, 'ready': 1, 'total': 2, 'kept': 0, 'pct': 50, 'checked': 'checked 3 min ago'}
        self.assertIn('waiting for videos to finish', library_rows.page_properties(view, 'waiting')['sub'])
        self.assertIn('checking now', library_rows.page_properties(view, True)['sub'])
        self.assertIn('checked 3 min ago', library_rows.page_properties(view, False)['sub'])


if __name__ == '__main__':
    unittest.main()
