"""Downloads to This PC (Version 1.1, Windows): the folder, the file names, the kept jobs, resuming, and the routing in own_download."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import download_route
import own_download
import pc_downloads as pc

DEVICE = 'This PC' if os.name == 'nt' else 'This iPhone'      # the words of the device this runs as: the PC on Windows, a phone elsewhere


class Response(object):
    def __init__(self, data, status=200):
        self.data, self.status, self.pos = data, status, 0
        self.headers = {'Content-Length': str(len(data))}

    def read(self, n):
        out = self.data[self.pos:self.pos + n]
        self.pos += len(out)
        return out


class Tmp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/profile/'
        self.base = os.path.join(tmp.name, 'Videos', 'Kodi Downloads')


class Names(unittest.TestCase):
    def test_the_folder_is_videos_kodi_downloads(self):
        self.assertEqual(pc.root(r'C:\Users\Sir\Videos'), os.path.join(r'C:\Users\Sir\Videos', 'Kodi Downloads'))
        self.assertEqual(pc.videos_folder({'USERPROFILE': r'C:\Users\Sir'}, known=lambda i: ''), os.path.join(r'C:\Users\Sir', 'Videos'))

    def test_a_movie_and_an_episode_each_have_their_place_and_windows_safe_names(self):
        base = os.path.join('V', 'Kodi Downloads')
        self.assertEqual(pc.target('movie', 'Dune: Part Two', '', '', '.mkv', base), os.path.join(base, 'Movies', 'Dune Part Two.mkv'))
        self.assertEqual(pc.target('episode', 'Breaking Bad', '1', '2', '.mp4', base), os.path.join(base, 'TV Shows', 'Breaking Bad', 'Breaking Bad S01E02.mp4'))
        self.assertEqual(pc.clean('A/B:C?'), 'A B C')
        self.assertEqual(pc.clean('...'), 'Download')

    def test_the_extension_comes_from_the_link(self):
        self.assertEqual(pc.ext_of('https://x.example/a/b%20c.MP4?token=1'), '.mp4')
        self.assertEqual(pc.ext_of('https://x.example/download/12345'), '.mkv')
        self.assertEqual(pc.split_link('https://x/a.mkv|User-Agent=Kodi&Referer=https://x'), ('https://x/a.mkv', {'User-Agent': 'Kodi', 'Referer': 'https://x'}))


class Jobs(Tmp):
    def test_a_job_is_kept_once_and_found_again(self):
        job = pc.add(self.p, {'name': 'x'}, {'title': 'Dune'}, 'movie', 'Dune')
        self.assertEqual((job['status'], pc.next_job(self.p)['id']), ('queued', job['id']))
        self.assertTrue(pc.add(self.p, {'name': 'x'}, {'title': 'Dune'}, 'movie', 'Dune').get('duplicate'))
        self.assertEqual(len(pc.load(self.p)['jobs']), 1)
        self.assertFalse(pc.add(self.p, {}, {}, 'episode', 'Dune', '1', '1').get('duplicate'))

    def test_one_spoiled_entry_never_hides_the_others(self):
        import json
        Path(pc._path(self.p)).parent.mkdir(parents=True, exist_ok=True)
        Path(pc._path(self.p)).write_text(json.dumps({'jobs': ['x', None, {'id': 'a', 'state': 'queued', 'path': ''}, 7]}), encoding='utf-8')
        self.assertEqual([job['id'] for job in pc.load(self.p)['jobs']], ['a'])

    def test_a_working_job_is_queued_again_at_start_up(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        pc.update(self.p, job['id'], status='working')
        self.assertIsNone(pc.next_job(self.p))
        self.assertTrue(pc.recover(self.p))
        self.assertEqual(pc.next_job(self.p)['id'], job['id'])


class Saving(Tmp):
    def test_the_file_is_saved_through_a_part_file_and_the_job_is_done(self):
        job = pc.add(self.p, {'n': 1}, {'r': 1}, 'movie', 'Dune: Part Two')
        notes = []
        data = b'x' * (3 * (1 << 20) + 5)
        status = pc.run_one(self.p, job, lambda item, request: 'https://cdn.example/v/file.mkv', open_url=lambda url, headers, start: Response(data),
                            notify=lambda head, text: notes.append((head, text)), base=self.base)
        path = os.path.join(self.base, 'Movies', 'Dune Part Two.mkv')
        self.assertEqual(status, 'done')
        self.assertEqual(os.path.getsize(path), len(data))
        self.assertFalse(os.path.exists(path + '.part'))
        self.assertEqual(notes, [('Saved to t' + DEVICE[1:], 'Dune: Part Two \u00b7 in Library')])
        self.assertEqual(pc.load(self.p)['jobs'][0]['status'], 'done')

    def test_a_half_file_is_resumed_from_where_it_stopped(self):
        path = os.path.join(self.base, 'Movies', 'Dune.mkv')
        os.makedirs(os.path.dirname(path))
        Path(path + '.part').write_bytes(b'a' * 10)
        Path(path + '.part.json').write_text('{"source": "", "size": 15, "etag": ""}')
        seen = []

        def open_url(url, headers, start):
            seen.append(start)
            answer = Response((b'a' * 10 + b'b' * 5)[start:], 206)
            answer.headers['Content-Range'] = 'bytes %d-14/15' % start
            return answer
        pc.save('https://x/f.mkv', path, open_url)
        self.assertEqual(seen, [5])      # the end of the half file once more, to compare
        self.assertEqual(Path(path).read_bytes(), b'a' * 10 + b'b' * 5)

    def test_a_server_that_sends_it_all_again_starts_the_file_over(self):
        path = os.path.join(self.base, 'Movies', 'Dune.mkv')
        os.makedirs(os.path.dirname(path))
        Path(path + '.part').write_bytes(b'a' * 10)
        Path(path + '.part.json').write_text('{"source": "", "size": 15, "etag": ""}')
        pc.save('https://x/f.mkv', path, lambda url, headers, start: Response(b'z' * 4, 200))
        self.assertEqual(Path(path).read_bytes(), b'z' * 4)

    def test_a_short_download_fails_and_says_so_in_plain_words(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        notes = []

        class Short(Response):
            def __init__(self):
                Response.__init__(self, b'abc')
                self.headers = {'Content-Length': '99'}
        run = lambda: pc.run_one(self.p, pc.get(self.p, job['id']), lambda i, r: 'https://x/f.mkv', open_url=lambda u, h, s: Short(), notify=lambda a, b: notes.append(a), base=self.base)
        self.assertEqual(([run() for n in range(pc.DROPS)], notes), (['queued'] * pc.DROPS, []))      # a cut connection is tried again by itself first, on Windows too
        self.assertEqual((run(), notes), ('failed', ["Couldn't save to t" + DEVICE[1:]]))
        self.assertTrue(os.path.exists(os.path.join(self.base, 'Movies', 'Dune.mkv.part')))      # kept for the next try

    def test_a_service_that_gives_no_link_fails_without_a_file(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        self.assertEqual(pc.run_one(self.p, job, lambda i, r: '', base=self.base), 'failed')

    def test_a_file_already_there_is_not_downloaded_again(self):
        path = os.path.join(self.base, 'Movies', 'Dune.mkv')
        os.makedirs(os.path.dirname(path))
        Path(path).write_bytes(b'x')
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        self.assertEqual(pc.run_one(self.p, job, lambda i, r: 'https://x/f.mkv', open_url=lambda *a: self.fail('asked the network'), base=self.base), 'done')

    def test_stopping_leaves_the_job_queued(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        status = pc.run_one(self.p, job, lambda i, r: 'https://x/f.mkv', open_url=lambda u, h, s: Response(b'x' * 10), base=self.base, cancel=lambda: True)
        self.assertEqual(status, 'queued')


class Routing(Tmp):
    ITEM = {'name': 'Dune', 'torrent_hash': 'a' * 40}

    def queue_for(self, route, calls):
        return own_download.make_queue(self.p, notice=lambda head, text: calls.append(head), route=route)

    def test_a_download_routed_to_this_pc_is_kept_for_the_service_not_sent_anywhere(self):
        calls = []
        fn = self.queue_for(lambda kind: 'pc', calls)
        job = fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '1080p')
        self.assertEqual((job['status'], job['destination']), ('queued', 'pc'))
        self.assertEqual(pc.next_job(self.p)['title'], 'Dune')
        self.assertEqual(calls, ['Saving to ' + DEVICE])

    def test_asking_again_is_never_silent(self):
        # Night of the Living Dead said "queued" and nothing happened: the same title was already done on this PC. The card now says so.
        calls = []
        fn = self.queue_for(lambda kind: 'pc', calls)
        job = fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '1080p')
        fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '1080p')
        self.assertEqual(calls, ['Saving to ' + DEVICE, 'Already in the list'])
        path = os.path.join(self.p, 'Dune.mkv')
        open(path, 'wb').write(b'x')
        pc.update(self.p, job['id'], status='done', path=path)
        fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '1080p')
        self.assertEqual(calls[-1], 'Already on t' + DEVICE[1:])

    def test_a_row_says_who_is_fetching_it_and_how_far(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        pc.update(self.p, job['id'], status='working', fetch=37, fetch_service='Real-Debrid')
        row = pc.active_rows(self.p)[0]
        self.assertEqual((row['line'], row['progress']), ('Real-Debrid is fetching it \u00b7 37%', 37))

    def test_a_finished_download_whose_file_is_gone_is_downloaded_again(self):
        job = pc.add(self.p, {}, {}, 'movie', 'Dune')
        pc.update(self.p, job['id'], status='done', path=os.path.join(self.p, 'missing.mkv'))
        again = pc.add(self.p, {}, {}, 'movie', 'Dune')
        self.assertFalse(again.get('duplicate'))
        self.assertEqual(again['status'], 'queued')

    def test_with_per_type_a_film_and_an_episode_can_go_different_ways(self):
        calls = []
        routes = {'movie': 'pc', 'episode': 'drive'}
        fn = self.queue_for(lambda kind: routes[kind], calls)
        sent = []
        import debrid_drive
        old = debrid_drive.queue
        debrid_drive.queue = lambda *a, **k: sent.append(a[2]) or {'status': 'queued'}
        try:
            fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '')
            fn(dict(self.ITEM, torrent_hash='b' * 40), {'media_type': 'episode', 'show_title': 'Show', 'title': 'Pilot', 'season': 1, 'episode': 1}, '')
        finally:
            debrid_drive.queue = old
        self.assertEqual(sent, ['episode'])
        self.assertEqual(pc.next_job(self.p)['kind'], 'movie')

    def test_a_route_that_takes_no_kind_still_works(self):
        calls = []
        fn = self.queue_for(lambda: 'pc', calls)
        self.assertEqual(fn(self.ITEM, {'media_type': 'movie', 'title': 'Dune'}, '')['destination'], 'pc')


class LibraryScan(Tmp):
    """Elementum's download folder is the same Videos\\Kodi Downloads as the This PC folder: a file the app saved there is complete and must be listed."""

    def test_a_saved_file_is_listed_even_inside_elementums_download_folder(self):
        sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
        import ios_downloaded as dl
        movies = os.path.join(self.base, 'Movies')
        os.makedirs(movies)
        Path(movies, 'Sintel.mp4').write_bytes(b'x' * 10)
        Path(movies, 'Half.mkv.part').write_bytes(b'x')
        old = (dl.folders, dl.default_completed_folder, dl.pc_roots, dl.finished_names)
        dl.folders = lambda: ['', '', self.base]                 # Elementum's active download folder
        dl.default_completed_folder = lambda kind: [movies]
        dl.pc_roots = lambda kind: [movies] if kind == 'movie' else []
        dl.finished_names = lambda *a, **k: set()
        try:
            got = [os.path.basename(p) for p in dl.completed_files('movie')]
            self.assertEqual(got, ['Sintel.mp4'])
            self.assertTrue(dl.find_downloaded('movie', 'Sintel', ''))
        finally:
            dl.folders, dl.default_completed_folder, dl.pc_roots, dl.finished_names = old


class StatusRows(Tmp):
    def test_jobs_show_in_library_status(self):
        os.makedirs(self.base)
        done = os.path.join(self.base, 'Sintel.mp4')
        Path(done).write_bytes(b'x' * 3 * 1024 ** 2)
        data = {'jobs': [{'id': '1', 'status': 'done', 'kind': 'movie', 'title': 'Sintel', 'path': done},
                         {'id': '2', 'status': 'working', 'kind': 'movie', 'title': 'Other', 'percent': 40},
                         {'id': '3', 'status': 'queued', 'kind': 'tv', 'title': 'Show', 'season': '1', 'episode': '2'},
                         {'id': '4', 'status': 'done', 'kind': 'movie', 'title': 'Gone', 'path': os.path.join(self.base, 'nope.mp4')}]}
        pc._save(self.p, data)
        down, ready = pc.status_rows(self.p)
        self.assertEqual([r['title'] for r in down], ['Other', 'Show \u00b7 S01 E02'])
        self.assertEqual([r['title'] for r in ready], ['Sintel'])
        view = {'rows': {'downloading': [], 'ready': [{'id': 'x'}], 'kept': [], 'waiting': [], 'preparing': []}, 'todo': 0, 'kept': 0}
        out = pc.add_to_view(view, down, ready)
        self.assertEqual((out['ready'], out['downloading'], out['total'], out['pct']), (2, 2, 2, 100))
        self.assertEqual(out['rows']['downloading'][0]['pct'], 40)


    def test_active_rows_carry_percent_size_and_speed(self):
        pc._save(self.p, {'jobs': [{'id': '9', 'status': 'working', 'kind': 'movie', 'title': 'Sintel', 'percent': 40, 'sent': 50 * 1024 ** 2, 'total': 125 * 1024 ** 2, 'rate': 4 * 1024 ** 2},
                                  {'id': '8', 'status': 'queued', 'kind': 'movie', 'title': 'Next'}]})
        rows = pc.active_rows(self.p)
        self.assertEqual((rows[0]['progress'], rows[0]['line']), (40, '40%  \u00b7  50 MB of 125 MB'))
        self.assertTrue(rows[0]['speed'].startswith('4.0 MB/s'))
        self.assertEqual(rows[1]['line'], 'Waiting to save to ' + DEVICE)


if __name__ == '__main__':
    unittest.main()
