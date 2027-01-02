"""Free hosted files on a phone (approved board v1.5/mobile-20): the two pages, the board's words in every state, and hosted_page.py opening the phone's page on a phone and the
Windows one on Windows. The backend is the fake of test_hosted_page.py; no site is asked anything."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import test_hosted_page as windows_test      # its sample rows; it also puts the source folders on the path
from test_hosted_page import NOW, TEN, UNTIL, ago, data

import hosted_page as page
import hosted_phone_page as phone
import hosted_providers
import hosted_view as view
import hostedpage
import pages
import portrait
import settings_page

SHORT = 1920      # a home-button phone's screen


def said(key=None, value=None, **more):
    """What the phone's page shows -> (properties, rows)."""
    value, running = value or data(), more.pop('running', False)
    if key is None:
        props, items = view.list_view(value, running)
    elif key == view.SOOTIO:
        props, items = view.sootio_view(value, running, ago, NOW, 30, **more)
    else:
        props, items = view.source_view(value, key, running, ago, NOW, 30, **more), []
    return phone.phone(props, items, value, key, ago, NOW, 30)


def cards(props):
    return [(props['hs.c%d.title' % n], props['hs.c%d.text' % n]) for n in (1, 2, 3) if props['hs.c%d' % n]]


THROUGH = ('Asked through Sootio', 'So it stops when Sootio is off.')
WHEN = ('When it is asked', 'Only when no debrid service is signed in. Usually does not work over a VPN.')
ADDRESS = ('Address Kodi uses', 'sooti.click')


class Words(unittest.TestCase):
    def test_1_the_list(self):
        props, items = said()
        self.assertEqual((props['hs.title'], props['hs.head'], props['hs.button']), ('Free hosted files', '3 of 14 working', 'Check all'))
        self.assertEqual(props['hs.lines'], '10 sources \u00b7 Sootio asks ten[CR]6 need a look \u00b7 3 not checked \u00b7 1 off \u00b7 1\u00a0resting')
        self.assertEqual([(i['label'], i['label2'], i['word']) for i in items[:5]], [
            ('4KHDHub', 'Website \u00b7 the file host refused', 'Blocked'), ('Internet Archive', 'Open library \u00b7 1 file found \u00b7 3.3 s', 'Working'),
            ('Sootio', 'Service \u00b7 sooti.click \u00b7 asks 10 sites', 'Working'), ('111477', UNTIL, 'Resting'),
            ('HDHub4u', 'Via Sootio \u00b7 nothing for the test title', 'No stream')])
        self.assertEqual([i['action'] for i in items], ['open:' + r['key'] for r in data()['rows']])
        value = data()
        value['rows'][3].update(rest_seconds=0, reason_code='not-checked')
        self.assertTrue(said(value=value)[0]['hs.lines'].endswith('4 not checked \u00b7 1 off'))      # no "0 resting"
        self.assertEqual(said(running=True)[0]['hs.button'], 'Stop')

    def test_3_and_4_sootio(self):
        props, items = said('sootio')
        self.assertEqual((props['hs.name'], props['hs.kind'], props['hs.word'], props['hs.button']), ('Sootio', 'Free hosted files \u00b7 Service', 'Working', 'Check again'))
        self.assertEqual((items[0]['label'], items[0]['label2']), ('One service, ten sites', 'Turn Sootio off and none is asked.'))
        self.assertEqual([(i['label'], i['kind']) for i in items[1:11]], [(name, 'site') for name in TEN])
        self.assertEqual((items[5]['label2'], items[5]['word'], items[5]['sw']), ('The file host refused the file', 'Blocked', 'on'))
        self.assertEqual([(i['label'], i['label2']) for i in items[11:]], [ADDRESS, WHEN, ('Last check', 'Today, 4:12 PM \u00b7 Test Film \u00b7 12 files \u00b7 3.3\u00a0s')])

    def test_a_number_and_its_s_stay_on_one_line(self):
        import hosted_phone_page as page
        text = 'aaaa 3.3\u00a0s'
        self.assertEqual(page._tall(text, page.lines_in.__globals__['text_width']('aaaa 3.3', 35)), 2)      # "s" alone would not need a line of its own

    def test_5_sootio_off(self):
        props, items = said('sootio', data(sootio=False))
        self.assertEqual((props['hs.word'], props['hs.on'], items[0]['label'], items[0]['label2']),
                         ('Off', 'off', 'Sootio is off', 'The ten sites are not asked either. Their own switches are kept.'))
        self.assertEqual({i['dim'] for i in items if i['kind'] == 'site'}, {'1'})

    def test_6_to_10_one_source(self):
        want = {'pixeldrain': ('Working', [THROUGH, ('Last check', 'Today, 4:12 PM \u00b7 Test Film \u00b7 1 file \u00b7 2.4\u00a0s')]),
                'vixsrc': ('Blocked', [('The file host refused', 'It listed a file, but the place holding it said no. Try again later, or turn it off. Nothing is wrong on your side.'),
                                       THROUGH, ('Last check', 'Today, 4:12 PM \u00b7 file refused')]),
                'vadapav': ('Needs a look', [('Did not answer in time', 'It may be down for everyone. Check again, or turn it off so Kodi stops waiting.'),
                                             THROUGH, ('Last check', 'Today, 4:12 PM \u00b7 no answer in 30 s')]),
                '111477': ('Resting', [(UNTIL, 'Its file host asked Kodi to wait, so Kodi leaves it alone. Nothing is wrong on your side.'),
                                       ('Asks again in 14 minutes', 'Today, 4:12 PM'), ('Asked two ways', 'By itself, and through Sootio.')]),
                'cinedoze': ('Off', [('Off', 'It is off, so it is not asked.'), THROUGH])}
        for key, (word, shown) in want.items():
            props, _ = said(key)
            self.assertEqual((props['hs.word'], cards(props)), (word, shown), key)

    def test_a_site_whose_day_is_spent_says_what_windows_says(self):
        value = data()
        value['rows'][3].update(used_up=True)
        words = view.rest_words(value['rows'][3])
        self.assertTrue(words.startswith('Used up for today, back at '), words)
        self.assertEqual(said(value=value)[1][3]['label2'], words)
        self.assertEqual(cards(said('111477', value)[0])[0], (words, view.USED_UP))

    def test_the_words_of_a_rest_fit_their_line_in_every_language(self):
        """The list's grey line does not scroll and is not wrapped: with the longest way of writing a time it must fit beside the row's picture."""
        import notifications_skin
        import phone_words
        for code in phone_words.COLUMNS:
            text = phone_words.merged('resource.language.' + code)
            entry = {eval(e): eval(own) for _, e, own in phone_words._ENTRY.findall(text)}
            for words in ('Used up for today, back at %s', 'Resting until %s'):
                line = (entry[words] or words) % '12:01 AM'
                self.assertLessEqual(notifications_skin.text_width(line, 35), 1080 - 2 * 54 - phone.TX - 34, (code, line))

    def test_11_checking(self):
        value = data()
        next(r for r in value['rows'] if r['key'] == 'moviesdrive')['reason_code'] = 'checking'
        props, _ = said('moviesdrive', value, running=True)
        self.assertEqual((props['hs.word'], props['hs.button'], cards(props)), ('Checking', 'Stop', [('Checking', 'Asking for up to three titles.'), THROUGH]))
        self.assertEqual(props['hs.c1.tall'], '2')      # one line of words and the bar

    def test_12_on_but_sootio_is_off(self):
        props, _ = said('pixeldrain', data(sootio=False))
        self.assertEqual((props['hs.word'], props['hs.on'], props['hs.dim']), ('Working', 'on', '1'))
        self.assertEqual(cards(props)[:2], [('Sootio is off', 'So Pixeldrain is not asked now. Its own switch is kept.'), THROUGH])

    def test_13_to_15_repair(self):
        props, items = said('sootio', running=True, repairing=True)
        self.assertEqual((props['hs.word'], props['hs.icon'], props['hs.button'], items), ('Repairing', 'wrench', 'Stop', []))
        self.assertEqual(cards(props), [('Repairing', 'Looking for its current address. Only addresses Kodi knows are tried.'), ADDRESS, WHEN])
        props, _ = said('sootio', repaired=('repaired', 'https://sooti.info'))
        self.assertEqual(cards(props), [('Repaired', 'Sootio had moved. Kodi checked the new address and now uses sooti.click. Check again to be sure.'), ADDRESS, WHEN])
        props, _ = said('sootio', repaired=('not-trusted', 'https://sooti.click'))
        self.assertEqual((props['hs.word'], cards(props)), ('Needs a look', [('Kodi did not use the new address', 'It is an address Kodi does not know, so nothing was changed.'), ADDRESS, WHEN]))

    def test_no_word_about_p2p_and_no_words_of_a_pc(self):
        off, found = data(sootio=False), []
        for value in (data(), off):
            for key in [None] + [r['key'] for r in value['rows']]:
                props, items = said(key, value)
                found += [v for v in props.values()] + [i[k] for i in items for k in ('label', 'label2', 'word')]
        found += [phone.list_page(portrait), phone.source_page(portrait)]
        for text in found:
            self.assertIsNone(re.search(r'p2p|torrent|elementum|this pc|iphone', re.sub('IOSPhone', '', text), re.I), text[:200])

    def test_a_note_stays_and_long_words_get_the_height_they_need(self):
        props, _ = said('pixeldrain', note='x' * 30 + ' word' * 60)
        self.assertEqual((props['hs.c1.title'], props['hs.c1.tall']), ('Nothing was sent', '6'))
        self.assertEqual({said(r['key'])[0]['hs.c1.tall'] for r in data()['rows'] if r['key'] != 'sootio'} - set('123456'), set())
        self.assertTrue(all(i['tall'] in '123456' for i in said('sootio')[1] if i['kind'] != 'site'))


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {phone.LIST_PAGE: phone.list_page(portrait), phone.SOURCE_PAGE: phone.source_page(portrait)}
        cls.roots = {name: ET.fromstring(text) for name, text in cls.texts.items()}

    def ids(self, name):
        return [int(c.get('id')) for c in self.roots[name].iter('control') if c.get('id')]

    def test_the_ids_the_logic_uses_are_there_once(self):
        self.assertEqual((phone.ROWS, phone.SITES, phone.MAIN, phone.REPAIR, phone.STOP, phone.SWITCH, phone.BACK),
                         (page.ROWS, page.SITES, page.MAIN, page.REPAIR, page.STOP, page.SWITCH, page.BACK_BUTTON))
        for name, need in ((phone.LIST_PAGE, {page.ROWS, page.MAIN, page.BACK_BUTTON}),
                           (phone.SOURCE_PAGE, {page.SITES, page.MAIN, page.REPAIR, page.STOP, page.SWITCH, page.BACK_BUTTON})):
            ids = self.ids(name)
            self.assertEqual(len(ids), len(set(ids)), name)
            self.assertEqual(need - set(ids), set(), name)
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                self.assertEqual({int(node.text) for node in self.roots[name].iter(way)} - set(ids), set(), name)

    def test_there_is_a_row_for_every_provider(self):
        self.assertEqual((phone.LISTED, phone.TEN), (len(hosted_providers.KEYS), len(hosted_providers.EXTRA_HTTP)))
        self.assertEqual(len(said()[1]), phone.LISTED)
        self.assertEqual(len(said('sootio')[1]), 1 + phone.TEN + phone.AFTER)
        buttons = [i for name in self.texts for i in self.ids(name) if phone.row_of(i)]
        self.assertEqual({phone.row_of(i) for i in buttons}, {(page.ROWS, n) for n in range(14)} | {(page.SITES, n) for n in range(1, 11)})
        self.assertIsNone(phone.row_of(page.MAIN))

    def test_every_property_is_filled_and_shown(self):
        read = set()
        for text in self.texts.values():
            read |= set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)\)', text))
            self.assertEqual(set(re.findall(r'ListItemAbsolute\(\d+\)\.Property\(([a-z]+)\)', text)) - set(view.item('', '')) - {'tall'}, set())
        self.assertEqual(read - set(view.KEYS), set())
        # the board has no "14 PROVIDERS, SCROLL FOR MORE" line; hs.c1.bar is filled by nothing
        self.assertEqual(set(view.KEYS) - read, {'hs.caption', 'hs.c1.bar'})

    def test_every_picture_exists(self):
        with mock.patch.object(portrait, 'png', lambda *size: b''):      # their names only: drawing them all takes a minute
            have = set(phone.textures(portrait)) | set(portrait.textures()) | set(settings_page.textures(portrait)) | set(pages.textures(portrait))
        icons = {i['icon'] for value in (data(), data(sootio=False)) for key in (None, 'sootio') for i in said(key, value)[1]}
        icons |= {p[k] for r in data()['rows'] for p in [said(r['key'])[0]] for k in ('hs.icon', 'hs.c1.icon', 'hs.c2.icon', 'hs.c3.icon') if p[k]} | {'wrench', 'spin', 'play'}
        self.assertEqual({'hp_i_%s.png' % i for i in icons} - have, set())
        for text in self.texts.values():
            named = set(re.findall(r'extras/portrait/([A-Za-z0-9_]+\.png)', text))
            self.assertEqual(named - have, set())
        fonts = {f[0] for f in portrait.FONTS}
        self.assertEqual({f for text in self.texts.values() for f in re.findall(r'<font>([^<]+)</font>', text)} - fonts, set())

    def test_the_icons_are_the_windows_pages_own(self):
        for name, text in phone.ICONS.items():
            self.assertEqual(base64.b64decode(text), hostedpage.PICTURES['hs_i_%s.png' % name](), name)

    def test_conditions_are_kodis(self):
        for text in self.texts.values():
            self.assertNotIn('!(', text)
            for condition in re.findall(r'<visible>([^<]*)</visible>|condition="([^"]*)"', text):
                condition = ''.join(condition)
                self.assertEqual(condition.count('('), condition.count(')'), condition)
                self.assertFalse(' | ' in condition and ' + ' in condition and '[' not in condition, condition)

    def test_it_scrolls_and_its_foot_is_on_the_lower_edge(self):
        """The rows are in one scrolling page that ends where the screen does, on the tall and the short screen; the buttons of a source stand on the lower edge."""
        for name, foot in ((phone.LIST_PAGE, 0), (phone.SOURCE_PAGE, phone.FOOT)):
            root = self.roots[name]
            scroll = next(c for c in root.iter('control') if c.get('type') == 'grouplist')
            self.assertEqual((scroll.findtext('bottom'), scroll.findtext('height')), (str(foot), None))
            self.assertLess(int(scroll.findtext('top')), SHORT - 1000)
            inside = {c.get('id') for c in scroll.iter('control')}
            outside = {c.get('id') for c in root.iter('control') if c.get('type') == 'button'} - inside
            self.assertEqual(outside, {'9001'} if not foot else {'9001', '9811', '9812', '9813'})
            for part in scroll.findall('control'):
                self.assertTrue(part.findtext('height').isdigit())
            if foot:
                bar = next(c for c in root.iter('control') if c.get('type') == 'group' and c.findtext('bottom') == '0')
                self.assertEqual({c.get('id') for c in bar.iter('control') if c.get('id')}, {'9811', '9812', '9813'})
                self.assertEqual(bar.findtext('height'), str(portrait.HEIGHT))

    def test_touch_targets_and_no_tab_bar(self):
        for name, root in self.roots.items():
            for button in (c for c in root.iter('control') if c.get('type') == 'button'):
                self.assertGreaterEqual(int(button.findtext('height')), 118, button.get('id'))      # 44 pt
            self.assertNotIn('id="9200"', self.texts[name])

    def test_files_gives_both_pages(self):
        out = phone.files(portrait)
        self.assertEqual({k for k in out if k.endswith('.xml')}, {'portrait/IOSPhoneHosted.xml', 'portrait/IOSPhoneHostedSource.xml'})
        self.assertTrue(all(isinstance(v, bytes) for v in out.values()))


class Item(dict):
    def setLabel(self, value): self['label'] = value
    def setLabel2(self, value): self['label2'] = value
    def setProperty(self, key, value): self[key] = value
    def getProperty(self, key): return self.get(key, '')


class Rows(object):
    def __init__(self): self.items = []
    def size(self): return len(self.items)
    def getSelectedPosition(self): return 0
    def getListItem(self, n): return self.items[n]
    def getSelectedItem(self): return self.items[0]
    def reset(self): self.items = []
    def addItems(self, items): self.items += items
    def selectItem(self, at): pass


class Opened(unittest.TestCase):
    """hosted_page.run() with a made-up Kodi: which file opens, where the arrows start and what a press on a row does."""
    def go(self, windows, press=None, key=None):
        seen = []

        class Dialog(object):
            def __init__(self, xml, *place):
                self.xml, self.place, self.props, self.lists, self.focus = xml, place, {}, {}, None
                seen.append(self)
            def getControl(self, ident): return self.lists.setdefault(ident, Rows())
            def setProperty(self, name, value): self.props[name] = value
            def clearProperty(self, name): self.props.pop(name, None)
            def setFocusId(self, ident): self.focus = ident
            def getFocusId(self): return self.focus or 0
            def close(self): pass
            def doModal(self):
                self.onInit()
                if press and len(seen) == 1:
                    self.onClick(press)

        monitor = types.SimpleNamespace(abortRequested=lambda: True)
        kodi = {'xbmc': types.SimpleNamespace(Monitor=lambda: monitor, log=lambda *a: None, LOGINFO=1),
                'xbmcgui': types.SimpleNamespace(WindowXMLDialog=Dialog, ListItem=Item), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: 'P'),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda name: types.SimpleNamespace(getAddonInfo=lambda what: 'HERE')),
                'p2p_switch': types.SimpleNamespace(windows=lambda: windows),
                'tool_windows': types.SimpleNamespace(build=lambda cls, xml: cls(xml, 'HERE', 'Default', '1080i'))}
        if windows:
            kodi['hosted_phone_page'] = None      # Windows never loads the phone's layout: an import would fail here
        made = lambda profile, state: windows_test.Ops(state)
        with mock.patch.dict(sys.modules, kodi), mock.patch.object(page, 'Ops', made):
            page.run(key)
        return seen

    def test_windows_opens_what_it_always_did(self):
        first, = self.go(True)
        self.assertEqual((first.xml, first.place, first.focus), ('IOSWinHosted.xml', ('HERE', 'Default', '1080i'), page.ROWS))
        props, items = view.list_view(data(), False)
        self.assertEqual(first.props, {k: v for k, v in props.items() if v})
        self.assertEqual([dict(i) for i in first.lists[page.ROWS].items], items)
        source, = self.go(True, key='vixsrc')
        self.assertEqual((source.xml, source.focus), ('IOSWinHostedSource.xml', page.MAIN))
        self.assertEqual(source.props, {k: v for k, v in view.source_view(data(), 'vixsrc', False, ago, NOW, 30).items() if v})
        self.assertEqual([w.xml for w in self.go(True, page.ROWS)], ['IOSWinHosted.xml', 'IOSWinHostedSource.xml'])
        self.assertEqual(len(self.go(True, phone.ROW_BUTTONS)), 1)      # the phone's row buttons mean nothing there

    def test_a_phone_opens_its_own_pages(self):
        first, second = self.go(False, phone.ROW_BUTTONS + 8)
        self.assertEqual((first.xml, first.focus, second.xml, second.key), (phone.LIST_PAGE, None, phone.SOURCE_PAGE, 'vixsrc'))
        self.assertTrue(first.props['hs.lines'].endswith('1\u00a0resting'))
        self.assertEqual(second.props['hs.c2.text'], 'So it stops when Sootio is off.')
        sootio, = self.go(False, key='sootio')
        self.assertEqual((sootio.xml, len(sootio.lists[page.SITES].items), sootio.lists[page.SITES].items[12]['tall']), (phone.SOURCE_PAGE, 14, '2'))

    def test_a_sites_switch_on_the_phone(self):
        with mock.patch.object(windows_test.Ops, 'set_off') as flipped:
            self.go(False, phone.SITE_BUTTONS + 4, 'sootio')
        flipped.assert_called_once_with('cinedoze', False)


del windows_test.Words, windows_test.Presses, windows_test.Data, windows_test.Drawn      # they run in their own file

if __name__ == '__main__':
    unittest.main()
