"""Version 1.1: where new downloads go when Google Drive and Premiumize are both signed in (download_route.py, premiumize_cloud.py, own_download routing, the switch on Premiumize's sheet)."""
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import debrid_services as ds
import download_route as dr
import more_stream
import more_token
import own_download
import premiumize_cloud as pc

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

    def test_where_downloads_go_sheet_ticks_the_place_in_use_and_greys_the_one_not_signed_in(self):
        spec = dr.route_spec(self.p, True, True)
        self.assertEqual((spec['heading'], spec['check']), ('Where downloads go', True))
        self.assertEqual([(r['label'], r['current'], r['inert']) for r in spec['rows'][:-1]], [('Google Drive', True, False), ('Premiumize cloud', False, False)])
        self.assertEqual(spec['rows'][-1]['label'], 'Advanced: per type')
        only = dr.route_spec(self.p, False, True)
        self.assertEqual([(r['detail'], r['current'], r['inert']) for r in only['rows'][:-1]], [('Not signed in', False, True), ('New downloads go here', True, False)])
        none = dr.route_spec(self.p, False, False)
        self.assertIn('Sign in', none['sub'])
        self.assertTrue(all(r['inert'] for r in none['rows'][:-1]))

    def test_picking_a_place_saves_it_only_when_it_is_signed_in_and_different(self):
        self.assertEqual(dr.pick(1, self.p, True, True), 'premiumize')
        self.assertEqual(dr.read(self.p), 'premiumize')
        self.assertIsNone(dr.pick(1, self.p, True, True))          # already in use
        self.assertIsNone(dr.pick(0, self.p, False, True))         # Google Drive is not signed in
        self.assertIsNone(dr.pick(-1, self.p, True, True))         # Cancel
        self.assertEqual(dr.pick(0, self.p, True, True), 'drive')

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

    def test_the_sheet_lists_this_pc_first_with_its_folder_and_the_advanced_row_last(self):
        spec = dr.route_spec(self.p, True, False, pc=True)
        self.assertEqual([r['label'] for r in spec['rows']], ['This PC', 'Google Drive', 'Premiumize cloud', 'Advanced: per type'])
        self.assertFalse(spec['rows'][0]['inert'])
        self.assertTrue(spec['rows'][2]['inert'])
        self.assertEqual(dr.advanced_row(pc=True), 3)
        self.assertEqual(dr.advanced_row(), 2)
        self.assertEqual(dr.pick(0, self.p, True, False, pc=True), 'pc')
        self.assertEqual(dr.read(self.p), 'pc')

    def test_per_type_sends_films_and_shows_to_different_places_and_off_keeps_the_film_choice(self):
        dr.write('drive', self.p)
        self.assertEqual(dr.for_kind(self.p, 'movie', True, True), 'drive')
        dr.set_per_type(True, self.p, True, True)
        self.assertTrue(dr.per_type(self.p))
        self.assertEqual((dr.for_kind(self.p, 'movie', True, True), dr.for_kind(self.p, 'episode', True, True)), ('drive', 'drive'))
        self.assertEqual(dr.pick_kind('movie', 1, self.p, True, True), 'premiumize')       # places listed: Drive, Premiumize
        self.assertEqual((dr.for_kind(self.p, 'movie', True, True), dr.for_kind(self.p, 'episode', True, True)), ('premiumize', 'drive'))
        spec = dr.per_type_spec(self.p, True, True)
        self.assertEqual([(r['label'], r['detail']) for r in spec['rows'][:2]], [('Films', 'Goes to Premiumize cloud'), ('Shows', 'Goes to Google Drive')])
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
        self.assertEqual([r['label'] for r in spec['rows']], ['This PC', 'Premiumize cloud'])
        self.assertEqual(spec['heading'], 'Films go to')

    def test_the_old_one_word_file_still_reads(self):
        (Path(self.p) / 'download_route.json').write_text('premiumize', encoding='utf-8')
        self.assertEqual(dr.read(self.p), 'premiumize')
        self.assertFalse(dr.per_type(self.p))

    def test_the_download_sheet_line_names_the_place_or_is_empty(self):
        dr.write('premiumize', self.p)
        self.assertEqual(dr.save_line(self.p, 'movie', True, True), ('premiumize', 'Saves to Premiumize cloud'))
        self.assertEqual(dr.save_line(self.p, 'movie', False, False), ('', ''))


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


if __name__ == '__main__':
    unittest.main()
