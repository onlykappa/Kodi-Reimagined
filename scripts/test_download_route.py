"""Version 1.1: where new downloads go when Google Drive and Premiumize are both signed in (download_route.py, premiumize_cloud.py, own_download routing, the switch on Premiumize's sheet)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.dont_write_bytecode = True
import debrid_services as ds
import download_route as dr
import download_route_ui as ui
import drive_quota
import drive_storage
import more_stream
import more_token
import own_download
import premiumize_cloud as pc

DEVICE = 'This PC' if os.name == 'nt' else 'This iPhone'      # the words of the device this runs as: the PC on Windows, a phone elsewhere

HASH = 'b' * 40


class Fake(object):
    def __init__(self, fail=None):
        self.calls, self.fail, self.folders = [], fail, {}

    def __call__(self, method, url, data=None, headers=None):
        self.calls.append((method, url, data))
        if self.fail:
            raise self.fail
        if '/api/folder/list' in url:
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            parent = (q.get('id') or [''])[0]
            return json.dumps({'status': 'success', 'content': [{'type': 'folder', 'id': i, 'name': n} for (par, n), i in self.folders.items() if par == parent]}).encode()
        if '/api/folder/create' in url:
            new = 'F%d' % (len(self.folders) + 1)
            self.folders[((dict(data).get('parent_id') or ''), dict(data)['name'])] = new
            return json.dumps({'status': 'success', 'id': new}).encode()
        if '/api/transfer/create' in url:
            return json.dumps({'status': 'success', 'id': 'T1'}).encode()
        raise AssertionError(url)


class Route(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, self.p)

    def test_one_signed_in_is_where_downloads_go_and_nothing_is_offered(self):
        self.assertEqual(dr.current(self.p, True, False), 'drive')
        self.assertEqual(dr.current(self.p, False, True), 'premiumize')
        self.assertEqual(dr.current(self.p, False, False), '')
        self.assertFalse(dr.choosable(True, False))

    def test_both_signed_in_default_is_drive_and_the_switch_moves_it_and_back(self):
        self.assertEqual(dr.current(self.p, True, True), 'drive')
        self.assertEqual(dr.switch('premiumize', True, self.p, True, True), 'premiumize')
        self.assertEqual(dr.current(self.p, True, True), 'premiumize')
        self.assertEqual(dr.switch('premiumize', False, self.p, True, True), 'drive')      # one is always on

    def test_a_saved_place_that_is_signed_out_falls_back_to_the_other(self):
        dr.write('premiumize', self.p)
        self.assertEqual(dr.current(self.p, True, False), 'drive')

    def test_the_sheet_of_premiumize_is_only_sign_out_now_the_switch_moved_to_where_downloads_go(self):
        self.assertEqual([r['label'] for r in ds.service_spec('premiumize', {'premiumize': True}, 'premiumize')['rows']], ['Sign out'])

    def test_picking_a_place_saves_it_only_when_it_is_signed_in_and_different(self):
        self.assertEqual(dr.pick_place('premiumize', self.p, True, True), 'premiumize')
        self.assertEqual(dr.read(self.p), 'premiumize')
        self.assertIsNone(dr.pick_place('premiumize', self.p, True, True))          # already in use
        self.assertIsNone(dr.pick_place('drive', self.p, False, True))              # Google Drive is not signed in
        self.assertIsNone(dr.pick_place('pc', self.p, True, True))                  # the phone has no This PC
        self.assertIsNone(dr.pick_place('nowhere', self.p, True, True))
        self.assertEqual(dr.pick_place('drive', self.p, True, True), 'drive')

    def test_signing_out_of_premiumize_goes_through_the_flow_the_cloud_page_uses(self):
        notes = []

        class Ops(object):
            def signed(self_):
                return {'alldebrid': False, 'torbox': False, 'realdebrid': False, 'premiumize': True}

            def details(self_):
                return {}

            def notify(self_, *a):
                notes.append(a)

            def sign_out(self_, key):
                notes.append(('out', key))
        self.assertTrue(ds.Page(lambda spec, toggle=None: 0, Ops(), self.p).sign_out_flow('premiumize'))
        self.assertIn(('out', 'premiumize'), notes)


class PcAndPerType(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'

    def test_this_pc_is_a_place_only_when_asked_for_and_needs_no_sign_in(self):
        self.assertEqual(dr.places(False, False), [])
        self.assertEqual(dr.places(False, False, pc=True), ['pc'])
        self.assertEqual(dr.current(self.p, False, False, pc=True), 'pc')            # nothing signed in: This PC
        self.assertEqual(dr.current(self.p, True, False, pc=True), 'drive')          # nothing saved: Google Drive, as V1
        dr.write('pc', self.p)
        self.assertEqual(dr.current(self.p, True, True, pc=True), 'pc')
        self.assertEqual(dr.current(self.p, True, True), 'drive')                    # the phone has no This PC: the saved word is not available there

    def test_this_pc_is_picked_without_a_sign_in_and_only_on_windows(self):
        self.assertEqual(dr.rows_for(pc=True), ('pc', 'drive', 'premiumize'))
        self.assertEqual(dr.rows_for(), ('drive', 'premiumize'))
        self.assertEqual(dr.pick_place('pc', self.p, True, False, pc=True), 'pc')
        self.assertEqual(dr.read(self.p), 'pc')

    def test_per_type_sends_films_and_shows_to_different_places_and_off_keeps_the_film_choice(self):
        dr.write('drive', self.p)
        self.assertEqual(dr.for_kind(self.p, 'movie', True, True), 'drive')
        dr.set_per_type(True, self.p, True, True)
        self.assertTrue(dr.per_type(self.p))
        self.assertEqual((dr.for_kind(self.p, 'movie', True, True), dr.for_kind(self.p, 'episode', True, True)), ('drive', 'drive'))
        self.assertEqual(dr.pick_kind('movie', 1, self.p, True, True), 'premiumize')       # places listed: Drive, Premiumize
        self.assertEqual((dr.for_kind(self.p, 'movie', True, True), dr.for_kind(self.p, 'episode', True, True)), ('premiumize', 'drive'))
        dr.set_per_type(False, self.p, True, True)
        self.assertFalse(dr.per_type(self.p))
        self.assertEqual((dr.for_kind(self.p, 'movie', True, True), dr.for_kind(self.p, 'episode', True, True)), ('premiumize', 'premiumize'))

    def test_a_kind_whose_place_was_signed_out_falls_back_to_the_single_choice(self):
        dr.write('drive', self.p)
        dr.set_per_type(True, self.p, True, True)
        dr.set_kind('episode', 'premiumize', self.p)
        self.assertEqual(dr.for_kind(self.p, 'episode', True, False), 'drive')

    def test_the_kind_picker_lists_only_usable_places(self):
        spec = dr.kind_spec('movie', self.p, False, True, pc=True)
        self.assertEqual([r['label'] for r in spec['rows']], [DEVICE, 'Premiumize cloud'])
        self.assertEqual(spec['heading'], 'Films go to')

    def test_the_old_one_word_file_still_reads(self):
        (Path(self.p) / 'download_route.json').write_text('premiumize', encoding='utf-8')
        self.assertEqual(dr.read(self.p), 'premiumize')
        self.assertFalse(dr.per_type(self.p))

    def test_the_download_sheet_line_names_the_place_or_is_empty(self):
        dr.write('premiumize', self.p)
        self.assertEqual(dr.save_line(self.p, 'movie', True, True), ('premiumize', 'Saves to Premiumize cloud'))
        self.assertEqual(dr.save_line(self.p, 'movie', False, False), ('', ''))


SAM = os.path.join('C:' + os.sep, 'Users', 'Sam', 'Videos', 'Kodi Downloads')
GB = 10 ** 9


class Ops(object):
    """The device, faked: who is signed in, the disk, Drive's figure, the folder picker, the sign-in pages and the notices."""
    def __init__(self, profile, drive=True, pm=True, pc=True, free=412 * GB, drive_free=None, info=None, picked=''):
        self.profile, self.drive, self.pm, self.pc = profile, drive, pm, pc
        self.free, self.drive_left, self.info, self.picked = free, drive_free, info, picked
        self.notes, self.signins, self.asked, self.sheets = [], [], [], []
        self.pick_index = -1

    def signed(self):
        return self.drive, self.pm

    def disk_free(self, folder):
        self.asked.append(folder)
        return self.free

    def drive_free(self):
        return self.drive_left

    def pm_info(self):
        return self.info or {}

    def browse(self, folder):
        self.asked.append(folder)
        return self.picked

    def sign_in(self, word):
        self.signins.append(word)

    def notify(self, kind, title, text):
        self.notes.append(title)

    def choose(self, spec):
        self.sheets.append(spec)
        return self.pick_index


class RoutePage(unittest.TestCase):
    """The Where downloads go page (download_route_ui.py): its words, its taps and its rules."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        dr.set_pc_folder(SAM, self.p)

    def page(self, **kw):
        ops = Ops(self.p, **kw)
        return ui.Page(ops), ops

    def test_the_folder_is_shortened_to_its_last_two_names_never_the_full_user_path(self):
        self.assertEqual(dr.short_path(SAM), 'Videos \u203a Kodi Downloads')
        self.assertEqual(dr.short_path('D:\\Media\\Films\\'), 'Media \u203a Films')
        self.assertEqual(dr.short_path('D:\\'), 'D:')
        self.assertEqual(dr.short_path(''), '')
        self.assertNotIn('Sam', ui.pc_sub(self.p, 412 * GB))

    def test_free_space_reads_the_disk_of_the_folder_even_before_the_folder_is_made(self):
        seen = []
        here = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, here, True)
        usage = lambda path: seen.append(path) or type('U', (), {'free': 7 * GB})()
        self.assertEqual(dr.disk_free(os.path.join(here, 'Not', 'Made', 'Yet'), usage), 7 * GB)
        self.assertEqual(seen, [here])
        self.assertIsNone(dr.disk_free(here, lambda path: 1 / 0))
        self.assertIsNone(dr.disk_free('', usage))

    def test_free_space_text_is_empty_when_it_is_not_known(self):
        self.assertEqual(ui.free_text(412 * GB), '412 GB free')
        self.assertEqual(ui.free_text(1.2 * 10 ** 12), '1.2 TB free')
        self.assertEqual((ui.free_text(None), ui.free_text(-1), ui.free_text('x')), ('', '', ''))

    def test_windows_shows_this_pc_with_its_short_folder_and_free_space_and_change_folder(self):
        page, ops = self.page(drive_free=int(1.2 * 10 ** 12), info={'used': 2.1 * GB, 'limit': 0.004})
        props = page.props()
        self.assertEqual((props['rt.1.name'], props['rt.1.sub']), (DEVICE, 'Videos \u203a Kodi Downloads \u00b7 412 GB free'))
        self.assertEqual((props['rt.1.change'], props['rt.1.right'], props['rt.1.dim']), ('true', '', ''))
        self.assertEqual(props['rt.2.sub'], 'Your Drive \u203a Kodi Downloads \u00b7 1.2 TB free')
        self.assertEqual(props['rt.3.sub'], 'My Files \u203a Kodi Downloads \u00b7 2.1 GB used, <1% of fair use')
        self.assertEqual((props['rt.2.right'], props['rt.2.tone'], props['rt.3.right']), ('Signed in', 'ok', 'Signed in'))
        self.assertEqual(props['foot'], 'Streams are not affected. Downloads already saved stay where they are.')
        self.assertEqual(ops.asked, [SAM])

    def test_the_phone_has_no_this_pc_row_and_shorter_lines(self):
        page, ops = self.page(pc=False, drive_free=int(1.2 * 10 ** 12), info={'used': 2.1 * GB, 'limit': 0.004})
        props = page.props()
        self.assertEqual(props['rt.1.name'], '')
        self.assertEqual(props['rt.2.sub'], 'Kodi Downloads \u00b7 1.2 TB free')
        self.assertEqual(props['rt.3.sub'], 'My Files \u00b7 2.1 GB used')
        self.assertEqual(ops.asked, [])         # no disk is read on the phone

    def test_no_free_space_text_when_drive_has_no_figure_and_never_an_error(self):
        page, ops = self.page(drive_free=None, free=None)
        props = page.props()
        self.assertEqual(props['rt.2.sub'], 'Your Drive \u203a Kodi Downloads')
        self.assertEqual(props['rt.1.sub'], 'Videos \u203a Kodi Downloads')
        self.assertEqual(props['rt.3.sub'], 'My Files \u203a Kodi Downloads')      # nothing kept about the account yet

    def test_the_radio_follows_the_place_and_a_tap_switches_at_once_with_a_notice(self):
        page, ops = self.page()
        self.assertEqual([page.props()['rt.%d.radio' % n] for n in (1, 2, 3)], ['off', 'on', 'off'])
        self.assertEqual(page.tap_place('premiumize'), 'premiumize')
        self.assertEqual([page.props()['rt.%d.radio' % n] for n in (1, 2, 3)], ['off', 'off', 'on'])
        self.assertEqual(ops.notes, ['Downloads go to Premiumize cloud'])
        self.assertIsNone(page.tap_place('premiumize'))             # already the place: no second notice
        self.assertEqual(page.tap_place('pc'), 'pc')
        self.assertEqual(dr.read(self.p), 'pc')
        self.assertEqual(len(ops.notes), 2)

    def test_a_place_that_is_not_signed_in_is_greyed_cannot_be_chosen_and_offers_sign_in(self):
        page, ops = self.page(pm=False)
        props = page.props()
        self.assertEqual((props['rt.3.dim'], props['rt.3.radio'], props['rt.3.right'], props['rt.3.tone'], props['rt.3.sub']), ('true', '', 'Sign in', 'link', 'Not signed in'))
        self.assertIsNone(page.tap_place('premiumize'))
        self.assertEqual((ops.signins, dr.read(self.p), ops.notes), (['premiumize'], '', []))
        page2, ops2 = self.page(drive=False)
        self.assertIsNone(page2.tap_place('drive'))
        self.assertEqual(ops2.signins, ['drive'])

    def test_with_nothing_signed_in_only_this_pc_can_be_chosen_and_the_foot_says_so(self):
        page, ops = self.page(drive=False, pm=False)
        props = page.props()
        self.assertEqual([props['rt.%d.radio' % n] for n in (1, 2, 3)], ['on', '', ''])
        phone, _ = self.page(drive=False, pm=False, pc=False)
        self.assertIn('Sign in to Google Drive or Premiumize cloud first', phone.props()['foot'])

    def test_change_folder_keeps_the_picked_folder_where_the_downloader_reads_it(self):
        import pc_downloads
        page, ops = self.page(picked='D:\\Media\\Films\\')
        self.assertEqual(page.change_folder(), 'D:\\Media\\Films')
        self.assertEqual(dr.pc_folder(self.p), 'D:\\Media\\Films')
        self.assertEqual(page.props()['rt.1.sub'], 'Media \u203a Films \u00b7 412 GB free')
        self.assertEqual(ops.notes, ['This PC saves to Media \u203a Films'])
        orig = dr._path
        dr._path = lambda profile=None: os.path.join(self.p, dr.NAME)
        self.addCleanup(setattr, dr, '_path', orig)
        self.assertEqual(pc_downloads.root(), 'D:\\Media\\Films')                      # one source of truth: the downloader saves there
        self.assertEqual(pc_downloads.target('movie', 'Heat', ext='.mkv'), os.path.join('D:\\Media\\Films', 'Movies', 'Heat.mkv'))
        self.assertEqual(pc_downloads.root(r'C:\Users\Sir\Videos'), os.path.join(r'C:\Users\Sir\Videos', 'Kodi Downloads'))

    def test_a_cancelled_folder_picker_changes_nothing_and_the_phone_has_no_change_folder(self):
        page, ops = self.page(picked='')
        self.assertEqual(page.change_folder(), '')
        self.assertEqual(dr.pc_folder(self.p), SAM)
        phone, ops2 = self.page(pc=False, picked='D:\\X')
        self.assertEqual(phone.change_folder(), '')
        self.assertEqual(ops2.asked, [])

    @unittest.skipUnless(os.name == 'nt', 'the PC\'s own folder')
    def test_the_default_folder_is_videos_kodi_downloads_until_one_is_chosen(self):
        fresh = tempfile.mkdtemp() + '/'
        self.addCleanup(__import__('shutil').rmtree, fresh, True)
        self.assertEqual(dr.saved_pc_folder(fresh), '')
        self.assertEqual(dr.short_path(dr.pc_folder(fresh)), 'Videos \u203a Kodi Downloads')
        self.assertFalse(dr.set_pc_folder('  ', fresh))

    def test_per_type_is_a_switch_and_adds_films_and_tv_shows_with_their_places(self):
        page, ops = self.page()
        self.assertEqual((page.props()['pt.on'], page.props()['pt.dim']), ('off', ''))
        self.assertTrue(page.tap_switch())
        props = page.props()
        self.assertEqual((props['pt.on'], props['pt.dim'], props['pt.films'], props['pt.shows']), ('on', 'true', 'Google Drive', 'Google Drive'))
        self.assertFalse(page.tap_switch())
        self.assertEqual(page.props()['pt.on'], 'off')

    def test_films_opens_a_short_list_of_the_places_that_can_be_used(self):
        page, ops = self.page(pm=False)
        page.tap_switch()
        ops.pick_index = 1                                           # the list is This PC, Google Drive
        self.assertEqual(page.tap_kind('movie'), 'drive')
        self.assertEqual([r['label'] for r in ops.sheets[0]['rows']], [DEVICE, 'Google Drive'])
        self.assertEqual(ops.sheets[0]['heading'], 'Films go to')
        ops.pick_index = 0
        self.assertEqual(page.tap_kind('episode'), 'pc')
        self.assertEqual(ops.sheets[1]['heading'], 'TV shows go to')
        props = page.props()
        self.assertEqual((props['pt.films'], props['pt.shows']), ('Google Drive', DEVICE))
        ops.pick_index = -1                                          # Cancel
        self.assertIsNone(page.tap_kind('movie'))
        self.assertIsNone(page.tap_kind('other'))

    def test_the_old_sheet_code_is_gone(self):
        for name in ('route_spec', 'pick', 'advanced_row', 'per_type_spec'):
            self.assertFalse(hasattr(dr, name), name)


class DriveFree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'

    def test_free_space_is_the_limit_less_the_usage_from_the_kept_figures(self):
        self.assertIsNone(drive_quota.free_bytes(self.p))                    # nothing kept yet: no text, no error
        drive_storage.save(self.p, 'acc', {'usage': 3 * GB, 'limit': 15 * GB})
        self.assertEqual(drive_quota.free_bytes(self.p), 12 * GB)
        drive_storage.save(self.p, 'acc', {'usage': 3 * GB, 'limit': 0})     # no fixed limit
        self.assertIsNone(drive_quota.free_bytes(self.p))
        drive_storage.save(self.p, 'acc', {'usage': 20 * GB, 'limit': 15 * GB})
        self.assertEqual(drive_quota.free_bytes(self.p), 0)

    def test_it_asks_google_only_when_the_figures_are_old_and_a_failure_keeps_quiet(self):
        class Drive(object):
            def __init__(self, status=200):
                self.calls, self.status = 0, status

            def call(self, method, url):
                self.calls += 1
                return self.status, {}, json.dumps({'storageQuota': {'usage': str(GB), 'limit': str(10 * GB)}})
        drive = Drive()
        self.assertTrue(drive_quota.refresh(self.p, lambda: (drive, 'acc', 'Sam'), now=1000))
        self.assertEqual((drive.calls, drive_quota.free_bytes(self.p)), (1, 9 * GB))
        self.assertFalse(drive_quota.refresh(self.p, lambda: (drive, 'acc', 'Sam'), now=1100))     # still fresh
        self.assertEqual(drive.calls, 1)
        bad = Drive(500)
        drive_quota.refresh(self.p, lambda: (bad, 'acc', 'Sam'), now=10 ** 6)       # Google answers 500: no figure, no error
        self.assertEqual(drive_quota.free_bytes(self.p), 9 * GB)             # the old figure stays
        broken = lambda: 1 / 0
        self.assertFalse(drive_quota.refresh(self.p, broken, now=10 ** 7))

    def test_the_background_refresh_calls_done_only_when_a_figure_was_kept(self):
        class Drive(object):
            def call(self, method, url):
                return 200, {}, json.dumps({'storageQuota': {'usage': '1', 'limit': str(GB)}})
        done = []
        thread = drive_quota.refresh_in_background(self.p, done=lambda: done.append(1), client=lambda: (Drive(), 'acc', ''))
        thread.join(5)
        self.assertEqual(done, [1])
        self.assertIsNone(drive_quota.refresh_in_background(self.p, client=lambda: (Drive(), 'acc', '')))    # fresh now: nothing is asked


class Layouts(unittest.TestCase):
    """The phone and Windows layouts carry the window contract of download_route_page.py."""
    @classmethod
    def setUpClass(cls):
        import importlib.util
        import portrait
        import settings_page
        cls.phone = settings_page.download_route_page(portrait)
        spec = importlib.util.spec_from_file_location('win_downloadroutepage', ROOT / 'migration/windows/ui/downloadroutepage.py')
        cls.win_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.win_module)
        cls.win = cls.win_module.page()
        cls.keys = set(ui.blank())

    def ids(self, xml):
        return set(int(i) for i in re.findall(r'<control type="button" id="(\d+)"', xml))

    def test_both_layouts_are_xml_with_the_buttons_the_window_handles(self):
        import xml.etree.ElementTree as ET
        ET.fromstring(self.phone.split('\n', 1)[1])
        ET.fromstring(self.win.split('\n', 1)[1])
        self.assertEqual(self.ids(self.phone), {9001, 9611, 9612, 9613, 9620, 9621, 9622})      # 9611: This iPhone (1.5)
        self.assertEqual(self.ids(self.win), {9001, 9611, 9612, 9613, 9620, 9621, 9622, 9651})
        self.assertEqual(self.win_module.NAME, 'IOSDownloadRoute.xml')

    def test_every_property_a_layout_reads_is_one_the_page_sets(self):
        for xml in (self.phone, self.win):
            read = set(re.findall(r'Window\(\)\.Property\(([\w.]+)\)', xml))
            self.assertTrue(read)
            self.assertEqual(read - self.keys, set())

    def test_the_layouts_say_the_approved_words_and_the_phone_has_no_change_folder(self):
        self.assertIn('NEW DOWNLOADS GO TO', self.phone)
        self.assertIn('NEW DOWNLOADS GO TO', self.win)
        for xml in (self.phone, self.win):
            self.assertIn('Advanced: per type', xml)
            self.assertIn('TV shows', xml)
            self.assertIn('Where downloads go', xml)
        self.assertIn('Change folder', self.win)
        self.assertNotIn('Change folder', self.phone)
        self.assertIn('rt.1.', self.phone)
        self.assertNotIn('9651', self.phone)

    def test_the_phone_layout_is_registered_with_the_portrait_files_and_the_windows_one_is_applied(self):
        import portrait
        import settings_page
        self.assertIn(portrait.FOLDER + '/IOSDownloadRoute.xml', settings_page.files(portrait, lambda name: ''))
        self.assertIn('downloadroutepage.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))

    def test_the_window_is_the_one_every_entry_point_opens(self):
        text = (shared_files.BOOT / 'download_route_page.py').read_text(encoding='utf-8')
        self.assertIn("'IOSDownloadRoute.xml'", text)
        self.assertNotIn('choice_sheet.choose(dr.route_spec', text)
        self.assertIn('download_route_page', (shared_files.BOOT / 'default.py').read_text(encoding='utf-8'))


class Cloud(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, self.p)

    def test_a_movie_goes_to_kodi_downloads_movies_and_a_show_to_its_own_folder(self):
        fake = Fake()
        job = pc.send(self.p, HASH, 'movie', 'The Killer', fake)
        self.assertEqual((job['status'], job['transfer'], job['destination']), ('sent', 'T1', 'premiumize'))
        made = [d for m, u, d in fake.calls if '/folder/create' in u]
        self.assertEqual([dict(x)['name'] for x in made], ['Kodi Downloads', 'Movies'])
        create = [d for m, u, d in fake.calls if '/transfer/create' in u][0]
        self.assertEqual(create['folder_id'], 'F2')
        self.assertTrue(create['src'].startswith('magnet:?xt=urn:btih:' + HASH))
        fake2 = Fake()
        pc.send(self.p, HASH, 'episode', 'Breaking Bad', fake2)
        self.assertEqual([dict(d)['name'] for m, u, d in fake2.calls if '/folder/create' in u], ['Kodi Downloads', 'TV Shows', 'Breaking Bad'])

    def test_existing_folders_are_reused(self):
        fake = Fake()
        pc.send(self.p, HASH, 'movie', 'A', fake)
        fake.calls.clear()
        pc.send(self.p, HASH, 'movie', 'B', fake)
        self.assertEqual([u for m, u, d in fake.calls if '/folder/create' in u], [])

    def test_the_key_is_sent_as_apikey_and_never_in_the_job(self):
        fake = Fake()
        job = pc.send(self.p, HASH, 'movie', 'X', fake)
        self.assertNotIn('K', json.dumps(job).replace('Kodi', ''))
        self.assertTrue(all(('apikey=K' in u) or (d and dict(d).get('apikey') == 'K') for m, u, d in fake.calls))


class Queue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, self.p)
        self.notes = []
        self.item = {'torrent_hash': HASH, 'name': 'The.Killer.2023', 'cache': True}
        self.request = {'media_type': 'movie', 'title': 'The Killer'}
        self.sent = []
        orig = pc.send
        pc.send = lambda profile, digest, kind, title='', request=None: self.sent.append((digest, kind, title)) or {'status': 'sent', 'transfer': 'T', 'destination': 'premiumize'}
        self.addCleanup(setattr, pc, 'send', orig)

    def test_routed_to_premiumize_the_drive_queue_is_not_used_and_the_person_is_told(self):
        queued = []
        fn = own_download.make_queue(self.p, notice=lambda a, b: self.notes.append((a, b)), queue=lambda *a, **k: queued.append(a), route=lambda: 'premiumize')
        job = fn(self.item, self.request, '')
        self.assertEqual((queued, job['status']), ([], 'sent'))
        self.assertEqual(self.sent, [(HASH, 'movie', 'The Killer')])
        self.assertEqual(self.notes[0][0], 'Sent to Premiumize cloud')

    def test_a_real_profile_folder_is_read_from_the_addons_data_folder(self):
        """Kodi hands over its profile folder; the choice, the sign-in and the jobs live under addon_data/service.kodi.ios.bootstrap (1.1 beta: the choice was never read)."""
        profile = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, profile, True)
        inner = os.path.join(profile, 'addon_data', 'service.kodi.ios.bootstrap')
        os.makedirs(inner)
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, inner)
        with open(os.path.join(inner, 'download_route.json'), 'w') as handle:
            handle.write(json.dumps({'all': 'premiumize', 'per_type': False}))
        orig = (dr.drive_signed, dr.pc_available)
        dr.drive_signed, dr.pc_available = (lambda: True), (lambda: False)
        self.addCleanup(lambda: setattr(dr, 'drive_signed', orig[0]) or setattr(dr, 'pc_available', orig[1]))
        queued = []
        fn = own_download.make_queue(profile, queue=None)
        orig_queue = __import__('debrid_drive').queue
        __import__('debrid_drive').queue = lambda *a, **k: queued.append(a) or {'id': 1}
        self.addCleanup(setattr, __import__('debrid_drive'), 'queue', orig_queue)
        job = fn(self.item, self.request, '')
        self.assertEqual((queued, job['status']), ([], 'sent'))

    def test_routed_to_drive_it_is_the_old_queue(self):
        queued = []
        fn = own_download.make_queue(self.p, queue=lambda *a, **k: queued.append(a) or {'id': 1}, route=lambda: 'drive')
        fn(self.item, self.request, '')
        self.assertEqual((len(queued), self.sent), (1, []))

    def test_a_failed_send_is_said_in_words_and_never_falls_back_quietly(self):
        def boom(*a, **k):
            raise more_stream.Busy('x')
        pc.send = boom
        fn = own_download.make_queue(self.p, notice=lambda a, b: self.notes.append((a, b)), queue=lambda *a, **k: self.fail('drive used'), route=lambda: 'premiumize')
        job = fn(self.item, self.request, '')
        self.assertEqual(job['status'], 'failed')
        self.assertEqual(self.notes[0][0], "Can't reach Premiumize")

class DriveAccountRow(unittest.TestCase):
    """The Google Drive account page has a Where downloads go row (id 9614) that opens the full page, like the Premiumize page; phone and Windows."""

    def test_both_layouts_have_the_row_and_the_page_opens_the_full_page(self):
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import cloudpages
        self.assertIn('id="9614"', cloudpages.drive_account_xml())
        text = (shared_files.BOOT / 'drive_accounts_page.py').read_text(encoding='utf-8')
        self.assertIn('control == 9614', text)
        self.assertIn('download_route_page', text)
        self.assertIn("nav_row(9614", (shared_files.LIB / 'settings_page.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
