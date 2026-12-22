"""Version 1.1: where new downloads go when Google Drive and Premiumize are both signed in (download_route.py, premiumize_cloud.py, own_download routing, the switch on Premiumize's sheet)."""
import json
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

    def test_the_sheet_of_premiumize_has_the_switch_only_with_drive_signed_in(self):
        with_switch = ds.service_spec('premiumize', {'premiumize': True}, 'premiumize', '', 'premiumize')
        self.assertEqual([r['label'] for r in with_switch['rows']], ['Download to Premiumize cloud', 'Sign out'])
        self.assertTrue(with_switch['rows'][0]['switch'])
        self.assertEqual([r['label'] for r in ds.service_spec('premiumize', {'premiumize': True}, 'premiumize')['rows']], ['Sign out'])

    def test_flipping_the_switch_on_the_sheet_saves_it_and_sign_out_still_works(self):
        notes = []

        class Ops(object):
            def signed(self_):
                return {'alldebrid': False, 'torbox': False, 'realdebrid': False, 'premiumize': True}

            def details(self_):
                return {}

            def drive_signed(self_):
                return True

            def notify(self_, *a):
                notes.append(a)

            def sign_out(self_, key):
                notes.append(('out', key))

        def choose(spec, toggle=None):
            self.assertEqual(spec['rows'][0]['switch'], False)
            self.assertTrue(toggle(0))          # on: downloads go to Premiumize cloud
            self.assertEqual(dr.read(self.p), 'premiumize')
            return 1                            # then Sign out
        ds.Page(choose, Ops(), self.p).service('premiumize')
        self.assertIn(('out', 'premiumize'), notes)
        self.assertTrue(any('Premiumize cloud' in n[1] for n in notes if len(n) > 1 and n[0] == 'info'))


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
