"""The Free hosted files pages (board v1.2/settings-35-hosted-sources-mockups.html): the words of the list, Sootio's page and a source's page, what each press does,
and the windows the build draws. The backend is a fake with the shape of hosted_backend.get_state(); no site is asked anything."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import re
import sys
import tempfile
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
import ends_at
import hosted_page as page
import hosted_view as view
import hostedpage
import links_data

NOW = 1798550060
UNTIL = 'Resting until ' + ends_at.device_clock(NOW + 840)
TEN = ('HDHub4u', 'MoviesDrive', 'MalluMv', 'CineDoze', 'VixSrc', 'AnimeFlix', 'Pixeldrain', 'MkvBase', 'MkvDrama', 'Vadapav')


def row(key, name, kind='Via Sootio', code='not-checked', own=True, eff=None, rest=0, found=0, first=0.0):
    """One row as hosted_backend.get_state() gives it."""
    checked = code not in ('not-checked', 'off')
    stored = {'working': 'working', 'file-host-refused': 'blocked', 'no-test-title': 'broken', 'timeout': 'failed'}.get(code, 'waiting')
    eff = own if eff is None else eff
    return {'key': key, 'name': name, 'kind': kind, 'off': not own, 'state': stored if checked else 'unchecked', 'check': stored if checked else 'unchecked',
            'record': {'at': NOW - 60, 'state': stored} if checked else {}, 'wait': 0, 'own_enabled': own, 'effective_enabled': eff, 'asked': eff and not rest,
            'reason_code': code if eff else 'off', 'reason': code, 'rest_seconds': rest, 'rest_until': NOW + rest if rest else 0, 'used_up': False, 'rest_text': '', 'two_ways': key in ('4khdhub', 'archive', '111477'),
            'routes': ['sootio'], 'last_check': {'test_type': 'movie', 'title': 'Test Film' if checked else '', 'files_found': found, 'seconds_to_first_file': first,
                                                 'checked_at': NOW - 60 if checked else 0}}


def data(sootio=True, **changes):
    """The board's sample: 3 of 14 working, 6 need a look, 4 not checked, 1 off."""
    codes = {'hdhub4u': 'no-test-title', 'vixsrc': 'file-host-refused', 'animeflix': 'no-test-title', 'mkvdrama': 'no-test-title', 'vadapav': 'timeout'}
    rows = [row('4khdhub', '4KHDHub', 'Website', 'file-host-refused'), row('archive', 'Internet Archive', 'Open library', 'working', found=1, first=3.3),
            row('sootio', 'Sootio', 'Service', 'working', own=sootio, found=12, first=3.3), row('111477', '111477', 'Service', 'resting', rest=840)]
    for name in TEN:
        key = name.lower()
        own = key != 'cinedoze'
        code = 'working' if key == 'pixeldrain' else codes.get(key, 'not-checked')
        rows.append(row(key, name, code=code, own=own, eff=own and sootio, found=1 if key == 'pixeldrain' else 0, first=2.4 if key == 'pixeldrain' else 0.0))
    value = {'rows': rows, 'counts': {'working': 3, 'need_a_look': 6, 'not_checked': 4, 'off': 1, 'sources': 10}, 'sootio_address': 'https://sooti.click'}
    value.update(changes)
    return value


def ago(then, now):
    return 'Today, 4:12 PM'


def cards(props):
    return [props['hs.c%d.title' % n] for n in (1, 2, 3) if props['hs.c%d' % n]]


class Words(unittest.TestCase):
    def test_the_list_as_the_board_draws_it(self):
        props, items = view.list_view(data(), False)
        self.assertEqual((props['hs.head'], props['hs.button'], props['hs.caption']), ('3 of 14 working', 'Check all', '14 PROVIDERS \u00b7 SCROLL FOR MORE'))
        self.assertEqual(props['hs.lines'], '10 sources \u00b7 Sootio asks ten of them[CR]6 need a look \u00b7 4 not checked \u00b7 1 off')
        said = [(i['label'], i['label2'], i['word']) for i in items]
        self.assertEqual(len(said), 14)
        self.assertEqual(said[:4], [('4KHDHub', 'Website \u00b7 the file host refused the file', 'Blocked'),
                                    ('Internet Archive', 'Open library \u00b7 1 file found \u00b7 3.3 s', 'Working'),
                                    ('Sootio', 'Service \u00b7 address sooti.click \u00b7 asks 10 sites', 'Working'),
                                    ('111477', 'Service \u00b7 ' + UNTIL, 'Resting')])
        self.assertIn(('CineDoze', 'Via Sootio \u00b7 turned off', 'Off'), said)
        self.assertIn(('Vadapav', 'Via Sootio \u00b7 did not answer in time', 'Needs a look'), said)
        self.assertEqual(items[0]['action'], 'open:4khdhub')
        self.assertEqual(view.list_view(data(), True)[0]['hs.button'], 'Stop')

    def test_a_site_whose_day_is_spent_says_so_with_the_time_it_is_back(self):
        """Sir, 2026-12-31: only "Resting" did not say that everybody's day is used up, nor when it is over."""
        value = data()
        value['rows'][3].update(used_up=True)
        words = 'Used up for today, back at ' + ends_at.device_clock(NOW + 840)
        self.assertEqual(view.list_view(value, False)[1][3]['label2'], 'Service \u00b7 ' + words)
        props = view.source_view(value, '111477', False, ago, NOW, 30)
        self.assertEqual((props['hs.word'], cards(props)), ('Resting', [words, 'Asks again in 14 minutes', 'Asked two ways']))
        self.assertEqual(props['hs.c1.text'], view.USED_UP)

    def test_a_long_rest_says_hours(self):
        self.assertEqual((view.time_left(59), view.time_left(840), view.time_left(86400)), ('1 min', '14 min', '24 h'))
        self.assertEqual(view.asks_again(840), 'Asks again in 14 minutes')

    def sootio(self, value=None, **more):
        return view.sootio_view(value or data(), more.pop('running', False), ago, NOW, 30, **more)

    def test_sootios_page(self):
        props, items = self.sootio()
        self.assertEqual((props['hs.title'], props['hs.name'], props['hs.kind'], props['hs.word'], props['hs.on']),
                         ('Providers', 'Sootio', 'Free hosted files \u00b7 Service', 'Working', 'on'))
        self.assertEqual(items[0]['label'], 'One service, ten sites')
        self.assertEqual(tuple(i['label'] for i in items if i['kind'] == 'site'), TEN)
        self.assertEqual([i['label'] for i in items[11:]], ['Address Kodi uses', 'When it is asked', 'Last check'])
        self.assertEqual(items[11]['label2'], 'sooti.click')
        self.assertEqual(items[-1]['label2'], 'Today, 4:12 PM \u00b7 a film: Test Film \u00b7 12 files found \u00b7 first in 3.3 s')
        cine = next(i for i in items if i['label'] == 'CineDoze')
        self.assertEqual((cine['sw'], cine['word'], cine['action']), ('off', 'Off', 'flip:cinedoze'))

    def test_sootio_off_keeps_the_sites_and_their_switches(self):
        props, items = self.sootio(data(sootio=False))
        self.assertEqual((props['hs.word'], props['hs.on'], items[0]['label']), ('Off', 'off', 'Sootio is off'))
        sites = [i for i in items if i['kind'] == 'site']
        self.assertEqual({i['dim'] for i in sites}, {'1'})
        self.assertEqual([i['sw'] for i in sites].count('on'), 9)
        self.assertEqual(sites[0]['word'], 'No stream')      # what its own check found stays

    def test_repair(self):
        props, items = self.sootio(running=True, repairing=True)
        self.assertEqual((props['hs.button'], cards(props), items), ('Stop', ['Repairing', 'Address Kodi uses', 'When it is asked'], []))
        props, _ = self.sootio(repaired=('repaired', 'https://sooti.info'))
        self.assertEqual(cards(props)[0], 'Repaired')
        self.assertIn('[B]sooti.click[/B]', props['hs.c1.text'])
        props, _ = self.sootio(repaired=('not-trusted', 'https://sooti.click'))
        self.assertEqual((cards(props)[0], props['hs.word'], props['hs.c2.text']), ('Kodi did not use the new address', 'Needs a look', 'sooti.click (unchanged)'))
        props, items = self.sootio(repaired=('repaired', 'https://sooti.click'))      # it had not moved: the page as usual, never "had moved"
        self.assertEqual((len(items), items[0]['label']), (14, 'Nothing to repair'))
        _, items = self.sootio(repaired=('failed', 'https://sooti.click'))      # Home PC tester: it ended without a word
        self.assertEqual((len(items), items[0]['label']), (14, 'Repair failed'))
        self.assertIn(items[0]['tone'], hostedpage.TILES)

    def source(self, key, value=None, running=False, note=''):
        return view.source_view(value or data(), key, running, ago, NOW, 30, note=note)

    def test_each_state_of_a_source_as_the_board_draws_it(self):
        self.assertEqual(cards(self.source('pixeldrain')), ['Asked through Sootio', 'Last check'])
        self.assertEqual(cards(self.source('vixsrc')), ['The file host refused', 'Asked through Sootio', 'Last check'])
        self.assertTrue(self.source('vixsrc')['hs.c3.text'].endswith('file refused'))
        self.assertEqual(cards(self.source('vadapav')), ['Did not answer in time', 'Asked through Sootio', 'Last check'])
        self.assertTrue(self.source('vadapav')['hs.c3.text'].endswith('no answer in 30 s'))
        self.assertEqual(cards(self.source('111477')), [UNTIL, 'Asks again in 14 minutes', 'Asked two ways'])
        self.assertEqual(cards(self.source('cinedoze')), ['Off', 'Asked through Sootio'])
        self.assertEqual(self.source('pixeldrain')['hs.c1.tone'], 'cd-bl')
        self.assertEqual(self.source('vixsrc')['hs.c1.tone'], 'am-a')

    def test_checking_and_sootio_off(self):
        value = data()
        next(r for r in value['rows'] if r['key'] == 'moviesdrive')['reason_code'] = 'checking'
        props = self.source('moviesdrive', value, running=True)
        self.assertEqual((props['hs.button'], props['hs.busy'], cards(props)), ('Stop', 'check', ['Checking', 'Asked through Sootio']))
        props = self.source('pixeldrain', data(sootio=False))
        self.assertEqual((props['hs.dim'], props['hs.on'], props['hs.word'], cards(props)[0]), ('1', 'on', 'Working', 'Sootio is off'))

    def test_nothing_sent_is_said(self):
        props = self.source('pixeldrain', note='Sootio is asked only with P2P off.')
        self.assertEqual((cards(props)[0], props['hs.c1.text']), ('Nothing was sent', 'Sootio is asked only with P2P off.'))


class Ops:
    def __init__(self, state, value=None):
        self.shared, self.value, self.calls, self.busy = state, value or data(), [], False

    def state(self, checking):
        return self.value

    def set_off(self, key, off):
        self.calls.append(('set_off', key, off))

    def start(self, items, repair):
        self.calls.append(('start', items, repair))
        self.shared.update(running='all' if len(items) > 1 else items[0][1], doing={'id': items[0]}, began=100.0)

    def running(self):
        return self.busy

    def stop(self):
        self.calls.append('stop')

    def ago(self, then, now):
        return ago(then, now)

    def limit(self):
        return 30


class Presses(unittest.TestCase):
    def open(self, key=None, value=None):
        self.state, self.tick = page.shared(), [100.0]
        self.ops = Ops(self.state, value)
        logic = page.Page(self.ops, self.state, lambda props, items: None, key, lambda: NOW, lambda: self.tick[0])
        logic.draw()
        return logic

    def test_check_all_asks_only_what_is_on_and_stop_waits_for_a_second_thought(self):
        logic = self.open()
        logic.press('main')
        _, items, repair = self.ops.calls[0]
        self.assertEqual((len(items), repair), (13, False))
        self.assertNotIn(('hosted', 'cinedoze'), items)
        self.tick[0] = 101.0
        logic.press('main')      # the same tap again: the check goes on
        self.assertEqual(len(self.ops.calls), 1)
        self.tick[0] = 103.0
        logic.press('main')
        self.assertEqual((self.ops.calls[-1], self.state['stop']), ('stop', True))

    def test_a_row_opens_and_back_leaves(self):
        logic = self.open()
        self.assertEqual(logic.press('open:vixsrc'), 'vixsrc')
        self.assertIs(logic.press('back'), False)

    def test_check_again_and_the_switches(self):
        logic = self.open('vixsrc')
        logic.press('main')
        self.assertEqual(self.ops.calls, [('start', [('hosted', 'vixsrc')], False)])
        self.state.update(running='', doing={})
        logic.press('switch')
        logic = self.open('sootio')
        logic.press('flip:cinedoze')
        self.assertEqual(self.ops.calls, [('set_off', 'cinedoze', False)])

    def test_repair_then_what_came_of_it(self):
        logic = self.open('sootio', data(sootio_address='https://sooti.info'))
        logic.press('repair')
        self.assertEqual(self.ops.calls, [('start', [('hosted', 'sootio')], True)])
        self.assertEqual(cards(logic.props)[0], 'Repairing')
        self.ops.value = data()
        next(r for r in self.ops.value['rows'] if r['key'] == 'sootio')['record'].update(repair_outcome='repaired', repair_at=NOW + 2)
        self.state.update(running='', doing={})
        logic.draw()
        self.assertEqual(cards(logic.props)[0], 'Repaired')

    def test_a_check_from_another_window_shows_stop(self):
        logic = self.open('pixeldrain')
        self.ops.busy = True
        logic.draw()
        self.assertEqual(logic.props['hs.button.k'], 'stop')

    def test_the_arrows_follow_the_buttons(self):
        self.assertEqual(page.focus_for({'hs.button.k': 'stop'}, page.REPAIR), page.STOP)
        self.assertEqual(page.focus_for({'hs.button.k': 'white'}, page.STOP), page.MAIN)
        self.assertEqual(page.focus_for({'hs.button.k': 'white'}, page.SWITCH), page.SWITCH)

    def test_rows_change_in_place_and_keep_the_place(self):
        class Item(dict):
            def setLabel(self, value):
                self['label'] = value

            def setLabel2(self, value):
                self['label2'] = value

            def setProperty(self, key, value):
                self[key] = value

        class Rows:
            def __init__(self):
                self.items, self.at, self.resets = [], 0, 0

            def size(self):
                return len(self.items)

            def getSelectedPosition(self):
                return self.at

            def getListItem(self, n):
                return self.items[n]

            def reset(self):
                self.items, self.resets = [], self.resets + 1

            def addItems(self, items):
                self.items += items

            def selectItem(self, at):
                self.at = at

        rows, gui = Rows(), types.SimpleNamespace(ListItem=Item)
        page.fill(rows, view.list_view(data(), False)[1], gui)
        rows.at = 9
        page.fill(rows, view.list_view(data(sootio=False), False)[1], gui)
        self.assertEqual((rows.at, rows.resets, rows.items[2]['word']), (9, 1, 'Off'))


class Data(unittest.TestCase):
    def test_each_call_reaches_the_backend_with_the_right_folder(self):
        results = types.SimpleNamespace(hosted_state=mock.Mock(return_value='state'))
        providers = types.SimpleNamespace(set_off=mock.Mock(), CHECK_SECONDS=30)
        start = mock.Mock()
        board = types.SimpleNamespace(runner=mock.Mock(return_value=(start, None)), busy=mock.Mock(return_value=True), halt=mock.Mock())
        with mock.patch.dict(sys.modules, {'provider_results': results, 'hosted_providers': providers, 'providers_board': board}):
            self.assertEqual(links_data.hosted_state('P', ('sootio',)), 'state')
            links_data.hosted_set_off('P', 'archive', True)
            state = {}
            self.assertIs(links_data.hosted_runner('P', state), start)
            self.assertTrue(links_data.check_running())
            links_data.check_stop()
            self.assertEqual(links_data.check_limit(), 30)
        results.hosted_state.assert_called_once_with('P', checking=('sootio',))
        providers.set_off.assert_called_once_with(links_data.data_folder('P'), 'archive', True)
        board.runner.assert_called_once_with('P', links_data.data_folder('P'), [], state)
        board.halt.assert_called_once_with()


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {hostedpage.LIST_PAGE: hostedpage.list_xml(), hostedpage.SOURCE_PAGE: hostedpage.source_xml()}

    def test_every_property_a_window_reads_is_filled(self):
        for name, text in self.texts.items():
            read = set(re.findall(r'Window\.Property\(([a-z0-9_.]+)\)', text))
            self.assertEqual(read - set(view.KEYS), set(), name)
            item = set(re.findall(r'ListItem\.Property\(([a-z]+)\)', text))
            self.assertEqual(item - set(view.item('', '')), set(), name)

    def test_ids_are_single_and_the_arrows_reach_every_control(self):
        for name, text in self.texts.items():
            root = ET.fromstring(text.split('-->', 1)[1])
            ids = [c.get('id') for c in root.iter('control') if c.get('id')]
            self.assertEqual(len(ids), len(set(ids)), name)
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                for node in root.iter(way):
                    self.assertIn(node.text, ids, name)
            self.assertEqual(dpad.unreachable(text), [], name)

    def test_the_long_lists_scroll_at_the_screens_height(self):
        for name, ident in ((hostedpage.LIST_PAGE, '61'), (hostedpage.SOURCE_PAGE, '62')):
            root = ET.fromstring(self.texts[name].split('-->', 1)[1])
            box = next(c for c in root.iter('control') if c.get('id') == ident)
            self.assertLessEqual(int(box.findtext('top')) + int(box.findtext('height')), 1080, name)
            self.assertTrue(box.findtext('pagecontrol'), name)

    def test_install_writes_both_pages_and_every_picture_they_name(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            (Path(skin) / '1080i/Font.xml').write_text('<fonts><fontset id="Default"></fontset></fonts>', encoding='utf-8')
            done = hostedpage.install(skin)
            fonts = (Path(skin) / '1080i/Font.xml').read_text(encoding='utf-8')
            media = Path(skin) / 'extras/portrait'
            for name in (hostedpage.LIST_PAGE, hostedpage.SOURCE_PAGE):
                self.assertIn(name, done)
                written = (Path(skin) / '1080i' / name).read_text(encoding='utf-8')
                for picture in set(re.findall(r'extras/portrait/(hs_[a-z0-9_]+\.png)', written)):
                    self.assertTrue((media / picture).is_file(), picture)
                for font in set(re.findall(r'<font>([a-z0-9_]+)</font>', written)):
                    self.assertIn('<name>%s</name>' % font, fonts)
            for icon in view.STATES.values():
                self.assertTrue((media / ('hs_i_%s.png' % icon[2])).is_file(), icon[2])


if __name__ == '__main__':
    unittest.main()
