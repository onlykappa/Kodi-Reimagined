"""Transfers page, Version 1.1 (owner-approved board docs/design/transfers-page-mockups.html): the live graph's samples, peak, Pause only where it can pause, Cancel for every
destination, promoting a row, Start now, History Play / Retry, and one job from any destination shown the same way. Plain Python on temporary folders (no Kodi)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util, os, sys, tempfile, time, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/bundled-bootstrap'
LIB = BOOT / 'resources/lib'
sys.dont_write_bytecode = True
sys.path[:0] = [str(LIB), str(BOOT), str(Path(__file__).resolve().parent)]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


import pc_downloads, premiumize_transfers, transfer_control, transfer_rows, transfer_speed, work_state
import transfers
portrait = load('portrait_transfers_v11', LIB / 'portrait.py')
tp = load('transfers_page_v11', LIB / 'transfers_page.py')
windows_page = load('windows_transferspage_t', ROOT / 'migration/windows/ui/transferspage.py')
MB = 1048576.0
GB = 1024 * MB


def profile_dir():
    """A Kodi profile folder with the add-on's own data folder in it (where the job files live)."""
    top = tempfile.mkdtemp()
    inner = os.path.join(top, 'addon_data', 'service.kodi.ios.bootstrap')
    os.makedirs(inner)
    return top, inner


def pc_job(inner, title='Night of the Living Dead', status='working', sent=412 * MB, total=1430 * MB, rate=14.8 * MB, service='Real-Debrid', **more):
    job = pc_downloads.add(inner, {'name': title}, {'title': title}, 'movie', title, service=service)
    pc_downloads.update(inner, job['id'], status=status, sent=sent, total=total, rate=rate, percent=int(100 * sent / total), **more)
    return job['id']


def model_of(rows, now=None):
    """The status model for download rows, sampled as work_state.current() does."""
    now = time.time() if now is None else now
    state = work_state.build({'torrents': rows}, now)
    return transfer_speed.History().sample(state, now)


class Graph(unittest.TestCase):
    def setUp(self):
        transfer_speed._MEMORY.clear()
        transfer_speed._PEAK.clear()

    def feed(self, seconds, rows):
        """One sample a second; every sample is a new History (as every page refresh is)."""
        model = None
        for i in range(seconds):
            model = model_of(rows(i), 1_000_000 + i)
        return model

    def test_samples_for_about_two_minutes_are_kept_for_this_pc_downloads(self):
        pc = lambda i: [{'id': 'pc:1', 'title': 'Film', 'progress': 20, 'paused': False, 'sent': i * MB, 'total': 3000 * MB, 'rate': (5 + (i % 10)) * MB, 'eta_s': 60,
                         'dest': 'pc', 'service': 'AllDebrid', 'can_pause': True}]
        job = self.feed(150, pc)['jobs'][0]
        self.assertGreaterEqual(len(job['speed_history']), 120)
        self.assertLessEqual(len(job['speed_history']), transfer_speed.SAMPLES)
        shown = transfer_rows.window(job['speed_history'])
        self.assertLessEqual(shown[-1][0] - shown[0][0], 120)
        self.assertGreaterEqual(shown[-1][0] - shown[0][0], 118)
        self.assertTrue(transfer_rows.describe(job)['has_graph'])

    def test_peak_is_the_fastest_speed_seen_even_after_it_leaves_the_graph(self):
        rows = lambda i: [{'id': 'pc:1', 'title': 'Film', 'progress': 20, 'paused': False, 'sent': 1, 'total': 3000 * MB, 'rate': (40 if i == 2 else 10) * MB, 'dest': 'pc', 'can_pause': True}]
        job = self.feed(200, rows)['jobs'][0]
        self.assertEqual(job['peak'], 40 * MB)
        self.assertEqual(transfer_rows.describe(job)['peak_text'], '40.0 MB/s')
        self.assertTrue(all(p[1] == 10 * MB for p in transfer_rows.window(job['speed_history'])))

    def test_premiumize_cloud_has_no_graph_only_a_percent(self):
        rows = lambda i: [{'id': 'pm:9', 'title': 'Charade', 'progress': 64, 'paused': False, 'sent': 0, 'total': 0, 'rate': 0, 'dest': 'premiumize', 'service': 'Premiumize',
                           'cloud': True, 'can_pause': False}]
        job = self.feed(10, rows)['jobs'][0]
        self.assertFalse(job.get('speed_history'))
        d = transfer_rows.describe(job)
        self.assertFalse(d['has_graph'])
        self.assertEqual((d['pct_text'], d['done_text'], d['note']), ('64%', '', 'Premiumize is fetching it'))


class Buttons(unittest.TestCase):
    def setUp(self):
        transfer_speed._MEMORY.clear()
        self.top, self.inner = profile_dir()

    def model(self):
        import download_jobs
        return model_of(download_jobs.local_rows(self.inner))

    def test_pause_is_hidden_for_premiumize_cloud_and_never_faked(self):
        premiumize_transfers.add(self.inner, '777', 'movie', 'Charade', digest='abc')
        job = self.model()['jobs'][0]
        self.assertEqual(job['dest'], 'premiumize')
        self.assertFalse(transfer_rows.describe(job)['can_pause'])
        self.assertFalse(transfer_rows.pause(self.top, job))
        props = transfers.page_state({}, time.time(), 'down', [], self.model())[0]
        self.assertEqual(props['can.pause'], '')
        self.assertEqual(props['can.cancel'], 'true')
        self.assertEqual(props['units'], 'Premiumize is fetching it')
        self.assertEqual(props['graph'], '')

    def test_this_pc_download_pauses_keeping_its_part_file_then_resumes(self):
        job_id = pc_job(self.inner)
        job = self.model()['jobs'][0]
        self.assertTrue(transfer_rows.describe(job)['can_pause'])
        self.assertTrue(transfer_rows.pause(self.top, job))
        self.assertEqual(pc_downloads.get(self.inner, job_id)['status'], 'paused')
        paused = self.model()['jobs'][0]
        self.assertEqual(paused['state'], work_state.PAUSED)
        self.assertEqual(transfer_rows.describe(paused)['pause_label'], 'Resume')
        self.assertTrue(transfer_rows.pause(self.top, paused))        # the same button resumes
        self.assertEqual(pc_downloads.get(self.inner, job_id)['status'], 'queued')

    def test_a_running_download_stops_on_pause_keeps_the_part_file_and_resumes_from_it(self):
        job_id = pc_job(self.inner, status='queued', sent=0, total=1000, rate=0)
        job = pc_downloads.get(self.inner, job_id)
        base = os.path.join(self.top, 'out')
        whole = b'a' * 400 + b'b' * 300 + b'c' * 300
        calls = []
        inner = self.inner

        class Response:
            status = 200

            def __init__(self, start):
                self.headers = {'Content-Length': str(1000 - start)}
                self.status = 206 if start else 200
                self.data = [whole[start:][i:i + 300] for i in range(0, 1000 - start, 300)]
                self.n = 0

            def read(self, size):
                self.n += 1
                if self.n == 2 and not calls[1:]:
                    pc_downloads.pause(inner, job_id)              # the owner taps Pause while it downloads
                    time.sleep(1.1)                                 # (the downloader looks about once a second)
                return self.data.pop(0) if self.data else b''

        def open_url(url, headers=None, start=0):
            calls.append(start)
            return Response(start)

        resolve = lambda item, request: 'http://x/f.mkv'
        with patch.object(pc_downloads, 'CHUNK', 300):
            result = pc_downloads.run_one(self.inner, job, resolve, open_url, base=base)
        self.assertEqual(result, 'paused')
        self.assertEqual(pc_downloads.get(self.inner, job_id)['status'], 'paused')
        part = pc_downloads.get(self.inner, job_id)['part']
        self.assertTrue(os.path.isfile(part))
        have = os.path.getsize(part)
        self.assertTrue(0 < have < 1000)
        pc_downloads.resume(self.inner, job_id)
        result = pc_downloads.run_one(self.inner, pc_downloads.get(self.inner, job_id), resolve, open_url, base=base)
        self.assertEqual(result, 'done')
        self.assertEqual(calls[-1], have)                           # the second request asked for the rest only
        self.assertEqual(os.path.getsize(pc_downloads.get(self.inner, job_id)['path']), 1000)

    def test_cancel_this_pc_download_removes_the_part_file_and_history_offers_retry(self):
        job_id = pc_job(self.inner)
        part = os.path.join(self.top, 'a.mkv.part')
        open(part, 'wb').write(b'x')
        pc_downloads.update(self.inner, job_id, part=part)
        import notices
        wording = pc_downloads.label(pc_downloads.get(self.inner, job_id))
        notices.add(self.top, 'download', 'Saving to This PC', wording + ' \u00b7 It is in Library when it finishes')
        notices.add(self.top, 'download', 'Saving to This PC', 'Other \u00b7 It is in Library when it finishes')
        job = self.model()['jobs'][0]
        self.assertTrue(transfer_rows.cancel(self.top, job))
        self.assertFalse(os.path.exists(part))
        self.assertEqual([i['text'] for i in notices.load(self.top)], ['Other \u00b7 It is in Library when it finishes'])      # a cancelled download's "Saving" row goes, another's stays
        self.assertEqual(self.model()['jobs'], [])
        row = transfer_rows.history(self.top)[0]
        self.assertEqual((row['status'], row['action']), ('Cancelled', 'Retry'))
        self.assertTrue(transfer_rows.act_on_history(self.top, row['ref']))
        self.assertEqual(pc_downloads.get(self.inner, job_id)['status'], 'queued')

    def test_cancel_premiumize_deletes_the_transfer_and_marks_the_job_gone(self):
        premiumize_transfers.add(self.inner, '777', 'movie', 'Charade', digest='abcdef')
        job = self.model()['jobs'][0]
        asked = []
        self.assertTrue(transfer_rows.cancel(self.top, job, call=lambda method, path, data=None: asked.append((method, path, data)) or {'status': 'success'}))
        self.assertEqual(asked, [('POST', '/api/transfer/delete', {'id': '777'})])
        self.assertEqual(premiumize_transfers.load(self.inner)['jobs'][0]['status'], 'gone')
        self.assertEqual(self.model()['jobs'], [])
        row = transfer_rows.history(self.top)[0]
        self.assertEqual((row['status'], row['action']), ('Cancelled', 'Retry'))
        sent = []
        self.assertTrue(transfer_rows.act_on_history(self.top, row['ref'], send=lambda digest, kind, title: sent.append((digest, kind, title)) or {'transfer': '888'}))
        self.assertEqual(sent, [('abcdef', 'movie', 'Charade')])
        self.assertEqual([j['id'] for j in premiumize_transfers.open_jobs(premiumize_transfers.load(self.inner))], ['888'])

    def test_cancel_premiumize_that_cannot_be_reached_leaves_the_job(self):
        premiumize_transfers.add(self.inner, '777', 'movie', 'Charade')
        job = self.model()['jobs'][0]

        def down(*a, **k):
            raise OSError('offline')
        self.assertFalse(transfer_rows.cancel(self.top, job, call=down))
        self.assertEqual(len(self.model()['jobs']), 1)

    def test_drive_copy_pauses_and_cancels_through_transfer_control(self):
        copy = {'kind': 'copy', 'title': 'Show', 'state': 'running', 'hash': 'ABC123', 'rate': 8 * MB, 'sent': 1, 'total': 2, 'pct': 50}
        d = transfer_rows.describe(copy)
        self.assertTrue(d['can_pause'] and d['can_cancel'])
        self.assertEqual(d['dest'], 'drive')
        self.assertTrue(transfer_rows.pause(self.top, copy))
        self.assertTrue(transfer_control.paused(self.top, 'up'))
        self.assertTrue(transfer_rows.pause(self.top, dict(copy, state='paused_by_you')))
        self.assertFalse(transfer_control.paused(self.top, 'up'))
        self.assertTrue(transfer_rows.cancel(self.top, copy))
        self.assertIn('abc123', transfer_control.cancelled_copies(self.top))


class Rows(unittest.TestCase):
    def setUp(self):
        transfer_speed._MEMORY.clear()
        self.top, self.inner = profile_dir()

    def test_the_fastest_is_the_top_card_the_others_are_rows_and_a_tap_promotes_one(self):
        pc_job(self.inner, 'Night of the Living Dead', rate=14.8 * MB)
        premiumize_transfers.add(self.inner, '5', 'movie', 'Charade')
        premiumize_transfers.poll(self.inner, lambda method, path: {'transfers': [{'id': '5', 'status': 'running', 'progress': 0.64}]})
        import download_jobs
        model = model_of(download_jobs.local_rows(self.inner))
        props, pct, kind, others = transfers.page_state({}, time.time(), 'nothing', [], model)
        self.assertEqual(props['title'], 'Night of the Living Dead')
        self.assertEqual(len(others), 1)
        self.assertEqual((props['other.1.title'], props['other.1.pct']), ('Charade', '64%'))
        self.assertEqual(props['other.1.tint'], transfer_rows.PINK)
        self.assertEqual(props['other.1.value'], '64')
        self.assertEqual(props['dest.line'], 'Saving to This PC \u00b7 from Real-Debrid')
        self.assertEqual((props['pct.text'], props['done.text']), ('28%', '412 / 1,430 MB'))
        promoted = transfers.page_state({}, time.time(), others[0], [], model)[0]
        self.assertEqual((promoted['title'], promoted['pct.text'], promoted['can.pause']), ('Charade', '64%', ''))
        self.assertEqual(promoted['other.1.title'], 'Night of the Living Dead')

    def test_start_now_moves_a_waiting_download_first_and_a_running_one_steps_aside(self):
        a = pc_job(self.inner, 'A', status='working')
        b = pc_job(self.inner, 'B', status='queued', sent=0, rate=0)
        c = pc_job(self.inner, 'C', status='queued', sent=0, rate=0)
        import download_jobs
        model = model_of(download_jobs.local_rows(self.inner))
        queued = transfer_rows.queued_rows(model)
        self.assertEqual([r['title'] for r in queued], ['B', 'C'])
        self.assertTrue(all(transfer_rows.can_start_now(r) for r in queued))
        props = transfers.page_state({}, time.time(), 'down', [], model)[0]
        self.assertEqual((props['next.1.title'], props['next.1.start'], props['next.2.start']), ('B', 'true', 'true'))
        self.assertEqual(props['title'], 'A')                       # a waiting job is never the top card
        self.assertTrue(transfer_rows.start_now(self.top, queued[1]))
        jobs = pc_downloads.load(self.inner)['jobs']
        self.assertEqual(jobs[0]['id'], c)
        self.assertEqual({j['id']: j['status'] for j in jobs}, {a: 'queued', b: 'queued', c: 'queued'})
        self.assertEqual(pc_downloads.next_job(self.inner)['id'], c)

    def test_a_drive_copy_in_line_has_no_start_now(self):
        model = {'jobs': [], 'drive_next': [{'title': 'Show', 'line': 'Waiting'}], 'next': []}
        row = transfer_rows.queued_rows(model)[0]
        self.assertFalse(transfer_rows.can_start_now(row))
        self.assertFalse(transfer_rows.start_now(self.top, row))

    def test_queued_conversions_start_now_through_the_preparation_queue(self):
        model = {'jobs': [], 'drive_next': [], 'next': [{'id': 'vid1', 'title': 'Inception', 'what': 'prepare', 'size': GB}]}
        row = transfer_rows.queued_rows(model)[0]
        self.assertTrue(transfer_rows.can_start_now(row))
        seen = []
        fake = type(sys)('prepare_downloads')
        fake.request = lambda profile, action, item: seen.append((action, item))
        with patch.dict(sys.modules, {'prepare_downloads': fake}):
            self.assertTrue(transfer_rows.start_now(self.top, row))
        self.assertEqual(seen, [('now', 'vid1')])

    def test_history_finished_downloads_play_and_failed_ones_retry(self):
        movie = os.path.join(self.top, 'Movies', 'Sintel.mkv')
        os.makedirs(os.path.dirname(movie))
        open(movie, 'wb').write(b'x' * 2048)
        now = time.time()
        pc_job(self.inner, 'Sintel', status='done', sent=2048, total=2048, rate=0, path=movie, ended=now - 30, started=now - 130, size=2048, avg=12 * MB)
        bad = pc_job(self.inner, 'Broken', status='failed', ended=now - 60)
        rows = transfer_rows.history(self.top, now)
        self.assertEqual([r['title'] for r in rows], ['Sintel', 'Broken'])
        self.assertEqual((rows[0]['status'], rows[0]['action'], rows[0]['tone']), ('Done', 'Play', 'ok'))
        self.assertIn('avg 12.0 MB/s', rows[0]['sub'])
        self.assertEqual((rows[1]['status'], rows[1]['action'], rows[1]['tone']), ('Failed', 'Retry', 'bad'))
        played = []
        self.assertTrue(transfer_rows.act_on_history(self.top, rows[0]['ref'], play=played.append))
        self.assertEqual(played, [movie])
        self.assertTrue(transfer_rows.act_on_history(self.top, rows[1]['ref']))
        self.assertEqual(pc_downloads.get(self.inner, bad)['status'], 'queued')
        props = transfers.history_properties(rows)
        self.assertEqual((props['hist.1.title'], props['hist.1.act'], props['hist.1.pos']), ('Sintel', 'Play', 'first'))
        self.assertEqual((props['hist.2.act'], props['hist.2.pos'], props['hist.3.title']), ('Retry', 'last', ''))

    def test_a_done_file_that_was_moved_cannot_be_played(self):
        pc_job(self.inner, 'Gone', status='done', path=os.path.join(self.top, 'missing.mkv'), ended=time.time())
        self.assertEqual(transfer_rows.history(self.top)[0]['action'], '')


class SameForEveryDestination(unittest.TestCase):
    """One job from each destination with the same numbers: the same words, each in its destination's colour."""

    def jobs(self):
        base = {'state': 'running', 'line': '', 'title': 'Film', 'pct': 40, 'rate': 10 * MB, 'eta_s': 90, 'sent': 400 * MB, 'total': 1000 * MB, 'speed_history': [[1, 9 * MB], [2, 10 * MB]]}
        return {'pc': dict(base, kind='down', id='pc:1', dest='pc', can_pause=True), 'drive': dict(base, kind='copy', hash='h'),
                'conv': dict(base, kind='conv', id='v1'), 'premiumize': dict(base, kind='down', id='pm:2', dest='premiumize', cloud=True)}

    def test_numbers_read_the_same_and_colours_follow_the_destination(self):
        shown = {k: transfer_rows.describe(j) for k, j in self.jobs().items()}
        self.assertEqual({tuple(sorted(d)) for d in shown.values()}, {tuple(sorted(shown['pc']))})
        for key in ('pc', 'drive', 'conv'):
            d = shown[key]
            self.assertEqual((d['pct_text'], d['rate_number'], d['left_text'], d['done_text'], d['peak_text']), ('40%', '10.0', '1 min 30 s', '400 / 1,000 MB', '10.0 MB/s'))
            self.assertTrue(d['has_graph'])
        self.assertEqual(shown['premiumize']['pct_text'], '40%')
        self.assertFalse(shown['premiumize']['has_graph'])
        self.assertEqual({k: d['row_tint'] for k, d in shown.items()}, {'pc': 'FF8E8E93', 'drive': 'FF30D158', 'premiumize': 'FFFF2D55', 'conv': 'FFBF5AF2'})
        self.assertEqual({k: d['dest_name'] for k, d in shown.items()}, {'pc': 'This PC', 'drive': 'Google Drive', 'premiumize': 'Premiumize cloud', 'conv': 'Conversion'})
        for d in shown.values():
            self.assertTrue(d['sub'].startswith(d['dest_name']))

    def test_the_page_rows_agree_for_every_job(self):
        model = {'mode': 'running', 'headline': '4 running', 'jobs': list(self.jobs().values()), 'next': [], 'drive_next': []}
        props, pct, kind, others = transfers.page_state({}, 1000, 'down', [], model)
        self.assertEqual(len(others), 3)
        self.assertEqual({props['other.%d.title' % n] for n in range(1, 4)}, {'Film'})
        self.assertEqual({props['other.%d.pct' % n] for n in range(1, 4)}, {'40%'})


class Layouts(unittest.TestCase):
    def test_phone_and_windows_pages_have_the_same_controls(self):
        phone = ET.fromstring(tp.page(portrait).split('\n', 2)[2])
        desktop = ET.fromstring(windows_page.page().split('\n', 2)[2])
        ids = lambda root: {c.get('id') for c in root.iter('control') if c.get('id')}
        for page in (phone, desktop):
            found = [c.get('id') for c in page.iter('control') if c.get('id')]
            self.assertEqual(len(found), len(set(found)))
        wanted = {str(n) for n in (tp.BACK, tp.LIST, tp.BAR, tp.TAB_RUN, tp.TAB_HIST, tp.PAUSE, tp.CANCEL)}
        wanted |= {str(tp.OTHER + n) for n in range(1, tp.OTHERS + 1)} | {str(tp.OTHER_BAR + n) for n in range(1, tp.OTHERS + 1)}
        wanted |= {str(tp.START + n) for n in range(1, tp.NEXT + 1)} | {str(tp.HACT + n) for n in range(1, tp.HISTS + 1)}
        self.assertTrue(wanted <= ids(phone), wanted - ids(phone))
        self.assertEqual(ids(phone), ids(desktop))

    def test_both_pages_read_the_window_properties_transfers_sets(self):
        props = transfers.page_state({}, 1000, 'down', [], {'mode': 'idle', 'headline': '', 'jobs': [], 'next': [], 'drive_next': []})[0]
        for xml in (tp.page(portrait), windows_page.page()):
            for key in ('dest.line', 'size.chip', 'pct.text', 'done.text', 'left.text', 'peak', 'number', 'units', 'can.pause', 'can.cancel', 'pause.label',
                        'other.1.title', 'other.1.sub', 'other.1.pct', 'other.1.tint', 'next.1.start', 'hist.1.title', 'hist.1.act', 'hist.1.head', 'hist.empty'):
                self.assertIn('Window().Property(%s)' % key, xml, key)
        for key in ('dest.line', 'size.chip', 'pct.text', 'done.text', 'left.text', 'can.pause', 'can.cancel', 'pause.label', 'other.1.title', 'other.1.sub', 'other.1.pct', 'next.1.start'):
            self.assertIn(key, props, key)

    def test_cancel_takes_pauses_place_when_there_is_no_pause(self):
        self.assertIn('slide', windows_page.page())
        self.assertIn('slide', tp.page(portrait))

    def test_destination_colours_are_the_boards(self):
        board = (ROOT / 'docs/design/transfers-page-mockups.html').read_text(encoding='utf-8')
        for hexes in ('#ff2d55', '#30d158'):
            self.assertIn(hexes, board)
        self.assertEqual((transfer_rows.GREEN, transfer_rows.PINK), ('FF30D158', 'FFFF2D55'))


class PageFlow(unittest.TestCase):
    """The real page script on a fake Kodi: Pause, the History tab and Cancel."""

    def test_buttons_on_the_page(self):
        import test_library_status as ls
        transfer_speed._MEMORY.clear()
        top, inner = profile_dir()
        job_id = pc_job(inner, 'Sintel')
        seen = {}
        script = [(tp.WINDOW, lambda w: seen.update(first=dict(w.props))), (tp.WINDOW, ls.tap(tp.PAUSE)),
                  (tp.WINDOW, lambda w: seen.update(paused=w.getProperty('pause.label'), status=pc_downloads.get(inner, job_id)['status'])),
                  (tp.WINDOW, ls.tap(tp.PAUSE)), (tp.WINDOW, ls.tap(tp.TAB_HIST)),
                  (tp.WINDOW, lambda w: seen.update(tab=w.getProperty('tab'))), (tp.WINDOW, ls.tap(tp.TAB_RUN)),
                  (tp.WINDOW, lambda w: (pc_downloads.update(inner, job_id, status='working'), w.refresh())),   # the service picked it up again
                  (tp.WINDOW, ls.tap(tp.CANCEL)),
                  (tp.WINDOW, lambda w: seen.update(after=pc_downloads.get(inner, job_id)['status'])), (tp.WINDOW, ls.tap(tp.TAB_HIST)),
                  (tp.WINDOW, lambda w: seen.update(hist=w.getProperty('hist.1.title'), act=w.getProperty('hist.1.act'))), (tp.WINDOW, ls.tap(tp.BACK))]
        kodi = ls.FakeKodi(top, script)
        kodi.modules['xbmcvfs'].translatePath = lambda path: top
        kodi.modules['xbmcvfs'].listdir = lambda p: ([], [])
        with patch.dict(sys.modules, kodi.modules):
            load('transfers_flow', BOOT / 'transfers.py').run(['down'])
        self.assertEqual(seen['first']['title'], 'Sintel')
        self.assertEqual(seen['first']['can.pause'], 'true')
        self.assertEqual(seen['first']['dest.line'], 'Saving to This PC \u00b7 from Real-Debrid')
        self.assertEqual((seen['paused'], seen['status']), ('Resume', 'paused'))
        self.assertEqual(seen['tab'], 'history')
        self.assertEqual(seen['after'], 'cancelled')
        self.assertEqual((seen['hist'], seen['act']), ('Sintel', 'Retry'))
        self.assertTrue(all(w.closed for w in kodi.windows))


if __name__ == '__main__':
    unittest.main()
