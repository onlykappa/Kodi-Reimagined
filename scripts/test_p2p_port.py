"""The Port box on the P2P page and its number pad (board v1.2/settings-20, approved 2026-12-26). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/bundled-bootstrap', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/ui'):
    sys.path.insert(0, str(shared_files.path(part)))
import p2p_page  # noqa: E402
import p2p_view  # noqa: E402
import p2ppage  # noqa: E402
import port_pad  # noqa: E402
import portpad  # noqa: E402
import reimagined_words as words  # noqa: E402
import vpn_check as vc  # noqa: E402
import vpn_port  # noqa: E402

FOUND = {'state': vc.ON, 'home': '203.0.113.48', 'now': '198.51.100.7', 'vpn': True, 'adapter': 'ProtonVPN', 'checks': []}
AUTO, OWN, NONE = {'number': 40000, 'kind': 'auto', 'later': False}, {'number': 41000, 'kind': 'yours', 'later': False}, {'number': None, 'kind': '', 'later': False}
LANGUAGES = ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language'


def table(code):
    return {(e, c): (x or e) for _, c, e, x in words.entries(LANGUAGES / code / 'strings.po')}


class Pad(unittest.TestCase):
    def typed(self, pad, text):
        for key in text:
            pad.press(key)

    def test_a_right_number_is_taken(self):
        pad = port_pad.Pad()
        pad.press('done')      # nothing typed: Done waits
        self.assertFalse(pad.closed or pad.bad)
        self.typed(pad, '41000')
        self.assertFalse(pad.press('done'))
        self.assertEqual(pad.result, ('set', 41000))

    def test_a_wrong_number_says_so_stays_open_and_changes_nothing(self):
        for text in ('80', '1023', '65536', '99999'):
            pad = port_pad.Pad(41000, 'yours')
            self.typed(pad, text)
            self.assertTrue(pad.press('done'))
            self.assertEqual((pad.bad, pad.result, pad.props()['n.bad']), (True, None, '1'))
            pad.press('delete')
            self.assertFalse(pad.bad)      # the red line goes with the next key
            pad.press('close')
            self.assertIsNone(pad.result)

    def test_you_type_over_the_number_it_opened_with(self):
        pad = port_pad.Pad(40000, 'auto')
        self.assertTrue(pad.props()['n.text'].startswith('40000'))
        self.typed(pad, '51')
        self.assertEqual(pad.text, '51')
        pad = port_pad.Pad(40000, 'auto')
        pad.press('done')
        self.assertIsNone(pad.result)      # untouched: a found number does not become the person's own

    def test_automatic_is_only_for_an_own_number(self):
        pad = port_pad.Pad(41000, 'yours')
        self.assertEqual(pad.props()['n.own'], '1')
        self.assertFalse(pad.press('automatic'))
        self.assertEqual(pad.result, ('automatic',))
        pad = port_pad.Pad(40000, 'auto')
        self.assertTrue(pad.press('automatic'))
        self.assertIsNone(pad.result)

    def test_a_real_keyboard(self):
        self.assertEqual([port_pad.digit_of(58, 0), port_pad.digit_of(67, 0), port_pad.digit_of(1, 0xF035), port_pad.digit_of(7, 0xF00D)], ['0', '9', '5', ''])

    def window(self, *steps):
        """ask() with a made-up Kodi window; steps: ('key', action, button code) or ('click', id)."""
        case = self

        class Dialog:
            def __init__(self, *args):
                self.properties, self.focused, self.open = {}, None, True

            def setProperty(self, key, value):
                self.properties[key] = value

            def clearProperty(self, key):
                self.properties.pop(key, None)

            def setFocusId(self, ident):
                self.focused = ident

            def close(self):
                self.open = False

            def doModal(self):
                self.onInit()
                case.assertEqual(self.focused, 9831)
                for step in steps:
                    if step[0] == 'click':
                        self.onClick(step[1])
                    else:
                        self.onAction(types.SimpleNamespace(getId=lambda: step[1], getButtonCode=lambda: step[2]))
                        if 58 <= step[1] <= 67:
                            case.assertEqual(self.focused, port_pad.DONE)      # so Enter is Done
                case.assertFalse(self.open)
        addon = types.SimpleNamespace(getAddonInfo=lambda key: '')
        with patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(WindowXMLDialog=Dialog), 'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: addon)}):
            return port_pad.ask(41000, 'yours')

    def test_the_window(self):
        keys = [('key', 58 + int(n), 0) for n in '20000']
        self.assertEqual(self.window(*keys + [('click', port_pad.DONE)]), ('set', 20000))
        self.assertEqual(self.window(*keys + [('key', 92, port_pad.BACKSPACE), ('click', port_pad.DONE)]), ('set', 2000))      # Backspace deletes, it is not Back
        self.assertIsNone(self.window(*keys + [('key', 10, 0xF01B)]))      # Esc
        self.assertIsNone(self.window(('click', port_pad.CLOSE)))
        self.assertEqual(self.window(('click', port_pad.AUTOMATIC)), ('automatic',))


class Shown(unittest.TestCase):
    def props(self, port, **more):
        return p2p_view.view('', True, dict(FOUND, **more), port=port)['props']

    def test_the_states_of_the_board(self):
        auto, own, none = self.props(AUTO), self.props(OWN), self.props(NONE)
        self.assertEqual((auto['p.port.num'], auto['p.port.mark'], auto['p.port.logo']), ('40000', 'Auto', '1'))
        self.assertEqual(auto['p.port.line'].strip('\u00a0'), 'From Proton VPN. More people can connect to you. P2P may start faster.')
        self.assertEqual((own['p.port.num'], own['p.port.mark'], own['p.port.line']), ('41000', 'Yours', 'More people can connect to you.[CR]P2P may start faster.'))
        self.assertEqual((none['p.port.add'], none['p.port.line']), ('Add port', 'Optional. More people can connect to you.[CR]P2P may start faster.'))
        self.assertNotIn('p.port.num', none)
        later = self.props(dict(OWN, later=True))
        self.assertEqual(later['p.port.later'], 'Used from your next stream.')
        self.assertNotIn('p.port.line', later)

    def test_only_with_p2p_on_and_the_vpn_confirmed_whatever_the_engine_does(self):
        for state in (vc.OFF, vc.UNBOUND, vc.CANNOT, vc.UNSAVED):
            self.assertFalse([k for k in self.props(OWN, state=state) if k.startswith('p.port')], state)
        self.assertFalse([k for k in p2p_view.view('', False, None, port=OWN)['props'] if k.startswith('p.port')])
        for engine in (True, False, p2p_view.STARTING):
            self.assertEqual(p2p_view.view('', True, FOUND, engine=engine, port=OWN)['props']['p.port'], '1')

    def test_every_language_has_a_pill_a_mark_and_room_for_the_lines(self):
        for code in words.NATIVE:
            have = table(code)
            said = lambda english, ctx='': have[(english, ctx)]      # a word that is not in the list fails here
            tall = set()
            with patch.object(p2p_view, 't', said):
                for port in (AUTO, OWN, NONE, dict(OWN, later=True)):
                    props = {}
                    p2p_view._port(props, port)
                    self.assertLessEqual(set(props), set(p2p_view.KEYS))
                    self.assertIn(int(props['p.port.w']), p2ppage.PILLS)
                    if port['number']:
                        self.assertIn(int(props['p.port.mw']), p2ppage.MARKS)
                    rows = sum(p2p_view._lines(part, 24, p2p_view.PORT_LINE_W) for part in props.get('p.port.line', '').split('[CR]'))
                    self.assertLessEqual(rows, 3 if props.get('p.port.tall') else 2, (code, port))
                    tall.add(props.get('p.port.tall'))
            self.assertEqual(len(tall), 1, code)      # the pill never moves within a language
            for text, size, room in (('Port', 40, 800), (portpad.SUB, 26, 800), (portpad.WRONG, 26, 800), ('Clear', 28, 240), ('Delete', 28, 240), ('Automatic', 28, 240), ('Done', 28, 240), ('Close', 28, 240)):
                self.assertLessEqual(p2p_view.width(have[(text, '')], size, True), room, (code, text))


class Layout(unittest.TestCase):
    def controls(self, text, ident):
        return [c for c in ET.fromstring(text.encode('utf-8')).iter('control') if c.get('id') == str(ident)]

    def test_the_arrows_of_the_board(self):
        text = p2ppage.xml()
        for pill in self.controls(text, p2ppage.PORT):
            self.assertEqual([pill.findtext(t) for t in ('onup', 'ondown', 'onright')], ['9803', '9801', '9811'])
            self.assertEqual(int(pill.findtext('left')) + int(pill.findtext('width')), p2ppage.PORT_END)
        switch, = self.controls(text, p2ppage.SWITCH)
        self.assertEqual([(u.get('condition'), u.text) for u in switch.findall('onup')], [('!String.IsEmpty(Window.Property(p.port))', '9802'),
                         ('String.IsEmpty(Window.Property(p.port)) + !String.IsEmpty(Window.Property(p.ask))', '9803'), (None, '9001')])

    def test_every_key_of_the_pad_is_there_and_every_arrow_leads_to_one(self):
        text = portpad.window()
        there = {int(c.get('id')) for c in ET.fromstring(text.encode('utf-8')).iter('control') if c.get('id')}
        self.assertEqual(there, set(port_pad.KEYS))
        self.assertLessEqual({int(n) for n in re.findall(r'<on(?:up|down|left|right)[^>]*>(\d+)<', text)}, there)
        self.assertIn('<defaultcontrol always="false">9831<', text)

    def test_the_pictures_are_made_and_the_logo_is_protons_own(self):
        logo = p2ppage.PICTURES['p2p_proton.png']()
        self.assertEqual(logo, (shared_files.BOOT / 'resources/logos/brand_protonvpn.png').read_bytes())
        for name in re.findall(r'extras/portrait/(p2p_(?:p|m)[\w]*\.png)', p2ppage.xml()):
            self.assertIn(name, p2ppage.PICTURES)
        for name in re.findall(r'extras/portrait/(num_\w+\.png)', portpad.window()):
            self.assertIn(name, portpad.TEXTURES)

    def test_a_skin_that_has_the_older_fonts_gets_the_new_ones(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            fonts = Path(folder) / '1080i/Font.xml'
            fonts.write_text('<fonts><fontset id="Default"><font><name>wd_p2p_head</name></font></fontset></fonts>')
            with patch.object(p2ppage, 'PICTURES', {}):
                self.assertEqual(p2ppage.install(folder), ['Font.xml', 'IOSWinP2P.xml', 'IOSWinPort.xml'])
            self.assertIn('wd_p2p_mark', fonts.read_text())


class Page(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.said, self.settings = [], {'disable_dht': 'true'}
        self.ops = p2p_page.Ops(types.SimpleNamespace(log=lambda text, *a: self.said.append(text), LOGINFO=1), folder.name)
        for name, answer in (('debrid', ''), ('on', True), ('saved', 0), ('waiting', False), ('engine', True), ('held', False), ('read', FOUND), ('tunnel', True)):
            setattr(self.ops, name, lambda answer=answer: answer)
        addon = types.SimpleNamespace(getSetting=lambda key: self.settings.get(key, ''))
        for patcher in (patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: addon)}), patch.object(vpn_port, 'found', lambda adapter: 40000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.page = p2p_page.Page(self.ops, lambda view: None)
        self.page.check()

    def shown(self):
        return {k[7:]: v for k, v in self.page.view['props'].items() if k in ('p.port.num', 'p.port.k')}

    def press(self, answer):
        with patch.object(self.ops, 'ask_port', lambda port: answer):
            self.assertTrue(self.page.press('port'))

    def test_found_then_typed_then_automatic(self):
        self.assertEqual(self.shown(), {'num': '40000', 'k': 'auto'})
        self.press(None)
        self.assertEqual((self.shown()['k'], vpn_port.typed(self.ops.profile)), ('auto', None))
        self.press(('set', 41000))
        self.assertEqual(self.shown(), {'num': '41000', 'k': 'yours'})
        self.assertEqual(vpn_port.typed(self.ops.profile), 41000)
        self.press(('automatic',))
        self.assertEqual(self.shown(), {'num': '40000', 'k': 'auto'})
        self.assertFalse([line for line in self.said if re.search(r'\d{4}', line)])      # never the number

    def test_the_next_stream_line_only_while_one_runs_with_another_port(self):
        later = lambda: 'p.port.later' in self.page.view['props']
        self.assertFalse(later())
        self.settings.update(disable_dht='false', listen_autodetect_port='false', listen_port_min='40000')
        self.page.check()
        self.assertFalse(later())
        self.press(('set', 41000))
        self.assertTrue(later())
        self.settings['disable_dht'] = 'true'      # the stream is over
        self.page.look(__import__('threading').Lock())
        self.assertFalse(later())


class Arrows(unittest.TestCase):
    """The P2P page with the arrow keys: every state is walked as Kodi does it (the first arrow whose condition holds; a hidden or grey control takes no focus)."""
    def walk(self, **props):
        import re
        import xml.etree.ElementTree as ET
        import p2ppage
        def holds(condition):
            one = lambda c: (not one(c[1:])) if c[0] == '!' else (
                (lambda m: props.get(m[1], '') == '')(re.fullmatch(r'String\.IsEmpty\(Window\.Property\(([\w.]+)\)\)', c)) if c.startswith('String.IsEmpty') else
                (lambda m: props.get(m[1], '') == m[2])(re.fullmatch(r'String\.IsEqual\(Window\.Property\(([\w.]+)\),(\w+)\)', c)))
            return all(one(c.strip()) for c in condition.split(' + '))
        found = {}
        def look(node, seen):
            for shown in node.findall('visible'):
                seen = seen and ('HasFocus' in shown.text or holds(shown.text))
            if node.tag == 'control' and node.get('type') == 'button' and seen and all(holds(e.text) for e in node.findall('enable')):
                found[node.get('id')] = node
            for child in node:
                look(child, seen)
        look(ET.fromstring(p2ppage.xml()), True)
        def press(ident, way):
            to = next((a.text for a in found[ident].findall('on' + way) if not a.get('condition') or holds(a.get('condition'))), ident)
            return to if to in found else ident
        return found, press

    def test_down_from_back_visits_everything_on_the_left_in_order(self):
        for props, order in (({'p.switch': 'on', 'p.ask': 'on', 'p.port': '1', 'p.port.k': 'add', 'p.port.w': '180', 'p.b1': 'x', 'p.b2': 'y'}, ['9001', '9803', '9802', '9801']),
                             ({'p.switch': 'on', 'p.ask': 'on', 'p.b1': 'x'}, ['9001', '9803', '9801']), ({'p.switch': 'off', 'p.b1': 'x'}, ['9001', '9801'])):
            found, press = self.walk(**props)
            at, went = '9001', ['9001']
            while press(at, 'down') != at and len(went) < 9:
                at = press(at, 'down')
                went.append(at)
            self.assertEqual(went, order)
            back = [went[-1]]
            while back[-1] != '9001' and len(back) < 9:
                back.append(press(back[-1], 'up'))
            self.assertEqual(back, order[::-1])
            self.assertEqual(press('9801', 'right'), '9811')
            self.assertEqual(press('9811', 'left'), '9801')

    def test_the_port_box_alone_still_leads_up_to_back(self):
        _, press = self.walk(**{'p.switch': 'on', 'p.port': '1', 'p.port.k': 'add', 'p.port.w': '180'})
        self.assertEqual((press('9001', 'down'), press('9802', 'up')), ('9802', '9001'))

    def test_a_grey_switch_is_no_dead_end(self):
        found, press = self.walk(**{'p.switch': 'grey', 'p.b1': 'x'})
        self.assertNotIn('9801', found)
        self.assertEqual((press('9001', 'down'), press('9811', 'left'), press('9811', 'up')), ('9811', '9001', '9001'))


if __name__ == '__main__':
    unittest.main()
