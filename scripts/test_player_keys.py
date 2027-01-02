"""Playing a film with the arrow keys (board v1.2/player-01-arrow-keys, approved 2026-12-27): the ring's path, the bar, the menus over the video and the hide time."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import importlib.util
import sys
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap', 'migration/bundled-bootstrap/resources/lib'):
    sys.path.insert(0, str(shared_files.path(folder)))
import osd_keys
import player
import tracksheets
import videosettings

PAGE = ET.fromstring(player.place().split('?>', 1)[1])
BY_ID = {c.get('id'): c for c in PAGE.iter('control') if c.get('id')}


def ways(ident, way):
    """[(where to, condition)] of the focus moves and skips of one arrow; the hide-time commands are left out."""
    return [(n.text, n.get('condition') or '') for n in BY_ID[ident].findall('on' + way) if n.text.isdigit() or n.text.startswith('Action(Step')]


class Path_(unittest.TestCase):
    def test_the_boards_ring_path(self):
        to = lambda ident, way: [t for t, _ in ways(ident, way)]
        for ident, way, targets in (('7101', 'right', ['7103', '7124']), ('7124', 'right', ['7121']), ('7121', 'right', ['7122']), ('7122', 'right', ['7123']), ('7123', 'right', ['7102']),
                                    ('7111', 'up', ['7101']), ('7111', 'down', ['7133']), ('7113', 'up', ['7102', '7123']), ('7133', 'up', ['7161', '7112', '7201']), ('7133', 'down', ['7141']),
                                    ('7141', 'up', ['7133']), ('7142', 'right', ['7132']), ('7132', 'right', ['7151']), ('7132', 'up', ['7133']), ('7151', 'up', ['7132']),
                                    ('7152', 'up', ['7132']), ('7153', 'up', ['7132']), ('7201', 'down', []), ('7101', 'left', []), ('7101', 'up', []), ('7153', 'right', [])):
            if ident != '7201':
                self.assertEqual(to(ident, way), targets, (ident, way))
        self.assertEqual([n.text for n in BY_ID['7201'].findall('ondown')], ['7133'])

    def test_down_from_a_top_button_is_remembered_and_up_from_play_goes_back_to_it(self):
        for ident in player.TOP_ROW:
            texts = [n.text for n in BY_ID[ident].findall('ondown')]
            self.assertEqual(texts, ['SetProperty(kr.osd.top,%s,home)' % ident, '7112', '7201'], ident)
        ups = ways('7112', 'up')
        self.assertEqual(sorted(t for t, _ in ups), sorted(player.TOP_ROW))
        for target, when in ups:
            if target == '7101':                                     # the start: no other top button was left last
                self.assertTrue(when.startswith('![') and when.count('String.IsEqual') == 6)
            else:
                self.assertEqual(when, 'String.IsEqual(Window(Home).Property(kr.osd.top),%s)' % target)
        self.assertIn('ClearProperty(kr.osd.top,home)', [n.text for n in PAGE.findall('onload')])

    def test_left_and_right_on_the_bar_skip_and_an_edge_still_counts_as_a_key_press(self):
        self.assertEqual([t for t, _ in ways('7133', 'left')], ['Action(StepBack)'])
        self.assertEqual([t for t, _ in ways('7133', 'right')], ['Action(StepForward)'])
        for ident, way in (('7133', 'left'), ('7101', 'left'), ('7101', 'up'), ('7153', 'down')):
            self.assertTrue(any(n.text.startswith('AlarmClock(osd_timeout,') for n in BY_ID[ident].findall('on' + way)), (ident, way))
        self.assertIn('PlayerControl(Play)', [n.text for n in BY_ID['7133'].findall('onclick')])

    def test_the_chosen_bar_is_thick_with_a_knob_and_the_card_rides_while_it_skips(self):
        bar = next(c for c in PAGE.iter('control') if BY_ID['7131'] in list(c))
        kids = list(bar)
        self.assertLess(kids.index(BY_ID['7133']), kids.index(BY_ID['7131']))            # the slider is on top: the mouse and a finger still get it
        fills = {int(c.findtext('height')): c.findtext('visible') for c in bar.findall('control') if c.get('type') == 'progress'}
        self.assertEqual(fills[16], '![Player.Seeking + Control.HasFocus(7131)] + !Control.HasFocus(7133)')
        self.assertEqual(fills[32], '[Player.Seeking + Control.HasFocus(7131)] | Control.HasFocus(7133)')
        knobs = [c for c in bar.findall('control') if c.get('type') == 'group']
        self.assertEqual(len(knobs), 101)
        cards = [c.findtext('visible') for c in PAGE.iter('control') if 'Integer.IsEqual(Player.Progress,50)' in (c.findtext('visible') or '')]
        self.assertIn('Player.Seeking + [Control.HasFocus(7131) | Control.HasFocus(7133)] + Integer.IsEqual(Player.Progress,50)', cards)

    def test_back_with_continue_watching_open_closes_the_panel_first(self):
        for ident in ('7101', '7112', '7133', '7141', '7201'):
            # one move of the ring and no command: Kodi keeps a Back only when the ring moves, and checks the condition again after any command has run
            self.assertEqual([(n.text, n.get('condition')) for n in BY_ID[ident].findall('onback')], [('7134', player.PANEL)], ident)
        closer = BY_ID['7134']
        self.assertEqual(closer.findtext('visible'), player.PANEL)
        self.assertEqual([n.text for n in closer.findall('onfocus')][:2], ['Skin.Reset(ios_osd_continue)', 'SetFocus(7142)'])
        keys = ET.parse(ROOT / 'migration/windows/keymaps/desktop.xml').getroot().find('VideoOSD')
        self.assertEqual(keys.find('keyboard').findtext('escape'), 'Back')
        clicks = [(n.text, n.get('condition')) for n in BY_ID['7142'].findall('onclick')]
        toggle = next(i for i, (t, _) in enumerate(clicks) if t.startswith('Skin.ToggleSetting'))
        opening = clicks.index(('CancelAlarm(osd_timeout,true)', player.SHUT))
        self.assertLess(opening, toggle)                                                  # the controls stay while the panel is open
        self.assertIn(('RunScript(service.kodi.windows.bootstrap,osdcards)', player.SHUT), clicks)

    def test_the_text_buttons_get_a_ring_as_wide_as_their_words(self):
        rings = [c for c in PAGE.iter('control') if c.findtext('texturenofocus', '').endswith('focus_32.png')]
        self.assertEqual(sorted(c.findtext('label') for c in rings),
                         sorted(['Next Episode  ›', 'Info', 'Continue Watching', '-$INFO[Player.TimeRemaining]', 'Ends at $INFO[Player.FinishTime]']))
        for ring in rings:
            self.assertEqual((ring.find('width').text, ring.findtext('enable'), ring.findtext('textcolor')), ('auto', 'false', '00FFFFFF'))


class MenusAndTime(unittest.TestCase):
    def test_every_sheet_over_the_video_stops_the_hide_time_and_starts_it_again(self):
        for text in (tracksheets.subtitle_window(), tracksheets.audio_window(), videosettings.window()):
            root = ET.fromstring(text.split('?>', 1)[1])
            self.assertIn('CancelAlarm(osd_timeout,true)', [n.text for n in root.findall('onload')])
            self.assertTrue(any(n.text.startswith('AlarmClock(osd_timeout,') for n in root.findall('onunload')))
            self.assertEqual(player.holds(text), text)

    def test_the_stream_row_opens_a_sub_page_with_its_own_back(self):
        for text, title in ((tracksheets.subtitle_window(), 'Subtitle stream'), (tracksheets.audio_window(), 'Audio stream')):
            root = ET.fromstring(text.split('?>', 1)[1])
            back = next(c for c in root.iter('control') if c.get('id') == '9901')
            found = next(c for c in root.iter('control') if c.get('id') == '9970')
            self.assertEqual((back.findtext('onup'), back.findtext('ondown'), found.findtext('onup'), found.findtext('ondown')), ('9970', '9970', '9901', '9901'))
            self.assertIn('[B]%s[/B]' % title, [c.findtext('label') for c in root.iter('control')])

    def test_left_and_right_on_a_row_never_reach_the_delay(self):
        """Right on the Subtitles switch switches on: after the pass that links a sheet's rows, it must not have moved to the delay's + first."""
        import tempfile
        import dpad
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            for name, text in (('IOSSubtitleSettings.xml', tracksheets.subtitle_window()), ('IOSAudioSettings.xml', tracksheets.audio_window())):
                (Path(folder) / '1080i' / name).write_text(text, encoding='utf-8')
            dpad.install(folder)
            for name, rows in (('IOSSubtitleSettings.xml', ('9920', '9930', '9950')), ('IOSAudioSettings.xml', ('9930',))):
                root = ET.parse(Path(folder) / '1080i' / name).getroot()
                for ident in rows:
                    row = next(c for c in root.iter('control') if c.get('id') == ident)
                    stay = ['SetFocus(%s)' % ident]
                    self.assertEqual(([n.text for n in row.findall('onleft')], [n.text for n in row.findall('onright')]), (stay, stay), (name, ident))

    def test_the_streams_and_the_one_in_use(self):
        import track_pages
        rows = track_pages.stream_rows([{'index': 0, 'language': 'eng'}, {'index': 1, 'language': 'spa'}], {'index': 1})
        self.assertEqual([(n, on) for n, _, on in rows], [(0, False), (1, True)])
        self.assertEqual(track_pages.stream_rows(None, None), [])
        self.assertEqual(track_pages.AUDIO_DELAY_STEP, 0.1)

    def kodi(self, **on):
        ran = []
        know = lambda condition: any(value and condition.startswith(name) for name, value in (
            ('Player.Paused', on.get('paused')), ('Window.IsActive(videoosd)', on.get('osd', True)), ('Skin.HasSetting', on.get('sheet')),
            ('Window.IsActive(fullscreenvideo)', True), ('Control.IsVisible(7133)', True)))
        return types.SimpleNamespace(getCondVisibility=know, executebuiltin=ran.append, getInfoLabel=lambda name: '3', sleep=lambda ms: None), ran

    def test_pausing_by_any_key_keeps_the_controls_and_playing_on_starts_the_time(self):
        xbmc, ran = self.kodi(paused=True)
        self.assertTrue(osd_keys.step(xbmc, False))
        self.assertEqual(ran, ['CancelAlarm(osd_timeout,true)'])
        xbmc, ran = self.kodi(paused=False)
        self.assertFalse(osd_keys.step(xbmc, True))
        self.assertEqual(ran[-1], 'AlarmClock(osd_timeout,Dialog.Close(videoosd),00:03,silent)')
        xbmc, ran = self.kodi(paused=False, sheet=True)                  # a menu is open: it starts the time when it goes
        osd_keys.step(xbmc, True)
        self.assertEqual(ran, [])

    def test_left_or_right_while_only_the_film_shows_skips_and_opens_on_the_bar(self):
        for way, action in (('back', 'Action(StepBack)'), ('forward', 'Action(StepForward)')):
            xbmc, ran = self.kodi()
            osd_keys.skip(xbmc, way)
            self.assertEqual(ran, [action, 'ActivateWindow(videoosd)', 'SetFocus(7133)'])

    def test_the_keys_while_only_the_film_shows(self):
        film = ET.parse(ROOT / 'migration/windows/keymaps/desktop.xml').getroot().find('FullscreenVideo')
        for device in ('keyboard', 'remote'):
            keys = {c.tag: c.text for c in film.find(device)}
            self.assertEqual((keys['up'], keys['down'], keys['left'], keys['right']),
                             ('OSD', 'OSD', 'RunScript(service.kodi.windows.bootstrap,osdskip,back)', 'RunScript(service.kodi.windows.bootstrap,osdskip,forward)'), device)
        self.assertEqual(film.find('keyboard').findtext('backspace'), 'Stop')                       # Back leaves the film at once (choice 1, A)


class Entry(unittest.TestCase):
    """The key maps run the service file as a script; its main() must reach the key code (2026-12-30: an arrow showed "Setup error")."""

    def test_the_arrow_and_card_keys_reach_their_code(self):
        spec = importlib.util.spec_from_file_location('windows_service_entry', ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py')
        service = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(service)
        calls = []
        fake = types.ModuleType('xbmc')
        keys = types.ModuleType('osd_keys')
        keys.skip = lambda xbmc, way: calls.append(('skip', xbmc is fake, way))
        keys.cards = lambda xbmc: calls.append(('cards', xbmc is fake))
        with mock.patch.dict(sys.modules, {'xbmc': fake, 'osd_keys': keys}):
            service.main(['service.py', 'osdskip', 'forward'])
            service.main(['service.py', 'osdcards'])
        self.assertEqual(calls, [('skip', True, 'forward'), ('cards', True)])

    def test_every_page_name_imports_what_it_uses(self):
        """Any 'import xbmc' inside main() makes the name local there: a branch that uses it without importing it fails only when pressed."""
        source = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        main = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        imported = lambda node: {(a.asname or a.name).split('.')[0] for n in ast.walk(node) if isinstance(n, ast.Import) for a in n.names}
        local, have, missing = imported(main), set(), []
        for statement in main.body:
            used = {n.id for n in ast.walk(statement) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
            if isinstance(statement, ast.If):
                missing += [(statement.lineno, name) for name in sorted((used & local) - imported(statement) - have)]
            elif isinstance(statement, ast.Import):
                have |= imported(statement)
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
