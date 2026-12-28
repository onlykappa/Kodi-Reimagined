"""Version 1.4: the approved Providers board (settings-22): what the page says, Repair, waits a site asked for, and every arrow-key path."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import tempfile
import time
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import independent_sites as sites       # noqa: E402
import providers_board as board         # noqa: E402
import providers_page as page           # noqa: E402
import source_contract as contract      # noqa: E402
import stream_providers as sp           # noqa: E402
import torrent_gate                     # noqa: E402

torrent_gate.needed = lambda profile=None: False      # these are about the page, on fake answers; the gate has its own tests (test_torrent_gate.py)
NOW = time.time()
IDLE = {'running': '', 'doing': {}}


class Fake:
    name = 'torlock'

    def __init__(self, error=None, found=1):
        self.error, self.found, self.asked = error, found, 0

    def applies(self, request):
        return True

    def plan(self, request):
        return ['https://x.invalid/']

    def parse(self, text, request):
        return [{'name': 'Heat 1995 1080p', 'torrent_hash': '%040x' % (i + 1), 'seeders': 3, 'size': 0.0} for i in range(self.found)]

    def fetch(self, url, timeout):
        self.asked += 1
        if self.error:
            raise self.error
        return 'x'


def refused(code, headers=None):
    return urllib.error.HTTPError('https://x.invalid/', code, 'no', headers or {}, None)


def folder(test):
    temp = tempfile.TemporaryDirectory()
    test.addCleanup(temp.cleanup)
    return temp.name


def row(profile, key):
    return next(r for r in sp.rows(profile) if r['key'] == key)


class Words(unittest.TestCase):
    def setUp(self):
        self.profile = folder(self)

    def check(self, key, fake):
        return sp.run_check(self.profile, key, fake, fake.fetch, now=NOW)

    def test_counts_sources_and_groups_claim_only_what_is_known(self):
        props = page.list_properties(sp.rows(self.profile), NOW, IDLE, 'streaming')
        self.assertEqual((props['n.total'], props['n.sources'], props['n.off'], props['n.unchecked'], props['n.attention']), ('22', '13', '2', '20', '0'))
        self.assertEqual((props['prov.2.src'], props['prov.1.hint']), ('Many sites', 'each looks through many sites'))
        self.assertEqual(props['prov.12.src'], '1 source')
        self.assertTrue(props['banner'].startswith('Nothing has been checked yet.'))
        self.assertEqual(props['attn.lead'], '')

    def test_the_ones_that_need_a_look_come_first_in_their_group_and_on_the_bar(self):
        self.check('torlock', Fake(refused(403)))
        self.check('rutor', Fake(found=0))
        rows = page.ordered(sp.rows(self.profile), NOW)
        props = page.list_properties(sp.rows(self.profile), NOW, IDLE, 'streaming')
        first_site = next(n for n in range(1, 29) if props['prov.%d.head' % n].startswith('SITES'))
        self.assertEqual({props['prov.%d.name' % (first_site + 1)], props['prov.%d.name' % (first_site + 2)]}, {'Torlock', 'Rutor'})
        self.assertEqual(props['attn.lead'], '2 need a look first:')
        self.assertEqual([r['key'] for r in rows if page.stream_state(r, NOW) in page.PROBLEMS], [x for x in (r['key'] for r in rows) if x in ('torlock', 'rutor')])
        self.assertEqual(page.stream_line(row(self.profile, 'torlock'), NOW), 'Refused this PC')
        self.assertEqual(page.stream_line(row(self.profile, 'rutor'), NOW), 'Nothing for the test film')
        running = page.list_properties(sp.rows(self.profile), NOW, {'running': 'all', 'doing': {'key': 'knaben', 'n': 2, 'of': 20}}, 'streaming')
        self.assertEqual((running['attn.lead'], running['attn.1'], running['banner']), ('', '', ''))
        self.assertIn('Knaben', running['run.title'])

    def test_a_working_row_says_results_and_no_internet_is_said(self):
        self.check('yts', Fake(found=2))
        self.assertRegex(page.stream_line(row(self.profile, 'yts'), NOW), r'^Movies only \u00b7 2 results')
        props = page.list_properties(sp.rows(self.profile), NOW, {'running': '', 'doing': {}, 'offline': True}, 'streaming')
        self.assertEqual(props['offline'], '1')
        self.assertTrue(props['banner'].startswith('No internet.'))
        self.assertFalse(page.online(mock.Mock(side_effect=OSError)))

    def test_a_site_that_asked_us_to_wait_is_not_asked_again_and_repair_keeps_the_wait(self):
        fake = Fake(refused(429, {'Retry-After': '600'}))
        before = time.time()      # the wait counts from the check itself, not from when this file was loaded (NOW)
        self.check('torlock', fake)
        self.check('torlock', fake)
        until, record = sp.repair(self.profile, 'torlock', fake, fake.fetch, now=NOW)
        self.assertEqual(fake.asked, 1)
        self.assertAlmostEqual(until, before + 600, delta=5)
        self.assertEqual(record['kind'], contract.REFUSED)
        props = page.stream_detail_properties(row(self.profile, 'torlock'), NOW, IDLE, 'torlock')
        self.assertEqual(props['what.title'], 'What happened')
        self.assertIn('asked this PC to wait', props['what.text'])
        self.assertIn(page.clock_of(until), props['what.text'])
        self.assertEqual(sp.health_of(self.profile).state('torlock'), 'cooldown')      # searches wait as well

    def test_a_wait_a_search_was_told_is_kept_too(self):
        sp.health_of(self.profile).record('knaben', contract.REFUSED, 900)
        fake = Fake()
        sp.run_check(self.profile, 'knaben', fake, fake.fetch)
        self.assertEqual(fake.asked, 0)
        self.assertEqual(page.stream_state(row(self.profile, 'knaben'), time.time()), 'blocked')

    def test_repair_clears_our_own_rest_checks_once_and_says_what_it_found(self):
        sp.health_of(self.profile).record('torlock', contract.OFFLINE)          # our own resting table, no wait from the site
        sp.set_off(self.profile, 'torlock', False)
        fake = Fake()
        until, record = sp.repair(self.profile, 'torlock', fake, fake.fetch, now=NOW)
        self.assertEqual((until, fake.asked, record['state'], record['off']), (0, 1, 'working', False))
        self.assertEqual(sp.health_of(self.profile).state('torlock'), 'recent')
        props = page.stream_detail_properties(row(self.profile, 'torlock'), NOW, dict(IDLE, repaired='torlock'), 'torlock')
        self.assertEqual((props['what.title'], props['what.text']), ('Repair', 'Checked again: it answers.'))

    def test_neither_check_nor_repair_sends_anything_while_the_gate_says_no(self):
        fake = Fake()
        with mock.patch.object(torrent_gate, 'may_search', lambda profile=None: False):
            sp.run_check(self.profile, 'torlock', fake, fake.fetch, now=NOW)
            sp.repair(self.profile, 'torlock', fake, fake.fetch, now=NOW)
        self.assertEqual(fake.asked, 0)

    def test_the_provider_page_of_a_site_and_of_a_search_service(self):
        self.check('torlock', Fake(refused(403)))
        self.check('torrentio', Fake(found=2))
        site = page.stream_detail_properties(row(self.profile, 'torlock'), NOW, IDLE, 'torlock')
        self.assertEqual((site['src.title'], site['src.unknown'], site['src.name'], site['src.status']), ('SOURCES \u00b7 1', '', 'Torlock \u00b7 the site itself', 'Blocked'))
        self.assertTrue(site['src.sub'].startswith('Refused this PC \u00b7 no results \u00b7 checked '))
        self.assertIn('refused this PC', site['what.text'])
        service = page.stream_detail_properties(row(self.profile, 'torrentio'), NOW, IDLE, 'torrentio')
        self.assertEqual((service['src.unknown'], service['src.name'], service['what.title']), ('1', 'Not known', 'Searches many sites'))
        facts = {service['fact.%d.label' % n]: service['fact.%d.value' % n] for n in range(1, 6)}
        self.assertEqual((facts['Tested with'], facts['Results'], facts['Reported sites']), ('A film: Heat', '2 for the test title', 'Not reported'))

    def test_forty_results_say_there_may_be_more(self):
        self.check('torlock', Fake(found=sites.MAX_ROWS))
        props = page.stream_detail_properties(row(self.profile, 'torlock'), NOW, IDLE, 'torlock')
        self.assertIn('40 for the test title, the most one check reads', props.values())


def module(name):
    spec = importlib.util.spec_from_file_location('board_' + name, ROOT / 'migration/windows/ui' / (name + '.py'))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def true(condition, properties):
    """A Kodi visibility condition of the kinds these pages use: terms joined by + and |, ! and [ ]."""
    text = (condition or 'true').replace('[', '(').replace(']', ')')
    term = r'String\.Is(Empty|Equal)\(Window\(\)\.Property\(([a-z0-9_.]+)\)(?:,([a-z]+))?\)'

    def one(found):
        value = properties.get(found[2], '')
        return str(not value if found[1] == 'Empty' else value == found[3])
    text = re.sub(term, one, text).replace('true', 'True').replace('!', ' not ').replace('+', ' and ').replace('|', ' or ')
    assert re.fullmatch(r'(?:True|False|not|and|or|[() ])+', text), condition
    return eval(text.strip())


class Walking:
    def control(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def go(self, ident, way, properties):
        """Where one arrow goes: at most one of the written moves may be true."""
        holder = 9309 if 9700 < ident < 9710 else ident
        moves = [int(re.search(r'\d+', e.text)[0]) for e in self.control(holder).findall('on' + way) if true(e.get('condition'), properties)]
        self.assertLessEqual(len(moves), 1, (ident, way, moves))
        return moves[0] if moves else ident

    def walk(self, start, way, properties):
        path = [start]
        while True:
            nxt = self.go(path[-1], way, properties)
            if nxt == path[-1] or len(path) > 8:
                return path
            path.append(nxt)


def screen_of(name):
    text = module(name).page()
    return ET.fromstring(text.split('?>', 1)[1].split('-->', 1)[1])


class Arrows(Walking, unittest.TestCase):
    """A section's page (and "needs a look")."""
    @classmethod
    def setUpClass(cls):
        cls.root = screen_of('providerspage')

    def properties(self, kind='debrid', running=False, offline=False):
        props = {'kind': kind, 'running': '1' if running else '', 'offline': '1' if offline else ''}
        for n in (2, 3, 4, 13, 14):
            props['prov.%d.name' % n] = 'x'
        props['prov.1.name'] = 'x'
        return props

    def test_up_from_the_first_row_is_the_button_and_back(self):
        self.assertEqual(self.walk(9611, 'up', self.properties()), [9611, 9690, 9001])
        self.assertEqual(self.walk(9611, 'up', self.properties(running=True)), [9611, 9691, 9001])
        self.assertEqual(self.walk(9611, 'up', self.properties(offline=True)), [9611, 9001])      # the greyed button is passed by
        for kind in ('live', 'attention'):
            self.assertEqual(self.walk(9611, 'up', self.properties(kind=kind)), [9611, 9001])    # nothing to check there

    def test_down_from_back_reaches_the_rows_on_every_page(self):
        for kind in ('debrid', 'hosted', 'sports', 'live', 'attention'):
            for offline in (False, True):
                down = self.walk(9001, 'down', self.properties(kind=kind, offline=offline))
                expected = [9001] + ([] if offline or kind in ('live', 'attention') else [9690]) + [9611]
                self.assertEqual(down[:len(expected)], expected, (kind, offline))

    def test_a_group_heading_slot_is_stepped_over(self):
        props = self.properties()
        props['prov.3.name'] = ''
        self.assertEqual(self.go(9612, 'down', props), 9614)
        self.assertEqual(self.go(9614, 'up', props), 9612)

    def test_every_button_shows_the_white_ring(self):
        text = ET.tostring(self.root, encoding='unicode')
        for ident in (9690, 9691, 9611, 9638):
            self.assertIn('Control.HasFocus(%d)' % ident, text)


class Overview(Walking, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = screen_of('providershomepage')

    def test_down_goes_back_button_bar_and_four_cards_and_up_returns(self):
        props = {'attn.lead': 'x'}
        self.assertEqual(self.walk(9001, 'down', props), [9001, 9690, 9701, 9611, 9612, 9613, 9614])
        self.assertEqual(self.walk(9614, 'up', props), [9614, 9613, 9612, 9611, 9701, 9690, 9001])
        self.assertEqual(self.walk(9611, 'up', {}), [9611, 9690, 9001])
        self.assertEqual(self.walk(9001, 'down', {'offline': '1'}), [9001, 9611, 9612, 9613, 9614])
        self.assertEqual(self.walk(9611, 'up', {'running': '1'}), [9611, 9691, 9001])

    def test_the_bar_has_four_names_and_more(self):
        for ident in (9701, 9704, 9705):
            self.assertIn('focus_', self.control(ident).findtext('texturefocus'))
        for ident in (9611, 9614):
            self.assertIn('Control.HasFocus(%d)' % ident, ET.tostring(self.root, encoding='unicode'))


class ProviderScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.screen = module('streamproviderpage')
        cls.text = cls.screen.page()
        cls.root = ET.fromstring(cls.text.split('?>', 1)[1].split('-->', 1)[1])

    def test_ids_fonts_and_every_property_the_logic_fills(self):
        ids = {c.get('id') for c in self.root.iter('control') if c.get('id')}
        self.assertLessEqual({'9001', '9611', '9612', '9614', '9620'}, ids)
        self.assertNotIn('<font>p_', self.text)
        read = set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', self.text))
        profile = folder(self)
        filled = page.stream_detail_properties(row(profile, 'torlock'), NOW, IDLE, 'torlock')
        self.assertEqual(read - set(filled) - {'about', 'about.1.label', 'about.1.value', 'about.2.label', 'about.2.value', 'about.3.label', 'about.3.value'}, set())

    def test_the_arrows_start_on_check_again_go_down_the_list_and_right_to_the_source(self):
        def moves(ident, way):
            control = next(c for c in self.root.iter('control') if c.get('id') == str(ident))
            return [e.text for e in control.findall('on' + way)]
        self.assertEqual(self.root.findtext('defaultcontrol'), '9612')
        self.assertEqual((moves(9612, 'down'), moves(9611, 'down'), moves(9614, 'up')), (['9611'], ['9614'], ['9611']))
        self.assertEqual((moves(9612, 'right'), moves(9620, 'left'), moves(9612, 'up')), (['9620'], ['9612'], ['9001']))
        for ident in (9612, 9611, 9614, 9620):
            self.assertIn('Control.HasFocus(%d)' % ident, self.text)


def everything(test):
    import own_sources
    profile = folder(test)
    extractors = [e() for e in own_sources.EXTRACTORS]
    return profile, extractors, board.gather(profile, extractors)


class Sections(unittest.TestCase):
    """Board settings-23: what each card and section says, from the real lists."""
    def setUp(self):
        self.profile, self.extractors, self.data = everything(self)

    def home(self, service='AllDebrid', p2p='off'):
        return board.home_properties(self.data, {'service': service, 'p2p': p2p}, NOW, dict(IDLE))

    def cards(self, props):
        return [(props['card.%d.name' % n], props['card.%d.chip' % n], props['card.%d.line' % n]) for n in range(1, 5)]

    def test_the_numbers_are_counted_from_the_lists(self):
        props = self.home()
        sports, debrid = len(self.extractors), len(self.data['debrid'])
        self.assertEqual(props['n.total'], '%d + 11' % (len(sp.rows(self.profile)) + 4 + sports))
        import backup_providers as bp
        self.assertEqual(debrid, len(sp.rows(self.profile)) + len(bp.KEYS) + len(bp.BRINGS))      # listed, never counted as known sources
        self.assertEqual(props['n.sources'], str(len(sp.rows(self.profile)) - len(sp.services()) + 2 + sports))
        self.assertEqual(props['card.4.count'], '%d free playlists \u00b7 on or off only' % len(self.data['live']))
        self.assertEqual(props['n.attention'], '0')

    def test_signed_in(self):
        for p2p in ('off', 'on'):
            debrid, hosted, sports, live = self.cards(self.home('TorBox', p2p))
            self.assertEqual(debrid, ('Debrid / P2P', 'In use \u00b7 TorBox', 'Find torrents. Used with TorBox.'))
            self.assertEqual(hosted[1], 'Standing by')
            self.assertIn('Used if TorBox finds nothing.', hosted[2])
            self.assertEqual((sports[1], live[1]), ('In use \u00b7 Sports', 'In use \u00b7 Live TV'))

    def test_nobody_signed_in_with_p2p_on_and_off(self):
        hosted, debrid, _sports, _live = self.cards(self.home('', 'off'))      # the free files are the first choice, so first
        self.assertEqual((hosted[0], hosted[1], debrid[1]), ('Free hosted files', 'In use \u00b7 first choice', 'Not in use'))
        self.assertEqual(debrid[2], 'Needs a debrid service or P2P. Nothing is wrong.')
        hosted, debrid, _sports, _live = self.cards(self.home('', 'on'))
        self.assertEqual((hosted[1], debrid[1]), ('In use \u00b7 tried first', 'In use \u00b7 P2P'))

    def test_a_state_that_cannot_be_told_claims_nothing(self):
        self.assertEqual({c[1] for c in self.cards(self.home(None, 'off'))[:2]}, {'Standing by'})

    def test_the_bar_names_only_sections_in_use_and_counts_the_rest(self):
        for key in ('torlock', 'rutor'):
            sp.run_check(self.profile, key, Fake(refused(403)), Fake(refused(403)).fetch, now=NOW)
        board.hp.save(board.folder_of(self.profile), {k: {'at': int(NOW), 'state': 'vpn' if k == '111477' else 'blocked'} for k in board.hp.KEYS})
        self.data = board.gather(self.profile, self.extractors)
        props = self.home()
        self.assertEqual(props['attn.lead'], '6 need a look first:')
        self.assertEqual(props['attn.more'], 'and 2 more')
        self.assertEqual(self.home('', 'off')['attn.lead'], '4 need a look first:')      # Debrid / P2P is not in use
        listed = board.section_properties('attention', self.data, {'service': 'AllDebrid', 'p2p': 'off'}, NOW, dict(IDLE))
        self.assertEqual(listed['prov.1.head'], 'DEBRID / P2P \u00b7 2')

    def test_check_all_skips_what_is_off_and_live_tv(self):
        items = board.checkable(self.data, {'service': 'AllDebrid', 'p2p': 'off'})
        self.assertNotIn(('debrid', 'kick4ss'), items)
        self.assertEqual({s for s, _ in items}, {'debrid', 'hosted', 'sports'})
        self.assertEqual({s for s, _ in board.checkable(self.data, {'service': '', 'p2p': 'off'})}, {'hosted', 'sports'})

    def test_section_rows_say_what_is_known(self):
        ctx = {'service': 'AllDebrid', 'p2p': 'off'}
        hosted = board.section_properties('hosted', self.data, ctx, NOW, dict(IDLE))
        self.assertEqual((hosted['prov.1.name'], hosted['prov.1.sub'], hosted['prov.3.src'], hosted['n.sources']), ('4KHDHub', 'Website \u00b7 not checked yet', 'List not known', '2'))
        live = board.section_properties('live', self.data, ctx, NOW, dict(IDLE))
        self.assertEqual((live['prov.1.switch'], live['prov.1.status'], live['n.total'] if 'n.total' in live else ''), ('on', '', ''))
        board.set_live(board.folder_of(self.profile), 'pluto', False)
        self.assertEqual([r['off'] for r in board.live_rows(board.folder_of(self.profile))][:2], [True, False])

    def test_one_switch_after_all_free_channels_were_off(self):
        import live_tv
        where = board.folder_of(self.profile)
        live_tv.save(where, {'providers_all_off': True})
        board.set_live(where, 'pluto', True)
        self.assertEqual([r['key'] for r in board.live_rows(where) if not r['off']], ['pluto'])

    def test_every_value_a_screen_reads_is_filled(self):
        def read(name):
            return set(re.findall(r'Window\(\)\.Property\(([a-z0-9_.]+)', module(name).page()))
        ctx = {'service': 'AllDebrid', 'p2p': 'off'}
        self.assertEqual(read('providershomepage') - set(self.home()), set())
        listed = board.section_properties('debrid', self.data, ctx, NOW, dict(IDLE))
        self.assertEqual(read('providerspage') - set(listed) - {'n.total', 'n.sources', 'n.working', 'n.attention', 'n.unchecked', 'n.off'}, set())
        screen = read('streamproviderpage')
        for section, key in (('hosted', 'sootio'), ('sports', self.data['sports'][0]['key'])):
            row = next(r for r in self.data[section] if r['key'] == key)
            filled = board.detail_properties(section, row, NOW, IDLE, key)
            self.assertEqual(screen - set(filled), set(), section)


class BackupAddOns(unittest.TestCase):
    """The four add-ons the chain falls back on, listed under Debrid / P2P (Sir, 2026-12-27)."""
    def setUp(self):
        self.profile = folder(self)

    def data(self):
        return board.gather(self.profile, [])

    def ctx(self):
        return {'service': 'TorBox', 'p2p': 'off'}

    def test_the_add_ons_and_then_the_sites_only_they_search_come_last_and_every_row_fits(self):
        import backup_providers as bp
        slots = board.slots_for('debrid', self.data(), self.ctx(), NOW)
        heads = [s[0] for s in slots if not isinstance(s[1], dict)]
        self.assertEqual(heads[-2:], ['BACKUP ADD-ONS \u00b7 %d' % len(bp.KEYS), 'SOURCES THEY BRING \u00b7 11'])
        self.assertEqual([r['key'] for _, r in slots[-11:]], [k for k, _, _ in bp.BRINGS])
        self.assertLessEqual(len(slots), board.SLOTS)
        import independent_sites
        ours = set(sp.NAMES) | {a.name for a in independent_sites.SIMPLE}
        self.assertFalse(ours & {k for k, _, _ in bp.BRINGS})      # only shown: our own search does not have them
        props = board.section_properties('debrid', self.data(), self.ctx(), NOW, dict(IDLE, order=()))
        n = len(slots) - 10
        self.assertEqual((props['prov.%d.name' % n], props['prov.%d.sub' % n], props['prov.%d.status' % n]), ('AnimeTosho', 'Backup, through Prism and Otaku', ''))
        own = len(sp.rows(self.profile))
        self.assertEqual((props['n.total'], props['n.sources'], props['n.unchecked']),
                         ('%d + 11' % own, str(own - len(sp.services())), str(own + len(bp.KEYS) - len(sp.DEFAULT_OFF))))
        self.assertNotIn('animetosho', [k for _, k in board.checkable(self.data(), self.ctx())])

    def test_a_listed_site_is_off_only_when_every_add_on_that_asks_it_is_off(self):
        import backup_providers as bp
        shown = lambda: {r['key']: r for r in bp.listed_rows(self.profile)}
        bp.set_off(self.profile, 'prism', True)
        self.assertEqual((shown()['dmm']['off'], shown()['animetosho']['off']), (True, False))
        bp.set_off(self.profile, 'otaku', True)
        self.assertTrue(shown()['animetosho']['off'])

    def test_their_page_says_when_they_are_used_and_the_switch_shows(self):
        import backup_providers as bp
        backup = next(r for r in self.data()['debrid'] if r['key'] == 'otaku')
        props = board.backup_properties(backup, NOW, dict(IDLE, repaired=''), 'otaku')
        self.assertEqual((props['covers'], props['switch.label'], props['src.name'], props['on']), ('Backup add-on \u00b7 Anime only', 'Use as a backup', 'Not known', '1'))
        self.assertIn('Not for the normal Stream button.', props['about.2.value'])
        self.assertIn('Nothing is played or saved.', props['what.text'])
        bp.set_off(self.profile, 'otaku', True)
        backup = next(r for r in self.data()['debrid'] if r['key'] == 'otaku')
        self.assertEqual(board.row_line('debrid', backup, self.ctx(), NOW), 'Not used as a backup')


if __name__ == '__main__':
    unittest.main()
