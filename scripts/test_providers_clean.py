"""The Providers window of boards settings-27 and -29: every number on a filter equals the rows it opens, every property the window reads is filled, the arrows
lead somewhere real, and each press does what it says (run here against a stand-in for Kodi's window)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, re, sys, types, unittest
import xml.etree.ElementTree as ET
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'migration', 'bundled-bootstrap'), os.path.join(ROOT, 'migration', 'windows', 'ui')]
import backup_links
import own_providers as op
import own_sources
import providers_board as board
import providers_clean as clean
import providers_view as view
import providerspages
import stream_providers as sp
import hosted_providers as hp
import time

NOW = time.time()


class World(follow.Folders):
    def setUp(self):
        super().setUp()
        sp.save(self.root, {'eztv': {'at': int(NOW) - 60, 'state': 'working', 'found': 9, 'test_title': 'Heat'}, 'torrentdownload': {'at': int(NOW) - 60, 'state': 'blocked', 'verdict': 'refuses'},
                            'kick4ss': {'at': int(NOW) - 60, 'state': 'failed', 'verdict': 'no-answer'}})
        self.extractors = [e() for e in own_sources.EXTRACTORS]
        op.save(self.root, {self.extractors[0].key: {'at': int(NOW) - 60, 'state': 'listing', 'listed': 3, 'on': 0}})
        for n in range(30):
            backup_links.add(self.data, 'movie:%d' % n, [{'torrent_hash': '%040x' % n, 'name': 'Film %d' % n, 'site': 'eztv', 'size': 2 ** 31, 'quality': '1080p'}], int(NOW) - n, ('Film %d' % n, '2000'))
        backup_links.set_state(self.data, 'movie:3', '%040x' % 3, 'broken', NOW)

    def world(self, **state):
        data = board.gather(self.root, self.extractors)
        ctx = board.context(self.root)
        base = {'running': '', 'stop': False, 'doing': {}, 'offline': False, 'repaired': '', 'note': '', 'links_left': None}
        base.update(state)
        return {'data': data, 'state': base, 'now': NOW, 'folder': self.data, 'profile': self.root, 'names': {r['key']: r['name'] for s in view.CHECKED for r in data[s]},
                'state_of': board.state_of, 'row_line': lambda s, r: board.row_line(s, r, ctx, NOW), 'covers': clean.covers, 'what': lambda s, r: '', 'repaired': False, 'own_repairs': 0}


class Numbers(World):
    def test_every_number_on_home_and_on_a_filter_is_the_rows_it_opens(self):
        world = self.world()
        home = view.build(world, '')
        for entry in home['menu']:
            listed = view.build(world, entry['action'][3:])
            self.assertEqual(int(entry['sub']), len(listed['items']), entry['label'])
        total = int(home['menu'][-1]['sub'])
        self.assertEqual(total, sum(len(world['data'][s]) for s in view.CHECKED))
        self.assertEqual(sum(int(e['sub']) for e in home['menu'][:3]), total)
        for section in ('debrid', 'hosted', 'sports', 'all'):
            for entry in view.build(world, 'list:%s:' % section)['menu']:
                shown = view.build(world, entry['action'][5:])
                self.assertEqual(int(entry['sub']), len(shown['items']), (section, entry['label']))
                if entry['tone']:
                    self.assertEqual({i['tone'] for i in shown['items']} - {entry['tone']}, set(), (section, entry['label']))

    def test_the_words_on_the_rows(self):
        items = {i['label']: i for i in view.build(self.world(), 'list:debrid:r')['items']}
        self.assertEqual(sorted(i['word'] for i in items.values() if i['word'] != 'Needs setup'), ['Blocked', 'Failed'])
        idle = view.build(self.world(), 'list:sports:y')['items']
        self.assertEqual(sum(i['word'] == 'No games' for i in idle), 1)

    def test_link_numbers_are_the_rows_too_and_a_link_opens(self):
        world = self.world()
        history = view.build(world, 'history')
        self.assertEqual(([int(e['sub']) for e in history['menu'][:4]], len(history['items'])), ([30, 29, 1, 0], 5))
        for chosen, want in (('', 30), ('g', 29), ('r', 1), ('y', 0)):
            screen = view.build(world, 'all:' + chosen)
            self.assertEqual((screen['total'], len(screen['items'])), (want, want))
        mine = view.build(world, 'p:debrid:eztv')
        self.assertEqual((mine['view'][1], len(mine['items']), [i['label'] for i in mine['items']][:2]), ('View all 30 links', 3, ['29 working', '1 broken']))
        link = view.build(world, view.build(world, 'all:')['items'][0]['action'][3:])
        self.assertEqual((link['items'][0]['label'], link['button'][0], link['cap']), ('EZTV', 'checklink', 'FOUND BY 1 PROVIDER'))
        self.assertIsNone(view.build(world, 'link:movie:0|nothing'))


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = providerspages.page()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1].split('-->', 1)[1])

    def test_every_property_the_window_reads_is_filled(self):
        read = set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', self.text))
        source = open(os.path.join(ROOT, 'migration', 'bundled-bootstrap', 'providers_clean.py'), encoding='utf-8').read()
        filled = set(re.findall(r"'([a-z]+(?:\.[0-9])?)': ", source)) | {'fact.%d.%s' % (n, k) for n in range(1, 5) for k in ('label', 'value')} | {'tile.%d.%s' % (n, k) for n in (1, 2) for k in ('n', 'label')}
        self.assertEqual(read - filled, set())

    def test_ids_are_single_and_every_arrow_points_at_one(self):
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for way in ('onup', 'ondown', 'onleft', 'onright'):
            for node in self.root.iter(way):
                self.assertIn(node.text, ids)
        for ident in ('9001', '50', '71', '60', '61', '62', '63', '70', '74', '72', '73'):
            self.assertIn(ident, ids)


class Item(dict):
    def __init__(self, label='', label2=''):
        super().__init__(label=label, label2=label2)

    def setProperty(self, key, value):
        self[key] = value

    def getProperty(self, key):
        return self.get(key, '')


class List:
    def __init__(self):
        self.items, self.at = [], 0

    def reset(self):
        self.items, self.at = [], 0

    def addItems(self, items):
        self.items += items

    def size(self):
        return len(self.items)

    def selectItem(self, at):
        self.at = at

    def getSelectedPosition(self):
        return self.at if self.items else -1

    def getSelectedItem(self):
        return self.items[self.at] if self.items else None


class Pressed(World):
    def open(self, argument=''):
        test = self
        self.opened = []

        class Window:
            def __init__(self, *args):
                self.props, self.controls, self.focus, self.closed = {}, {}, 0, False

            def setProperty(self, key, value):
                self.props[key] = value

            def getControl(self, ident):
                return self.controls.setdefault(ident, List())

            def setFocusId(self, ident):
                self.focus = ident

            def getFocusId(self):
                return self.focus

            def close(self):
                self.closed = True

            def doModal(self):
                test.opened.append(self)
                self.onInit()
                test.script(self)

        class Dialog:
            def yesno(self, *a):
                return test.answer
        gui = types.SimpleNamespace(WindowXMLDialog=Window, ListItem=Item, Dialog=Dialog)
        xbmc = types.SimpleNamespace(getInfoLabel=lambda name: '', executebuiltin=lambda c: None, sleep=lambda ms: time.sleep(.01), log=lambda *a: None, LOGWARNING=2)
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui}), mock.patch.object(op, 'profile_dir', return_value=self.root), \
                mock.patch.object(clean.pp, 'online', return_value=True), mock.patch('provider_starter.take'):
            clean.run(argument)

    def press(self, page, ident, action=None):
        with page.lock:      # choosing the row and pressing it are one step for a person
            if action is not None:
                control = page.getControl(ident)
                control.selectItem(next(n for n, i in enumerate(control.items) if i.getProperty('action') == action))
            page.onClick(ident)

    def test_from_home_into_a_provider_its_links_and_back(self):
        def script(page):
            self.assertEqual((page.props['shape'], page.focus, page.getControl(60).size()), ('home', 60, 4))
            self.press(page, 60, 'go:list:debrid:')
            self.assertEqual(page.props['shape'], 'full')
            self.assertGreater(page.getControl(61).size(), 7)
            self.press(page, 50, 'here:list:debrid:r')
            self.assertEqual(page.props['button'], 'Recheck these')
            self.press(page, 50, 'here:list:debrid:g')
            self.press(page, 61, 'go:p:debrid:eztv')
            self.assertEqual((page.props['title'], page.props['shape'], page.props['view']), ('EZTV', 'three', 'View all 30 links'))
            self.press(page, 50, 'switch')
            self.assertTrue(sp.load(self.root)['eztv']['off'])
            self.press(page, 70)
            self.assertEqual(page.getControl(61).size(), 30)
            for want in ('EZTV', 'Torrent providers', 'Providers'):
                self.press(page, 9001)
                self.assertEqual(page.props['title'], want)
            self.press(page, 9001)
            self.assertTrue(page.closed)
        self.script = script
        self.open()

    def test_kodis_own_repair_shows_and_survives_a_check_all(self):
        import provider_results as results
        before = {('debrid', 'eztv'): {'at': 1, 'state': 'failed', 'verdict': 'no-answer'}}
        results.finish(self.root, before, list(before), 'repair', now=NOW, run=False)
        self.assertEqual((results.fixed_today(self.root, NOW), results.done(self.root, NOW)), (1, {'debrid:eztv': 'fixed'}))
        results.finish(self.root, {('debrid', 'eztv'): {}}, [('debrid', 'eztv')], 'check', now=NOW + 60)
        self.assertEqual((results.fixed_today(self.root, NOW + 90), results.done(self.root, NOW + 90)), (1, {'debrid:eztv': 'fixed'}))
        results.finish(self.root, before, list(before), 'repair', now=NOW + 120)                # the owner's own Repair is newer
        self.assertEqual(results.done(self.root, NOW + 130), {'debrid:eztv': 'fixed'})
        self.assertEqual(results.fixed_today(self.root, NOW + 90000), 0)

    def test_what_a_press_came_to_is_on_the_card_and_an_empty_list_says_so(self):
        link = view.build(self.world(), 'all:')['items'][0]['action'][3:]
        self.assertEqual(view.build(self.world(note='Its sites did not answer.'), link)['sub'], 'Its sites did not answer.')
        self.assertEqual(view.build(self.world(note='Nothing was sent.'), 'p:debrid:eztv')['sub'], 'Nothing was sent.')
        self.assertEqual(view.build(self.world(), 'all:y')['note'], 'Nothing to show here.')

    def test_a_long_list_keeps_its_length_and_place_when_it_is_drawn_again(self):
        for n in range(30, 140):
            backup_links.add(self.data, 'movie:%d' % n, [{'torrent_hash': '%040x' % n, 'name': 'F', 'site': 'eztv'}], int(NOW) - n, ('F', '2000'))

        def script(page):
            self.press(page, 50, 'go:list:all:')
            page.stack[-1] = 'all:'
            page.lists = {}
            page.fill()
            control = page.getControl(61)
            control.selectItem(49)
            with page.lock:
                page.position()
            self.assertEqual(control.size(), 100)
            control.selectItem(70)
            backup_links.set_state(self.data, 'movie:1', '%040x' % 1, 'broken', NOW)
            page.fill()
            self.assertEqual((control.size(), control.getSelectedPosition()), (100, 70))
        self.script = script
        self.open()

    def test_last_repair_is_on_the_window_after_kodis_own_repair(self):
        import provider_results as results
        before = {('debrid', 'eztv'): {'at': 1, 'state': 'failed', 'verdict': 'no-answer'}}

        def rows(page):
            return [i.getProperty('action') for i in page.getControl(50).items]

        def seen(page):
            self.assertIn('go:repair', rows(page))
            self.press(page, 50, 'go:repair')
            self.assertEqual(page.getControl(61).size(), 1)
        self.script = lambda page: self.assertNotIn('go:repair', rows(page))
        self.open()
        results.finish(self.root, before, list(before), 'repair', run=False)          # only Kodi's own
        self.script = seen
        self.open()
        results.finish(self.root, {('debrid', 'eztv'): {}}, [('debrid', 'eztv')], 'check', now=time.time() + 5)      # then a Check all
        self.open()

    def test_a_check_left_running_is_said_and_can_be_stopped(self):
        screen = view.build(self.world(elsewhere=True), '')
        self.assertEqual((screen['sub'], screen['button']), ('A check is still running', ('halt', 'Stop')))
        self.assertNotEqual(view.build(self.world(), '')['button'][0], 'halt')

    def test_waiting_is_said_only_for_a_section_with_something_still_to_be_asked(self):
        lines = lambda left: {r['action'].split(':')[2]: 'Waiting' in r['sub'] for r in view.build(self.world(running='all', left=left, doing={'id': ('debrid', 'eztv'), 'name': 'EZTV', 'n': 1, 'of': 1}), '')['rows']
                              if r['action'].startswith('go:list:')}
        self.assertEqual(lines({('debrid', 'eztv')}), {'debrid': False, 'hosted': False, 'sports': False})
        everything = {(s, r['key']) for s in view.CHECKED for r in board.gather(self.root, self.extractors)[s]}
        self.assertEqual(lines(everything), {'debrid': False, 'hosted': True, 'sports': True})

    def test_a_site_asked_once_more_reads_as_checking_in_a_repair(self):
        items = [('debrid', 'eztv'), ('debrid', 'yts')]
        screen = view.build(self.world(running='all', repairing=items, outcomes={items[0]: False, items[1]: False}, doing={'id': items[0], 'name': 'EZTV', 'n': 1, 'of': 1}), 'repair')
        self.assertEqual([i['word'] for i in screen['items']], ['Checking', 'Down'])
        self.assertEqual([m['sub'] for m in screen['menu']], ['0', '1', '1', '0'])

    def test_check_links_on_one_providers_page_checks_only_its_links(self):
        self.assertEqual((clean.screen_provider('links:debrid:eztv:'), clean.screen_provider('history'), clean.screen_provider('all:g')), ('eztv', None, None))

    def test_the_older_arguments_open_the_same_places(self):
        self.assertEqual([clean.start_key(a) for a in ('', 'section:debrid', 'section:attention', 'section:live', 'stream:eztv', 'sports:e')],
                         ['', 'list:debrid:', 'list:all:r', 'live', 'p:debrid:eztv', 'p:sports:e'])


class History(Pressed):
    def open(self, argument=''):
        with mock.patch.object(clean, 'start_key', lambda a: 'history'):
            super().open(argument)

    def test_history_a_link_remove_asks_first_and_there_is_no_clear(self):
        def script(page):
            self.assertEqual((page.props['title'], page.getControl(63).size()), ('Link history', 5))
            first = page.getControl(63).items[0].getProperty('action')
            self.press(page, 63, first)
            self.answer = False
            self.press(page, 50, 'remove')
            self.assertEqual(backup_links.page(self.data)[0], 30)
            self.answer = True
            self.press(page, 50, 'remove')
            self.assertEqual((backup_links.page(self.data)[0], page.props['title']), (29, 'Link history'))
            self.assertNotIn('clear', [i.getProperty('action') for i in page.getControl(50).items])
            page.stopped = True      # or the page's redraw still reads the history while the test folder is removed
            time.sleep(.3)
        self.script, self.answer = script, False
        self.open()

    test_from_home_into_a_provider_its_links_and_back = None
    test_the_older_arguments_open_the_same_places = None
    test_check_links_on_one_providers_page_checks_only_its_links = None
    test_a_site_asked_once_more_reads_as_checking_in_a_repair = None
    test_a_check_left_running_is_said_and_can_be_stopped = None
    test_last_repair_is_on_the_window_after_kodis_own_repair = None
    test_kodis_own_repair_shows_and_survives_a_check_all = None
    test_what_a_press_came_to_is_on_the_card_and_an_empty_list_says_so = None
    test_a_long_list_keeps_its_length_and_place_when_it_is_drawn_again = None


class SectionNames(unittest.TestCase):
    def test_the_names_and_order_of_board_mobile_10_with_the_keys_unchanged(self):
        import providers_board as board
        import providers_view as view
        self.assertEqual(view.CHECKED, ('debrid', 'sports', 'hosted'))
        names = ('Torrent providers', 'Sports providers', 'Hosted file providers', 'Live TV providers')
        for table in (view.NAMES, board.TITLES):
            self.assertEqual(tuple(table[k] for k in ('debrid', 'sports', 'hosted', 'live')), names)


if __name__ == '__main__':
    unittest.main()
