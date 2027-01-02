"""Transfers page, Version 1.1 (owner-approved board docs/design/transfers-page-mockups.html): the live graph's samples, peak, Pause only where it can pause, Cancel for every
destination, promoting a row, Start now, History Play / Retry, and one job from any destination shown the same way. Plain Python on temporary folders (no Kodi)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util, os, sys, tempfile, time, unittest, xml.etree.ElementTree as ET
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import shared_files
ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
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

DEVICE = 'This PC' if os.name == 'nt' else 'This iPhone'      # the words of the device this runs as: the PC on Windows, a phone elsewhere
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
                if start:
                    self.headers['Content-Range'] = 'bytes %d-999/1000' % start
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
        self.assertEqual(calls[-1], have - have // 2)               # the rest, and the end of what is here once more, to compare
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
        self.assertEqual(props['dest.line'], 'Saving to %s \u00b7 from Real-Debrid' % DEVICE)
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
        with patch.object(transfer_rows.wide_page, 'wide', lambda: False):      # a phone: no speed, the time stays whole
            self.assertEqual(transfer_rows._speed_took({'avg': 12 * MB, 'started': now - 130, 'ended': now - 30}), [transfer_rows.left_text(100)])
        self.assertEqual((rows[1]['status'], rows[1]['action'], rows[1]['tone']), ('Failed', 'Retry', 'bad'))
        played = []
        self.assertTrue(transfer_rows.act_on_history(self.top, rows[0]['ref'], play=played.append))
        self.assertEqual(played, [movie])
        self.assertTrue(transfer_rows.act_on_history(self.top, rows[1]['ref']))
        self.assertEqual(pc_downloads.get(self.inner, bad)['status'], 'queued')
        props = transfers.history_properties(rows)
        self.assertEqual((props['hist.1.title'], props['hist.1.act'], props['hist.1.pos']), ('Sintel', 'Play', 'first'))
        self.assertEqual((props['hist.2.act'], props['hist.2.pos'], props['hist.3.title']), ('Retry', 'last', ''))

    def test_stopped_by_a_person_is_said_apart_from_the_words(self):
        """Android, 2026-12-30: in German a stopped download was red; the page compared its state with the English word."""
        now = time.time()
        for n, (name, status) in enumerate((('Stopped', 'cancelled'), ('Broken', 'failed'), ('Ready', 'done'))):
            pc_job(self.inner, name, status=status, ended=now - n, path='')
        premiumize_transfers.add(self.inner, '777', 'movie', 'Cloud', digest='abcdef')
        premiumize_transfers.add(self.inner, '778', 'movie', 'Lost', digest='abcdee')
        data = premiumize_transfers.load(self.inner)
        for job in data['jobs']:
            job.update(status='gone' if job['id'] == '777' else 'failed', ended=now - 10, **({'cancelled': True} if job['id'] == '777' else {}))
        with patch.object(premiumize_transfers, 'load', lambda folder: data), patch.object(transfer_rows, 't', lambda words, *more: {'Cancelled': 'Abgebrochen', 'Failed': 'Fehlgeschlagen'}.get(words, words)):
            rows = transfer_rows.history(self.top, now)
        props = transfers.history_properties(rows)
        said = {props['hist.%d.title' % n]: (props['hist.%d.status' % n], props['hist.%d.stopped' % n]) for n in range(1, 6)}
        self.assertEqual(said, {'Stopped': ('Abgebrochen', 'true'), 'Broken': ('Fehlgeschlagen', ''), 'Ready': ('Done', ''), 'Cloud': ('Abgebrochen', 'true'), 'Lost': ('Fehlgeschlagen', '')})
        self.assertEqual(props['hist.6.stopped'], '')

    def test_a_done_file_that_was_moved_cannot_be_played(self):
        pc_job(self.inner, 'Gone', status='done', path=os.path.join(self.top, 'missing.mkv'), ended=time.time())
        row = transfer_rows.history(self.top)[0]
        self.assertEqual((row['action'], row['ref'], row['status']), ('', (), 'Done'))
        self.assertTrue(row['sub'].endswith(' \u00b7 The file is not there any more'), row['sub'])


class PhoneStates(unittest.TestCase):
    """Board v1.5/mobile-15, screens 1 to 5: the states only a phone draws."""
    ALL = ('chip', 'chip.tone', 'big', 'note', 'can.where', 'cancel.label', 'box.tone', 'box.title', 'box.text')

    def job(self, **more):
        return dict({'kind': 'down', 'id': 'pc:1', 'state': 'running', 'title': 'Night of the Living Dead', 'pct': 29, 'sent': 412 * MB, 'total': 1430 * MB}, **more)

    def test_a_running_job_says_nothing_new(self):
        shown = tp.phone(self.job())
        self.assertEqual({shown[k] for k in self.ALL}, {''})
        self.assertFalse({'tint', 'pause.label', 'can.pause', 'can.cancel'} & set(shown))      # the page's own values stay

    def test_history_has_the_picture_and_how_far_it_came(self):
        """Screen 6: the film's picture over the coloured square, a bar that is green when done, orange when a person stopped it, red when it failed; none at 0 %."""
        import portrait
        for n in range(1, tp.HISTS + 1):
            row = ET.fromstring('<x>%s</x>' % tp.history_row(portrait, n))
            pictures = [i.text for i in row.iter('texture') if 'hist.%d.poster' % n in (i.text or '')]
            self.assertEqual(len(pictures), 1)
            bars = [b for b in row.iter('control') if b.get('type') == 'progress']
            self.assertEqual([int(b.get('id')) for b in bars], [first + n for first in tp.HIST_BAR])
            self.assertEqual([b.find('midtexture').get('colordiffuse') for b in bars], [portrait.GREEN, tp.u.ORANGE, tp.RED])
            self.assertTrue(all((int(b.get('id')), 40.0) in tp.hist_bars({'hist.%d.pct' % n: '40'}) for b in bars))
            shown = [g.find('visible').text for g in row.iter('control') if g.find('visible') is not None]
            self.assertTrue(any('!String.IsEqual(Window().Property(hist.%d.pct),0)' % n in v for v in shown))
            right = max(int(b.find('left').text) + int(b.find('width').text) for b in bars)
            button = next(b for b in row.iter('control') if b.get('id') == str(tp.HACT + n))
            self.assertLessEqual(right, int(button.find('left').text))      # never under Play or Retry

    LANGUAGES = ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt')      # the order of phone_strings.json, after English

    def words(self):
        """[look-up for English, Spanish ...]: the phone's own list first, then the one every device has."""
        phone = {row[0]: row for row in json.loads(Path(__file__).with_name('phone_strings.json').read_text(encoding='utf-8')) if len(row) == 6}
        out = [lambda english: english]
        for n, language in enumerate(self.LANGUAGES, 1):
            text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language' / ('resource.language.' + language) / 'strings.po').read_text(encoding='utf-8')
            rest = dict(re.findall(r'msgid "(.+)"\s*\nmsgstr "(.+)"', text))
            out.append(lambda english, n=n, rest=rest: phone[english][n] if english in phone else rest[english])
        return out

    def test_a_stopped_download_is_known_by_its_property_in_every_language(self):
        """In German it was red like a failed one: the page is made once and compared the state with the English word (rig, 2026-12-30)."""
        row = tp.history_row(portrait, 1)
        self.assertIn('String.IsEqual(Window().Property(hist.1.stopped),true)', row)
        self.assertNotIn('Cancelled', row)
        self.assertNotRegex(row, r'IsEqual\(Window\(\)\.Property\(hist\.1\.status\)')
        shown = transfers.history_properties([dict(title='A', sub='', status='Abbruch', tone='bad', action='', day='', stopped='true')])
        self.assertEqual(shown['hist.1.stopped'], 'true')

    def test_the_states_of_history_fit_in_every_language_beside_the_title(self):
        import notifications_skin
        wide = []
        for say in self.words():
            with patch.object(tp, 't', say):
                long = tp.phone(None)['failed.long']
            wide.append(bool(long))
            for english in ('Done', 'Cancelled', 'Failed'):
                room = tp.FAILED_W if long and english == 'Failed' else tp.STATE_W
                self.assertLessEqual(notifications_skin.text_width(say(english), 35, True), room - 5, say(english))
        self.assertEqual((wide[0], wide[3]), (False, True))      # English titles keep their room; "Fehlgeschlagen" gets its own
        row = ET.fromstring('<x>%s</x>' % tp.history_row(portrait, 1))
        spot = lambda key: [(g.find('visible').text, int(c.findtext('left')), int(c.findtext('width'))) for g in row.iter('control') if g.find('visible') is not None
                            for c in g.findall('control') if (c.findtext('label') or '').endswith('hist.1.%s)]' % key)]
        titles, states = spot('title'), spot('status')
        self.assertEqual((len(titles), len(states)), (2, 3))
        for cond, left, width in titles:
            state = tp.STATE_W if cond.startswith('![') else tp.FAILED_W
            self.assertLessEqual(left + width, portrait.WIDTH - portrait.SIDE - 40 - state)
        self.assertEqual({left + width for _, left, width in states}, {portrait.WIDTH - portrait.SIDE - 40})
        self.assertEqual(titles[0][0], tp.u.neg(titles[1][0]))      # one of the two, always

    def test_the_second_line_of_history_is_whole_in_every_language(self):
        """German: "gestoppt bei 4...", "nicht fertig gew...", "Die Datei ist nic..." (rig, 2026-12-31). The words on Android: test_android_words."""
        import device_words
        import notifications_skin
        tall = 'A' * 100      # the title has a line of its own: its length changes nothing here
        for say in self.words():
            with tempfile.TemporaryDirectory() as folder, patch.object(tp, 't', say), patch.object(transfer_rows, 't', say), \
                    patch.object(device_words, 'here', lambda text: device_words.PHONE.get(text, text)):
                state = Path(transfer_rows._state_dir(folder))
                state.mkdir(parents=True, exist_ok=True)
                jobs = [dict(id=str(n), title=tall, status=status, percent=100, ended=901000 + n, path='gone.mkv', size=1) for n, status in enumerate(('done', 'failed', 'cancelled'))]
                with patch('pc_downloads.load', return_value={'jobs': jobs}), patch('premiumize_transfers.load', return_value={'jobs': [
                        dict(id='p', title=tall, status='failed', percent=29, ended=900005, digest='x'), dict(id='q', title=tall, status='gone', cancelled=True, percent=29, ended=900006, digest='x'),
                        dict(id='r', title=tall, status='done', ended=900007)]}):
                    rows = transfer_rows.history(folder, 902000)
                self.assertEqual(len(rows), 6)
                short = not tp.phone(None)['act.long']
                acts = max(notifications_skin.text_width(say(word), 35, True) for word in ('Retry', 'Play'))
            for row in rows:
                room = tp.SUB_W[1 if short else 0] if row['action'] else tp.SUB_W[2]
                shown = row['sub']
                if short and shown.startswith(tp.CLOUD):      # English is one text for every device: the page shows it shorter
                    self.assertEqual(shown, tp.CLOUD + ' at 29%')
                    shown = shown.replace(' cloud', '')
                self.assertLessEqual(notifications_skin.text_width(shown, 35), room - 5, shown)
            self.assertLessEqual(150 + tp.SUB_W[1 if short else 0] + acts, portrait.WIDTH - 2 * portrait.SIDE - 38, acts)      # ends before Retry begins
        row = tp.history_row(portrait, 1)
        self.assertEqual(row.count('$INFO[Window().Property(hist.1.sub)]'), 3)
        self.assertIn("Premiumize \u00b7 couldn't finish at $INFO[Window().Property(hist.1.pct)]%", row)
        lines = [g.find('visible').text for g in ET.fromstring('<x>%s</x>' % row).iter('control') if g.find('visible') is not None
                 and any((c.findtext('label') or '').endswith(('hist.1.sub)]', 'hist.1.pct)]%')) for c in g.findall('control'))]
        self.assertEqual(len(lines), 4)
        self.assertEqual([line.count('String.StartsWith(') for line in lines], [0, 1, 0, 1])      # the two never at once
        self.assertEqual([line.count('![String.StartsWith(') + line.count('!String.StartsWith(') for line in lines], [0, 1, 0, 0])

    def test_the_name_of_the_service_is_never_cut(self):
        """German: "Wird auf diesem iPhone gesichert \u00b7 von R..." (Designer, 2026-12-30). A line too long for the card says the place and the service alone."""
        import device_words
        import notifications_skin
        short = 0
        for say in self.words():
            for service in ('Real-Debrid', 'AllDebrid', 'Premiumize', 'Debrid-Link', 'TorBox', 'Offcloud', 'Easynews'):
                for dest in ({'id': 'pc:1', 'dest': 'pc'}, {'kind': 'copy', 'hash': 'a'}):
                    job = self.job(service=service, **dest)
                    with patch.object(tp, 't', say), patch.object(transfer_rows, 't', say), patch.object(device_words, 'here', lambda text: device_words.PHONE.get(text, text)):
                        line = tp.phone(job).get('dest.line') or transfer_rows.describe(job)['where']
                        short += 'dest.line' in tp.phone(job)
                    self.assertTrue(line.endswith(service), line)
                    self.assertLessEqual(notifications_skin.text_width(line, 35), tp.WHERE_W - 10, line)
        self.assertGreater(short, 0)
        self.assertNotIn('dest.line', tp.phone(self.job(service='Real-Debrid', dest='pc')))      # English fits as it is

    def test_the_card_of_a_full_phone_ends_below_its_buttons(self):
        """Board mobile-15b: as much room under Cancel as beside it, and a small gap before the line under the card."""
        card = ET.fromstring('<x>%s</x>' % tp.top_card(portrait))
        backs = {g.findtext('visible'): int(g.find('control').findtext('height')) for g in card.iter('control') if g.find('control') is not None
                 and g.find('control').findtext('texture') and g.find('control').findtext('texture').endswith('row_only.png')}
        self.assertEqual(backs, {tp.u.has('can.where'): tp.FULL_H, tp.u.neg(tp.u.has('can.where')): tp.CARD_H})
        last = tp.FULL[2] + 2 * tp.HIT + 11 + 96      # where Cancel's capsule ends
        self.assertEqual(tp.FULL_H - last, 38)
        note = next(c for c in ET.fromstring('<x>%s</x>' % tp.full_note(portrait)).iter('control') if c.get('type') == 'textbox')
        self.assertEqual(tp.CARD_H + int(note.findtext('top')) - tp.FULL_H, 20)

    def test_paused_by_you_goes_on_from_here(self):
        shown = tp.phone(self.job(state='paused_by_you'))
        self.assertEqual((shown['chip'], shown['chip.tone'], shown['big'], shown['note']), ('Paused by you', 'gy', 'Paused', 'Goes on from here'))
        self.assertEqual(tp.phone(self.job(state='paused_by_you', sent=0))['note'], '')
        self.assertEqual(tp.phone(self.job(state='paused_by_you', kind='conv', id='v'))['note'], '')      # a conversion may begin again

    def test_no_room_is_paused_and_nobody_is_said_to_have_paused_it(self):
        shown = tp.phone(self.job(state='paused_by_you', hold='room', needs=GB))
        self.assertEqual((shown['chip'], shown['big'], shown['box.title']), ('No room', 'Paused', 'Not enough room on this phone'))
        self.assertEqual((shown['needs'], shown['note']), ('Needs about 1.0 GB more.', 'Free some space, then press Try again. It goes on from 29%. Cancel deletes the part that was saved.'))
        self.assertEqual((shown['pause.label'], shown['can.where'], shown['can.cancel']), ('Try again', 'true', 'true'))
        self.assertEqual(tp.phone(self.job(state='paused_by_you', hold='room'))['needs'], '')      # no number that nobody measured
        self.assertEqual(tp.phone(self.job(state='paused_by_you', hold='room', sent=0, pct=0))['note'], 'Free some space, then press Try again.')      # nothing was saved: nothing to delete

    def test_the_three_buttons_of_a_full_phone_stand_under_each_other(self):
        """Board mobile-15b: Try again, Where downloads go, Cancel, as wide as the card, instead of the two side by side."""
        import portrait
        tree, found = ET.fromstring('<x>%s</x>' % tp.top_card(portrait)), {}

        def walk(node, x, y):
            for one in node.findall('control'):
                left, top, width = x + int(one.findtext('left') or 0), y + int(one.findtext('top') or 0), one.findtext('width') or '0'
                width = int(width) if width.isdigit() else 0      # a chip is as wide as its words
                for move in one.findall('animation'):
                    if move.get('condition') == tp.u.has('can.where') and move.get('effect') == 'slide':
                        right, down = (int(n) for n in move.get('end').split(','))
                        left, top = left + right, top + down
                    elif move.get('condition') == tp.u.has('can.where'):
                        self.assertEqual(move.get('center'), 'auto')      # Kodi widens it to both sides of its middle
                        wider = width * float(move.get('end').split(',')[0]) / 100
                        left, width = left - (wider - width) / 2, wider
                if one.get('type') == 'button' and one.get('id') in (str(tp.PAUSE), str(tp.WHERE), str(tp.CANCEL)):
                    self.assertNotIn(one.get('id'), found)      # one control for each number
                    found[one.get('id')] = (round(top), round(left), round(width))
                walk(one, left, top)
        walk(tree, 0, 0)
        stack = [found[str(ident)] for ident in (tp.PAUSE, tp.WHERE, tp.CANCEL)]
        self.assertEqual([top for top, _, _ in stack], [tp.FULL[2] + n * tp.HIT for n in range(3)])      # each under the other, no touch area over another
        self.assertLessEqual(stack[-1][0] + tp.HIT, tp.CARD_H)
        for _, left, width in stack:
            self.assertAlmostEqual(left, portrait.SIDE + 38, delta=2)
            self.assertAlmostEqual(width, portrait.WIDTH - 2 * portrait.SIDE - 76, delta=2)

    def test_waiting_for_a_connection_on_a_row(self):
        shown = tp.phone(self.job(), [self.job(state='waiting_network', hold='connection', poster='p.jpg')])
        self.assertEqual((shown['other.1.chip'], shown['other.1.chip.tone'], shown['other.1.poster'], shown['other.2.chip']), ('Waiting for a connection', 'am', 'p.jpg', ''))
        self.assertEqual(tp.phone(self.job(state='waiting_network'))['chip'], '')      # another wait keeps its own words

    def test_carried_on_and_the_box_only_when_the_page_opened(self):
        jobs = self.job(carried=True), [self.job(carried=True)]
        shown = tp.phone(*jobs, opened=True)
        self.assertEqual((shown['chip'], shown['other.1.chip'], shown['box.title']), ('Carried on', 'Carried on', 'Picked up where they stopped'))
        self.assertEqual(shown['box.text'], '2 downloads carried on after Kodi was opened again')
        self.assertEqual(tp.phone(jobs[0], opened=True)['box.text'], '1 download carried on after Kodi was opened again')
        self.assertEqual(tp.phone(*jobs)['box.title'], '')
        self.assertEqual(tp.phone(self.job(carried=True, state='queued'))['chip'], '')      # it waits: it did not carry on yet

    def test_failed_says_how_many_sources_and_offers_try_again_and_remove(self):
        shown = tp.phone(self.job(state='failed', failed=True, tried=3, reason='The source stopped answering.', kept=True))
        self.assertEqual((shown['big'], shown['box.title'], shown['box.text']), ('Failed', 'Download failed', 'The source stopped answering. Kodi tried 3 sources.'))
        self.assertEqual((shown['pause.label'], shown['cancel.label'], shown['tint']), ('Try again', 'Remove', tp.RED))
        self.assertIn('from the same place', shown['note'])
        self.assertNotIn('same place', tp.phone(self.job(failed=True))['note'])      # its half file is gone

    def test_the_box_is_as_tall_as_its_text_and_never_cuts_it(self):
        """No scrolling label on a phone page (test_build193_pages): the longest sentence, German, takes two lines; only a system's own long error ends in an ellipsis."""
        import notifications_skin
        import portrait
        phone = json.loads(Path(__file__).with_name('phone_strings.json').read_text(encoding='utf-8'))
        rows = {row[0]: row for row in phone}
        whys = {'%s: Choose another source.': ['%s: Choose another source.'], "couldn't finish": ["couldn't finish"]}      # the reasons a failed download gives (pc_downloads.py)
        for language in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):      # the order of phone_strings.json, after English
            words = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/resources/language' / ('resource.language.' + language) / 'strings.po').read_text(encoding='utf-8')
            for why, all_of in whys.items():
                all_of.append(re.search(r'msgid "%s"\s*\nmsgstr "([^"]+)"' % re.escape(why), words).group(1))
        for n in range(6):      # the longest text of each language
            texts = [rows[key][n].replace('%d', '99') for key in ('%d downloads carried on after Kodi was opened again', '1 download carried on after Kodi was opened again', 'The download is paused, not stopped')]
            texts += [all_of[n].replace('%s', '').strip(' :') + '. ' + rows['Kodi tried %d sources.'][n].replace('%d', '99') for all_of in whys.values()]
            for text in texts:
                self.assertLessEqual(tp._lines(text), 2, text)
            for key in ('Not enough room on this phone', 'Download failed', 'Picked up where they stopped'):      # the headline has one line
                self.assertLessEqual(notifications_skin.text_width(rows[key][n], 40, True), portrait.WIDTH - 2 * portrait.SIDE - 180, rows[key][n])
        shown = tp.phone(self.job(failed=True, reason='andere Quelle w\u00e4hlen', tried=12))
        self.assertEqual(shown['box.text'], 'Andere Quelle w\u00e4hlen. Kodi tried 12 sources.')
        shown = tp.phone(self.job(failed=True, reason='The server closed the line without a word ' * 12, tried=3))
        self.assertEqual(shown['box.lines'], str(tp.BOX_LINES))
        self.assertTrue(shown['box.text'].endswith('\u2026 Kodi tried 3 sources.'), shown['box.text'])
        self.assertEqual(tp.phone(self.job())['box.lines'], '')
        root = ET.fromstring('<x>%s</x>' % tp.box(portrait))
        self.assertEqual([int(g.findtext('height')) for g in root], [tp.BOX_H + n * tp.BOX_LINE for n in range(tp.BOX_LINES)])
        for n, one in enumerate(root):
            text = next(c for c in one.iter('control') if c.get('type') == 'textbox')
            self.assertGreaterEqual(int(text.findtext('height')), 44 * (n + 1))
            self.assertLessEqual(int(text.findtext('top')) + 44 * (n + 1), int(one.findtext('height')) - 30)

    def test_a_pill_is_a_picture_behind_its_words_and_holds_them_in_every_language(self):
        """Not a button: a button is a touch area on a phone page (test_build193_pages)."""
        import notifications_skin
        import portrait
        phone = json.loads(Path(__file__).with_name('phone_strings.json').read_text(encoding='utf-8'))
        seen = set()
        for row in phone:
            if row[0] in ('No room', 'Waiting for a connection', 'Carried on'):
                seen.add(row[0])
                for words in row:
                    out = {}
                    tp._pill(out, 'chip', words, 'am')
                    self.assertGreaterEqual(int(out['chip.w']), notifications_skin.text_width(words, 30) + 36, words)
                    self.assertLessEqual(int(out['chip.w']), 260 if row[0] == 'Carried on' else tp.CHIP_W[-1], words)      # Carried on stands beside the row's words
        self.assertEqual(len(seen), 3)
        root = ET.fromstring('<x>%s</x>' % (tp.top_card(portrait) + tp.other_row(portrait, 1)))
        self.assertFalse([c for c in root.iter('control') if c.get('type') == 'button' and not c.get('id')])
        shown = tp.phone(self.job(hold='room'), [self.job(carried=True)])
        self.assertEqual((shown['chip.back'], shown['other.1.chip.back']), ('2E' + tp.u.ORANGE[2:], '2E30D158'))

    def test_the_box_says_what_needs_you_first(self):
        shown = tp.phone(self.job(carried=True), [self.job(failed=True), self.job(hold='room')], opened=True)
        self.assertEqual(shown['box.tone'], 'am')

    def test_nothing_runs(self):
        self.assertEqual(set(tp.phone(None).values()), {''})

    def test_nothing_promises_a_download_while_kodi_is_closed(self):
        words = ' '.join(' '.join(str(v) for v in tp.phone(self.job(**kind), [self.job(carried=True)], opened=True).values())
                         for kind in ({}, {'state': 'paused_by_you'}, {'hold': 'room'}, {'failed': True}, {'carried': True})).lower()
        for word in ('background', 'closed', 'keeps going'):
            self.assertNotIn(word, words)

    def test_the_phone_draws_every_property_and_windows_has_none_of_them(self):
        phone, windows = tp.page(portrait), windows_page.page()
        windows = windows if isinstance(windows, str) else windows.decode()
        ET.fromstring(phone.split('\n', 1)[1])
        for key in tp.phone(None):
            self.assertIn('Window().Property(%s)' % key, phone, key)
            self.assertNotIn('Window().Property(%s)' % key, windows, key)
        self.assertEqual(phone.count('id="%d"' % tp.WHERE), 1)
        self.assertEqual(phone.count('id="%d"' % tp.CANCEL), 1)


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
        self.assertEqual({k: d['dest_name'] for k, d in shown.items()}, {'pc': DEVICE, 'drive': 'Google Drive', 'premiumize': 'Premiumize cloud', 'conv': 'Conversion'})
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
        self.assertEqual(ids(phone) - {str(tp.WHERE)} - {str(first + n) for first in tp.HIST_BAR for n in range(1, tp.HISTS + 1)}, ids(desktop))      # Where downloads go is on the phone's board only

    def test_the_history_bars_of_a_phone_are_set_and_the_pc_has_none(self):
        """Board mobile-15, screen 6: how far a stopped download came. Kodi takes a bar's width from the page only."""
        props = {'hist.1.pct': '40', 'other.1.value': '12'}
        for phone in (True, False):
            told = {}
            guard = type('Guard', (), {'percent': staticmethod(told.__setitem__)})
            transfers.set_bars(guard, props, None, phone)
            self.assertEqual((told[tp.BAR], told[tp.OTHER_BAR + 1]), (0, 12.0))
            self.assertEqual([told.get(first + 1) for first in tp.HIST_BAR], [40.0 if phone else None] * len(tp.HIST_BAR))
        text = (shared_files.BOOT / 'transfers.py').read_text(encoding='utf-8')
        self.assertIn('set_bars(self.guard,props,pct,phone)', text)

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

    def test_the_marker_lies_behind_the_word_of_its_button_on_the_pc(self):
        """Kodi never draws a picture smaller than its two edges: one with 44 above and below was 88 tall on a button of 72 and stuck out below Play and Retry."""
        root = ET.fromstring(windows_page.page().split('\n', 2)[2])
        for control in root.iter('control'):
            for picture in [t for t in control if t.tag in ('texture', 'texturefocus', 'texturenofocus') and t.get('border')]:
                edges = [int(n) for n in picture.get('border').split(',')] * (1 if ',' in picture.get('border') else 4)
                if control.findtext('height'):
                    self.assertLessEqual(edges[1] + edges[3], int(control.findtext('height')), (control.get('id'), picture.text))
        place = lambda c: tuple(int(c.findtext(k)) for k in ('left', 'top', 'width', 'height'))
        for ident in [tp.START + n for n in range(1, tp.NEXT + 1)] + [tp.HACT + n for n in range(1, tp.HISTS + 1)]:
            group = next(g for g in root.iter('control') if any(c.get('id') == str(ident) for c in g.findall('control')))
            button, word = [next(c for c in group.findall('control') if c.get('type') == kind) for kind in ('button', 'label')]
            marker = next(c for c in group.findall('control') if c.findtext('visible') == 'Control.HasFocus(%d)' % ident)
            self.assertEqual(place(button), place(word))
            (x, y, w, h), (mx, my, mw, mh) = place(word), place(marker)
            self.assertEqual((2 * mx + mw, 2 * my + mh), (2 * x + w, 2 * y + h), ident)
            self.assertLess(list(group).index(marker), list(group).index(word))      # behind it

    def test_the_arrows_reach_every_button_of_the_pc_page_and_come_back(self):
        """HOME PC, 2026-12-30: Right from Pause did not reach Cancel. The page as shipped (dpad.py fills in after it), in every state that matters; a hidden button is never a stop."""
        import itertools
        import re
        import sys
        sys.path.append(str(ROOT / 'migration/windows/ui'))
        import dpad
        text = windows_page.page()
        root = ET.fromstring((dpad.fix(text, windows_page.NAME) or text).encode('utf-8'))

        def true(cond, props):
            told = lambda m: str(props.get(m[1], '') == m[2] if m[2] is not None else not props.get(m[1]))
            cond = re.sub(r'String\.IsE(?:mpty|qual)\(Window\(\)\.Property\(([^)]+)\)(?:,(\w+))?\)', told, re.sub(r'Control\.HasFocus\(\d+\)', 'false', cond or 'true'))
            cond = cond.replace('true', 'True').replace('false', 'False').replace('+', ' and ').replace('|', ' or ').replace('!', ' not ').replace('[', '(').replace(']', ')')
            self.assertRegex(cond, r'^(True|False|and|or|not|[() ])+$')
            return eval(cond)

        def walk(props):
            shown = {}

            def look(node, on):
                on = on and all(true(v.text, props) for v in node.findall('visible'))
                if node.get('type') == 'button' and on:
                    shown[int(node.get('id'))] = {way: next((int(x.text) for x in node.findall('on' + way) if (x.text or '').isdigit() and (not x.get('condition') or true(x.get('condition'), props))), None)
                                                  for way in ('up', 'down', 'left', 'right')}
                for child in node.findall('control'):
                    look(child, on)
            for node in root.find('controls'):
                look(node, True)
            for ident, ways in shown.items():
                self.assertTrue({x for x in ways.values() if x} <= set(shown), (props, ident, ways))      # never to one that is not there
                seen, todo = {ident}, [ident]
                while todo:
                    new = {x for x in shown[todo.pop()].values() if x} - seen
                    seen |= new
                    todo += new
                self.assertEqual(seen, set(shown), (props, ident))      # from each to each, so the way back too
            return shown
        rows = lambda *keys: {k: '1' for k in keys}
        waiting = [rows(), rows('next.1.title'), rows('next.1.title', 'next.2.title', 'next.2.start'), rows('next.1.title', 'next.1.start', 'next.2.title', 'next.2.start')]
        running = [rows(), rows('other.1.title'), rows('other.1.title', 'other.2.title', 'other.3.title')]
        for card, more, line in itertools.product((rows(), rows('title'), rows('title', 'can.pause'), rows('title', 'can.cancel'), rows('title', 'can.pause', 'can.cancel')), running, waiting):
            walk({**card, **more, **line})
        full = walk({**rows('title', 'can.pause', 'can.cancel'), **running[2], **waiting[2]})
        self.assertEqual((full[tp.PAUSE]['right'], full[tp.CANCEL]['left'], full[tp.TAB_RUN]['down'], full[tp.CANCEL]['down'], full[tp.OTHER + 2]['up'], full[tp.OTHER + 3]['down'], full[tp.START + 2]['up']),
                         (tp.CANCEL, tp.PAUSE, tp.PAUSE, tp.OTHER + 1, tp.OTHER + 1, tp.START + 2, tp.OTHER + 3))
        alone = walk({**rows('title', 'can.cancel'), **running[1]})
        self.assertEqual((alone[tp.TAB_RUN]['down'], alone[tp.CANCEL]['left'], alone[tp.OTHER + 1]['up']), (tp.CANCEL, tp.BACK, tp.CANCEL))
        for acts in ((), (1,), (2, 5), range(1, tp.HISTS + 1)):
            past = walk({'tab': 'history', **rows('title', 'can.pause', 'can.cancel', 'other.1.title', *('hist.%d.title' % n for n in range(1, tp.HISTS + 1)), *('hist.%d.act' % n for n in acts))})
            self.assertEqual(set(past), {tp.BACK, tp.TAB_RUN, tp.TAB_HIST} | {tp.HACT + n for n in acts})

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
        self.assertEqual(seen['first']['dest.line'], 'Saving to %s \u00b7 from Real-Debrid' % DEVICE)
        self.assertEqual((seen['paused'], seen['status']), ('Resume', 'paused'))
        self.assertEqual(seen['tab'], 'history')
        self.assertEqual(seen['after'], 'cancelled')
        self.assertEqual((seen['hist'], seen['act']), ('Sintel', 'Retry'))
        self.assertTrue(all(w.closed for w in kodi.windows))

    def test_the_notice_of_a_failed_download_opens_on_its_try_again(self):
        import time as clock
        import test_library_status as ls
        top, inner = profile_dir()
        failed = pc_job(inner, 'Sintel', status='failed', ended=time.time() - 60)
        pc_job(inner, 'Another', status='cancelled', ended=time.time())      # newer: the failed one is the second row
        seen, focused = {}, []
        kodi = ls.FakeKodi(top, [(tp.WINDOW, lambda w: (clock.sleep(.6), seen.update(tab=w.getProperty('tab'), title=w.getProperty('hist.2.title')))), (tp.WINDOW, ls.tap(tp.BACK))])
        kodi.modules['xbmcvfs'].translatePath = lambda path: top
        kodi.modules['xbmcvfs'].listdir = lambda p: ([], [])
        base = kodi.modules['xbmcgui'].WindowXMLDialog
        kodi.modules['xbmc'].Monitor.abortRequested = lambda monitor: False      # Kodi goes on; the page's own Back ends its loop

        def guarded(guard, change):      # as the real one: a change that fails is skipped
            try:
                change()
                return True
            except AttributeError:      # a bar: this Kodi has none
                return False
        with patch.dict(sys.modules, kodi.modules), patch.object(base, 'setFocusId', lambda self_, ident: focused.append(ident), create=True), \
                patch('live_window.Guard.run', guarded):
            load('transfers_flow', BOOT / 'transfers.py').run(['history', failed])
        self.assertEqual((seen, focused), ({'tab': 'history', 'title': 'Sintel'}, [tp.HACT + 2]))
        self.assertEqual(load('transfers_flow', BOOT / 'transfers.py').retry_button([{'ref': ('retry_pc', 'a')}], ''), 0)

    def test_an_older_failed_download_still_has_its_place_on_the_page(self):
        flow = load('transfers_flow', BOOT / 'transfers.py')
        rows = [{'ref': ('retry_pc', str(n)), 'day': 'TODAY' if n < 12 else 'EARLIER', 'head': ''} for n in range(20)]
        self.assertEqual([r['ref'][1] for r in flow.with_point(rows, '3')], [str(n) for n in range(tp.HISTS)])
        shown = flow.with_point(rows, '15')
        self.assertEqual(([r['ref'][1] for r in shown], shown[-1]['head']), ([str(n) for n in range(tp.HISTS - 1)] + ['15'], 'EARLIER'))
        self.assertEqual(flow.with_point(rows, '10')[-1]['head'], '')
        self.assertEqual(flow.retry_button(shown, '15'), tp.HACT + tp.HISTS)
        self.assertEqual((flow.with_point([], 'x'), len(flow.with_point(rows, ''))), ([], tp.HISTS))

    def test_a_download_saved_since_is_pointed_at_too(self):
        flow = load('transfers_flow', BOOT / 'transfers.py')
        top, inner = profile_dir()
        film = Path(top) / 'Sintel.mkv'
        film.write_bytes(b'x')
        saved, failed = pc_job(inner, 'Sintel', status='done', ended=time.time() - 60, path=str(film)), pc_job(inner, 'Another', status='failed', ended=time.time())
        rows = transfer_rows.history(top)
        for ident, wanted in ((saved, ('history', str(film), tp.HACT + 2)), (failed, ('history', failed, tp.HACT + 1)), ('not-there', ('', 'not-there', 0))):
            tab, at = flow.where_is(inner, ident)
            self.assertEqual((tab, at, flow.retry_button(rows, at)), wanted)

    def test_after_try_again_the_marker_is_not_on_another_films_try_again(self):
        """Seen in Kodi, 2026-12-31: the row left History and the next cancelled film stood under the marker; a second press would have started that one."""
        import test_library_status as ls

        def guarded(guard, change):      # as the real one: a change that fails is skipped (this Kodi has no bars)
            try:
                change()
            except AttributeError:
                pass
        for system, tab in (('nt', 'running'), ('posix', 'history')):
            top, inner = profile_dir()
            first, second = pc_job(inner, 'Sintel', status='failed', ended=time.time()), pc_job(inner, 'Another', status='cancelled', ended=time.time() - 60)
            seen, focused = {}, []
            kodi = ls.FakeKodi(top, [(tp.WINDOW, ls.tap(tp.HACT + 1)), (tp.WINDOW, lambda w: seen.update(tab=w.getProperty('tab'))), (tp.WINDOW, ls.tap(tp.HACT + 1) if system == 'nt' else lambda w: None),
                                     (tp.WINDOW, ls.tap(tp.BACK))])
            kodi.modules['xbmcvfs'].translatePath = lambda path, top=top: top
            kodi.modules['xbmcvfs'].listdir = lambda p: ([], [])
            flow = load('transfers_flow', BOOT / 'transfers.py')
            with patch.dict(sys.modules, kodi.modules), patch.object(flow, 'os', SimpleNamespace(name=system, path=os.path)), \
                    patch.object(kodi.modules['xbmcgui'].WindowXMLDialog, 'setFocusId', lambda self_, ident: focused.append(ident), create=True), patch('live_window.Guard.run', guarded):
                flow.run(['history'])
            self.assertEqual((seen, focused), ({'tab': tab}, [tp.TAB_RUN] if system == 'nt' else []))
            self.assertEqual([pc_downloads.get(inner, i)['status'] for i in (first, second)], ['queued', 'cancelled'])      # the second press started nothing

    def test_a_download_that_is_gone_says_so_and_one_tried_again_shows_running(self):
        import time as clock
        import test_library_status as ls
        for status, wanted, words in ((None, 'history', 'This download is not in the list any more'), ('queued', 'running', 'Nothing has finished yet.')):
            top, inner = profile_dir()
            ident = pc_job(inner, 'Sintel', status=status) if status else 'not-there'
            seen, told = {}, []
            kodi = ls.FakeKodi(top, [(tp.WINDOW, lambda w: (clock.sleep(.6), seen.update(tab=w.getProperty('tab'), empty=w.getProperty('hist.empty')))), (tp.WINDOW, ls.tap(tp.BACK))])
            kodi.modules['xbmcvfs'].translatePath = lambda path, top=top: top
            kodi.modules['xbmcvfs'].listdir = lambda p: ([], [])
            kodi.modules['xbmc'].Monitor.abortRequested = lambda monitor: False
            with patch.dict(sys.modules, kodi.modules), patch.object(kodi.modules['xbmcgui'], 'Dialog', lambda: SimpleNamespace(notification=lambda head, *rest: told.append(head))):
                load('transfers_flow', BOOT / 'transfers.py').run(['history', ident])
            self.assertEqual((seen, told), ({'tab': wanted, 'empty': words}, [] if status else [words]))


if __name__ == '__main__':
    unittest.main()
