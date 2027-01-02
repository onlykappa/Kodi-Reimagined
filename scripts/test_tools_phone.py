"""What happened lately, System information and the File manager on a phone (approved board v1.5/mobile-24)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a real engine
import importlib.util
import re
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.dont_write_bytecode = True
import tools_phone_rules as r
NOW = time.mktime((2026, 12, 30, 20, 0, 0, 0, 0, -1))


class Rules(unittest.TestCase):
    def test_dots(self):
        for kind, title, want in (('problem', 'Play on TV didn’t start', 'red'), ('problem', 'Sign-in needed', 'yellow'), ('problem', 'No signal', 'red'), ('drive', 'Copy finished', 'green'), ('other', 'x', 'grey')):
            self.assertEqual(r.dot({'kind': kind, 'title': title}), want)

    def test_when(self):
        self.assertEqual(r.when(NOW - 3600, NOW), '19:00')
        self.assertEqual(r.when(NOW - 86400, NOW), 'Yesterday')
        self.assertEqual(r.when(NOW - 86400 * 5, NOW), '25 Dec')
        self.assertEqual(r.when(NOW - 3600, NOW, True), 'Today 19:00')

    def test_only_problems_keeps_the_place_of_each(self):
        items = [{'kind': 'drive', 'title': 'a', 'time': NOW}, {'kind': 'problem', 'title': 'b', 'text': 'me@mail.example 192.168.1.20', 'time': NOW}]
        rows = r.events(items, True, None, NOW)
        self.assertEqual([(x['label'], x['at']) for x in rows], [('b', 1)])
        self.assertNotIn('@', rows[0]['line']); self.assertNotIn('192.168', rows[0]['line'])

    def test_cards_between_small_headings(self):
        self.assertEqual(r.positions([True, False, False, False, True, False]), ['', 'first', 'mid', 'last', '', 'only'])

    def test_facts_leave_out_what_is_unknown(self):
        rows = r.facts(True, {'link': 'Wi-Fi', 'address': '', 'speed': '', 'model': '', 'memory': ''}.get)
        self.assertEqual([x['label'] for x in rows], ['Internet', 'Connected by'])

    def test_values(self):
        self.assertEqual([r.running(s) for s in (None, 5, 720, 7800, 97200)], ['', 'Just started', '12 min', '2 h 10 min', '1 day 3 h'])
        self.assertEqual(r.screen('2556x1179 @ 60.00 Hz - Full screen'), '1179 × 2556')
        self.assertEqual(r.space(42 * 10 ** 9, 128 * 10 ** 9), '42 GB of 128 GB')
        self.assertEqual(r.address('192.168.4.7'), '192.168.x.x')
        self.assertEqual(r.memory(*r.android_memory('MemTotal: 6291456 kB\nMemAvailable: 5138022 kB\n')), '1.1 of 6 GB')

    def test_the_phones_own_folders_never_the_apps_data(self):
        home = '/var/mobile/Containers/Data/Application/X/Documents/kodi'
        found = r.phone_folders(home, False, lambda p: True)
        self.assertEqual(found[0], ('Kodi Downloads', '/var/mobile/Containers/Data/Application/X/Documents/Kodi Downloads/'))
        self.assertFalse([p for _, p in found if p.startswith(home) or 'userdata' in p or 'addons' in p])
        self.assertEqual(r.phone_folders('/data/x', True, lambda p: p.endswith('Download')), [('Downloads', '/storage/emulated/0/Download/')])
        self.assertEqual(len({n for n, _ in found}), len(found))

    def test_paths(self):
        self.assertIsNone(r.parent('/a/b/', '/a/b/')); self.assertEqual(r.parent('/a/b/c/', '/a/b/'), '/a/b/')
        self.assertEqual(r.crumb('This phone › Videos', '/a/b/', '/a/b/c/d/'), 'This phone › Videos › c › d')
        self.assertEqual(r.free_name('Film.mkv', ['film.mkv', 'Film (2).mkv']), 'Film (3).mkv')
        self.assertEqual([r.safe_name(n) for n in (' ok ', '..', 'a/b', '')], ['ok', '', '', ''])
        self.assertEqual(r.about('x.mkv', 2.1e9), 'Video · 2.1 GB'); self.assertEqual(r.about('notes.txt', 4000), 'Text · 4 KB')


class Handle(object):
    def __init__(self, path, mode='r'): self.f = open(path, mode + 'b')
    def readBytes(self, n): return self.f.read(n)
    def write(self, b): return bool(self.f.write(b)) if self.fits else False
    def close(self): self.f.close()
    fits = True


def disk(home, said, handle=Handle, delete=None):
    """Kodi's file calls on real folders."""
    def listdir(path):
        entries = list(Path(path).iterdir()); return [e.name for e in entries if e.is_dir()], [e.name for e in entries if e.is_file()]
    def gone(path):
        try: _os.unlink(path); return True
        except OSError: return False
    monitor = lambda: types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda s: time.sleep(.01))
    bar = types.SimpleNamespace(create=lambda *a: None, update=lambda *a: None, close=lambda: None)
    return {'xbmc': types.SimpleNamespace(Monitor=monitor, log=lambda *a: None, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(DialogProgressBG=lambda: bar),
            'xbmcvfs': types.SimpleNamespace(File=handle, delete=delete or gone, exists=_os.path.exists, listdir=listdir, translatePath=lambda p: str(home) + '/',
                                             Stat=lambda p: types.SimpleNamespace(st_size=lambda: _os.path.getsize(p))),
            'notices': types.SimpleNamespace(note=lambda kind, title, text: said.append((kind, title, text)))}


class Copy(unittest.TestCase):
    """The copy itself, on real files."""
    def go(self, moving, fits=True):
        folder = Path(tempfile.mkdtemp()); (folder / 'to').mkdir(); source, target = folder / 'a.mkv', folder / 'to/a.mkv'
        source.write_bytes(b'x' * 100000); said = []
        with mock.patch.dict(sys.modules, disk(folder / 'home', said, type('H', (Handle,), {'fits': fits}))):
            page().carry_files([(str(source), str(folder / 'to'), 'a.mkv')], moving)
        return source, target, said

    def two(self, sources, moving=True):
        """Two pages move at the same moment into one folder -> what stands there, by content."""
        folder = Path(tempfile.mkdtemp()); (folder / 'to').mkdir(); said = []; jobs = []
        for place, data in sources:
            (folder / place).parent.mkdir(exist_ok=True); (folder / place).write_bytes(data); jobs.append([(str(folder / place), str(folder / 'to'), Path(place).name)])
        class Slow(Handle):
            def __init__(self, path, mode='r'): time.sleep(.3 if mode == 'w' else 0); Handle.__init__(self, path, mode)      # both have looked for a free name before either one writes
            def readBytes(self, n): time.sleep(.05); return Handle.readBytes(self, n)
        with mock.patch.dict(sys.modules, disk(folder / 'home', said, Slow)):
            pages = [page(), page()]      # each opening of the page is a program of its own
            for p in pages: p.CHUNK = 40000
            both = [threading.Thread(target=p.carry_files, args=(job, moving)) for p, job in zip(pages, (jobs * 2)[:2])]
            for one in both: one.start()
            for one in both: one.join(20)
        self.assertFalse(any(one.is_alive() for one in both))
        return folder, sorted(f.read_bytes()[:1] for f in (folder / 'to').iterdir()), said

    def test_two_moves_at_once_lose_nothing(self):
        folder, there, said = self.two([('one/film.mkv', b'1' * 100000), ('two/film.mkv', b'2' * 100000)])
        self.assertEqual(there, [b'1', b'2']); self.assertEqual({f.name for f in (folder / 'to').iterdir()}, {'film.mkv', 'film (2).mkv'})
        self.assertEqual([s[1] for s in said], ['Moved', 'Moved'])

    def test_the_same_file_moved_twice_is_there_once(self):
        folder, there, said = self.two([('one/film.mkv', b'1' * 100000)])
        self.assertEqual(there, [b'1']); self.assertEqual(sorted(s[0] for s in said), ['download', 'problem'])

    def test_a_file_there_is_never_written_over(self):
        folder = Path(tempfile.mkdtemp()); (folder / 'to').mkdir(); (folder / 'to/a.mkv').write_bytes(b'old'); (folder / 'a.mkv').write_bytes(b'new')
        with mock.patch.dict(sys.modules, disk(folder / 'home', [])): page().carry_files([(str(folder / 'a.mkv'), str(folder / 'to'), 'a.mkv')], False)
        self.assertEqual(((folder / 'to/a.mkv').read_bytes(), (folder / 'to/a (2).mkv').read_bytes()), (b'old', b'new'))

    def test_some_that_fail_are_counted(self):
        folder = Path(tempfile.mkdtemp()); (folder / 'to').mkdir(); (folder / 'a.mkv').write_bytes(b'1'); said = []
        with mock.patch.dict(sys.modules, disk(folder / 'home', said)):
            page().carry_files([(str(folder / n), str(folder / 'to'), n) for n in ('a.mkv', 'gone.mkv')], False)
        self.assertEqual(said, [('problem', "That didn't work", '1 file')]); self.assertEqual([f.name for f in (folder / 'to').iterdir()], ['a.mkv'])

    def test_copy_and_move(self):
        source, target, said = self.go(False)
        self.assertTrue(source.exists()); self.assertEqual(target.stat().st_size, 100000); self.assertEqual(said, [('download', 'Copied', 'a.mkv')])
        source, target, said = self.go(True)
        self.assertFalse(source.exists()); self.assertTrue(target.exists()); self.assertEqual(said[0][1], 'Moved')

    def test_a_copy_that_fails_keeps_the_source_and_leaves_no_half_file(self):
        for moving in (False, True):
            source, target, said = self.go(moving, fits=False)
            self.assertTrue(source.exists()); self.assertFalse(target.exists()); self.assertEqual(said[0][0], 'problem')


def page():
    spec = importlib.util.spec_from_file_location('tools_phone', BOOT / 'tools_phone.py'); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class Window(object):
    def __init__(self): self.shown = []; self.asked = []; self.closed = False
    def show(self, screen, keep=0): self.shown.append((screen.title, [x['label'] for x in screen.rows], screen.b1, screen.b2))
    def ask(self, heading, text, buttons, answer, red=0): self.asked.append((heading, text, buttons, red)); self.answer = answer
    def say(self, *a): self.asked.append(a)
    def close(self): self.closed = True


class FileManager(unittest.TestCase):
    def setUp(self):
        self.m = page(); self.top = Path(tempfile.mkdtemp()); (self.top / 'Holiday').mkdir(); (self.top / 'film.mkv').write_bytes(b'12'); (self.top / 'notes.txt').write_bytes(b'1')
        def listdir(path):
            entries = list(Path(path).iterdir()); return [e.name for e in entries if e.is_dir()], [e.name for e in entries if e.is_file()]
        self.gone = []; self.yes = True
        fakes = {'xbmcvfs': types.SimpleNamespace(listdir=listdir, translatePath=lambda p: str(self.top / 'none'), Stat=lambda p: types.SimpleNamespace(st_size=lambda: _os.path.getsize(p)),
                                                  delete=lambda p: self.gone.append(p) or True),
                 'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(yesno=lambda *a: self.yes))}
        p = mock.patch.dict(sys.modules, fakes); p.start(); self.addCleanup(p.stop)
        self.w = Window(); self.f = self.m.Files(self.w); root = str(self.top).replace('\\', '/') + '/'
        self.f.phone = lambda: [('Videos', root)]; self.f.network = lambda: []; self.f.added = lambda: []
        self.f.begin()

    def inside(self): self.f.tap(0); self.f.tap(0); return self.w.shown[-1]

    def test_from_the_places_into_a_folder_and_back(self):
        self.assertEqual(self.w.shown[-1], ('File manager', ['This phone', 'Google Drive', 'Premiumize', 'Network folders'], '+ Add a folder', ''))
        self.assertEqual(self.inside(), ('This phone › Videos', ['Holiday', 'film.mkv', 'notes.txt'], 'New folder', 'Choose several'))
        self.f.tap(0); self.assertEqual(self.w.shown[-1][0], 'This phone › Videos › Holiday')
        self.assertTrue(self.f.back()); self.assertEqual(self.w.shown[-1][0], 'This phone › Videos')
        self.assertTrue(self.f.back()); self.assertTrue(self.f.back()); self.assertEqual(self.w.shown[-1][0], 'File manager'); self.assertFalse(self.f.back())

    def test_one_file_and_delete_asks_first(self):
        self.inside(); self.f.tap(1)
        self.assertEqual(self.w.asked[-1], ('film.mkv', 'Video · 2 bytes', ['Play', 'Copy to…', 'Move to…', 'Rename', 'Delete', 'Close'], 5))
        self.yes = False; self.w.answer(5); self.assertEqual(self.gone, [])
        self.yes = True; self.w.answer(5); self.assertEqual(len(self.gone), 1)
        self.f.tap(2); self.assertEqual(self.w.asked[-1][2:], (['Copy to…', 'Move to…', 'Rename', 'Delete', 'Close'], 4))
        self.w.answer(5); self.assertEqual(len(self.gone), 1)      # Close
        self.w.answer(4); self.assertTrue(self.gone[-1].endswith('notes.txt'))

    def test_choosing_several_then_a_place_to_copy_to(self):
        self.inside(); self.f.button(2); self.f.tap(0); self.f.tap(1); self.f.tap(2)
        self.assertEqual(self.w.shown[-1][2:], ('2 files', 'Cancel')); self.f.button(1)
        self.assertEqual(self.w.asked[-1][2:], (['Copy 2', 'Move 2', 'Delete 2', 'Close'], 3))
        self.w.answer(1); self.assertEqual(self.w.shown[-1], ('Copy to…', ['This phone', 'Network folders'], 'Cancel', ''))
        self.assertEqual(self.inside(), ('This phone › Videos', ['Holiday'], 'Copy here', 'Cancel'))
        done = []
        with mock.patch.object(self.m, 'carry_files', lambda jobs, moving: done.append((jobs, moving))): self.f.button(1); time.sleep(.2)
        self.assertEqual([(Path(b).name, c) for _, b, c in done[0][0]], [(self.top.name, 'film.mkv'), (self.top.name, 'notes.txt')])      # the free name is chosen when its turn comes (Copy)
        self.assertEqual(self.w.shown[-1][0], 'This phone › Videos')

    def test_a_delete_that_half_works_says_so(self):
        self.inside(); self.f.button(2); self.f.tap(1); self.f.tap(2); self.f.button(1)
        with mock.patch.object(sys.modules['xbmcvfs'], 'delete', lambda p: p.endswith('.txt')): self.w.answer(3)
        self.assertEqual(self.w.asked[-1], ("That didn't work", '1 of 2 could not be deleted.'))
        self.f.tap(1)
        with mock.patch.object(sys.modules['xbmcvfs'], 'delete', lambda p: False): self.w.answer(5)
        self.assertEqual(self.w.asked[-1], ("That didn't work", 'Nothing was changed.'))

    def test_the_apps_own_folder_is_never_opened_listed_or_added(self):
        own = self.top / 'app'; (own / 'userdata').mkdir(parents=True); above = str(self.top).replace('\\', '/') + '/'; app = above + 'app/'
        self.f.phone = lambda: []; sys.modules['xbmcvfs'].translatePath = lambda p: app + p[len('special://'):].partition('/')[2] if p.startswith('special://') else p
        for path in (app, app + 'userdata/', app.upper(), app + '../app/', 'special://home/userdata/'):
            self.assertTrue(self.f.own(path), path)
        for path in (above, above + 'apples/', 'smb://app/'): self.assertFalse(self.f.own(path), path)
        self.f.kind = 'folder'; self.f.top = 'x'; self.f.place = ('x', above); self.f.open(above)
        self.assertEqual(self.w.shown[-1][1], ['Holiday', 'film.mkv', 'notes.txt'])
        self.f.open(app); self.assertEqual(self.w.shown[-1][0], 'File manager'); self.assertIn('Kodi keeps its own files there', self.w.asked[-1][1])
        sys.modules['xbmcgui'].Dialog = lambda: types.SimpleNamespace(browseSingle=lambda *a: app)
        self.f.add(); self.w.answer(1); self.assertIn('Kodi keeps its own files there', self.w.asked[-1][1]); self.assertFalse(list(self.top.rglob('file-places.json')))
        sys.modules['xbmcgui'].Dialog = lambda: types.SimpleNamespace(browseSingle=lambda *a: above)
        self.f.add(); self.w.answer(1); self.assertIn('Kodi keeps its own files there', self.w.asked[-1][1]); self.assertFalse(list(self.top.rglob('file-places.json')))      # nor the folder above it
        self.f.phone = lambda: [('Kodi Downloads', app + 'Kodi Downloads/')]; self.assertFalse(self.f.own(app + 'Kodi Downloads/Movies/'))      # an iPhone may keep these inside

    def test_moving_to_where_it_is_does_nothing(self):
        self.inside(); self.f.tap(1); self.w.answer(3); self.inside(); done = []
        with mock.patch.object(self.m, 'carry_files', lambda *a: done.append(a)): self.f.button(1); time.sleep(.1)
        self.assertEqual(done, [])


class Page(unittest.TestCase):
    def test_the_layout(self):
        import portrait, pages, tools_phone_page as layout
        xml = layout.page(portrait, pages.foot_card); root = ET.fromstring(xml)
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in (9001, 50, 9210, 9211, 9212, 9213, *range(9300, 9307), *range(9361, 9367)):
            self.assertIn(str(ident), ids)
        self.assertLess(layout.TOP + layout.ROWS * layout.ROW + layout.GAP + layout.BUTTON, 1920)      # a home-button phone sees the buttons
        self.assertIn(layout.WINDOW, pages.HANDMADE)
        self.assertIn("'tools_phone'", (BOOT / 'default.py').read_text(encoding='utf-8'))
        self.assertIn("'tools_phone_page.py'", (BOOT / 'resources/lib/portrait.py').read_text(encoding='utf-8'))      # a new layout reaches a phone that has the old one
        self.assertEqual(page().RED_ID, 60)

    def test_the_credits_at_the_foot_of_more_details(self):
        """Board v1.5/credits-01, A (Sir, 2026-12-31): on More details only, plain words and two logos, clear of the rows, in six languages."""
        import portrait as p, pages, notifications_skin, tools_phone_page as layout
        sys.path.append(str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
        import reimagined_words as words, reimagined_wordsui as wordsui
        root = ET.fromstring(layout.page(p, pages.foot_card))
        group = next(g for g in root.iter('control') if g.findtext('visible') == '!String.IsEmpty(Window().Property(tp.credit1))')
        self.assertEqual({c.get('type') for c in group.iter('control')}, {'group', 'label', 'image'})      # nothing to press
        self.assertFalse([c for c in group.iter('control') if c.get('id')])
        said = [c.findtext('label') for c in group if c.get('type') == 'label']
        self.assertEqual(said[0], 'This product uses the TMDB API but is not endorsed or certified by TMDB.')
        self.assertIn('simkl.com', said[1]); self.assertIn('introdb.app', said[2])
        pictures = [c.findtext('texture').rsplit('/', 1)[-1] for c in group if c.get('type') == 'image']
        self.assertEqual([x for x in pictures if x.startswith('brand_')], ['brand_tmdb.png', 'brand_simkl.png'])
        most = len(r.facts(True, lambda name: 'x')); self.assertLessEqual(most, layout.ROWS)
        top = 1920 - layout.CREDITS_FOOT - layout.CREDITS_H      # a home-button phone; a taller one has more room
        self.assertLess(layout.TOP + most * layout.ROW, top)
        room = int(group.find('control[@type="label"]').findtext('width'))
        self.assertLessEqual(notifications_skin.lines_in(r.TMDB, 30, room, 9), 2)
        for english, link in zip(r.CREDITS, r.LINKS):
            found = [row[3] or row[2] for code in words.NATIVE for row in words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po') if row[2] == english]
            self.assertEqual(len(found), 6, english)
            for one in found:
                self.assertLess(notifications_skin.text_width(one + ' \u00b7 ' + link, 30), room, one)
        info = page().Info(mock.Mock())
        for name in ('version', 'running', 'system', 'screen', 'space', 'link', 'address', 'speed', 'model', 'memory'):
            setattr(info, name, lambda: 'x')
        info.begin(); self.assertEqual(info.credits, ('', ''))
        info.button(1); self.assertTrue(all(info.credits))
        info.back(); self.assertEqual(info.credits, ('', ''))

    def test_no_iphone_only_word_or_call(self):
        for name in ('tools_phone.py', 'resources/lib/tools_phone_rules.py', 'resources/lib/tools_phone_page.py'):
            text = (BOOT / name).read_text(encoding='utf-8'); self.assertNotRegex(text, r"t\('[^']*iPhone"); self.assertNotRegex(text, r'xbmcaddon\.Addon\(\)')


if __name__ == '__main__':
    unittest.main()
