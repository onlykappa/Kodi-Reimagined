"""Windows Home staging must not modify iOS or silently use fixture routes."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import importlib.util
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import playontv_ui  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_home', ROOT / 'migration/windows/ui/home.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
spec = importlib.util.spec_from_file_location('windows_column', ROOT / 'migration/windows/ui/column.py')
column = importlib.util.module_from_spec(spec)
spec.loader.exec_module(column)
spec = importlib.util.spec_from_file_location('windows_title', ROOT / 'migration/windows/ui/title.py')
title = importlib.util.module_from_spec(spec)
spec.loader.exec_module(title)
for _name in ('watch', 'show', 'quality', 'sheets', 'contextmenu', 'startup', 'status', 'grid', 'settings', 'headers', 'sports', 'wide', 'tabbar', 'hubs', 'header', 'favourites', 'livetabs', 'liveedit', 'liveshell', 'player', 'onboarding', 'signin', 'accountspage', 'profilespage', 'fullwidth', 'exitcard', 'settingscat', 'providerspage', 'streamproviderpage', 'playontv', 'customise'):
    _spec = importlib.util.spec_from_file_location('windows_' + _name, ROOT / ('migration/windows/ui/%s.py' % _name))
    globals()[_name] = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(globals()[_name])
import reimagined_wordsui as wordsui
import shared_files
wordsui.read_in_english(onboarding, 'page', 'welcome', 'picker', 'watch_history', 'allset')
wordsui.read_in_english(ui, 'home_xml')
wordsui.read_in_english(title, 'info_xml', 'variables_include', 'chips')
wordsui.read_in_english(show, 'variables')
wordsui.read_in_english(hubs, 'library_xml', 'search_xml')


def page_scroll_below():
    import importlib.util
    spec = importlib.util.spec_from_file_location('page_scroll_below', Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/page_scroll.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.BELOW


class DesktopHome(unittest.TestCase):
    def test_the_columns_glide_and_the_old_home_stroke_is_gone(self):
        text = ui.home_xml()
        root = ET.fromstring(text)
        for ident in (9000, 9010, 9020):
            self.assertEqual(root.find(".//control[@id='%d']" % ident).findtext('scrolltime'), '220')      # Sir 2026-12-26: the bar glides as Live's does
        self.assertNotIn('Windows.TouchScroll', text)

    def test_the_pointer_is_never_wrapped(self):
        stock = '<window id="105"><controls><include content="mouse"/></controls></window>'
        self.assertEqual(ui.touch_pointer(stock), stock)      # the skin's own Pointer.xml is left as it is
        # PC 2026-12-20: the pointer never showed: Kodi hides the pointer window's top-level controls and shows only 1 and 2 by id, so a wrapping group stayed hidden
        wrapped = stock.replace('<controls>', ui.POINTER_WRAP).replace('</controls>', '</control></controls>')
        self.assertEqual(ui.touch_pointer(wrapped), stock)
        self.assertNotIn('<control type="group">', ui.touch_pointer(wrapped))


    def test_real_content_routes_are_default_and_fixture_is_explicit(self):
        real = ui.home_xml()
        self.assertNotIn('plugin.video.kodi.windows.preview', real)
        self.assertIn('plugin.video.kodi.ios.watch', real)
        self.assertIn('plugin.video.themoviedb.helper', real)
        fixture = ui.home_xml(True)
        self.assertIn('preview/?row=hero', fixture)
        self.assertIn('preview/?row=continue', fixture)
        self.assertIn('preview/?row=popular', fixture)
        ET.fromstring(real)
        ET.fromstring(fixture)

    def test_an_invisible_edge_strip_scrolls_to_the_row_peeking_in_at_the_bottom(self):
        """A row that is not wholly inside the column gets no mouse, so on a screen taller than 16:9 the Netflix row never answered a hover (owner 2026-12-19). The strip over the bottom
        edge moves focus to the next row; it draws nothing, so 16:9 looks as before."""
        root = ET.fromstring(ui.home_xml())
        strips = [c for c in root.iter('control') if c.get('type') == 'button' and c.get('id') in ('900', '901', '902')]
        self.assertEqual(len(strips), 3)
        for strip in strips:
            self.assertEqual(strip.findtext('bottom'), '0')
            self.assertIsNone(strip.find('height'))
            self.assertEqual(strip.findtext('texturefocus'), '')
            moves = [h.text for h in strip.findall('onfocus')]
            self.assertTrue(moves and all(m.startswith('SetFocus(') for m in moves))
            self.assertIn('!Control.HasFocus(', strip.findtext('visible'))     # only while no row has focus, so the strip never covers a row that is already open to the mouse
            for action in strip.findall('onfocus'):
                self.assertNotIn('Property(', action.get('condition'))          # each move stands alone: a property set by an earlier action in the pass is not seen (Kodi caches per frame)

    def test_the_edge_strip_is_never_a_dead_end(self):
        """1.4 test, 2026-12-27: Kodi started with the pointer resting on the bottom edge; the rows were still empty, the strip took the focus, moved it nowhere and had no arrows."""
        root = ET.fromstring(ui.home_xml())
        strips = {c.get('id'): c for c in root.iter('control') if c.get('type') == 'button' and c.get('id') in ('900', '901', '902')}
        for ident, tab in (('900', '101'), ('901', '102'), ('902', '104')):
            strip = strips[ident]
            shown = strip.findtext('visible')
            moves = [h.get('condition') for h in strip.findall('onfocus')]
            for move in moves:                                      # there only when a move fits, so focus cannot stay on it
                self.assertIn('[%s]' % move, shown)
            self.assertIn('Integer.IsGreater(', shown)
            for key in ('onup', 'onleft', 'onright'):
                self.assertEqual(strip.findtext(key), tab, key)
            downs = strip.findall('ondown')
            self.assertLessEqual(len(downs), 6)
            self.assertTrue(downs and all(d.get('condition').endswith('.NumItems,0)') and d.get('condition').count('!') == n for n, d in enumerate(downs)))

    def test_every_home_row_fits_whole_inside_the_column_so_the_mouse_reaches_it(self):
        """Kodi sends the mouse to a column child only when it lies wholly inside the column (IsControlOnScreen). A 519 high poster row never fitted under the hero,
        so on the PC a hover, a click and a right-click did nothing until the page was scrolled (rig-reproduced)."""
        root = ET.fromstring(ui.home_xml())
        for column_ in root.iter('control'):
            if column_.get('type') != 'grouplist' or column_.get('id') not in ('9000', '9010', '9020'):
                continue
            # The column runs from its top to the canvas bottom (no fixed height, so a taller 16:10 or 3:2 canvas shows more rows); on 16:9 that is 1080 - 120 = 960.
            self.assertIsNone(column_.find('height'))
            self.assertEqual(column_.findtext('bottom'), '0')
            room = 1080 - int(column_.findtext('top'))
            children = column_.findall('control')[1:-1]  # exclude zero-size touch spacers
            hero = int(children[0].findtext('height'))
            gap = int(column_.findtext('itemgap'))
            rows = children[1:]
            self.assertTrue(rows)
            for row in rows:
                self.assertLessEqual(hero + gap + int(row.findtext('height')), room, column_.get('id'))

    def test_movies_and_tv_columns_warm_up_transparent_after_home_loads(self):
        """A column that is not shown is not processed, so its rows never fetched until the tab was opened. Home keeps both columns processed, drawn fully transparent, for a few seconds after it loads."""
        x = ui.home_xml(True)
        root = ET.fromstring(x)
        for ident, tab in (('9010', 'movies'), ('9020', 'tv')):
            column = next(n for n in root.iter('control') if n.get('id') == ident)
            self.assertIn('Portrait.Warm', column.findtext('visible'))
            fade = column.find('animation')
            self.assertEqual((fade.get('effect'), fade.get('end')), ('fade', '0'))
            self.assertIn('!String.IsEqual(Window(Home).Property(Portrait.Tab),%s)' % tab, fade.get('condition'))
            self.assertIn('Property(Portrait.Tab),%s' % tab, column.findtext('enable'))      # no click, no focus while it only warms up
        self.assertIn('String.IsEmpty(Window(Home).Property(Portrait.Warmed))', x)       # once per start
        self.assertIn('SetProperty(Portrait.Warmed,1,home)', x)
        home = next(n for n in root.iter('control') if n.get('id') == '9000')
        self.assertNotIn('Portrait.Warm', home.findtext('visible'))
        self.assertNotIn('ClearProperty(Portrait.Warm', x)   # owner 2026-12-18 "not instant like home": the columns stay processed the whole time, as Home's does
        for ident, tab in (('15003', 'movies'), ('25003', 'tv')):   # a row warms only while its tab is not the shown one (an empty row there would hold its 470 px)
            row = next(n for n in root.iter('control') if n.get('id') == ident)
            group = next(g for g in root.iter('control') if row in list(g))
            text = ' '.join(filter(None, [row.findtext('visible'), group.findtext('visible')]))
            self.assertIn('[!String.IsEmpty(Window(Home).Property(Portrait.Warm)) + !String.IsEqual(Window(Home).Property(Portrait.Tab),%s)]' % tab, text)

    def test_movies_and_tv_rows_stay_processed_while_their_tab_is_open(self):
        """Owner 2026-12-17: Movies and TV opened with no rows until Library and back. A row hidden for having no items is not processed, so the source
        that arrives after the tab opens was never fetched. While its tab is the open one, marked seen and inside its load window the row stays shown, so it fetches."""
        x = ui.home_xml(True)
        root = ET.fromstring(x)
        for ident, tab in (('15003', 'movies'), ('25003', 'tv')):
            row = next(n for n in root.iter('control') if n.get('id') == ident)
            shown = row.findtext('visible')
            self.assertIn('Container(%s).NumItems,0' % ident, shown)
            self.assertIn('Property(Portrait.Tab),%s' % tab, shown)
            self.assertIn('Portrait.Seen.%s' % tab, shown)
            self.assertIn('Property(Portrait.Rows.%s)' % tab, shown)          # ends, or empty rows would push the real ones off the screen
            clicks = [c.text for c in root.iter('onclick') if c.text and 'Portrait.Rows.%s' % tab in c.text]
            self.assertEqual(len(clicks), 3)
            self.assertTrue(any(t.startswith('AlarmClock(') and ui.LOAD_WINDOW in t for t in clicks))
        for n in root.iter('control'):
            if n.get('id') and n.get('id').startswith('50') and n.get('type') == 'list':
                self.assertNotIn('Portrait.Tab', n.findtext('visible') or '', n.get('id'))   # Home's own rows are unchanged

    def test_every_home_row_asks_for_its_list_when_the_first_open_cover_goes(self):
        """First start with a new profile, 2026-12-31: rows have no source under the cover, and once it went only the two rows with a preview strip were still processed. The other five
        stayed empty until Home was left and opened again. Row AND the group around it have to stand while the service's mark is there."""
        import re
        root = ET.fromstring(ui.home_xml(True))
        parent = {child: node for node in root.iter() for child in node}
        rows = [n for n in root.iter('control') if n.get('type') == 'list' and re.fullmatch(r'50\d\d', n.get('id') or '')]
        self.assertGreater(len(rows), 1)
        for row in rows:
            for node in (row, parent[row]):
                self.assertIn('!String.IsEmpty(Window(Home).Property(%s))' % ui.FILL, node.findtext('visible'), row.get('id'))
        service = (ui.ROOT if hasattr(ui, 'ROOT') else Path(__file__).resolve().parents[1]) / 'migration/windows/service.kodi.windows.bootstrap/service.py'
        self.assertIn("FILL = '%s'" % ui.FILL, service.read_text(encoding='utf-8'))

    def test_a_row_item_click_has_an_answer_for_every_kind_of_item(self):
        text = ui.movie_click(5002)
        for kind in ('movie', 'tvshow', 'episode'):
            self.assertIn('DBType,%s)' % kind, text)
        self.assertIn('IsFolder">', text)
        self.assertIn('!Container(5002).ListItem.IsFolder', text)

    def test_home_gives_focus_back_to_where_the_person_was_after_back(self):
        """Back from a show page used to put focus on the hero Play button (defaultcontrol always="true"); now Kodi restores the row that was clicked."""
        self.assertIn('<defaultcontrol>101</defaultcontrol>', ui.home_xml())      # the Home tab: always shown, so it can take focus (the hero's Play is hidden until its list loads)
        self.assertNotIn('always="true">4001', ui.home_xml())

    def test_focus_targets_resolve_and_control_ids_are_unique(self):
        root = ET.fromstring(ui.home_xml())
        ids = [n.attrib['id'] for n in root.iter('control') if 'id' in n.attrib]
        self.assertEqual(len(ids), len(set(ids)))
        for name in ('onleft', 'onright', 'onup', 'ondown'):
            for n in root.iter(name):
                if n.text and n.text.isdecimal():
                    self.assertIn(n.text, ids)

    def test_staging_is_idempotent_and_preserves_portrait_files(self):
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / 'portrait').mkdir()
            portrait = skin / 'portrait/Home.xml'
            portrait.write_text('<window>iOS untouched</window>')
            (skin / 'extras/portrait').mkdir(parents=True)
            (skin / 'extras/portrait/white.png').touch()
            (skin / '1080i/Font.xml').write_text('<fonts><fontset id="Default"/></fonts>')
            (skin / '1080i/Home.xml').write_text('<window>original</window>')
            overlay = skin / '1080i/Custom_1182_Dialog_Topmenu_Overlay.xml'
            overlay.write_text('<window><visible>Window.IsVisible(Home) | Window.IsVisible(1101)</visible></window>')
            ui.install(skin)
            first = (skin / '1080i/Home.xml').read_bytes()
            ui.install(skin)
            self.assertEqual(first, (skin / '1080i/Home.xml').read_bytes())
            self.assertEqual(portrait.read_text(), '<window>iOS untouched</window>')
            self.assertEqual((skin / 'windows-original-Home.xml').read_text(), '<window>original</window>')
            fonts = ET.parse(skin / '1080i/Font.xml').findall('.//font/name')
            self.assertEqual(len(fonts), len(ui.FONTS))
            self.assertEqual(overlay.read_text().count('!Window.IsVisible(Home)'), 1)


def generated_library_status():
    """The shared generator's real Library Status page and fonts (read only)."""
    import sys, types
    sys.path.insert(0, str(shared_files.LIB))
    import portrait, library_page
    files = library_page.files(types.SimpleNamespace(**vars(portrait)))
    return files['portrait/' + library_page.WINDOW].decode()


class DesktopColumn(unittest.TestCase):
    """Interim landscape placement of existing portrait pages (Library Status first). Fixture evidence only."""
    def test_wrapping_keeps_every_control_id_and_centres_one_group(self):
        original = generated_library_status()
        wrapped = column.wrap(original)
        self.assertEqual(column.control_ids(original), column.control_ids(wrapped))
        root = ET.fromstring(wrapped)
        groups = root.find('controls').findall('control')
        self.assertEqual(len(groups), 2)                       # backdrop, then the one column
        self.assertEqual(groups[1].findtext('left'), str((1920 - 1080) // 2))
        self.assertEqual(groups[1].findtext('width'), '1080')
        self.assertEqual(root.findtext('defaultcontrol'), ET.fromstring(original).findtext('defaultcontrol'))
        # The shared page reuses ids across mutually exclusive row variants; the wrapper must not change that.

    def test_install_adds_page_and_portrait_fonts_without_touching_portrait(self):
        page = generated_library_status()
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / 'portrait').mkdir()
            (skin / 'portrait/Font.xml').write_text('<fonts><fontset id="Default"><font><name>p_body</name><filename>Inter-Regular.ttf</filename><size>46</size></font>'
                                                    '<font><name>other</name><filename>x.ttf</filename><size>9</size></font></fontset></fonts>')
            (skin / 'portrait/IOSLibraryStatus.xml').write_text(page, encoding='utf-8')
            (skin / '1080i/Font.xml').write_text('<fonts><fontset id="Default"/><fontset id="Second"/></fonts>')
            before = (skin / 'portrait/IOSLibraryStatus.xml').read_bytes()
            self.assertEqual(column.install(skin, {'IOSLibraryStatus.xml': {}}), ['IOSLibraryStatus.xml'])
            first = (skin / '1080i/IOSLibraryStatus.xml').read_bytes()
            column.install(skin, {'IOSLibraryStatus.xml': {}})
            self.assertEqual(first, (skin / '1080i/IOSLibraryStatus.xml').read_bytes())
            self.assertEqual(before, (skin / 'portrait/IOSLibraryStatus.xml').read_bytes())
            for fontset in ET.parse(skin / '1080i/Font.xml').getroot().findall('fontset'):
                self.assertEqual([f.findtext('name') for f in fontset.findall('font')], ['p_body'])

    def test_pages_only_a_phone_opens_are_taken_out_again(self):
        """The step before gives every phone page a landscape copy; these three stopped the Windows build at its own check of the focus rings (one base, 2026-12-29)."""
        import tempfile
        import windows_apply_ui
        with tempfile.TemporaryDirectory() as folder:
            for sub in ('1080i', 'portrait'):
                (Path(folder) / sub).mkdir()
                for name in (*windows_apply_ui.PHONE_PAGES, 'IOSOnboarding.xml'):
                    (Path(folder) / sub / name).write_text('<window />', encoding='utf-8')
            windows_apply_ui.drop_phone_pages(folder)
            self.assertEqual([f.name for f in (Path(folder) / '1080i').iterdir()], ['IOSOnboarding.xml'])
            self.assertEqual(len(list((Path(folder) / 'portrait').iterdir())), len(windows_apply_ui.PHONE_PAGES) + 1)      # the phone's folder is read only here

    def test_default_install_places_every_generated_app_page(self):
        page = generated_library_status()
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / 'portrait').mkdir()
            (skin / 'portrait/Font.xml').write_text('<fonts><fontset id="Default"/></fonts>')
            (skin / '1080i/Font.xml').write_text('<fonts><fontset id="Default"/></fonts>')
            for name in list(column.PAGES) + ['IOSLive.xml', 'IOSSports.xml', 'Custom_1105_Search.xml']:
                (skin / 'portrait' / name).write_text(page, encoding='utf-8')
            placed = column.install(skin)
            self.assertIn('IOSLive.xml', placed)
            self.assertIn('IOSSports.xml', placed)
            self.assertNotIn('Custom_1105_Search.xml', placed)
            self.assertTrue((skin / '1080i/IOSSports.xml').is_file())

    def test_install_refuses_an_unstaged_skin(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                column.install(folder)

    def test_every_font_the_page_uses_is_a_portrait_font(self):
        import re
        used = set(re.findall(r'<font>(p_[a-z0-9_]+)</font>', generated_library_status()))
        self.assertTrue(used)
        self.assertTrue(all(name.startswith('p_') for name in used))



def generated(name, builder=None):
    """A shared portrait page by file name, from the shared generators (read only)."""
    import sys
    sys.path.insert(0, str(shared_files.LIB))
    import portrait, pages
    p = portrait
    if name == 'DialogContextMenu.xml':
        return p.context_menu('<window type="dialog"><onload>AlarmClock(Refocus,SetFocus(1001),00:00,silent)</onload></window>')
    if name == 'IOSWatchGet.xml':
        return pages.watch_get_sheet(p)
    if name in ('IOSSeasonQuality.xml', 'IOSSeasonReady.xml', 'IOSSeasonEpisodes.xml', 'IOSSeasonMenu.xml'):
        return {'IOSSeasonQuality.xml': pages.season_quality_sheet, 'IOSSeasonReady.xml': pages.season_ready_sheet,
                'IOSSeasonEpisodes.xml': pages.season_episodes_sheet, 'IOSSeasonMenu.xml': pages.season_menu_sheet}[name](p)
    if name == 'IOSStreamQuality.xml':
        return pages.stream_quality_sheet(p)
    raise KeyError(name)


class TapTargets(unittest.TestCase):
    """What a left click on a movie or a show opens: the Stream / Download page, and the show page (owner, 2026-12-10)."""
    def test_every_tap_target_is_placed_in_landscape(self):
        self.assertIn('MyVideoNav.xml', column.PAGES)       # a show: hero, Play / Download Season, Episodes

    def test_stream_download_page_is_wide_and_keeps_its_contract(self):
        wide = ET.fromstring(watch.watch_xml())
        shared = ET.fromstring(generated('IOSWatchGet.xml'))
        ids = lambda root: {n.get('id') for n in root.iter('control') if n.get('id')}
        self.assertEqual(ids(wide), ids(shared))                                  # Stream, Download, Cancel, outside tap
        text = watch.watch_xml()
        for key in ('title', 'sub', 'poster', 'head', 'hint', 'glow'):
            self.assertIn('Window().Property(%s)' % key, text)                    # every property watch_get.props fills
        self.assertEqual(wide.findtext('defaultcontrol'), '9821')

    def test_the_keyboard_check_lets_the_plain_loading_circle_be_and_nothing_else(self):
        import dpad, loadingcard      # the circle has no button by design; the package build stopped on it (GitHub run, 2026-12-26)
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder) / '1080i'
            pages.mkdir()
            (pages / 'IOSRing.xml').write_text(loadingcard.ring(), encoding='utf-8')
            (pages / 'IOSOther.xml').write_text(loadingcard.ring(), encoding='utf-8')
            self.assertEqual(dpad.problems(folder), [('IOSOther.xml', 'nothing focusable')])

    def test_arrows_on_the_stream_download_page_stay_on_its_buttons(self):
        import dpad      # it fills every direction left open: Down on Cancel went to the unseen "tap outside" button
        root = ET.fromstring(dpad.fix(watch.watch_xml(), 'IOSWatchGet.xml') or watch.watch_xml())
        buttons = {n.get('id'): n for n in root.iter('control') if n.get('type') == 'button'}
        for ident in ('9821', '9822', '9811'):
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                targets = [e.text for e in buttons[ident].findall(way)]
                self.assertTrue(targets, (ident, way))
                self.assertTrue(set(targets) <= {'9821', '9822', '9811', 'noop'}, (ident, way, targets))
        for way in ('onup', 'ondown', 'onleft', 'onright'):      # and from the outside tap any arrow comes back
            self.assertEqual([e.text for e in buttons['9812'].findall(way)], ['9821'], way)

    def test_quality_picker_is_wide_and_keeps_its_contract(self):
        import re
        text = quality.quality_xml()
        ids = lambda xml: {n.get('id') for n in ET.fromstring(xml).iter('control') if n.get('id')}
        self.assertEqual(ids(text), ids(generated('IOSStreamQuality.xml')) - {'9841', '9842'})      # those two only count the phone card's lines (pages.foot_card)
        #       # four boxes, both Cancels, outside tap, and the message buttons (the phones have them since 1.5)
        shared = set(re.findall(r'Window\(\)\.Property\(([^)]+)\)', generated('IOSStreamQuality.xml')))
        shared -= {'q.%d.%s' % (n, part) for n in (1, 2, 3, 4) for part in ('seeders', 'tone')}      # the PC boxes say no seeders (board p2p-ask-01)
        shared -= {'msg.logo', 'poster.fit'}      # only a phone fills them: the logo on "why nothing plays" and a channel's logo as the poster (why_not.py, board mobile-17)
        self.assertTrue(shared <= set(re.findall(r'Window\(\)\.Property\(([^)]+)\)', text)), shared)
        self.assertEqual(ET.fromstring(text).findtext('defaultcontrol'), '9801')

    def test_quality_picker_card_stays_centred_on_a_taller_screen(self):
        # Owner 2026-12-21 (3:2): the card sat near the top. Boxes, Cancel and poster sit in one group centred on the canvas; the backdrop and outside tap stay full-canvas.
        root = ET.fromstring(quality.quality_xml())
        top = list(root.find('controls'))[0]
        held = [c for c in top if c.get('type') == 'group' and c.findtext('centertop') == '50%']
        self.assertEqual(len(held), 1)
        self.assertEqual((held[0].findtext('width'), held[0].findtext('height')), ('1920', '1080'))
        inside = {n.get('id') for n in held[0].iter('control') if n.get('id')}
        self.assertTrue({'9801', '9802', '9803', '9804', '9811', '9813'} <= inside, inside)
        self.assertNotIn('9812', inside)

    def test_season_sheets_become_centred_cards_with_the_shared_contract(self):
        for name in sheets.PAGES:
            original = generated(name)
            wrapped = sheets.wrap(original)
            ids = lambda xml: {n.get('id') for n in ET.fromstring(xml).iter('control') if n.get('id')}
            self.assertEqual(ids(wrapped) - {str(sheets.SCRIM), '9097'}, ids(original) - {'9099'}, name)    # every shared id (the menu's own scrim is replaced)
            root = ET.fromstring(wrapped)
            zoom = [a for a in root.iter('animation') if a.get('effect') == 'zoom' and a.get('condition') == 'true']
            self.assertEqual(len(zoom), 1, name)
            card = [c for c in root.find('controls') if c.get('type') == 'group'][-1]
            self.assertLessEqual(int(card.findtext('height')) * float(zoom[0].get('start')) / 100, sheets.MAX_HEIGHT + 1, name)   # fits the screen
            self.assertEqual(root.findtext('defaultcontrol'), ET.fromstring(original).findtext('defaultcontrol'), name)

    def test_every_bell_sheet_is_a_card_with_title_done_and_both_switches_in_view(self):
        """HOME PC, 2026-12-31 (The Simpsons): the phone's sheet stood below the window; only the title and Done showed, and OK flipped a switch nobody saw."""
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import portrait, pages, dpad
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / 'portrait').mkdir(), (skin / '1080i').mkdir()
            phone = {n: pages.bell_sheet(portrait, mode=m, out=o, rows=r).encode() for n, m, o, r in pages.BELL_VARIANTS}
            for name, data in phone.items():
                (skin / 'portrait' / name).write_bytes(data)
            self.assertEqual(sheets.install(skin, ()), sorted(phone))
            self.assertEqual({p.name: p.read_bytes() for p in (skin / 'portrait').iterdir()}, phone)      # the phone's own pages are only read
            dpad.install(skin), dpad.install_focus(skin)
            for name, mode, out, rows in pages.BELL_VARIANTS:
                root = ET.parse(str(skin / '1080i' / name)).getroot()
                card = sheets.card_of([c for c in root.find('controls') if c.findtext('width') == '1080'])
                scale = [float(a.get('end')) / 100 for a in card.findall('animation') if a.get('effect') == 'zoom'][0]
                self.assertGreaterEqual(scale, .68, name)      # its words stay readable
                place = dpad.geometry(root)[0]
                ends = lambda i: [540 + (y - 540) * scale for y in (place[i][1], place[i][1] + place[i][3])]
                wanted = ['9773', '9771', '9772'] + ['9774'] * (out > 0) + ['9770'] * (mode == 'list')
                for ident in wanted:
                    self.assertGreaterEqual(ends(ident)[0], 30, (name, ident)), self.assertLessEqual(ends(ident)[1], 1050, (name, ident))
                order = ['9773'] + ['9774'] * (out > 0) + ['9770'] * (mode == 'list') + ['9771', '9772']
                for above, below in zip(order, order[1:]):
                    self.assertLessEqual(ends(above)[1], ends(below)[0], (name, above, below))      # nothing over another
                default, ids, edges = dpad.graph(ET.tostring(root, encoding='unicode'), live=True)
                self.assertTrue(set(wanted) <= dpad.reach(default, edges), name)
                text = ET.tostring(root, encoding='unicode')
                for ident in ('9771', '9772'):
                    self.assertIn('Control.HasFocus(%s)' % ident, text, name)      # what OK would flip has the ring
                if mode == 'list':
                    listed = next(n for n in root.iter('control') if n.get('id') == '9770')
                    shown = int(listed.findtext('height')) // 132
                    self.assertEqual(shown, {(4, 1): 3, (4, 2): 2, (3, 2): 2}.get((rows, out), rows), name)
                    foot = int(listed.findtext('top')) + int(listed.findtext('height'))
                    chevron = next(n for n in root.iter('control') if (n.findtext('texture') or '').endswith('chevron-down.png'))
                    self.assertEqual(int(chevron.findtext('top')), foot, name)
                    frame = [n for n in root.iter('control') if n.get('type') == 'image' and n.findtext('top') == listed.findtext('top') and 'round.png' in (n.findtext('texture') or '')][0]
                    self.assertEqual(int(frame.findtext('height')), shown * 132 + (44 if rows == 4 or shown < rows else 0), name)

    def test_the_chosen_row_of_the_menu_has_no_seam_through_its_middle(self):
        """HOME PC, 2026-12-31: a border above and one below left one pixel of the row between them, and Kodi drew that strip twice."""
        menu = ET.fromstring(generated('DialogContextMenu.xml'))
        seen = set()
        for image in menu.iter('control'):
            texture = image.find('texture')
            name = (texture.text or '').rsplit('/', 1)[-1] if texture is not None else ''
            if name in ('menu_first.png', 'menu_last.png'):
                left, top, right, bottom = (int(n) for n in texture.get('border').split(','))
                self.assertGreater(int(image.findtext('height')) - top - bottom, 60)
                self.assertEqual((left, right, max(top, bottom)), (64, 64, 64))
                seen.add(name)
        self.assertEqual(seen, {'menu_first.png', 'menu_last.png'})

    def test_long_press_menu_is_the_phones_menu_in_one_centred_column(self):
        original = generated('DialogContextMenu.xml')
        wrapped = contextmenu.wrap(original)
        ids = lambda xml: {n.get('id') for n in ET.fromstring(xml).iter('control') if n.get('id')}
        self.assertEqual(ids(wrapped), ids(original))                           # list 996, button 1000, rows 1001.., the backdrop
        root = ET.fromstring(wrapped)
        self.assertEqual(root.findtext('defaultcontrol'), '996')
        self.assertIn(ET.fromstring(original).findtext('onload'), [n.text for n in root.findall('onload')])      # the page's own stays (the other one closes the menu on built-in add-ons)
        controls = list(root.find('controls'))
        self.assertEqual([c.get('type') for c in controls], ['button', 'group'])                               # no dim: the pressed poster keeps its colours
        self.assertEqual((controls[0].get('id'), controls[0].findtext('width'), controls[0].findtext('height')), ('9099', '1920', '1080'))
        self.assertEqual(controls[0].findtext('onclick'), 'Dialog.Close(contextmenu)')
        slides = [a for a in controls[1].findall('animation') if a.get('effect') == 'slide']
        self.assertEqual(len(slides), 15)                                                                      # 2 row kinds x 7 places: the menu opens beside the pressed item
        self.assertTrue(all('Portrait.MenuWide' in a.get('condition') for a in slides))   # an episode row has a wide slide with no slot
        zoom = [a for a in controls[1].findall('animation') if a.get('effect') == 'zoom']
        self.assertEqual(len(zoom), 1)
        self.assertLessEqual(2090 * float(zoom[0].get('start')) / 100, 1080.5)                                # the column fits the height

    def test_season_quality_best_fit_is_the_pickers_green_box_and_tag(self):
        text = sheets.wrap(generated('IOSSeasonQuality.xml'))
        self.assertEqual(text.count('qc_tag.png'), 3)                    # one tag per row, shown only on the recommended one
        self.assertEqual(text.count('qc_box_line.png'), 3)               # the green outline, per row
        for n in (1, 2, 3):
            self.assertIn('!String.IsEmpty(Window().Property(q.%d.rec))' % n, text)
            self.assertIn('!String.IsEmpty(Window().Property(q.%d.on)) + String.IsEmpty(Window().Property(q.%d.rec))' % (n, n), text)   # blue only when not the best fit

    def test_every_season_card_has_a_visible_close_button(self):
        for name in sheets.PAGES:
            root = ET.fromstring(sheets.wrap(generated(name)))
            buttons = [n for n in root.iter('control') if n.get('id') in ('9721', '9731', '9761', '9097')]
            self.assertTrue(buttons, name)
            for button in buttons:
                self.assertIn('glass_', button.findtext('texturenofocus') or '', name)      # a pill to click, not bare text

    def test_done_and_close_are_the_same_size(self):
        sizes = set()
        for name in sheets.PAGES:
            root = ET.fromstring(sheets.wrap(generated(name)))
            for n in root.iter('control'):
                if n.get('id') in ('9761', '9097'):
                    sizes.add((n.findtext('width'), n.findtext('height')))
        self.assertEqual(sizes, {('240', '72')})

    def test_show_page_keeps_the_shared_controls_in_a_wide_layout(self):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import portrait
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'),
                           heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        wide = ET.fromstring(show.place(page))
        # Sir 2026-12-26: the plain list is not drawn over a show's listing while it is being asked for again
        plain = next(n for n in wide.iter('control') if n.get('id') == '51')
        self.assertIn(show.BARE, [a.get('condition') for a in plain.findall('animation')])
        nodes = {}
        for n in wide.iter('control'):
            if n.get('id'):
                nodes.setdefault(n.get('id'), n)
        for ident in ('9900', '9002', '9003', '9005', '50', '60', '52', '9001'):
            self.assertIn(ident, nodes)
        for ident in ('9002', '9003'):
            self.assertTrue(nodes[ident].findall('onclick'))                      # the shared Play / Download actions
        self.assertEqual(nodes['9900'].findtext('width'), '1920')
        self.assertEqual(nodes['60'].findtext('width'), '1920')
        self.assertNotIn('p_btn', ET.tostring(nodes['9002'], encoding='unicode'))  # desktop fonts only in the new capsules
        # PC hot-edit (round 5): the grouplist scrolls to Play only when focus moves into it from outside, so the page sends focus to Back, then Play, after the folder loaded
        loads = ' '.join(o.text for o in wide.findall('onload'))
        self.assertIn('showfocus,9001),00:03', loads)
        self.assertIn('showfocus,9002),00:04', loads)
        for ident in ('52', '60'):      # Sir 2026-12-26, one page: laid out too tall to scroll inside itself, so only the whole page moves
            self.assertEqual(nodes[ident].findtext('height'), str(show.BODY_HEIGHT))
        self.assertEqual(nodes['9900'].findtext('width'), '1920')

    def test_show_page_starts_at_its_top_and_lists_fit(self):
        xml = ('<window><defaultcontrol always="true">50</defaultcontrol><controls>'
               '<control type="grouplist" id="9900"><height>2090</height>'
               '<control type="button" id="9002"><height>1</height></control>'
               '<control type="list" id="60"><height>2090</height></control></control></controls></window>')
        out = ET.fromstring(column.wrap(xml, heights={9900: 1080, 60: 1080}, top=9002))
        nodes = {n.get('id'): n for n in out.iter('control') if n.get('id')}
        self.assertEqual(nodes['9900'].findtext('height'), '1080')
        self.assertEqual(nodes['60'].findtext('height'), '1080')
        self.assertEqual(out.findtext('defaultcontrol'), '50')                     # a grid still opens as it always did
        self.assertIn('showfocus,9002)', out.findtext('onload'))                    # Play takes focus after the page loads


class Toasts(unittest.TestCase):
    def test_elementum_housekeeping_and_addon_updates_are_not_drawn_but_other_toasts_are(self):
        import importlib.util, sys
        sys.path.insert(0, str(shared_files.LIB))
        import pages
        spec = importlib.util.spec_from_file_location('win_toasts', ROOT / 'migration/windows/ui/toasts.py')
        toasts = importlib.util.module_from_spec(spec);spec.loader.exec_module(toasts)
        page = pages.notification_dialog('Kodi-iOS player controls: notification', '410', 40, 1100, 'font_main_bold', 'font_midi')
        out = ET.fromstring(toasts.place(page))
        group = [c for c in out.find('controls').findall('control') if c.get('type') == 'group'][0]
        shown = group.findtext('visible')
        for word in ('Magneto', 'Elementum', 'updates available'):
            self.assertIn(word, shown)
        self.assertTrue(shown.startswith('!['))                                   # hidden only for these
        self.assertIsNotNone(out.find(".//control[@id='401']"))                   # the heading and text controls Kodi fills are still there
        self.assertEqual(toasts.place(toasts.place(page)), toasts.place(page))    # placing twice changes nothing


class DesktopStatus(unittest.TestCase):
    def test_wide_library_status_keeps_every_shared_control_id(self):
        shared = ET.fromstring(generated_library_status())
        wide = ET.fromstring(status.xml())
        ids = lambda root: {n.get('id') for n in root.iter('control') if n.get('id')}
        self.assertEqual(ids(wide) - {str(status.RIGHT_LIST)}, ids(shared))     # the page script finds everything it fills
        self.assertEqual(status.BAR_W, status.CARD_W - 2 * status.BAR_X)         # the installed library_page.py is patched to this bar
        with tempfile.TemporaryDirectory() as folder:
            source = (shared_files.LIB / 'library_page.py').read_text(encoding='utf-8')
            (Path(folder) / 'library_page.py').write_text(source, encoding='utf-8')
            status.patch_constants(folder);status.patch_constants(folder)          # idempotent
            text = (Path(folder) / 'library_page.py').read_text(encoding='utf-8')
            self.assertIn('= %d, %d, %d, %d, %d' % (status.BAR_X, status.BAR_W, status.BAR_Y, status.BAR_H, status.BAR_GAP), text)
            self.assertIn('SLIM_TEXT_W = %d' % status.TEXT_W, text)


class DesktopGrid(unittest.TestCase):
    PAGE = ('<window><controls><control type="group"><left>420</left><width>1080</width>'
            '<control type="panel" id="53"><left>54</left><top>320</top><width>1026</width><visible>Container.Content(movies)</visible>'
            '<itemlayout width="332" height="486"><control type="image"><left>0</left><top>0</top><width>308</width><height>462</height></control></itemlayout>'
            '<focusedlayout width="332" height="486"><control type="image"><left>0</left><top>0</top><width>308</width><height>462</height></control></focusedlayout></control>'
            '</control></controls></window>')

    def test_poster_grid_is_seven_wide_with_a_whole_title_under_each_poster(self):
        root = ET.fromstring(grid.place(self.PAGE))
        panel = [n for n in root.iter('control') if n.get('id') == '53'][0]
        self.assertEqual(panel.findtext('width'), '1776')
        self.assertGreaterEqual(1776 // int(panel.find('itemlayout').get('width')), 7)
        for name in ('itemlayout', 'focusedlayout'):
            layout = panel.find(name)
            inner = layout.find('control[@type="group"]')                         # the poster and title sit in a group that hides ".." rows
            self.assertEqual(inner.find('control/width').text, '231')            # the shared poster, scaled to 3/4
            title = [n for n in inner.findall('control') if n.get('type') == 'textbox']
            self.assertEqual(len(title), 2)                                      # a textbox wraps whole lines, never "..."; the first is the no-poster placeholder
            self.assertIn('String.IsEmpty(ListItem.Art(poster))', title[0].findtext('visible'))
            self.assertEqual(title[0].findtext('label'), '$INFO[ListItem.Label]')
            self.assertEqual(title[1].findtext('label'), '$INFO[ListItem.Label]')


class DesktopStartup(unittest.TestCase):
    def test_fuse_splash_is_replaced_by_the_apps_own_start_up(self):
        files = startup.files()
        blank = ET.fromstring(files[startup.SPLASH])
        self.assertEqual(blank.get('type'), 'dialog')
        self.assertEqual(blank.findtext('visible'), 'false')                 # the shared empty window: never shown
        self.assertEqual(len(blank.find('controls')), 0)
        text = files[startup.STARTUP]
        self.assertIn('FuseStartupDone', text)                              # straight to Home after the first open
        self.assertIn('Portrait.FirstCover', text)                          # and the Getting ready cover on the first
        self.assertNotIn('Reticulating', text)
        ready = ET.fromstring(files[startup.READY])                       # the loader the service opens: shared ids, centred
        self.assertEqual(ready.find('defaultcontrol').text, '9300')
        self.assertIn('Getting Kodi ready', files[startup.READY])
        self.assertNotIn('<centertop>40%', files[startup.READY])           # the K sits above the title on the 1080-high canvas

    def test_home_has_the_first_cover_on_top_and_it_cannot_stay(self):
        # Package 241: Startup.xml went to Home 3 s before the service could open its screen, and Home had no cover of its own.
        import getting_ready
        page = '<window><onload>noop</onload><controls><control type="group" id="1" /></controls></window>'
        new = startup.home_cover(page, startup.files()[startup.STARTUP])
        root = ET.fromstring(new)
        self.assertEqual([c.get('id') for c in root.find('controls')], ['1', None])        # the last control is drawn over the rest
        cover = root.find('controls')[-1]
        shown = cover.findtext('visible')
        self.assertEqual(shown, '[%s] + String.IsEmpty(Window(Home).Property(%s))' % (getting_ready.COVER, startup.GONE))
        self.assertIn('Getting Kodi ready', ET.tostring(cover, encoding='unicode'))
        clock = root.find('onload')                                                        # the way out that needs no service
        self.assertEqual(clock.text, 'AlarmClock(KodiFirstCover,SetProperty(%s,1,home),%s,silent)' % (startup.GONE, startup.LONGEST))
        self.assertEqual(clock.get('condition'), '[%s] + !System.HasAlarm(KodiFirstCover)' % getting_ready.COVER)      # never on a start that is not the first
        minutes, seconds = startup.LONGEST.split(':')
        self.assertLessEqual(int(minutes) * 60 + int(seconds), 30)
        self.assertEqual(startup.home_cover(new, startup.files()[startup.STARTUP]), new)
        with self.assertRaises(ValueError):
            startup.home_cover('<window></window>', startup.files()[startup.STARTUP])


class DesktopTitle(unittest.TestCase):
    """Landscape title details (page 1). Fixture evidence; the render was inspected in the Linux rig only."""
    def test_keeps_the_shared_page_contract(self):
        root = ET.fromstring(title.info_xml())
        ids = {n.attrib['id'] for n in root.iter('control') if 'id' in n.attrib}
        self.assertTrue({'8', '9010', '9001', '5100', '4'} <= ids)
        for n in range(6):
            self.assertIn(str(5101 + n), ids)          # the shared Info Page rows
        self.assertEqual(root.findtext('defaultcontrol'), '8')

    def test_text_never_depends_on_a_fixed_box(self):
        xml = title.info_xml()
        self.assertIn('<height max="330">auto</height>', xml)     # a long title grows the list instead of overlapping
        self.assertNotIn('<scroll>true', xml)
        import re
        fonts = set(re.findall(r'<font>([a-z_0-9]+)</font>', xml))
        self.assertTrue(fonts and all(f.startswith('wd_') for f in fonts), fonts)

    def test_uses_the_shared_info_variables_through_a_windows_include(self):
        self.assertIn('Portrait_Info_cast', title.variables_include())
        self.assertIn('Portrait_Info_cast', title.info_xml())

    def test_install_is_idempotent_keeps_backup_and_portrait_files(self):
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / 'portrait').mkdir()
            (skin / 'portrait/DialogVideoInfo.xml').write_text('<window>ios</window>')
            (skin / '1080i/DialogVideoInfo.xml').write_text('<window>fuse</window>')
            (skin / '1080i/Includes.xml').write_text('<includes><include file="A.xml"/></includes>')
            title.install(skin)
            first = [(skin / '1080i' / n).read_bytes() for n in ('DialogVideoInfo.xml', 'Includes_Windows.xml', 'Includes.xml')]
            title.install(skin)
            self.assertEqual(first, [(skin / '1080i' / n).read_bytes() for n in ('DialogVideoInfo.xml', 'Includes_Windows.xml', 'Includes.xml')])
            self.assertEqual((skin / 'windows-original-DialogVideoInfo.xml').read_text(), '<window>fuse</window>')
            self.assertEqual((skin / 'portrait/DialogVideoInfo.xml').read_text(), '<window>ios</window>')
            self.assertEqual((skin / '1080i/Includes.xml').read_text().count('Includes_Windows.xml'), 1)


class DesktopMovieDetails(unittest.TestCase):
    """Movie Details page, approved boards 1 to 3 (docs: migration/windows/mockups/movie-details-approved.html). Fixture evidence; the render was seen in the Linux rig only."""
    def setUp(self):
        self.xml = title.info_xml()
        self.root = ET.fromstring(self.xml)

    def controls(self):
        return {n.attrib['id']: n for n in self.root.iter('control') if 'id' in n.attrib}

    def test_a_movie_has_its_own_rows_and_every_other_title_keeps_the_shared_ones(self):
        ids = self.controls()
        for n in range(6):
            self.assertIn(str(5101 + n), ids)
        movie_rows = [str(5201 + n) for n in range(6) if n != 2]            # not Seasons
        for ident in movie_rows:
            self.assertIn(ident, ids)
        self.assertNotIn('5203', ids)

    def test_the_movie_rows_hide_for_other_titles_so_nothing_is_asked_twice(self):
        rows = [g for g in self.root.iter('control') if g.get('type') == 'group' and g.find('visible') is not None and 'Container(52' in (g.findtext('visible') or '')]
        self.assertEqual(len(rows), 5)
        for g in rows:
            self.assertIn(title.MOVIE, g.findtext('visible'))
        shared = [g for g in self.root.iter('control') if g.get('type') == 'group' and 'Container(51' in (g.findtext('visible') or '')]
        self.assertEqual(len(shared), 6)
        for g in shared:
            self.assertIn(title.OTHER, g.findtext('visible'))

    def test_the_buttons_do_what_the_right_click_menu_rows_do(self):
        ids = self.controls()
        click = lambda ident: ids[ident].findtext('onclick')
        self.assertEqual(click('8'), 'noop')      # Kodi's own Play of this window starts the film; an order of ours started it twice (test_v13b_title.py)
        self.assertIn('RunScript(service.kodi.ios.bootstrap,download,kind=movie', click('8101'))   # the menu's Download row (bundled download.py)
        self.assertIn('tmdb=$INFO[ListItem.UniqueID(tmdb)]', click('8101'))
        self.assertEqual(click('8102'), 'Action(ToggleWatched)')
        self.assertIn('favourite,kind=media', click('8103'))                                         # the star: a movie favourite that plays it
        self.assertNotIn('8104', ids)                                                              # the "..." button did nothing over Kodi's information window

    def test_play_download_and_the_round_buttons_sit_in_one_row_for_the_arrow_keys(self):
        row = next(g for g in self.root.iter('control') if g.get('type') == 'grouplist' and g.findtext('orientation') == 'horizontal'
                   and g.find('.//control[@id="8"]') is not None)
        found = [c.get('id') for c in row.iter('control') if c.get('type') == 'button']
        self.assertEqual(found, ['8', '8101', '8102', '8103'])
        self.assertEqual(self.xml.count('id="8"'), 1)                     # never two controls with one id

    def test_quality_chips_come_only_from_what_kodi_knows(self):
        self.assertIn('Windows_Movie_Resolution', title.variables_include())
        self.assertIn('ListItem.VideoResolution', title.variables_include())
        self.assertIn('ListItem.HdrType', self.xml)
        for invented in ('>4K HDR<', '>1080p<', '>720p<'):
            self.assertNotIn(invented, self.xml)                           # the sizes are not drawn as fixed text on the page

    def test_the_poster_and_the_bright_art_leave_when_the_focus_is_in_a_row(self):
        self.assertIn('Control.HasFocus(5201)', self.xml)
        self.assertIn('!%s' % '[Control.HasFocus(8) | Control.HasFocus(9001)', self.xml)
        self.assertIn('Art(poster)', self.xml)

    def test_down_from_play_reaches_the_first_movie_row_that_has_something(self):
        play = self.controls()['8']
        downs = [(d.get('condition') or '', d.text) for d in play.iter('ondown')]
        self.assertIn((title.MOVIE + ' + Integer.IsGreater(Container(5201).NumItems,0)', '5201'), downs)
        cast = self.controls()['5201']
        self.assertEqual([u.text for u in cast.iter('onup')][-1], '8')

    def test_a_show_is_sent_to_its_page_and_never_sees_the_details_page(self):
        self.assertEqual(self.root.findall('onload'), [])
        episodes = self.controls()['9010']
        self.assertIsNone(episodes.find('onfocus'))                       # arrows may rest on it
        clicks = [c.text for c in episodes.findall('onclick')]
        self.assertEqual(clicks[1], 'Dialog.Close(movieinformation,true)')   # Kodi opens nothing while this dialog is up
        self.assertTrue(clicks[0].startswith('SetProperty(%s,' % title.SHOW_PATH))
        self.assertIn('SetFocus(9010)', [f.text for f in self.controls()['8'].findall('onfocus')])
        self.assertIn('String.IsEqual(ListItem.DBType,tvshow)', title.OTHER)
        self.assertNotIn('DBType,movie', title.MOVIE)                       # a film with no type still gets the new page

    def test_the_details_lines_draw_only_when_there_is_a_value(self):
        for info in ('ListItem.Director', 'ListItem.Writer', 'ListItem.Studio', 'ListItem.Premiered'):
            self.assertIn('!String.IsEmpty(%s)' % info, self.xml)


class MenuDetailsRowForShows(unittest.TestCase):
    """Owner 2026-12-12: Details is for movies only. Kodi lists the row itself, so for a show it reads Episodes (TV glyph) and opens the show page."""
    def test_the_menu_reads_the_windows_variables_and_a_show_has_no_details_row(self):
        spec = importlib.util.spec_from_file_location('windows_ctx', ROOT / 'migration/windows/ui/contextmenu.py')
        ctx = importlib.util.module_from_spec(spec); spec.loader.exec_module(ctx)
        variables = ctx.variables()
        self.assertIn('Windows_Ctx_Label_5', variables)
        self.assertIn('>Episodes<', variables)
        self.assertIn('Portrait.MenuShow', variables)
        wrapped = ctx.wrap('<window><controls><control type="button" id="9099"/><control type="label"><label>$VAR[Portrait_Ctx_Label_2]</label></control>'
                           '<control type="image"><texture>$VAR[Portrait_Ctx_Icon_2]</texture></control></controls></window>')
        self.assertIn('Windows_Ctx_Label_2', wrapped)
        self.assertIn('Windows_Ctx_Icon_2', wrapped)
        self.assertNotIn('Portrait_Ctx_', wrapped)

    def test_home_rows_say_when_the_focused_item_is_a_show(self):
        spec = importlib.util.spec_from_file_location('windows_home_show', ROOT / 'migration/windows/ui/home.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        xml = module.home_xml(fixture=True)
        self.assertIn('SetProperty(Portrait.MenuShow,1,home)', xml)
        self.assertIn('ClearProperty(Portrait.MenuShow,home)', xml)


class DesktopShowPage(unittest.TestCase):
    """Show page, approved boards 1 to 4 (migration/windows/mockups/show-page-approved.html). Fixture evidence; rig only."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('windows_show_page', ROOT / 'migration/windows/ui/show.py')
        cls.show = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.show)

    def test_variables_say_resume_and_ask_tmdb_by_the_shows_id(self):
        v = wordsui.english(self.show.variables())
        ET.fromstring(v)
        self.assertIn('Windows_Show_Play_Label', v)
        self.assertIn('Resume S$INFO[Window(Home).Property(KodiIOS.ShowContinueSeason)]', v)
        self.assertIn('Windows_Season_Chip', v)
        for key in ('cast', 'crew', 'similar', 'videos'):
            self.assertIn('Windows_Show_%s' % key, v)
        self.assertIn('tvshow.tmdb_id', v)

    def test_play_is_there_without_download_and_the_phones_season_list_is_never_seen(self):
        """Page check, 2026-12-27 (both in 1.3 too): no Play on a show with no Download, and the phone's season pills over Back."""
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        find = self.show.find
        half, full = (find(shared, n).findtext('visible') for n in (9002, 9008))
        page = self.show.show_list(shared)
        play = find(page, 9002)
        self.assertIn('[%s] | [%s]' % (half, full), [v.text for v in play.findall('visible')])
        seasons = find(page, 50)
        self.assertLess(int(seasons.findtext('left')) + int(seasons.findtext('width')), 0)
        self.assertNotIn('false', [v.text for v in seasons.findall('visible')])       # it stays the page's view
        self.assertEqual([e.text for e in seasons.findall('onup')], ['9002'])
        self.assertEqual([e.text for e in seasons.findall('ondown')], ['60', '9002'])
        for node in page.iter('control'):      # no arrow leads to the unseen list
            self.assertNotIn('50', [e.text for tag in ('onup', 'ondown', 'onleft', 'onright') for e in node.findall(tag)], node.get('id'))
        self.assertTrue(4 * 31.5 + 5 < self.show.PLOT_BOX < 5 * 31)                   # four whole lines and the tails of the fourth

    def test_no_ring_on_the_show_or_person_page_starts_off_the_screen(self):
        """Sir's photo, 2026-12-27: Back's ring cut by the left edge. The build runs the same check over every window (windows_apply_ui)."""
        dpad = WindowsNotifications.load(None, 'dpad')
        person = WindowsNotifications.load(None, 'person')
        column = WindowsNotifications.load(None, 'column')
        shared = self.show.p.video_nav('<window/>')
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder) / '1080i'; pages.mkdir()
            (pages / 'MyVideoNav.xml').write_text(self.show.place(column.wrap(shared, heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)), encoding='utf-8')
            (pages / person.NAME).write_text(person.page(), encoding='utf-8')
            dpad.install(folder); dpad.install_focus(folder)      # the keyboard step draws rings of its own: the bell's was missed without it
            self.assertEqual(dpad.offscreen(folder), [])
            (pages / 'Cut.xml').write_text('<window><controls><control type="group"><left>-14</left><control type="image"><left>6</left><width>96</width><height>96</height>'
                                           '<texture>a/focusout_48.png</texture><visible>Control.HasFocus(9001)</visible></control></control></controls></window>', encoding='utf-8')
            self.assertEqual([name for name, _ in dpad.offscreen(folder)], ['Cut.xml'])
            # the number sheet, whose click-outside layer is a phone page high: no ring round that layer, and none cut
            import settings_category_page
            (pages / 'IOSNumberStepper.xml').write_text(settings_category_page.stepper_window(self.show.p), encoding='utf-8')
            dpad.install(folder); dpad.install_focus(folder)
            sheet = (pages / 'IOSNumberStepper.xml').read_text(encoding='utf-8')
            self.assertEqual((sheet.count('HasFocus(9905)'), sheet.count('HasFocus(9903)') > 0), (0, True))
            self.assertEqual([name for name, _ in dpad.offscreen(folder)], ['Cut.xml'])
            # a bar placed by its bottom alone stands low on the screen, not at its top; one pushed above the top is still found
            bar = ('<window><controls><control type="group"><bottom>%d</bottom><height>134</height><control type="image"><left>84</left><top>-6</top><width>900</width><height>146</height>'
                   '<texture>a/focusout_73.png</texture><visible>Control.HasFocus(9001)</visible></control></control></controls></window>')
            (pages / 'Low.xml').write_text(bar % 28, encoding='utf-8')
            (pages / 'Pushed.xml').write_text(bar % 946, encoding='utf-8')
            self.assertEqual([name for name, _ in dpad.offscreen(folder)], ['Cut.xml', 'Pushed.xml'])

    def test_the_show_page_has_one_bell_gold_while_the_show_is_followed(self):
        """HOME PC, 2027-01-01: the phone's bell stood at the top right beside the PC's own."""
        column = WindowsNotifications.load(None, 'column')
        page = self.show.place(column.wrap(self.show.p.video_nav('<window/>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002))
        root = ET.fromstring(page)
        ids = [c.get('id') for c in root.iter('control')]
        self.assertEqual((ids.count('9004'), ids.count(str(self.show.ROUND_IDS[1]))), (0, 1))
        self.assertNotIn('bell_grey.png', page)
        self.assertNotIn('bell_gold.png', page)
        gold = [c for c in root.iter('control') if c.find('texture') is not None and c.find('texture').get('colordiffuse') == self.show.p.BELL_GOLD and 'bell.png' in c.findtext('texture')]
        self.assertEqual([c.findtext('visible') for c in gold], ['!String.IsEmpty(Window(Home).Property(KodiIOS.Bell.On))'])

    def test_the_library_shows_select_and_dots_have_a_pill_of_their_own_height(self):
        page = WindowsNotifications.load(None, 'libraryshow').xml()
        for node in ET.fromstring(page.split('?>', 1)[1].split('-->', 1)[1]).iter('control'):
            for tag in ('texture', 'texturefocus'):
                if 'pill_134' in (node.findtext(tag) or ''):
                    self.assertIsNone(node.find(tag).get('border'), node.get('id'))      # 134 high with ends of 67: a border of 48 cuts them

    def test_the_previous_shows_art_title_and_plot_wait_for_the_new_listing(self):
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        page = self.show.show_list(shared)
        waiting = [c for c in page.iter('control') if any(a.get('condition') == 'Container.IsUpdating' for a in c.findall('animation'))]
        texts = ' '.join((c.findtext('texture') or '') + (c.findtext('label') or '') for c in waiting)
        for part in ('Portrait_Show_Art', 'Portrait_Show_Title', 'Portrait_Show_Plot'):
            self.assertIn(part, texts)
        for c in waiting:            # drawn clear, never hidden: a hidden child of the grouplist would move the page under it
            self.assertNotIn('Container.IsUpdating', ' '.join(v.text or '' for v in c.findall('visible')))

    def test_the_rows_below_the_episodes_fetch_even_when_they_start_empty(self):
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        rows = self.show.below()
        for n, (key, _) in enumerate(self.show.SHOW_ROWS):
            fetcher = self.show.row_fetchers()[n]
            self.assertEqual(fetcher.get('id'), str(self.show.FETCH_ID + n))
            self.assertEqual(fetcher.findtext('content'), '$VAR[Windows_Show_%s]' % key)
            self.assertLess(int(fetcher.findtext('left')), 0)
            group_visible = rows[n].findtext('visible')
            self.assertIn('Integer.IsGreater(Container(%d).NumItems,0)' % (self.show.FETCH_ID + n), group_visible)

    def test_the_rows_below_wait_for_the_episodes(self):
        """Owner 2026-12-20 (#193): TMDb Helper answers one call at a time; the four row builds started with the page and the episodes waited 13-28 s behind them."""
        for fetcher in self.show.row_fetchers():
            visible = fetcher.findtext('visible')
            self.assertIn('Integer.IsGreater(Container(60).NumItems,0)', visible)    # Kodi does not process a hidden list: no call until the episodes are in
            self.assertIn('Container.Content(seasons)', visible)
            self.assertIn('!Container(60).IsUpdating', visible)   # nor while list 60 still holds the show before's episodes (2026-12-20)

    def test_the_episode_list_keeps_its_own_up_and_down_inside_the_page_scroller(self):
        # Kodi's grouplist rewrites Up / Down of its direct children to their neighbours; list 60 must sit in a group so Down reaches the rows below.
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        page = self.show.show_list(shared)
        body = [c for c in page.findall('control') if c.get('id') == str(self.show.BODY_GROUP)][0]
        self.assertNotIn('60', [c.get('id') for c in body.findall('control')])
        group = [c for c in body.findall('control') if c.get('id') == str(self.show.EPISODES_GROUP)][0]
        self.assertEqual([c.get('id') for c in group.findall('control')], ['60'])
        self.assertEqual(group.findtext('visible'), group.find('control').findtext('visible'))
        self.assertEqual(group.findtext('height'), str(self.show.TALL_LIST))

    def test_the_rows_below_show_on_the_last_episode_without_a_wrapping_list_item(self):
        self.assertIn('Integer.IsEqual(Container(60).CurrentItem,Container(60).NumItems)', self.show.LATE)
        self.assertNotIn('ListItem(1)', self.show.LATE)      # wraps to the first episode on the last one

    def test_the_episodes_of_the_show_before_are_never_drawn_while_a_new_show_loads(self):
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        episodes = self.show.find(self.show.show_list(shared), 60)
        conds = [a.get('condition') for a in episodes.findall('animation')]
        self.assertIn('Container.IsUpdating | Container(60).IsUpdating', conds)
        self.assertFalse(any('IsUpdating' in (v.text or '') for v in episodes.findall('visible')))   # never hidden: it must keep fetching

    def test_the_wheel_at_either_end_of_the_episode_list_moves_on_with_the_page(self):
        # The wheel is Up / Down to the focused list; at its first row Up goes to the season chips or Play, at its last row Down goes to the
        # first row of cast / similar below it, so the page scrolls on instead of the list trapping the wheel.
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        page = self.show.show_list(shared)
        episodes = self.show.find(page, 60)
        ups = [n.text for n in episodes.findall('onup')]
        downs = [n.text for n in episodes.findall('ondown')]
        self.assertIn('9002', ups)
        self.assertTrue(downs and all(n.isdigit() and int(n) >= self.show.SHOW_ID for n in downs))
        self.assertGreater(self.show.BODY_HEIGHT, 1000 * self.show.ROW_H)                                  # nothing inside the page ever scrolls by itself

    def test_stale_episode_rows_do_not_hide_the_provider_container(self):
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        page = self.show.show_list(shared)
        for ident in (60, 52):
            node = self.show.find(page, ident)
            self.assertTrue(node.findall('visible'))
            self.assertTrue(all('TVShowTitle' not in (v.text or '') for v in node.findall('visible')))
            for tag in ('itemlayout', 'focusedlayout'):
                guard = node.find(tag).find('control')
                self.assertIn('TVShowTitle', guard.findtext('visible'))
                self.assertTrue(guard.findall('control'))

    def test_a_season_chip_without_a_number_shows_its_label_and_old_episodes_are_held_back(self):
        """PC 2026-12-12: the last La Promesa chip was blank; The Simpsons' rows showed under the next show for 3 to 5 s."""
        v = wordsui.english(self.show.variables())
        self.assertIn('<value>$INFO[ListItem.Label]</value>', v)
        self.assertIn('TVShowTitle', self.show.SAME_SHOW)
        ET.fromstring('<visible>%s</visible>' % (self.show.SAME_SHOW % (60, 60)))

    def test_the_rows_under_the_episodes_use_their_own_ids_and_only_show_on_a_show(self):
        rows = self.show.below()
        self.assertEqual(len(rows), 4)
        xml = ''.join(ET.tostring(r, encoding='unicode') for r in rows)
        for n in range(4):
            self.assertIn('id="%d"' % (5301 + n), xml)
        self.assertIn('Container.Content(seasons)', xml)
        self.assertIn('$VAR[Windows_Show_cast]', xml)

    def test_the_rows_keep_clear_of_the_bar_and_show_whole_cards(self):
        """Board show-rows-01: every row runs from 72 to 1848 (the bar's strip starts at 1886), seven people or posters and five trailers in view."""
        rows = self.show.below()
        for row, (key, _) in zip(rows, self.show.SHOW_ROWS):
            kind = self.show.row_kind(key)
            w, _, step, seen, height = self.show.ROW_LOOK[kind]
            row_list = [c for c in row.findall('control') if c.get('type') == 'list'][0]
            left, width = int(row_list.findtext('left')), int(row_list.findtext('width'))
            left_of_picture, pad = self.show.row_left(kind)
            self.assertEqual((left, left + pad, width), (left_of_picture, 72, step * seen))
            self.assertEqual(left + pad + (seen - 1) * step + w, 1848)
            self.assertGreaterEqual(pad, self.show.RING)
            self.assertLess(left + width, 1886)
        self.assertEqual(page_scroll_below(), tuple(self.show.below_heights()))

    def test_the_circles_fit_the_square_that_is_shown_and_the_arrows_page_the_row(self):
        rows = self.show.below()
        xml = ''.join(ET.tostring(r, encoding='unicode') for r in rows)
        self.assertIn('scalediffuse="false"', xml)
        for n in range(4):
            self.assertIn('<onclick>SetFocus(%d)</onclick><onclick>Action(pageup)</onclick>' % (5301 + n), xml)    # Control.Message moved nothing in Kodi (2026-12-26)
            self.assertIn('<onclick>SetFocus(%d)</onclick><onclick>Action(pagedown)</onclick>' % (5301 + n), xml)
        arrows = [c for r in rows for c in r.iter('control') if c.get('type') == 'button']
        self.assertEqual([c.get('id') for c in arrows], [str(9541 + n) for n in range(8)])
        for c in arrows:
            self.assertTrue(all(c.findtext(t) for t in ('onup', 'ondown', 'onleft', 'onright')))
        self.assertEqual(sorted(self.show.row_pictures()), ['show_person.png', 'show_ring_people.png', 'show_ring_posters.png', 'show_ring_videos.png'])

    def test_the_rows_are_a_layer_over_the_episode_list(self):
        """Inside the same grouplist the 400000-high episode list took every click meant for the rows (seen in Kodi 2026-12-26)."""
        page = self.show.show_list(ET.fromstring(self.show.p.video_nav('<window/>')))
        parts = page.findall('control')
        self.assertEqual([c.get('id') for c in parts[-2:]], [str(self.show.BODY_GROUP), str(self.show.ROWS_GROUP)])   # later is on top for the mouse
        self.assertNotIn('5301', [n.get('id') for n in parts[-2].iter('control')])
        self.assertIn('5301', [n.get('id') for n in parts[-1].iter('control')])

    def test_the_episodes_address_takes_the_ask_again_number_and_the_saved_answer_ignores_it(self):
        shared = ET.fromstring(self.show.p.video_nav('<window/>'))
        listed = [c for c in self.show.show_list(shared).iter('control') if c.get('id') == '60'][0]
        self.assertIn('$INFO[Window(videos).Property(KodiWinReload),&reload=,]', listed.findtext('content'))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        import showcache
        self.assertEqual(showcache._key('?info=episodes&tmdb_id=1&reload=3'), showcache._key('?info=episodes&tmdb_id=1'))

    def test_the_hero_has_only_the_star_and_the_bell_beside_download(self):
        self.assertEqual([r[0] for r in self.show.ROUND], ['star.png', 'bell.png'])
        self.assertIn('RunScript(service.kodi.windows.bootstrap,favourite,', self.show.FAVOURITE)
        self.assertIn('anticipated_bell', self.show.BELL)                       # the page's own bell script
        self.assertTrue(self.show.ROUND[1][2])                                  # the bell shows only when the bell service found something for the show

    def test_the_season_row_is_chips_not_a_dropdown(self):
        shared = ET.fromstring('<root><control type="group"><visible>true</visible><control type="button" id="9005"><onclick>Noop</onclick></control></control></root>')
        group = self.show.season_row(shared)
        ids = {c.get('id'): c for c in group.iter('control') if c.get('id')}
        self.assertIn('61', ids)
        chips = ids['61']
        self.assertEqual(chips.findtext('ondown'), '60')
        self.assertEqual(chips.findtext('onup'), '9002')
        picks = [(o.get('condition'), o.text) for o in chips.findall('onclick')]
        self.assertEqual(picks[-1], (None, 'SetFocus(61)'))   # owner 2026-12-17: picking a season keeps the page at its top
        self.assertEqual(picks[6], ('Integer.IsEqual(Container(61).CurrentItem,7)', 'SetFocus(50,6,absolute)'))      # by place in the row, not on screen
        self.assertFalse([a for _, a in picks if '.Position' in a])
        self.assertIn('9005', ids)                                           # the shared season menu action is kept, not drawn
        self.assertIn('<visible>!Container.Content(seasons)</visible>', ET.tostring(ids['9005'], encoding='unicode'))

    def test_an_episode_row_has_a_rim_that_stays_with_the_menu_open_and_shows_watched_and_progress(self):
        xml = self.show.episode(True)
        ET.fromstring(xml)
        self.assertIn('Window.IsVisible(contextmenu)', xml)
        self.assertIn('Integer.IsGreater(ListItem.PlayCount,0)', xml)
        self.assertIn('ListItem.IsResumable', xml)                           # the shared progress bar of the badges
        self.assertEqual(self.show.ROW_H, 232)
        self.assertEqual(self.show.THUMB, (352, 198))

    def test_the_episode_lists_say_where_the_menu_should_open(self):
        xml = ET.fromstring('<control type="list" id="60"><left>5</left><width>9</width></control>')
        self.show.restyle_list(xml)
        focus = [n.text for n in xml.findall('onfocus')]
        self.assertIn('SetProperty(Portrait.MenuRow,60,home)', focus)
        self.assertIn('SetProperty(Portrait.MenuWide,2,home)', focus)

    def test_the_episode_menu_opens_in_the_right_half(self):
        spec = importlib.util.spec_from_file_location('windows_ctx_show', ROOT / 'migration/windows/ui/contextmenu.py')
        ctx = importlib.util.module_from_spec(spec); spec.loader.exec_module(ctx)
        conditions = [a.get('condition') for a in ctx.beside_the_item()]
        self.assertTrue(any('MenuWide),2' in (c or '') for c in conditions))


class DesktopSettings(unittest.TestCase):
    def test_rows_follow_the_capability_table(self):
        names = lambda t: [row[1][0] for _, items in settings.reimagined_rows(t) for row in items]
        table = {k: {'status': 'supported'} for k in settings.NAMES}
        self.assertIn('Notifications', names(table))
        self.assertNotIn('AI Upscale', names(table))     # 1.2 board 12 (owner 2026-12-23): never on the PC, even with a converter
        self.assertEqual(settings.note(table), '')
        table['notifications_when_closed'] = {'status': 'unsupported'}
        self.assertIn('Notifications', names(table))     # 1.2 board 12: the row opens the bell's page, which the PC has
        table['notifications_when_closed'] = {'status': 'supported'}
        table['preparation_conversion'] = {'status': 'unsupported'}
        self.assertEqual(settings.note(table), 'Not on Windows: AI upscale and the converter.')

    def test_real_table_drops_iphone_only_rows_and_ids_are_unique(self):
        text = settings.xml()
        for gone in ('AI Upscale', 'Notifications', 'AirPlay'):
            self.assertNotIn('>[B]%s[/B]<' % gone, text)
            if gone != 'Notifications':
                self.assertNotIn('>[B]%s[/B]<' % gone, settings.reimagined_xml())      # AI Upscale is off on Windows; AirPlay test is hidden everywhere
        for page_xml in (text, settings.reimagined_xml()):
            ids = [c.get('id') for c in ET.fromstring(page_xml).iter('control') if c.get('id')]
            self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn('Not on Windows', text)
        self.assertNotIn('Tools and help', text)
        self.assertIn('Reimagined settings', text)
        self.assertIn('reimagined_values,open)', text)
        self.assertIn('window type="window" id="%d"' % settings.TOOLS_WINDOW, settings.reimagined_xml())

    def page(self):
        return ET.fromstring(settings.xml().split('\n', 1)[1])

    def nav(self, root, ident, tag):
        node = next(c for c in root.iter('control') if c.get('id') == str(ident))
        return [(n.get('condition'), n.text) for n in node.findall(tag)]

    def test_two_columns_as_the_board(self):
        root = self.page()
        self.assertEqual([r[0] for r in settings.right_rows()],
                         ['Profiles', 'Skin', 'Customisation', 'Interface', 'Player', 'Media', 'System', 'Services', 'Add-ons', 'Live TV', 'Games'])   # 1.2 Set 2 boards 3 and 5
        card = next(c for c in root.find('controls').findall('control') if c.findtext('left') == str(settings.RIGHT_X) and c.get('type') == 'group')
        self.assertEqual((int(card.findtext('top')), int(card.findtext('width'))), (settings.RIGHT_TOP, settings.RIGHT_W))
        self.assertLessEqual(settings.RIGHT_TOP + int(card.findtext('height')), 1080)
        left = next(c for c in root.iter('control') if c.get('id') == str(settings.LEFT_LIST))
        self.assertEqual((left.get('type'), left.findtext('left'), left.findtext('width')), ('grouplist', str(settings.LEFT_X), str(settings.LEFT_W)))
        for v in range(settings.SETUP_MAX + 1):           # the tallest left column (four setup rows) still fits
            ident, top, height = settings.left_items(v)[-1]
            self.assertLessEqual(top + height, settings.PAGE_BOTTOM)
        for ident in [settings.SEARCH_ID, settings.MASTER_ID, settings.TOOLS_ID]:
            self.assertEqual(next(c for c in root.iter('control') if c.get('id') == str(ident)).get('type'), 'button')

    def test_the_left_column_keeps_every_way_in(self):
        text = settings.xml()
        for action in ('settings_search)', 'accounts_page)', 'setpage,profiles)', 'reimagined_values,open)', 'setup_open,1)', 'setup_open,4)'):
            self.assertIn(action, text)
        self.assertEqual(settings.MASTER[:2], ('Accounts', 'Debrid services & more'))      # owner 2026-12-22
        self.assertNotIn('Trakt, Drive', text)
        for gone in ('AI Upscale', 'Notifications'):
            self.assertNotIn(gone, text)

    def test_one_setup_card_per_count_and_none_at_zero(self):
        root = self.page()
        visible = [g.findtext('visible') for g in root.iter('control') if g.get('type') == 'group' and 'KodiIOS.SetupCount' in (g.findtext('visible') or '')]
        self.assertEqual(visible, [settings.shown(v) for v in range(1, settings.SETUP_MAX + 1)])
        self.assertEqual(self.nav(root, settings.MASTER_ID, 'ondown')[-1], (None, str(settings.TOOLS_ID)))
        self.assertIn((settings.shown(2), str(settings.setup_id(2, 1))), self.nav(root, settings.MASTER_ID, 'ondown'))
        self.assertIn((settings.shown(3), str(settings.setup_id(3, 3))), self.nav(root, settings.TOOLS_ID, 'onup'))

    def test_settings_search_keeps_the_settings_page(self):
        """Owner 2026-12-20: the search "shows up a diffrent page ... instead of the box used". The PC's search page is Settings: the field where the Search pill is,
        the matches in the right card, the ids and properties the shared settings_search.py drives."""
        import settings_page
        root = ET.fromstring(settings.search_xml().split('?>', 1)[1])
        get = lambda ident: next(c for c in root.iter('control') if c.get('id') == str(ident))
        field, results = get(settings_page.SEARCH_FIELD), get(settings_page.SEARCH_LIST)
        self.assertEqual((field.get('type'), field.findtext('left'), field.findtext('top')), ('edit', str(settings.LEFT_X), str(settings.TOP)))
        self.assertEqual((results.get('type'), results.findtext('left'), results.findtext('top')), ('list', str(settings.RIGHT_X), str(settings.TOP)))
        self.assertEqual(root.findtext('defaultcontrol'), str(settings_page.SEARCH_FIELD))
        text = settings.search_xml()
        self.assertIn('Window().Property(rows),%d' % settings_page.SEARCH_CARD, text)
        self.assertIn('Window().Property(empty)', text)
        self.assertIn('>Settings<', text)
        self.assertNotIn('Search Settings', text)
        import fullwidth
        self.assertNotIn('IOSSettingsSearch.xml', fullwidth.DIALOG_PAGES)       # not widened again: drawn for the PC already

    def test_approved_finish_setup_layout(self):
        """Owner-approved 2026-12-20 (40 Design/windows-settings-board/settings-finish-setup.png): six full setup rows fit, Tools and help alone under them,
        Profiles first on the right, no review tags."""
        self.assertEqual([r[0] for r in settings.right_rows()][0], 'Profiles')
        self.assertEqual([r[0] for r in settings.MORE], ['Reimagined settings'])
        self.assertLessEqual(settings.RIGHT_TOP + len(settings.right_rows()) * settings.RIGHT_ROW, 1040)
        ident, top, height = settings.left_items(6)[-1]
        self.assertEqual(ident, settings.TOOLS_ID)
        self.assertLessEqual(top + height, settings.PAGE_BOTTOM)
        text = settings.xml()
        self.assertIn('setup_open,6)', text)
        self.assertNotIn('MOVED HERE', text)
        self.assertEqual(text.count('[B]NEW[/B]'), 1)        # the Reimagined settings card only (board reimagined-settings-mockups, 2026-12-22)

    def test_keys_go_across_the_columns_and_back_sits_on_top(self):
        root = self.page()
        ids = [settings.RIGHT_ID + n for n in range(len(settings.right_rows()))]
        for n, ident in enumerate(ids):
            lefts = self.nav(root, ident, 'onleft')
            self.assertIsNone(lefts[-1][0])                       # always somewhere to go
            self.assertEqual(self.nav(root, ident, 'onup')[0][1], str(ids[n - 1] if n else settings.BACK))
        self.assertEqual(self.nav(root, ids[-1], 'ondown'), [(None, str(ids[-1]))])
        for ident, _, _ in settings.left_items(0):
            self.assertIn(self.nav(root, ident, 'onright')[-1][1], [str(i) for i in ids])
        self.assertEqual(self.nav(root, settings.SEARCH_ID, 'onup'), [(None, str(settings.BACK))])
        self.assertEqual(self.nav(root, settings.TOOLS_ID, 'ondown'), [(None, str(settings.TOOLS_ID))])   # the bottom holds: no wheel trap into nothing
        self.assertEqual(self.nav(root, settings.MASTER_ID, 'onright')[-1][1], str(ids[1]))           # beside Interface

    def test_every_button_sits_inside_a_group_so_the_grouplist_keeps_its_navigation(self):
        root = self.page()
        left = next(c for c in root.iter('control') if c.get('id') == str(settings.LEFT_LIST))
        self.assertTrue(all(c.get('type') == 'group' for c in left.findall('control')))

    def test_install_keeps_the_original_window(self):
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / '1080i/Settings.xml').write_text('<window>fuse</window>')
            settings.install(skin)
            settings.install(skin)
            self.assertEqual((skin / 'windows-original-Settings.xml').read_text(), '<window>fuse</window>')


class PageHeadings(unittest.TestCase):
    PAGE = ('<window><controls><control type="image"><top>0</top></control><control type="group"><left>420</left><top>0</top><width>1080</width><height>1080</height>'
            '<control type="image"><top>0</top></control>'
            '<control type="group"><top>36</top><control type="button" id="9001"/></control>'
            '<control type="button" id="9003"><top>36</top></control>'
            '<control type="label"><left>54</left><top>160</top><width>972</width><height>110</height><font>p_large</font></control>'
            '<control type="label"><left>54</left><top>268</top><width>972</width><height>56</height><font>p_sub</font></control>'
            '<control type="grouplist" id="9300"><top>370</top></control></control></controls></window>')

    def test_title_beside_the_arrow_and_body_lifted_with_ids_kept(self):
        root = ET.fromstring(headers.place(self.PAGE))
        column = root.find('controls').findall('control')[-1]
        title = [c for c in column.iter('control') if c.get('type') == 'label'][0]
        self.assertEqual((title.findtext('font'), title.findtext('top'), title.findtext('left')), ('wd_page', '36', '144'))
        wrapper = column.findall('control')[-1]
        self.assertEqual(wrapper.findtext('top'), '-150')
        self.assertEqual([c.get('id') for c in wrapper.findall('control')], ['9300'])
        self.assertEqual(sorted(c.get('id') for c in root.iter('control') if c.get('id')), ['9001', '9003', '9300'])

    def test_a_page_without_the_shared_heading_is_left_alone(self):
        page = '<window><controls><control type="group"><control type="label"/></control></controls></window>'
        self.assertEqual(headers.place(page), page)


class DesktopSports(unittest.TestCase):
    def test_keeps_every_shared_control_id_and_adds_none(self):
        shared = {c.get('id') for c in ET.fromstring(sports.sp.page(sports.p)).iter('control') if c.get('id')}
        wide = {c.get('id') for c in ET.fromstring(sports.xml()).iter('control') if c.get('id')}
        self.assertEqual(wide - shared, {str(9301 + n) for n in range(7)})      # the menu (the rings come from the built Home page)
        self.assertEqual(shared - wide, {'9001'})      # a tab now: no Back arrow and no refresh button (board pages-03)

    def test_it_is_a_tab_with_the_menu_on_it_and_nothing_left_where_back_was(self):
        root = ET.fromstring(sports.xml())
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        self.assertNotIn('9001', [(n.text or '').strip() for n in root.iter() if n.tag in ('onup', 'ondown', 'onleft', 'onright', 'defaultcontrol')])
        self.assertEqual([by[str(9301 + n)].findtext('ondown') for n in range(7)], [str(sports.edit_button.ID)] * 7)
        self.assertEqual(by['9307'].findtext('onclick'), 'noop')                     # the page you are on
        self.assertEqual(by[str(sports.edit_button.ID)].findtext('onup'), '9307')
        for ident in ('9301', '9303', '9305'):
            clicks = [c.text for c in by[ident].findall('onclick')]
            self.assertEqual(clicks[0] if ident != '9301' else clicks[clicks.index('Dialog.Close(all,true)')], 'Dialog.Close(all,true)', (ident, clicks))
        heights = sum((sports.LIVE_H + sports.GAP, sports.TILE_H + 16, sports.HEAD_H, sports.CARD_H + sports.GAP, sports.CHAN_H))
        self.assertEqual(sports.TOP + heights, 984)                                  # nothing scrolls

    def test_up_down_and_left_right_reach_every_stop(self):
        root = ET.fromstring(sports.xml())
        node = lambda ident: next(c for c in root.iter('control') if c.get('id') == str(ident))
        self.assertEqual(node(sports.sp.LIVE).findall('ondown')[0].text, str(sports.sp.UPCOMING))
        self.assertEqual(node(sports.sp.UPCOMING).find('onright').text, str(sports.sp.LEAGUES))
        self.assertEqual(node(sports.sp.LIVE).findall('onup')[-1].text, str(sports.edit_button.ID))
        first, second = sports.sp.NEXT, sports.sp.NEXT + 4
        self.assertIn(str(second), [e.text for e in node(first).findall('onright')])
        self.assertIn(str(first), [e.text for e in node(second).findall('onleft')])

    def test_cards_have_their_own_corners_not_the_phone_stack_rule(self):
        self.assertNotIn('.pos)', sports.xml())


class GridEmptyState(unittest.TestCase):
    PAGE = ('<window><controls><control type="group"><control type="panel" id="53"><left>0</left><top>0</top><width>1080</width>'
            '<itemlayout width="1" height="1"><control type="image"><left>0</left><top>0</top><width>10</width><height>10</height></control></itemlayout>'
            '<focusedlayout width="1" height="1"><control type="image"><left>0</left><top>0</top><width>10</width><height>10</height></control></focusedlayout></control>'
            '</control></controls></window>')

    def test_a_page_placed_twice_says_it_once(self):
        self.assertEqual(grid.place(grid.place(self.PAGE)).count('Nothing here yet'), 1)

    def test_parent_row_is_hidden_and_an_empty_list_says_so(self):
        root = ET.fromstring(grid.place(self.PAGE))
        layout = root.find('.//panel') if False else [n for n in root.iter('control') if n.get('id') == '53'][0].find('itemlayout')
        wrapper = layout.findall('control')[0]
        self.assertEqual(wrapper.get('type'), 'group')
        self.assertIn('ListItem.Label,..', wrapper.findtext('visible'))
        texts = [n.findtext('label') for n in root.iter('control') if n.get('type') == 'label']
        self.assertIn('Nothing here yet', texts)
        self.assertIn('!Window.IsVisible(busydialog)', next(g.findtext('visible') for g in root.iter('control') if any(c.findtext('label') == 'Nothing here yet' for c in g.findall('control'))))      # never words under the circle
        empty = [n for n in root.iter('control') if n.get('type') == 'group' and 'NumItems' in (n.findtext('visible') or '')][0]
        self.assertIn('IsUpdating', empty.findtext('visible'))


class AutoHideTabBar(unittest.TestCase):
    PAGE = ('<window><controls><control type="image"><texture>fade_up.png</texture></control>'
            '<control type="group" id="9200"><description>tab bar</description><visible>!Window.IsActive(x)</visible>'
            '<control type="button" id="9201"/><control type="button" id="9202"/></control></controls></window>')

    def test_bar_and_its_fade_are_never_drawn_and_there_is_no_reveal_strip(self):
        """Owner 2026-12-20: "remove this pill at the bottom of the library page and anywhere else, we dont ever need this"."""
        out = tabbar.place(self.PAGE)
        root = ET.fromstring(out)
        bar = [n for n in root.iter('control') if n.get('id') == '9200'][0]
        self.assertEqual([v.text for v in bar.findall('visible')], ['false'])
        fade = root.find('controls').find('control')
        self.assertEqual([v.text for v in fade.findall('visible')], ['false'])
        self.assertFalse([n for n in root.iter('control') if n.get('id') == '9899'])
        self.assertEqual(tabbar.place(out), out)                     # a second run changes nothing

    def test_bar_without_visible_and_page_without_bar(self):
        out = tabbar.place(self.PAGE.replace('<visible>!Window.IsActive(x)</visible>', ''))
        bar = [n for n in ET.fromstring(out).iter('control') if n.get('id') == '9200'][0]
        self.assertEqual(bar.findtext('visible'), 'false')
        plain = '<window><controls><control type="label"/></controls></window>'
        self.assertEqual(tabbar.place(plain), plain)


class HomeTopBar(unittest.TestCase):
    HOME = ('<window><controls><control type="button" id="106"><onright>101</onright></control>'
            '<control type="group"><control type="button" id="120"/></control><control type="group"><control type="button" id="121"/></control></controls></window>')
    SHARED = ('<window><controls><control type="group">' + ''.join(
        '<control type="group"><left>%s</left><top>46</top><width>108</width><height>108</height><control type="button" id="%s"><onleft>x</onleft><ondown>4000</ondown></control></control>' % (l, i)
        for l, i in (('654', '9208'), ('786', '9207'), ('918', '9206'))) + '</control></controls></window>')

    def test_shared_buttons_replace_the_plain_circles(self):
        root = ET.fromstring(header.place(self.HOME, self.SHARED))
        ids = [n.get('id') for n in root.iter('control') if n.get('id')]
        self.assertNotIn('120', ids)
        self.assertNotIn('121', ids)
        for ident in ('9207', '9206'):
            self.assertIn(ident, ids)
        self.assertNotIn('9208', ids)                      # Sir 2026-12-26: "i also want the refresh button removed at the top"
        gear = [n for n in root.iter('control') if n.get('id') == '9206'][0]
        self.assertEqual(gear.findtext('onleft'), '9207')
        self.assertEqual([d.text for d in gear.findall('ondown') if d.get('condition') is None], ['4001'])
        self.assertEqual([d.text for d in gear.findall('ondown') if d.get('condition')], ['14001', '24001'])
        last = [n for n in root.iter('control') if n.get('id') == '106'][0]
        self.assertEqual(last.findtext('onright'), '9207')   # Search straight to the bell

    def test_exit_ring_follows_settings(self):
        import portrait as pt
        shared = '<window><controls>' + pt.header_buttons(46, 'home') + '</controls></window>'
        root = ET.fromstring(header.place(self.HOME, shared))
        nodes = {n.get('id'): n for n in root.iter('control') if n.get('id')}
        self.assertEqual(nodes['9206'].findtext('onright'), '9209')
        self.assertEqual(nodes['9209'].findtext('onleft'), '9206')
        self.assertEqual([d.text for d in nodes['9209'].findall('ondown') if d.get('condition') is None], ['4001'])
        self.assertIsNone(nodes['9209'].find('onright'))
        self.assertIn('exit', nodes['9209'].findtext('onclick'))
        text = header.place(self.HOME, shared)
        self.assertIn('power.png', text)
        self.assertEqual(text.count('id="9209"'), 1)

    def test_old_glyphs_and_size(self):
        home = self.HOME.replace('</controls>', '<control type="group"><left>1740</left><top>26</top><control type="image"><texture>special://skin/extras/icons/user.png</texture></control></control></controls>')
        out = header.place(home, self.SHARED)
        self.assertNotIn('user.png', out)
        group = [n for n in ET.fromstring(out).iter('control') if n.get('id') == '9206'][0]
        self.assertTrue(group is not None)

    def test_live_tab_follows_the_playlist_switch(self):
        root = ET.fromstring(ui.home_xml())
        live = [n for n in root.iter('control') if n.get('id') == '103'][0]
        self.assertIn('Portrait.HasLive', live.findtext('visible'))
        home = [n for n in root.iter('control') if n.get('id') == '101'][0]
        self.assertIsNone(home.find('visible'))



def _col(inner, dialog=False):
    return ('<window%s><controls><control type="image"><left>0</left><top>0</top><width>1920</width><height>1080</height></control>'
            '<control type="group"><left>420</left><top>0</top><width>1080</width><height>1080</height>%s</control></controls></window>'
            % (' type="dialog"' if dialog else '', inner))


def _box(kind, left, width, extra=''):
    return '<control type="%s"><left>%s</left><top>0</top><width>%s</width><height>80</height>%s</control>' % (kind, left, width, extra)


class FullWidthPages(unittest.TestCase):
    def geometry(self, xml, index):
        node = list(ET.fromstring(xml.split('?>', 1)[1]).iter('control'))[2 + index]
        return float(node.findtext('left')), float(node.findtext('width'))

    def test_card_fills_the_window_and_tiles_spread(self):
        xml = fullwidth.place(_col(_box('image', 54, 972) + ''.join(_box('label', l, 243, '<align>left</align>') for l in (97, 318, 540, 761))))
        self.assertIn('desktop: full width', xml)
        card = self.geometry(xml, 0)
        self.assertEqual(card[1], 972 + fullwidth.DELTA)
        lefts = [self.geometry(xml, i)[0] for i in range(1, 5)]
        self.assertEqual(lefts[0], 97)
        self.assertTrue(lefts[3] > 1300)

    def test_switches_split_in_halves_and_thirds(self):
        halves = fullwidth.place(_col(_box('button', 59, 481) + _box('button', 540, 481)))
        a, b = self.geometry(halves, 0), self.geometry(halves, 1)
        self.assertEqual(a[0], 59)
        self.assertAlmostEqual(a[1], b[1])
        self.assertGreater(b[0], a[0] + a[1] - 1)
        thirds = fullwidth.place(_col(_box('button', 59, 320) + _box('button', 379, 320) + _box('button', 699, 320)))
        t = [self.geometry(thirds, i) for i in range(3)]
        self.assertTrue(t[0][0] + t[0][1] <= t[1][0] + 1 and t[1][0] + t[1][1] <= t[2][0] + 1)
        self.assertTrue(t[2][0] + t[2][1] > 1700)

    def test_four_part_switch_keeps_its_parts_side_by_side(self):
        xml = fullwidth.place(_col(''.join(_box('button', 54 + 243 * k, 243) for k in range(4))))
        parts = [self.geometry(xml, i) for i in range(4)]
        for before, after in zip(parts, parts[1:]):
            self.assertAlmostEqual(before[0] + before[1], after[0], delta=1)
        self.assertAlmostEqual(parts[3][0] + parts[3][1], 54 + 972 + fullwidth.DELTA, delta=2)

    def test_sheets_stay_cards_but_whole_page_dialogs_widen(self):
        sheet = _col(_box('image', 54, 972), dialog=True)
        self.assertEqual(fullwidth.place(sheet), sheet)
        self.assertNotEqual(fullwidth.place(sheet, page=True), sheet)
        self.assertIn('IOSQueueList.xml', fullwidth.DIALOG_PAGES)

    def test_numbered_rows_become_direct_children_of_the_scrolling_list(self):
        rows = ''.join('<control type="group"><visible>!String.IsEmpty(Window().Property(sec.%d.name))</visible><width>1740</width><height>200</height>'
                       '<control type="button" id="%d"><width>1740</width><height>200</height></control></control>' % (n, 9600 + n) for n in (1, 2, 3))
        inner = ('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>1080</width><control type="group"><width>1080</width><height>900</height>'
                 '<control type="grouplist" id="9310"><left>54</left><top>0</top><width>972</width><height>600</height>%s</control>'
                 '<control type="group"><control type="label"><left>97</left><top>0</top><width>886</width><height>50</height></control></control></control></control>' % rows)
        out = ET.fromstring(fullwidth.place(_col(inner)).split('?>', 1)[1])
        top = [c for c in out.iter('control') if c.get('id') == '9300'][0]
        kids = [c for c in top if c.tag == 'control']
        self.assertEqual([c.get('type') for c in kids], ['group'] * 4)
        self.assertEqual(sorted(c.get('id') for c in top.iter('control') if c.get('type') == 'button'), ['9601', '9602', '9603'])

    def test_second_pass_changes_nothing(self):
        once = fullwidth.place(_col(_box('image', 54, 972)))
        self.assertEqual(fullwidth.place(once), once)


class MouseWheelKeymap(unittest.TestCase):
    def test_the_wheel_is_up_and_down_except_where_video_and_pictures_need_it(self):
        """A row swallowed the wheel, so no page scrolled (PC test 2026-12-11, reproduced on the desktop rig). Mapped to Up / Down it moves like the arrow keys."""
        root = ET.parse(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml').getroot()
        mouse = root.find('global/mouse')
        self.assertEqual((mouse.findtext('wheelup'), mouse.findtext('wheeldown')), ('Up', 'Down'))
        self.assertEqual(mouse.findtext('rightclick'), 'ContextMenu')
        for window in ('FullscreenVideo', 'FullscreenLiveTV', 'SlideShow'):
            self.assertIsNotNone(root.find(window + '/mouse/wheelup'), window)

    def test_the_wheel_moves_the_selection_one_row_at_a_time_on_home_and_search(self):
        """Owner 2026-12-11 (reversing the earlier "wheel only scrolls"): the wheel steps the selection row by row like a TV remote, so Enter, a click and the arrows all work from there."""
        root = ET.parse(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml').getroot()
        self.assertEqual((root.findtext('Home/mouse/wheelup'), root.findtext('Home/mouse/wheeldown')), ('Up', 'Down'))
        self.assertEqual((root.findtext('window1105/mouse/wheelup'), root.findtext('window1105/mouse/wheeldown')), ('Up', 'Down'))
        page = ui.home_xml(True)
        root = ET.fromstring(page)
        controls = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        for offset, ident in enumerate((9000, 9010, 9020)):
            bar = str(9900 + offset)
            self.assertEqual(controls[str(ident)].findtext('pagecontrol'), bar)
            self.assertEqual(controls[bar].get('type'), 'scrollbar')
            self.assertEqual(controls[bar].findtext('visible'), controls[str(ident)].findtext('visible').split(' | [!String.IsEmpty(Window(Home).Property(Portrait.Warm))')[0])   # the bar shows with its column, not while the column only warms up

    def test_enter_in_the_search_box_moves_to_the_results(self):
        """Enter opened Kodi's "Enter value" popup (PC test 2026-12-11)."""
        root = ET.parse(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml').getroot()
        kb = root.find('window1105/keyboard')
        self.assertEqual((kb.findtext('return'), kb.findtext('enter')), ('Down', 'Down'))

    def test_escape_on_a_title_page_goes_back_and_not_home(self):
        """WIN-156: Escape on a title opened from Search was PreviousMenu, which leaves for Home, and the results were gone. Search itself goes Home on Escape, so a title page must not."""
        root = ET.parse(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml').getroot()
        self.assertEqual([e.text for page in root.findall('Videos') for e in page.findall('keyboard/escape')], ['Back'])

    def test_home_hubs_have_a_slim_scrollbar_linked_to_the_column(self):
        xml = ui.scrollbar(9900, 130, 940)
        self.assertIn('type="scrollbar" id="9900"', xml)
        self.assertIn('<showonepage>false</showonepage>', xml)
        self.assertIn('<pagecontrol>9900</pagecontrol>', ui.home_xml(True))


class LibraryAndSearchHubs(unittest.TestCase):
    def test_overlay_conditions_drop_taken_windows_only(self):
        text = '<visible>[Window.IsVisible(Home) | Window.IsVisible(1103) | Window.IsVisible(1104) | Window.IsVisible(1106) | Window.IsVisible(1105)]</visible>'
        out = hubs.free_overlay(text)
        for taken in ('1103', '1104', '1105'):
            self.assertNotIn(taken, out)
        self.assertIn('Window.IsVisible(Home)', out)
        self.assertIn('Window.IsVisible(1106)', out)
        ET.fromstring(out)

    PAGE = ('<window type="window" id="1103"><defaultcontrol>5000</defaultcontrol><controls><control type="group">'
            '<control type="image"><left>0</left><top>0</top><width>1080</width><height>2090</height><texture>special://skin/extras/portrait/white.png</texture></control>'
            '<control type="group"><left>786</left><top>46</top><control type="button" id="9207"><left>-5</left><top>-5</top><width>118</width><height>118</height></control></control>'
            '<control type="group"><left>918</left><top>46</top><width>108</width><height>108</height><control type="group"><left>0</left><top>0</top><width>108</width><height>108</height>'
            '<control type="button" id="9206"><left>-5</left><top>-5</top><width>118</width><height>118</height><onleft>9207</onleft></control></control></control>'
            '<control type="list" id="5000"><left>0</left><top>200</top><width>1080</width><height>750</height><content><item><label>Movies</label></item></content></control>'
            '<control type="panel" id="5100"><left>54</left><top>350</top><width>1026</width><itemlayout width="332" height="486"><control type="image"><left>0</left><top>0</top><width>308</width><height>462</height><texture>x</texture></control></itemlayout></control>'
            '<control type="label"><left>110</left><width>822</width><textcolor>99EBEBF5</textcolor><label>Shows, Movies, and More</label></control>'
            '<control type="button" id="5101"><left>54</left><top>124</top><width>972</width><height>124</height><onclick>old</onclick></control>'
            '<control type="group"><visible>String.IsEqual(Window(Home).Property(Portrait.SearchBar),1)</visible><control type="button" id="5210"><label>All</label><texturefocus border="48">pill_96.png</texturefocus><texturenofocus border="48">pill_96.png</texturenofocus><onclick>ClearProperty(Portrait.Search.Type,home)</onclick></control><control type="image"><texture border="48">pill_96.png</texture><visible>String.IsEmpty(x)</visible></control><control type="button" id="5211"><label>Movies</label><texturefocus border="48">pill_96.png</texturefocus><texturenofocus border="48">pill_96.png</texturenofocus><onclick>x</onclick></control><control type="image"><texture border="48">pill_96.png</texture><visible>String.IsEqual(x,movie)</visible></control><control type="button" id="5212"><label>TV Shows</label><texturefocus border="48">pill_96.png</texturefocus><texturenofocus border="48">pill_96.png</texturenofocus><onclick>y</onclick></control><control type="image"><texture border="48">pill_96.png</texture><visible>String.IsEqual(x,tv)</visible></control></control>'
            '<control type="list" id="5200"><left>54</left><top>401</top><width>972</width></control>'
            '<control type="image"><left>0</left><bottom>0</bottom><width>1080</width><height>330</height><texture>fade_up.png</texture></control>'
            '<control type="group" id="9200"><description>tab bar</description><control type="button" id="9430"/></control>'
            '</control></controls></window>')

    HOME = ('<window><controls>' + ''.join(
        '<control type="group"><left>%s</left><top>46</top><width>108</width><height>108</height><control type="button" id="%s"><left>-5</left><top>-5</top><width>118</width><height>118</height></control>%s</control>'
        % (l, i, ('<control type="group"><left>78</left><top>-4</top><visible>[!String.IsEmpty(System.AddonUpdateCount) + !String.IsEqual(System.AddonUpdateCount,0)] | '
                  '!String.IsEmpty(Window(Home).Property(KodiIOS.SetupDot))</visible><control type="image"><texture>special://skin/extras/portrait/dot.png</texture></control></control>' if i == '9206' else ''))
        for l, i in (('654', '9208'), ('786', '9207'), ('918', '9206'))) + '</controls></window>')

    def test_library_and_search_get_the_home_rings_and_focus_later(self):
        """PC 2026-12-12: refresh, bell and power were missing on Library and Search; nothing had focus there (defaultcontrol is not applied), so the first typed letter was lost."""
        for build, down in ((hubs.library_xml, '5000'), (hubs.search_xml, '5101')):
            root = ET.fromstring(build(self.PAGE, self.HOME))
            nodes = {n.get('id'): n for n in root.iter('control') if n.get('id')}
            self.assertNotIn('9208', nodes)
            for ident in ('9207', '9206', '9209'):
                self.assertIn(ident, nodes)
                self.assertEqual(nodes[ident].findtext('ondown'), down)
            self.assertEqual(len([n for n in root.iter('control') if n.get('id') == '9207']), 1)
            self.assertEqual(nodes['9207'].findtext('onleft'), str(hubs._load('home').NAV_BASE + 5))      # Left from the first ring is the last tab (Search)
            self.assertEqual(nodes['9209'].findtext('onright'), None)
            dots = [v.text for v in root.iter('visible') if 'SetupDot' in (v.text or '')]
            self.assertEqual(len(dots), 1)
            self.assertNotIn('AddonUpdateCount', dots[0])                                              # the add-on update dot is gone, the setup dot stays
            loads = [n.text for n in root.findall('onload')]
            self.assertTrue(any(t.startswith('AlarmClock(Kodi') and 'SetFocus(%s)' % down in t and '00:01' in t for t in loads), loads)

    def test_up_from_the_search_box_goes_to_the_search_tab(self):
        """PC, 2026-12-31: it landed on Home, the first tab."""
        import dpad
        page = hubs.search_xml(self.PAGE, self.HOME)
        root = ET.fromstring((dpad.fix(page, 'Custom_1105_Search.xml') or page).split('?>', 1)[-1])      # as shipped: dpad.py fills in what a page leaves out
        by_id = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        for ident in (hubs.SEARCH_BOX, hubs.SEARCH_COVER):
            self.assertEqual([(n.get('condition'), n.text) for n in by_id[str(ident)].findall('onup')], [(None, '9306')])
        self.assertEqual([n.text for n in by_id['9306'].findall('onclick')], ['noop'])      # the tab of the page you are on

    def test_down_leaves_the_search_box_for_the_chips_once_a_search_is_typed(self):
        """Owner 2026-12-20 (build 178): Down in the Search box did nothing after typing, because it only pointed at the genre grid that hides then."""
        root = ET.fromstring(hubs.search_xml(self.PAGE, self.HOME))
        box = next(n for n in root.iter('control') if n.get('id') == '5101')
        downs = [(d.get('condition') or '', d.text) for d in box.findall('ondown')]
        self.assertEqual(downs[0][1], '5210')
        self.assertIn('Portrait.Search.Query', downs[0][0])

    def test_the_generated_include_fuse_loads_is_shipped_empty_and_never_overwritten(self):
        """PC log 2026-12-12: "Error loading include file script-skinvariables-generator-includes-.xml" on every skin load."""
        spec = importlib.util.spec_from_file_location('apply_ui', str(Path(__file__).resolve().parent / 'windows_apply_ui.py'))
        apply_ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(apply_ui)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            apply_ui.ship_generated_include(folder)
            target = Path(folder) / '1080i' / 'script-skinvariables-generator-includes-.xml'
            self.assertEqual(ET.parse(target).getroot().tag, 'includes')
            target.write_text('<includes><include name="x"/></includes>')
            apply_ui.ship_generated_include(folder)
            self.assertIn('name="x"', target.read_text())

    def test_a_visible_condition_never_holds_a_variable(self):
        """Kodi does not expand $VAR inside a <visible> condition: two parse errors per movie page (PC 2026-12-12)."""
        for text in (title.chips(), title.info_xml()):
            for match in re.findall(r'<visible>([^<]*)</visible>', text):
                self.assertNotIn('$VAR', match)
        self.assertIn('String.IsEqual(ListItem.VideoResolution,1080)', title.HAS_RESOLUTION)

    def test_first_launch_rows_are_drawn_from_the_shipped_copies_until_the_real_row_has_items(self):
        """First launch: Kodi starts one Python plugin per cached row, one after another (rows 9-14 s in). The first two poster rows are plain pictures from the shipped copy."""
        home = importlib.util.module_from_spec(importlib.util.spec_from_file_location('wh', str(Path(__file__).resolve().parents[1] / 'migration/windows/ui/home.py')))
        home.__spec__.loader.exec_module(home)
        wordsui.read_in_english(home, 'home_xml')
        path = 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie'
        variables = '<variable name="V1"><value condition="a"></value><value>%s</value></variable>' % path.replace('&', '&amp;')
        self.assertEqual(home.live_path('$VAR[V1]', variables), path)
        seeds = {path: [{'label': '[I]One[/I]', 'art': {'poster': 'image://p1/'}}, {'label': 'NoArt', 'art': {}}]}
        hubs = {'home': {'rows': [('Continue', 'videos', 'plugin://c', 'card'), ('Popular', 'videos', '$VAR[V1]', 'poster')]}}
        previews = home.row_previews(hubs, variables, seeds)
        self.assertEqual(previews, {('home', 1): [('One', 'image://p1/')]})
        strip = home.preview_strip(5002, previews[('home', 1)])
        self.assertIn('Container(5002).NumItems,0', strip)                       # drawn only while the real row is empty
        self.assertNotIn('<control type="list"', strip)                          # pictures only: no focus, no click
        ET.fromstring('<g>%s</g>' % strip)
        # Owner 2026-12-18 "needs to be instant": the service's copy of what the row will show comes first, the shipped poster is the picture's fallback
        self.assertIn('$INFO[Window(Home).Property(Portrait.Preview.5002.0.poster)]', strip)
        self.assertIn('fallback="image://p1/"', strip)
        self.assertEqual(strip.count('<control type="image"'), home.PREVIEW_POSTERS)
        cached = {'movies': {'rows': [('Popular', 'videos', '$VAR[Portrait_Cache_Row_movies_3]', 'poster')]}}
        self.assertEqual(home.row_previews(cached, '', {}), {('movies', 0): []})   # a saved-copy row gets a strip with no shipped copy

    def test_an_empty_row_above_the_first_preview_takes_no_room_while_the_preview_shows(self):
        """PC 2026-12-18: Movies tapped 2 s after a cold start showed the hero's preview and black below it for 4 s: Continue Watching and the library row, still loading,
        held their height and pushed the Popular Movies preview off the screen."""
        home = importlib.util.module_from_spec(importlib.util.spec_from_file_location('wh3', str(Path(__file__).resolve().parents[1] / 'migration/windows/ui/home.py')))
        home.__spec__.loader.exec_module(home)
        hubs = {k: {'hero': ('videos', '$VAR[Portrait_Cache_Hero_%s]' % k),
                    'rows': [('Continue', 'videos', 'plugin://c', 'card'), ('Library', 'videos', 'videodb://movies/titles/', 'poster'),
                             ('Popular', 'videos', '$VAR[Portrait_Cache_Row_%s_3]' % k, 'poster'), ('Later', 'videos', '$VAR[Portrait_Cache_Row_%s_4]' % k, 'poster')]}
                for k in ('home', 'movies', 'tv')}
        root = ET.fromstring(home.home_xml(False, hubs, home.row_previews(hubs, '', {})))
        def group(ident):
            return [g for g in root.iter('control') if g.get('type') == 'group' and any(c.get('id') == str(ident) for c in g)][0].findtext('visible')
        for above in (15001, 15002, 25001, 25002, 5001, 5002):
            strip = above - above % 1000 + 3
            self.assertTrue(group(above).endswith('+ ![Integer.IsEqual(Container(%d).NumItems,0) + '
                                                  '!String.IsEmpty(Window(Home).Property(Portrait.Preview.%d.0.poster)) + '
                                                  '[String.IsEmpty(Window(Home).Property(Portrait.Collect)) | !Container(%d).IsUpdating]]' % (above, strip, above)), above)   # a row with items always shows
        for ident in (15003, 15004):
            self.assertNotIn('+ ![Integer.IsEqual', group(ident))

    def test_heroes_and_first_rows_draw_the_services_copy_while_their_list_is_empty(self):
        """Owner 2026-12-18: 'still took about 3 seconds, it needs to be instant just like home'. Movies' and TV's heroes came 4-5 s after Home on a cold start."""
        home = importlib.util.module_from_spec(importlib.util.spec_from_file_location('wh2', str(Path(__file__).resolve().parents[1] / 'migration/windows/ui/home.py')))
        home.__spec__.loader.exec_module(home)
        wordsui.read_in_english(home, 'home_xml')
        variables = ''.join('<variable name="Portrait_Cache_Row_%s_%d"><value>plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=r%s%d</value></variable>' % (k, n, k, n)
                            for k in ('home', 'movies', 'tv') for n in range(1, 4))
        hubs = {k: {'hero': ('videos', '$VAR[Portrait_Cache_Hero_%s]' % k),
                    'rows': [('Row %d' % n, 'videos', '$VAR[Portrait_Cache_Row_%s_%d]' % (k, n), 'poster') for n in range(1, 4)]} for k in ('home', 'movies', 'tv')}
        x = home.home_xml(False, hubs, home.row_previews(hubs, variables, {}))
        root = ET.fromstring(x)
        for base in (4000, 14000, 24000):
            self.assertIn('$INFO[Window(Home).Property(Portrait.Preview.%d.fanart)]' % base, x)
            for part in ('label', 'sub', 'plot'):
                self.assertIn('$INFO[Window(Home).Property(Portrait.Preview.%d.%s)]' % (base, part), x)
            empty = [n for n in root.iter('control') if n.findtext('label') == 'Find something to watch' and 'Container(%d)' % base in (n.findtext('visible') or '')][0]
            self.assertIn('String.IsEmpty(Window(Home).Property(Portrait.Preview.%d.label))' % base, empty.findtext('visible'))   # never over a preview
        for ident in (5001, 5002, 15001, 15002, 25001, 25002):   # the first two poster rows of each hub
            group = [g for g in root.iter('control') if g.get('type') == 'group' and any(c.get('id') == str(ident) for c in g)][0]
            self.assertIn('[Integer.IsEqual(Container(%d).NumItems,0) + !String.IsEmpty(Window(Home).Property(Portrait.Preview.%d.0.poster))]' % (ident, ident), group.findtext('visible'))
        self.assertNotIn('Portrait.Preview.15003.', x)   # PREVIEW_ROWS: only what shows without scrolling

    def test_pages_drop_the_bell_and_keep_ids(self):
        for build, ids in ((hubs.library_xml, ('5000', '9206', '9200')), (hubs.search_xml, ('5100', '5101', '5200', '9206', '9200'))):
            root = ET.fromstring(build(self.PAGE))
            found = {n.get('id') for n in root.iter('control')}
            self.assertNotIn('9207', found)
            for ident in ids:
                self.assertIn(ident, found)
            gear = [n for n in root.iter('control') if n.get('id') == '9206'][0]
            self.assertEqual(gear.findall('onleft'), [])
        search = ET.fromstring(hubs.search_xml(self.PAGE))
        box = [n for n in search.iter('control') if n.get('id') == '5101'][0]
        self.assertEqual((box.findtext('left'), box.findtext('width')), ('72', str(hubs.FIELD_W)))   # a pill at the margin, not the page width (approved mockup)
        tiles = [n for n in search.iter('control') if n.get('id') == '5100'][0]
        self.assertEqual(tiles.find('itemlayout').get('width'), str(hubs.TILE_W + hubs.TILE_GAP))   # landscape cards, five across 1776
        self.assertEqual(int(tiles.findtext('width')) // (hubs.TILE_W + hubs.TILE_GAP), 5)        # five whole cells across
        self.assertGreater(hubs.TILE_W, hubs.TILE_H)
        grid = [n for n in search.iter('control') if n.get('id') == str(hubs.GRID)]             # Movies / TV Shows results: a poster grid beside the All list
        self.assertEqual(len(grid), 1)
        self.assertEqual(grid[0].get('type'), 'panel')
        self.assertGreaterEqual(1776 // int(grid[0].find('itemlayout').get('width')), 9)
        chip = [n for n in search.iter('control') if n.get('id') == '5211'][0]
        self.assertEqual([(n.get('condition') is not None, n.text) for n in chip.findall('ondown')], [(True, '5200'), (True, '5202'), (False, str(hubs.GRID))])

    def test_library_is_two_sections_your_library_on_top_and_watch_live_under_it(self):
        """Approved mockup (owner 2026-12-11): sectioned cards so people know what they press; same shared items, ids and actions."""
        page = self.PAGE.replace('<content><item><label>Movies</label></item></content>', '<content><item><label>Movies</label><onclick>x</onclick></item><item><label>Live</label>'
                                 '<onclick>RunScript(service.kodi.ios.bootstrap,live)</onclick><visible>Skin.HasSetting(Portrait.HasLive)</visible></item><item><label>Sports</label></item></content>')
        root = ET.fromstring(hubs.library_xml(page))
        lists = {n.get('id'): n for n in root.iter('control') if n.get('type') == 'list'}
        self.assertEqual(set(lists), {'5000', '5001'})
        top = lambda ident: int(lists[ident].findtext('top'))
        self.assertLess(top('5000'), top('5001'))                                            # Your library above Watch live
        self.assertEqual([i.findtext('label') for i in lists['5000'].iter('item')], ['Movies'])
        self.assertEqual([i.findtext('label') for i in lists['5001'].iter('item')], ['Live', 'Sports'])
        self.assertEqual(lists['5000'].findtext('ondown'), '5001')
        self.assertEqual(lists['5001'].findtext('onup'), '5000')
        text = ET.tostring(root, encoding='unicode')
        self.assertIn('YOUR LIBRARY', text)
        self.assertIn('WATCH LIVE', text)
        order = [n.get('id') for n in root.iter('control') if n.get('type') == 'list']
        self.assertLess(order.index('5001'), order.index('5000'))                            # Watch live is drawn first: with 5000 first the mouse never moved the Your library highlight (owner 2026-12-17)

    def test_library_and_search_have_the_tab_pill_to_go_back_to_home_movies_tv(self):
        """Owner 2026-12-11: the pill of tabs belongs on these pages too. Each tab opens its page; the current page's does nothing."""
        for build, active in ((hubs.search_xml, 'search'), (hubs.library_xml, 'library')):
            text = build(self.PAGE)
            root = ET.fromstring(text)
            ids = [n.get('id') for n in root.iter('control') if (n.get('id') or '').startswith('93')]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertGreaterEqual(len(ids), 5)
            other = 'ActivateWindow(1105)' if active == 'library' else 'ActivateWindow(1103)'
            for action in ('ActivateWindow(Home)', other, 'SetProperty(Portrait.Tab,tv,home)'):
                self.assertIn(action, text)

    def test_search_box_is_a_real_text_box_typed_in_place_with_no_popup(self):
        """Owner 2026-12-11: type in the box like on iOS, no popup. An edit control takes the PC keyboard in place; Kodi's Skin.SetString popup is gone."""
        root = ET.fromstring(hubs.search_xml(self.PAGE))
        box = [n for n in root.iter('control') if n.get('id') == '5101'][0]
        self.assertEqual(box.get('type'), 'edit')
        self.assertEqual(box.findall('onclick'), [])
        self.assertEqual((box.findtext('hinttext'), box.findtext('heading')), (None, 'Search'))
        self.assertTrue([n for n in root.iter('control') if n.findtext('label') == 'Search movies and shows'])   # the grey words are drawn by hand, while the box is empty
        self.assertEqual(root.findtext('defaultcontrol'), '5101')                              # typing starts the moment the page opens
        self.assertFalse([n for n in root.iter('control') if n.findtext('label') == 'Shows, Movies, and More'])   # no grey words drawn over the box
        self.assertNotIn('Skin.SetString(Windows.Search.Text)', ET.tostring(root, encoding='unicode'))
        cover = [n for n in root.iter('control') if n.get('id') == '5102'][0]               # a mouse click lands in the box as focus, not as a popup
        self.assertEqual(cover.findtext('onclick'), 'SetFocus(5101)')
        self.assertEqual([cover.findtext(t) for t in ('left', 'top', 'width', 'height')], [box.findtext(t) for t in ('left', 'top', 'width', 'height')])
        tv = [n for n in root.iter('control') if n.get('id') == '5212'][0]
        self.assertIn('kind=tv', ' '.join(n.text for n in tv.findall('onclick')))          # the All / Movies / TV chips still re-run the search


class WidePages(unittest.TestCase):
    PAGE = ('<window><controls><control type="group"><left>420</left><top>0</top><width>1080</width><height>1080</height>'
            '<control type="button" id="9002"><left>606</left><top>36</top><width>160</width><height>118</height></control>'
            '<control type="button" id="9200"><left>54</left><top>350</top><width>243</width><height>118</height></control>'
            '<control type="button" id="9203"><left>783</left><top>350</top><width>243</width><height>118</height></control>'
            '<control type="grouplist" id="9300"><left>0</left><top>480</top><width>1080</width>'
            '<control type="group"><width>1080</width><height>300</height><visible>sec.a</visible>'
            '<control type="button" id="9401"><left>726</left><top>0</top><width>300</width><height>118</height></control>'
            '<control type="list" id="9501"><left>54</left><top>118</top><width>972</width><height>200</height>'
            '<itemlayout><control type="image"><left>54</left><width>972</width></control></itemlayout></control></control>'
            '<control type="group"><width>1080</width><height>300</height><visible>sec.b</visible>'
            '<control type="panel" id="9510"><left>54</left><top>0</top><width>972</width><height>200</height></control></control>'
            '</control></control></controls></window>')

    def find(self, root, ident):
        return next(c for c in root.iter('control') if c.get('id') == str(ident))

    def test_frame_widens_margins_move_and_item_layouts_stay(self):
        root = ET.fromstring(wide.place(self.PAGE))
        column = root.find('controls').find('control')
        self.assertEqual((column.findtext('left'), column.findtext('width')), ('0', '1920'))
        rail = self.find(root, 9501)
        self.assertEqual((rail.findtext('left'), rail.findtext('width')), ('72', '1776'))
        self.assertEqual(rail.find('itemlayout/control/width').text, '972')            # item layouts keep their own size
        self.assertEqual(self.find(root, 9401).findtext('left'), '1548')               # ends at the right margin
        self.assertEqual(self.find(root, 9002).findtext('left'), '1428')               # header action to the right edge
        self.assertEqual(self.find(root, 9200).findtext('left'), '72')
        self.assertEqual(self.find(root, 9203).findtext('left'), '801')                # tabs are not pushed to the edge

    ROW = ('<window><controls><control type="group"><left>420</left><width>1080</width>'
           '<control type="grouplist" id="9300"><left>0</left><width>1080</width>'
           '<control type="group"><width>1080</width><height>228</height>'
           '<control type="group"><control type="image"><left>54</left><width>972</width></control>'
           '<control type="label"><left>54</left><width>378</width><align>center</align></control>'
           '<control type="textbox"><left>648</left><width>378</width><align>center</align></control>'
           '<control type="image"><left>200</left><width>86</width></control>'
           '<control type="label"><left>200</left><width>400</width><align>left</align></control>'
           '<control type="label"><left>786</left><width>240</width><align>right</align></control>'
           '<control type="image"><left>980</left><width>34</width></control>'
           '</control></control></control></control></controls></window>')

    def test_stretched_rows_keep_centres_proportional_and_edges_on_the_margins(self):
        root = ET.fromstring(wide.place(self.ROW, stretch=True))
        kids = list(root.iter('control'))
        away, home, logo, name, count, chevron = kids[5], kids[6], kids[7], kids[8], kids[9], kids[10]
        self.assertEqual(kids[4].findtext('width'), '1776')                                     # the card background
        centre = lambda n: float(n.findtext('left')) + float(n.findtext('width')) / 2
        self.assertAlmostEqual(centre(away), 72 + (54 + 189 - 54) * 1776 / 972.0, delta=1)     # away block
        self.assertAlmostEqual(centre(home), 72 + (648 + 189 - 54) * 1776 / 972.0, delta=1)    # home block (a textbox too)
        self.assertEqual(name.findtext('left'), '218')                                          # left-aligned text only shifts
        self.assertEqual(float(count.findtext('left')) + float(count.findtext('width')), 1848)  # right-aligned keeps the right margin
        self.assertEqual(float(chevron.findtext('left')) + float(chevron.findtext('width')), 1014 + 822)

    def test_up_down_skip_a_section_that_is_off_screen(self):
        root = ET.fromstring(wide.place(self.PAGE))
        downs = self.find(root, 9501).findall('ondown')
        self.assertEqual([d.text for d in downs], ['9510'])
        self.assertIn('sec.b', downs[0].get('condition'))
        self.assertEqual([d.text for d in self.find(root, 9200).findall('ondown')][:1], ['9401'])


def _fav_page():
    def poster(n):
        return ('<control type="group"><left>0</left><width>306</width><height>555</height><visible>!String.IsEmpty(Window().Property(fav.%d.title))</visible>'
                '<control type="button" id="%d"><left>0</left><top>0</top><width>306</width><height>480</height></control></control>' % (n, 9700 + n))
    rows = ''.join('<control type="group"><width>1080</width><height>581</height><visible>!String.IsEmpty(Window().Property(fav.%d.title))</visible>%s</control>'
                   % (3 * r + 1, ''.join(poster(3 * r + i + 1) for i in range(3))) for r in range(4))
    chips = ''.join('<control type="button" id="%d"><left>%d</left><top>5</top><width>320</width><height>86</height></control>' % (9020 + i, 59 + 320 * i) for i in range(3))
    return ('<window><controls><control type="group"><left>420</left><width>1080</width>'
            '<control type="image"><width>1080</width><height>200</height></control>'
            '<control type="grouplist" id="9300"><left>0</left><width>1080</width>'
            '<control type="label"><label>Favourites</label></control>'
            '<control type="group"><width>1080</width><height>130</height><visible>!String.IsEmpty(Window().Property(chips))</visible>' + chips + '</control>'
            '<control type="group"><width>1080</width><height>130</height>'
            '<control type="button" id="9030"><left>0</left><width>300</width><font>p_body</font><align>left</align></control><control type="button" id="9031"><left>400</left><width>300</width><font>p_body</font><align>right</align></control></control>'
            + rows +
            '<control type="group"><width>1080</width><height>160</height><visible>!String.IsEmpty(Window().Property(none))</visible>'
            '<control type="label"><left>54</left><top>0</top><width>972</width></control></control>'
            '<control type="group"><width>1080</width><height>760</height><visible>String.IsEmpty(Window().Property(count)) | String.IsEqual(Window().Property(count),0)</visible>'
            '<control type="image"><left>454</left><top>180</top><width>172</width><height>172</height></control>'
            '<control type="image"><left>474</left><top>200</top><width>132</width><height>132</height></control>'
            '<control type="label"><left>54</left><top>390</top><width>972</width></control>'
            '<control type="label"><left>114</left><top>470</top><width>852</width></control>'
            '<control type="group"><left>144</left><top>600</top><width>792</width><height>124</height><control type="button" id="9032"><width>792</width></control></control></control>'
            '</control>'
            '<control type="group" id="9100"><control type="button" id="9001"/></control>'
            '<control type="button" id="9010"><left>786</left></control><control type="button" id="9011"><left>786</left></control>'
            '</control></controls></window>')


class WideFavourites(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(favourites.place(_fav_page()))

    def ctl(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_posters_are_six_across_and_keep_their_ids(self):
        ids = sorted(int(c.get('id')) for c in self.root.iter('control') if (c.get('id') or '').startswith('97'))
        self.assertEqual(ids, list(range(9701, 9713)))
        body = self.ctl(9300)
        rows = [r for r in body.findall('control') if r.get('type') == 'group' and r.find('.//control[@id="9701"]') is not None or r.find('.//control[@id="9707"]') is not None]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0].findall('control')), 6)
        lefts = [int(p.findtext('left')) for p in rows[0].findall('control')]
        self.assertEqual(lefts, [72 + 296 * i for i in range(6)])

    def test_arrow_keys_walk_the_grid(self):
        right = [(n.get('condition'), n.text) for n in self.ctl(9701).findall('onright')]
        self.assertEqual(right[0][1], '9702')
        self.assertEqual(self.ctl(9701).findall('ondown')[0].text, '9707')
        self.assertEqual(self.ctl(9707).findall('onup')[0].text, '9701')
        self.assertEqual([e.text for e in self.ctl(9001).findall('onright')], ['9032', '9010'])      # Import a List while nothing is saved

    def test_empty_state_is_centred_and_import_stays_focusable(self):
        group = next(c for c in self.root.iter('control') if c.find('.//control[@id="9032"]') is not None and c.get('type') == 'group'
                     and c.find('control') is not None and c.findtext('left') is not None and int(c.findtext('left')) > 100)
        self.assertEqual(int(group.findtext('left')) * 2 + int(group.findtext('width')), 1920)
        self.assertIn('9032', [n.text for n in self.ctl(9020).findall('ondown')])

    def test_edit_button_moves_to_the_right_edge(self):
        self.assertEqual(self.ctl(9010).findtext('left'), '1608')


class LiveNowPage(unittest.TestCase):
    PAGE = ('<window><controls><control type="group"><control type="label"><left>62</left><top>160</top><width>1776</width><height>110</height><font>p_large</font><label>Live Now</label></control>'
            '<control type="label"><left>62</left><top>268</top><width>1776</width><height>56</height><font>p_sub</font><label>$INFO[Window().Property(sub)]</label></control>'
            '<control type="grouplist" id="9099"><left>0</left><top>340</top><width>1920</width>'
            '<control type="image"><left>464</left><top>0</top><width>992</width><height>239</height></control>'
            '<control type="image"><left>508</left><top>0</top><width>904</width><height>3</height></control>'
            '<control type="grouplist"><left>62</left><top>173</top><width>992</width></control></control></control></controls></window>')

    def test_cards_span_the_page_and_the_title_sits_beside_the_arrow(self):
        root = ET.fromstring(wide.live_now(self.PAGE))
        images = [n for n in root.iter('control') if n.get('type') == 'image']
        self.assertEqual([(n.findtext('left'), n.findtext('width')) for n in images], [('72', '1776'), ('116', '1688')])
        title = next(n for n in root.iter('control') if n.findtext('label') == 'Live Now')
        self.assertEqual((title.findtext('left'), title.findtext('font')), ('172', 'wd_page'))
        events = [n for n in root.iter('control') if n.get('type') == 'grouplist' and n.get('id') is None][0]
        self.assertEqual((events.findtext('left'), events.findtext('width')), ('72', '1776'))


class GameHero(unittest.TestCase):
    PAGE = ('<window><controls><control type="grouplist" id="9300">'
            '<control type="group"><height>160</height><visible>true</visible></control>'
            '<control type="group"><height>637</height><visible>String.IsEqual(Window().Property(hero.lines),1)</visible></control>'
            '<control type="group"><height>182</height><visible>String.IsEqual(Window().Property(action),play)</visible></control>'
            '</control></controls></window>')

    def test_only_the_hero_is_scaled_and_the_rows_below_move_up(self):
        root = ET.fromstring(wide.game_hero(self.PAGE))
        rows = root.find('.//control[@id="9300"]').findall('control')
        self.assertEqual([r.findtext('height') for r in rows], ['160', str(int(637 * wide.HERO_SCALE)), '182'])
        self.assertEqual([a.get('effect') for a in rows[1].findall('animation')], ['zoom', 'slide'])
        self.assertEqual(rows[0].findall('animation') + rows[2].findall('animation'), [])


class FavouritesManagerWide(unittest.TestCase):
    """The Favourites manager pages drawn across the screen. The shared generator's own output (portrait.py, no data) is wrapped and transformed."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import portrait
        import favourites_manager_page as fmp
        cls.manage_src = column.wrap(fmp.manage(portrait))
        cls.pick_src = column.wrap(fmp.pick(portrait))
        cls.manage = ET.fromstring(wide.fav_manage(cls.manage_src))
        cls.pick = ET.fromstring(wide.fav_pages(wide.place(cls.pick_src, stretch=True), pick=True))

    @staticmethod
    def ids(root):
        return sorted(c.get('id') for c in root.iter('control') if c.get('id'))

    def test_ids_are_the_shared_pages(self):
        self.assertEqual(self.ids(self.manage), self.ids(ET.fromstring(self.manage_src)))
        self.assertEqual(self.ids(self.pick), self.ids(ET.fromstring(self.pick_src)))

    def test_header_is_compact_and_rows_use_the_wide_card(self):
        title = next(c for c in self.manage.iter('control') if 'Property(title)' in (c.findtext('label') or ''))
        self.assertEqual(title.findtext('font'), 'wd_page')
        self.assertLessEqual(int(float(title.findtext('top'))), 30)
        taps = [c for c in self.manage.iter('control') if (c.get('id') or '').startswith('97')]
        self.assertTrue(taps)
        for tap in taps:
            self.assertEqual((tap.findtext('left'), tap.findtext('width')), ('72', '1776'))
        for node in self.manage.iter('control'):
            if node.findtext('left') and node.findtext('width') and node.get('type') in ('image', 'label', 'textbox'):
                left, width = float(node.findtext('left')), float(node.findtext('width'))
                if width < 1080:
                    self.assertLessEqual(left + width, 1848 + 1, node.findtext('label') or node.get('type'))

    def test_keyboard_reaches_the_rows_and_comes_back(self):
        back = next(c for c in self.manage.iter('control') if c.get('id') == '9001')
        self.assertTrue(all(d.get('condition') for d in back.findall('ondown')))
        self.assertIn('9700', [d.text for d in back.findall('ondown')])
        slot = next(c for c in self.manage.iter('control') if c.get('id') == '9702')
        self.assertIn('9703', [d.text for d in slot.findall('ondown')])
        self.assertEqual(slot.findall('onup')[-1].text, '9001')

    def test_picker_fits_one_screen(self):
        for ident in ('9600', '9601'):
            panel = next(c for c in self.pick.iter('control') if c.get('id') == ident)
            self.assertLessEqual(float(panel.findtext('top')) + float(panel.findtext('height')), 1080)
        skip = next(c for c in self.pick.iter('control') if c.get('id') == '9032')
        self.assertLess(float(skip.findtext('top')), 100)
        self.assertEqual(skip.findtext('align'), 'right')
        pill = next(c for c in self.pick.iter('control') if c.get('id') == '9031')
        group = next(g for g in self.pick.iter('control') if pill in list(g.iter('control')) and g.get('type') == 'group' and g.findtext('top') == '950')
        self.assertEqual(group.findtext('width'), '600')


class LiveEditWide(unittest.TestCase):
    """The Live Edit (Channels) page drawn for the desktop, from the shared generator's own output (no data)."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import portrait
        import live_edit_page
        cls.src = column.wrap(live_edit_page.page(portrait))
        cls.root = ET.fromstring(liveedit.place(cls.src))

    def ctl(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_ids_are_the_shared_pages(self):
        ids = lambda root: sorted(c.get('id') for c in root.iter('control') if c.get('id'))
        self.assertEqual(ids(self.root), ids(ET.fromstring(self.src)))

    def test_header_pill_and_content_card(self):
        title = next(c for c in self.root.iter('control') if c.findtext('label') == 'Channels')
        self.assertEqual(title.findtext('font'), 'wd_page')
        reset = self.ctl(9002)
        self.assertEqual(int(reset.findtext('left')) + int(reset.findtext('width')), 1848)
        for ident in ('9304', '9305'):
            self.assertEqual(self.ctl(ident).findtext('top'), '390')
        chans = self.ctl(9303)
        self.assertEqual((chans.findtext('left'), chans.findtext('width')), ('360', '1200'))
        self.assertLessEqual(int(chans.findtext('top')) + int(chans.findtext('height')), 1080)

    def test_tabs_span_the_card_and_switches_keep_the_right_edge(self):
        lefts = [int(self.ctl(i).findtext('left')) for i in (9200, 9201, 9202)]
        self.assertEqual(lefts, [360, 760, 1160])
        for ident in (9320, 9340):
            tap = self.ctl(ident)
            self.assertEqual(int(tap.findtext('left')) + int(tap.findtext('width')), 1560)

    def test_keyboard_order_is_written_out(self):
        self.assertEqual(self.ctl(9001).find('ondown').text, '9010')
        downs = [d.text for d in self.ctl(9010).findall('ondown')]
        self.assertEqual(downs[:3], ['9200', '9201', '9202'])
        self.assertTrue(all(d.get('condition') for d in self.ctl(9010).findall('ondown')[:3]))
        self.assertEqual(self.ctl(9310).find('onright').text, '9320')
        self.assertEqual([u.text for u in self.ctl(9303).findall('onup')][-1], '9010')


class FirstRunDesktop(unittest.TestCase):
    """The first-run checklist and the sign-in sheets, drawn for a 1080-high window (fixture evidence)."""

    @classmethod
    def setUpClass(cls):
        cls.check = onboarding.navigate(onboarding.page())
        cls.root = ET.fromstring(cls.check)

    def ids(self, root):
        return {c.get('id') for c in root.iter('control') if c.get('id')}

    def test_checklist_keeps_its_ids_and_fills_the_window_in_two_panes(self):
        self.assertTrue({'9100', '9101', '9102', '9103', '9104', '9105', '9106', '9200', '9201'} <= self.ids(self.root))
        self.assertLess(onboarding.MARGIN + onboarding.LEFT_W, onboarding.CARD_L)
        self.assertLessEqual(onboarding.CARD_L + onboarding.CARD_W, 1920 - onboarding.MARGIN)
        # STREAMING (1 row), LIBRARY & DOWNLOADS (2), WATCH HISTORY (1) and MORE (3), each with a heading, fit the 1080 window (first-run-signin board, 2026-12-22)
        total = onboarding.TOP + 4 * (onboarding.HEAD_H + 4) + 7 * onboarding.ROW_H + 3 * onboarding.GROUP_GAP
        self.assertLessEqual(total, 1080 - 40)

    def test_groups_follow_the_first_run_signin_board_with_the_home_network_row_under_more(self):
        text = self.check
        for earlier, later in (('STREAMING', 'LIBRARY &amp; DOWNLOADS'), ('LIBRARY &amp; DOWNLOADS', 'WATCH HISTORY'), ('WATCH HISTORY', 'MORE')):
            self.assertLess(text.index(earlier), text.index(later))
        for gone in ('RECOMMENDED', 'PRIVATE STREAMING', '[B]NEW[/B]', '(Required for P2P streams)'):
            self.assertNotIn(gone, text)
        for want in ('Home network', 'Set up \u203a', 'Lets the app confirm your VPN', 'Where downloads go', 'Picked for you; change any time', 'Window.Property(act.2)',
                     'AllDebrid, TorBox, Real-Debrid, Premiumize', 'Window.Property(name.4)', 'Window.Property(progress)', 'Window.Property(later)'):
            self.assertIn(want, text)

    def test_left_text_says_what_the_page_is_for(self):
        self.assertIn('Sign in to what you use. Everything here can be changed later in Settings \u203a Accounts.', self.check)
        self.assertIn('No debrid service? A P2P VPN works too', self.check)

    def test_checklist_keys_match_the_rows(self):
        sys.path.insert(0, str(shared_files.LIB))
        import onboarding_page
        self.assertEqual(len(onboarding_page.KEYS_WINDOWS), 7)
        self.assertEqual(onboarding_page.KEYS_WINDOWS[onboarding.HOME], 'home')
        self.assertEqual(onboarding_page.KEYS_WINDOWS[onboarding.DOWNLOAD], 'download')
        self.assertEqual(onboarding_page.KEYS, ('alldebrid', 'download', 'trakt', 'notify'))

    def test_checklist_keyboard_walks_steps_and_buttons(self):
        nav = {n.get('id'): {t: n.findtext(t) for t in ('onup', 'ondown', 'onleft', 'onright')} for n in self.root.iter('control') if n.get('id') in ('9100', '9101', '9103', '9200', '9201')}
        self.assertEqual(nav['9101']['onup'], '9100')
        self.assertEqual(nav['9100']['ondown'], '9101')
        self.assertEqual(nav['9100']['onleft'], '9200')
        self.assertEqual(nav['9200']['ondown'], '9201')
        self.assertEqual(nav['9201']['onright'], '9100')

    def test_sign_in_sheets_fit_the_window_and_keep_their_controls(self):
        for spec in signin.specs():
            root = ET.fromstring(signin.window(spec).split('?>', 1)[1].replace('<!--', '<!--', 1))
            card = next(g for g in root.iter('control') if g.get('type') == 'group')
            self.assertLessEqual(int(card.findtext('height')), 1000, spec['file'])
            ids = self.ids(root)
            for key in ('open', 'cancel'):
                self.assertIn(str(spec[key]), ids, spec['file'])
            if not spec.get('simple'):
                self.assertTrue({str(spec['later']), str(spec['new'])} <= ids, spec['file'])

    def test_sign_in_words_name_the_browser_and_the_pc(self):
        for spec in signin.specs():
            self.assertNotIn('Safari', signin.window(spec), spec['file'])
        self.assertNotIn('this phone', signin.window(signin.sd.TRAKT))


class AccountsWide(unittest.TestCase):
    """The Accounts page in two columns, from the shared row builders."""

    @classmethod
    def setUpClass(cls):
        cls.text = accountspage.page()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1])
        shared = accountspage.sp.accounts_page(accountspage.p)
        cls.shared = ET.fromstring(shared.split('?>', 1)[1].split('-->', 1)[1])

    def ids(self, root):
        return {c.get('id') for c in root.iter('control') if c.get('id')}

    def test_every_row_and_button_of_the_shared_page_is_kept(self):
        sources = {str(accountspage.sp.PLAYLIST_BASE + i) for i in range(1, accountspage.shared_accounts.PLAYLISTS + 1)} | {str(accountspage.sp.ADD_PLAYLIST_ID)}      # Your sources leaves the PC page (owner 2026-12-22, back in Settings in 1.2)
        self.assertEqual(self.ids(self.shared) - self.ids(self.root) - sources, set())
        self.assertNotIn('Add a playlist', self.text)
        self.assertNotIn('YOUR SOURCES', self.text.upper())

    def test_one_centred_list(self):
        lists = [c for c in self.root.iter('control') if c.get('type') == 'grouplist']
        self.assertEqual([c.get('id') for c in lists], ['9300'])
        left, width = int(lists[0].findtext('left')), int(lists[0].findtext('width'))
        self.assertEqual((left, left + width), (accountspage.M, 1920 - accountspage.M))     # margin to margin, as the Settings home

    def test_top_of_the_list_goes_up_to_the_arrow(self):
        nodes = {c.get('id'): c for c in self.root.iter('control') if c.get('type') == 'button'}
        self.assertEqual(nodes['9620'].findall('onup')[-1].text, '9001')

    def test_the_last_rows_are_one_card_and_a_card_of_one_row_has_no_line(self):
        """HOME PC, 2026-12-31: two round cards touched each other, and a stray line lay on the Subtitles card."""
        parent = {c: q for q in self.root.iter() for c in q}
        button = lambda ident: next(c for c in self.root.iter('control') if c.get('id') == str(ident))
        lines = lambda row: [c for c in row.findall('control') if c.get('type') == 'image' and c.findtext('height') == '1']
        rows = [parent[button(9611 + i)] for i in range(len(accountspage.shared_accounts.LINKS))]
        self.assertEqual(len({parent[row] for row in rows}), 1)
        self.assertEqual([int(row.findtext('top')) for row in rows], [i * accountspage.ROW for i in range(len(rows))])
        self.assertEqual(int(parent[rows[0]].findtext('height')), len(rows) * accountspage.ROW)
        self.assertEqual([len(lines(row)) for row in rows], [0] + [1] * (len(rows) - 1))
        self.assertEqual(lines(parent[button(accountspage.SUBTITLES_ID)]), [])

    def test_the_summary_line_is_outside_the_list_and_text_is_desktop_sized(self):
        for lst in self.root.iter('control'):
            if lst.get('type') == 'grouplist':
                self.assertNotIn('Window().Property(summary)', ET.tostring(lst, encoding='unicode'))
        self.assertIn('Window().Property(summary)', self.text)
        self.assertNotIn('<font>p_', self.text)


class ProfilesWide(unittest.TestCase):
    """The Profiles page as one wide list, from the shared row builders."""

    @classmethod
    def setUpClass(cls):
        cls.root = ET.fromstring(profilespage.page().split('?>', 1)[1])
        shared = profilespage.sp.profiles_page(profilespage.p)
        cls.shared = ET.fromstring(shared.split('?>', 1)[1].split('-->', 1)[1])

    def ids(self, root):
        return {c.get('id') for c in root.iter('control') if c.get('id')}

    def test_every_control_id_of_the_shared_page_is_kept(self):
        self.assertEqual(self.ids(self.shared) - self.ids(self.root) - {'9300'}, set())

    def test_rows_run_from_margin_to_margin(self):
        shell = next(c for c in self.root.iter('control') if c.get('type') == 'group' and c.findtext('top') == str(profilespage.LIST_TOP))
        self.assertEqual(int(shell.findtext('left')) + int(shell.findtext('width')), 1920 - profilespage.MARGIN)

    def test_arrow_goes_down_into_the_list(self):
        arrow = next(c for c in self.root.iter('control') if c.get('id') == '9001')
        self.assertEqual(arrow.findtext('ondown'), '9310')


class TrackSheets(unittest.TestCase):
    """The Subtitle and Audio settings sheets (board 9) and their handler's text helpers."""

    def load(self, path, name):
        spec = importlib.util.spec_from_file_location(name, ROOT / path)
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_sheets_have_unique_ids_the_handler_uses_and_no_phone_fonts(self):
        sheets = self.load('migration/windows/ui/tracksheets.py', 'win_tracksheets')
        for build, ids in ((sheets.subtitle_window, {'9900', '9920', '9930', '9940', '9941', '9942', '9950'}), (sheets.audio_window, {'9900', '9910', '9930', '9940', '9941', '9942'})):
            text = build()
            found = re.findall(r' id="(\d+)"', text)
            self.assertEqual(len(found), len(set(found)))
            self.assertTrue(ids <= set(found))
            self.assertNotRegex(text, r'<font>p_')
            ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])

    def test_stream_text_and_steps(self):
        import sys
        sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        pages = self.load('migration/windows/service.kodi.windows.bootstrap/track_pages.py', 'win_track_pages')
        self.assertEqual(pages.stream_text({'language': 'eng', 'name': 'English', 'codec': 'ac3', 'channels': 6}), 'English (6 AC3)')
        self.assertEqual(pages.stream_text({'language': 'kor', 'name': 'TrueHD Atmos', 'codec': 'truehd', 'channels': 8}), 'Korean, TrueHD Atmos (8 TRUEHD)')
        self.assertEqual(pages.stream_text(None), '')
        self.assertEqual(pages.seconds(0.025), '0.025 s')
        self.assertEqual(pages.volume_step(70), 14)
        self.assertEqual(pages.volume_step(130), 20)


    def test_the_subtitle_list_says_what_differs_and_nothing_twice(self):
        """Laptop tester 2026-12-30: "eng", "chi Chinese (Cantonese)", "eng itunes", "eng itunes", "eng itunes"."""
        import sys
        sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        pages = self.load('migration/windows/service.kodi.windows.bootstrap/track_pages.py', 'win_track_pages')

        def rows(*tracks, now=None):
            streams = [dict({'index': n, 'language': language, 'name': name}, **more) for n, (language, name, more) in enumerate(tracks)]
            return [(n, words) + (('on',) if on else ()) for n, words, on in pages.stream_rows(streams, {'index': now}, subtitle=True)]
        film = [('eng', '', {}), ('chi', 'Chinese (Cantonese)', {}), ('eng', 'itunes', {}), ('eng', 'itunes', {}), ('eng', 'itunes', {})]
        self.assertEqual(rows(*film), [(0, 'English'), (1, 'Chinese, Cantonese'), (2, 'English, itunes')])
        self.assertEqual(rows(*film, now=3), [(0, 'English'), (1, 'Chinese, Cantonese'), (3, 'English, itunes', 'on')])      # the one in use stands for its like
        self.assertEqual(rows(('eng', 'English', {}), ('eng', 'English SDH', {}), ('eng', 'English [CC]', {}), ('eng', 'English forced', {'isforced': True}), ('eng', '', {'isimpaired': True}),
                              ('por', 'Brazilian Portuguese', {}), ('fre', 'Français', {}), ('eng', '4 (External)', {}), ('', '', {})),
                         [(0, 'English'), (1, 'English, for the deaf'), (3, 'English, forced'), (5, 'Portuguese (BR)'), (6, 'French'), (7, 'English, Downloaded'), (8, 'Unnamed')])
        # a Korean film: both English tracks are marked forced, one is the SDH one; it was one row and the second could not be picked
        self.assertEqual(rows(('eng', '', {'isforced': True}), ('eng', 'SDH', {'isforced': True})), [(0, 'English, forced'), (1, 'English, forced, for the deaf')])


class DesktopStockWindows(unittest.TestCase):
    """Event log, File manager and the System information chip row: Kodi's ids kept, no phone fonts."""

    def load(self, name):
        import importlib.util
        spec = importlib.util.spec_from_file_location('win_' + name, ROOT / ('migration/windows/ui/%s.py' % name))
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_event_log(self):
        text = self.load('eventlog').page()
        root = ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])
        ids = {c.get('id') for c in root.iter('control') if c.get('id')}
        self.assertTrue({'50', '21', '22', '4', '20', '9001'} <= ids)
        self.assertNotRegex(text, r'<font>p_')

    def test_file_manager(self):
        text = self.load('filemanager').page()
        root = ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])
        ids = {c.get('id') for c in root.iter('control') if c.get('id')}
        self.assertTrue({'20', '21', '101', '102', '12', '13', '9001'} <= ids)

    def test_system_information_chip_row_is_widened(self):
        module = self.load('sysinfo')
        xml = '<?xml version="1.0"?>\n<window><controls><control type="grouplist" id="9003"><width>972</width></control></controls></window>'
        self.assertIn('<width>1740</width>', module.widen(xml))
        self.assertEqual(module.widen(module.widen(xml)), module.widen(xml))


class AddonBrowserWide(unittest.TestCase):
    """The Add-ons window as the approved wide mockup (board 7): Kodi's ids kept, one list, four chips."""

    def test_ids_margins_and_fonts(self):
        import importlib.util, re
        spec = importlib.util.spec_from_file_location('win_addonbrowser', ROOT / 'migration/windows/ui/addonbrowser.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        text = module.page()
        root = ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in ('50', '9001', '9041', '9042', '9043', '9044'):
            self.assertIn(ident, ids)
        self.assertNotRegex(text, r'<font>p_')
        self.assertIn('bootstrap,addons_zip)', text)   # the board-6 page (Advisor 2026-12-23)
        self.assertIn('addon_search', text)


class ProviderDetailWide(unittest.TestCase):
    """The provider detail page drawn for the window: the shared page's ids and properties kept."""

    def test_ids_and_properties_kept(self):
        import importlib.util, re
        spec = importlib.util.spec_from_file_location('win_providerdetail', ROOT / 'migration/windows/ui/providerdetailpage.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        text = module.page()
        shared = module.sp.provider_page(module.p)
        ids = lambda xml: set(re.findall(r'<control[^>]* id="(\d+)"', xml))
        self.assertEqual(ids(shared) - ids(text), set())
        read = lambda xml: set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', xml))
        self.assertEqual(read(shared) - read(text), set())
        self.assertNotRegex(text, r'<font>p_')


class ProvidersWide(unittest.TestCase):
    """A Providers section page (board settings-23): desktop sizes, the shared page's row ids; the phone's two tabs are sections here."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location('win_providerspage', ROOT / 'migration/windows/ui/providerspage.py')
        cls.pp = importlib.util.module_from_spec(spec);spec.loader.exec_module(cls.pp)
        cls.text = cls.pp.page()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1].split('-->', 1)[1])
        shared = cls.pp.sp.providers_page(cls.pp.p)
        cls.shared = ET.fromstring(shared.split('?>', 1)[1].split('-->', 1)[1])

    def ids(self, root):
        return {c.get('id') for c in root.iter('control') if c.get('id')}

    def test_every_control_id_of_the_shared_page_is_kept(self):
        self.assertEqual(self.ids(self.shared) - self.ids(self.root), {'9101', '9102'})

    def test_every_window_property_the_shared_page_reads_is_read(self):
        import re
        read = lambda xml: set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', xml))
        shared_text = ET.tostring(self.shared, encoding='unicode')
        missing = {k for k in read(shared_text) if not k.startswith('prov.')} - read(self.text)
        self.assertEqual(missing, {'tab', 'list.title', 'count', 'foot'})      # tabs and their captions are gone

    def test_rows_run_from_margin_to_margin_and_use_desktop_fonts(self):
        shell = next(c for c in self.root.iter('control') if c.get('id') == '9300')
        self.assertEqual(int(shell.findtext('left')) + int(shell.findtext('width')), 1920 - self.pp.MARGIN)
        self.assertNotIn('<font>p_', ET.tostring(self.root, encoding='unicode'))     # no phone fonts

    def test_the_row_arrow_comes_from_where_the_package_has_it(self):
        self.assertNotIn('extras/portrait/chevron-right.png', self.text)      # not there: the package build stops on it

    def button(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_rows_step_to_the_next_named_row_and_the_up_from_the_first_row_leaves_the_list(self):
        """PC #119 T129: Up, Down and the wheel never moved between the rows."""
        row = self.button(9612)
        downs = [(e.get('condition'), e.text) for e in row.findall('ondown')]
        self.assertEqual(downs[0], ('!String.IsEmpty(Window().Property(prov.3.name))', '9613'))
        self.assertIn('String.IsEmpty(Window().Property(prov.3.name))', downs[1][0])          # a heading slot is skipped
        ups = [(e.get('condition'), e.text) for e in row.findall('onup')]
        self.assertEqual(ups[0][1], '9611')
        self.assertEqual(self.button(9611).findall('onup')[-1].text, '9001')         # test_providers_board walks every state
        last = self.button(9610 + self.pp.SLOTS)
        self.assertEqual([e.text for e in last.findall('ondown')], ['%d' % (9610 + self.pp.SLOTS)])   # no wrap past the end


class DriveAccountsWide(unittest.TestCase):
    """The Google Drive accounts page as the approved wide mockup (board 5): the shared page's ids and properties, desktop sizes."""

    def test_ids_properties_and_fonts(self):
        import importlib.util, re
        spec = importlib.util.spec_from_file_location('win_driveaccountspage', ROOT / 'migration/windows/ui/driveaccountspage.py')
        dp = importlib.util.module_from_spec(spec);spec.loader.exec_module(dp)
        text = dp.page()
        root = ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])
        shared_text = dp.sp.drive_accounts_page(dp.p)
        shared = ET.fromstring(shared_text.split('?>', 1)[1].split('-->', 1)[1])
        ids = lambda x: {c.get('id') for c in x.iter('control') if c.get('id')}
        self.assertEqual(ids(shared) - ids(root), set())
        read = lambda xml: set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', xml))
        self.assertEqual(read(shared_text) - read(text), set())
        self.assertNotIn('<font>p_', ET.tostring(root, encoding='unicode'))
        shell = next(c for c in root.iter('control') if c.get('id') == '9300')
        self.assertEqual(int(shell.findtext('left')) + int(shell.findtext('width')), 1920 - dp.MARGIN)


class InfoCardDesktop(unittest.TestCase):
    """The Info card, from the shared generator's own page (pages.info_card)."""

    @classmethod
    def setUpClass(cls):
        import pages
        cls.base = pages.info_card()
        cls.text = player.info(cls.base)
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1])

    def test_card_runs_from_the_margin_to_the_seek_bars_end(self):
        card = next(g for g in self.root.iter('control') if g.get('type') == 'group')
        self.assertEqual(card.findtext('left'), str(player.MARGIN))
        self.assertEqual(int(card.findtext('left')) + int(card.findtext('width')), 1920 - player.MARGIN)

    def test_close_button_stays_inside_the_card(self):
        card = next(g for g in self.root.iter('control') if g.get('type') == 'group')
        close = next(c for c in card.iter('control') if c.get('type') == 'group' and c.findtext('width') == '118')
        self.assertLessEqual(int(close.findtext('left')) + int(close.findtext('width')), int(card.findtext('width')))

    def test_every_control_id_and_action_is_kept(self):
        ids = lambda x: sorted(c.get('id') for c in ET.fromstring(x.split('?>', 1)[1]).iter('control') if c.get('id'))
        self.assertEqual(ids(self.base), ids(self.text))


class PlayerControlsDesktop(unittest.TestCase):
    """The video controls for the desktop, from the shared generator's own page (player_osd.py)."""

    @classmethod
    def setUpClass(cls):
        cls.text = player.place()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1])

    def ctl(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_play_on_tv_is_in_the_corner_only_when_sending_works(self):
        button = self.ctl(7102)
        self.assertIn('KodiWindows.PlayOnTV', button.findtext('visible'))
        self.assertEqual(button.findtext('onclick'), 'RunScript(service.kodi.windows.bootstrap,playontv)')
        self.assertIn('airplay.png', self.text)
        slides = [c for c in self.root.iter('control') if c.get('id') in ('7123', '7122', '7121', '7124') and c.find("animation[@effect='slide']") is not None]
        self.assertEqual(len(slides), 4)    # when the button is not drawn the others take its slot
    def test_the_rest_is_wired(self):
        self.assertEqual([(n.text, n.get('condition')) for n in self.ctl(7123).findall('onright')], [('7102', player.PLAY_ON_TV)])      # only while Play on TV is there
        self.assertEqual([(n.text, n.get('condition')) for n in self.ctl(7113).findall('onup')], [('7102', player.PLAY_ON_TV), ('7123', player.NO_PLAY_ON_TV)])
        for ident in (7101, 7111, 7112, 7113, 7121, 7122, 7123, 7124, 7131, 7132, 7133, 7141, 7142):
            self.ctl(ident)

    def test_margin_is_90_and_the_icons_reach_the_right_edge_margin(self):
        bar = next(c for c in self.root.iter('control') if c.get('type') == 'group' and c.findtext('top') == '862' and c.findtext('left') == '90')
        self.assertEqual(bar.findtext('right'), '90')
        right = next(c for c in self.root.iter('control') if c.get('type') == 'group' and c.findtext('right') == '0' and c.find('.//control[@id="7123"]') is not None)
        button = self.ctl(7123)
        centre = int(button.findtext('left')) + int(button.findtext('width')) // 2
        self.assertLessEqual(centre + 48, int(right.findtext('width')) - 90 + 1)

    def test_volume_controls_are_there_and_reachable(self):
        for ident, action in ((7151, 'Action(Mute)'), (7152, 'Action(VolumeDown)'), (7153, 'Action(VolumeUp)')):
            clicks = [o.text for o in self.ctl(ident).findall('onclick') if o.text == action]
            self.assertTrue(clicks, ident)
        self.assertEqual(len([o for o in self.ctl(7152).findall('onclick') if o.text == 'Action(VolumeDown)']), player.STEP)
        self.assertEqual(self.ctl(7132).find('onright').text, '7151')                        # the time is a stop between Continue Watching and the volume (board player-01)
        self.assertEqual(self.ctl(7151).find('onleft').text, '7132')
        self.assertTrue(self.text.count('Player.Volume') >= 1)

    def test_menus_keep_the_margin_and_the_picture_sheet_is_centred(self):
        track, picture = player.menus('<a><right>140</right></a>', '<a><right>560</right></a>')
        self.assertIn('<right>90</right>', track)
        self.assertIn('<centerleft>50%</centerleft>', picture)
        self.assertEqual(player.menus(track, picture), (track, picture))


class LiveTabs(unittest.TestCase):
    """The Windows Live header on the shared page's real XML (the tab row is the shared scrolling list, id 9210)."""
    def setUp(self):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import live_page, portrait
        self.page = next(v for k, v in live_page.files(portrait).items() if k.endswith('IOSLive.xml')).decode('utf-8')
        self.root = ET.fromstring(livetabs.place(self.page))

    def ctl(self, ident):
        return next((c for c in self.root.iter('control') if c.get('id') == str(ident)), None)

    def test_refresh_is_gone_edit_is_a_pill_and_the_shared_tab_list_is_kept(self):
        self.assertIsNone(self.ctl(9002))
        self.assertIsNotNone(self.ctl(9003))
        self.assertEqual(self.ctl(9001).find('onright').text, '9003')
        self.assertIsNotNone(self.ctl(9210))
        self.assertEqual(self.ctl(9210).get('type'), 'list')
        self.assertEqual(self.ctl(9003).find('ondown').text, '9210')
        self.assertEqual(self.ctl(9001).find('ondown').text, '9210')     # PC #133: Down from Back went nowhere
        self.assertIsNone(self.ctl(9211))              # no per-category buttons any more

    def test_the_tab_ids_are_the_shared_pages(self):
        import live_page
        self.assertEqual(live_page.TABLIST, 9210)

    def test_installing_twice_changes_nothing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / 'IOSLive.xml'
            target.parent.mkdir()
            target.write_text(self.page, encoding='utf-8')
            self.assertEqual(livetabs.install(folder), ['IOSLive.xml'])
            self.assertEqual(livetabs.install(folder), [])


class LiveShell(unittest.TestCase):
    """Stage 1 of the Windows Live tab: the Home top bar on the Live page, the page's own controls kept."""
    finished = None

    def setUp(self):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import live_page, portrait
        self.page = next(v for k, v in live_page.files(portrait).items() if k.endswith('IOSLive.xml')).decode('utf-8')
        self.text = liveshell.place(livetabs.place(self.page))
        self.root = ET.fromstring(self.text)

    def ctl(self, ident):
        return next((c for c in self.root.iter('control') if c.get('id') == str(ident)), None)

    def test_the_six_pills_are_there_and_live_is_the_marked_one(self):
        ids = [self.ctl(9301 + n) for n in range(6)]
        self.assertTrue(all(i is not None for i in ids))
        live = self.ctl(liveshell.NAV_LIVE)
        self.assertEqual(live.findtext('onclick'), 'noop')
        self.assertEqual(self.ctl(9301).findtext('onclick'), 'ClearProperty(Portrait.Tab,home)')
        self.assertTrue(all(i.findtext('ondown') == '9210' for i in ids))

    def test_pills_that_open_another_window_close_the_live_page_first(self):
        for ident in range(9301, 9307):
            if ident == liveshell.NAV_LIVE:
                continue
            clicks = [c.text for c in self.ctl(ident).findall('onclick')]
            at = next(n for n, c in enumerate(clicks) if 'ActivateWindow(' in c)
            self.assertEqual(clicks[at - 1], 'Dialog.Close(all,true)', (ident, clicks))

    def test_your_channels_are_seven_squares_with_the_name_and_no_provider_words(self):
        """Board pages-01: 234 square, one every 257, seven, from 72 to 1848; the arrows show the rest."""
        lst = self.ctl(9502)
        item = lst.find('itemlayout')
        self.assertEqual((item.get('width'), lst.findtext('width')), ('257', str(257 * 7)))
        tile = item.find('control')
        self.assertEqual(int(lst.findtext('left')) + int(tile.findtext('left')), 72)
        self.assertEqual(int(lst.findtext('left')) + 6 * 257 + int(tile.findtext('left')) + int(tile.findtext('width')), 1848)
        text = ET.tostring(lst, encoding='unicode')
        self.assertIn('ListItem.Art(thumb)', text)
        self.assertIn('live_ring_square.png', text)
        for word in ('Free', 'Pluto', 'Samsung', 'Tubi', 'Roku'):
            self.assertNotIn(word, text)
        self.assertIn('No channels yet', self.text)
        self.assertIsNotNone(self.ctl(9502 + 2000))
        self.assertIsNotNone(self.ctl(9502 + 3000))

    def test_the_sections_stand_on_the_boards_lines(self):
        """Titles at 350 and 716, pictures at 418 and 784, the next title at 1130 (board pages-01, screen 3)."""
        column = self.ctl(9300)
        top = int(column.findtext('top')) - 150
        shown = [c for c in column.findall('control') if any(k in (c.findtext('visible') or '') for k in ('sec.favs', 'cat.news', 'cat.movies'))]
        lines = []
        for group in shown:
            title = next((c for c in group.findall('control') if c.get('type') == 'label' and '.title)' in (c.findtext('label') or '')), None)
            lst = next((c for c in group.findall('control') if c.get('type') in ('list', 'panel')), None)
            if title is not None:
                lines.append(('title', top + int(title.findtext('top'))))
            if lst is not None:
                lines.append(('picture', top + int(lst.findtext('top')) + int(lst.find('itemlayout/control').findtext('top'))))
            top += int(group.findtext('height'))
        self.assertEqual(lines[:5], [('title', 350), ('picture', 418), ('title', 716), ('picture', 784), ('title', 1130)])

    def test_the_tabs_are_words_of_their_own_width_and_the_chosen_one_has_the_line(self):
        group = self.ctl(9210)
        rows = group.findall('control')
        self.assertEqual([r.findtext('itemgap') for r in rows], ['74', '40'])          # the closer row: when every category is there
        for tight, row in enumerate(rows):
            self.assertEqual((row.findtext('left'), int(row.findtext('top')) - 150), ('72', 210))
            self.assertEqual(row.findtext('onup'), str(liveshell.NAV_LIVE))
            self.assertEqual(row.findall('onright')[-1].text, str(liveshell.SEARCH))
            for n in range(liveshell.TAB_MAX):
                plain, chosen = (self.ctl(liveshell.TAB0 + 40 * tight + k + n) for k in (0, 20))
                self.assertEqual(plain.findtext('width'), 'auto')
                self.assertIn('!String.IsEqual(Window().Property(tab.on),%d)' % n, plain.findtext('visible'))
                self.assertNotIn('!String.IsEqual', chosen.findtext('visible'))
                self.assertIn('live_tab_on.png', chosen.findtext('texturenofocus'))
                self.assertIn(chosen.find('visible').get('allowhiddenfocus'), ('true',))     # it takes the focus in the moment it appears

    def arrows(self, props, filled=(), live=True):
        """Kodi's walk over the finished page (GUIWindow.cpp OnMove): a target that cannot take the focus is passed over and its own arrow counts next. -> press(id, 'up') = the id that has the focus then."""
        import dpad
        if LiveShell.finished is None:      # the build's steps that set arrows
            import column
            import wide
            LiveShell.finished = ET.fromstring(dpad.fix(liveshell.place(livetabs.place(wide.place(column.wrap(self.page)))), 'IOSLive.xml'))
            dpad.ways_back(LiveShell.finished)
        root = LiveShell.finished
        parents = {c: h for h in root.iter() for c in h}
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}

        def true(text):
            text = re.sub(r'String\.IsEmpty\(Window\(\)\.Property\(([\w.]+)\)\)', lambda m: str(not props.get(m[1])), text)
            text = re.sub(r'String\.IsEqual\(Window\(\)\.Property\(([\w.]+)\),(\w+)\)', lambda m: str(props.get(m[1], '') == m[2]), text)
            text = re.sub(r'Integer\.IsGreater\(Container\((\d+)\)\.NumItems,0\)', lambda m: str(m[1] in filled), text)
            text = re.sub(r'Container\(\d+\)\.Has(Next|Previous)', 'False', text)
            text = re.sub(r'Skin\.HasSetting\(([\w.]+)\)', lambda m: str(live and m[1] == 'Portrait.HasLive'), text)
            text = re.sub(r'!?String\.IsEmpty\(Window\(Home\)[^+|]*', 'False', text)
            self.assertNotRegex(text.replace('True', '').replace('False', ''), r'[A-Za-z]', text)
            return eval(text.replace('[', '(').replace(']', ')').replace('!', ' not ').replace('+', ' and ').replace('|', ' or '))      # noqa: S307 - only True, False, not, and, or are left

        def can(node):
            if node.get('type') in ('group', 'grouplist'):
                return any(can(c) for c in node.findall('control')) and shown(node)
            if node.get('type') not in dpad.FOCUSABLE or not shown(node):
                return False
            return node.get('type') not in dpad.LISTS or node.get('id') in filled

        def shown(node):
            while node is not None:
                if any(not true(v.text) for v in node.findall('visible')):
                    return False
                node = parents.get(node)
            return True

        def first(node):
            return next(c.get('id') for c in node.iter('control') if c.get('type') in dpad.FOCUSABLE and can(c))

        def press(ident, way):
            node, been = by[str(ident)], []
            while True:
                source = node
                while way in ('up', 'down') and parents.get(source) is not None and parents[source].get('type') == 'grouplist' and not source.findall('on' + way):      # a tab takes its row's
                    source = parents[source]
                target = next((n.text for n in source.findall('on' + way) if n.text.isdigit() and true(n.get('condition') or 'True')), None)
                if target is None or target in been:
                    return str(ident)
                been.append(target)
                node = by[target]
                if can(node):
                    return first(node)
        return press

    TABS_UP = {'tab.0': 'For You', 'tab.1': 'Local', 'tab.2': 'News', 'tab.3': 'Movies'}

    def test_down_goes_into_the_channels_on_every_tab_and_up_leads_out(self):
        """Laptop tester, 2026-12-31: Down did not reach the channels on Local, News and Sports' Live channels, only For You. The keyboard step's eight targets were all parts of For You."""
        base = dict(self.TABS_UP, state='ok')
        for tab, more, filled, into in (('cat', {'tab.on': '2'}, {'9531'}, '9531'), ('local', {'tab.on': '1', 'sec.localpage': '1'}, {'9530'}, '9530'), ('local', {'tab.on': '1', 'local.empty': 'true'}, (), '9125'),
                                        ('foryou', {'tab.on': '0', 'sec.favs': '1', 'sec.local': 'note'}, {'9502'}, '9502'), ('foryou', {'tab.on': '0', 'sec.favs': '1', 'favs.empty': '1', 'sec.local': 'note'}, (), '9401'),
                                        ('foryou', {'tab.on': '0', 'sec.cont': '1', 'sec.favs': '1', 'sec.local': 'note'}, {'9501', '9502'}, '9501')):
            press = self.arrows(dict(base, tab=tab, **more), filled)
            for start in ('9620', '9621', '9622', '9600', '9303', '9301', '9305', '9003', '9004') if tab != 'foryou' else ('9620', '9601'):
                at = press(start, 'down')
                self.assertEqual(press(at, 'down') if start[1] in '03' and at[:2] == '96' else at, into, (tab, start))
            up = press(into, 'up')
            self.assertEqual((press(up, 'up') if into == '9125' else up)[:2], '96', (tab, into))      # the area button stands between the message and the tabs
            for way in ('left', 'right', 'down'):
                at = press(into, way)
                self.assertTrue(at == into or tab == 'foryou' or (into, way, at) == ('9530', 'right', '9120'), (tab, into, way, at))
        press = self.arrows(dict(base, tab='local', **{'tab.on': '1', 'sec.localpage': '1'}), {'9530'})
        self.assertEqual((press('9120', 'down'), press('9120', 'left'), press('9120', 'up')[:2]), ('9530', '9530', '96'))

    def as_kodi_loads(self, props):
        """The finished page with the links a loaded row really has (GUIControlGroupList.cpp AddControl, 21.3): in its own direction a list REPLACES the links of its children, whatever the page
        says; the last one gets the list's own (conditions too). A group is added to its list before its own children are. -> press(id, way), with can-focus as Kodi has it (a hidden control may,
        when it says allowhiddenfocus)."""
        import copy
        self.arrows(props)
        root = copy.deepcopy(LiveShell.finished)
        by, parents, links = {c.get('id'): c for c in root.iter('control') if c.get('id')}, {c: h for h in root.iter() for c in h}, {}
        own = lambda node, way: [(n.get('condition'), n.text) for n in node.findall('on' + way)]
        here = {'at': None}

        def true(text):
            text = re.sub(r'Control\.HasFocus\((\d+)\)', lambda m: str(here['at'] == m[1]), text)
            text = re.sub(r'String\.IsEmpty\(Window\(\)\.Property\(([\w.]+)\)\)', lambda m: str(not props.get(m[1])), text)
            text = re.sub(r'String\.IsEqual\(Window\(\)\.Property\(([\w.]+)\),(\w+)\)', lambda m: str(props.get(m[1], '') == m[2]), text)
            self.assertNotRegex(text.replace('True', '').replace('False', ''), r'[A-Za-z]', text)
            return eval(text.replace('[', '(').replace(']', ')').replace('!', ' not ').replace('+', ' and ').replace('|', ' or '))      # noqa: S307 - only True, False, not, and, or are left

        def load(row):
            children = row.findall('control')
            for n, child in enumerate(children):
                before, after = children[n - 1] if n else None, list(links.get((row, 'right'), own(row, 'right')))
                left = [(None, before.get('id'))] if before is not None else list(links.get((row, 'left'), own(row, 'left')))
                if before is not None:
                    links[(before, 'right')] = [(None, child.get('id'))]
                links[(child, 'left')], links[(child, 'right')] = left, after
                if child.get('type') == 'grouplist':
                    load(child)
            to = next((int(text) if (text or '').isdigit() else 0 for _condition, text in own(row, 'left')), None)
            if len(children) > 1 and row not in nested and (to is None or to == int(row.get('id') or 0)):
                links[(children[0], 'left')] = [(None, children[-1].get('id'))]      # no way of its own, or 'noop' in a row without a number (0 is 0 then): it goes round
        rows = by['9210'].findall('control')
        nested = [c for r in rows for c in r.findall('control')]
        for row in rows:
            load(row)

        def shown(node):
            return all(true(v.text) for v in node.findall('visible')) and (parents.get(node) is None or shown(parents[node]))

        def can(node):
            if node.get('type') in ('group', 'grouplist'):
                return shown(node) and any(can(c) for c in node.findall('control'))
            return node.get('type') == 'button' and (shown(node) or any(true(v.get('allowhiddenfocus', 'false').title() if v.get('allowhiddenfocus') in ('true', None) else v.get('allowhiddenfocus'))
                                                                        for v in node.findall('visible')))

        def press(ident, way):
            here['at'], node, been = ident, by[ident], [ident]
            while True:
                target = next((text for condition, text in links.get((node, way), own(node, way)) if (text or '').isdigit() and true(condition or 'True')), None)
                if target is None or target in been:
                    return ident
                been.append(target)
                node = by[target]
                if can(node):
                    return next(c.get('id') for c in node.iter('control') if c.get('type') == 'button' and can(c))
        return press

    def test_one_press_from_tab_to_tab_both_ways_whichever_is_chosen(self):
        """Laptop tester, 2026-12-31: 9600 > 9620 > 9601 > 9621 ... the marker stood on each tab's hidden twin, unseen, and every tab took two presses; the empty places after the last tab too."""
        for tight in (0, 40):
            for count in (3, 7, liveshell.TAB_MAX):
                for on in range(count):
                    props = dict({'tab.%d' % n: 'Tab %d' % n for n in range(count)}, state='ok', tab='cat', **{'tab.on': str(on), 'tabs.tight': '1' if tight else ''})
                    press = self.as_kodi_loads(props)
                    row = [str(liveshell.TAB0 + tight + (20 if n == on else 0) + n) for n in range(count)]      # what is drawn
                    self.assertEqual([press(a, 'right') for a in row], row[1:] + [str(liveshell.SEARCH)], (tight, count, on))
                    self.assertEqual([press(a, 'left') for a in row], row[:1] + row[:-1], (tight, count, on))

    def test_a_grey_word_keeps_the_focus_when_it_is_pressed_but_cannot_be_reached_while_hidden(self):
        """The row is entered at its first word that can have the focus: on For You that was the grey twin nobody sees. Without any leave to be hidden the marker went to the Live pill in the
        moment between the press and the chosen look (real keys, 2026-12-31)."""
        for tight in (0, 40):
            for n in range(liveshell.TAB_MAX):
                self.assertEqual(self.ctl(liveshell.TAB0 + tight + n).find('visible').get('allowhiddenfocus'), 'Control.HasFocus(%d)' % (liveshell.TAB0 + tight + n))
                self.assertEqual(self.ctl(liveshell.TAB0 + tight + 20 + n).find('visible').get('allowhiddenfocus'), 'true')

    def test_sports_live_channels_has_no_tabs_and_still_opens_downwards(self):
        for live, pill in ((True, '9303'), (False, '9301')):
            press = self.arrows({'state': 'ok', 'tab': 'cat', 'solo': 'true'}, {'9531'}, live)
            self.assertEqual((press('9303', 'down'), press('9003', 'down'), press('9531', 'up')), ('9531', '9531', pill))
        press = self.arrows({'state': 'none', 'tab': 'cat', 'solo': 'true'})
        self.assertEqual((press('9303', 'down'), press('9108', 'up')), ('9108', '9303'))

    def test_back_on_another_tab_puts_the_focus_on_for_you_not_in_the_hidden_list(self):
        """Real keys, 2026-12-31: after Back from Local the hidden list still had the focus, so Enter would have started a channel nobody sees."""
        for ident in [liveshell.TAB0 + n for n in (0, 1, 21, 29, 40, 62)] + [9120, 9125, 9530, 9531]:
            backs = self.ctl(ident).findall('onback')
            self.assertEqual([b.text for b in backs], [str(liveshell.TO_FOR_YOU)], ident)
            for back in backs:
                for part in ('!String.IsEqual(Window().Property(tab),foryou)', 'String.IsEmpty(Window().Property(solo))'):      # there Back closes the page
                    self.assertIn(part, back.get('condition'))
        helper = self.ctl(liveshell.TO_FOR_YOU)      # a key's way does not lead into a hidden group, a command does
        self.assertEqual([(f.get('condition')[:1], f.text) for f in helper.findall('onfocus')], [('!', 'SetFocus(%d)' % (liveshell.TAB0 + 60)), ('S', 'SetFocus(%d)' % (liveshell.TAB0 + 20))])
        self.assertEqual((helper.findtext('visible'), helper.find('visible').get('allowhiddenfocus')), ('false', 'true'))
        self.assertNotIn(helper, list(self.ctl(liveshell.TABS).iter('control')))      # in the row's group it would let Down stop there where there are no tabs
        for word in (20, 60):
            self.assertEqual(self.ctl(liveshell.TAB0 + word).find('visible').get('allowhiddenfocus'), 'true')

    def test_an_empty_or_loading_page_keeps_the_focus_and_a_message_is_reached(self):
        for props, filled in (({'tab': 'foryou'}, ()), ({'state': 'ok', 'tab': 'cat', 'solo': 'true'}, ())):      # still loading; a list with nothing in it
            self.assertEqual(self.arrows(props, filled)('9303', 'down'), '9303')
        self.assertEqual(self.arrows(dict(self.TABS_UP, state='ok', tab='cat', **{'tab.on': '2'}))('9622', 'down'), '9622')
        for state, button in (('empty', '9109'), ('none', '9108'), ('error', '9106')):
            press = self.arrows({'state': state, 'tab': 'foryou'})
            self.assertEqual((press('9303', 'down'), press(button, 'up'), press(button, 'left'), press(button, 'right')), (button, '9303', button, button), state)
        self.assertEqual((press('9106', 'down'), press('9107', 'up'), press('9107', 'down')), ('9107', '9106', '9107'))

    def test_messages_stand_in_the_middle_and_on_the_page(self):
        for ident in (9106, 9108, 9109):
            holder = next(h for h in self.root.iter() if self.ctl(ident) in list(h))
            self.assertEqual(int(holder.findtext('left')) * 2 + int(holder.findtext('width')), 1920)
            self.assertLess(int(holder.findtext('top')) - 150 + int(holder.findtext('height')), 1080)
        self.assertLess(int(self.ctl(9107).findtext('top')) - 150 + int(self.ctl(9107).findtext('height')), 1080)

    def test_a_long_list_ends_at_the_foot_of_the_screen(self):
        for ident in (9530, 9531):
            self.assertIsNone(self.ctl(ident).find('height'))
            self.assertEqual(self.ctl(ident).findtext('bottom'), '0')

    def test_search_icon_sits_beside_edit_and_is_reachable_by_key(self):
        icon = self.ctl(liveshell.SEARCH)
        self.assertIsNotNone(icon)
        self.assertEqual(icon.findtext('onleft'), str(liveshell.TABS))
        self.assertEqual(icon.findtext('onright'), '9003')
        self.assertEqual(self.ctl(9003).findtext('onleft'), str(liveshell.SEARCH))
        self.assertEqual(self.ctl(liveshell.TABS).find('control').findall('onright')[-1].text, str(liveshell.SEARCH))
        self.assertIn('icons/search.png', self.text)

    def test_category_blocks_are_four_across_the_wide_page(self):
        for ident in list(range(9510, 9517)) + [9531]:
            lst = self.ctl(ident)
            layout = lst.find('itemlayout')
            self.assertEqual((layout.get('width'), lst.findtext('width')), ('450', '1800'))
            picture = layout.find('control')
            self.assertEqual((picture.findtext('width'), picture.findtext('height')), ('426', '240'))
            self.assertEqual((int(lst.findtext('left')) + int(picture.findtext('left')), int(lst.findtext('left')) + 3 * 450 + int(picture.findtext('left')) + 426), (72, 1848))
            self.assertIn('ListItem.Property(under)', ET.tostring(layout, encoding='unicode'))

    def test_pills_move_sideways_by_key_and_reach_the_rings(self):
        drawn = [9301, 9302, 9303, 9307, 9304, 9305, 9306]      # Sports is drawn right after Live; its id is the new one
        for n, ident in enumerate(drawn):
            pill = self.ctl(ident)
            if n:
                self.assertEqual(pill.findtext('onleft'), str(drawn[n - 1]))
            if n < len(drawn) - 1:
                self.assertEqual(pill.findtext('onright'), str(drawn[n + 1]))

    def test_local_rows_use_the_wide_page(self):
        for ident in (9503, 9504, 9505):
            layout = self.ctl(ident).find('itemlayout')
            self.assertEqual(layout.get('width'), str(972 + 1776 - 972))
            lefts = [int(c.findtext('left') or 0) for c in layout.iter('control')]
            self.assertTrue(any(left > 1700 for left in lefts))          # the chevron is at the far edge

    def test_quick_switch_list_sits_beside_the_card_and_is_reachable(self):
        quick = self.ctl(liveshell.QUICK)
        self.assertIsNotNone(quick)
        self.assertEqual(quick.findtext('onleft'), '9501')
        self.assertEqual(self.ctl(9501).findtext('onright'), str(liveshell.QUICK))
        self.assertGreaterEqual(int(quick.findtext('left')), 72 + liveshell.CARD_W)
        self.assertLessEqual(int(quick.findtext('left')) + int(quick.findtext('width')), 1920 - 72)
        self.assertEqual(self.text.count('id="%d"' % liveshell.QUICK), 1)

    def test_the_pages_own_controls_and_ids_are_kept(self):
        for ident in (9003, 9210, 9300):
            self.assertIsNotNone(self.ctl(ident), ident)
        self.assertEqual(self.ctl(9003).findtext('onleft'), str(liveshell.SEARCH))

    def test_nothing_can_stop_where_the_back_arrow_was(self):
        """Sir, 2026-12-27: a white ring lay loose over the title, round the invisible old Back button."""
        self.assertIsNone(self.ctl(9001))
        self.assertNotIn('9001', [(n.text or '').strip() for n in self.root.iter() if n.tag in ('onup', 'ondown', 'onleft', 'onright', 'defaultcontrol')])
        self.assertNotIn('SetFocus(9001', self.text)
        self.assertEqual(self.root.findtext('defaultcontrol'), str(liveshell.NAV_LIVE))
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / 'IOSLive.xml'
            target.parent.mkdir()
            target.write_text(self.text, encoding='utf-8')
            import dpad
            from unittest.mock import patch
            with patch.object(dpad, 'windows', lambda skin: (target.parent, ['IOSLive.xml'])):
                dpad.install(folder)      # it adds a Back button to a page that has none: not here
                self.assertNotIn('id="9001"', target.read_text(encoding='utf-8'))
                built = ET.fromstring(target.read_bytes())
                ringed = {m[1] for c in built.iter('control') if c.get('type') == 'image' and re.search(r'focus(out)?_\d+\.png', c.findtext('texture') or '')
                          for m in [re.search(r'HasFocus\((\d+)\)', c.findtext('visible') or '')] if m}
                for holder in built.iter():      # a ring goes round something that is drawn: words or a picture, on the button or beside it
                    for button in holder.findall('control'):
                        if button.get('type') != 'button' or button.get('id') not in ringed:
                            continue
                        own = any((button.findtext(t) or '').strip() for t in ('label', 'texturefocus', 'texturenofocus'))
                        beside = any((c.findtext('label') or c.findtext('texture') or '').strip() and not re.search(r'focus(out)?_\d+\.png', c.findtext('texture') or '')
                                     for c in holder.findall('control') if c is not button)
                        self.assertTrue(own or beside, button.get('id'))
                self.assertEqual(dpad.problems(folder), [])

    def test_edit_sits_on_the_tab_row(self):
        edit = next(h for h in self.root.iter() if self.ctl(9003) in list(h))
        self.assertEqual((edit.findtext('left'), edit.findtext('top')), (str(1920 - 72 - 250), '217'))
        self.assertEqual(self.ctl(9210).find('control').findtext('width'), str(1920 - 144 - 250 - 24))
        self.assertFalse([c for c in edit.findall('control') if c.get('type') == 'image' and 'search.png' not in (c.findtext('texture') or '')])       # Edit is a plain blue word (the search icon beside it is the one picture)
        word = next(c for c in edit.findall('control') if c.get('type') == 'label')
        self.assertEqual((word.findtext('label'), word.findtext('align')), ('Edit', 'right'))

    def test_installing_twice_changes_nothing_and_needs_the_edit_pill_first(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / '1080i' / 'IOSLive.xml'
            target.parent.mkdir()
            target.write_text(self.page, encoding='utf-8')
            with self.assertRaises(ValueError):
                liveshell.install(folder)
            livetabs.install(folder)
            self.assertEqual(liveshell.install(folder), ['IOSLive.xml'])
            self.assertEqual(liveshell.install(folder), [])


class HomeRowsNavigate(unittest.TestCase):
    def test_every_row_list_sits_in_a_group_so_up_and_down_work(self):
        """Rig, 2026-12-10: a row list placed straight in the column's grouplist swallowed Up and Down. Each title and row is one group."""
        spec = importlib.util.spec_from_file_location('windows_home_rows', ROOT / 'migration/windows/ui/home.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        root = ET.fromstring(module.home_xml(fixture=True))
        columns = [c for c in root.iter('control') if c.get('type') == 'grouplist' and c.get('id') in ('9000', '9010', '9020')]
        self.assertEqual(len(columns), 3)
        for column in columns:
            direct = [c for c in column if c.tag == 'control' and c.get('type') in ('list', 'fixedlist', 'wraplist', 'panel')]
            self.assertEqual(direct, [], column.get('id'))
            rows = [c for c in column.iter('control') if c.get('type') == 'list' and (c.get('id') or '0')[-3:] != '000']
            self.assertTrue(rows, column.get('id'))


    def test_an_empty_row_takes_no_room_in_the_column(self):
        """Owner PC 2026-12-11 (Windows): rows 5001-5003 had no items and 5004 had 21, yet nothing showed under the hero. The row's group kept its height
        in the column while only its title and list hid. The group itself must hide with its row, and still count as shown while the row loads."""
        spec = importlib.util.spec_from_file_location('windows_home_empty_rows', ROOT / 'migration/windows/ui/home.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        root = ET.fromstring(module.home_xml(fixture=True))
        checked = 0
        for column in (c for c in root.iter('control') if c.get('type') == 'grouplist' and c.get('id') in ('9000', '9010', '9020')):
            for group in column:
                rows = [c for c in group.iter('control') if c.get('type') == 'list' and (c.get('id') or '0')[-3:] != '000']
                if group.get('type') != 'group' or not rows:continue
                row_id = rows[0].get('id')
                shown = group.find('visible')
                self.assertIsNotNone(shown, row_id)
                self.assertEqual(shown.get('allowhiddenfocus'), 'true', row_id)
                self.assertTrue(shown.text.startswith('Integer.IsGreater(Container(%s).NumItems,0) | Container(%s).IsUpdating' % (row_id, row_id)), row_id)   # a Movies or TV row adds its open-tab term
                checked += 1
        self.assertGreater(checked, 3)


class MovieClickSkipsTitlePage(unittest.TestCase):
    """Owner 2026-12-11: a movie click shows "How would you like to get it?" (stream or download), never the title page; only shows keep the title page."""
    def load(self, name):
        spec = importlib.util.spec_from_file_location('windows_' + name, ROOT / ('migration/windows/ui/%s.py' % name))
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_every_home_row_plays_a_movie_opens_a_show_and_plays_an_episode(self):
        root = ET.fromstring(self.load('home').home_xml(fixture=True))
        checked = 0
        for node in root.iter('control'):
            if node.get('type') != 'list' or (node.get('id') or '0')[-3:] == '000':continue
            ident = node.get('id')
            clicks = {c.get('condition'): c.text for c in node.findall('onclick')}
            item = 'Container(%s).ListItem' % ident
            other = '!String.IsEqual({0}.DBType,movie) + !String.IsEqual({0}.DBType,tvshow) + !String.IsEqual({0}.DBType,episode) + '.format(item)
            self.assertEqual(clicks, {
                'String.IsEqual(%s.DBType,movie)' % item: 'PlayMedia($ESCINFO[%s.FileNameAndPath])' % item,
                'String.IsEqual(%s.DBType,tvshow)' % item: 'ActivateWindow(Videos,$ESCINFO[%s.FolderPath],return)' % item,
                'String.IsEqual(%s.DBType,episode)' % item: 'PlayMedia($ESCINFO[%s.FileNameAndPath])' % item,
                other + item + '.IsFolder': 'ActivateWindow(Videos,$ESCINFO[%s.FolderPath],return)' % item,
                other + '!' + item + '.IsFolder': 'PlayMedia($ESCINFO[%s.FileNameAndPath])' % item}, ident)
            checked += 1
        self.assertGreater(checked, 5)

    def test_the_title_page_stays_reachable_for_a_movie_through_details(self):
        """The right-click / long-press menu has a "Details" item (owner screenshot, 2026-12-11): it opens this page, so the page must not close itself."""
        root = ET.fromstring(self.load('title').info_xml())
        self.assertEqual(root.findall('onload'), [])


class TextEntryHasNoOnScreenKeys(unittest.TestCase):
    """Owner 2026-12-11: no over-screen keyboard anywhere; typing uses the PC keyboard. Kodi's keyboard dialog takes typing itself, so it only has to stop drawing keys."""
    def load(self):
        spec = importlib.util.spec_from_file_location('windows_keyboard_ui', ROOT / 'migration/windows/ui/keyboard.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_the_dialog_is_a_text_box_with_done_and_cancel_only(self):
        module = self.load()
        root = ET.fromstring(module.window())
        self.assertEqual(root.get('type'), 'dialog')
        self.assertEqual(root.findtext('defaultcontrol'), '300')            # Enter lands on Done; Esc cancels
        ids = {(c.get('type'), c.get('id')) for c in root.iter('control') if c.get('id')}
        self.assertEqual(ids, {('label', '311'), ('edit', '312'), ('button', '300'), ('button', '301')})
        text = module.window()
        for key in ('Shift', 'Caps', 'Symbols', 'QWERTY', 'Space'):
            self.assertNotIn(key, text)
        # the hint is on its own line above the buttons and wide enough for its words (the first build cut it off beside Cancel)
        hint = [n for n in root.iter('control') if n.findtext('label') == module.HINT][0]
        buttons_top = min(int(n.findtext('top')) for n in root.iter('control') if n.get('type') == 'button')
        self.assertLessEqual(int(hint.findtext('top')) + int(hint.findtext('height')), buttons_top)
        self.assertGreaterEqual(int(hint.findtext('width')), len(module.HINT) * 14)

    def test_install_replaces_the_dialog_keeps_a_backup_and_names_the_search_boxes(self):
        module = self.load()
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            (skin / '1080i/DialogKeyboard.xml').write_text('<window><include>DialogKeyboard</include></window>')
            (skin / '1080i/Includes_Search.xml').write_text('<includes><include name="x"><control type="edit" id="3000"><left>40</left></control></include></includes>')
            (skin / '1080i/IOSSettingsSearch.xml').write_text('<window><controls><control type="edit" id="9161"><hinttext>Search</hinttext></control></controls></window>')
            first = module.install(skin)
            self.assertEqual(sorted(first), ['DialogKeyboard.xml', 'IOSSettingsSearch.xml', 'Includes_Search.xml'])
            self.assertIn('<include>DialogKeyboard</include>', (skin / module.BACKUP).read_text())   # the original is kept
            self.assertEqual(module.install(skin), [])                                               # a second run changes nothing
            for name, ident, heading in module.SEARCH_EDITS:
                edit = [c for c in ET.parse(skin / '1080i' / name).getroot().iter('control') if c.get('id') == ident][0]
                self.assertEqual(edit.findtext('heading'), heading)


class FocusFollowsTheRow(unittest.TestCase):
    """PC agent 2026-12-11: a stale white rim stayed on the previous row's poster. Kodi draws the selected item of an unfocused row in the focused layout,
    so the rim, and the card wash, must show only while that row's list has focus."""
    def load(self):
        spec = importlib.util.spec_from_file_location('windows_home_focus', ROOT / 'migration/windows/ui/home.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_the_rim_shows_only_while_the_row_has_focus_and_the_plain_poster_otherwise(self):
        focused = self.load().poster(True, 5004)
        mark = 'Control.HasFocus(5004) | [Window.IsVisible(contextmenu) + String.IsEqual(Window(Home).Property(Portrait.MenuRow),5004)]'
        self.assertEqual(focused.count('<visible>%s</visible>' % mark), 1)       # the white ring: focus, or the long-press menu open over this row
        self.assertEqual(focused.count('ListItem.Art(poster)'), 1)                 # one picture, the same size with and without the ring
        self.assertNotIn('HasFocus', self.load().poster(False, 5004))                         # the idle layout needs no condition

    def test_every_home_row_binds_its_own_list_id_to_its_focus_look(self):
        root = ET.fromstring(self.load().home_xml(fixture=True))
        checked = 0
        for node in root.iter('control'):
            if node.get('type') != 'list' or (node.get('id') or '0')[-3:] == '000':continue
            focused = node.find('focusedlayout')
            self.assertIn('Control.HasFocus(%s)' % node.get('id'), ET.tostring(focused, encoding='unicode'), node.get('id'))
            checked += 1
        self.assertGreater(checked, 5)


class TitleRowsNavigate(unittest.TestCase):
    def test_play_and_episodes_reach_the_first_row_and_rows_chain_both_ways(self):
        spec = importlib.util.spec_from_file_location('windows_title_nav', ROOT / 'migration/windows/ui/title.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        root = ET.fromstring(module.info_xml())
        by_id = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        first = by_id['5101']
        for button in ('8', '9010'):
            downs = [n.text for n in by_id[button].findall('ondown')]
            self.assertIn('5101', downs, button)
        self.assertEqual([n.text for n in first.findall('onup')][-1], '8')
        self.assertIn('9010', [n.text for n in first.findall('onup')])
        second = by_id['5102']
        self.assertEqual([n.text for n in second.findall('onup')][0], '5101')
        self.assertIn('5102', [n.text for n in first.findall('ondown')])


def _phone_home():
    def hub(group, base, kind):
        rows = ''.join('<control type="label" id="%d"><label>Row %d  [COLOR 99EBEBF5]›[/COLOR]</label></control>'
                       '<control type="list" id="%d"><itemlayout width="%d"/><content target="videos">src%d</content></control>'
                       % (base + 501 + n, n, base + 1 + n, 666 if n == 0 else 326, n) for n in range(4))
        return ('<control type="group" id="%d"><control type="list" id="%d"><itemlayout width="1080"/><content target="videos">hero%d</content></control>%s</control>'
                % (group, base, base, rows))
    return '<window><controls>%s%s%s</controls></window>' % (hub(3900, 4000, 'h'), hub(13900, 14000, 'm'), hub(23900, 24000, 't'))


class PhoneHubs(unittest.TestCase):
    def test_every_phone_row_is_taken_with_its_title_source_and_shape(self):
        hubs = ui.parse_hubs(_phone_home())
        self.assertEqual(set(hubs), {'home', 'movies', 'tv'})
        rows = hubs['movies']['rows']
        self.assertEqual([r[0] for r in rows], ['Row 0', 'Row 1', 'Row 2', 'Row 3'])
        self.assertEqual(rows[0][3], 'card')
        self.assertEqual(rows[1][3], 'poster')
        self.assertEqual(hubs['tv']['hero'], ('videos', 'hero24000'))

    def test_trakt_only_rows_are_left_out_until_trakt_is_signed_in(self):
        self.assertTrue(ui.needs_trakt('plugin://plugin.video.themoviedb.helper?info=trakt_recommendations&type=movie'))
        variables = '<variable name="Portrait_Cache_Row_home_9"><value>plugin://x/?info=trakt_becauseyouwatched&amp;a=1</value></variable>'
        self.assertTrue(ui.needs_trakt('$VAR[Portrait_Cache_Row_home_9]', variables))
        self.assertFalse(ui.needs_trakt('$VAR[Portrait_Cache_Row_home_1]', variables))
        self.assertFalse(ui.needs_trakt('plugin://x/?info=popular'))

    def test_a_page_without_all_three_hubs_is_not_used(self):
        self.assertIsNone(ui.parse_hubs('<window><controls/></window>'))

    def test_movies_and_tv_show_every_row_and_skip_empty_ones(self):
        xml = ui.home_xml(hubs=ui.parse_hubs(_phone_home()))
        root = ET.fromstring(xml)
        ids = [n.get('id') for n in root.iter('control') if n.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for expected in ('4001', '5001', '5004', '14001', '15004', '24001', '25004'):
            self.assertIn(expected, ids)
        row = [n for n in root.iter('control') if n.get('id') == '15002'][0]
        conditions = [d.get('condition') for d in row.findall('ondown')]
        self.assertIn('Integer.IsGreater(Container(15003).NumItems,0)', conditions)
        self.assertEqual(row.findall('ondown')[-1].text, '15002')      # the last choice is the row itself: Down never wraps round to the hero (PC #102)
        first = [n for n in root.iter('control') if n.get('id') == '15001'][0]
        ups = first.findall('onup')
        self.assertEqual((ups[-3].get('condition'), ups[-3].text), ('Integer.IsGreater(Container(14000).NumItems,0)', '14001'))   # the hero's Play button when the hero has items
        self.assertEqual((ups[-2].get('condition'), ups[-2].text), ('String.IsEmpty(Window(Home).Property(Windows.WheelNow))', '102'))   # else the arrow key goes to the Movies tab (owner 2026-12-22), but not for a wheel notch
        self.assertEqual((ups[-1].get('condition'), ups[-1].text), (None, '15001'))                                                # else it stays on the row: Up never reaches the tab bar from the page (the wheel is Up) and never dead-ends on a hidden button

    def test_down_from_a_tab_reaches_a_loaded_row_while_the_big_play_button_is_still_loading(self):
        """Right after a start the ring is on the Home tab: the hero's Play is hidden until its list arrives, so Down had nowhere to go."""
        root = ET.fromstring(ui.home_xml())
        tab = next(n for n in root.iter('control') if n.get('id') == '101')
        downs = [(d.get('condition') or '', d.text) for d in tab.findall('ondown')]
        early = [(when, row) for when, row in downs if '!Integer.IsGreater(Container(4000).NumItems,0)' in when]
        self.assertTrue(early and early[0][1] == '5001')
        self.assertTrue(early[0][0].endswith(' + Integer.IsGreater(Container(5001).NumItems,0)'))
        self.assertIn('!Integer.IsGreater(Container(5001).NumItems,0)', early[1][0])          # the second only while the first is empty: one target at a time
        self.assertLess(downs.index(early[-1]), downs.index(next(d for d in downs if d[1] == '4001')))

    def test_arrow_key_up_from_the_hero_reaches_the_tab_but_a_wheel_notch_does_not(self):
        root = ET.fromstring(ui.home_xml())
        for hero, tab in (('4001', '101'), ('4002', '101'), ('14001', '102'), ('14002', '102'), ('24001', '104'), ('24002', '104')):
            node = [n for n in root.iter('control') if n.get('id') == hero][0]
            ups = node.findall('onup')
            self.assertEqual([(u.get('condition'), u.text) for u in ups][-2:],
                             [('String.IsEmpty(Window(Home).Property(Windows.WheelNow))', tab), (None, hero)], hero)
        feel = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/input_feel.py').read_text(encoding='utf-8')
        self.assertIn("WHEEL_NOW = 'Windows.WheelNow'", feel)
        self.assertGreaterEqual(feel.count('wheel_now()'), 2)      # a wheel notch and a touch swipe both mark the next Up as not a key

    def test_tab_buttons_switch_the_hub_like_the_phone(self):
        xml = ui.home_xml()
        self.assertIn('SetProperty(Portrait.Tab,movies,home)', xml)
        self.assertIn('SetProperty(Portrait.Tab,tv,home)', xml)
        self.assertIn('ClearProperty(Portrait.Tab,home)', xml)


class ExitCard(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(exitcard.window().split('?>', 1)[1])

    def test_ids_unique_and_navigation_resolves(self):
        ids = [n.get('id') for n in self.root.iter('control') if n.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(map(int, ids)), set(exitcard.IDS))
        for node in self.root.iter('control'):
            for tag in ('onup', 'ondown'):
                if node.findtext(tag):
                    self.assertIn(int(node.findtext(tag)), exitcard.IDS)

    def test_primary_first_and_destructive_has_cancel(self):
        self.assertEqual(self.root.findtext('defaultcontrol'), str(exitcard.IDLE[0]))
        text = exitcard.window()
        for word in ('Close', 'Restart', 'Quit Kodi', 'Cancel', 'Keep Kodi open', 'anyway', 'This takes a few seconds'):
            self.assertIn(word, text)

    def test_cards_are_pop_ups_not_pages(self):
        for group in self.root.find('controls'):
            if group.tag == 'control' and group.get('type') == 'group':
                self.assertEqual(group.findtext('width'), '800')
                self.assertEqual(group.findtext('centerleft'), '50%')

    def test_every_action_has_a_button(self):
        self.assertEqual(set(exitcard.ACTIONS), set(exitcard.IDS) - set())

    def test_install_is_idempotent(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / '1080i').mkdir()
            self.assertEqual(exitcard.install(d), ['IOSExit.xml'])
            self.assertEqual(exitcard.install(d), [])


class ExitDecisions(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('exit_page', ROOT / 'migration/windows/service.kodi.windows.bootstrap/exit_page.py')
        self.page = importlib.util.module_from_spec(spec);spec.loader.exec_module(self.page)

    def test_close_and_cancel_never_ask(self):
        self.assertEqual(self.page.decide('close', 'ask', '', 3), ('closing', 'Minimize', ''))
        self.assertEqual(self.page.decide('cancel', 'ask', '', 3), ('closing', '', ''))

    def test_quit_and_restart_ask_only_while_transfers_run(self):
        self.assertEqual(self.page.decide('quit', 'ask', '', 0), ('closing', 'Quit', 'Quit'))
        self.assertEqual(self.page.decide('restart', 'ask', '', 0), ('restarting', 'RestartApp', 'Restart'))
        self.assertEqual(self.page.decide('quit', 'ask', '', 2), ('confirm', '', 'Quit'))
        self.assertEqual(self.page.decide('confirm', 'confirm', 'Restart', 2), ('restarting', 'RestartApp', 'Restart'))
        self.assertEqual(self.page.decide('keep', 'confirm', 'Quit', 2), ('ask', '', ''))

    def test_every_button_id_matches_the_card(self):
        self.assertEqual(self.page.ACTIONS, exitcard.ACTIONS)


class HeaderInTheMiddle(unittest.TestCase):
    def test_the_pill_and_its_tabs_share_the_middle_of_the_screen_for_every_set_of_tabs(self):
        """Sir, 2026-12-27, with a photo: "home bar needs to be properly centered not moved over"."""
        for xml in (ui.home_xml(True), '<g>%s</g>' % ui.top_nav('library', 5000)):
            root = ET.fromstring(xml)
            pills = [c for c in root.iter('control') if c.get('type') == 'image' and c.findtext('top') == '18' and c.findtext('height') == '88']
            self.assertEqual(len(pills), 16)
            self.assertEqual(sorted({int(c.findtext('width')) for c in pills}), [494, 648, 802, 956, 1110][-len({c.findtext('width') for c in pills}):])
            bell = header.RIGHT - header.SIZE - 2 * header.STEP
            for pill in pills:
                left, width = int(pill.findtext('left')), int(pill.findtext('width'))
                self.assertEqual(2 * left + width, 1920)
                self.assertTrue(left >= 405 and left + width <= bell - 8, (left, width))      # clear of the page titles and of the bell
            rows = [c for c in root.iter('control') if c.get('type') == 'grouplist' and c.findtext('align') == 'center' and c.findtext('top') == '26']
            self.assertEqual([(c.findtext('left'), c.findtext('width')) for c in rows], [('0', '1920')])


class WholeCards(unittest.TestCase):
    """Board pages-01 (approved by Sir 2026-12-26): nothing under the drag bar."""
    def rows(self):
        root = ET.fromstring(ui.home_xml(True))
        return root, [c for c in root.iter('control') if c.get('type') == 'list' and (c.get('id') or '0')[-3:] != '000']

    def test_every_row_shows_whole_cards_between_72_and_1848(self):
        for row in self.rows()[1]:
            step, width, left = int(row.find('itemlayout').get('width')), int(row.findtext('width')), int(row.findtext('left'))
            w, h, want, count, pad, _ = ui.LOOK[step == 360]
            self.assertEqual((step, width % step, width // step), (want, 0, count), row.get('id'))
            self.assertEqual((left + pad, left + pad + (count - 1) * step + w), (72, 1848))
            self.assertLessEqual(left + width, 1865)
            for layout in ('itemlayout', 'focusedlayout'):                 # the ring and the words lie wholly inside the item: a list cuts off the rest
                for part in row.find(layout).iter('control'):
                    if part.findtext('width'):
                        x, y = int(part.findtext('left')), int(part.findtext('top'))
                        self.assertTrue(0 <= x and x + int(part.findtext('width')) <= step, (row.get('id'), x))
                        self.assertTrue(0 <= y and y + int(part.findtext('height')) <= int(row.findtext('height')), (row.get('id'), y))

    def test_ids_are_used_once(self):
        ids = [c.get('id') for c in self.rows()[0].iter('control') if c.get('id')]
        self.assertEqual(sorted(i for i in set(ids) if ids.count(i) > 1), [])

    def test_the_arrows_move_a_full_row_and_go_when_everything_fits(self):
        root, rows = self.rows()
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        for row in rows:
            n = int(row.get('id'))
            for number, ready, command in ((n + 2000, 'HasPrevious', 'pageup'), (n + 3000, 'HasNext', 'pagedown')):
                button = by[str(number)]
                self.assertEqual(button.findtext('enable'), 'Container(%d).%s' % (n, ready))
                self.assertEqual([c.text for c in button.findall('onclick')], ['SetFocus(%d)' % n, 'Action(%s)' % command])
        text = ui.arrows(5004)
        self.assertIn('[Container(5004).HasNext | Container(5004).HasPrevious]', text)

    def test_a_name_in_continue_watching_opens_the_page_and_never_plays(self):
        root, rows = self.rows()
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        wide = [r for r in rows if r.find('itemlayout').get('width') == '360']
        self.assertTrue(wide)
        for row in wide:
            n = int(row.get('id'))
            for slot in range(5):
                button = by[str(n + 1000 + 100 * slot)]
                clicks = [c.text for c in button.findall('onclick')]
                self.assertEqual(clicks, ['ActivateWindow(Videos,$ESCINFO[Container(%d).ListItemPosition(%d).Property(KodiIOS.ShowPath)],return)' % (n, slot), 'SetFocus(%d,%d)' % (n, slot), 'Action(Info)'])
                picture = 58 + 10 + 189
                self.assertGreater(int(button.findtext('top')), picture)

    def test_the_keys_reach_a_name_and_the_wheel_never_stops_on_it(self):
        """Sir, 2026-12-27: "THIS part doesnt select via d pad it like gets skipped"."""
        root, rows = self.rows()
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        for row in [r for r in rows if r.find('itemlayout').get('width') == '360']:
            n = int(row.get('id'))
            keys = [(e.get('condition'), e.text) for e in row.findall('ondown')][:5]
            self.assertEqual(keys, [('%s + Integer.IsEqual(Container(%d).Position,%d)' % (ui.WHEEL_NOW, n, slot), str(n + 1000 + 100 * slot)) for slot in range(5)])
            past = [e.text for e in row.findall('ondown')][5:]      # what a wheel does: down the page, never to a name
            for slot in range(5):
                number = n + 1000 + 100 * slot
                button = by[str(number)]
                up = button.findall('onup')[0]
                self.assertEqual((up.get('condition'), up.text), (ui.WHEEL_NOW, str(n)))      # Up: the same picture
                self.assertEqual([x.text for x in button.findall('onup')][1:], [x.text for x in row.findall('onup')])
                down = [x.text for x in button.findall('ondown')]
                self.assertEqual([d for d in down if d != str(number)], past)
                self.assertNotIn(str(number), [x.text for x in row.findall('onup')])
            step = lambda slot, tag: [x.text for x in by[str(n + 1000 + 100 * slot)].findall(tag)]
            self.assertEqual(step(2, 'onleft'), ['SetFocus(%d,1)' % n, 'SetFocus(%d)' % (n + 1100)])
            self.assertEqual(step(2, 'onright'), ['SetFocus(%d,3)' % n, 'SetFocus(%d)' % (n + 1300)])
            self.assertEqual(step(0, 'onleft'), ['SetFocus(%d,0)' % n, 'Action(Left)', 'SetFocus(%d)' % (n + 1000)])
            self.assertEqual(step(4, 'onright'), ['SetFocus(%d,4)' % n, 'Action(Right)', 'SetFocus(%d)' % (n + 1400)])
            self.assertEqual({e.get('condition') for e in by[str(n + 1400)].findall('onright')}, {'Container(%d).HasNext' % n})      # never onto an empty place
            self.assertIn('<visible>Control.HasFocus(%d)</visible>' % (n + 1000), ET.tostring(root, encoding='unicode'))


class FocusedCard(unittest.TestCase):
    def test_the_picked_card_has_a_white_ring_round_the_whole_picture(self):
        for xml, picture in ((ui.poster(True), 'posters'), (ui.card(True), 'videos')):
            self.assertIn('show_ring_%s.png' % picture, xml)
            self.assertNotIn('colordiffuse="FF4FA8FF"', xml)
        self.assertNotIn('show_ring', ui.poster(False) + ui.card(False))

    def test_the_card_picture_falls_back_from_landscape_to_backdrop_to_poster(self):
        spec = importlib.util.spec_from_file_location('windows_home_card2', ROOT / 'migration/windows/ui/home.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        xml = module.card(False)
        for art in ('landscape', 'fanart', 'poster'):
            self.assertIn('ListItem.Art(%s)]' % art, xml)


class HandOverCard(unittest.TestCase):
    def test_the_busy_dialog_hand_over_card_is_replaced_by_the_wide_one(self):
        """PC 2026-12-12 (owner photo): after Stream the phone's portrait card sat in the top-left corner of the wide window."""
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        import pages
        spec = importlib.util.spec_from_file_location('windows_watch_hold', ROOT / 'migration/windows/ui/watch.py')
        watch = importlib.util.module_from_spec(spec);spec.loader.exec_module(watch)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'DialogBusy.xml').write_text(pages.busy_dialog('t', 'p_pill'), encoding='utf-8')
            self.assertTrue(watch.patch_busy(folder))
            text = (Path(folder) / 'DialogBusy.xml').read_text(encoding='utf-8')
        self.assertEqual(text.count('How would you like to get it?'), 1)
        self.assertIn('KodiIOS.WatchHold.Title', text)
        self.assertNotIn('Window().Property', text)
        self.assertNotIn('id="9821"', text)                           # nothing in it can take focus or a tap
        self.assertNotIn('<left>-460</left>', text)                   # the portrait card's own glow and poster are gone
        # Owner 2026-12-14 (build 143): after a quality is picked the get-it page came back with a loader and "Finding sources". Static now, and drawn by nothing while the sheet holds the screen.
        self.assertNotIn('Finding sources', text)
        # Owner 2026-12-21: the unchanged copy read as the card popping up again, so Stream was pressed twice. Only the pressed capsule turns: one ring, "Opening", no play glyph.
        self.assertEqual(text.count('qc_arc.png'), 1)
        self.assertIn('<label>Opening</label>', text)
        self.assertNotIn('portrait/play.png', text.split('KodiIOS.WatchHold.Title', 1)[1])
        self.assertIn('KodiIOS.SheetHolds', text)
        page = watch.watch_xml()
        self.assertNotIn('Finding sources', page)
        self.assertNotIn('qc_arc.png', page)
        self.assertNotIn('foot_state', page)
        ET.fromstring(text.split('?>', 1)[1])                         # still well formed


class KodiSettingsChips(unittest.TestCase):
    def skin(self, root):
        folder = Path(root) / '1080i'
        folder.mkdir()
        for name, edits in settingscat.EDITS.items():
            (folder / name).write_text('<window>\n' + '\n'.join(old for old, new in edits) + '\n</window>\n', encoding='utf-8')
        return Path(root)

    def test_chips_on_top_one_column_and_idempotent(self):
        with tempfile.TemporaryDirectory() as root:
            skin = self.skin(root)
            self.assertEqual(sorted(settingscat.install(skin)), ['Dialog_DialogSettings.xml', 'Includes_Settings.xml', 'SettingsCategory.xml', 'SettingsProfile.xml', 'SkinSettings.xml'])
            text = (skin / '1080i/SettingsCategory.xml').read_text(encoding='utf-8')
            self.assertIn('<orientation>horizontal</orientation>', text)
            self.assertNotIn('<width>settings_category_w</width>', text)
            self.assertEqual(settingscat.install(skin), [])

    def test_skin_update_that_moves_the_text_fails_loudly(self):
        with tempfile.TemporaryDirectory() as root:
            skin = self.skin(root)
            (skin / '1080i/SettingsCategory.xml').write_text('<window/>', encoding='utf-8')
            with self.assertRaises(AssertionError):
                settingscat.install(skin)


class LiveNowDesktop(unittest.TestCase):
    """Windows Live Now (owner-approved mockup 2026-12-13, Board 1): one wide column of full-width game rows."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('windows_sportslive', ROOT / 'migration/windows/ui/sportslive.py')
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)
        cls.root = ET.fromstring(cls.m.xml())

    def test_every_id_the_page_script_uses_exists(self):
        import sports_live_page as sl
        ids = {n.get('id') for n in self.root.iter('control') if n.get('id')}
        wanted = {str(sl.BACK), str(sl.LIST), str(sl.RETRY)}
        wanted |= {str(sl.CARD0 + g - 1) for g in range(1, sl.GAMES + 1)} | {str(sl.PG0 + g) for g in range(1, sl.GAMES + 1)}
        self.assertEqual(wanted - ids, set())

    def test_rows_are_full_width_and_inside_the_screen(self):
        taps = [n for n in self.root.iter('control') if n.get('type') == 'button' and 9740 <= int(n.get('id') or 0) < 9770]
        self.assertEqual(len(taps), 30)
        for n in taps:
            self.assertEqual((n.findtext('left'), n.findtext('width')), ('72', '1776'))
        for n in self.root.iter('control'):
            left, width = n.findtext('left'), n.findtext('width')
            if left and width and left.lstrip('-').isdigit() and width.isdigit() and n.get('type') != 'progress':
                self.assertLessEqual(int(left) + int(width), 1920 + 1, ET.tostring(n, encoding='unicode')[:120])

    def test_page_reads_the_phone_properties(self):
        text = self.m.xml()
        for key in ('g.1.a.short', 'g.1.h.short', 'g.1.a.rec', 'g.1.a.score', 'g.1.h.score', 'g.1.clock', 'g.1.gn', 'g.1.gc'):
            self.assertIn('Property(%s)' % key, text)


class LibraryGridDesktop(unittest.TestCase):
    """Windows Library (owner-approved mockup 2026-12-13, Board C): a six-across poster grid under one toolbar row."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('windows_librarymanager', ROOT / 'migration/windows/ui/librarymanager.py')
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)
        cls.root = ET.fromstring(cls.m.xml().split('?>', 1)[1])

    def test_every_id_the_page_script_uses_exists(self):
        import library_files_page as lp
        ids = {n.get('id') for n in self.root.iter('control') if n.get('id')}
        wanted = {str(x) for x in (lp.BACK, lp.TAB_SHOWS, lp.TAB_MOVIES, lp.SEARCH, lp.SORT, lp.STORE, lp.STORE_BAR, lp.STORE_USED, lp.STORE_OURS, lp.LIST)}
        wanted |= {str(lp.MOVIE + n) for n in range(lp.SLOTS)}
        self.assertEqual(wanted - ids, set())

    def test_posters_link_left_right_up_and_down(self):
        import library_files_page as lp
        byid = {int(n.get('id')): n for n in self.root.iter('control') if n.get('id', '').isdigit()}
        mid = byid[lp.MOVIE + 7]
        self.assertEqual(mid.findtext('onleft'), str(lp.MOVIE + 6))
        self.assertEqual(mid.findtext('onright'), str(lp.MOVIE + 8))
        self.assertEqual(mid.findtext('onup'), str(lp.MOVIE + 1))
        self.assertEqual(mid.findtext('ondown'), str(lp.MOVIE + 13))
        self.assertIsNone(byid[lp.MOVIE + 5].findtext('onright'))
        self.assertIsNone(byid[lp.MOVIE].findtext('onleft'))

    def test_six_across_inside_the_screen_and_whole_titles(self):
        import library_files_page as lp
        cells = [n for n in self.root.iter('control') if n.get('type') == 'button' and n.get('id') and lp.MOVIE <= int(n.get('id')) < lp.MOVIE + lp.SLOTS]
        lefts = sorted({int(n.findtext('left')) for n in cells})
        self.assertEqual(len(lefts), 6)
        self.assertLessEqual(max(int(n.findtext('left')) + int(n.findtext('width')) for n in cells), 1920)
        titles = [n for n in self.root.iter('control') if n.get('type') == 'textbox' and 'mov.0.title' in (n.findtext('label') or '') and n.findtext('font') == 'wd_button']
        self.assertTrue(titles)                  # a textbox wraps; a one-line label would cut a long title

    def test_windows_always_uses_the_grid(self):
        text = (shared_files.BOOT / 'library_manager.py').read_text(encoding='utf-8')
        self.assertIn("if wide_page.wide():", text.split('def load_view')[1].split('def save_view')[0])


class LibraryShowDesktop(unittest.TestCase):
    """Windows Library show page (owner-approved mockup 2026-12-13, Board D): wide, three number cards that do not overlap, slim episode rows."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('windows_libraryshow', ROOT / 'migration/windows/ui/libraryshow.py')
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)
        cls.root = ET.fromstring(cls.m.xml().split('?>', 1)[1])

    def test_every_id_the_page_script_uses_exists(self):
        import library_show_page as sp
        ids = {n.get('id') for n in self.root.iter('control') if n.get('id')}
        wanted = {str(x) for x in (sp.BACK, sp.MORE, sp.SELECT, sp.CHOOSE, sp.LIST, sp.MENU_DIM)}
        wanted |= {str(sp.SEASON + n) for n in range(sp.SEASONS)} | {str(sp.EP + n) for n in range(sp.SLOTS)}
        wanted |= {str(sp.REPAIR + n) for n in range(sp.SLOTS)} | {str(sp.BAR + n) for n in range(sp.SLOTS)} | {str(sp.MENU + n) for n in range(sp.MENU_ITEMS)}
        self.assertEqual(wanted - ids, set())

    def test_number_cards_do_not_overlap_and_fit(self):
        m = self.m
        xs = [m.M + i * (m.CARD_W + m.CARD_GAP) for i in range(3)]
        for a, b in zip(xs, xs[1:]):
            self.assertGreaterEqual(b - (a + m.CARD_W), m.CARD_GAP)
        self.assertLessEqual(xs[-1] + m.CARD_W, 1920 - m.M)

    def test_empty_state_says_what_is_empty(self):
        text = self.m.xml()
        self.assertIn('Nothing from this show is on Google Drive yet', text)


class LibrarySheetDesktop(unittest.TestCase):
    """Windows transfer / movie sheet (owner-approved mockup 2026-12-13, Boards B and E)."""
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('windows_libraryitem', ROOT / 'migration/windows/ui/libraryitem.py')
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)
        cls.root = ET.fromstring(cls.m.xml().split('?>', 1)[1])

    def test_every_id_the_page_script_uses_exists(self):
        import library_page as lp
        ids = {n.get('id') for n in self.root.iter('control') if n.get('id')}
        wanted = {'9099', '9200', '9201', '9202', '9203', '9004', str(lp.PEAK)} | {str(lp.STEP_BARS + i) for i in range(3)}
        self.assertEqual(wanted - ids, set())

    def test_title_wraps_and_panel_fits_the_screen(self):
        title = next(n for n in self.root.iter('control') if n.get('type') == 'textbox' and (n.findtext('label') or '').endswith('Property(title)]'))
        self.assertEqual(title.findtext('font'), 'wd_page')       # a textbox: a long title wraps whole, never "..."
        self.assertLessEqual(self.m.PX + self.m.PW, 1920)
        self.assertLessEqual(self.m.PY + self.m.PH, 1080)

    def test_actions_sit_in_one_row(self):
        row = [n for n in self.root.iter('control') if n.get('type') == 'grouplist' and any(c.get('id') == '9201' for c in n)]
        self.assertEqual(len(row), 1)
        self.assertEqual([c.get('id') for c in row[0] if c.get('id')], ['9201', '9202', '9203'])


class SportsPlayCentred(unittest.TestCase):
    """Owner photo 2026-12-13: the game page's Play capsule sat at the left of the wide page; it is centred on the page now."""
    def test_play_capsules_are_centred(self):
        import portrait, sports_game_page as g
        text = g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode()
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        root = ET.fromstring(wide.compact(text, finish=wide.center_play))
        width = round(1920 / wide.COMPACT)
        found = [n for n in root.iter('control') if n.get('type') == 'group' and any(c.get('id') in ('9005', '9006', '9007', '9008') for c in n.findall('control'))]
        self.assertEqual(len(found), 4)   # Play, Remind me, Reminder on, Play anyway
        for n in found:
            button = next(c for c in n.findall('control') if c.get('id') in ('9005', '9006', '9007', '9008'))
            self.assertAlmostEqual(int(button.findtext('left') or 0) * 2 + int(button.findtext('width')), int(n.findtext('width')), delta=1)   # the button sits in the middle of its (stretched) group

    def test_facts_page_capsule_is_centred_too(self):
        import portrait, sports_game_facts_page as g
        text = g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode()
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        root = ET.fromstring(wide.compact(text, finish=wide.center_play))
        width = round(1920 / wide.COMPACT)
        found = [n for n in root.iter('control') if n.get('type') == 'group' and any(c.get('id') in ('9005', '9006', '9008') for c in n.findall('control'))]
        self.assertTrue(found)
        for n in found:
            button = next(c for c in n.findall('control') if c.get('id') in ('9005', '9006', '9007', '9008'))
            self.assertAlmostEqual(int(button.findtext('left') or 0) * 2 + int(button.findtext('width')), int(n.findtext('width')), delta=1)   # the button sits in the middle of its (stretched) group

    def test_play_says_best_source(self):
        import portrait, sports_game_page as g
        text = g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode()
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        out = wide.compact(text, finish=wide.center_play)
        self.assertIn('Play best source', out)
        self.assertNotIn('sources.bar', out)   # the broken checking bar is gone
        self.assertIn('Play anyway', out)


class SportsSourceCardsInstalled(unittest.TestCase):
    """PC #139: the cards stayed 972 wide at the left while the play buttons sat at the right edge; the real install wraps the page in the column first."""
    def test_card_spans_the_placed_row_and_the_line_under_the_size_clears_its_edge(self):
        import portrait, sports_game_page as g
        text = column.wrap(g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode())
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        root = ET.fromstring(wide.compact(text, finish=wide.game_page))
        lst = next(c for c in root.iter('control') if c.get('id') == '9300')
        row = next(c for c in lst.iter('control') if (c.findtext('visible') or '').startswith('!String.IsEmpty(Window().Property(source.0.pill))'))
        card = row.findall('control')[0]
        tap = next(c for c in row.findall('control') if c.get('type') == 'button')
        self.assertEqual((card.findtext('left'), card.findtext('width')), (tap.findtext('left'), tap.findtext('width')))
        disc = next(c for c in row.findall('control') if 'pill_96.png' in (c.findtext('texture') or ''))
        self.assertEqual(int(disc.findtext('left')) + int(disc.findtext('width')), int(card.findtext('left')) + int(card.findtext('width')) - wide.CARD_PAD)
        bottom = int(card.findtext('top')) + int(card.findtext('height'))
        for label in (c for c in row.findall('control') if c.get('type') == 'label'):
            self.assertLessEqual(int(label.findtext('top')) + int(label.findtext('height')), bottom - 8, label.findtext('label'))


class SportsAdvisorRound2(unittest.TestCase):
    """Owner photos of #139 (relayed by the advisor): rows titled "Stream", the loading words, the wheel."""
    def test_rows_are_titled_by_size_or_say_why_not(self):
        import sports_source_check as check
        import sports_source_view as v
        srcs = [{'id': 'id%d' % i, 'addon': 'own', 'quality': '', 'viewers': 0, 'play': '{}'} for i in range(3)]
        res = {check.source_key(srcs[0]): {'state': check.WORKING, 'height': 1080, 'ratio': 6.0, 'mbps': 9.0, 'at': 1.0},
               check.source_key(srcs[1]): {'state': check.WORKING, 'height': 0, 'ratio': 6.0, 'mbps': 9.0, 'at': 1.0}}
        out = v.build(srcs, res, 2.0, 1.0, True, True, desktop=True)
        titles = [r['title'] for r in out['shown']]
        self.assertEqual(titles[0], '1080p')
        self.assertIn('Size unknown', titles)
        self.assertIn('Checking size\u2026', titles)
        self.assertNotIn('Stream', titles)
        self.assertIn('Stream', [r['title'] for r in v.build(srcs, res, 2.0, 1.0, True, True)['rows']])   # the phone is unchanged
        self.assertEqual(out['action_text'], 'Play')                      # a fast one is measured: Play, and no line under it
        self.assertEqual(out['note'], '')
        waiting = v.build(srcs, {}, 2.0, 1.0, True, True, desktop=True)    # nothing measured yet
        self.assertEqual((waiting['action_text'], waiting['note']), ('Finding sources\u2026', 'Still looking. New ones are added as they arrive.'))
        first = v.build([], {}, 2.0, None, False, True, searching=True, desktop=True)
        self.assertEqual((first['action_text'], first['note']), ('Finding sources\u2026', ''))

    def test_the_wheel_reaches_the_scroll_bar_when_nothing_below_takes_focus(self):
        import portrait, sports_game_page as g
        text = column.wrap(g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode())
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        out = wide.add_scrollbar(wide.compact(text, finish=wide.game_page))
        root = ET.fromstring(out.split('\n', 1)[1] if out.startswith('<?xml') else out)
        self.assertIn('Looking for sources', out)
        self.assertIn('This usually takes a few seconds. They appear here as they are found.', out)
        lst = next(c for c in root.iter('control') if c.get('id') == '9300')
        for node in lst.iter('control'):
            if node.get('type') == 'button' and node.get('id'):
                plain = [d.text for d in node.findall('ondown') if not d.get('condition')]
                self.assertTrue(plain, node.get('id'))                      # Down always goes somewhere
        quarter = next(c for c in root.iter('control') if c.get('id') == '9035')
        self.assertEqual(quarter.findall('ondown')[-1].text, '9399')
        bar = next(c for c in root.iter('control') if c.get('id') == '9399')
        self.assertEqual((bar.findtext('onup'), bar.findtext('onleft')), ('9300', '9300'))

    def test_live_now_cards_link_down_and_up(self):
        import sports_live_page as sl
        spec = importlib.util.spec_from_file_location('windows_sportslive', ROOT / 'migration/windows/ui/sportslive.py')
        live = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(live)
        root = ET.fromstring(live.xml().split('\n', 1)[1])
        card = lambda g: next(c for c in root.iter('control') if c.get('id') == str(sl.CARD0 + g - 1))
        self.assertEqual([(d.get('condition'), d.text) for d in card(1).findall('ondown')],
                         [('!String.IsEmpty(Window().Property(g.2.a.name))', 'SetFocus(%d)' % (sl.CARD0 + 1)), (None, '9399')])
        self.assertEqual(card(1).findtext('onup'), str(sl.BACK))
        self.assertEqual(card(4).findtext('onup'), 'SetFocus(%d)' % (sl.CARD0 + 2))
        bar = next(c for c in root.iter('control') if c.get('id') == '9399')
        self.assertEqual(bar.findtext('onup'), str(sl.LIST))
        lst = next(c for c in root.iter('control') if c.get('id') == str(sl.LIST))
        self.assertEqual(lst.findtext('pagecontrol'), '9399')


class SportsRowPlayButton(unittest.TestCase):
    """Advisor, #139 item 9: the row body opens "what was checked"; the round play button is its own focus target and plays."""
    def test_each_row_has_its_own_play_button(self):
        import portrait, sports_game_page as g
        text = column.wrap(g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode())
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        out = wide.add_scrollbar(wide.compact(text, finish=wide.game_page))
        root = ET.fromstring(out.split('\n', 1)[1] if out.startswith('<?xml') else out)
        ids = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        for row, play in ((50000, 51000), (50023, 51023), (50100, 51100)):
            self.assertEqual(ids[str(row)].findtext('onright'), str(play))
            self.assertEqual(ids[str(play)].findtext('onleft'), str(row))
            self.assertTrue(ids[str(play)].findall('ondown'))
            self.assertIn('pill),dead)', ids[str(play)].findtext('visible'))


class SportsOpeningCard(unittest.TestCase):
    """Approved docs/design/windows-sports-opening-mockups.html (boards A to D): the Windows card replaces the phone's portrait one (PC #139: crests outside the card,
    glow behind it, LIVE apart from its dot, cut at the bottom)."""
    def load(self):
        spec = importlib.util.spec_from_file_location('windows_sportsopening', ROOT / 'migration/windows/ui/sportsopening.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_one_centred_card_with_everything_inside(self):
        mod = self.load()
        text = mod.xml()
        root = ET.fromstring(text.split('\n', 1)[1])
        card = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][0]
        left, top, w, h = (int(card.findtext(k)) for k in ('left', 'top', 'width', 'height'))
        self.assertEqual((w, left * 2 + w, top * 2 + h), (1040, 1920, 1080 - (1080 - h) % 2))
        for node in card.iter('control'):
            if node is card or node.findtext('left') is None or node.get('type') == 'group':
                continue
            x, y = int(node.findtext('left')), int(node.findtext('top'))
            nw, nh = int(node.findtext('width')), int(node.findtext('height'))
            if 'pill_96.png' in (node.findtext('texture') or '') and nw > 0:
                continue                                                  # the focus ring may reach 8 past a button
            self.assertTrue(0 <= x and x + nw <= w and 0 <= y and y + nh <= h, (node.get('type'), node.findtext('label'), x, y, nw, nh))
        self.assertNotIn('glow', text)                                    # no team glow
        self.assertNotIn('ring_20.png', text)                             # no circle round a logo
        self.assertIn('Window.Property(away.code)', text)                 # a missing logo: the code as plain text
        self.assertIn('<wrapmultiline>true</wrapmultiline>', text)        # long names wrap (board D)
        self.assertIn('None of the $INFO[Window.Property(tried)] sources started', text)
        for ident, words in ((mod.CANCEL, 'Cancel'), (mod.LOOK, 'Look again'), (mod.BACK, 'Back to the game')):
            button = next(c for c in root.iter('control') if c.get('id') == str(ident))
            self.assertIn(words, button.findtext('label'))
        back = next(c for c in root.iter('control') if c.get('id') == str(mod.BACK))
        look = next(c for c in root.iter('control') if c.get('id') == str(mod.LOOK))
        self.assertGreaterEqual(int(back.findtext('width')), 24 * len('Back to the game'))     # the whole label fits its capsule (it was cut to "Back to the ga…" at 340)
        self.assertLessEqual(int(back.findtext('left')) + int(back.findtext('width')) - int(look.findtext('left')), mod.INNER)   # and the pair fits the card

    def test_the_live_opening_is_a_black_card_with_the_logo_name_stage_marks_and_buttons(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('liveopening_t', ROOT / 'migration/windows/ui/liveopening.py')
        lo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lo)
        text = lo.xml()
        root = ET.fromstring(text.split('\n', 1)[1])
        self.assertIn('colordiffuse="FF000000">special://skin/extras/portrait/white.png', text)      # a plain black page
        for name in ('lo.logo', 'lo.name', 'lo.now', 'lo.stage', 'lo.sub', 'lo.failed', '[B]LIVE[/B]', 'qc_arc.png'):
            self.assertIn(name, text)
        self.assertNotIn(lo.p.ACCENT, text)                  # neutral accents, Live red
        ids = sorted(c.get('id') for c in root.iter('control') if c.get('type') == 'button')
        self.assertEqual(ids, sorted(str(i) for i in (lo.CANCEL, lo.RETRY, lo.BACK)))
        logo = next(c for c in root.iter('control') if c.get('type') == 'image' and 'lo.logo' in (c.findtext('texture') or ''))
        for ident, colours in ((lo.RETRY, ('FF000000', 'FFFFFFFF')), (lo.BACK, ('FFFFFFFF', 'FF2C2C2E'))):      # the approved board: words that can be read, with the focus and without it
            button = next(c for c in root.iter('control') if c.get('id') == str(ident))
            for word, face in (('textcolor', 'texturenofocus'), ('focusedcolor', 'texturefocus')):
                self.assertEqual((button.findtext(word), button.find(face).get('colordiffuse')), colours, (ident, word))
            self.assertIn('Control.HasFocus(%d)' % ident, text)
        self.assertEqual(logo.findtext('aspectratio'), 'keep')   # no box behind the channel's own logo
        # owner 2026-12-15: while a channel opens there is no page, only the ring; the black page, logo and name belong to the failed state alone
        black = next(c for c in root.iter('control') if c.get('type') == 'group' and 'white.png' in ET.tostring(c, encoding='unicode'))
        self.assertEqual(black.findtext('visible'), lo.FAILED)
        self.assertIn('lo.logo', ET.tostring(black, encoding='unicode'))
        self.assertNotIn('Reaching the stream', text)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            self.assertEqual(lo.install(tmp), [lo.WINDOW])
            self.assertEqual(lo.install(tmp), [])

    def test_the_ring_helper_never_stops_a_channel_and_back_cancels(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('ring_t', shared_files.LIB / 'live_opening_ring.py')
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        self.assertIsNone(r.show(object(), '.'))              # a missing window class: no ring, no error
        self.assertFalse(r.cancelled(None))
        r.close(None)
        r.stage(None, 2)
        r.failed(None)

        class Window(object):
            def __init__(self, *args):
                self.p = {}

            def show(self):
                pass

            def close(self):
                self.closed = True

            def setProperty(self, key, value):
                self.p[key] = value

            def setFocusId(self, ident):
                self.focus = ident
        fake = type('G', (), {'WindowXMLDialog': Window})
        calls = []
        r.close(None, type('X', (), {'executebuiltin': lambda self, c: calls.append(c)})())
        self.assertEqual(calls, [])                           # no ring, nothing closed
        ring = r.show(fake, '.', {'label': 'Channel 7', 'logo': 'C:/x/logo.png', 'show': 'Evening News', 'times': '6:00 - 7:00 PM', 'quality': '1080p'})
        self.assertEqual((ring.p['lo.name'], ring.p['lo.logo'], ring.p['lo.initials'], ring.p['lo.step']), ('Channel 7', 'C:/x/logo.png', 'C7', '1'))
        self.assertIn('Evening News', ring.p['lo.now'])
        r.stage(ring, 1, 'Trying another stream', 'Stream 2 of 3')
        self.assertEqual((ring.p['lo.stage'], ring.p['lo.sub']), ('Trying another stream', 'Stream 2 of 3'))
        r.stage(ring, 3)
        self.assertEqual((ring.p['lo.stage'], ring.p['lo.step']), ('Starting playback', '3'))
        r.failed(ring)
        self.assertEqual((ring.p['lo.failed'], ring.focus), ('1', r.RETRY))
        ring.onClick(r.RETRY)
        self.assertTrue(r.wants_retry(ring))
        ring.shown, asked = 0, []

        def drawn_later(ident):      # Kodi draws the button a moment after its property is set
            ring.shown += 1
            asked.append(ident)

        def where():
            if ring.shown < 3:
                raise RuntimeError('No control in this window has focus')
            return asked[-1]
        ring.setFocusId, ring.getFocusId = drawn_later, where
        r.failed(ring)
        self.assertEqual(asked, [r.RETRY] * 3)
        del ring.setFocusId, ring.getFocusId
        ring.onClick(r.RETRY)
        r.retrying(ring)
        self.assertEqual((ring.p['lo.failed'], ring.focus, r.wants_retry(ring)), ('', r.CANCEL, False))
        self.assertFalse(r.cancelled(ring))
        ring.onAction(type('A', (), {'getId': lambda self: 92})())
        self.assertTrue(r.cancelled(ring))
        self.assertTrue(ring.closed)
        r.close(ring, type('X', (), {'executebuiltin': lambda self, c: calls.append(c)})())
        self.assertEqual(calls, ['Dialog.Close(all,true)'])    # the pages behind close when the ring does, so the picture shows

    def test_a_channel_with_no_logo_file_shows_its_initials_and_a_web_logo_is_not_drawn_before_it_is_saved(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('ring_t2', shared_files.LIB / 'live_opening_ring.py')
        r = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r)
        self.assertEqual(r.props({'label': 'ABC News Live', 'logo': 'https://x.example/l.png'})['lo.logo'], '')
        self.assertEqual(r.props({'label': 'ABC News Live'})['lo.initials'], 'AN')

    def test_installs_once(self):
        mod = self.load()
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            self.assertEqual(mod.install(tmp), [mod.WINDOW])
            self.assertEqual(mod.install(tmp), [])


class PlayOnTVPages(unittest.TestCase):
    """The approved Play on TV card and now-playing page (docs/design/windows-airplay-mockups.html)."""
    def roots(self):
        return {name: ET.fromstring(text.split('\n', 1)[1]) for name, text in ((playontv.CARD_FILE, playontv.card_window()), (playontv.NOW_FILE, playontv.now_window()))}

    def test_the_bar_fill_is_an_image_the_height_of_the_track_and_the_list_shows_five(self):
        roots = self.roots()
        now = roots[playontv.NOW_FILE]
        fills = [c for c in now.iter('control') if c.get('id') == str(playontv.FILL)]
        self.assertEqual(len(fills), 1)
        self.assertEqual((fills[0].get('type'), fills[0].findtext('height'), fills[0].findtext('width')), ('image', str(playontv.TRACK_H), '0'))      # a progress control drew a fat pill off the track
        self.assertFalse([c for c in now.iter('control') if c.get('type') == 'progress'])
        card = roots[playontv.CARD_FILE]
        ids = {c.get('id') for c in card.iter('control')}
        self.assertEqual(len(playontv.CHOOSE_ROWS), 5)
        self.assertTrue(all(str(i) in ids for i in playontv.CHOOSE_ROWS + (playontv.CHOOSE_TRACK, playontv.CHOOSE_THUMB)))

    def test_both_windows_are_valid_and_ids_do_not_repeat_inside_a_card(self):
        for name, root in self.roots().items():
            ids = [c.get('id') for c in root.iter('control') if c.get('id')]
            if name == playontv.NOW_FILE:
                self.assertEqual(len(ids), len(set(ids)))
            for ident in (playontv.PRIMARY, playontv.SECONDARY, playontv.STOP, playontv.PIN_CANCEL, playontv.SEARCH_CANCEL):
                if name == playontv.CARD_FILE:
                    self.assertIn(str(ident), ids)

    def test_every_nav_target_exists_and_the_text_is_never_cut_off(self):
        for name, root in self.roots().items():
            ids = {c.get('id') for c in root.iter('control') if c.get('id')}
            for tag in ('onup', 'ondown', 'onleft', 'onright'):
                for node in root.iter(tag):
                    self.assertIn(node.text, ids, (name, tag, node.text))
        card = playontv.card_window()
        self.assertIn('Looking for TVs', card)
        self.assertIn('Enter the PIN on your TV', card)
        self.assertIn('The TV must be on and on the same Wi-Fi as this PC', playontv_ui.ERRORS['notv'][1])

    def test_card_has_the_iphone_loader_and_the_now_page_the_big_buttons(self):
        card = playontv.card_window()
        self.assertIn('qc_arc.png', card)
        self.assertIn('effect="rotate"', card)
        self.assertIn('pt.stage', card)
        now = playontv.now_window()
        for text in ('Watch on this PC', 'Stop', 'Playing on', 'pt.poster'):
            self.assertIn(text, now)
        self.assertNotIn('pt.tint', now)                      # owner, 2026-12-15: plain black pages, no poster tint
        self.assertIn('colordiffuse="FF000000">special://skin/extras/portrait/white.png', now)
        self.assertNotIn(playontv.p.ACCENT, now)              # no blue accent on the Now page; Live is red
        self.assertNotIn(playontv.p.ACCENT, playontv.card_window())

    def test_a_game_swaps_the_poster_for_teams_logos_scores_and_the_live_clock(self):
        now = playontv.now_window()
        for text in ('pt.sport', 'pt.s.alogo', 'pt.s.hlogo', 'pt.s.ascore', 'pt.s.hscore', 'pt.s.clock', 'pt.s.league', 'wd_score', 'wd_clock', '[B]LIVE[/B]'):
            self.assertIn(text, now)
        self.assertNotIn('!!', now)
        root = self.roots()[playontv.NOW_FILE]
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))              # one pause, Watch and Stop: the game moves the same controls, it does not duplicate them
        self.assertIn('end="%d,%d"' % (playontv.SPORT_DX, playontv.SPORT_DY), now)

    def test_nothing_is_drawn_outside_its_card(self):
        """PC #133 photo: the TV names were drawn at the bottom (a swapped position and size); every control must lie inside the card that holds it."""
        root = self.roots()[playontv.CARD_FILE]
        for card in root.iter('control'):
            if card.get('type') != 'group' or card.findtext('width') != str(playontv.CARD_W):
                continue
            height = int(card.findtext('height'))
            for child in card.findall('control'):
                if child.get('type') in ('label', 'image', 'button'):
                    top, h = int(float(child.findtext('top') or 0)), int(float(child.findtext('height') or 0))
                    self.assertLessEqual(top + h, height, (child.get('type'), child.findtext('label'), top, h, height))

    def test_now_page_round_3(self):
        """docs/design/windows-airplay-now-v3-mockups.html (owner approved 2026-12-14): a display-only bar, the round pause button kept, no 10 s buttons, the remote line, busy faces."""
        now = playontv.now_window()
        root = self.roots()[playontv.NOW_FILE]
        self.assertEqual([c for c in root.iter('control') if c.get('type') == 'slider'], [])    # nothing to grab or click on the bar
        self.assertNotIn('skip_arrow.png', now)
        self.assertNotIn('pt.target', now)                 # no bubble
        self.assertNotIn('10 seconds', now)                # no arrow-key hint either
        self.assertIn('Getting the length\u2026', now)
        self.assertIn('Window.Property(pt.left)', now)
        self.assertIn('Control playback with the TV remote', now)
        self.assertIn('Seek and skip work from the remote', now)
        self.assertIn('remote.png', now)
        self.assertIn('pill_128.png', now)                 # the round pause disc is still a real circle (drawn at 108)
        pause = next(c for c in root.iter('control') if c.get('id') == str(playontv.PAUSE))
        self.assertEqual((pause.findtext('width'), pause.findtext('height')), ('120', '120'))
        track = [c for c in root.iter('control') if c.get('type') == 'image' and c.findtext('height') == '6' and 'pill_6.png' in (c.findtext('texture') or '')]      # drawn with the 6 px round-cap capsule, not a stretched rectangle
        self.assertGreaterEqual(len(track), 2)             # the slim 6 px track and its played part
        for kind, text in (('watch', 'Moving to this PC'), ('stop', 'Stopping')):
            group = next(c for c in root.iter('control') if c.findtext('visible') == 'String.IsEqual(Window.Property(pt.busy),%s)' % kind)
            self.assertIn(text, ET.tostring(group, encoding='unicode'))
            self.assertIn('effect="slide"', ET.tostring(group, encoding='unicode'))
        for ident in (playontv.WATCH, playontv.END):
            button = next(c for c in root.iter('control') if c.get('id') == str(ident))
            self.assertEqual(button.findtext('visible'), playontv.IDLE)
        self.assertEqual(pause.findtext('ondown'), str(playontv.WATCH))          # focus order: pause, Watch on this PC, Stop
        self.assertIn('Space pause \u00b7 Esc hide', now)
        self.assertIn('Space play \u00b7 Esc hide', now)
        self.assertNotIn('\u2014', now)

    def test_a_warning_is_on_the_screen_while_nothing_is_pressed(self):
        """Test Kodi, 2026-12-31: every warning (the TV could not play it, could not reach this PC, does not answer) was set, and the page showed it only while Stop or Watch on this PC worked."""
        root = self.roots()[playontv.NOW_FILE]

        def shown(control, busy, sport):
            rule = control.findtext('visible')
            for name, value in ((playontv.IDLE, not busy), (playontv.SPORT, sport)):
                rule = rule.replace(name, str(value))
            self.assertNotIn('Window', rule)
            return all((part.strip().lstrip('!') == 'True') != part.strip().startswith('!') for part in rule.split('+'))
        lines = [c for c in root.iter('control') if 'pt.status' in (c.findtext('label') or '')]
        for busy in (False, True):
            for sport in (False, True):
                self.assertEqual(len([c for c in lines if shown(c, busy, sport)]), 1, (busy, sport))
        for line in lines:      # without a warning nothing of it is drawn, and nothing else on the page asks for it: it looks as before
            self.assertEqual((line.get('type'), line.findtext('label')), ('label', '$INFO[Window.Property(pt.status)]'))
        others = [c for c in root.iter('control') if c not in lines]
        self.assertFalse([c for c in others if any('pt.status' in (child.text or '') + (child.get('condition') or '') for child in c if child.tag != 'control')])
        film = next(c for c in lines if shown(c, False, False))
        hints = [c for c in root.iter('control') if 'Esc hide' in (c.findtext('label') or '')]
        self.assertTrue(hints)
        for hint in hints:
            self.assertLessEqual(int(film.findtext('top')) + int(film.findtext('height')), int(hint.findtext('top')))      # it covers no other words

    def test_the_subtitles_button_and_its_list(self):
        """Boards airplay-02 and 02b (approved 2026-12-31): the button under Pause for a film; without it the page stands exactly as before."""
        root = self.roots()[playontv.NOW_FILE]
        by_id = {c.get('id'): c for c in root.iter('control') if c.get('id')}
        parents = {child: parent for parent in root.iter() for child in parent}

        def over(control):      # what every group round this control says
            while control in parents:
                control = parents[control]
                yield control
        moved = lambda ident: [(a.get('end'), a.get('condition')) for g in over(by_id[str(ident)]) for a in g.findall('animation') if a.get('effect') == 'slide' and 'pt.subs' in a.get('condition')]
        self.assertEqual(moved(playontv.PAUSE), [('0,-16', playontv.HAS_SUBS)])                 # only with the button does anything move
        self.assertEqual(moved(playontv.WATCH), [('0,42', playontv.HAS_SUBS)])
        button = by_id[str(playontv.SUBS)]
        self.assertEqual([button.findtext(k) for k in ('left', 'top', 'width', 'height', 'onup', 'ondown')], ['1080', '652', '420', '72', str(playontv.PAUSE), str(playontv.WATCH)])
        self.assertIn(playontv.HAS_SUBS, [g.findtext('visible') for g in over(button)])
        ways = lambda ident, way: [(c.get('condition'), c.text) for c in by_id[str(ident)].findall(way)]
        self.assertEqual(ways(playontv.PAUSE, 'ondown'), [(playontv.NO_SUBS, str(playontv.WATCH)), (playontv.HAS_SUBS, str(playontv.SUBS))])
        for ident in (playontv.HIDE, playontv.WATCH, playontv.END):
            self.assertEqual(ways(ident, 'onup'), [(playontv.NO_SUBS, str(playontv.PAUSE)), (playontv.HAS_SUBS, str(playontv.SUBS))])
        for ident in (playontv.PAUSE, playontv.SUBS, playontv.HIDE, playontv.WATCH, playontv.END):      # behind the open list nothing takes the focus
            self.assertEqual(by_id[str(ident)].findtext('enable'), playontv.NOT_LISTED)
        rows = by_id[str(playontv.SUB_LIST)]
        self.assertEqual(rows.get('type'), 'list')
        self.assertEqual({rows.findtext(k) for k in ('onup', 'ondown', 'onleft', 'onright')}, {str(playontv.SUB_LIST)})
        self.assertIn(playontv.LISTED, [g.findtext('visible') for g in over(rows)])
        bar = by_id[str(playontv.SUB_BAR)]      # six languages and more: the bar says that the list goes on
        self.assertEqual((rows.findtext('pagecontrol'), bar.findtext('showonepage')), (str(playontv.SUB_BAR), 'false'))
        self.assertGreaterEqual(int(bar.findtext('left')), int(rows.findtext('left')) + int(rows.findtext('width')))
        bottom = [int(c.findtext('top')) + int(c.findtext('height')) for c in root.iter('control') if playontv.SUB_PANEL in (c.findtext('texture') or '')]
        self.assertEqual((len(bottom), max(bottom) <= 1060), (2 * playontv.SUB_ROWS, True))

    def test_the_cc_icon_is_a_frame_with_two_open_rings(self):
        seen = {}
        playontv.cc_png(96, png=lambda w, h, pixel: seen.update({(x, y): pixel(x, y)[3] for x in range(w) for y in range(h)}))
        at = lambda x, y: seen[(int(x * 4), int(y * 4))]
        self.assertEqual([at(*spot) for spot in ((12, 4.5), (2, 12), (22, 12), (6.3, 12), (13.3, 12))], [255] * 5)      # the frame, and the left sides of the rings
        self.assertEqual([at(*spot) for spot in ((0.3, 0.3), (12, 12), (11, 12), (18, 12), (8.7, 12))], [0] * 5)         # open to the right

    def test_installs_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            self.assertEqual(sorted(playontv.install(tmp)), sorted([playontv.CARD_FILE, playontv.NOW_FILE, playontv.BOLT, playontv.BOLT_LINE, playontv.CC, playontv.SUB_RING, playontv.SUB_PILL, playontv.SUB_PANEL, playontv.SUB_ROW]))
            self.assertEqual(playontv.install(tmp), [])


class WindowsNotifications(unittest.TestCase):
    """Owner approved 2026-12-19: 40 Design/windows-notifications-board/page.png and toasts.png."""

    def load(self, name):
        import importlib.util
        spec = importlib.util.spec_from_file_location('win_' + name, ROOT / ('migration/windows/ui/%s.py' % name))
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_the_toast_is_a_card_at_the_top_right_with_the_kind_and_quiet_over_a_video(self):
        toasts = self.load('toasts')
        text = toasts.window()
        root = ET.fromstring(text.split('\n', 2)[2])
        group = root.find('controls').find('control')
        self.assertEqual((int(group.findtext('left')) + int(group.findtext('width')), group.findtext('top')), (1920 - 48, '128'))      # under the header's buttons
        for word in ('NEEDS YOU', 'DOWNLOAD', 'DRIVE', 'KODI REIMAGINED'):
            self.assertIn(word, text)
        shown = group.findtext('visible')
        self.assertIn('Magneto', shown)                       # still quiet for Elementum housekeeping and add-on updates
        self.assertIn('Window.IsActive(fullscreenvideo)', shown)
        self.assertIn('Control.GetLabel(401),Game', shown)    # games and problems still show over a video
        for ident in ('400', '401', '402'):
            self.assertIsNotNone(root.find(".//control[@id='%s']" % ident))
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            (Path(skin) / '1080i' / 'DialogNotification.xml').write_text('<window/>', encoding='utf-8')
            self.assertEqual(toasts.install(skin), ['DialogNotification.xml'])
            self.assertEqual(toasts.install(skin), [])

    def test_the_page_has_the_filters_on_the_left_and_the_list_on_the_right(self):
        sys.path.insert(0, str(shared_files.LIB))
        import portrait as p
        import notifications_skin
        fullwidth = self.load('fullwidth')
        noticepage = self.load('noticepage')
        column = self.load('column')
        shared = fullwidth.place(column.wrap(notifications_skin.page(p)))      # as the install builds it: the phone page, centred, then stretched
        out = noticepage.place(shared)
        root = ET.fromstring(out.split('\n', 2)[2])
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        for ident in ('9001', '9002', '9101', '9102', '9103', '9104', '9300'):
            self.assertEqual(ids.count(ident), 1, ident)
        listing = root.find(".//control[@id='9300']")
        self.assertEqual((listing.findtext('left'), listing.findtext('width')), (str(noticepage.LIST_X), str(noticepage.LIST_W)))
        for key in ('count.all', 'count.general', 'count.downloads', 'count.problems', 'live.count'):
            self.assertIn('Window().Property(%s)' % key, out)
        self.assertEqual(noticepage.place(out) if noticepage.MARK not in out else out, out)
        clear = root.find(".//control[@id='9002']")
        self.assertEqual(clear.findtext('onleft'), '9101')
        # Page check, 2026-12-27: Down went to the list itself, the ring was gone and nothing moved. No key may name the list (its first rows are usually hidden).
        for tag in ('onup', 'ondown'):
            self.assertFalse([e for e in root.iter(tag) if e.text == '9300'])
        head = lambda n: next(c for c in root.iter('control') if c.get('id') == str(9500 + n) and c.get('type') == 'button')
        first = [(e.get('condition') or '', e.text) for e in clear.findall('ondown')]
        self.assertIn(('!String.IsEmpty(Window().Property(msg.1.title))', '9801'), first)            # Down stops on a message's last part, so all of it shows
        self.assertEqual(first[-1], (None or '', '9101'))
        self.assertTrue(all(condition for condition, _ in first[:-1]))                                # every named row is asked whether it is there
        rows = [e.text for e in head(1).findall('ondown')]
        self.assertLess(rows.index('9802'), rows.index('9803'))
        self.assertEqual(rows[-1], '9501')                                                           # the last on screen stays
        end = next(c for c in root.iter('control') if c.get('id') == '9802' and c.get('type') == 'button')
        self.assertEqual(end.findall('ondown')[-1].text, '9802')
        self.assertIn('9501', [e.text for e in end.findall('onup')])                                 # Up stops on the first part
        self.assertEqual([e.text for e in head(2).findall('onup')][-1], '9002')
        self.assertEqual(head(2).findtext('onleft'), '9101')
        self.assertIn('<visible>Control.HasFocus(9502) | Control.HasFocus(9802)</visible>', out)
        self.assertIn('pill_72.png', out.split("Control.HasFocus(9002)")[0][-400:])     # the blue ring: a pill 4 px larger than the button, behind it
        self.assertEqual(clear.findtext('focusedcolor'), 'FFFFFFFF')
        self.assertIsNone(clear.find('animation'))


class PreparingBoltCard(unittest.TestCase):
    """Approved board v4: the bolt sits in the Preparing card's top-right corner and one grey line under Stop, both only at stage 1 with a method said."""

    def test_the_bolts_and_the_line_show_only_while_it_prepares(self):
        card = ET.fromstring(playontv.card_window().split('\n', 1)[1])
        bolts = [c for c in card.iter('control') if (c.findtext('texture') or '').endswith(('pt_bolt.png', 'pt_bolt_line.png'))]
        self.assertEqual(len(bolts), 2)
        for c in bolts:
            self.assertIn('String.IsEqual(Window.Property(pt.stage),1)', c.findtext('visible'))
        self.assertEqual(bolts[0].find('texture').get('colordiffuse'), playontv.p.GREEN)
        why = [c for c in card.iter('control') if c.findtext('label') == '$INFO[Window.Property(pt.why)]']
        self.assertEqual(len(why), 1)
        self.assertGreater(int(why[0].findtext('top')), 524)       # under Stop (452 + 72)

    def test_the_bolt_images_are_drawn_and_placed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            done = playontv.install(skin)
            self.assertIn('pt_bolt.png', done)
            for name in ('pt_bolt.png', 'pt_bolt_line.png'):
                self.assertTrue((Path(skin) / 'extras/portrait' / name).read_bytes().startswith(b'\x89PNG'))
            self.assertEqual(playontv.install(skin), [])


class PageScrollBar(unittest.TestCase):
    def test_a_page_with_a_scrolling_column_gets_one_slim_bar_linked_to_it(self):
        text = '<window><controls><control type="grouplist" id="9300"><top>0</top></control></controls></window>'
        new = wide.add_scrollbar(text)
        root = ET.fromstring(new)
        bars = [c for c in root.iter('control') if c.get('type') == 'scrollbar']
        self.assertEqual(len(bars), 1)
        column = next(c for c in root.iter('control') if c.get('id') == '9300')
        self.assertEqual(column.findtext('pagecontrol'), bars[0].get('id'))
        self.assertEqual(bars[0].findtext('left'), '1902')
        self.assertEqual(wide.add_scrollbar(new), new)           # once only
        self.assertEqual(wide.add_scrollbar('<window><controls /></window>'), '<window><controls /></window>')   # nothing to scroll: untouched
class LongPageBars(unittest.TestCase):
    def test_favourites_library_and_status_pages_get_a_bar_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '1080i').mkdir()
            page = '<window><controls><control type="grouplist" id="9300"><top>0</top></control></controls></window>'
            for name in wide.BAR_PAGES:
                (Path(tmp) / '1080i' / name).write_text(page, encoding='utf-8')
            self.assertEqual(sorted(wide.install_bars(tmp)), sorted(wide.BAR_PAGES))
            self.assertEqual(wide.install_bars(tmp), [])
            for name in wide.BAR_PAGES:
                root = ET.fromstring((Path(tmp) / '1080i' / name).read_text(encoding='utf-8'))
                self.assertEqual(sum(c.get('type') == 'scrollbar' for c in root.iter('control')), 1)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(wide.install_bars(tmp), [])         # no pages yet: nothing happens
class CustomisePages(unittest.TestCase):
    def test_every_page_has_a_switch_per_row_and_valid_navigation(self):
        for kind in customise.sp.PAGES:
            root = ET.fromstring(customise.window(kind).split('\n', 1)[1])
            ids = {c.get('id') for c in root.iter('control') if c.get('id')}
            rows = customise.sp.flat(kind)
            self.assertTrue(rows)
            for n, row in enumerate(rows):
                if row['kind'] != 'fixed':                        # 'Always on' tabs have nothing to press
                    self.assertIn(str(customise.FIRST + n), ids)
            for tag in ('onup', 'ondown', 'onleft', 'onright'):
                for node in root.iter(tag):
                    self.assertIn(node.text, ids)
            self.assertIn(root.findtext('defaultcontrol'), ids)

    def test_the_rows_are_the_phones_own_switches(self):
        texts = [s['text'] for s in customise.sp.flat('streaming')]
        self.assertIn('Auto select quality', texts)
        tabs = customise.sp.flat('tabs')
        self.assertEqual([s['text'] for s in tabs], ['Home', 'Movies', 'Live', 'TV Shows', 'Library', 'Search', 'Home Rows', 'Movies Rows', 'TV Shows Rows'])
        self.assertEqual([s['text'] for s in tabs if s['kind'] == 'fixed'], ['Home', 'Library', 'Search'])
        self.assertEqual({s['value'] for s in tabs if s['kind'] == 'fixed'}, {'Always on'})

    def test_customisation_and_streaming_are_two_column_pages_that_fit(self):
        for kind in customise.sp.TWO:
            root = ET.fromstring(customise.window(kind).split('\n', 2)[2])
            self.assertEqual(root.find('controls').find('control').findtext('width'), '1920')   # a full page, not a centred sheet
            (lx, left), (rx, right) = customise.columns(kind)
            self.assertEqual((lx, rx), (customise.M, customise.M + customise.COL_W + customise.COL_GAP))
            self.assertEqual(rx + customise.COL_W, 1920 - customise.M)                          # margin to margin
            self.assertTrue(left and right)
            self.assertLessEqual(customise.layout(kind)[1], 1080)
            for box in (c for c in root.iter('control') if c.get('type') == 'textbox'):     # a note of two lines is seen whole (HOME PC, 2026-12-31)
                self.assertGreaterEqual(int(box.findtext('height')), 60)
        (_, left), (_, right) = customise.columns('custom')
        self.assertEqual([c for c, _ in left], ['Tab Bar', 'Rows'])
        self.assertEqual([c for c, _ in right], ['Pages', 'More'])

    def test_two_column_keys_go_across_and_back_is_above(self):
        root = ET.fromstring(customise.window('custom').split('\n', 2)[2])
        node = lambda n: next(c for c in root.iter('control') if c.get('id') == str(customise.FIRST + n))
        rows = customise.sp.flat('custom')
        movies = [r['text'] for r in rows].index('Movies')
        self.assertEqual(root.findtext('defaultcontrol'), str(customise.FIRST + movies))   # Home is 'Always on': focus starts on Movies
        self.assertEqual(node(movies).findtext('onup'), str(customise.CLOSE))
        self.assertTrue(node(movies).findtext('onright'))
        video = [r['text'] for r in rows].index('Video controls')
        self.assertEqual(node(video).findtext('onleft'), str(customise.FIRST + movies))
        library = [r['text'] for r in rows].index('Library')
        self.assertFalse([c for c in root.iter('control') if c.get('id') == str(customise.FIRST + library)])

    def test_the_tab_bar_note_is_the_phones(self):
        self.assertIn('Home, Library and Search are always there', customise.sp.notes('custom')['Tab Bar'])
        self.assertIn('Home, Library and Search are always there', customise.window('custom'))

    def test_inverted_settings_show_on_while_the_skin_setting_is_off(self):
        sw = {'setting': 'Stream.NoSeasonKeep', 'inverted': True}
        self.assertTrue(customise.sp.is_on(sw, lambda name: False))
        self.assertFalse(customise.sp.is_on(sw, lambda name: True))

    def test_the_settings_home_fits_the_screen_with_every_row(self):
        root = ET.fromstring(settings.xml({}).split('\n', 1)[1])
        bottom = 0
        for group in root.find('controls').findall('control'):
            if group.get('type') == 'group':
                bottom = max(bottom, int(group.findtext('top')) + int(group.findtext('height')))
        self.assertLessEqual(bottom, 1080, bottom)

    def test_settings_lists_the_pages(self):
        labels = [r[0] for r in settings.KODI]
        self.assertIn('Customisation', labels)
        for name in ('Streaming', 'Providers', 'Library status'):          # these moved to the Reimagined settings page
            self.assertNotIn(name, labels)
            self.assertIn(name, [row[1][0] for _, items in settings.reimagined_rows({}) for row in items])

    def test_the_customisation_list_is_the_phones(self):
        rows = [r['text'] for r in customise.sp.flat('custom')]
        self.assertEqual(rows, [r['text'] for r in customise.sp.flat('tabs')] + ['Video controls', 'Info page', 'View types', 'Poster badges', 'Skin settings', 'TMDb Helper'])
        for kind in ('tabs', 'controls', 'views'):
            self.assertTrue(customise.sp.flat(kind), kind)

    def test_a_value_label_reads_like_the_skin_does(self):
        self.assertEqual(customise.sp.info_value('$INFO[Skin.String(OSD_Timeout),, s]', lambda label: '5'), '5 s')
        self.assertEqual(customise.sp.info_value('$INFO[Skin.String(OSD_Timeout),, s]', lambda label: ''), '')


class LiveNowKeys(unittest.TestCase):
    def test_the_game_rows_go_up_and_down_with_set_focus(self):
        import sys
        sys.path.insert(0, str(shared_files.LIB))
        sys.path.insert(0, str(shared_files.BOOT))
        import portrait, sports_live_page
        files = sports_live_page.files(portrait)
        page = next(v for k, v in files.items() if k.endswith('IOSSportsLive.xml')).decode('utf-8')
        root = ET.fromstring(wide.live_now(wide.place(page, stretch=True, header=True)))
        row = next(c for c in root.iter('control') if c.get('id') == '9740')
        downs = [n.text for n in row.findall('ondown')]
        self.assertTrue(downs)
        self.assertTrue(all(t.startswith('SetFocus(97') for t in downs), downs)
        up = next(c for c in root.iter('control') if c.get('id') == '9741').findall('onup')
        self.assertIn('SetFocus(9740)', [n.text for n in up])


class SportsSourcesDesktop(unittest.TestCase):
    """The game page's sources as the approved Windows mockup draws them (docs/design/windows-sports-sources-mockups.html, 2026-12-13)."""
    def view(self):
        import sports_source_check as check
        import sports_source_view as v
        srcs = [{'id': 'id%d' % i, 'addon': 'own', 'quality': '720p', 'viewers': 0, 'play': '{}'} for i in range(5)]
        res = {check.source_key(srcs[0]): {'state': check.WORKING, 'height': 720, 'ratio': 6.0, 'mbps': 12.5, 'at': 1.0},
               check.source_key(srcs[1]): {'state': check.WORKING, 'height': 720, 'ratio': 3.0, 'mbps': 5.1, 'at': 1.0},
               check.source_key(srcs[2]): {'state': check.WORKING, 'height': 480, 'ratio': 2.5, 'mbps': 4.8, 'at': 1.0},
               check.source_key(srcs[3]): {'state': check.DEAD, 'at': 1.0}}
        return v, check, srcs, res

    def test_counter_more_line_and_no_note_under_play(self):
        v, check, srcs, res = self.view()
        srcs = srcs[:4]
        done = v.build(srcs, res, 100.0, 1.0, False, True, finished=True, desktop=True)
        self.assertEqual(done['head'], '4 found · 3 work')
        self.assertEqual(done['more'], '1 more did not start. Show it')
        self.assertEqual(len(done['shown']), 3)
        self.assertEqual(done['action'], 'play')
        self.assertEqual(done['note'], '')
        opened = v.build(srcs, res, 100.0, 1.0, False, True, expanded=True, finished=True, desktop=True)
        self.assertEqual([r['pill'] for r in opened['shown']], ['ready', 'ready', 'ready', 'dead'])
        self.assertEqual(opened['shown'][-1]['meta'], 'Did not start')
        self.assertEqual(len(opened['rows']), 4)                    # a tap on the dead row opens its own sheet
        self.assertEqual(len(opened['order']), 3)                   # Play never picks it
        self.assertEqual(opened['more'], 'Hide the ones that did not start')
        phone = v.build(srcs, res, 100.0, 1.0, False, True, finished=True)
        self.assertNotIn('work', phone['head'])                    # the phone keeps its own wording

    def test_while_checking_the_counter_says_found(self):
        v, check, srcs, res = self.view()
        loading = v.build(srcs, res, 2.0, 1.0, True, True, desktop=True)
        self.assertEqual(loading['head'], '5 found')
        self.assertIn('checking', [r['pill'] for r in loading['shown']])

    def test_rows_are_cards_with_a_checking_chip(self):
        import portrait, sports_game_page as g
        text = g.files(portrait)[portrait.FOLDER + '/' + g.WINDOW].decode()
        spec = importlib.util.spec_from_file_location('windows_wide', ROOT / 'migration/windows/ui/wide.py')
        wide = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wide)
        root = ET.fromstring(wide.compact(text, finish=wide.game_page))
        lst = next(c for c in root.iter('control') if c.get('id') == '9300')
        row = next(c for c in lst.findall('control') if (c.findtext('visible') or '').startswith('!String.IsEmpty(Window().Property(source.0.pill))'))
        kids = row.findall('control')
        self.assertIn('row_only.png', kids[0].findtext('texture'))
        flat = ET.tostring(row, encoding='unicode')
        self.assertIn('Measuring speed…', flat)
        self.assertIn('>Checking…<', flat)
        self.assertNotIn('ring.png', flat)                        # no spinner, no faint ring
        self.assertNotIn('source.0.pos', flat)                    # no hairlines
        self.assertNotIn('source.0.pill),waiting)</visible></control><control type="image"><left>', flat.split('Checking')[0][-200:])
        self.assertFalse([c for c in kids if c.get('type') == 'image' and c.findtext('visible') == 'String.IsEqual(Window().Property(source.0.pill),waiting)'])
        self.assertIn('condition="String.IsEqual(Window().Property(source.0.pill),dead)"', flat)
        more = next(c for c in root.iter('control') if c.get('id') == '9012')
        self.assertEqual((more.findtext('left'), more.findtext('width')), ('54', '972'))
        header = ET.tostring(lst.findall('control')[0], encoding='unicode')
        self.assertIn('$INFO[Window().Property(away.name)] v $INFO[Window().Property(home.name)]', header)
        self.assertIn('info.title', header)


class TitlePageKeys(unittest.TestCase):
    """2026-12-24: from Play, Left and Right did nothing, and no title-page control showed that it had the focus."""

    def test_the_action_buttons_are_chained_and_outlined(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('windows_title_keys', ROOT / 'migration/windows/ui/title.py')
        title = importlib.util.module_from_spec(spec); spec.loader.exec_module(title)
        root = ET.fromstring(title.info_xml().encode('utf-8'))
        by_id = {c.get('id'): c for c in root.iter('control') if c.get('type') == 'button'}
        move = lambda i, tag: [t.text for t in by_id[str(i)].findall(tag)]
        chain = (8, 8101, 8102, 8103)
        # Download may be hidden, so Play and Watched name the way round it too; the first visible target wins.
        self.assertEqual((move(8, 'onright'), move(8101, 'onleft')), (['8101', '8102'], ['8']))
        self.assertEqual((move(8101, 'onright'), move(8102, 'onleft')), (['8102'], ['8101', '8']))
        for a, b in zip(chain[2:], chain[3:]):
            self.assertEqual((move(a, 'onright'), move(b, 'onleft')), ([str(b)], [str(a)]))
        rings = [c.findtext('visible') for c in root.iter('control') if c.get('type') == 'image' and c.find('texture') is not None
                 and (c.find('texture').text or '').endswith(title.RING)]
        for node in by_id['8'].findall('ondown'):
            if int(node.text) < 5200:
                self.assertTrue(node.get('condition').startswith(title.NOT_MOVIE), node.get('condition'))
        for ident in chain + (9001, 9010):
            self.assertIn('Control.HasFocus(%d)' % ident, rings)


class DownloadButtonFollowsTheSwitch(unittest.TestCase):
    """Sir, 2026-12-24: Download shows with a debrid service in use or P2P on, and is hidden with neither. One film or episode (ONE) also shows it for free hosted files (Version 1.5)."""
    SHOWN = 'String.IsEmpty(Window(Home).Property(KodiIOS.NoDownload))'
    ONE = 'String.IsEmpty(Window(Home).Property(KodiIOS.NoDownloadOne))'

    def load(self, name):
        spec = importlib.util.spec_from_file_location('windows_dl_%s' % name, ROOT / ('migration/windows/ui/%s.py' % name))
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        return module

    def controls(self, root, ident):
        return [c for c in root.iter('control') if c.get('id') == str(ident)]

    def test_title_page_button_is_hidden_by_the_property(self):
        root = ET.fromstring(self.load('title').info_xml().encode('utf-8'))
        self.assertIn(self.ONE, self.controls(root, 8101)[0].findtext('visible'))

    def test_show_page_button_and_its_arrow_hide_and_the_round_buttons_close_up(self):
        show = self.load('show')
        self.assertEqual(show.p.DOWNLOAD_SHOWN, self.SHOWN)
        page = show.show_list(ET.fromstring(show.p.video_nav('<window/>')))
        hidden_too = [c for c in page.iter('control') if c.find('visible') is not None and self.SHOWN in (c.findtext('visible') or '')]
        arrows = [c for c in hidden_too if c.get('type') == 'image' and 'chevron-down' in (c.findtext('texture') or '')]
        self.assertEqual(len(arrows), 1)
        closed_up = [c for c in page.iter('control') if any(a.get('condition') == '!' + self.SHOWN for a in c.findall('animation'))]
        self.assertEqual(len(closed_up), 2 * len(show.ROUND_IDS))             # each round button and its focus ring

    def test_stream_or_download_question_offers_no_download_and_cancel_moves_up(self):
        watch = self.load('watch')
        root = ET.fromstring(watch.watch_xml().encode('utf-8'))
        parents = {child: parent for parent in root.iter() for child in parent}

        def rules(ident, tag):
            node, out = self.controls(root, ident)[0], []
            while node is not None:
                out += [(v.text if tag == 'visible' else v.get('condition')) for v in node.findall(tag)]
                node = parents.get(node)
            return out
        self.assertIn(self.ONE, rules(watch.DOWNLOAD, 'visible'))
        self.assertNotIn(self.ONE, rules(watch.STREAM, 'visible') + rules(watch.CANCEL, 'visible'))
        self.assertIn('!' + self.ONE, rules(watch.CANCEL, 'animation'))
        down = [(n.get('condition'), n.text) for n in self.controls(root, watch.STREAM)[0].findall('ondown')]
        self.assertEqual(down, [(self.ONE, str(watch.DOWNLOAD)), (None, str(watch.CANCEL))])

    def test_right_click_menu_and_show_header_follow_it_and_one_pace_keeps_its_button(self):
        addon = (shared_files.BOOT / 'addon.xml').read_text(encoding='utf-8')
        item = addon.split('<item library="download.py">')[1].split('</item>')[0]
        kinds = lambda *names: '[%s]' % ' | '.join('String.IsEqual(ListItem.DBType,%s)' % name for name in names)
        self.assertIn('[[%s + %s] | [%s + %s]]' % (self.ONE, kinds('movie', 'episode'), self.SHOWN, kinds('season', 'tvshow')), item)
        show = self.load('show')
        root = ET.fromstring(show.p.video_nav('<window/>'))
        shown = self.controls(root, 9003)[0].findtext('visible')
        self.assertIn('System.HasAddon(plugin.video.elementum) + ' + self.SHOWN, shown)
        # One Pace downloads by its own links, so its half of the rule is untouched.
        self.assertIn('| !String.IsEmpty(Container(50).ListItem.Property(onepace))]', shown)


class WrappedRowsAreChained(unittest.TestCase):
    """2026-12-24: Kodi does not link rows wrapped in a group without an id, so Down never left the first row."""

    def test_each_wrapped_row_names_its_neighbours_and_keeps_what_it_had(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('windows_dpad_chain', ROOT / 'migration/windows/ui/dpad.py')
        dpad = importlib.util.module_from_spec(spec); spec.loader.exec_module(dpad)
        row = lambda i, extra='': '<control type="group"><control type="button" id="%d">%s</control></control>' % (i, extra)
        root = ET.fromstring('<window><controls><control type="grouplist" id="9">%s%s%s</control></controls></window>' % (row(1), row(2, '<onup>7</onup>') + row(2), row(3)))
        self.assertTrue(dpad.chain(root))
        got = {c.get('id'): [(n.tag, n.text) for n in c] for c in root.iter('control') if c.get('type') == 'button'}
        self.assertEqual(got, {'1': [('ondown', '2')], '2': [('onup', '1'), ('ondown', '3')], '3': [('onup', '2')]})


if __name__ == '__main__':
    unittest.main()
