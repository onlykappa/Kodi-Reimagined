"""The Providers window of boards settings-27 and -29: every number on a filter equals the rows it opens, every property the window reads is filled, the arrows
lead somewhere real, and each press does what it says (run here against a stand-in for Kodi's window)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, re, sys, types, unittest
import xml.etree.ElementTree as ET
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import shared_files
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [str(shared_files.BOOT), os.path.join(ROOT, 'migration', 'windows', 'ui')]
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


class SavedLinksCard(World):
    """Board v1.2/settings-34: the third card on Providers, in place of the old Saved sources row."""

    def home(self, windows=True, **state):
        import links_data
        with mock.patch.object(links_data, 'saved_state', return_value=dict({'unique_links': 9857}, **state)):
            return view.build(dict(self.world(), phone=not windows), '')

    def test_the_card_stands_with_the_other_two_on_every_device(self):
        home = self.home()
        self.assertEqual([tile[0] for tile in home['tiles']], ['go:all:g', 'go:history', 'go:saved_links'])
        self.assertEqual(home['tiles'][2][2:], ('9,857', 'saved links \u00b7 on this device'))
        self.assertNotIn('catalogue:', [r['action'] for r in home['rows']])
        phone = self.home(windows=False)      # board v1.5/mobile-19, screen 1
        self.assertEqual(phone['tiles'][2], ('go:saved_links', 'bl', '9,857', 'saved links \u00b7 on this phone'))
        self.assertNotIn('catalogue:', [r['action'] for r in phone['rows']])

    def test_it_says_google_drive_only_once_a_copy_is_there(self):
        on = {'has_google_drive_account': True, 'save_to_drive': True, 'last_successful_save': NOW}
        self.assertEqual(self.home(**on)['tiles'][2][3], 'saved links \u00b7 also on Google Drive')
        for missing in on:
            self.assertEqual(self.home(**dict(on, **{missing: False}))['tiles'][2][3], 'saved links \u00b7 on this device', missing)

    def test_links_that_cannot_be_read_leave_the_page_whole(self):
        import links_data
        with mock.patch.object(links_data, 'saved_state', side_effect=OSError):
            self.assertEqual(len(view.build(self.world(), '')['tiles']), 2)


class NewPages(unittest.TestCase):
    def test_which_old_screens_the_new_pages_replace(self):
        for key, want in (('saved_links', ('saved_links_page', '')), ('history', ('link_history_page', '')), ('all:', ('link_history_page', 'all:')),
                          ('all:g', ('link_history_page', 'all:g')), ('links:debrid:eztv:r', ('link_history_page', 'links:debrid:eztv:r')),
                          ('list:hosted:', ('hosted_page', '')), ('p:hosted:archive', ('hosted_page', 'archive'))):
            self.assertEqual(clean.new_page(key), want, key)
        for key in ('', 'list:debrid:', 'list:all:r', 'p:debrid:eztv', 'live', 'repair', clean.start_key('section:sports')):
            self.assertIsNone(clean.new_page(key), key)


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

    def test_view_all_only_where_there_is_more_than_stands_there(self):
        """HOME PC, 2026-12-31: a provider with one link said "View all 1 links"."""
        world = self.world()
        backup_links.add(self.data, 'movie:99', [{'torrent_hash': '%040x' % 99, 'name': 'One', 'site': 'yts'}], int(NOW), ('One', '2000'))
        one = view.build(world, 'p:debrid:yts')
        self.assertEqual((one['view'], [i['action'] for i in one['items']][2]), (None, 'go:links:debrid:yts:y'))      # its row leads to it
        for links, want in ((5, None), (6, 'View all 6 links')):
            with mock.patch.object(view, '_link_counts', return_value={'g': links, 'r': 0, 'y': 0}):
                screen = view.build(world, 'history')
                self.assertEqual((len(screen['items']), screen['view'] and screen['view'][1]), (5, want))


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = providerspages.page()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1].split('-->', 1)[1])

    def test_every_property_the_window_reads_is_filled(self):
        read = set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', self.text))
        source = open(os.path.join(shared_files.BOOT, 'providers_clean.py'), encoding='utf-8').read()
        filled = set(re.findall(r"'([a-z]+(?:\.[0-9])?)': ", source)) | {'fact.%d.%s' % (n, k) for n in range(1, 5) for k in ('label', 'value')} | {'tile.%d.%s' % (n, k) for n in (1, 2, 3) for k in ('n', 'label')}
        self.assertEqual(read - filled, set())

    def test_ids_are_single_and_every_arrow_points_at_one(self):
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for way in ('onup', 'ondown', 'onleft', 'onright'):
            for node in self.root.iter(way):
                self.assertIn(node.text, ids)
        for ident in ('9001', '50', '71', '60', '61', '62', '63', '70', '74', '72', '73', '75', '76', '77'):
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
    def open(self, argument='', old=True):
        """`old`: the screens as they were, kept here so the rest of Providers is pressed as before (some are the 1.5 pages now: WaysIn presses those)."""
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
                mock.patch.object(clean.pp, 'online', return_value=True), mock.patch('provider_starter.take'), \
                mock.patch.object(clean, 'new_page', (lambda key: None) if old else clean.new_page):
            clean.run(argument)

    def press(self, page, ident, action=None):
        with page.lock:      # choosing the row and pressing it are one step for a person
            if action is not None:
                control = page.getControl(ident)
                control.selectItem(next(n for n, i in enumerate(control.items) if i.getProperty('action') == action))
            page.onClick(ident)

    def test_from_home_into_a_provider_its_links_and_back(self):
        def script(page):
            self.assertEqual((page.props['shape'], page.focus, page.getControl(60).size()), ('home', 60, 4))      # the four kinds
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
            control = page.getControl(61 if clean.shape_of(page.screen, os.name != 'nt') == 'full' else 64)      # a phone shows every link with the list alone
            control.selectItem(49)
            with page.lock:
                page.position()
            self.assertEqual(control.size(), 100)
            control.selectItem(70)
            backup_links.set_state(self.data, 'movie:1', '%040x' % 1, 'broken', NOW)
            page.fill()
            self.assertEqual((control.size(), control.getSelectedPosition()), (100 if os.name == 'nt' else 140, 70))      # a phone shows 11 rows at once, so its next page comes sooner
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


class WaysIn(Pressed):
    """Boards v1.2/settings-34, -35 and -36: each new page opens from Providers, over it, where the old screen was."""

    def pages(self, film=False):
        self.asked = []
        return {name: types.SimpleNamespace(run=lambda *a, name=name: self.asked.append((name,) + a) or (film and name == 'link_history_page'))
                for name in ('saved_links_page', 'hosted_page', 'link_history_page')}

    def windows(self, argument='', film=False, windows=True):
        import links_data
        import p2p_switch
        with mock.patch.dict(sys.modules, self.pages(film)), mock.patch.object(p2p_switch, 'windows', return_value=windows), \
                mock.patch.object(links_data, 'saved_state', return_value={'unique_links': 5}):
            self.open(argument, old=False)

    def test_the_three_cards_and_the_hosted_row(self):
        def script(page):
            for ident in (75, 76, 77):
                self.press(page, ident)
            self.press(page, 60, 'go:list:hosted:')
            self.assertEqual((page.props['shape'], page.closed), ('home', False))      # Providers stays under the page and is drawn again
        self.script = script
        self.windows()
        self.assertEqual(self.asked, [('link_history_page', 'all:g'), ('link_history_page',), ('saved_links_page',), ('hosted_page',)])

    def test_the_three_cards_on_a_phone(self):
        """Boards v1.5/mobile-19 and mobile-21: the two tiles keep their numbers, Saved links is the card under them."""
        def script(page):
            for ident in (72, 73, 77):
                self.press(page, ident)
            self.assertFalse(page.closed)
        self.script = script
        self.windows(windows=False)
        self.assertEqual(self.asked, [('link_history_page', 'all:g'), ('link_history_page',), ('saved_links_page',)])

    def test_a_hosted_source_in_a_list_and_a_providers_links(self):
        self.script = lambda page: (self.press(page, 50, 'go:list:all:'), self.press(page, 61, 'go:p:hosted:archive'), self.press(page, 61, 'go:p:debrid:eztv'), self.press(page, 70))
        self.windows()
        self.assertEqual(self.asked, [('hosted_page', 'archive'), ('link_history_page', 'links:debrid:eztv:')])

    def test_asked_for_by_name_no_providers_window_opens_under_it(self):
        for argument, want in (('hosted:archive', ('hosted_page', 'archive')), ('section:hosted', ('hosted_page',))):
            self.windows(argument)
            self.assertEqual((self.opened, self.asked), ([], [want]), argument)

    def test_providers_leaves_when_the_page_left_for_a_film(self):
        def script(page):
            self.press(page, 76)
            self.assertTrue(page.closed)
        self.script = script
        self.windows(film=True)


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
