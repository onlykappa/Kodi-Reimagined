"""The Link history pages (board v1.2/settings-36-link-history-mockups.html): each row is the link itself, what each press does, the calls into the saved links and the
windows the build draws. The links are made-up ones in a throwaway folder; no site is asked anything."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import re
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import backup_links
import dpad
import link_history_page as page
import link_history_view as view
import linkhistorypage
import links_data

NOW = 1798550000
NAMES = {'torlock': ('stream', 'Torlock'), 'knaben': ('stream', 'Knaben'), 'torrentio': ('stream', 'Torrentio'), 'yts': ('stream', 'YTS'), 'gone': ('', 'gone')}


def ago(then, now):
    return 'Today, 10:08 PM'


def row(name='Sample.Film.1995.2160p.mkv', quality='4k', state='working', sources=('torlock', 'knaben'), size=58.0, title='movie:949', film='Sample Film', year='1995'):
    """One link as backup_links.page() gives it."""
    return {'title': title, 'link': 'ab' * 20, 'kind': 'torrent', 'name': name, 'size': int(size * (1 << 30)), 'quality': quality, 'seeders': 5, 'title_name': film,
            'year': year, 'first': NOW - 500000, 'last': NOW - 100, 'state': state, 'checked': NOW - 100,
            'providers': [{'name': n, 'first': NOW - 500000, 'last': NOW - 100, 'times': 5} for n in sources]}


class Words(unittest.TestCase):
    counts = {'g': 188, 'r': 6, 'y': 19}

    def test_a_row_is_the_link_with_the_film_after_it(self):
        item = view.item(row(), NAMES)
        self.assertEqual((item['label'], item['word'], item['tone'], item['tag'], item['tagw']), ('Sample.Film.1995.2160p.mkv', 'Working', 'g', '4K', '2'))
        self.assertEqual(item['label2'], '[B][COLOR FFD1D1D6]Torlock +1[/COLOR][/B] \u00b7 58.0 GB \u00b7 Sample Film (1995)')
        show = view.item(row(quality='1080p', state='', sources=('yts',), title='episode:1396:1:1', film='A Show'), NAMES)
        self.assertTrue(show['label2'].endswith('A Show \u00b7 S1 E1'))
        self.assertEqual((show['word'], show['tone'], show['tagw']), ('Not checked', 'y', '5'))
        self.assertEqual((view.tag_of('720p'), view.tag_of('unknown'), view.tag_of('')), (('720p', '4'), ('', ''), ('', '')))
        self.assertEqual(view.item(row(name=''), NAMES)['label'], 'Sample Film (1995)')

    def test_link_history_as_the_board_draws_it(self):
        props, items = view.home(self.counts, 359, 0, [row()] * 5, NAMES, page.shared())
        self.assertEqual((props['lh.title'], props['lh.head'], props['lh.sub']), ('Link history', '359 links', '213 can be opened'))
        self.assertEqual((props['lh.n.all'], props['lh.n.g'], props['lh.n.r'], props['lh.n.y'], props['lh.sel']), ('213', '188', '6', '19', 'all'))
        self.assertEqual((props['lh.cap'], props['lh.view'], props['lh.button'], len(items)), ('NEWEST 5 OF 213', 'View all 213 links', 'Check links', 5))

    def test_nothing_kept_yet(self):
        none = {'g': 0, 'r': 0, 'y': 0}
        props, items = view.home(none, 0, 0, [], NAMES, page.shared())
        self.assertEqual((props['lh.head'], props['lh.note'], props['lh.button'], props['lh.view'], items), ('No named links yet', 'Nothing to show here.', '', '', []))
        self.assertEqual(view.home(none, 12, 12, [], NAMES, page.shared())[0]['lh.note'], '12 older links without a name are not shown.')

    def test_all_links_and_a_filter(self):
        props, items = view.all_links(self.counts, '', [row()] * 50, NAMES, page.shared())
        self.assertEqual((props['lh.title'], props['lh.head'], props['lh.sub'], props['lh.cap']),
                         ('All links', '213 links', 'Each link shown once', '1 TO 7 OF 213 \u00b7 SCROLL FOR MORE'))
        props, items = view.all_links(self.counts, 'r', [row(state='broken')] * 6, NAMES, page.shared())
        self.assertEqual((props['lh.head'], props['lh.sub'], props['lh.tone'], props['lh.icon'], props['lh.sel'], props['lh.cap'], props['lh.scroll'], props['lh.rows']),
                         ('6 links', 'Broken', 'r', 'broken', 'r', '', '', '6'))
        self.assertEqual(view.all_links(self.counts, '', [row()], NAMES, page.shared(), 'Torlock')[0]['lh.title'], 'Torlock \u00b7 links')

    def test_while_checking_and_after(self):
        state = dict(page.shared(), running='links', doing={'n': 3, 'of': 40})
        props, _ = view.all_links(self.counts, '', [row()], NAMES, state)
        self.assertEqual((props['lh.head'], props['lh.sub'], props['lh.button'], props['lh.button.k'], props['lh.tone']), ('Checking links', '3 of 40', 'Stop', 'stop', 'bl'))
        state = dict(page.shared(), links_left=2)
        self.assertEqual(view.all_links(self.counts, '', [row()], NAMES, state)[0]['lh.sub'], '2 titles still waiting')

    def test_one_link(self):
        props, items = view.one(row(quality='1080p', size=11.0, sources=('knaben', 'torrentio', 'gone')), NAMES, page.shared(), ago, NOW)
        self.assertEqual((props['lh.title'], props['lh.head'], props['lh.sub'], props['lh.open'], props['lh.what'], props['lh.film']),
                         ('Link', 'Working link', '1080p \u00b7 11.0 GB', 'Open the film page', 'Film', 'Sample Film (1995)'))
        self.assertEqual((props['lh.found'], props['lh.seen'], props['lh.times'], props['lh.long']), ('FOUND BY 3 PROVIDERS', 'Today, 10:08 PM', '5', ''))
        self.assertRegex(props['lh.first'], r'^\d\d\.\d\d\.\d{4}$')
        self.assertEqual([(i['label'], i['label2'], i['action']) for i in items][:1], [('Knaben', 'Seen today, 10:08 PM', 'provider:stream:knaben')])
        self.assertEqual(items[2]['action'], '')      # a source that is gone opens nothing
        props, _ = view.one(row(name='A.' * 40, title='episode:1:2:3'), NAMES, dict(page.shared(), running='link'), ago, NOW)
        self.assertEqual((props['lh.long'], props['lh.head'], props['lh.button'], props['lh.open'], props['lh.what']),
                         ('1', 'Checking', 'Stop', 'Open the show page', 'Episode'))


class Ops:
    def __init__(self, rows=120):
        self.all = [dict(row(), link='%040d' % n) for n in range(rows)]
        self.calls = []

    def count(self, provider, state):
        return len(self.all) if state == 'working' else 0

    def rows(self, offset, count, provider, state):
        return len(self.all), self.all[offset:offset + count]

    def one(self, title, link):
        return next((r for r in self.all if r['link'] == link), None)

    def remove(self, link):
        self.calls.append(('remove', link))

    def ever(self):
        return 300, 0

    def names(self):
        return NAMES

    def ago(self, then, now):
        return ago(then, now)

    def check(self, title, link, only):
        self.calls.append(('check', title, link, only))

    def stop(self):
        self.calls.append('stop')


class Presses(unittest.TestCase):
    def open(self, screen='home', chosen='', provider='', link=None, rows=120):
        self.state, self.tick, self.ops = page.shared(), [100.0], Ops(rows)
        logic = page.Page(self.ops, self.state, lambda props, items: None, screen, chosen, provider, link, lambda: NOW, lambda: self.tick[0])
        logic.draw()
        return logic

    def test_the_argument_says_which_page_opens(self):
        self.assertEqual(page.start_of(''), ('home', '', ''))
        self.assertEqual(page.start_of('all:r'), ('all', 'r', ''))
        self.assertEqual(page.start_of('links:debrid:torlock:'), ('all', '', 'torlock'))
        self.assertEqual(page.start_of('links:debrid:torlock:g'), ('all', 'g', 'torlock'))

    def test_link_history_opens_the_other_pages(self):
        logic = self.open()
        self.assertEqual(logic.press('filter:r'), ('all', 'r'))
        self.assertEqual(logic.press('view'), ('all', ''))
        self.assertEqual(logic.press(logic.items[0]['action']), ('link', ('movie:949', '%040d' % 0)))
        self.assertIs(logic.press('back'), False)

    def test_a_filter_changes_all_links_in_place(self):
        logic = self.open('all')
        self.assertIs(logic.press('filter:g'), True)
        self.assertEqual((logic.chosen, logic.props['lh.sel']), ('g', 'g'))

    def test_the_long_list_reads_on_as_the_ring_moves(self):
        logic = self.open('all')
        self.assertEqual(len(logic.items), 50)
        logic.moved(6)
        self.assertEqual(logic.props['lh.cap'], '1 TO 7 OF 120 \u00b7 SCROLL FOR MORE')
        logic.moved(7)
        self.assertEqual(logic.props['lh.cap'], '2 TO 8 OF 120 \u00b7 SCROLL FOR MORE')
        logic.moved(40)
        self.assertEqual(len(logic.items), 100)
        logic.moved(34)
        self.assertEqual(logic.props['lh.cap'], '35 TO 41 OF 120 \u00b7 SCROLL FOR MORE')

    def test_moving_inside_what_is_read_does_not_read_again(self):
        logic = self.open('all')
        with mock.patch.object(self.ops, 'rows', side_effect=AssertionError('read again')):
            for at in range(30):
                logic.moved(at)
        self.assertEqual(logic.props['lh.cap'], '24 TO 30 OF 120 \u00b7 SCROLL FOR MORE')

    def test_check_links_and_stop(self):
        logic = self.open('all', provider='torlock')
        logic.press('main')
        self.assertEqual(self.ops.calls, [('check', '', '', 'torlock')])
        self.state.update(running='links', began=100.0)
        logic.press('main')      # the same tap again: the check goes on
        self.assertEqual(len(self.ops.calls), 1)
        self.tick[0] = 103.0
        logic.press('main')
        self.assertEqual((self.ops.calls[-1], self.state['stop']), ('stop', True))

    def test_on_one_link(self):
        link = ('movie:949', '%040d' % 2)
        logic = self.open('link', link=link)
        logic.press('main')
        self.assertEqual(self.ops.calls, [('check', 'movie:949', link[1], None)])
        self.assertEqual(logic.press('film'), ('film', 'movie:949'))
        self.assertEqual(logic.press('provider:stream:knaben'), ('provider', 'stream:knaben'))
        self.assertIs(logic.press('remove'), False)
        self.assertEqual(self.ops.calls[-1], ('remove', link[1]))

    def test_a_link_that_is_gone(self):
        logic = self.open('link', link=('movie:949', 'f' * 40))
        self.assertTrue(logic.gone)

    def test_what_the_buttons_do(self):
        self.assertEqual([page.action_for('all', c) for c in page.MENU], ['filter:', 'filter:g', 'filter:r', 'filter:y'])
        self.assertEqual((page.action_for('link', 9851), page.action_for('home', 70), page.action_for('home', 71)), ('film', 'view', 'main'))


class Data(unittest.TestCase):
    def test_the_saved_links_are_read_and_removed_in_the_right_folder(self):
        with tempfile.TemporaryDirectory() as profile:
            folder = links_data.data_folder(profile)
            backup_links.add(folder, 'movie:949', [{'torrent_hash': 'ab' * 20, 'name': 'Sample.Film.1080p.mkv', 'size': 2.0, 'quality': '1080p', 'site': 'knaben'}],
                             NOW, ('Sample Film', '1995'))
            self.assertEqual((links_data.history_count(profile), links_data.history_count(profile, state='broken'), links_data.history_count(profile, 'yts')), (1, 0, 0))
            total, rows = links_data.history_rows(profile, 0, 5)
            self.assertEqual((total, view.item(rows[0], NAMES)['label']), (1, 'Sample.Film.1080p.mkv'))
            self.assertEqual(links_data.history_one(profile, 'movie:949', 'ab' * 20)['providers'][0]['name'], 'knaben')
            self.assertEqual(links_data.history_ever(profile)[1], 0)
            before = links_data.history_stamp(profile)
            links_data.history_remove(profile, 'ab' * 20)
            self.assertEqual(links_data.history_count(profile), 0)
            self.assertNotEqual(before, 0)

    def check(self, busy=False, **kwargs):
        link_check = types.SimpleNamespace(check_title=mock.Mock(return_value={}), run=mock.Mock(return_value={'left': 4}))
        board = types.SimpleNamespace(busy=lambda: busy, _home=lambda: None)

        def hold(home, thread):
            thread.start()
            thread.join(20)

        marks = types.SimpleNamespace(hold=hold, halted=lambda home: False)
        streams = types.SimpleNamespace(off_keys=lambda profile: {'yts'})
        hosted = types.SimpleNamespace(is_on=lambda key, folder: False)
        state = page.shared()
        with mock.patch.dict(sys.modules, {'link_check': link_check, 'providers_board': board, 'check_mark': marks, 'stream_providers': streams,
                                           'hosted_providers': hosted}):
            links_data.check_links('P', state, **kwargs)
        return state, link_check

    def test_check_links_leaves_out_what_is_off(self):
        state, link_check = self.check(only='torlock')
        self.assertEqual((state['running'], state['links_left']), ('', 4))
        args, kwargs = link_check.run.call_args
        self.assertEqual((args[0], kwargs['off'], kwargs['only']), (links_data.data_folder('P'), {'yts', 'archive'}, 'torlock'))

    def test_check_this_link_says_when_nobody_answered(self):
        state, link_check = self.check(title='movie:949', link='ab' * 20)
        self.assertEqual(state['note'], 'Its sites did not answer. Nothing was changed.')
        link_check.check_title.assert_called_once()

    def test_one_check_at_a_time(self):
        state, link_check = self.check(busy=True)
        self.assertEqual(state['note'], 'A check is still running')
        link_check.run.assert_not_called()


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {linkhistorypage.HOME_PAGE: linkhistorypage.home_xml(), linkhistorypage.ALL_PAGE: linkhistorypage.all_xml(),
                     linkhistorypage.LINK_PAGE: linkhistorypage.link_xml()}

    def test_every_property_a_window_reads_is_filled(self):
        for name, text in self.texts.items():
            read = set(re.findall(r'Window\.Property\(([a-z0-9_.]+)\)', text))
            self.assertEqual(read - set(view.KEYS), set(), name)
            item = set(re.findall(r'ListItem\.Property\(([a-z]+)\)', text))
            self.assertEqual(item - set(view.item(row(), NAMES)), set(), name)

    def test_ids_are_single_and_the_arrows_reach_every_control(self):
        for name, text in self.texts.items():
            root = ET.fromstring(text.split('-->', 1)[1])
            ids = [c.get('id') for c in root.iter('control') if c.get('id')]
            self.assertEqual(len(ids), len(set(ids)), name)
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                for node in root.iter(way):
                    self.assertIn(node.text, ids, name)
            self.assertEqual(dpad.unreachable(text), [], name)

    def test_a_rows_second_line_is_one_line(self):
        """Live round: site, size and a long film name in a wrapping box ran onto a second line and was cut off."""
        for name in (linkhistorypage.HOME_PAGE, linkhistorypage.ALL_PAGE):
            shown = [c for c in ET.fromstring(self.texts[name]).iter('control') if c.findtext('label') == '$INFO[ListItem.Label2]']
            self.assertTrue(shown, name)
            self.assertEqual({c.get('type') for c in shown}, {'label'}, name)

    def test_the_lists_stay_on_the_screen(self):
        for name, ident, rows in ((linkhistorypage.HOME_PAGE, '63', 5), (linkhistorypage.ALL_PAGE, '61', 7), (linkhistorypage.LINK_PAGE, '62', 4)):
            root = ET.fromstring(self.texts[name].split('-->', 1)[1])
            box = next(c for c in root.iter('control') if c.get('id') == ident)
            self.assertEqual(int(box.findtext('height')), rows * linkhistorypage.PITCH, name)
            self.assertLessEqual(int(box.findtext('top')) + int(box.findtext('height')), 1080, name)

    def test_install_writes_the_pages_and_every_picture_they_name(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            (Path(skin) / '1080i/Font.xml').write_text('<fonts><fontset id="Default"></fontset></fonts>', encoding='utf-8')
            done = linkhistorypage.install(skin)
            fonts = (Path(skin) / '1080i/Font.xml').read_text(encoding='utf-8')
            media = Path(skin) / 'extras/portrait'
            for name in (linkhistorypage.HOME_PAGE, linkhistorypage.ALL_PAGE, linkhistorypage.LINK_PAGE):
                self.assertIn(name, done)
                written = (Path(skin) / '1080i' / name).read_text(encoding='utf-8')
                for picture in set(re.findall(r'extras/portrait/(lh_[a-z0-9_]+\.png)', written)):
                    self.assertTrue((media / picture).is_file(), picture)
                for font in set(re.findall(r'<font>([a-z0-9_]+)</font>', written)):
                    self.assertIn('<name>%s</name>' % font, fonts)
            for icon in linkhistorypage.ICON_NAMES:
                self.assertTrue((media / ('lh_i_%s.png' % icon)).is_file(), icon)


if __name__ == '__main__':
    unittest.main()
