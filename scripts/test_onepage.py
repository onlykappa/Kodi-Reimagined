import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
for folder in (shared_files.BOOT, LIB, ROOT / 'migration/windows/ui'):
    sys.path.insert(0, str(folder))
import portrait  # noqa: E402
import column  # noqa: E402
import status  # noqa: E402
import libraryshow  # noqa: E402
import libraryitem  # noqa: E402
import fullwidth  # noqa: E402
import screenshape  # noqa: E402
import onepage  # noqa: E402
import dpad  # noqa: E402
import scrollbars  # noqa: E402
import settings_category as sc  # noqa: E402

OWN = ('IOSLibraryShow.xml', 'IOSLibraryItem.xml')
PAGES = (*onepage.COLUMNS, *onepage.LISTS, 'IOSAddonUpdates.xml', *OWN)
WORKDIR = tempfile.TemporaryDirectory()
SKIN = Path(WORKDIR.name) / 'addons/skin.arctic.fuse.3'
REFUSED = []


def tree(name):
    return ET.fromstring((SKIN / '1080i' / name).read_text(encoding='utf-8').split('?>', 1)[1])


def setUpModule():
    """The real pages, through the steps of the Windows build that shape them (no Fuse, no pictures)."""
    for folder in ('1080i', 'portrait'):
        (SKIN / folder).mkdir(parents=True)
    ns, files = types.SimpleNamespace(**vars(portrait)), {}
    source = Path(portrait.__file__).read_text(encoding='utf-8')
    body = source[source.index('def portrait_files('):source.index('def row_files(')]
    makers = [(portrait.settings_page, (ns, lambda name: '')), (portrait.pages, (ns, lambda name: ''))]
    makers += [(getattr(portrait, m, None) or __import__(m), (ns,)) for m in dict.fromkeys(re.findall(r'files\.update\((\w+)\.files\(ns\)\)', body))]
    makers = [(m, args) for m, args in makers if any(p in Path(m.__file__).read_text(encoding='utf-8') for p in PAGES)]      # only the modules that write our pages
    for module, args in makers:
        try:
            files.update(module.files(*args))
        except Exception as error:      # a module that needs Fuse itself: none of our pages come from one (checked below)
            REFUSED.append((module.__name__, str(error)))
    (SKIN / 'portrait/Font.xml').write_text('<fonts><fontset id="Default"></fontset></fonts>', encoding='utf-8')
    (SKIN / '1080i/Font.xml').write_text('<fonts><fontset id="Default" unicode="true"><font><name>font13</name><filename>a.ttf</filename><size>30</size></font></fontset></fonts>', encoding='utf-8')
    (SKIN / '1080i/Includes.xml').write_text('<includes></includes>', encoding='utf-8')
    for rel, data in files.items():
        if Path(rel).name in PAGES:
            (SKIN / rel).write_bytes(data)
    column.install(SKIN, {path.name: column.PAGES.get(path.name, {}) for path in (SKIN / 'portrait').glob('IOS*.xml')})
    for step in (status.install, libraryshow.install, libraryitem.install, fullwidth.install, screenshape.fill_height, screenshape.fill_pages):
        step(SKIN)
    setUpModule.twice = {name: twice(name) for name in PAGES}
    setUpModule.first = onepage.install(SKIN)
    setUpModule.second = onepage.install(SKIN)
    dpad.install(SKIN)
    scrollbars.install(SKIN)


def tearDownModule():
    WORKDIR.cleanup()


def scrolling(root):
    return [c for c in root.iter('control') if (c.get('type') == 'grouplist' and c.findtext('orientation') == 'vertical' or c.get('type') == 'list') and c.get('id')]


def twice(name):
    ids = [c.get('id') for c in tree(name).iter('control') if c.get('id') and c.get('type') != 'scrollbar']
    return {i for i in ids if ids.count(i) > 1}


def takes_focus(column_):
    return [c for c in column_.iter('control') if c.get('type') in onepage.FOCUSABLE and c.get('id')]


class OnePage(unittest.TestCase):
    def test_every_page_is_there_and_a_second_run_changes_nothing(self):
        self.assertEqual([p for p in PAGES if not (SKIN / '1080i' / p).is_file()], [], REFUSED)
        self.assertEqual(len(setUpModule.first), len(PAGES) - len(OWN))
        self.assertEqual(setUpModule.second, [])

    def test_each_column_starts_under_the_top_line_and_reaches_the_bottom(self):
        for name in onepage.COLUMNS:
            for col in scrolling(tree(name)):
                with self.subTest(name, column=col.get('id')):
                    self.assertEqual(int(col.findtext('top')), onepage.COLUMNS[name].get('line', onepage.LINE))
                    self.assertIsNotNone(col.find('bottom'), 'a fixed height stops short on a taller screen')
                    self.assertIsNone(col.find('height'))

    def test_the_title_scrolls_with_the_page(self):
        for name in onepage.COLUMNS:
            if name in ('IOSLibrarySelect.xml', 'IOSLibraryStatus.xml', 'IOSAirPlayCheck.xml'):       # a short title stays beside the buttons on the first two; the last has its own words
                continue
            root = tree(name)
            inside = {id(n) for col in scrolling(root) for n in col.iter('control')}
            big = [c for c in root.iter('control') if c.get('type') == 'label' and (onepage.num(c, 'top') or 0) >= onepage.LINE and id(c) not in inside]
            self.assertEqual([c.findtext('label') for c in big], [], name)

    def test_the_first_stop_is_unseen_and_hands_the_focus_on(self):
        """Kodi scrolls a column to its top when anything in its first part takes focus: that part must never be a row. (Buttons in the title part are fine: Kodi gives them the
        pointer only while the part is wholly in sight, which is at the top.)"""
        for name in (*onepage.COLUMNS, 'IOSLibraryShow.xml'):
            root = tree(name)
            for col in scrolling(root):
                with self.subTest(name, column=col.get('id')):
                    parts = [takes_focus(c) for c in col.findall('control')]
                    first = [n for n in next((p for p in parts if p), []) if n.get('id') in ('9093', '9094')]
                    if not any(parts):
                        continue
                    self.assertEqual(len(first), 1)
                    self.assertEqual((first[0].findtext('width'), first[0].findtext('height')), ('1', '1'))
                    target = re.fullmatch(r'SetFocus\((\d+)\)', first[0].findtext('onfocus')).group(1)
                    self.assertTrue(any(c.get('id') == target for c in root.iter('control')), target)
                    self.assertFalse(any(c.get('id') == target for c in col.iter('control')), 'the focus would stay in the column')

    def test_only_up_leads_to_the_stop(self):
        for name in PAGES:
            for node in tree(name).iter('control'):
                for way in ('ondown', 'onleft', 'onright', 'onclick'):
                    for step in node.findall(way):
                        self.assertNotRegex(step.text or '', r'\b909[34]\b', '%s %s %s' % (name, node.get('id'), way))

    def test_no_arrow_leads_to_a_control_that_is_not_there(self):
        for name in PAGES:
            root = tree(name)
            ids = {c.get('id') for c in root.iter('control')}
            for node in root.iter('control'):
                for way in ('onup', 'ondown', 'onleft', 'onright'):
                    for step in node.findall(way):
                        if (step.text or '').isdigit():
                            self.assertIn(step.text, ids, '%s: %s of %s' % (name, way, node.get('id')))

    def test_no_control_id_stands_twice(self):
        """Two layouts of a page that take turns may share ids (Library status, Import report): the step must add none."""
        for name in PAGES:
            self.assertEqual(twice(name) - setUpModule.twice[name], set(), name)

    def test_one_bar_for_each_column(self):
        for name in PAGES:
            root = tree(name)
            bars = [c.get('id') for c in root.iter('control') if c.get('type') == 'scrollbar']
            for col in scrolling(root):
                with self.subTest(name, column=col.get('id')):
                    self.assertIn(col.findtext('pagecontrol'), bars)
            self.assertEqual(len(bars), len(set(bars)), name)

    def test_the_keyboard_reaches_everything(self):
        self.assertEqual(dpad.problems(SKIN), [])

    def test_the_names_of_the_rows_reach_to_their_arrows(self):
        """HOME PC, 2026-12-31: the names were cut at a third of the row."""
        root = ET.parse(SKIN / '1080i/IOSRows.xml').getroot()
        parent = {c: q for q in root.iter() for c in q}
        name = next(c for c in root.iter('control') if (c.findtext('label') or '').endswith('Property(row.1.title)]'))
        up = parent[next(c for c in root.iter('control') if c.get('id') == '9811')]
        end, arrows = int(name.findtext('left')) + int(name.findtext('width')) + 110, int(up.findtext('left'))      # 110: Edit moves the names aside
        self.assertLess(end, arrows)
        self.assertGreater(end, arrows - 60)

    def test_every_ring_is_whole_on_the_screen(self):
        """The package build stopped on this check (2026-12-31): the red Delete is pinned to the window's lower edge, and its ring was taken for one at the top."""
        import shutil
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(SKIN, folder, dirs_exist_ok=True)
            dpad.install_focus(folder)
            page = (Path(folder) / '1080i/IOSLibrarySelect.xml').read_text(encoding='utf-8')
            self.assertIn('focusout_73.png', page)
            self.assertEqual(dpad.offscreen(folder), [])

    def test_a_page_with_another_shape_stops_the_build(self):
        with self.assertRaises(ValueError):
            onepage.join(ET.fromstring('<window><controls><control type="label"><top>200</top></control></controls></window>'), '9001')

    def test_wired_in_before_the_keyboard_step(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertLess(text.index('ui/quietwindows.py'), text.index('ui/onepage.py'))
        self.assertLess(text.index('ui/onepage.py'), text.index('ui/dpad.py'))


class Special(unittest.TestCase):
    def test_the_tools_of_select_are_in_the_window(self):
        """Delete and the tools stood at y 1840 and 1896: below the PC's window."""
        root = tree('IOSLibrarySelect.xml')
        self.assertEqual([c for c in root.iter('control') if (onepage.num(c, 'top') or 0) > 1080], [])
        self.assertEqual(scrolling(root)[0].findtext('bottom'), '190')

    def test_a_list_page_draws_its_title_as_the_first_row(self):
        for name, ident in onepage.LISTS.items():
            root = tree(name)
            lst = next(c for c in root.iter('control') if c.get('id') == ident)
            for layout in ('itemlayout', 'focusedlayout'):
                text = ET.tostring(lst.find(layout), encoding='unicode')
                self.assertIn('ListItem.Property(hero)', text, name)
                self.assertIn('ListItem.Property(title)', text, name)
            self.assertEqual(int(lst.findtext('top')), onepage.LINE)
            back = next(c for c in root.iter('control') if c.get('id') == '9001')
            self.assertEqual([d.text for d in back.findall('ondown')], [ident])

    def test_check_now_follows_the_updates(self):
        root = tree('IOSAddonUpdates.xml')
        empty = next(c for c in root.iter('control') if c.findtext('visible') == 'String.IsEqual(Window().Property(rows),0)')
        low = [onepage.num(empty, 'top') + onepage.num(c, 'top') + onepage.num(c, 'height') for c in empty.findall('control')]
        self.assertLess(max(low), 1080)      # Check Now of an up-to-date page stood below the window
        self.assertTrue(any('row_only.png' in (c.findtext('texture') or '') for c in root.iter('control')))


class TitleRow(unittest.TestCase):
    ROWS = [{'type': 'title', 'label': ''}, {'type': 'row', 'id': 'a'}]

    def test_takes_the_place_of_an_empty_heading(self):
        got = sc.titled(self.ROWS, 'Video', pc=True)
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0]['hero'], {'title': 'Video', 'heroicon': '', 'herosub': ''})

    def test_keeps_a_heading_with_words(self):
        rows = [{'type': 'title', 'label': 'Audio'}, {'type': 'row', 'id': 'a'}]
        self.assertEqual(sc.titled(rows, 'Video', pc=True)[1:], rows)

    def test_the_phone_keeps_its_rows(self):
        self.assertIs(sc.titled(self.ROWS, 'Video', pc=False), self.ROWS)

    def test_every_script_that_opens_these_lists_gives_a_title(self):
        folder = shared_files.BOOT
        for path in folder.glob('*.py'):
            text = path.read_text(encoding='utf-8')
            if re.search(r"\w+\('IOS(SkinList|SettingsCategory)\.xml', HERE", text):
                self.assertRegex(text, r'titled\(self\.rows|set_title\(item', path.name)


if __name__ == '__main__':
    unittest.main()
