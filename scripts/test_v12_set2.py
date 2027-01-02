"""Version 1.2 Set 2 (settings boards 1-11, Windows): the one keyboard, the Windows buffer defaults, our settings pages, the bug report, the file manager and Live TV helpers.
No Kodi: the pages are checked as XML and the helpers as plain Python."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import os
import re
import sys
import tempfile
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(BOOT))
import buffer_win
import bug_report
import file_manager
import live_settings
import set_controls
import set_page
import set_specs as specs
import set_values


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, shared_files.path(rel))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


keyboard12 = load('v12_keyboard12', 'migration/windows/ui/keyboard12.py')
setpage = load('v12_setpage', 'migration/windows/ui/setpage.py')
import reimagined_wordsui
reimagined_wordsui.read_in_english(setpage, 'page')
settings = load('v12_settings', 'migration/windows/ui/settings.py')


def ids(xml):
    return [int(c.get('id')) for c in ET.fromstring(xml).iter('control') if c.get('id')]


class OneKeyboard(unittest.TestCase):
    """Board 11 screen 3: Kodi's own keyboard dialog is redrawn, so every text box (ours and Kodi's) shows this one."""

    def setUp(self):
        self.xml = keyboard12.window()
        self.ids = ids(self.xml)

    def test_it_is_kodis_keyboard_dialog_and_parses(self):
        self.assertEqual(keyboard12.FILE, 'DialogKeyboard.xml')
        ET.fromstring(self.xml)

    def test_forty_keys_and_every_tool_kodi_needs(self):
        for r in range(4):
            for c in range(10):
                self.assertIn(keyboard12.key_id(r, c), self.ids)
        for ident in (311, 312, 300, 301, 302, 304, 32, 8, 310, keyboard12.PASTE):
            self.assertIn(ident, self.ids, ident)

    def test_no_id_is_used_twice(self):
        focusable = [int(c.get('id')) for c in ET.fromstring(self.xml).iter('control')
                     if c.get('id') and c.get('type') in ('button', 'radiobutton', 'edit', 'togglebutton')]
        self.assertEqual(len(focusable), len(set(focusable)))

    def test_every_key_moves_somewhere_by_arrows(self):
        for c in ET.fromstring(self.xml).iter('control'):
            if c.get('type') in ('button', 'radiobutton') and c.get('id'):
                moves = [c.find(tag) for tag in ('onup', 'ondown', 'onleft', 'onright')]
                self.assertTrue(any(m is not None and m.text for m in moves), c.get('id'))

    def test_done_says_search_on_a_search(self):
        self.assertIn('String.Contains(Control.GetLabel(311),Search)', self.xml)

    def test_it_is_installed_after_the_old_text_box(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertIn('keyboard12.py', text)
        self.assertLess(text.index("ui/keyboard.py'"), text.index('keyboard12.py'))

    def test_install_writes_once(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            self.assertEqual(keyboard12.install(skin), ['DialogKeyboard.xml'])
            self.assertEqual(keyboard12.install(skin), [])

    def test_our_text_boxes_go_through_kodis_input(self):
        gui = types.SimpleNamespace(INPUT_ALPHANUM=0, ALPHANUM_HIDE_INPUT=2, Dialog=mock.Mock())
        gui.Dialog.return_value.input.return_value = 'typed'
        with mock.patch.dict(sys.modules, {'xbmcgui': gui}):
            self.assertEqual(set_controls.type_text('Name', 'a'), 'typed')
            self.assertEqual(gui.Dialog.return_value.input.call_args[0], ('Name', 'a', 0, 0))
            set_controls.type_text('Password', hidden=True)
            self.assertEqual(gui.Dialog.return_value.input.call_args[0][3], 2)
            gui.Dialog.return_value.input.return_value = ''
            self.assertIsNone(set_controls.type_text('Name'))


class PlainTextBox(unittest.TestCase):
    """Sir, 2026-12-23: the on-screen keys only when a remote or controller is used; with a PC keyboard or mouse a plain box, type and press Enter."""

    def setUp(self):
        self.root = ET.fromstring(keyboard12.window())
        self.controls = {int(c.get('id')): c for c in self.root.iter('control') if c.get('id')}

    def test_it_opens_plain_with_the_cursor_in_the_box(self):
        self.assertEqual(self.root.findtext('defaultcontrol'), '312')
        focus = self.controls[312].find('onfocus')
        self.assertEqual((focus.get('condition'), focus.text), (keyboard12.KEYS, 'SetFocus(120)'))        # only with the keys on does it go to q
        for load in self.root.findall('onload'):
            self.assertEqual(load.get('condition'), '!String.IsEmpty(Window(home).Property(KodiWindows.Controller))')
        self.assertEqual([load.text for load in self.root.findall('onload')], ['SetProperty(KodiWindows.KeysShown,1,home)', 'SetFocus(120)'])
        self.assertEqual(self.root.findtext('onunload'), 'ClearProperty(KodiWindows.KeysShown,home)')

    def test_every_key_and_button_belongs_to_one_face(self):
        plain = {keyboard12.PLAIN_PASTE, keyboard12.PLAIN_KEYS, keyboard12.PLAIN_DONE, keyboard12.PLAIN_CLOSE}
        for ident, control in self.controls.items():
            if control.get('type') in ('button', 'radiobutton') and ident != 310:        # Kodi itself shows 310 for hidden text
                self.assertEqual(control.findtext('visible'), keyboard12.PLAIN if ident in plain else keyboard12.KEYS, ident)
        self.assertEqual(self.controls[120].find('visible').get('allowhiddenfocus'), 'true')

    def test_up_and_down_bring_the_keys(self):
        bring = ['SetProperty(KodiWindows.KeysShown,1,home)', 'SetFocus(120)']
        for tag in ('onup', 'ondown'):
            self.assertEqual([t.text for t in self.controls[312].findall(tag)], bring)
        for ident in (9625, 9626, 9627, 9628):
            self.assertEqual([t.text for t in self.controls[ident].findall('ondown')], bring)
        self.assertEqual([t.text for t in self.controls[9626].findall('onclick')], bring)
        self.assertEqual([self.controls[i].findtext('onclick') for i in (9625, 9627, 9628)], ['Action(Paste)', 'Action(Enter)', 'Action(Back)'])


class LastInput(unittest.TestCase):
    def setUp(self):
        self.module = load('v12_last_input', 'migration/windows/service.kodi.windows.bootstrap/last_input.py')
        self.pads, self.tick = {}, 1
        self.last = self.module.Last(lambda: dict(self.pads), lambda: self.tick)

    def test_the_last_one_used_counts(self):
        self.assertFalse(self.last.look())
        self.pads = {'x': None}
        self.assertFalse(self.last.look())                  # only connected
        self.pads = {'x': (1,)}
        self.assertTrue(self.last.look())
        self.pads = {'x': None}
        self.assertTrue(self.last.look())
        self.tick = 2
        self.assertFalse(self.last.look())
        self.pads = {'x': (2,)}
        self.assertTrue(self.last.look())
        self.pads = {}
        self.assertTrue(self.last.look())

    def test_a_device_that_always_says_the_same_is_no_controller(self):
        self.pads = {'joy': (0, 1, 2)}                      # seen on a laptop without a controller
        self.assertFalse(any(self.last.look() for _ in range(5)))

    def test_what_counts_as_pressed(self):
        m = self.module
        self.assertIsNone(m.x_pressed(m.XState(7, 0, 0, 0, 4000, -6000, 0, 0)))           # a worn stick
        self.assertTrue(m.x_pressed(m.XState(7, 0x1000, 0, 0, 0, 0, 0, 0)))
        self.assertEqual([m.stick(*v) for v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))], [0, 1, 2, 3, 4])
        self.assertIsNone(m.joy_pressed(m.JoyInfo(52, 255, 32767, 32767, 0, 0, 0, 0, 0, 0, 65535)))
        self.assertTrue(m.joy_pressed(m.JoyInfo(52, 255, 32767, 32767, 0, 0, 0, 0, 0, 0, 18000)))
        self.assertEqual((__import__('ctypes').sizeof(m.XState), __import__('ctypes').sizeof(m.JoyInfo)), (16, 52))

    def test_the_watcher_sets_the_property_and_logs_no_keys(self):
        states = [({}, 1), ({'x': None}, 1), ({'x': (0x1000,)}, 1), ({'x': None}, 1), ({'x': None}, 5)]
        seen, log, props = [], [], {}
        windows = types.SimpleNamespace(here={'x': 0}, search=lambda: None, pads=lambda: states[0][0], pc=lambda: states[0][1])
        home = types.SimpleNamespace(setProperty=props.__setitem__, clearProperty=lambda k: props.pop(k, None))

        def wait(seconds):
            seen.append(self.module.PROPERTY in props)
            states.pop(0)
            return not states
        monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=wait)
        self.module.run(None, types.SimpleNamespace(Window=lambda n: home), monitor, log.append, windows)
        self.assertEqual(seen, [False, False, True, True, False])
        self.assertEqual(log, ['[kodi-windows] now used: a controller', '[kodi-windows] now used: the PC keyboard or mouse'])
        self.assertEqual(self.module.PROPERTY, keyboard12.LIVE)


class Buffer(unittest.TestCase):
    """Windows buffer 96 MB / 10x, never over a person's choice."""

    def test_kodis_defaults_become_ours(self):
        self.assertEqual(buffer_win.plan({buffer_win.MEMORY: 20, buffer_win.FACTOR: 400}, {}), {buffer_win.MEMORY: 96, buffer_win.FACTOR: 1000})

    def test_a_value_the_person_set_elsewhere_is_kept(self):
        self.assertEqual(buffer_win.plan({buffer_win.MEMORY: 256, buffer_win.FACTOR: 400}, {}), {buffer_win.FACTOR: 1000})

    def test_a_value_chosen_on_our_page_is_never_changed(self):
        marker = {'chosen': {buffer_win.MEMORY: 20}, 'written': dict(buffer_win.OURS)}
        self.assertEqual(buffer_win.plan({buffer_win.MEMORY: 20, buffer_win.FACTOR: 400}, marker), {buffer_win.FACTOR: 1000})

    def test_already_ours_means_nothing_to_do(self):
        self.assertEqual(buffer_win.plan(dict(buffer_win.OURS), {}), {})
        self.assertEqual(buffer_win.plan({}, {}), {})

    def test_choices_are_remembered_and_reset_forgets_them(self):
        with tempfile.TemporaryDirectory() as profile:
            buffer_win.chosen(profile, buffer_win.MEMORY, 192)
            self.assertEqual(buffer_win.read_marker(profile)['chosen'], {buffer_win.MEMORY: 192})
            buffer_win.forget_choices(profile)
            self.assertNotIn('chosen', buffer_win.read_marker(profile))

    def test_apply_writes_through_json_rpc_and_marks_it(self):
        sent = []

        def rpc(raw):
            import json
            call = json.loads(raw)
            sent.append(call)
            if call['method'] == 'Settings.GetSettingValue':
                return json.dumps({'result': {'value': buffer_win.KODI_DEFAULTS[call['params']['setting']]}})
            return json.dumps({'result': True})
        with tempfile.TemporaryDirectory() as profile:
            done = buffer_win.apply(types.SimpleNamespace(executeJSONRPC=rpc), profile)
            self.assertEqual(done, buffer_win.OURS)
            self.assertEqual(buffer_win.read_marker(profile)['written'], buffer_win.OURS)
            self.assertEqual(sorted(c['params']['value'] for c in sent if c['method'] == 'Settings.SetSettingValue'), [96, 1000])

    def test_speed_suggestions_and_words(self):
        self.assertEqual(buffer_win.suggestion(300)[:2], (96, 2000))
        self.assertEqual(buffer_win.suggestion(50)[:2], (96, 1000))
        self.assertEqual(buffer_win.suggestion(5)[:2], (192, 1000))
        self.assertEqual(buffer_win.factor_words(1000), '10×')
        self.assertIn(96, dict(buffer_win.MEMORY_CHOICES))

    def test_the_service_applies_it_at_start(self):
        self.assertIn('buffer_win.apply', (BOOT / 'service.py').read_text(encoding='utf-8'))


class SettingsPages(unittest.TestCase):
    def test_every_settings_row_opens_a_page_we_have(self):
        for row in settings.ROWS if hasattr(settings, 'ROWS') else []:
            found = re.search(r'setpage,(\w+)', row[2])
            if found:
                self.assertIn(found.group(1), specs.PAGES)
        text = (ROOT / 'migration/windows/ui/settings.py').read_text(encoding='utf-8')
        for key in re.findall(r'setpage,(\w+)\)', text):
            self.assertIn(key, specs.PAGES, key)

    def test_games_profiles_and_music_say_coming_soon(self):
        for key in ('games', 'profiles'):
            self.assertIn('soon', specs.PAGES[key]['sections'][0][1])
        self.assertIn('later update', specs.MUSIC_SOON['soon'])

    def test_every_row_has_a_known_kind_and_no_sliders(self):
        for key, page in specs.PAGES.items():
            for entry in page['sections']:
                body = entry[1]
                if isinstance(body, dict):
                    continue
                for row in body:
                    self.assertIn(row.get('level', 'basic'), specs.LEVELS, (key, row))
                    self.assertNotIn('slider', row['kind'], (key, row))

    def test_one_language_choice(self):
        """Player and Interface show the same one Language row; Kodi's separate language settings are not rows of their own."""
        rows = [row for page in specs.PAGES.values() for entry in page['sections'] if not isinstance(entry[1], dict) for row in entry[1]]
        language = [row for row in rows if row['label'] == 'Language' and row['kind'] != 'heading']
        self.assertTrue(language)
        self.assertTrue(all(row is specs.LANGUAGE_ROW for row in language))
        self.assertFalse([row for row in rows if row.get('setting') == 'locale.language'])

    def test_buffering_is_advanced_only(self):
        names = lambda level: [name for name, _ in specs.sections(specs.SERVICES, level)]
        self.assertNotIn('Buffering', names('basic'))
        self.assertIn('Buffering', names('advanced'))
        self.assertIn('Buffering', names('expert'))

    def test_levels_cycle_and_empty_headings_go(self):
        self.assertEqual([specs.next_level(l) for l in specs.LEVELS], ['standard', 'advanced', 'expert', 'basic'])
        rows = [specs.H('A'), specs.H('B', 'expert'), specs.A('x', 'y', level='expert'), specs.H('C'), specs.A('z', 'w')]
        self.assertEqual([r['label'] for r in specs.shown(rows, 'basic')], ['C', 'z'])

    def test_system_information_leads_to_the_one_report_page(self):
        actions = [row.get('action') for entry in specs.SYSINFO['sections'] if not isinstance(entry[1], dict) for row in entry[1]]
        self.assertIn('RunScript(service.kodi.windows.bootstrap,report)', actions)
        self.assertFalse([a for a in actions if 'bug_report' in str(a)])      # its own clean-up was too weak for a file that leaves the PC

    def test_the_credits_at_the_foot_of_more_details(self):
        """Board v1.5/credits-01, A (Sir, 2026-12-31): plain words and two logos under the rows, no stop for the arrow keys."""
        import tools_phone_rules as rules
        root = ET.fromstring(setpage.page())
        group = next(g for g in root.iter('control') if 'sp.credits' in (g.findtext('visible') or ''))
        self.assertEqual({c.get('type') for c in group.iter('control')}, {'group', 'label', 'image'})
        self.assertFalse([c for c in group.iter('control') if c.get('id')])
        said = [c.findtext('label') for c in group if c.get('type') == 'label']
        self.assertEqual(said[0], 'This product uses the TMDB API but is not endorsed or certified by TMDB.')
        self.assertIn('simkl.com', said[1]); self.assertIn('introdb.app', said[2])
        self.assertEqual([c.findtext('texture').rsplit('/', 1)[-1] for c in group if 'brand_' in (c.findtext('texture') or '')], ['brand_tmdb.png', 'brand_simkl.png'])
        self.assertIn(specs.SYSINFO['credits'], [entry[0] for entry in specs.SYSINFO['sections']])
        self.assertFalse([key for key, page in specs.PAGES.items() if page.get('credits') and page is not specs.SYSINFO])
        rows = next(entry[1] for entry in specs.SYSINFO['sections'] if entry[0] == specs.SYSINFO['credits'])
        self.assertLess(setpage.SET_Y + len(rows) * setpage.ROW_H, setpage.CREDITS_Y)      # it covers no row; a longer list has to move it
        self.assertFalse([row for row in rows if row.get('help')])      # the help line stands at the same place
        self.assertLessEqual(setpage.CREDITS_Y + 3 * setpage.CREDIT_H, 1080 - 48)
        from notifications_skin import text_width
        room = int(next(c for c in group if c.get('type') == 'label').findtext('width'))
        self.assertLess(text_width(rules.TMDB, 22), room)

    def test_the_page_window_parses_with_back_and_unique_ids(self):
        xml = setpage.page()
        found = ids(xml)
        self.assertIn(set_page.BACK, found)
        self.assertIn(set_page.SECTIONS, found)
        self.assertIn(set_page.SETTINGS, found)
        focusable = [int(c.get('id')) for c in ET.fromstring(xml).iter('control') if c.get('id') and c.get('type') in ('button', 'list', 'fixedlist', 'panel')]
        self.assertEqual(len(focusable), len(set(focusable)))

    def test_screen_words(self):
        self.assertEqual(set_page.screen_words('1920x1080 @ 59.94Hz - Full Screen'), '1920 × 1080 · 60 Hz')
        self.assertEqual(set_page.screen_words('3840x2160'), '3840 × 2160')
        self.assertEqual(set_page.screen_words(''), '')

    def test_help_rows_open_our_pages(self):
        text = (shared_files.LIB / 'reimagined_settings.py').read_text(encoding='utf-8')
        self.assertIn('RunScript(service.kodi.windows.bootstrap,setpage,sysinfo)', text)
        self.assertIn('RunScript(service.kodi.windows.bootstrap,files)', text)


class BugReport(unittest.TestCase):
    def test_sign_ins_addresses_and_keys_are_removed(self):
        line = 'user me@example.com at 192.168.1.20 token ' + 'a' * 40 + ' ok'
        out = bug_report.scrub(line)
        self.assertNotIn('me@example.com', out)
        self.assertNotIn('192.168.1.20', out)
        self.assertNotIn('a' * 40, out)
        self.assertIn('ok', out)

    def test_a_short_piece_of_a_key_is_removed_too(self):
        # Beta 2: "TMDB API key check passed, using key 1a2b3c4 ..." in an Elementum line left 7 characters of the key
        for line in ('NOTI tmdb TMDB API key check passed, using key 1a2b3c4 ...', 'using key abcdef0 ...', 'token: 9f8e7d6c5b4', 'password = hunter2xyz'):
            out = bug_report.scrub(line)
            for piece in ('1a2b3c4', 'abcdef0', '9f8e7d6c5b4', 'hunter2xyz'):
                self.assertNotIn(piece, out)
        self.assertEqual(bug_report.scrub('TMDB API key check passed'), 'TMDB API key check passed')    # plain words are kept
        self.assertEqual(bug_report.scrub('Checking TMDB API key...'), 'Checking TMDB API key...')


class FileManager(unittest.TestCase):
    def test_kinds_and_sizes(self):
        self.assertEqual([file_manager.kind_of(n) for n in ('a.MKV', 'b.jpg', 'c.flac', 'd.srt', 'e.exe')], ['Video', 'Picture', 'Music', 'Text', 'File'])
        self.assertEqual([file_manager.size_words(n) for n in (12, 1500, 2500000, 12e9)], ['12 bytes', '1.5 KB', '2.5 MB', '12 GB'])

    def test_back_goes_up_a_folder_and_stops_at_the_top(self):
        self.assertEqual(file_manager.parent_of('C:\\Videos\\Films\\', 'C:\\Videos\\'), 'C:\\Videos\\')
        self.assertIsNone(file_manager.parent_of('C:\\Videos\\', 'C:\\Videos\\'))
        self.assertEqual(file_manager.parent_of('smb://nas/share/tv/', 'smb://nas/share/'), 'smb://nas/share/')

    def test_crumb_and_join(self):
        self.assertEqual(file_manager.crumb('Videos', 'C:\\Videos\\', 'C:\\Videos\\Films\\2024\\'), 'Videos › Films › 2024')
        self.assertEqual(file_manager.join('smb://nas/share', 'tv', True), 'smb://nas/share/tv/')


class LiveTV(unittest.TestCase):
    def test_guide_time(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(live_settings.guide_time(folder), 'Not yet')
            path = os.path.join(folder, 'guide.xml')
            open(path, 'w').close()
            now = time.time()
            os.utime(path, (now, now))
            self.assertTrue(live_settings.guide_time(folder, now).startswith('Today '))
            os.utime(path, (now - 86400, now - 86400))
            self.assertEqual(live_settings.guide_time(folder, now), 'Yesterday')

    def test_the_settings_list_has_live_tv_and_games_after_kodis_pages(self):
        self.assertEqual(settings.RIGHT_ORDER[-2:], ('Live TV', 'Games'))



class ComingSoonPages(unittest.TestCase):
    """Boards 5 (Games) and 8 (Profiles): no section list, no Level or Reset, no grey card; bold white Coming soon, a grey line and the white Back pill.
    Boards 1 and 2 (Music): a section of the normal page, the words straight on the page with the same white pill."""

    def setUp(self):
        self.xml = setpage.page()
        self.root = ET.fromstring(self.xml.split('\n', 2)[2])
        self.byid = {c.get('id'): c for c in self.root.iter('control') if c.get('id')}

    def shown_on_a_soon_page(self, control):
        """False when the control, or a group around it, is hidden while sp.page is set."""
        parents = {c: p for p in self.root.iter() for c in p}
        node = control
        while node is not None:
            if re.search(r'(?<!!)' + re.escape(setpage.NOT_PAGE), node.findtext('visible') or ''):
                return False
            node = parents.get(node)
        return True

    def test_games_and_profiles_are_whole_soon_pages_and_music_is_a_section(self):
        self.assertEqual(specs.soon_page(specs.PAGES['games']), 'Games will arrive in a later update.')
        self.assertEqual(specs.soon_page(specs.PAGES['profiles']), 'Profiles will arrive in a later update.')
        for key in ('player', 'media', 'livetv', 'services', 'sysinfo'):
            self.assertEqual(specs.soon_page(specs.PAGES[key]), '', key)
        self.assertIn(('Music', specs.MUSIC_SOON), specs.PLAYER['sections'])
        self.assertIn(('Music', specs.MUSIC_SOON), specs.MEDIA['sections'])

    def test_no_section_list_and_no_level_or_reset_on_a_soon_page(self):
        for ident in (setpage.SECTIONS, setpage.LEVEL, setpage.RESET, setpage.SETTINGS, setpage.SOON_BACK):
            self.assertFalse(self.shown_on_a_soon_page(self.byid[str(ident)]), ident)
        self.assertTrue(self.shown_on_a_soon_page(self.byid[str(setpage.PAGE_BACK)]))

    def test_no_grey_card_and_white_capsule_pills(self):
        for group in self.root.iter('control'):
            visible = group.findtext('visible') or ''
            if group.get('type') == 'group' and (setpage.SOON in visible or visible == setpage.PAGE):
                textures = [i.findtext('texture') for i in group.iter('control') if i.get('type') == 'image']
                self.assertFalse([x for x in textures if 'round_s' in x])               # no card panel behind the words
                pills = [i.find('texture') for i in group.iter('control') if i.get('type') == 'image' and 'pill_90' in i.findtext('texture')]       # board 5 .wbtn: 30 px
                self.assertTrue(pills)
                self.assertTrue(all(x.get('border') == '45' for x in pills))           # a capsule, not a stretched oval
                self.assertIn('FFFFFFFF', [x.get('colordiffuse') for x in pills])
        self.assertIn('[B]Coming soon[/B]', self.xml)
        self.assertNotIn('!!', self.xml)                                                 # no double "not" in a condition
        checked = [g.findtext('visible') for g in self.root.iter('control') if g.get('type') == 'group' and setpage.PAGE in (g.findtext('visible') or '')]
        self.assertIn(setpage.PAGE, checked)

    def test_focus_moves(self):
        nav = lambda ident, tag: [(m.get('condition'), m.text) for m in self.byid[str(ident)].findall(tag)]
        self.assertEqual(nav(setpage.PAGE_BACK, 'onup'), [(None, str(setpage.BACK))])               # Up reaches Back at the top left
        self.assertEqual(nav(setpage.BACK, 'ondown')[0], (setpage.PAGE, str(setpage.PAGE_BACK)))
        self.assertEqual(nav(setpage.SOON_BACK, 'onleft'), [(None, str(setpage.SECTIONS))])         # Music: Left goes to the sections
        code = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        self.assertIn('self.setFocusId(PAGE_BACK)', code)                                            # focus starts on Back
        self.assertIn('if ident in (BACK, PAGE_BACK):', code)                                        # Enter returns to Settings
        self.assertEqual(set_page.PAGE_BACK, setpage.PAGE_BACK)



class BetaOneFixes(unittest.TestCase):
    """Bugs the tester found live on 1.2 beta 1 (8bf7de51)."""

    def test_skip_steps_is_a_list_and_does_not_crash_the_player_page(self):
        row = {'kind': 'kodi', 'setting': 'videoplayer.seeksteps', 'label': 'Skip steps'}
        setting = {'type': 'list', 'value': [-60, -10, 10, 60], 'options': [(10, '10 seconds'), (60, '1 minute'), (-10, '-10 seconds'), (-60, '-1 minute')], 'enabled': True}
        self.assertEqual(set_page.value_words(row, setting), '10 sec up to 1 min')
        self.assertEqual(set_page.row_state(row, {'videoplayer.seeksteps': setting}, lambda name: False)[2], '10 sec up to 1 min')

    def test_odd_values_never_raise(self):
        row = {'kind': 'kodi', 'setting': 'x', 'label': 'X', 'names': {1: 'One'}}
        for value in ([], [[1, 2]], {'a': 1}, None, '', 1, 2.5, ([1], 2)):
            for options in ([], [([1], 'odd')], None, [('a',)]):
                set_page.value_words(row, {'value': value, 'options': options})
        self.assertEqual(set_page.value_words(row, {'value': 1, 'options': []}), 'One')
        self.assertEqual(set_page.value_words(row, {'value': [], 'options': []}), 'None')
        shots = {'setting': 'debug.screenshotpath'}                # the folder's own name, never the whole path
        self.assertEqual([set_page.value_words(shots, {'value': v}) for v in ('D:\\Mine\\Pictures\\', 'D:/Mine/Shots', '')], ['Pictures', 'Shots', 'Not set'])

    def test_every_player_row_survives_a_list_value(self):
        for _, body in specs.PAGES['player']['sections']:
            if not isinstance(body, list):
                continue
            for row in body:
                if row.get('kind') == 'kodi':
                    setting = {'type': 'list', 'value': [1, 2], 'options': [(1, 'a')], 'enabled': True}
                    set_page.row_state(row, {row['setting']: setting}, lambda name: False)

    def test_one_bad_row_is_left_out_not_the_page(self):
        text = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        fill = text[text.index('        def fill('):text.index('        def state(')]
        self.assertIn('except Exception', fill)


def kodi_condition(text, atom):
    """Evaluate a Kodi boolean the way Kodi does: '!' binds to the one term after it, '+' is and, '|' is or, [ ] group. atom(name) answers one test."""
    tokens = re.findall(r'\[|\]|\+|\||!|[A-Za-z][\w.]*(?:\((?:[^()]|\([^()]*\))*\))?(?:\.\w+(?:\(\d+\))?)*', text)
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def take():
        pos[0] += 1
        return tokens[pos[0] - 1]

    def term():
        token = take()
        if token == '!':
            return not term()
        if token == '[':
            value = either()
            take()
            return value
        return atom(token)

    def both():
        value = term()
        while peek() == '+':
            take()
            value = term() and value
        return value

    def either():
        value = both()
        while peek() == '|':
            take()
            value = both() or value
        return value
    return either()


class RowLabels(unittest.TestCase):
    """Beta 1: rows with a value at the right drew only the value (Display, TV guide "Not yet", Music folders "Coming soon"). The name and the value both show."""

    def shown(self, kind, label2):
        layout = ET.fromstring(setpage.page().split('\n', 1)[1]).find(".//control[@id='%d']/itemlayout" % setpage.SETTINGS)

        def atom(name):
            found = re.match(r'String\.IsEqual\(ListItem\.Property\(kind\),(\w+)\)', name)
            if found:
                return found.group(1) == kind
            if name == 'String.IsEmpty(ListItem.Label2)':
                return not label2
            return False

        def visible(node, parents):
            return all(kodi_condition(v.text, atom) for n in parents + [node] for v in n.findall('visible'))
        words = set()

        def walk(node, parents):
            for child in node.findall('control'):
                if not visible(child, parents):
                    continue
                if child.get('type') == 'label':
                    words.add(child.findtext('label'))
                walk(child, parents + [child])
        walk(layout, [])
        return words

    def test_the_condition_reader(self):
        self.assertTrue(kodi_condition('!A + B', lambda n: n == 'B'))
        self.assertFalse(kodi_condition('![A + B]', lambda n: True))
        self.assertTrue(kodi_condition('A | B + C', lambda n: n == 'A'))

    def test_a_value_row_shows_its_name_and_its_value(self):
        for kind in ('value', 'info', 'action'):
            words = self.shown(kind, 'Full screen')
            self.assertIn('$INFO[ListItem.Label]', words, kind)
            # a value row's chevron is part of its value line: "Full screen ›", one grey, right beside it (Advisor, beta 3)
            self.assertIn('$INFO[ListItem.Label2] \u203a' if kind != 'info' else '$INFO[ListItem.Label2]', words, kind)

    def test_a_switch_shows_its_name(self):
        self.assertIn('$INFO[ListItem.Label]', self.shown('switch', ''))

    def test_interface_size_on_screen_and_language_show_name_and_value(self):
        """Beta 1 (settings-06, built before 49a05b6b): Size on screen and Language showed only "100%" and "English". Both are value rows."""
        rows = {r['label']: r for entry in specs.PAGES['interface']['sections'] for r in entry[1] if 'label' in r}
        zoom = rows['Size on screen']
        kind = set_page.row_state(zoom, {zoom['setting']: {'type': 'integer', 'value': 0, 'enabled': True}}, lambda s: False)[0]
        self.assertEqual(kind, 'value')
        self.assertEqual(rows['Language']['kind'], 'language')
        text = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        language = text[text.index("if kind == 'language':"):text.index("if kind == 'clicks':")]
        self.assertIn("return 'value', False,", language)
        for kind in ('value',):
            words = self.shown(kind, '100%')
            self.assertIn('$INFO[ListItem.Label]', words)
            self.assertIn('$INFO[ListItem.Label2] \u203a', words)

    def test_a_long_info_line_without_a_value_runs_across(self):
        self.assertEqual(self.shown('info', ''), {'$INFO[ListItem.Label]', '$INFO[ListItem.Label2]'})


class RowValues(unittest.TestCase):
    """Beta 1: Library status, Where downloads go and Choose channels had no value. They read the same places as their pages, never the network."""

    def fake(self, **modules):
        return mock.patch.dict(sys.modules, {k: types.SimpleNamespace(**v) for k, v in modules.items()})

    def setUp(self):
        patcher = mock.patch.object(set_values, '_ios_lib', lambda: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_library_status_says_how_many_are_ready(self):
        index = {'videos': ['x'] * 3}
        with self.fake(library_index={'load': lambda profile: index, 'counts': lambda i: {'total': 140, 'ready': 130}}):
            self.assertEqual(set_values.words('library', 'P'), '130 ready')
        with self.fake(library_index={'load': lambda profile: {}, 'counts': lambda i: {'total': 0, 'ready': 0}}):
            self.assertEqual(set_values.words('library', 'P'), 'Not checked yet')

    def test_where_downloads_go_names_the_place(self):
        route = dict(per_type=lambda profile: False, drive_signed=lambda: True, premiumize_signed=lambda profile: False, pc_available=lambda: True,
                     current=lambda profile, d, pm, pc: 'drive', LABEL={'drive': 'Google Drive', 'pc': 'This PC'})
        with self.fake(download_route=route):
            self.assertEqual(set_values.words('where', 'P'), 'Google Drive')
        with self.fake(download_route=dict(route, per_type=lambda profile: True)):
            self.assertEqual(set_values.words('where', 'P'), 'Per type')

    def test_choose_channels_counts_from_the_saved_lists_only(self):
        asked = []

        def fetch(profile, source, request, now, saved_ok=False):
            asked.append(saved_ok)
            if source == 'b':
                raise OSError('nothing saved')
            return [{'k': n} for n in range(512)]
        live_tv = dict(sources=lambda profile: ['a', 'b'], fetch=fetch, default_request=None, load=lambda profile: {}, key_of=lambda c: c['k'])
        live_view = dict(merge=lambda raw, health, now: raw, chosen=lambda profile, chans, area: set(range(34)) | {9999}, settings=lambda profile: {'area': ''})
        with self.fake(live_tv=live_tv, live_view=live_view):
            self.assertEqual(set_values.words('channels', 'P'), '34 of 512 shown')
        self.assertEqual(asked, [True, True])

    def test_a_value_that_cannot_be_read_is_empty(self):
        logged = []
        with self.fake(library_index={}):
            self.assertEqual(set_values.words('library', 'P', logged.append), '')
        self.assertEqual(len(logged), 1)

    def test_the_rows_ask_for_them(self):
        media = dict(specs.PAGES['media']['sections'])
        rows = [r for body in media.values() if isinstance(body, list) for r in body]
        self.assertEqual({r['label']: r.get('source') for r in rows if r['label'] in ('Library status', 'Where downloads go')},
                         {'Library status': 'library', 'Where downloads go': 'where'})
        self.assertIn("set_values.words('channels'", (BOOT / 'live_settings.py').read_text(encoding='utf-8'))


class PlayOnTvRows(unittest.TestCase):
    """Beta 1: Services > Play on TV showed YOUR TVS and WHEN SENDING with nothing under them. The rows of board 4 screen 1 always show; nothing is sent."""

    def section(self):
        return next(entry[1] for entry in specs.PAGES['services']['sections'] if entry[0] == 'Play on TV')

    def test_the_rows_of_the_board(self):
        self.assertEqual([r['label'] for r in self.section()], ['Your TVs', 'Your TVs', 'Find TVs on this Wi-Fi', 'When sending', 'TVs that need a different picture'])

    def test_no_saved_tv_still_shows_a_line(self):
        self.assertEqual([(r['kind'], r['label']) for r in set_page.tv_rows([], 'h')], [('info', 'No TVs saved yet')])
        self.assertEqual([(r['kind'], r['label']) for r in set_page.tv_rows([('a', 'Living room TV'), ('b', 'Bedroom TV')], 'h')],
                         [('tv', 'Living room TV'), ('tv', 'Bedroom TV')])

    def test_the_picture_row_always_shows(self):
        self.assertEqual([set_page.h264_words(n) for n in (0, 1, 3)], ['None', '1 TV', '3 TVs'])
        self.assertNotIn("if count else None", (BOOT / 'set_page.py').read_text(encoding='utf-8'))

    def test_find_tvs_does_not_send(self):
        text = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        press = text[text.index("elif kind == 'find_tvs'"):text.index("elif kind == 'h264' and not")]
        self.assertIn('ui.ask(', press)
        self.assertNotIn('playontv_ui.run', press)
        self.assertNotIn('executebuiltin', press)


class SectionRing(unittest.TestCase):
    """Sir (beta 1, System > Display): no blue bar parked on the current section while the focus is in the rows. Only the moving focus ring is blue."""
    BLUES = ('FF0A84FF', 'FF192E44')

    def test_settings_pages_ring_only_with_focus(self):
        root = ET.fromstring(setpage.page().split('\n', 1)[1])
        sections = root.find(".//control[@id='%d']" % setpage.SECTIONS)
        for layout in ('itemlayout', 'focusedlayout'):
            for control in sections.find(layout).iter('control'):
                texture = control.find('texture')
                if texture is None or texture.get('colordiffuse') not in self.BLUES:
                    continue
                self.assertEqual(layout, 'focusedlayout', 'a blue bar on an unfocused section')
                self.assertIn('Control.HasFocus(%d)' % setpage.SECTIONS, control.findtext('visible') or '', 'the ring stays on the current section')

    def test_addon_settings_current_section_is_not_blue_without_focus(self):
        addonsettings = load('v12_ring_addonsettings', 'migration/windows/ui/addonsettings.py')
        root = ET.fromstring(addonsettings.page().split('\n', 1)[1])
        section = root.find(".//control[@id='10']")
        for tag in ('texturenofocus', 'alttexturenofocus'):
            self.assertNotIn(section.find(tag).get('colordiffuse'), self.BLUES, tag)


class AddonDetailStates(unittest.TestCase):
    """Beta 1 (ESA Videos, not installed): Update, Auto-update and "1.4.0 installed" showed. Boards 3 and 5: not installed shows Install, Also installs, From,
    Changelog and Versions only."""

    @classmethod
    def setUpClass(cls):
        cls.ui = load('v12_states_detail', 'migration/windows/ui/addondetail.py')
        cls.root = ET.fromstring(cls.ui.page().split('\n', 2)[2])

    def shown_ids(self, installed, enabled=(6, 8, 9, 10, 12, 13, 14), origin=True):
        def atom(name):
            if name == 'true':
                return True
            if name == self.ui.INSTALLED.split(' ')[0] or name.startswith('String.IsEqual(Control.GetLabel(6)'):
                return installed
            if name.startswith('String.IsEqual(Control.GetLabel(7)'):
                return True
            found = re.match(r'Control\.IsEnabled\((\d+)\)$', name) or re.match(r'Control\.IsVisible\((8)\)$', name)       # Kodi hides 8, it never disables it
            if found:
                return int(found.group(1)) in enabled
            if name == 'String.IsEmpty(ListItem.AddonOrigin)':
                return not origin
            if name.startswith('String.IsEmpty(Window().Property(ad.sheet))'):
                return True
            return False
        shown = set()

        def walk(node):
            for child in node.findall('control'):
                if all(kodi_condition(v.text, atom) for v in child.findall('visible')):
                    if child.get('id'):
                        shown.add(int(child.get('id')))
                    walk(child)
        walk(self.root.find('controls'))
        return shown

    def test_not_installed_shows_install_only(self):
        ui = self.ui
        shown = self.shown_ids(False, enabled=(6, 8, 9, 10, 13, 14))     # as beta 1 showed: Kodi enables 8 and 13 before an add-on is installed
        self.assertIn(ui.INSTALL + ui.LONE, shown)                       # alone in the row: the full-width Install (board addons-03)
        self.assertNotIn(ui.INSTALL, shown)
        self.assertIn(ui.ALSO, shown)
        self.assertIn(ui.LOG, shown)
        self.assertIn(ui.VERSIONS + 10, shown)
        for gone in (ui.UPDATE, ui.CONFIGURE, ui.AUTO, ui.ENABLED, ui.UNINSTALL, ui.DEPS, ui.VERSIONS, ui.OPEN):
            self.assertNotIn(gone, shown, gone)

    def test_installed_with_an_update(self):
        ui = self.ui
        shown = self.shown_ids(True, enabled=(6, 7, 8, 9, 10, 12, 13, 14))
        for there in (ui.OPEN, ui.CONFIGURE, ui.UPDATE, ui.AUTO, ui.ENABLED, ui.UNINSTALL, ui.DEPS, ui.VERSIONS, ui.LOG):
            self.assertIn(there, shown, there)
        for gone in (ui.INSTALL, ui.ALSO, ui.VERSIONS + 10) + tuple(i + ui.LONE for i in (ui.OPEN, ui.UPDATE, ui.INSTALL, ui.TURN_ON_ID)):
            self.assertNotIn(gone, shown, gone)

    def test_a_lone_button_spans_the_left_column(self):
        ui = self.ui
        width = lambda i: int(next(c for c in self.root.iter('control') if c.get('id') == str(i)).findtext('width'))
        for ident in (ui.INSTALL, ui.OPEN, ui.TURN_ON_ID, ui.UPDATE):
            self.assertEqual(width(ident), ui.BTN_W)
            self.assertEqual(width(ident + ui.LONE), ui.LEFT_W)                 # the cards' width
        shown = self.shown_ids(True, enabled=(6, 9, 10, 12, 13, 14))            # installed, Open and Configure: two, half the column each (board addons-03 screen 2)
        self.assertTrue({ui.OPEN + ui.PAIR, ui.CONFIGURE + ui.PAIR} <= shown)
        self.assertFalse({ui.OPEN, ui.CONFIGURE, ui.OPEN + ui.LONE} & shown)
        shown = self.shown_ids(True, enabled=(6, 8, 9, 10, 12, 13, 14))         # Open, Configure and Update: three
        self.assertTrue({ui.OPEN, ui.CONFIGURE, ui.UPDATE} <= shown)
        self.assertFalse({ui.OPEN + ui.PAIR, ui.CONFIGURE + ui.PAIR} & shown)
        shown = self.shown_ids(True, enabled=(6, 10, 12, 13, 14))               # Open alone
        self.assertIn(ui.OPEN + ui.LONE, shown)
        self.assertNotIn(ui.OPEN, shown)

    def test_no_bare_needs_and_no_installed_before_install(self):
        text = self.ui.page()
        self.assertNotIn('>Needs<', text)
        self.assertIn('$INFO[ListItem.AddonVersion]</label>', text)

    def test_description_is_whole_lines(self):
        box = next(c for c in self.root.iter('control') if c.get('type') == 'textbox' and 'AddonDescription' in (c.findtext('label') or ''))
        height = int(box.findtext('height'))
        self.assertEqual(height // self.ui.LINE, self.ui.DESC_LINES)                   # Kodi shows floor(height / line) lines: exactly these
        self.assertLess(height % self.ui.LINE, 1)


class FullPage(unittest.TestCase):
    """Beta 1 on a 3:2 laptop: the add-on store list stopped two-thirds down and the detail page sat in the top part. Lists reach the canvas bottom,
    foot controls are pinned to it, and cards and the detail page are centred on a taller canvas."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        skin = Path(cls.dir.name)
        (skin / '1080i').mkdir()
        for name in V12_PAGES:
            load('v12_full_' + name, 'migration/windows/ui/%s.py' % name).install(str(skin))
        shape = load('v12_full_shape', 'migration/windows/ui/screenshape.py')
        shape.fill_height(str(skin))
        shape.fill_pages(str(skin))
        cls.pages = {f.name: ET.fromstring(f.read_text(encoding='utf-8').split('?>', 1)[1]) for f in (skin / '1080i').glob('*.xml')}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def control(self, page, ident):
        return next(c for c in self.pages[page].iter('control') if c.get('id') == str(ident))

    def test_lists_reach_the_bottom(self):
        for page, ident in (('AddonBrowser.xml', 50), ('IOSSetPage.xml', setpage.SECTIONS), ('IOSSetPage.xml', setpage.SETTINGS),
                            ('DialogAddonSettings.xml', 3), ('IOSAddonsZip.xml', 9100)):
            control = self.control(page, ident)
            self.assertIsNotNone(control.find('bottom'), (page, ident))
            self.assertIsNone(control.find('height'), (page, ident))
        # The add-on's own settings: list 5 is as tall as its rows, inside a group that reaches the bottom, so the last card's round end can follow it.
        root = self.pages['DialogAddonSettings.xml']
        parents = {c: parent for parent in root.iter() for c in parent}
        frame = parents[parents[self.control('DialogAddonSettings.xml', 5)]]
        self.assertEqual(frame.findtext('bottom'), '0')

    def test_foot_controls_are_pinned(self):
        def pinned(page, ident):
            parents = {c: parent for parent in self.pages[page].iter() for c in parent}
            node = self.control(page, ident)
            while node is not None:
                if node.findtext('bottom') == '0' and node.findtext('height') == '1080':
                    return True
                node = parents.get(node)
            return False
        for page, ident in (('IOSSetPage.xml', setpage.LEVEL), ('IOSSetPage.xml', setpage.RESET), ('DialogAddonSettings.xml', 28),
                            ('DialogAddonSettings.xml', 29), ('DialogAddonSettings.xml', 30)):
            self.assertTrue(pinned(page, ident), (page, ident))

    def test_cards_and_the_detail_page_are_centred(self):
        for page in ('IOSAsk.xml', 'IOSChoice.xml', 'IOSNumber.xml', 'DialogKeyboard.xml', 'DialogAddonInfo.xml'):
            centred = [c for c in self.pages[page].iter('control') if c.findtext('centertop') == '50%']
            self.assertTrue(centred, page)

    def test_the_add_on_windows_are_shaped(self):
        shape = load('v12_full_shape2', 'migration/windows/ui/screenshape.py')
        for name in ('AddonBrowser.xml', 'DialogAddonInfo.xml', 'DialogAddonSettings.xml'):
            self.assertIn(name, shape.PAGES)


class ButtonSweep(unittest.TestCase):
    """Advisor 2026-12-23 (Sir: "the install and update buttons needs to be fixed, have him do a full button sweep and fix for pixles"). Every capsule button of
    every 1.2 window: the boards' height (x3), a true capsule, the boards' fills, a bold centred label in the boards' size, and a ring that nothing clips."""

    @classmethod
    def setUpClass(cls):
        cls.capsule = load('v12_sweep_capsule', 'migration/windows/ui/capsule.py')
        cls.dir = tempfile.TemporaryDirectory()
        skin = Path(cls.dir.name)
        (skin / '1080i').mkdir()
        for name in V12_PAGES:
            load('v12_sweep_' + name, 'migration/windows/ui/%s.py' % name).install(str(skin))
        cls.pages = {f.name: ET.fromstring(f.read_text(encoding='utf-8').split('?>', 1)[1]) for f in (skin / '1080i').glob('*.xml')}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def buttons(self):
        """(page, fill image, its label, its ring) for every capsule with a ring."""
        for page, root in self.pages.items():
            parent = {c: pp for pp in root.iter() for c in pp}
            for image in root.iter('control'):
                tex = image.find('texture')
                if image.get('type') != 'image' or tex is None or 'pill_' not in (tex.text or '') or 'HasFocus' in (image.findtext('visible') or ''):
                    continue
                box = tuple(image.findtext(k) for k in ('left', 'top', 'width', 'height'))
                siblings = list(parent[image])
                grow = lambda s, k, d: s.findtext(k) is not None and box[('left', 'top', 'width', 'height').index(k)] is not None and \
                    int(s.findtext(k)) == int(box[('left', 'top', 'width', 'height').index(k)]) + d
                rings = [s for s in siblings if s.get('type') == 'image' and 'HasFocus' in (s.findtext('visible') or '') and s.find('texture').get('colordiffuse') == 'FF0A84FF'
                         and grow(s, 'left', -12) and grow(s, 'top', -12) and grow(s, 'width', 24) and grow(s, 'height', 24)]
                labels = [s for s in siblings if s.get('type') in ('label', 'button', 'radiobutton') and tuple(s.findtext(k) for k in ('left', 'top', 'width', 'height')) == box
                          and (s.findtext('label') or '').strip()]
                if rings:
                    yield page, image, labels, rings, parent

    def test_sizes_fills_and_labels(self):
        cap = self.capsule
        found = 0
        for page, image, labels, rings, _ in self.buttons():
            found += 1
            h = int(image.findtext('height'))
            where = (page, image.findtext('left'), image.findtext('top'))
            self.assertIn(h, (cap.BT_H, cap.ACT_H, cap.WP_H), where)
            self.assertEqual(image.find('texture').get('border'), str(h // 2), where)
            self.assertIn(image.find('texture').get('colordiffuse'), ('FFFFFFFF', cap.GREY, cap.BLUE), where)
            self.assertTrue(labels, where)
            for label in labels:
                self.assertEqual(label.findtext('font'), cap.FONT, where)
                self.assertTrue(label.findtext('label').startswith('[B]'), where)
                if label.get('type') == 'label':
                    self.assertEqual(label.findtext('align'), 'center', where)
                    self.assertEqual(label.findtext('aligny'), 'center', where)
        self.assertGreater(found, 30)

    def test_white_buttons_have_black_words_and_grey_ones_white_or_red(self):
        for page, image, labels, _, _ in self.buttons():
            fill = image.find('texture').get('colordiffuse')
            inks = {(l.findtext('textcolor') or '') for l in labels if l.findtext('textcolor') not in (None, '00FFFFFF')}
            allowed = {'FFFFFFFF': {'FF000000'}, 'FF2C2C2E': {'FFFFFFFF', 'FFFF453A'}, 'FF0A84FF': {'FFFFFFFF'}}[fill]
            self.assertTrue(inks <= allowed, (page, fill, inks))

    def test_rings_are_not_clipped(self):
        for page, image, _, rings, parent in self.buttons():
            node, clipped = image, None
            while node in parent:
                node = parent[node]
                if node.tag == 'control' and node.get('type') == 'grouplist':
                    clipped = node
                    break
            if clipped is None:
                continue
            slot = parent[image]
            for ring in rings:
                self.assertGreaterEqual(int(ring.findtext('left')), 0, page)
                self.assertGreaterEqual(int(ring.findtext('top')), 0, page)
                self.assertLessEqual(int(ring.findtext('top')) + int(ring.findtext('height')), int(slot.findtext('height')), page)
            self.assertGreaterEqual(int(clipped.findtext('height')), int(slot.findtext('height')), page)

    def test_board_widths(self):
        detail = load('v12_sweep_detail', 'migration/windows/ui/addondetail.py')
        self.assertEqual((detail.BTN_W, detail.BTN_H), (256, 90))            # board 3: three .bt across the 272 px column, 8 px apart
        keyboard = load('v12_sweep_keyboard', 'migration/windows/ui/keyboard12.py')
        self.assertEqual(keyboard.CW, 1200)                                    # board 11: the 400 px card
        widths = sorted({int(i.findtext('width')) for page, i, *rest in self.buttons() if page == 'DialogKeyboard.xml' and i.findtext('height') == '90'})
        self.assertEqual(widths, [150, 258, 352])                               # Show; four in the lower row, three in the upper


class StoreSearchField(unittest.TestCase):
    """Board 5: Search repositories on the repositories and on a repository's categories, never above an add-on list."""

    def test_where_the_search_field_shows(self):
        store = load('v12_store_search', 'migration/windows/ui/addonstore.py')

        def shown(path):
            def atom(name):
                found = re.match(r'String\.(StartsWith|Contains|IsEqual)\(Container\.FolderPath,(.*)\)$', name)
                kind, text = found.groups()
                return {'StartsWith': path.startswith, 'Contains': lambda s: s in path, 'IsEqual': lambda s: s == path}[kind](text)
            return kodi_condition(store.HAS_SEARCH, atom)
        self.assertTrue(shown('addons://repos/'))
        self.assertTrue(shown('addons://repos/repository.xbmc.org/'))
        self.assertTrue(shown('addons://repos/repository.xbmc.org/category.lookandfeel/'))
        self.assertFalse(shown('addons://repos/repository.xbmc.org/xbmc.addon.video/'))
        self.assertFalse(shown('addons://repos/repository.xbmc.org/kodi.context.item/'))
        self.assertFalse(shown('addons://outdated/'))


class KeyboardBetaOne(unittest.TestCase):
    """Sir on the 1.2 beta 1 keyboard: it opened on Paste one time and on q another, an empty grey oval sat right of the text, the text box took the focus and
    glowed blue, and from the Add-ons home it opened over My add-ons."""

    @classmethod
    def setUpClass(cls):
        cls.ui = load('v12_kb_beta1', 'migration/windows/ui/keyboard12.py')
        cls.text = cls.ui.window()
        cls.root = ET.fromstring(cls.text.split('\n', 2)[2])

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_it_always_opens_on_the_first_letter(self):
        default = self.root.find('defaultcontrol')                                         # the box, which hands the focus to q when the keys show
        self.assertEqual((default.text, default.get('always')), ('312', 'true'))
        self.assertEqual(self.control(312).findtext('onfocus'), 'SetFocus(120)')
        self.assertEqual(self.control(120).get('type'), 'button')

    def test_with_the_keys_the_text_box_never_keeps_the_focus_and_has_no_ring(self):
        edit = self.control(self.ui.EDIT)
        self.assertEqual(edit.findtext('onfocus'), 'SetFocus(120)')
        rings = [c.findtext('visible') for c in self.root.iter('control') if 'Control.HasFocus(%d)' % self.ui.EDIT in (c.findtext('visible') or '')]
        self.assertEqual(rings, ['%s + Control.HasFocus(%d)' % (self.ui.PLAIN, self.ui.EDIT)])      # only the plain box (Sir, 2026-12-23)
        for ident in range(100, 110):
            self.assertNotIn(self.control(ident).findtext('onup'), (str(self.ui.EDIT),))
        paste = self.control(self.ui.PASTE)
        self.assertEqual([c.text for c in paste.findall('onclick')], ['Action(Paste)'])     # Kodi's keyboard hands Paste to the text box itself

    def test_show_is_drawn_only_while_kodi_shows_it(self):
        self.assertNotIn('Control.IsEnabled(310)', self.text)
        parents = {c: pp for pp in self.root.iter() for c in pp}
        show = self.control(310)
        node = show
        while node in parents:                                                            # in no group with a condition, so Kodi alone decides whether it shows
            node = parents[node]
            self.assertIsNone(node.find('visible'))
        capsules = [c for c in self.root.iter('control') if c.get('type') == 'image' and 'pill_90' in (c.findtext('texture') or '')
                    and c.findtext('left') == show.findtext('left') and c.findtext('top') == show.findtext('top')]
        self.assertTrue(capsules)
        self.assertTrue(all('Control.IsVisible(310)' in (c.findtext('visible') or '') for c in capsules))

    def test_search_from_the_add_ons_home_asks_before_my_add_ons_opens(self):
        events = []

        class Window(object):
            def __init__(self, *args):
                events.append('window')

            def doModal(self):
                events.append('modal %s %s' % (self.mode, self.query))

            def clearProperty(self, key):
                pass

        answers = []

        class Dialog(object):
            def input(self, *args):
                events.append('keyboard')
                return answers.pop(0)
        fake = {'xbmc': types.ModuleType('xbmc'), 'xbmcgui': types.ModuleType('xbmcgui'), 'xbmcaddon': types.ModuleType('xbmcaddon')}
        fake['xbmcgui'].WindowXML, fake['xbmcgui'].Dialog = Window, Dialog
        fake['xbmcaddon'].Addon = lambda *a: types.SimpleNamespace(getAddonInfo=lambda key: '')
        script = load('v12_kb_addons_list', 'migration/windows/service.kodi.windows.bootstrap/addons_list.py')
        with mock.patch.dict('sys.modules', fake):
            answers.append('')
            script.show('search')
            self.assertEqual(events, ['keyboard'])                                         # Close: back on the Add-ons home, no My add-ons
            del events[:]
            answers.append(' tmdb ')
            script.show('search')
            self.assertEqual(events, ['keyboard', 'window', 'modal search tmdb'])
            del events[:]
            script.show('list')
            self.assertEqual(events, ['window', 'modal list '])


class AddonSettingsTitle(unittest.TestCase):
    """Beta 1 (Dailymotion): the add-on settings title read a bare lowercase "settings". Board 4: "<add-on> settings" with its icon."""

    def test_the_name_comes_from_kodis_heading(self):
        title = load('v12_settings_title', 'migration/windows/service.kodi.windows.bootstrap/addon_settings_title.py')
        self.assertEqual(title.name_from_heading('Settings - Dailymotion'), 'Dailymotion')
        self.assertEqual(title.name_from_heading('Einstellungen - TMDb Helper - Beta'), 'TMDb Helper - Beta')
        self.assertEqual(title.name_from_heading('Dailymotion'), 'Dailymotion')
        self.assertEqual(title.name_from_heading(''), '')
        addons = [{'name': 'YouTube', 'thumbnail': 'y.png'}, {'name': 'Dailymotion', 'thumbnail': 'd.png'}]
        self.assertEqual(title.icon_for('Dailymotion', addons), 'd.png')
        self.assertEqual(title.icon_for('Nope', addons), '')

    def test_run_sets_and_the_page_clears(self):
        title = load('v12_settings_title_run', 'migration/windows/service.kodi.windows.bootstrap/addon_settings_title.py')
        props = {}
        xbmc = types.SimpleNamespace(getInfoLabel=lambda label: 'Settings - Dailymotion' if label == 'Control.GetLabel(2)' else '',
                                     executeJSONRPC=lambda text: '{"result": {"addons": [{"name": "Dailymotion", "thumbnail": "d.png"}]}}')
        xbmcgui = types.SimpleNamespace(Window=lambda ident: types.SimpleNamespace(setProperty=props.__setitem__))
        title.run(xbmc, xbmcgui)
        self.assertEqual(props, {title.NAME: 'Dailymotion', title.ICON: 'd.png'})
        page = load('v12_settings_title_page', 'migration/windows/ui/addonsettings.py').page()
        self.assertIn('<onload>RunScript(service.kodi.windows.bootstrap,addon_settings_title)</onload>', page)
        self.assertIn('ClearProperty(kr.addonsettings.name,home)', page)
        self.assertIn('[B]$INFO[Window(Home).Property(kr.addonsettings.name)] settings[/B]', page)
        self.assertIn('[B]$INFO[Control.GetLabel(2)][/B]', page)                     # Kodi's own heading, with the name, until then
        self.assertNotIn('System.AddonTitle(', page)
        service = (BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn("argv[1] == 'addon_settings_title':", service)
        # Beta 2: xbmc was imported in another branch of main(), so here it was a local read before assignment (UnboundLocalError).
        branch = service.split("argv[1] == 'addon_settings_title':", 1)[1].split('return', 1)[0]
        self.assertIn('import xbmc, xbmcgui', branch)
        self.assertLess(branch.index('import xbmc, xbmcgui'), branch.index('addon_settings_title.run('))


class StoreListOnScreen(unittest.TestCase):
    """Advisor after 0f7aa89a: where the list starts under a search field or heading its last row must not run off the screen. View 52 is that list,
    its foot on the screen's; skin timers pick 52 or 50 as Kodi moves between folders."""

    def setUp(self):
        self.store = load('v12_store_view52', 'migration/windows/ui/addonstore.py')
        text = self.store.page()
        self.root = ET.fromstring(text.split('\n', 2)[2])

    def test_view_52_starts_under_the_headings_and_ends_where_50_ends(self):
        lists = {c.get('id'): c for c in self.root.iter('control') if c.get('type') == 'list'}
        self.assertEqual(self.root.findtext('views'), '50,51,52')
        fifty, under = lists['50'], lists['52']
        self.assertEqual(int(under.findtext('top')), self.store.list_top())
        foot = lambda c: int(c.findtext('top')) + int(c.findtext('height'))
        self.assertEqual(foot(under), foot(fifty))
        self.assertTrue(all(int(a.get('end').split(',')[1]) < 0 for a in under.findall('animation')))      # it only ever moves up
        loads = [(o.get('condition'), o.text) for o in self.root.findall('onload')]
        self.assertIn((self.store.UNDER_HEADINGS, 'Container.SetViewMode(52)'), loads)

    def test_the_timers_switch_views_and_merge_once(self):
        fresh = self.store.merge_timers('')
        ET.fromstring(fresh.split('\n', 1)[1])
        self.assertEqual(self.store.merge_timers(fresh), fresh)                    # a second install changes nothing
        other = '<?xml version="1.0" encoding="UTF-8"?>\n<timers><timer><name>skin_own</name></timer></timers>\n'
        merged = self.store.merge_timers(other)
        self.assertIn('skin_own', merged)
        self.assertEqual(self.store.merge_timers(merged), merged)
        timers = ET.fromstring(merged.split('\n', 1)[1]).findall('timer')
        actions = sorted(t.findtext('onstart') for t in timers if t.findtext('onstart'))
        self.assertEqual(actions, ['Container.SetViewMode(50)', 'Container.SetViewMode(52)'])
        for timer in timers:
            if timer.findtext('onstart'):
                self.assertEqual(timer.findtext('stop'), '![%s]' % timer.findtext('start'))


class DescriptionEllipsis(unittest.TestCase):
    """Advisor (e): a description cut at 4 lines ends with "…", never mid-sentence with no mark."""

    def test_a_cut_description_ends_in_an_ellipsis_on_its_last_line(self):
        ui = load('v12_desc_more', 'migration/windows/ui/addondetail.py')
        root = ET.fromstring(ui.page().split('\n', 2)[2] if ui.page().startswith('<?xml') else ui.page())
        box = next(c for c in root.iter('control') if c.get('id') == str(ui.DESC_TEXT))
        self.assertEqual(box.get('type'), 'textbox')
        self.assertIn('ListItem.AddonDescription', box.findtext('label'))
        mark = [c for c in root.iter('control') if c.findtext('label') == '\u2026']
        self.assertEqual(len(mark), 1)
        self.assertEqual(mark[0].findtext('visible'), 'Container(%d).HasNext' % ui.DESC_TEXT)
        top, height = int(box.findtext('top')), int(box.findtext('height'))
        line = int(mark[0].findtext('top'))
        self.assertGreaterEqual(line, top + height - ui.LINE - 2)                    # on the last line
        self.assertLessEqual(line + int(mark[0].findtext('height')), top + height + 1)
        right = int(box.findtext('left')) + int(box.findtext('width'))
        self.assertEqual(int(mark[0].findtext('left')) + int(mark[0].findtext('width')), right)
        cover = next(c for c in root.iter('control') if c.get('type') == 'image' and c.findtext('visible') == mark[0].findtext('visible'))
        self.assertLessEqual(int(cover.findtext('left')), int(mark[0].findtext('left')) - 8)      # the cut word's end is under it, the mark sits after it


class ToastFits(unittest.TestCase):
    """1.2 beta 1: the "Add-on installed" toast was seen cut off at the right edge, caught in the middle of its 620-unit slide in."""

    def test_no_frame_of_the_card_is_past_the_right_edge(self):
        toasts = load('v12_toasts_fit', 'migration/windows/ui/toasts.py')
        root = ET.fromstring(toasts.window().split('\n', 2)[2])
        group = next(c for c in root.iter('control') if c.get('type') == 'group')
        right = int(group.findtext('left')) + int(group.findtext('width'))
        self.assertEqual(right, 1920 - 48)                                   # the board's margin
        for animation in group.findall('animation'):
            if animation.get('effect') == 'slide':
                farthest = max(int(animation.get(k).split(',')[0]) for k in ('start', 'end'))
                self.assertLessEqual(right + farthest, 1920, animation.text)


class AvailableUpdates(unittest.TestCase):
    """Sir, beta 3: 11 updates, three shown, nothing to say there were more. The list fills the page down to Automatic updates and every row can be reached. Since board
    addon-windows-06 the rows are our own (list 53), and a quiet line to the Pre-integrated add-ons is at the foot."""

    def setUp(self):
        self.store = load('v12_store_updates', 'migration/windows/ui/addonstore.py')
        self.root = ET.fromstring(self.store.page().split('\n', 2)[2])
        self.list = next(c for c in self.root.iter('control') if c.get('id') == str(self.store.UPDATES))
        self.assertIsNone(self.list.findtext('height'))

    def rows(self, canvas):
        """Kodi's items on a page (GUIBaseContainer.cpp): whole rows only."""
        return (canvas - int(self.list.findtext('top')) - int(self.list.findtext('bottom'))) // self.store.ROW_H

    def state(self, updates, focus=0, canvas=1080, recent=2, press=''):
        """What the skin's conditions say with so many of the person's updates; Kodi's own list 51 holds eleven others too."""
        known = {'Skin.AspectRatio': {1080: '16:9', 1200: '16:10', 1280: '3:2'}[canvas], 'Container.NumItems': updates + 11, 'Container(53).NumItems': updates,
                 'Container(60).NumItems': recent, 'Container.FolderPath': 'addons://outdated/', 'Window(Home).Property(kw.up.count)': str(updates or ''),
                 'Window(Home).Property(kw.up.press)': press}

        def atom(name):
            found = re.match(r'(\w+)\.(\w+)\((.*)\)$', name)
            kind, args = found.group(2), found.group(3)
            if kind == 'HasFocus':
                return focus == int(args)
            if kind == 'IsEmpty':
                return not known[args]
            left, right = args.rsplit(',', 1)
            return {'IsEqual': lambda: str(known[left]) == right, 'IsGreater': lambda: int(known[left]) > int(right), 'StartsWith': lambda: str(known[left]).startswith(right)}[kind]()
        return lambda text: kodi_condition(text, atom)

    def moved(self, control, true):
        return sum(int(a.get('end').split(',')[1]) for a in control.findall('animation') if a.get('effect') == 'slide' and true(a.get('condition')))

    def around(self, ident):
        """The groups a control is in, outermost first, and itself."""
        parents = {child: parent for parent in self.root.iter() for child in parent}
        here = [next(c for c in self.root.iter('control') if c.get('id') == str(ident))]
        while here[0] in parents:
            here.insert(0, parents[here[0]])
        return [c for c in here if c.tag == 'control']

    def shown(self, ident, true):
        return all(true(v.text) for g in self.around(ident) for v in g.findall('visible'))

    def go(self, ident, way, true):
        """Where an arrow leads: the first <onup> ... whose condition holds."""
        control = self.around(ident)[-1]
        return next((int(t.text) for t in control.findall('on' + way) if not t.get('condition') or true(t.get('condition'))), None)

    def test_whole_rows_only_and_one_more_on_a_taller_screen(self):
        self.assertEqual([self.rows(c) for c in (1080, 1200, 1280)], [4, 5, 5])
        self.assertEqual(self.list.findtext('top'), str(self.store.UPDATES_TOP))

    def test_the_rows_are_the_persons_own(self):
        items = self.list.find('content').findall('item')
        self.assertEqual(len(items), 40)
        self.assertEqual(items[2].findtext('visible'), '!String.IsEmpty(Window(Home).Property(kw.up.3.id))')
        self.assertEqual(items[2].findtext('onclick'), 'RunScript(service.kodi.windows.bootstrap,addons_update,$INFO[Window(Home).Property(kw.up.3.id)])')
        self.assertNotIn('System.AddonUpdateCount', ET.tostring(self.root, encoding='unicode'))

    def test_automatic_updates_moves_up_under_a_short_list_and_nothing_overlaps(self):
        for updates, canvas in [(n, c) for n in (0, 1, 2, 3, 4, 5, 6, 7, 11) for c in (1080, 1200, 1280)]:
            true = self.state(updates, canvas=canvas)
            groups = self.around(self.store.AUTO)
            y = int(groups[-1].findtext('top')) + sum(self.moved(g, true) for g in groups)
            under = self.store.UPDATES_TOP + min(updates, 4 if canvas == 1080 else 5) * self.store.ROW_H
            if updates:
                self.assertEqual(y - under, 18)
            line = canvas - 21 - 60
            self.assertLessEqual(y + int(groups[-1].findtext('height')), line)
            shown = self.shown(self.store.RECENT, true)
            self.assertEqual(shown, updates <= (2 if canvas == 1080 else 3), updates)
            if shown:
                recent = self.around(self.store.RECENT)
                self.assertLessEqual(int(recent[-1].findtext('top')) + int(recent[-1].findtext('height')) + sum(self.moved(g, true) for g in recent), line)

    def test_down_goes_through_every_stop_and_up_comes_back(self):
        s = self.store
        for updates, recent, stops in ((0, 0, [s.CHECK, s.AUTO, s.LINK]), (0, 2, [s.CHECK, s.AUTO, s.RECENT, s.LINK]), (2, 2, [s.ALL, s.UPDATES, s.AUTO, s.RECENT, s.LINK]),
                                       (2, 0, [s.ALL, s.UPDATES, s.AUTO, s.LINK]), (11, 2, [s.ALL, s.UPDATES, s.AUTO, s.LINK])):
            true = self.state(updates, recent=recent)
            self.assertEqual([self.go(a, 'down', true) for a in stops[:-1]], stops[1:], (updates, recent))
            self.assertEqual([self.go(a, 'up', true) for a in stops[1:]], stops[:-1], (updates, recent))
            self.assertEqual(self.go(stops[0], 'up', true), s.BACK)
            self.assertTrue(all(self.shown(a, true) for a in stops))

    def test_the_page_opens_on_its_first_button_unless_a_script_works_in_kodis_list(self):
        kodis = self.around(51)[-1]
        first = lambda *a, **k: [int(re.search(r'\d+', f.text).group()) for f in kodis.findall('onfocus') if self.state(*a, **k)(f.get('condition'))]
        self.assertEqual((first(0), first(2)), ([self.store.CHECK], [self.store.ALL]))
        self.assertEqual((first(2, press='page'), first(0, press='quiet')), ([], []))
        self.assertEqual((kodis.findtext('width'), kodis.findtext('height')), ('1', '1'))

    def test_the_scroll_bar_and_the_round_ends_show_when_there_is_more(self):
        self.assertEqual(self.list.findtext('pagecontrol'), str(self.store.UPDATES_BAR))
        bar = self.around(self.store.UPDATES_BAR)
        cuts = [c for c in self.root.iter('control') if 'st_cut.png' in (c.findtext('texture') or '')]
        for canvas, fits in ((1080, 4), (1200, 5), (1280, 5)):
            for updates in (0, 1, 4, 5, 6, 11):
                true = self.state(updates, canvas=canvas)
                shown = [int(c.findtext('height')) for c in cuts if true(c.findtext('visible'))]
                self.assertEqual((true(bar[-1].findtext('visible')), shown), (updates > fits, [fits * self.store.ROW_H] if updates > fits else []), (canvas, updates))

    def test_the_taller_screens_keep_these_sizes(self):
        shape = load('v12_store_shape', 'migration/windows/ui/screenshape.py')
        root = ET.fromstring(shape.pin_page(self.store.page())[0].split('\n', 2)[2])
        bar = next(c for c in root.iter('control') if c.get('id') == str(self.store.UPDATES_BAR))
        self.assertEqual(bar.findtext('height'), '504')
        self.assertEqual([c.findtext('height') for c in root.iter('control') if 'st_cut.png' in (c.findtext('texture') or '')], ['504', '630'])


class StoreListFillsThePage(unittest.TestCase):
    """Sir after beta 1: "its still not filling the page for video addons". Board 5 screen 4: the add-on list right under the title, down to the foot."""

    def test_an_add_on_list_starts_under_the_title_and_reaches_the_foot(self):
        store = load('v12_store_fill', 'migration/windows/ui/addonstore.py')
        root = ET.fromstring(store.page().split('\n', 2)[2] if store.page().startswith('<?xml') else store.page())
        lst = next(c for c in root.iter('control') if c.get('id') == '50')
        self.assertEqual(int(lst.findtext('top')), 144)
        self.assertLessEqual(1080 - 144 - int(lst.findtext('height')), 60)        # screenshape pins it to the canvas foot
        drop = [a for a in lst.findall('animation') if a.text == 'Conditional']
        self.assertEqual(len(drop), 1)
        self.assertEqual(drop[0].get('condition'), store.ABOVE)
        self.assertEqual(drop[0].get('end'), '0,%d' % (store.list_top() - 144))

        def moved(path):
            def atom(name):
                found = re.match(r'String\.(StartsWith|Contains|IsEqual)\(Container\.FolderPath,(.*)\)$', name)
                kind, text = found.groups()
                return {'StartsWith': path.startswith, 'Contains': lambda s: s in path, 'IsEqual': lambda s: s == path}[kind](text)
            return kodi_condition(store.ABOVE, atom)
        self.assertFalse(moved('addons://repos/repository.xbmc.org/xbmc.addon.video/'))   # the add-on list: under the title
        self.assertTrue(moved('addons://repos/'))                                          # Search repositories and the heading above it
        self.assertTrue(moved('addons://repos/repository.xbmc.org/'))
        self.assertTrue(moved('addons://running/'))


V12_PAGES = ('keyboard12', 'setcontrols', 'setpage', 'addonshome', 'addonslist', 'addondetail', 'addonsettings', 'addonstore', 'addonzip')


class AllVersion12Pages(unittest.TestCase):
    """Sir's beta 1 check (2026-12-23): ovals for pills and "!!" in conditions. Every window 1.2 writes is checked, not one board at a time."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        skin = Path(cls.dir.name)
        (skin / '1080i').mkdir()
        (skin / 'extras/portrait').mkdir(parents=True)
        cls.pages = {}
        for name in V12_PAGES:
            module = load('v12_all_' + name, 'migration/windows/ui/%s.py' % name)
            before = {page.name: page.read_text(encoding='utf-8') for page in (skin / '1080i').glob('*.xml')}
            module.install(str(skin))
            for page in (skin / '1080i').glob('*.xml'):
                text = page.read_text(encoding='utf-8')
                if before.get(page.name) != text:
                    cls.pages['%s/%s' % (name, page.name)] = text
        cls.capsule = load('v12_capsule', 'migration/windows/ui/capsule.py')
        cls.written = cls.capsule.install(str(skin))
        cls.media = skin / 'extras/portrait'

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_every_page_was_written(self):
        self.assertGreaterEqual(len(self.pages), len(V12_PAGES))

    def test_no_double_not(self):
        for name, text in self.pages.items():
            self.assertNotIn('!!', text, name)

    def pills(self):
        for name, text in self.pages.items():
            root = ET.fromstring(text.split('\n', 1)[1])
            for control in root.iter('control'):
                for tag in ('texture', 'texturefocus', 'texturenofocus'):
                    for texture in control.findall(tag):
                        if texture.text and 'pill_' in texture.text:
                            yield name, control, texture

    def test_every_pill_is_a_true_capsule(self):
        """A pill is drawn with pill_<its height>.png and a border of half its height: border 0, or another size, stretches it into an oval."""
        seen = 0
        for name, control, texture in self.pills():
            seen += 1
            height = int(control.findtext('height'))
            where = '%s %s' % (name, ET.tostring(control, encoding='unicode')[:160])
            self.assertEqual(texture.text.rsplit('/', 1)[-1], 'pill_%d.png' % height, where)
            self.assertEqual(texture.get('border'), str(height // 2), where)
        self.assertGreater(seen, 50)

    def test_every_named_pill_is_written(self):
        for name, control, texture in self.pills():
            self.assertTrue((self.media / texture.text.rsplit('/', 1)[-1]).is_file(), name)
        self.assertEqual(self.capsule.install(str(self.media.parents[1])), [])     # once only

    def test_the_pill_file_is_round(self):
        from PIL import Image
        import io
        image = Image.open(io.BytesIO((self.media / 'pill_78.png').read_bytes())).convert('RGBA')
        self.assertEqual(image.size, (78, 78))
        self.assertEqual(image.getpixel((0, 0))[3], 0)        # the corner is clear
        self.assertEqual(image.getpixel((39, 39))[3], 255)    # the middle is filled

    def test_focus_is_a_black_gap_then_the_blue_ring(self):
        ring = self.capsule.focus_ring(5, 100, 100, 300, 78)
        self.assertIn('colordiffuse="FF0A84FF"', ring)
        self.assertIn('colordiffuse="FF000000"', ring)
        self.assertLess(ring.index('FF0A84FF'), ring.index('FF000000'))     # the blue drawn first, the black over it

    def test_fills_follow_the_boards(self):
        keyboard = self.pages['keyboard12/DialogKeyboard.xml']
        self.assertNotIn('FF3A3A3C', keyboard)                            # board 11: keys and buttons are #2C2C2E
        ask = self.pages['setcontrols/IOSAsk.xml']
        self.assertNotIn('<texture border="39" colordiffuse="FFFF453A"', ask)   # the risky button is grey with red words (.wbtn.r)
        self.assertIn('<textcolor>FFFF453A</textcolor>', ask)

    def test_windows_installs_the_capsules_after_the_pages(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertLess(text.index('keyboard12.py'), text.index('capsule.py'))
        self.assertLess(text.index("dpad.problems"), text.index("capsule.py"))    # last, so it also covers what the d-pad pass draws


class UpdatesPage(unittest.TestCase):
    """1.2 board settings-13 (owner 2026-12-23): Check for updates is one page of our own; no plain Kodi box on the way to an update."""

    def setUp(self):
        self.ui = load('v12_updatespage', 'migration/windows/ui/updatespage.py')
        self.root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        import updater
        self.updater = updater

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_every_state_has_its_buttons_and_up_reaches_back(self):
        ui = self.ui
        for ident in (ui.CHECK_AGAIN, ui.CLOSE, ui.UPDATE_NOW, ui.LATER, ui.CANCEL, ui.TRY_AGAIN, ui.BAR, ui.NOTES, ui.SCROLL, ui.BACK):
            self.control(ident)
        for ident in (ui.CHECK_AGAIN, ui.CLOSE, ui.UPDATE_NOW, ui.CANCEL, ui.TRY_AGAIN):
            self.assertEqual(self.control(ident).findtext('onup'), str(ui.BACK), ident)
        downs = {d.get('condition'): d.text for d in self.control(ui.BACK).findall('ondown')}
        self.assertEqual(sorted(downs.values()), sorted(str(i) for i in (ui.CHECK_AGAIN, ui.TRY_AGAIN, ui.UPDATE_NOW, ui.CANCEL)))
        self.assertEqual(self.control(ui.NOTES).findtext('pagecontrol'), str(ui.SCROLL))          # the notes scroll; the buttons never move
        self.assertEqual(self.control(ui.UPDATE_NOW).findtext('onright'), str(ui.SCROLL))         # Right goes into the notes
        self.assertEqual(self.control(ui.SCROLL).findtext('onleft'), str(ui.UPDATE_NOW))          # Left comes back

    def test_the_cards_fit_the_screen(self):
        for c in self.root.iter('control'):
            if c.findtext('left') and c.findtext('width'):
                self.assertLessEqual(int(c.findtext('left')) + int(c.findtext('width')), 1920 + 6, c.get('id'))
            if c.findtext('top') and c.findtext('height'):
                self.assertLessEqual(int(c.findtext('top')) + int(c.findtext('height')), 1080 + 6, c.get('id'))

    def test_notes_leave_out_install_steps_and_the_file_code(self):
        body = ('## New\n- **Four debrid services.** AllDebrid and [TorBox](https://example.invalid).\n- **Smarter downloads.**\n  - The quality card.\n\n'
                '## How to install by hand\n- Run the Setup file\n- sha256: ' + 'a' * 64 + '\n')
        notes = self.updater.release_notes(body)
        self.assertIn('[B][COLOR FFFFFFFF]Four debrid services.[/COLOR][/B] AllDebrid and TorBox.', notes)
        self.assertIn('      \u2022 The quality card.', notes)
        self.assertNotIn('Setup file', notes)
        self.assertNotIn('a' * 64, notes)
        self.assertEqual(self.updater.version_name([{'tag_name': 'windows-224', 'name': 'Version 1.1'}], 224), 'Version 1.1')
        self.assertEqual(self.updater.version_name([], 9), 'Build 9')

    def flow(self, found, script, verified=True, fail_download=False):
        """Run show_page against a fake Kodi (threads run at once). script(page) presses buttons. -> (page, launched, calls)."""
        updater = self.updater
        calls = {'quit': 0, 'popen': []}
        pages = []

        class Window:
            def __init__(self, *args):
                self.props, self.focus, self.closed, self.percent = {}, None, False, None
                self.said = []      # every value in order, also those a later card replaced
                pages.append(self)

            def setProperty(self, key, value):
                self.said.append((key, value))
                self.props[key] = value

            def setFocusId(self, ident):
                self.focus = ident

            def getFocusId(self):
                return self.focus

            def getControl(self, ident):
                page = self
                return types.SimpleNamespace(setPercent=lambda value: setattr(page, 'percent', value))

            def close(self):
                self.closed = True

            def doModal(self):
                self.onInit()
                script(self)

        xbmc = types.SimpleNamespace(LOGWARNING=2, log=lambda *a: None, sleep=lambda ms: None, executebuiltin=lambda c: calls.__setitem__('quit', calls['quit'] + (c == 'Quit')),
                                     Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda seconds=0: False))
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window)

        class Now:
            def __init__(self, target, **kw):
                self.target = target

            def start(self):
                self.target()

        def fake_download(url, dest, size, report):
            if fail_download:
                raise OSError('gone')
            if report(size // 2, size):
                return None
            Path(dest).write_bytes(b'x')
            return Path(dest)
        addon = types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda k: ''))
        with tempfile.TemporaryDirectory() as work, mock.patch('threading.Thread', Now), mock.patch.dict(sys.modules, {'xbmcaddon': addon}), \
                mock.patch.object(updater, 'releases', found if callable(found) else (lambda: found)), \
                mock.patch.object(updater, 'download', fake_download), mock.patch.object(updater, 'verified', lambda *a: verified), \
                mock.patch.object(updater.subprocess, 'Popen', lambda cmd, **kw: calls['popen'].append(cmd)):
            exe = updater.show_page(xbmc, xbmcgui, work, Path(work), 224)
        return pages[0], exe, calls

    RELEASES = [{'tag_name': 'windows-224', 'name': 'Version 1.1', 'assets': []},
                {'tag_name': 'windows-230', 'name': 'Version 1.2', 'body': '- **Add-ons.** A new store.',
                 'assets': [{'name': 'Kodi-Reimagined-Setup-x64.exe', 'browser_download_url': 'https://example.invalid/s.exe', 'size': 488000000,
                             'digest': 'sha256:' + 'b' * 64}]}]

    def test_up_to_date(self):
        page, exe, calls = self.flow(self.RELEASES[:1], lambda page: page.onClick(self.ui.CLOSE))
        self.assertEqual((page.props['up.state'], page.props['up.title'], page.props['up.sub']), ('current', 'You are up to date', 'Version 1.1 \u00b7 checked just now'))
        self.assertEqual(page.focus, self.ui.CHECK_AGAIN)
        self.assertTrue(page.closed)
        self.assertEqual((exe, calls['quit']), (None, 0))

    def test_could_not_check_then_try_again(self):
        answers = [OSError('offline'), self.RELEASES[:1]]

        def found():
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        seen = []

        def script(page):
            seen.append((page.props['up.state'], page.props['up.title'], page.focus))
            page.onClick(self.ui.TRY_AGAIN)
            seen.append(page.props['up.state'])
        self.flow(found, script)
        self.assertEqual(seen, [('nocheck', 'Could not check', self.ui.TRY_AGAIN), 'current'])

    def test_update_now_downloads_checks_and_runs_the_installer(self):
        def script(page):
            self.assertEqual((page.props['up.state'], page.props['up.name'], page.props['up.size'], page.props['up.heading']),
                             ('ready', 'Version 1.2', '488 MB', 'New since Version 1.1'))
            self.assertIn('A new store.', page.props['up.notes'])
            page.onClick(self.ui.UPDATE_NOW)
        page, exe, calls = self.flow(self.RELEASES, script)
        self.assertTrue(page.closed)
        self.assertIn(('up.done', '244 of 488 MB'), page.said)
        self.assertEqual((page.props['up.state'], page.props['up.title'], page.props['up.done']), ('restarting', 'Restarting to update', ''))      # the last card (Sir, 2026-12-27)
        self.assertLess(page.said.index(('up.done', '244 of 488 MB')), page.said.index(('up.state', 'restarting')))
        self.assertEqual(calls['quit'], 1)
        self.assertIn('/SILENT', calls['popen'][0])

    def test_a_bad_file_or_a_broken_download_changes_nothing(self):
        for kw in ({'verified': False}, {'fail_download': True}):
            page, exe, calls = self.flow(self.RELEASES, lambda page: page.onClick(self.ui.UPDATE_NOW), **kw)
            self.assertEqual((page.props['up.state'], page.props['up.title'], page.props['up.sub']), ('failed', 'Update did not finish', 'Nothing was changed.'), kw)
            self.assertEqual((exe, calls['quit'], calls['popen']), (None, 0, []))

    def test_back_while_downloading_cancels_and_changes_nothing(self):
        def script(page):
            page.state = 'downloading'
            page.onAction(types.SimpleNamespace(getId=lambda: 10))
            self.assertTrue(page.stop)
            self.assertFalse(page.closed)
        self.flow(self.RELEASES, script)

    def test_the_button_uses_the_page_not_the_plain_boxes(self):
        source = (BOOT / 'updater.py').read_text(encoding='utf-8')
        page_part = source.split('def show_page(', 1)[1].split('\ndef run(', 1)[0]
        for plain in ('Dialog()', 'DialogProgress', '.yesno(', '.ok('):
            self.assertNotIn(plain, page_part)
        self.assertIn('return show_page(', source.split('\ndef run(', 1)[1])


class EveryUpdateEntryOpensTheWindowsPage(unittest.TestCase):
    """Advisor ruling 5 (settings-13): on Windows every Check for updates (settings.xml check_now, the Settings and navigation rows, the bell notice,
    all of which run check_updates.py) opens the Windows page; the phone updater never runs there."""

    def run_script(self, windows, argv):
        import runpy
        done, ran = [], []
        xbmc = types.SimpleNamespace(getCondVisibility=lambda c: windows and c == 'System.Platform.Windows', executebuiltin=done.append)
        updates = types.SimpleNamespace(run=lambda check_only=False: ran.append(check_only))
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'updates': updates}), mock.patch.object(sys, 'argv', argv):
            runpy.run_path(str(shared_files.BOOT / 'check_updates.py'))
        return done, ran

    def test_windows_opens_the_page_and_never_the_phone_updater(self):
        self.assertEqual(self.run_script(True, ['check_updates.py']), (['RunScript(service.kodi.windows.bootstrap,update)'], []))
        self.assertEqual(self.run_script(True, ['check_updates.py', '--check']), ([], []))        # the Windows service does its own quiet check

    def test_the_phone_is_unchanged(self):
        self.assertEqual(self.run_script(False, ['check_updates.py']), ([], [False]))
        self.assertEqual(self.run_script(False, ['check_updates.py', '--check']), ([], [True]))

    def test_every_entry_runs_that_script(self):
        lib = shared_files.BOOT
        self.assertIn('check_updates.py', (lib / 'resources/settings.xml').read_text(encoding='utf-8'))
        for name in ('portrait.py', 'navigation.py', 'updates.py', 'settings_page.py'):
            self.assertIn('check_updates', (lib / 'resources/lib' / name).read_text(encoding='utf-8'), name)


class ZipChipOpensBoardSix(unittest.TestCase):
    """Advisor ruling 3: AddonBrowser's "Install from zip file" chip opens the approved board-6 page, so addon_zip.py's plain boxes are never reached on Windows."""

    def test_the_chip_and_every_windows_zip_entry_use_the_page(self):
        ui = ROOT / 'migration/windows/ui'
        browser = load('v12_addonbrowser', 'migration/windows/ui/addonbrowser.py')
        chip = dict((c[0], c[1]) for c in browser.CHIPS)['Install from zip file']
        self.assertEqual(chip, 'RunScript(service.kodi.windows.bootstrap,addons_zip)')
        for path in ui.glob('*.py'):
            self.assertNotIn('bootstrap,addon_zip)', path.read_text(encoding='utf-8'), path.name)   # the shared one; addons_zip is the board-6 page


class HoldMenu(unittest.TestCase):
    """1.2 board popups-01 (owner 2026-12-23): a held transfer, conversion or queue row opens our own card on Windows; the phone keeps Kodi's menu."""

    def setUp(self):
        self.ui = load('v12_holdmenu', 'migration/windows/ui/holdmenu.py')
        self.root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        import hold_menu
        self.hm = hold_menu

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_every_card_height_moves_round_and_close_is_reachable(self):
        ui = self.ui
        self.assertEqual((ui.ROW0, ui.CLOSE0, ui.MAX), (self.hm.ROW0, self.hm.CLOSE0, self.hm.MAX))
        for count in range(1, ui.MAX + 1):
            close = self.control(ui.close_id(count))
            self.assertEqual((close.findtext('onup'), close.findtext('ondown')), (str(ui.ROW0 + count - 1), str(ui.ROW0)))
            last = self.control(ui.ROW0 + count - 1)
            downs = {d.get('condition'): d.text for d in last.findall('ondown')}
            self.assertEqual(downs[ui.IS_COUNT(count)], str(ui.close_id(count)))          # Down from the last choice reaches Close
            ups = {u.get('condition'): u.text for u in self.control(ui.ROW0).findall('onup')}
            self.assertEqual(ups[ui.IS_COUNT(count)], str(ui.close_id(count)))            # Up from the first goes round to Close
            top = ui.TOP + ui.slide(count)
            self.assertGreaterEqual(top, 0)
            self.assertLessEqual(top + ui.card_h(count), 1080)
            self.assertAlmostEqual(top + ui.card_h(count) / 2, 540, delta=1)               # in the middle of the screen
        for n in range(ui.MAX - 1):
            self.assertIn(str(ui.ROW0 + n + 1), [d.text for d in self.control(ui.ROW0 + n).findall('ondown')])

    def test_properties_glyphs_and_red(self):
        rows = [('Resume download', 'toggle'), ('Show speed', 'speed'), ('Cancel download', 'cancel')]
        props = self.hm.properties('Show name S1 E3', 'Paused', rows)
        self.assertEqual(props['hm.count'], '3')
        self.assertTrue(props['hm.glyph.0'].endswith('/play.png'))
        self.assertEqual((props['hm.red.0'], props['hm.red.2']), ('', '1'))
        self.assertEqual((props['hm.label.3'], props['hm.glyph.3']), ('', ''))
        self.assertEqual(self.hm.line('down', {'progress': 42}), 'Downloading \u00b7 42%')
        self.assertEqual(self.hm.line('up', {'source': 'debrid'}, 3), 'Copying to Google Drive \u00b7 2 more waiting')
        self.assertEqual(self.hm.line('conv', {'paused': True}), 'Paused')

    def fake(self, windows, press=None):
        menus, shown = [], []

        class Window:
            def __init__(self, *args):
                self.props, self.focus = {}, None
                menus.append(self)

            def setProperty(self, key, value):
                self.props[key] = value

            def setFocusId(self, ident):
                self.focus = ident

            def close(self):
                pass

            def doModal(self):
                self.onInit()
                press(self)
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, Dialog=lambda: types.SimpleNamespace(contextmenu=lambda labels: shown.append(labels) or 0))
        xbmc = types.SimpleNamespace(getCondVisibility=lambda c: windows)
        xbmcvfs = types.SimpleNamespace(exists=lambda path: path.endswith('IOSHoldMenu.xml'))
        return dict(xbmcgui=xbmcgui, xbmc=xbmc, xbmcvfs=xbmcvfs, path=''), menus, shown

    def test_the_phone_keeps_kodis_menu_and_its_words(self):
        kw, menus, shown = self.fake(False)
        self.assertEqual(self.hm.pick('T', 'S', [('Move to top', 'top'), ('Move up', 'up')], phone=['Move to Top', 'Move Up'], **kw), 0)
        self.assertEqual((shown, menus), ([['Move to Top', 'Move Up']], []))

    def test_windows_card_returns_the_choice_close_and_back(self):
        rows = [('Pause download', 'toggle'), ('Cancel download', 'cancel')]
        for press, want in ((lambda m: m.onClick(self.ui.ROW0 + 1), 1), (lambda m: m.onClick(self.ui.close_id(2)), -1),
                            (lambda m: m.onAction(types.SimpleNamespace(getId=lambda: 92)), -1)):
            kw, menus, shown = self.fake(True, press)
            self.assertEqual(self.hm.pick('Show name S1 E3', 'Downloading', rows, **kw), want)
            self.assertEqual((shown, menus[0].focus, menus[0].props['hm.count']), ([], self.ui.ROW0, '2'))

    def test_the_hold_menus_use_it(self):
        lib = shared_files.BOOT
        for rel, uses in (('library_status.py', 2), ('notifications.py', 1), ('resources/lib/tool_windows.py', 2)):
            text = (lib / rel).read_text(encoding='utf-8')
            self.assertNotIn('contextmenu(', text, rel)
            self.assertEqual(text.count('hold_menu.pick('), uses, rel)
        self.assertIn('holdmenu.install(skin)', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class PickList(unittest.TestCase):
    """1.2 board popups-02 (owner 2026-12-23): every "choose one" question on a Windows path is our own card; the phone keeps its Kodi box."""

    def setUp(self):
        self.ui = load('v12_picklist', 'migration/windows/ui/picklist.py')
        self.root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        import pick_list
        self.pl = pick_list

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_one_blue_ring_only_while_the_list_has_the_focus(self):
        # Beta 2: a list draws its focused layout on its current row even while Close has the focus, so the card showed two blue rings at once
        for lines in (0, 1):
            ident = self.ui.LIST2 if lines else self.ui.LIST
            box = self.control(ident)
            layout = box.find('focusedlayout')
            for image in layout.iter('control'):
                texture = image.findtext('texture') or ''
                if 'pop_ring' in texture or ('pop_row' in texture and image.get('type') == 'image' and 'FF0A84FF' in (image.find('texture').get('colordiffuse') or '').upper()):
                    self.assertIn('Control.HasFocus(%d)' % ident, image.findtext('visible') or '', texture)
            plain = box.find('itemlayout')
            self.assertFalse([i for i in plain.iter('control') if 'pop_ring' in (i.findtext('texture') or '')])

    def test_every_shape_reaches_close_and_back_and_stays_in_the_middle(self):
        ui = self.ui
        self.assertEqual((ui.LIST, ui.LIST2, ui.CLOSE0, ui.MAX_ROWS), (self.pl.LIST, self.pl.LIST2, self.pl.CLOSE0, self.pl.MAX_ROWS))
        for lines, n in ui.SHAPES:
            ident = ui.LIST2 if lines else ui.LIST
            box = self.control(ident)
            for move in ('onup', 'ondown'):
                moves = {m.get('condition'): m.text for m in box.findall(move)}
                self.assertEqual(moves[ui.IS_SHAPE(lines, n)], str(ui.close_id(lines, n)), (lines, n, move))
            close = self.control(ui.close_id(lines, n))
            self.assertEqual((close.findtext('onup'), close.findtext('ondown')), (str(ident), str(ident)))
            top = ui.TOP + ui.slide(lines, n)
            self.assertGreaterEqual(top, 0)
            self.assertAlmostEqual(top + ui.card_h(lines, n) / 2, 540, delta=1)
            self.assertEqual(box.findtext('pagecontrol'), str(ui.BAR2 if lines else ui.BAR))
        self.assertEqual(self.pl.shape(3, 0), ('0_3', ''))
        self.assertEqual(self.pl.shape(10, 0), ('0_6', '1'))
        self.assertEqual(self.pl.shape(7, 1), ('1_5', '1'))

    def fake(self, windows, press=None):
        made, boxes = [], []

        class Box:
            def __init__(self):
                self.items, self.at = [], 0

            def reset(self):
                self.items = []

            def addItems(self, items):
                self.items += items

            def selectItem(self, n):
                self.at = n

            def getSelectedPosition(self):
                return self.at

        class Item:
            def __init__(self, label, label2=''):
                self.label, self.label2, self.props = label, label2, {}

            def setProperty(self, key, value):
                self.props[key] = value

        class Window:
            def __init__(self, *args):
                self.props, self.focus, self.box = {}, None, Box()
                made.append(self)

            def setProperty(self, key, value):
                self.props[key] = value

            def getControl(self, ident):
                boxes.append(ident)
                return self.box

            def setFocusId(self, ident):
                self.focus = ident

            def close(self):
                pass

            def doModal(self):
                self.onInit()
                press(self)
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, ListItem=Item, Dialog=lambda: types.SimpleNamespace(select=lambda *a, **k: ('plain', a, k)))
        kw = dict(xbmcgui=xbmcgui, xbmc=types.SimpleNamespace(getCondVisibility=lambda c: windows), xbmcvfs=types.SimpleNamespace(exists=lambda path: True), path='')
        return kw, made, boxes

    def test_the_phone_keeps_its_own_box(self):
        kw, made, _ = self.fake(False)
        self.assertEqual(self.pl.select('Sort by', ['Recent', 'Name'], fallback=lambda: 'theirs', **kw), 'theirs')
        self.assertEqual(self.pl.select('Sort by', ['Recent', 'Name'], preselect=1, **kw), ('plain', ('Sort by', ['Recent', 'Name']), {'preselect': 1}))
        self.assertEqual(made, [])

    def test_windows_card_ticks_the_one_in_use_and_returns_the_pick(self):
        ui = self.ui
        for press, want in ((lambda w: (w.box.selectItem(2), w.onClick(ui.LIST)), 2), (lambda w: w.onClick(ui.close_id(0, 3)), -1),
                            (lambda w: w.onAction(types.SimpleNamespace(getId=lambda: 10)), -1)):
            kw, made, boxes = self.fake(True, press)
            self.assertEqual(self.pl.select('Sort by', ['Recent', 'Name', 'Size'], preselect=0, fallback=lambda: 'phone', **kw), want)
            w = made[0]
            self.assertEqual((w.props['pl.shape'], w.props['pl.long'], w.focus, set(boxes)), ('0_3', '', ui.LIST, {ui.LIST}))
            self.assertEqual([i.props['ticked'] for i in w.box.items], ['1', '', ''])
        kw, made, boxes = self.fake(True, lambda w: w.onClick(ui.LIST2))
        self.pl.select('Automatic updates', ['A', 'B'], details=['one', 'two'], **kw)
        self.assertEqual((made[0].props['pl.shape'], made[0].box.items[1].label2, set(boxes)), ('1_2', 'two', {ui.LIST2}))

    def test_the_windows_paths_use_it(self):
        mig = ROOT / 'migration'
        for rel, uses in (('bundled-bootstrap/library_manager.py', 1), ('bundled-bootstrap/settings_category.py', 1),
                          ('windows/service.kodi.windows.bootstrap/addons_store.py', 2), ('import-overlays/plugin.video.kodi.ios.watch/default.py', 1),
                          ('import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_onepace.py', 1)):
            text = shared_files.path(rel).read_text(encoding='utf-8')
            self.assertEqual(text.count('pick_list.select(') + text.count('picker.select('), uses, rel)
        onepace = (mig / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_onepace.py').read_text(encoding='utf-8')
        self.assertIn('{0: 1, 1: 2}.get(pick, 0)', onepace)          # Continue, Don't ask again, and Close / Back as Cancel
        self.assertIn('picklist.install(skin)', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class LoadingCard(unittest.TestCase):
    """1.2 board popups-03 (owner 2026-12-23): Kodi's progress boxes on Windows paths are our card (screen 3) and corner note (screen 4); Cancel really stops."""

    def setUp(self):
        self.ui = load('v12_loadingcard', 'migration/windows/ui/loadingcard.py')
        import loading
        self.ld = loading

    def test_card_cancel_has_focus_and_the_card_is_centred(self):
        root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        self.assertEqual(root.findtext('defaultcontrol'), str(self.ui.CANCEL))
        self.assertEqual((self.ui.BAR, self.ui.CANCEL), (self.ld.BAR, self.ld.CANCEL))
        self.assertAlmostEqual(self.ui.CY + self.ui.CH / 2, 540, delta=1)
        self.assertEqual(self.ui.BUTTON_Y + self.ui.BT_H + 44, self.ui.CH)

    def test_the_note_is_ours_only_and_keeps_out_of_approved_loaders(self):
        import skin_textures
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            box = Path(skin) / '1080i' / 'DialogExtendedProgressBar.xml'
            box.write_text(skin_textures.hidden_box(skin_textures.LANDSCAPE_MARKER), encoding='utf-8')
            self.assertTrue(self.ui.patch_box(skin))
            self.assertFalse(self.ui.patch_box(skin))                       # once
            text = box.read_text(encoding='utf-8')
            ET.fromstring(text.split('\n', 1)[1])
            for ident in ('30', '31', '32'):
                self.assertIn('id="%s"' % ident, text)                     # Kodi's controls stay (background_box reads them)
        for quiet in ('KodiIOS.SheetHolds', 'KodiIOS.WatchHold', 'IOSOpen.Title', 'Addon.Install.Name'):   # Addon.Install.Name: the add-on page's own install bar
            self.assertIn(quiet, self.ui.NOTE_SHOWN)
        self.assertTrue(self.ui.NOTE_SHOWN.startswith('!String.IsEmpty(Window(home).Property(KodiIOS.Note))'))

    def test_lines(self):
        self.assertEqual(self.ld.lines('Finding Show \u00b7 S01E02 (3 of 9)'), ('Finding Show \u00b7 S01E02', '3 of 9'))
        self.assertEqual(self.ld.lines('22 of 40 \u00b7 Movie name'), ('Movie name', '22 of 40'))
        self.assertEqual(self.ld.lines('Movie name'), ('Movie name', ''))

    def fake(self, windows):
        made, home = [], {}

        class Bar:
            def setPercent(self, n):
                made[-1].percent = n

        class Window:
            def __init__(self, *args):
                self.props, self.shown, self.closed, self.focus, self.percent = {}, False, False, None, None
                made.append(self)

            def setProperty(self, key, value):
                self.props[key] = value

            def getControl(self, ident):
                return Bar()

            def setFocusId(self, ident):
                self.focus = ident

            def show(self):
                self.shown = True
                self.onInit()

            def close(self):
                self.closed = True

        class Real:
            def create(self, *a):
                home['created'] = a

            def close(self):
                home['closed'] = True
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, DialogProgress=lambda: 'plain', DialogProgressBG=Real,
                                        Window=lambda n: types.SimpleNamespace(setProperty=home.__setitem__, clearProperty=lambda k: home.pop(k, None)))
        return dict(xbmcgui=xbmcgui, xbmc=types.SimpleNamespace(getCondVisibility=lambda c: windows), xbmcvfs=types.SimpleNamespace(exists=lambda p: True)), made, home

    def test_the_phone_keeps_kodis_boxes(self):
        kw, made, home = self.fake(False)
        self.assertEqual(self.ld.progress(**kw), 'plain')
        box = self.ld.background(**kw)
        box.create('Preparing', 'Getting this ready')
        self.assertNotIn(self.ld.NOTE, home)

    def test_cancel_and_back_really_stop(self):
        for press in (lambda w: w.onClick(self.ld.CANCEL), lambda w: w.onAction(types.SimpleNamespace(getId=lambda: 92))):
            kw, made, home = self.fake(True)
            card = self.ld.progress(path='', **kw)
            card.create('Favourites', 'Looking up titles')
            card.update(55, '22 of 40 \u00b7 Movie name')
            w = made[0]
            self.assertEqual((w.shown, w.focus, w.props['ld.title'], w.props['ld.sub'], w.props['ld.count'], w.percent),
                             (True, self.ld.CANCEL, 'Looking up titles', 'Movie name', '22 of 40', 55))
            self.assertFalse(card.iscanceled())
            press(w)
            self.assertTrue(card.iscanceled())
            card.close()
            self.assertTrue(w.closed)

    def test_the_plain_circle_waits_behind_the_card(self):
        """Advisor ruling 1: never two loaders. DialogBusy hides while Kodi itself says our card's window is visible: nothing of ours can stay set."""
        kw, made, home = self.fake(True)
        card = self.ld.progress(path='', **kw)
        card.create('Rest of season 2', 'Finding versions')
        self.assertEqual(home, {})
        card.close()
        watch = load('v12_watch', 'migration/windows/ui/watch.py')
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            busy = Path(skin) / '1080i' / 'DialogBusy.xml'
            busy.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<window><controls><control type="group"><width>10</width></control></controls></window>\n', encoding='utf-8')
            self.assertTrue(watch.hide_for_card(Path(skin) / '1080i'))
            self.assertFalse(watch.hide_for_card(Path(skin) / '1080i'))                     # once
            text = busy.read_text(encoding='utf-8')
            self.assertIn('!Window.IsVisible(%s)' % self.ld.WINDOW, text)

    def test_the_note_marks_our_box_while_it_runs(self):
        kw, made, home = self.fake(True)
        box = self.ld.background(**kw)
        box.create('Preparing', 'Getting this ready')
        self.assertEqual((home[self.ld.NOTE], home['created']), ('Preparing\u00a0', ('Preparing\u00a0', 'Getting this ready')))
        box.close()
        self.assertNotIn(self.ld.NOTE, home)

    def test_the_windows_paths_use_it(self):
        mig = ROOT / 'migration'
        for rel, call in (('bundled-bootstrap/download.py', 'loading.progress('), ('bundled-bootstrap/favourites_import_page.py', 'loading.progress('),
                          ('bundled-bootstrap/favourites_manager.py', 'loading.progress('), ('bundled-bootstrap/resources/lib/own_play.py', 'loading.background('),
                          ('windows/service.kodi.windows.bootstrap/file_manager.py', 'loading.background('),
                          ('windows/service.kodi.windows.bootstrap/live_settings.py', 'loading.background('),
                          ('windows/service.kodi.windows.bootstrap/set_page.py', 'loading.background(')):
            self.assertIn(call, shared_files.path(rel).read_text(encoding='utf-8'), rel)
        self.assertIn('loadingcard.install(skin)', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class TextReader(unittest.TestCase):
    """1.2 board popups-04 (owner 2026-12-23): anything you only need to read is our card on Windows; Close has the focus, a long text scrolls."""

    def setUp(self):
        self.ui = load('v12_textreader', 'migration/windows/ui/textreader.py')
        self.root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        import text_reader
        self.tr = text_reader

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_every_height_is_centred_and_close_reaches_the_bar(self):
        ui = self.ui
        self.assertEqual((ui.CLOSE0, ui.BAR, ui.MAX_LINES), (self.tr.CLOSE0, self.tr.BAR, self.tr.MAX_LINES))
        downs = {d.get('condition'): d.text for d in self.control(ui.BAR).findall('ondown')}
        for n in range(1, ui.MAX_LINES + 1):
            top = ui.TOP + ui.slide(n)
            self.assertAlmostEqual(top + ui.card_h(n) / 2, 540, delta=1)
            self.assertGreaterEqual(top, 0)
            close = self.control(ui.close_id(n))
            self.assertEqual(close.find('onup').get('condition'), ui.LONG)
            self.assertEqual(downs[ui.IS_LINES(n)], str(ui.close_id(n)))
        self.assertEqual(self.control(ui.TEXT).findtext('pagecontrol'), str(ui.BAR))
        self.assertEqual(self.control(ui.TEXT).findtext('font'), 'wd_v12_text')
        home = load('v12_home_fonts', 'migration/windows/ui/home.py')
        self.assertEqual(home.LINESPACING['wd_v12_text'], '1.27')                 # the board's 1.55 x 14 px lines

    def test_lines(self):
        self.assertEqual(self.tr.shape('Build 223\n\nSaved\nkodi-log.log\n\nSend this file.'), ('6', ''))
        self.assertEqual(self.tr.shape('\n'.join('Line %d: Movie' % n for n in range(20))), ('12', '1'))
        self.assertEqual(self.tr.count_lines('x' * 170), 3)
        self.assertEqual(self.tr.count_lines('[B]%s[/B]' % ('x' * 84)), 1)          # markup takes no room

    def test_windows_card_and_phone_viewer(self):
        made, viewer = [], []

        class Window:
            def __init__(self, *args):
                self.props, self.focus, self.closed = {}, None, False
                made.append(self)

            def setProperty(self, key, value):
                self.props[key] = value

            def setFocusId(self, ident):
                self.focus = ident

            def close(self):
                self.closed = True

            def doModal(self):
                self.onInit()
                self.onAction(types.SimpleNamespace(getId=lambda: 10))
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, Dialog=lambda: types.SimpleNamespace(textviewer=lambda h, t: viewer.append((h, t))))
        for windows in (True, False):
            self.tr.show('Not found', 'Line 3: A\nLine 8: B', xbmcgui=xbmcgui, xbmc=types.SimpleNamespace(getCondVisibility=lambda c: windows),
                         xbmcvfs=types.SimpleNamespace(exists=lambda p: True), path='')
        w = made[0]
        self.assertEqual((w.props['tr.text'], w.props['tr.lines'], w.props['tr.long'], w.focus, w.closed), ('Line 3: A[CR]Line 8: B', '2', '', self.ui.close_id(2), True))
        self.assertEqual(viewer, [('Not found', 'Line 3: A\nLine 8: B')])

    def test_the_windows_paths_use_it(self):
        boot = shared_files.BOOT
        for rel, uses in (('export_logs.py', 1), ('favourites_import_page.py', 3), ('notifications.py', 1)):
            text = (boot / rel).read_text(encoding='utf-8')
            self.assertEqual(text.count('text_reader.show(') + text.count("__import__('text_reader').show("), uses, rel)
        self.assertEqual((boot / 'favourites_import_page.py').read_text(encoding='utf-8').count('fallback=lambda: dialog.textviewer('), 3)   # Kodi's box off Windows
        self.assertIn('textreader.install(skin)', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class FilePicker(unittest.TestCase):
    """1.2 board popups-05 (owner 2026-12-23): Kodi's browse box on Windows is our picker page, the File manager's places first."""

    FS = {'H:\\Videos\\': (['TV shows', 'Movies', '$RECYCLE'], []), 'H:\\Documents\\': (['Old lists'], ['photo.jpg', 'watch later.txt', 'my-list.txt']),
          'H:\\Videos\\Movies\\': ([], ['a.mkv'])}

    def setUp(self):
        self.ui = load('v12_filepicker', 'migration/windows/ui/filepicker.py')
        self.root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        import file_picker
        self.fp = file_picker

    def state(self, want_file, sub=''):
        isdir = lambda pth: pth.rstrip('\\') in ('H:\\Downloads', 'H:\\Videos', 'H:\\Documents')
        made = []
        return self.fp.State(want_file, '.txt|.text|.md' if want_file else '', sub, lambda d: self.FS.get(d, ([], [])), {'H:\\Documents\\my-list.txt': 2048}.get,
                             made.append, home='H:\\', isdir=isdir, network=[('NAS', 'smb://nas/share')], drive_list=['D:', 'E:']), made

    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_the_first_screen_is_the_places(self):
        st, _ = self.state(False, 'For downloads to This PC')
        self.assertEqual([r['label'] for r in st.rows], ['Downloads', 'Videos', 'Documents', 'Other drives', 'Network folders'])
        self.assertEqual((st.rows[3]['detail'], st.path_line(), st.foot()), ('D:, E: and USB sticks', 'For downloads to This PC', 'one'))
        self.assertEqual([i[2]['edge'] for i in st.items()], ['top', '', '', '', 'bottom'])
        self.assertFalse(st.up())                                      # Back on the first screen closes

    def test_choosing_a_folder(self):
        st, made = self.state(False)
        st.open(1)
        self.assertEqual(([r['label'] for r in st.rows], st.path_line(), st.foot(), st.where()), (['Movies', 'TV shows'], 'This PC \u203a Videos', 'folder', 'H:\\Videos\\'))
        self.assertTrue(st.new_folder('Kodi'))
        self.assertEqual((made, st.where(), st.empty_line()), (['H:\\Videos\\Kodi\\'], 'H:\\Videos\\Kodi\\', 'No folders here.'))
        self.assertTrue(st.up() and st.up())
        self.assertEqual(st.foot(), 'one')
        st.open(4)
        self.assertEqual(([r['path'] for r in st.rows], st.foot()), (['smb://nas/share/'], 'one'))     # network folders: open one to use it

    def test_choosing_a_file(self):
        st, _ = self.state(True)
        st.open(2)
        self.assertEqual([(r['label'], r['detail'], r['dim']) for r in st.rows],
                         [('Old lists', '', False), ('my-list.txt', '2 KB', False), ('watch later.txt', '', False), ('photo.jpg', 'Not a text file', True)])
        self.assertIsNone(st.open(3))                                  # grey: cannot be picked
        self.assertEqual(st.open(1), 'H:\\Documents\\my-list.txt')
        st.up(); st.open(1); st.open(0)
        self.assertEqual((st.rows, st.foot(), st.empty_line(), st.path_line()), ([], 'empty', 'No text files here.', 'This PC \u203a Videos \u203a Movies'))

    def test_page_reach(self):
        ui = self.ui
        self.assertEqual((ui.BACK, ui.LIST, ui.ONE, ui.FOLDER, ui.EMPTY), (self.fp.BACK, self.fp.LIST, self.fp.ONE, self.fp.FOLDER, self.fp.EMPTY))
        box = self.control(ui.LIST)
        self.assertEqual(box.findtext('onup'), str(ui.BACK))
        self.assertEqual({d.get('condition'): d.text for d in box.findall('ondown')}, {ui.IS_FOOT(s): str(ui.FEET[s][0][0]) for s in ui.FEET})
        for shape, (ids, words) in ui.FEET.items():
            for ident in ids:
                ups = {u.get('condition'): u.text for u in self.control(ident).findall('onup')}
                self.assertEqual(ups, {ui.HAS_ROWS: str(ui.LIST), '!' + ui.HAS_ROWS: str(ui.BACK)})
        downs = [d.text for d in self.control(ui.BACK).findall('ondown')]
        self.assertEqual(sorted(downs), sorted([str(ui.LIST)] + [str(ui.FEET[s][0][0]) for s in ui.FEET]))
        self.assertEqual(ui.FOOT_Y + ui.FOOT_H, 1080 - 44)                # the board's 22 px from the bottom
        self.assertLessEqual(ui.LIST_Y + ui.MAX_ROWS * ui.ROW, ui.FOOT_Y)

    def test_the_window_picks_and_the_phone_keeps_kodis_box(self):
        clicks = []

        class Box:
            def reset(self):
                pass

            def addItem(self, item):
                pass

            def getSelectedPosition(self):
                return clicks.pop(0)

        class Window:
            def __init__(self, *args):
                self.props = {}

            def setProperty(self, k, v):
                self.props[k] = v

            def getControl(self, ident):
                return Box()

            def setFocusId(self, ident):
                pass

            def close(self):
                pass

            def doModal(self):
                self.onInit()
                clicks.extend([1, 0])
                self.onClick(self.fp.LIST); self.onClick(self.fp.LIST); self.onClick(self.fp.FOLDER[0])
        Window.fp = self.fp
        item = lambda *a: types.SimpleNamespace(setProperty=lambda k, v: None)
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, ListItem=item, Dialog=lambda: types.SimpleNamespace(browse=lambda *a: 'kodi:' + a[1]))
        st, _ = self.state(False)
        win = lambda w: dict(xbmc=types.SimpleNamespace(getCondVisibility=lambda c: w), xbmcvfs=types.SimpleNamespace(exists=lambda p: True))
        self.assertEqual(self.fp.browse(0, 'Choose a folder', defaultt='old', xbmcgui=xbmcgui, path='', state=st, **win(True)), 'H:\\Videos\\Movies\\')
        self.assertEqual(self.fp.browse(0, 'Choose a folder', xbmcgui=xbmcgui, **win(False)), 'kodi:Choose a folder')

    def test_the_windows_paths_use_it(self):
        mig = ROOT / 'migration'
        for rel in ('bundled-bootstrap/addon_settings.py', 'bundled-bootstrap/download_route_page.py', 'bundled-bootstrap/favourites_import_page.py'):
            self.assertIn('file_picker.browse(', shared_files.path(rel).read_text(encoding='utf-8'), rel)
        for rel in ('windows/service.kodi.windows.bootstrap/addons_zip.py', 'windows/service.kodi.windows.bootstrap/file_manager.py'):
            self.assertIn("module('file_picker')", shared_files.path(rel).read_text(encoding='utf-8'), rel)
        self.assertIn('filepicker.install(skin)', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class StreamFailed(unittest.TestCase):
    """1.2 board popups-06 (owner 2026-12-23): the two stream messages are the approved card, with Try another version / Try again / Close."""

    def setUp(self):
        self.sheet = load('v12_confirmsheet', 'migration/windows/ui/confirmsheet.py')
        import win_dialogs
        self.wd = win_dialogs

    def test_the_card_has_a_third_pill_in_the_same_style(self):
        root = ET.fromstring(self.sheet.window().split('\n', 2)[2])
        three = [g for g in root.iter('control') if g.get('type') == 'group' and '!String.IsEmpty(Window.Property(Confirm.b3))' in (g.findtext('visible') or '')]
        self.assertEqual(len(three), 3)                                     # s, m, l
        for group in three:
            pills = {c.get('id'): (c.findtext('onup'), c.findtext('ondown')) for c in group.iter('control') if c.get('type') == 'button'}
            self.assertEqual(pills, {'9801': ('9803', '9802'), '9802': ('9801', '9803'), '9803': ('9802', '9801')})
        two = [g for g in root.iter('control') if g.get('type') == 'group' and '!String.IsEmpty(Window.Property(Confirm.b2))' in (g.findtext('visible') or '')
               and ' + String.IsEmpty(Window.Property(Confirm.b3))' in g.findtext('visible')]
        self.assertEqual(len(two), 3)                                       # the yes/no cards never show with a third pill

    def test_the_words_and_answers(self):
        seen = []
        real = self.wd.card
        try:
            for picked, no_sources, want in ((0, False, 'another'), (1, False, 'again'), (2, False, ''), (-1, False, ''), (0, True, 'again'), (1, True, '')):
                self.wd.card = lambda *a, **k: (seen.append((a, k)), picked)[1]
                self.assertEqual(self.wd.stream_failed(no_sources), want)
        finally:
            self.wd.card = real
        self.assertEqual(seen[0], (('Stream failed', 'This version could not be opened. Try another one.', 'Try another version', 'Try again'), {'start': 0, 'third': 'Close'}))
        self.assertEqual(seen[-1], (('No sources found', 'Nothing matched this title right now. Try again later.', 'Try again', 'Close'), {'start': 0}))

    def run_watch(self, answers, outcomes, windows=True):
        """outcomes: what each search gives ('pick' / None / 'boom'); dispatch fails while 'bad' is listed for it."""
        import base64
        import json
        calls, oks = [], []

        class Canceled(Exception):
            pass
        searches = list(outcomes)

        def resolved(*a):
            calls.append('search')
            got = searches.pop(0)
            if got == 'boom':
                raise RuntimeError('x')
            return {'n': len(calls)} if got else None

        def dispatch(selected):
            calls.append('play')
            if calls.count('play') == 1 and 'bad' in outcomes:
                raise RuntimeError('y')
        hooks = types.SimpleNamespace(_resolved=resolved, dispatch=dispatch, broker=lambda: types.SimpleNamespace(Canceled=Canceled))
        mods = {'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGWARNING=2), 'xbmcgui': types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(ok=lambda h, m: oks.append(m))),
                'source_match': types.SimpleNamespace(expected=lambda *a, **k: {}), 'umbrella_picker': types.SimpleNamespace(load=lambda: None),
                'provider_fallback_hooks': hooks, 'win_dialogs': types.SimpleNamespace(stream_failed=lambda no: answers.pop(0))}
        saved = {k: sys.modules.get(k) for k in mods}
        sys.modules.update(mods)
        try:
            watch = load('v12_source_watch', 'migration/bundled-bootstrap/source_watch.py')
            watch.os = types.SimpleNamespace(name='nt' if windows else 'posix')
            argv = sys.argv
            sys.argv = ['x', base64.urlsafe_b64encode(json.dumps({'kind': 'movie', 'title': 'Movie name', 'tmdb': 1}).encode()).decode()]
            try:
                watch.run()
            finally:
                sys.argv = argv
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        return calls, oks

    def test_try_again_and_another_version(self):
        self.assertEqual(self.run_watch(['again'], ['pick', 'bad'])[0], ['search', 'play', 'play'])                 # the same version once more
        self.assertEqual(self.run_watch(['another'], ['pick', 'pick', 'bad'])[0], ['search', 'play', 'search', 'play'])   # the versions again
        self.assertEqual(self.run_watch([''], ['pick', 'bad'])[0], ['search', 'play'])                               # Close
        self.assertEqual(self.run_watch(['again', ''], [None, None])[0], ['search', 'search'])                      # nothing to play: Try again, then Close
        self.assertEqual(self.run_watch(['again'], ['boom', 'pick'])[0], ['search', 'search', 'play'])              # no version yet: search again

    def test_the_phone_keeps_kodis_box(self):
        self.assertEqual(self.run_watch([], [None], windows=False), (['search'], ['No matching sources were found. Try again later.']))
        self.assertEqual(self.run_watch([], ['boom'], windows=False), (['search'], ['This source could not be opened. Try another version.']))


class Resolution(unittest.TestCase):
    """System > Display > Resolution (Sir, 2026-12-23). The names are the PC's own (tester, beta 2, Settings.GetSettings): sizes only, a "p" and a space after them."""
    OPTIONS = [(26, '640x480p '), (116, '1600x1200p '), (140, '1920x1080p '), (176, '2560x1600p '), (182, '2560x1920p '), (20, '2880x1920p ')]

    def test_the_row_reads_size_and_rate_now(self):
        self.assertEqual(set_values.resolution_words(self.OPTIONS, 20, '2880x1920 @ 60.00 Hz - Full screen'), '2880 \u00d7 1920 \u00b7 60 Hz')
        self.assertEqual(set_values.resolution_words(self.OPTIONS, 20, '2880x1920 @ 59.94 Hz'), '2880 \u00d7 1920 \u00b7 59.94 Hz')
        for label in ('', 'Busy', '2880x1920', '1920x1080 @ 60.00 Hz'):                 # no rate, or another size's: never a guess
            self.assertEqual(set_values.resolution_words(self.OPTIONS, 20, label), '2880 \u00d7 1920')
        self.assertEqual(set_values.resolution_words([], 16, ''), '')

    def test_the_list_is_largest_first_and_plain(self):
        self.assertEqual(set_values.resolution_choices(self.OPTIONS), [
            (20, '2880 \u00d7 1920'), (182, '2560 \u00d7 1920'), (176, '2560 \u00d7 1600'), (140, '1920 \u00d7 1080'), (116, '1600 \u00d7 1200'), (26, '640 \u00d7 480')])
        names = [n for _, n in set_values.resolution_choices([(1, '1920x1080p '), (2, '1920x1080p '), (3, '1920x1080i ')])]
        self.assertEqual(len(set(names)), 3)

    def test_the_old_rate_setting_is_gone(self):
        for name in ('set_page.py', 'set_values.py', 'set_specs.py'):
            text = (BOOT / name).read_text(encoding='utf-8')
            self.assertNotIn('screenmode', text)
            self.assertNotIn('Refresh rate', text)
        self.assertIn('keep_or_undo(row', (BOOT / 'set_page.py').read_text(encoding='utf-8'))


class RowsAfterAChangeOfScreen(unittest.TestCase):
    """After Kodi went to another screen and back its page knew the rows, but did not draw them until the next key (7 of 30 times, 2026-12-31). Hidden and shown once they are drawn."""

    def pressed(self, setting):
        did, pages = [], []
        rows = types.SimpleNamespace(getSelectedPosition=lambda: 0, setVisible=lambda on: did.append('shown' if on else 'hidden'))

        class Window(object):
            def __init__(self, *args):
                pages.append(self)

            def doModal(self):
                self.rows = [({'setting': setting}, None)]
                self.press, self.fill = lambda *a: did.append('pressed'), lambda *a: did.append('filled')
                self.onClick(set_page.SETTINGS)

            def getControl(self, ident):
                return rows

            def setFocusId(self, ident):
                did.append('focus %d' % ident)
        kodi = {'xbmc': types.SimpleNamespace(sleep=lambda ms: did.append('wait')), 'xbmcgui': types.SimpleNamespace(WindowXML=Window),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda *a: types.SimpleNamespace(getAddonInfo=lambda key: '')), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: path),
                'set_extra': types.SimpleNamespace(allowed=lambda xbmc: True)}
        with mock.patch.dict(sys.modules, kodi), mock.patch.object(set_page, 'PROFILE', '', create=True):
            set_page.show('system')
        self.assertEqual(len(pages), 1)
        return did

    def test_the_rows_are_drawn_again_and_then_chosen(self):
        for setting in set_page.SCREEN:
            self.assertEqual(self.pressed(setting), ['pressed', 'filled', 'hidden', 'wait', 'shown', 'wait', 'focus %d' % set_page.SETTINGS])

    def test_any_other_row_stays_as_it_is(self):
        self.assertEqual(self.pressed('videoscreen.blankdisplays'), ['pressed', 'filled'])


class AQuestionThatAnswersItself(unittest.TestCase):
    """"Keep these screen settings?" left alone (HOME PC, 2026-12-31: the box went, the app stayed full screen). Kodi's Dialog.Close takes a box off the screen, but the code behind it goes on
    waiting for its answer for ever: nothing was undone and the page behind it did nothing more. Only the box's own close() ends it."""

    def box(self, act=None):
        """A box as Kodi's: doModal comes back after close(), and after nothing else. act(box): the person, in an own thread."""
        import threading
        seen = {'words': [], 'closed': 0}

        class Box(object):
            def __init__(self, *args):
                self.gone = threading.Event()

            def setProperty(self, key, value):
                if key == 'sa.text':
                    seen['words'].append(value)

            def setFocusId(self, ident):
                pass

            def close(self):
                seen['closed'] += 1
                self.gone.set()

            def doModal(self):
                self.onInit()
                if act:
                    threading.Thread(target=act, args=(self,), daemon=True).start()
                seen['came back'] = self.gone.wait(8)
        gui = types.SimpleNamespace(WindowXMLDialog=Box)
        return seen, mock.patch.dict(sys.modules, {'xbmcgui': gui}), mock.patch.object(set_controls, '_dialog', lambda name, cls: cls())

    def test_left_alone_it_counts_down_and_says_no(self):
        seen, gui, dialog = self.box()
        with gui, dialog:
            self.assertIs(set_controls.ask('Keep?', 'Going back in 3 seconds.', 'Go back', 'Keep', seconds=3), False)
        self.assertTrue(seen['came back'])
        self.assertEqual(seen['words'], ['Going back in 3 seconds.', 'Going back in 2 seconds.', 'Going back in 1 seconds.'])
        self.assertEqual(seen['closed'], 1)

    def test_an_answer_ends_the_count(self):
        seen, gui, dialog = self.box(lambda box: box.onClick(set_controls.B2))
        with gui, dialog:
            self.assertIs(set_controls.ask('Keep?', 'Going back in 2 seconds.', 'Go back', 'Keep', seconds=2), True)
        time.sleep(2.4)
        self.assertEqual(seen['closed'], 1)      # by the person, never again by the count

    def test_a_question_without_a_time_waits(self):
        seen, gui, dialog = self.box(lambda box: (time.sleep(1.5), box.onClick(set_controls.B1)))
        with gui, dialog:
            self.assertIs(set_controls.ask('Reset?', 'All of it.', 'Cancel', 'Reset'), False)
        self.assertEqual((seen['words'], seen['closed']), (['All of it.'], 1))

    def test_the_screen_question_closes_itself(self):
        text = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        self.assertNotIn('Dialog.Close(', text)
        self.assertIn("'Going back in 10 seconds.', 'Go back', 'Keep', seconds=10)", text)


class PlainValues(unittest.TestCase):
    def test_every_first_card_starts_at_the_same_height(self):
        """The heading's room is always there, also where it has no words (System > Controls stood higher than the rest)."""
        for key, page in specs.PAGES.items():
            for section in page['sections']:
                if isinstance(section[1], list):
                    self.assertEqual(section[1][0]['kind'], 'heading', (key, section[0]))

    def test_words_a_person_can_read(self):
        words = lambda setting, value, options=(): set_values.plain_words(setting, value, list(options))
        self.assertEqual(words('videoplayer.seeksteps', [-600, -60, -10, 10, 30, 60, 180, 300, 600]), '10 sec up to 10 min')
        self.assertEqual([words('lookandfeel.skinzoom', v) for v in (0, -4, 10)], ['100%', '96%', '110%'])
        self.assertEqual([words('network.bandwidth', v) for v in (0, 512)], ['No limit', '512 KB/s'])
        self.assertEqual([words('powermanagement.displaysoff', v) for v in (0, 5)], ['Never', '5 min'])
        self.assertEqual(words('locale.timeformat', 'regional', [('regional', 'Regional (h:mm:ss a)')]), '12-hour')
        self.assertEqual(words('locale.timeformat', 'HH:mm:ss', [('HH:mm:ss', 'HH:mm:ss')]), '24-hour')
        self.assertEqual(words('locale.country', 'USA (12h)', [('USA (12h)', 'USA (12h)')]), 'USA')
        self.assertEqual(words('locale.temperatureunit', 'regional', [('regional', 'Regional (\u00b0F)')]), '\u00b0F')
        self.assertIsNone(words('subtitles.fontname', 'x', [('x', 'Default')]))
        self.assertEqual([set_values.saver_words(i, lambda ident: 'Flip board') for i in ('', 'screensaver.xbmc.builtin.dim', 'screensaver.flip')], ['Off', 'Dim', 'Flip board'])

    def test_choices_of_one_list_never_read_the_same(self):
        clock = lambda *patterns: [name for _, name in set_values.plain_choices('locale.timeformat', [(str(n), p) for n, p in enumerate(patterns)])]
        self.assertEqual(clock('Regional (9:05:11 PM (h:mm:ss a))', '9:05:11 (h:mm:ss)', '09:05:11 (hh:mm:ss)', '9:05:11 PM (h:mm:ss a)', '09:05:11 PM (hh:mm:ss a)'),
                         ['As the region (12-hour, 9:05 AM/PM)', '12-hour, 9:05', '12-hour, 09:05', '12-hour, 9:05 AM/PM', '12-hour, 09:05 AM/PM'])
        self.assertEqual(clock('Regional (21:05:11 (HH:mm:ss))', '21:05:11 (H:mm:ss)', '21:05:11 (HH:mm:ss)'), ['As the region (24-hour, 09:05)', '24-hour, 9:05', '24-hour, 09:05'])
        regions = ['Australia (12h)', 'Canada', 'UK (12h)', 'UK (24h)', 'USA (12h)', 'USA (24h)']
        self.assertEqual([name for _, name in set_values.plain_choices('locale.country', [(r, r) for r in regions])],
                         ['Australia, 12-hour', 'Canada', 'UK, 12-hour', 'UK, 24-hour', 'USA, 12-hour', 'USA, 24-hour'])
        self.assertEqual([name for _, name in set_values.plain_choices('x', [('a', 'Same'), ('b', 'Same'), ('c', 'Other')])], ['Same', 'Same', 'Other'])    # Kodi's own words: nothing better to say

    def test_the_units_people_use_come_first(self):
        units = [('regional', 'Regional (\u00b0F)'), ('f', '\u00b0F'), ('k', 'K'), ('c', '\u00b0C'), ('re', '\u00b0R\u00e9'), ('n', '\u00b0N')]
        rows = set_values.plain_choices('locale.temperatureunit', units)
        self.assertEqual([v for v, _ in rows], ['regional', 'f', 'c', 'k', 're', 'n'])
        self.assertEqual(rows[0][1], 'As the region (\u00b0F)')
        self.assertEqual([v for v, _ in set_values.plain_choices('locale.speedunit', [('regional', 'Regional (mph)'), ('kmh', 'km/h'), ('fth', 'ft/h'), ('mph', 'mph')])],
                         ['regional', 'mph', 'kmh', 'fth'])

    def test_hide_details_is_one_switch(self):
        row = next(r for _, body in specs.PAGES['media']['sections'] if isinstance(body, list) for r in body if r.get('hides'))
        setting = lambda value: {row['setting']: {'type': 'list', 'value': value, 'options': [(0, 'Movies'), (1, 'TV'), (2, 'Thumbs')]}}
        self.assertEqual(set_page.row_state(row, setting([0, 1, 2]), None), ('switch', False, '', False))
        self.assertEqual(set_page.row_state(row, setting([]), None), ('switch', True, '', False))


class RoundedCards(unittest.TestCase):
    """Beta 2 (Sir's photos): the settings pages were flat square strips with no gaps. Rows of one group are one rounded card (boards 1-8)."""

    def test_rows_between_headings_are_one_card(self):
        self.assertEqual(set_values.positions([True, False, False, False, True, False, True, False, False]),
                         ['', 'first', 'mid', 'last', '', 'only', '', 'first', 'last'])
        self.assertEqual(set_values.positions([False, False]), ['first', 'last'])
        self.assertEqual(set_values.positions([]), [])

    def test_the_page_draws_every_edge_and_no_line_above_the_first_row(self):
        xml = setpage.page()
        for png in ('sp_top.png', 'sp_mid.png', 'sp_bottom.png', 'sp_both.png'):
            self.assertIn(png, xml)
            self.assertIn(png, setpage.TEXTURES)
        # the hairline is drawn only for a middle or last row, so none above the first row and none below the last
        self.assertIn('ListItem.Property(pos),mid) | String.IsEqual(ListItem.Property(pos),last)', xml)

    def test_the_file_manager_has_no_glyph_the_font_lacks(self):
        text = (BOOT / 'file_manager.py').read_text(encoding='utf-8')
        code = '\n'.join(line.split('#')[0] for line in text.split('\n'))     # the comments name the glyphs that were taken out
        self.assertNotIn('＋', code)
        self.assertNotIn('⋯', code)
        self.assertNotIn("'Folder  ›'", code)


class BoardLook(unittest.TestCase):
    """The settings page against its boards (Advisor's beta 3 list): the ring follows the row's place, and a group's grey note is no row."""

    def test_the_ring_has_a_shape_for_every_place(self):
        import setpage
        xml = setpage.page()
        for png in ('top', 'mid', 'bottom', 'both'):
            self.assertIn('sp_%s.png' % png, xml)
            self.assertIn('spi_%s.png' % png, xml)
            self.assertIn('spi_%s.png' % png, setpage.TEXTURES)

    def test_a_note_breaks_the_card_and_goes_with_it(self):
        self.assertEqual(set_page.row_state(specs.T('x'), {}, lambda s: False), ('tip', False, '', False))
        rows = [specs.H('A'), specs.K('a.b', 'Row', level='expert'), specs.T('About the row')]
        self.assertEqual(specs.shown(rows, 'basic'), [])
        self.assertEqual([r['kind'] for r in specs.shown(rows, 'expert')], ['heading', 'kodi', 'tip'])

    def test_the_name_of_a_row_is_not_drawn_over_a_note(self):
        import setpage
        self.assertIn('![%s | %s]' % (setpage.KIND('heading'), setpage.KIND('tip')), setpage._row(True))


class EventsPage(unittest.TestCase):
    """Board settings-10 screens 3-7: What happened lately, the app's message history in plain words (ui/eventspage.py, events_page.py)."""

    def setUp(self):
        self.ui = load('v12_eventspage', 'migration/windows/ui/eventspage.py')
        import events_page
        self.ep = events_page

    def test_dots_follow_what_happened(self):
        dot = self.ep.dot_for
        self.assertEqual([dot({'kind': 'problem', 'title': 'Play on TV did not start'}), dot({'kind': 'problem', 'title': 'Sign-in needed'}),
                          dot({'kind': 'update', 'title': 'Add-on updated'}), dot({'kind': 'download', 'title': 'Copy finished'}), dot({'kind': 'info', 'title': 'App started'}),
                          dot({'kind': 'problem', 'title': 'No signal'}), dot({'kind': 'problem', 'title': 'Signed out of Trakt'})],
                         ['red', 'yellow', 'green', 'green', 'grey', 'red', 'yellow'])

    def test_times_say_today_yesterday_or_the_day(self):
        now = time.mktime((2026, 12, 23, 20, 0, 0, 0, 0, -1))
        at = lambda d, h, m: time.mktime((2026, 12, d, h, m, 0, 0, 0, -1))
        self.assertEqual(self.ep.when_words(at(23, 18, 40), now), '18:40')
        self.assertEqual(self.ep.when_words(at(22, 9, 5), now), 'Yesterday')
        self.assertEqual(self.ep.when_words(at(12, 9, 5), now), '12 Dec')
        self.assertEqual(self.ep.when_words(at(23, 18, 40), now, True), 'Today 18:40')
        self.assertEqual(self.ep.when_words(at(22, 9, 5), now, True), 'Yesterday 09:05')

    def test_entries_filter_and_explain(self):
        items = [{'kind': 'problem', 'title': 'Sign-in needed', 'text': 'Premiumize', 'time': 1}, {'kind': 'info', 'title': 'App started', 'text': 'Version 1.2', 'time': 2}]
        explain = lambda item: {'title': item['title'], 'line': item['text'], 'safe': 'Nothing to do.', 'fixes': [('Open Accounts', 'x', 'accounts')]}
        everything = self.ep.entries(items, False, explain, now=3)
        self.assertEqual([e['title'] for e in everything], ['Sign-in needed', 'App started'])
        only = self.ep.entries(items, True, explain, now=3)
        self.assertEqual([(e['title'], e['index'], e['fixlabel'], e['action']) for e in only], [('Sign-in needed', 0, 'Open Accounts', 'accounts')])
        self.assertEqual(self.ep.entries([], False), [])

    def test_the_card_grows_with_its_words_and_no_control_is_there_twice(self):
        row = {'long': 'Today 18:40', 'line': 'The TV did not answer.', 'fix': 'Check the TV is on and on the same Wi-Fi.'}
        self.assertEqual(self.ep.card_words(row), ('Today 18:40 \u00b7 The TV did not answer.', 'Check the TV is on and on the same Wi-Fi.', 1))
        self.assertEqual(self.ep.card_words(dict(row, fix=''))[2], 0)
        sub, fix, count = self.ep.card_words(dict(row, line='word ' * 30))
        self.assertEqual((sub, count), ('Today 18:40', 5))
        self.assertEqual(self.ep.card_words(dict(row, fix='word ' * 100))[2], 5)
        root = ET.fromstring(self.ui.page().split('\n', 2)[2])
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_key_address_or_account_is_shown(self):
        text = 'Signed in as someone@example.com at 192.168.1.20 with ' + 'a1' * 20
        row = self.ep.entries([{'kind': 'info', 'title': text, 'text': text, 'time': 1}], False, lambda i: {'title': i['title'], 'line': i['text'], 'safe': text}, now=3)[0]
        for key in ('title', 'line', 'fix'):
            for secret in ('someone@example.com', '192.168.1.20', 'a1' * 20):
                self.assertNotIn(secret, row[key], key)

    def test_the_page_has_every_screen_and_every_move_lands_on_a_control(self):
        xml = self.ui.page()
        root = ET.fromstring(xml.split('\n', 2)[2])
        have = {int(c.get('id')) for c in root.iter('control') if c.get('id')}
        for ident in (self.ui.BACK, self.ui.LIST, self.ui.ONLY, self.ui.CLEAR_ALL, self.ui.FIX, self.ui.CLOSE, self.ui.CLEAR, self.ui.CANCEL, self.ui.EMPTY_BACK):
            self.assertIn(ident, have)
        for tag in ('onup', 'ondown', 'onleft', 'onright'):
            for node in root.iter(tag):
                self.assertIn(int(node.text), have, (tag, node.text))
        for mode in ('list', 'entry', 'clear', 'empty'):
            self.assertIn('ev.mode),%s' % mode, xml)
        self.assertIn('Nothing to show', xml)
        self.assertIn('This cannot be undone.', xml)

    def test_one_ring_on_the_list_and_cancel_is_the_safe_start(self):
        xml = self.ui.page()
        self.assertIn('Control.HasFocus(%d)' % self.ui.LIST, xml)
        self.assertEqual(self.ui.CANCEL, 9241)
        src = (BOOT / 'events_page.py').read_text(encoding='utf-8')
        self.assertIn("'clear': CANCEL", src)

    def test_it_is_the_row_of_help_and_logs(self):
        row = next(l for l in (BOOT / 'set_specs.py').read_text(encoding='utf-8').split('\n') if "'What happened lately'" in l)
        self.assertIn('RunScript(service.kodi.windows.bootstrap,events_page)', row)
        self.assertNotIn('ActivateWindow(eventlog)', row)
        self.assertIn('events_page', (BOOT / 'service.py').read_text(encoding='utf-8'))
        self.assertIn('eventspage', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))
        self.assertIn('events_page', (shared_files.LIB / 'reimagined_settings.py').read_text(encoding='utf-8'))


class SystemInformation(unittest.TestCase):
    """Beta 2: Running for read "Busy", Version read 1.0.0 (the add-on's, not the app's) and the page had a Reset button the board lacks."""

    def test_version_is_the_apps_not_the_add_ons(self):
        self.assertEqual(set_values.version_words({'build': 224, 'version': '1.2'}), 'Version 1.2 \u00b7 build 224')
        self.assertEqual(set_values.version_words({'build': 224}), 'build 224')
        self.assertEqual(set_values.version_words({}), '')
        self.assertEqual(set_values.version_words(None), '')

    @unittest.skipUnless(sys.platform == 'win32', "reads Windows' own process clock")
    def test_running_for_really_reads_the_clock(self):
        self.assertGreater(set_values.process_seconds(), 0)      # beta 2: the call always failed on 64-bit Windows and the page said "Just started"
        self.assertEqual(set_values.uptime_words(None), '')      # a failed read shows nothing

    def test_running_for_is_worked_out_here(self):
        words = set_values.uptime_words
        self.assertEqual([words(s) for s in (0, 59, 60, 725, 3600, 7500, 90000, 172800)],
                         ['Just started', 'Just started', '1 min', '12 min', '1 h', '2 h 5 min', '1 day 1 h', '2 days'])
        specs = load('v12_specs_info', 'migration/windows/service.kodi.windows.bootstrap/set_specs.py')
        rows = [r for _, rows in specs.SYSINFO['sections'] for r in rows if r.get('label') == 'Running for']
        self.assertEqual([r.get('source') for r in rows], ['py:uptime'])

    def test_graphics_is_read_from_windows_and_no_row_asks_kodi_for_a_name_it_does_not_have(self):
        # HOME PC, 2026-12-31: the row read "System.RenderRenderer". Kodi 21 has no such info label, and Python's getInfoLabel gives an unknown name back as text.
        specs = load('v12_specs_graphics', 'migration/windows/service.kodi.windows.bootstrap/set_specs.py')
        rows = {r['label']: r['source'] for _, rows in specs.SYSINFO['sections'] for r in rows if r.get('kind') == 'live'}
        self.assertEqual(rows['Graphics'], 'py:graphics')
        self.assertEqual([s for s in rows.values() if not s.startswith('py:')], [])
        page = (BOOT / 'set_page.py').read_text(encoding='utf-8')
        for source in rows.values():
            self.assertIn("name == '%s'" % source[3:], page)
        self.assertIn("return '' if words == source else words", page)
        if sys.platform == 'win32':
            name = set_values.graphics_name()
            self.assertNotIn('System.', name)
            self.assertEqual(name, ' '.join(name.split()))

    def test_no_reset_button_on_this_page_only(self):
        specs = load('v12_specs_info2', 'migration/windows/service.kodi.windows.bootstrap/set_specs.py')
        self.assertIs(specs.SYSINFO.get('reset'), False)
        self.assertNotIn('reset', specs.SYSTEM)
        window = load('v12_setpage_reset', 'migration/windows/ui/setpage.py').page()
        self.assertIn('sp.noreset', window)


class YesNoSweep(unittest.TestCase):
    """1.2 pop-up sweep (Advisor 2026-12-23): no plain yes/no or OK box is left on a Windows path; each is the approved card (board download-4).
    KEEP by ruling: the conversion prompts (library_manager 'Can't be prepared yet' / Prepare Again, copy_problems' Find Another Version),
    addon_zip (unreachable on Windows), library_scan and customise_rows (no Windows path shown)."""

    MIG = ROOT / 'migration'
    CARD = "__import__('win_dialogs').wrap(xbmcgui.Dialog())"
    PLAIN = re.compile(r"xbmcgui\.Dialog\(\)\.(yesno|ok)\(")
    KEEP = {'bundled-bootstrap/library_manager.py': 3, 'bundled-bootstrap/copy_problems.py': 1, 'bundled-bootstrap/export_logs.py': 1}

    def test_no_plain_box_is_left(self):
        for rel in ('anticipated_bell', 'copy_problems', 'export_logs', 'favourites_page', 'library_manager', 'quality_choice', 'favourites_import_page',
                    'favourites_manager', 'addon_settings', 'settings_category', 'notifications', 'library_status'):
            rel = 'bundled-bootstrap/%s.py' % rel
            text = shared_files.path(rel).read_text(encoding='utf-8')
            self.assertEqual(len(self.PLAIN.findall(text)), self.KEEP.get(rel, 0), rel)          # export_logs: the iPhone's own wording only
            self.assertNotIn('dialog = xbmcgui.Dialog()', text, rel)
        for rel in ('tmdb_signin', 'umbrella_picker'):
            self.assertEqual(self.PLAIN.findall((shared_files.LIB / (rel + '.py')).read_text(encoding='utf-8')), [], rel)
        watch = self.MIG / 'import-overlays/plugin.video.kodi.ios.watch'
        for rel in ('default.py', 'resources/lib/ios_remove.py', 'resources/lib/ios_watch_dialog.py'):
            self.assertEqual(self.PLAIN.findall((watch / rel).read_text(encoding='utf-8')), [], rel)
        wb = self.MIG / 'windows/service.kodi.windows.bootstrap'
        self.assertEqual(self.PLAIN.findall((wb / 'addons_zip.py').read_text(encoding='utf-8')), [])
        self.assertIn("__import__('shared').dialog().yesno('Kodi Reimagined', t('Setup could not finish.", (wb / 'service.py').read_text(encoding='utf-8'))

    def test_the_kept_ones_are_the_ruled_ones(self):
        manager = (shared_files.BOOT / 'library_manager.py').read_text(encoding='utf-8')
        kept = [line.strip()[:60] for line in manager.splitlines() if self.PLAIN.search(line)]
        self.assertEqual(len(kept), 3)
        self.assertTrue(all("Can\\'t be prepared yet" in k or 'Prepare Again' in k or 'Find Another Version' in k for k in kept), kept)

    def test_the_watch_add_on_falls_back_to_kodis_box(self):
        lib = str(self.MIG / 'import-overlays/plugin.video.kodi.ios.watch/resources/lib')
        sys.path.insert(0, lib)
        plain = object()
        saved = {k: sys.modules.get(k) for k in ('xbmcgui', 'xbmcaddon', 'win_dialogs', 'card_dialog')}
        try:
            sys.modules['xbmcgui'] = types.SimpleNamespace(Dialog=lambda: plain)
            sys.modules['xbmcaddon'] = None                       # no bootstrap add-on: Kodi's box
            sys.modules['win_dialogs'] = None
            sys.modules.pop('card_dialog', None)
            import card_dialog
            self.assertIs(card_dialog.get(), plain)
            sys.modules['win_dialogs'] = types.SimpleNamespace(wrap=lambda d: ('card', d))
            self.assertEqual(card_dialog.get(), ('card', plain))
        finally:
            sys.path.remove(lib)
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v


class ReimaginedOnWindows(unittest.TestCase):
    """1.2 board 12 (owner 2026-12-23): no AI Upscale row on the PC, upscaling kept off; the phone is unchanged."""

    def keys(self, table=None):
        return [key for _, items in settings.reimagined_rows(table) for key, _, _ in items]

    def test_no_ai_upscale_on_the_pc_but_still_on_the_phone(self):
        import reimagined_settings as rs
        every = {k: {'status': 'supported'} for k in settings.NAMES}
        self.assertNotIn('upscale', self.keys(every))
        self.assertNotIn('upscale', self.keys())
        self.assertNotIn('AI Upscale', settings.reimagined_xml())
        self.assertIn('upscale', dict(rs.rows('phone'))['Watching'])

    def test_favourites_stays_as_import_favourites_list(self):
        self.assertIn('favourites', self.keys())      # its manager has no other way in on the PC (owner 2026-12-23: keep it, renamed)
        import reimagined_settings as rs
        names = [spec[0] for _, items in settings.reimagined_rows() for key, spec, _ in items if key == 'favourites']
        self.assertEqual(names, ['Import favourites list'])
        self.assertIn('Import favourites list', settings.reimagined_xml())
        self.assertEqual(rs.label('favourites'), 'Favourites')                            # the phone keeps its name

    def test_search_finds_it_both_ways_on_the_pc(self):
        import settings_page
        import settings_find
        entries = settings_page.reimagined_entries(True)
        found = {label: action for label, _, action in entries}
        self.assertEqual(found['Import favourites list'], found['Favourites'])
        for words in ('favourites', 'import favourites', 'Favourites list'):
            hits = [label for label, _, _ in settings_find.search(entries, words)]
            self.assertIn('Import favourites list', hits, words)
        self.assertIn('Favourites', [label for label, _, _ in settings_find.search(entries, 'favourites')])
        phone = [label for label, _, _ in settings_page.reimagined_entries(False)]
        self.assertNotIn('Favourites', phone)      # no such row on the phone's page (board v1.5/mobile-11, 2026-12-28); Favourites is under Library there
        self.assertNotIn('Import favourites list', phone)

    def test_both_columns_fit_the_page(self):
        for table in (None, {k: {'status': 'supported'} for k in settings.NAMES}):
            groups = settings.reimagined_rows(table)
            for half in (groups[:2], groups[2:]):
                bottom = settings.LIST_Y + sum(34 + settings.RROW * len(items) + settings.GROUP_GAP for _, items in half) - settings.GROUP_GAP
                self.assertLessEqual(bottom, settings.PAGE_BOTTOM)

    def test_upscale_values_are_put_off_and_the_rest_kept(self):
        import upscale_win
        data = {'default': {'upscale': '4K UHD', 'saturation': 10}, 'shows': {'s': {'upscale': '1080p', 'title': 'S'}},
                'videos': {'v': {'upscale': 'Off'}}, 'downloads': {'prepare': True, 'size': '4K UHD'}}
        self.assertTrue(upscale_win.plan(data))
        self.assertEqual((data['default'], data['shows']['s'], data['downloads']),
                         ({'upscale': 'Off', 'saturation': 10}, {'upscale': 'Off', 'title': 'S'}, {'prepare': False, 'size': '4K UHD'}))
        self.assertFalse(upscale_win.plan(data))

    def test_apply_writes_the_shared_picture_file_once(self):
        import json
        import picture
        import upscale_win
        with tempfile.TemporaryDirectory() as profile:
            self.assertFalse(upscale_win.apply(profile))           # nothing saved yet: already off, nothing written
            self.assertFalse(os.path.exists(picture.path(profile)))
            data = picture.load(profile)
            data['downloads']['prepare'] = True
            data['default']['upscale'] = '1440p'
            picture.save(profile, data)
            self.assertTrue(upscale_win.apply(profile))
            with open(picture.path(profile), encoding='utf-8') as handle:
                saved = json.load(handle)
            self.assertEqual((saved['default']['upscale'], saved['downloads']['prepare']), ('Off', False))

    def test_the_service_keeps_it_off_at_start(self):
        self.assertIn('upscale_win.apply(', (BOOT / 'service.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
