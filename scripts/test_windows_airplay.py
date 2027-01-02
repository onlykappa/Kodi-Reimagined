import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
import shared_files

sys.dont_write_bytecode = True   # never leave __pycache__ in the add-on folder (test_windows_package.py checks it)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import airplay_spike as spike  # noqa: E402
import airplay_client  # noqa: E402
import playontv_ui as pt  # noqa: E402
import airplay_tvos26 as tv26  # noqa: E402
import airplay_relay as relay  # noqa: E402
import plistlib  # noqa: E402


class Range(unittest.TestCase):
    def test_header_forms(self):
        self.assertEqual(spike.parse_range('bytes=0-99', 1000), (0, 99))
        self.assertEqual(spike.parse_range('bytes=500-', 1000), (500, 999))
        self.assertEqual(spike.parse_range('bytes=-100', 1000), (900, 999))
        self.assertEqual(spike.parse_range('bytes=0-5000', 1000), (0, 999))
        self.assertIsNone(spike.parse_range('bytes=2000-', 1000))
        self.assertIsNone(spike.parse_range(None, 1000))
        self.assertIsNone(spike.parse_range('items=1-2', 1000))


class Serve(unittest.TestCase):
    def test_file_with_and_without_a_range(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'clip.mp4')
            data = bytes(range(256)) * 40
            Path(path).write_bytes(data)
            server, url = spike.serve_file(path)
            try:
                local = url.replace(url.split('/')[2].split(':')[0], '127.0.0.1')
                whole = urllib.request.urlopen(local).read()
                self.assertEqual(whole, data)
                request = urllib.request.Request(local, headers={'Range': 'bytes=10-19'})
                with urllib.request.urlopen(request) as answer:
                    self.assertEqual(answer.status, 206)
                    self.assertEqual(answer.read(), data[10:20])
                    self.assertEqual(answer.headers['Content-Range'], 'bytes 10-19/%d' % len(data))
            finally:
                server.shutdown()


STUB = """
import asyncio
class _Conf:
    def __init__(self, ident, name): self.identifier, self.name, self.device_info, self.creds, self.address = ident, name, None, None, '192.168.1.50'
    def set_credentials(self, protocol, value): self.creds = value
class _Atv:
    class stream:
        @staticmethod
        async def play_url(url): pass
    class remote_control:
        @staticmethod
        async def stop(): pass
    def close(self): pass
class _Pairing:
    has_paired = False
    class service: credentials = 'key-1'
    async def begin(self): pass
    def pin(self, n): self.has_paired = n == 1234
    async def finish(self): pass
    async def close(self): pass
async def scan(loop, timeout=5, protocol=None): return [_Conf('id-1', 'Living room')]
async def connect(conf, loop):
    if conf.creds is None: raise RuntimeError('AuthenticationError: no credentials')
    return _Atv()
async def pair(conf, protocol, loop): return _Pairing()
__version__ = 'stub'
"""
CONST = "class Protocol:\n    AirPlay = 'airplay'\n"


class Helper(unittest.TestCase):
    """The helper and its client talk in JSON lines; pyatv is a stub here (the real one is a Windows-only package)."""
    def setUp(self):
        import shutil
        import stat
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        (root / 'lib_airplay' / 'python311').mkdir(parents=True)
        launcher = root / 'lib_airplay' / 'python311' / 'python.exe'
        self.started = []
        self.addCleanup(self.ended)      # runs before the folder goes: Windows keeps a running program's file
        if os.name == 'nt':              # Windows starts only a real program: this Python, with the libraries beside it, which finds the rest at its own home
            for part in [Path(sys.executable)] + list(Path(sys.base_prefix).glob('*.dll')):
                shutil.copy(str(part), str(launcher if part == Path(sys.executable) else launcher.with_name(part.name)))
            home = mock.patch.dict(os.environ, {'PYTHONHOME': sys.base_prefix})
            home.start()
            self.addCleanup(home.stop)
        else:
            launcher.write_text('#!/bin/sh\nexec %s "$@"\n' % sys.executable)
            launcher.chmod(launcher.stat().st_mode | stat.S_IEXEC)
        stub = root / 'lib_airplay' / 'py311' / 'pyatv'
        stub.mkdir(parents=True)
        (stub / '__init__.py').write_text(STUB)
        (stub / 'const.py').write_text(CONST)
        shutil.copy(str(Path(spike.__file__).with_name('airplay_helper.py')), str(root / 'airplay_helper.py'))
        self.root = str(root)
        self.old = os.environ.get('PYTHONPATH')
        os.environ['PYTHONPATH'] = str(root / 'lib_airplay' / 'py311')
        self.addCleanup(lambda: os.environ.pop('PYTHONPATH') if self.old is None else os.environ.__setitem__('PYTHONPATH', self.old))

    def helper(self):
        def popen(*args, **kwargs):
            self.started.append(subprocess.Popen(*args, **kwargs))
            return self.started[-1]
        return airplay_client.Helper(self.root, popen=popen)

    def ended(self):
        for process in self.started:
            if process.poll() is None:
                process.kill()
            process.wait(10)
            for pipe in (process.stdin, process.stdout, process.stderr):
                try:
                    pipe.close()
                except OSError:
                    pass
        launcher, until = Path(self.root, 'lib_airplay', 'python311', 'python.exe'), time.monotonic() + 10
        while self.started and launcher.exists():       # Windows holds the file a moment longer than the program runs
            try:
                launcher.unlink()
            except PermissionError:
                if time.monotonic() > until:
                    raise
                time.sleep(0.05)

    def test_scan_pair_and_play(self):
        h = self.helper()
        self.assertTrue(h.start(wait=20), h.ready)
        self.assertEqual(h.ready['pyatv'], 'stub')
        scan = h.call({'cmd': 'scan', 'timeout': 1})
        self.assertEqual([d['name'] for d in scan['devices']], ['Living room'])
        device = scan['devices'][0]['id']
        self.assertEqual((spike.TVS, 'address' in scan['devices'][0]), ({device: '192.168.1.50'}, False))      # kept for the link, not for the pages
        self.addCleanup(spike.found, [])
        first = h.call({'cmd': 'play', 'id': device, 'url': 'http://x/y.m3u8', 'credentials': None, 'seconds': 0})
        self.assertFalse(first['ok'])
        self.assertIn('Authentication', first['text'])
        self.assertTrue(h.call({'cmd': 'pair_begin', 'id': device})['ok'])
        wrong = h.call({'cmd': 'pair_pin', 'pin': 1})
        self.assertFalse(wrong['paired'])
        self.assertTrue(h.call({'cmd': 'pair_begin', 'id': device})['ok'])
        right = h.call({'cmd': 'pair_pin', 'pin': 1234})
        self.assertEqual((right['paired'], right['credentials']), (True, 'key-1'))
        played = h.call({'cmd': 'play', 'id': device, 'url': 'http://x/y.m3u8', 'credentials': 'key-1', 'seconds': 0})
        self.assertTrue(played['ok'], played)
        h.stop()
        self.assertEqual(h.call({'cmd': 'scan'})['error'], 'NotRunning')

    def test_seek_without_a_video_says_not_playing(self):
        h = self.helper()
        self.assertTrue(h.start(wait=20), h.ready)
        self.assertEqual(h.call({'cmd': 'seek', 'position': 10})['error'], 'NotPlaying')
        self.assertTrue(h.call({'cmd': 'end'})['ok'])
        h.stop()

    def test_a_library_that_does_not_load_says_why(self):
        os.environ['PYTHONPATH'] = self.root          # no pyatv on the path
        h = self.helper()
        self.assertFalse(h.start(wait=20))
        self.assertEqual(h.ready['error'], 'ModuleNotFoundError')
        h.stop()

    def test_no_python_in_the_package(self):
        with tempfile.TemporaryDirectory() as empty:
            h = airplay_client.Helper(empty)
            self.assertFalse(h.start())
            self.assertEqual(h.ready['error'], 'NoHelper')


class PlayOnTVFlow(unittest.TestCase):
    def test_clock_and_percent(self):
        self.assertEqual(pt.clock(2292), '38:12')
        self.assertEqual(pt.clock(3773), '1:02:53')
        self.assertEqual(pt.clock(None), '')
        self.assertEqual(pt.percent(30, 120), 25.0)
        self.assertEqual(pt.percent(5, 0), 0.0)
        self.assertEqual(pt.percent(500, 100), 100.0)

    def test_choose_list_says_ready_only_for_a_saved_key(self):
        props = pt.device_props([{'id': 'a', 'name': 'Bedroom'}, {'id': 'b', 'name': 'Living Room'}], {'a': 'key'})
        self.assertEqual((props['pt.s1'], props['pt.s2'], props['pt.n3']), ('ready', 'pin', ''))

    def test_five_tvs_show_and_more_scroll_under_a_bar(self):
        tvs = [{'id': str(i), 'name': 'TV %d' % i} for i in range(1, 9)]
        first = pt.device_props(tvs, {})
        self.assertEqual([first['pt.n%d' % k] for k in range(1, 6)], ['TV 1', 'TV 2', 'TV 3', 'TV 4', 'TV 5'])
        self.assertEqual(first['pt.more'], '1')
        self.assertNotIn('pt.n6', first)
        last = pt.device_props(tvs, {}, offset=3)
        self.assertEqual([last['pt.n%d' % k] for k in range(1, 6)], ['TV 4', 'TV 5', 'TV 6', 'TV 7', 'TV 8'])
        five = pt.device_props(tvs[:5], {})
        self.assertEqual((five['pt.n5'], five['pt.more']), ('TV 5', '0'))       # exactly five: all show, no bar
        two = pt.device_props(tvs[:2], {})
        self.assertEqual((two['pt.n3'], two['pt.n5'], two['pt.more']), ('', '', '0'))

    def test_the_played_part_is_as_wide_as_the_share_played(self):
        self.assertEqual([pt.fill_width(0, 100), pt.fill_width(50, 100), pt.fill_width(100, 100), pt.fill_width(150, 100), pt.fill_width(-5, 100)], [0, 470, 940, 940, 0])
        self.assertEqual([pt.fill_width(None, 100), pt.fill_width(10, 0), pt.fill_width(10, None)], [0, 0, 0])
        self.assertEqual(pt.fill_width(1, 4, width=100), 25)

    def test_the_list_scrolls_one_tv_and_stops_at_both_ends(self):
        self.assertEqual([pt.scrolled(0, 1, 8), pt.scrolled(3, 1, 8), pt.scrolled(1, -1, 8), pt.scrolled(0, -1, 8), pt.scrolled(0, 1, 5), pt.scrolled(0, 1, 2)], [1, 3, 0, 0, 0, 0])

    def test_the_scroll_bar_thumb_follows_the_list(self):
        top, height = pt.thumb_box(0, 8)
        self.assertEqual((top, height), (180, int(472 * 5 / 8.0)))
        bottom_top, bottom_height = pt.thumb_box(3, 8)
        self.assertEqual(bottom_top + bottom_height, 180 + 472)      # the thumb ends at the bottom of the track on the last page
        self.assertEqual(pt.thumb_box(0, 3), (180, 472))
        self.assertGreaterEqual(pt.thumb_box(0, 500)[1], 40)

    def test_pin_takes_four_digits_and_backspace(self):
        digits = ''
        for k in (1, 2, 3, 4, 5):
            digits = pt.pin_step(digits, ('digit', k))
        self.assertEqual(digits, '1234')
        self.assertEqual(pt.pin_step(digits, ('back', None)), '123')
        self.assertEqual(pt.pin_step('', ('back', None)), '')

    def test_what_can_be_sent_of_the_playing_file(self):
        self.assertEqual(pt.classify('http://127.0.0.1:8123/x.mp4'), ('relay', 'http://127.0.0.1:8123/x.mp4'))      # the app's stream broker (a streamed show) is relayed
        self.assertEqual(pt.classify('plugin://plugin.video.x/?a=1'), ('none', ''))
        self.assertEqual(pt.classify('https://example.com/a.mp4'), ('url', 'https://example.com/a.mp4'))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'a.mp4')
            open(path, 'wb').close()
            self.assertEqual(pt.classify(path), ('file', path))
        self.assertEqual(pt.classify(''), ('none', ''))

    def test_which_failures_ask_for_a_pin(self):
        self.assertTrue(pt.needs_pin({'ok': False, 'error': 'AuthenticationError'}))
        self.assertTrue(pt.needs_pin({'ok': False, 'error': 'X', 'text': 'device needs pairing'}))
        self.assertFalse(pt.needs_pin({'ok': False, 'error': 'Timeout'}))
        self.assertFalse(pt.needs_pin({'ok': True}))


class TvOS26(unittest.TestCase):
    def test_command_body_nests_the_command_as_a_plist(self):
        outer = plistlib.loads(tv26.command_body({'type': 'setRate', 'rate': 1.0}))
        self.assertEqual(plistlib.loads(outer['params']['data']), {'type': 'setRate', 'rate': 1.0})

    def test_play_commands_queue_then_set_properties_then_rate(self):
        commands = tv26.play_commands('http://tv/video.mp4', 0, 'ID')
        self.assertEqual([c['type'] for c in commands], ['insertPlayQueueItem', 'setProperty', 'setProperty', 'setRate'])
        self.assertEqual(commands[0]['item'], {'uuid': 'ID', 'mediaType': 'file', 'Content-Location': 'http://tv/video.mp4'})
        self.assertEqual(tv26.play_commands('u', 12, 'ID')[0]['item']['Start-Position-Seconds'], 12)

    def test_event_state(self):
        self.assertEqual(tv26.event_state({'type': 'playbackState', 'params': {'playbackState': 'playing'}}), 'playing')
        self.assertEqual(tv26.event_state({'type': 'playbackState', 'name': 'stopped'}), 'stopped')
        self.assertIsNone(tv26.event_state({'type': 'other'}))
        self.assertIsNone(tv26.event_state(None))


    def test_helper_puts_its_own_folder_on_sys_path_before_the_import(self):
        import subprocess
        folder = Path(__file__).resolve().parents[1] / 'migration' / 'windows' / 'service.kodi.windows.bootstrap'
        code = ("import runpy,sys; m = runpy.run_path(%r, run_name='helper_test'); "
                "sys.path[:] = [p for p in sys.path if p != %r]; m['own_folder_on_path'](); import airplay_tvos26; print('ok')" % (str(folder / 'airplay_helper.py'), str(folder)))
        done = subprocess.run([sys.executable, '-B', '-I', '-c', code], cwd=tempfile.gettempdir(), capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), 'ok', done.stderr)
        text = (folder / 'airplay_helper.py').read_text(encoding='utf-8')
        self.assertLess(text.index('own_folder_on_path()\n        import airplay_tvos26'), text.index('airplay_tvos26.apply'))

    def test_start_decision(self):
        d = tv26.start_decision
        self.assertEqual(d(None, None, 0.2), 'wait')
        self.assertEqual(d('loading', None, 0.3), 'playing')
        self.assertEqual(d('playing', None, 0.3), 'playing')
        self.assertEqual(d('stopped', None, 0.3), 'failed')
        self.assertEqual(d(None, 'setRate 500', 0.3), 'failed')
        self.assertEqual(d('loading', 'setRate 500', 0.3), 'failed')
        self.assertEqual(d(None, None, 15.0), 'fallback')
        self.assertEqual(d(None, None, 9, fallback=8), 'fallback')

    def test_the_wait_for_the_tv_is_long_and_the_answer_is_not(self):
        self.assertGreaterEqual(tv26.WAIT_SECONDS, 240)
        self.assertLessEqual(tv26.FALLBACK_SECONDS, 15)
        self.assertEqual(tv26.reset.__name__, 'reset')

    def test_cmtime_position_from_the_tvs_time_jumped_event(self):
        jumped = {'type': 'notification', 'name': 'timeJumped', 'position': {'flags': 1, 'value': 90000, 'timescale': 600, 'epoch': 0}}
        self.assertEqual(tv26.event_progress(jumped), (150.0, None))
        self.assertEqual(tv26.event_progress({'params': {'position': {'flags': 1, 'value': 3, 'timescale': 1}, 'duration': {'flags': 1, 'value': 6000, 'timescale': 10}}}), (3.0, 600.0))
        self.assertEqual(tv26.cmtime_seconds({'flags': 1, 'value': 0, 'timescale': 600}), 0.0)
        for bad in ({'flags': 0, 'value': 5, 'timescale': 1}, {'flags': 1, 'value': 5, 'timescale': 0}, {'flags': 1, 'value': -5, 'timescale': 1}, {'value': True, 'timescale': 1},
                    {'flags': 1, 'value': 'x', 'timescale': 1}, {}, None, 7):
            self.assertIsNone(tv26.cmtime_seconds(bad), bad)

    def test_event_progress_and_progress(self):
        self.assertEqual(tv26.event_progress({'type': 'timeJumped', 'position': 12.5, 'duration': 600}), (12.5, 600.0))
        self.assertEqual(tv26.event_progress({'params': {'currentTime': 3, 'totalTime': 90}}), (3.0, 90.0))
        self.assertEqual(tv26.event_progress({'position': True}), (None, None))
        self.assertEqual(tv26.event_progress(None), (None, None))
        self.assertEqual(tv26.progress({'position': 10.0, 'duration': 100.0, 'at': 50.0, 'state': 'playing'}, 55.0), (15.0, 100.0))
        self.assertEqual(tv26.progress({'position': 10.0, 'duration': 100.0, 'at': 50.0, 'state': 'paused'}, 55.0), (10.0, 100.0))
        self.assertEqual(tv26.progress({'position': 99.0, 'duration': 100.0, 'at': 0.0, 'state': 'playing'}, 50.0), (100.0, 100.0))
        self.assertEqual(tv26.progress({'position': None, 'duration': None}, 1.0), (None, None))

    def test_heartbeat_line_has_the_state_the_relay_counts_and_nothing_private(self):
        now = {'bytes': 300 * 1048576, 'requests': 12, 'last': 52428800, 'errors': 3}
        last = {'bytes': 240 * 1048576, 'requests': 9, 'last': 0, 'errors': 1}
        text = pt.heartbeat_line(90, 'loading', 'relay', now, last, 30)
        self.assertEqual(text, 'heartbeat: 90 s since playing, buffering, source relay, relay served 300 MB, 12 requests, last range from byte 52428800, 2.0 MB/s, 2 errors since the last line')
        self.assertEqual(pt.heartbeat_line(30, 'paused', 'file', None, None, 30), 'heartbeat: 30 s since playing, paused, source file')

    def test_the_position_is_counted_here_when_the_tv_names_none(self):
        """PC #139: no event carried a position, so the page showed no time for the whole film."""
        a = {'state': None, 'position': None, 'duration': 5753.0, 'at': None}
        tv26.track(a, 'loading', 100.0)
        a['state'] = 'loading'
        self.assertEqual(tv26.progress(a, 105.0), (None, None))            # nothing played yet
        tv26.track(a, 'playing', 110.0)
        a['state'] = 'playing'
        self.assertEqual(tv26.progress(a, 130.0), (20.0, 5753.0))         # 20 s after the picture came
        tv26.track(a, 'paused', 130.0)
        a['state'] = 'paused'
        self.assertEqual(tv26.progress(a, 200.0), (20.0, 5753.0))         # paused: it stands still
        tv26.track(a, 'playing', 200.0)
        a['state'] = 'playing'
        self.assertEqual(tv26.progress(a, 210.0), (30.0, 5753.0))
        a.update(position=3000.0, at=210.0)                                # a seek (or a position the TV names) replaces the count
        self.assertEqual(tv26.progress(a, 215.0), (3005.0, 5753.0))

    def test_toggle_is_decided_from_the_tvs_own_state(self):
        import asyncio
        sent = []

        class Protocol:
            async def send_command(self, command):
                sent.append(command['rate'])
        tv26.ACTIVE.update(protocol=Protocol(), state='paused')
        try:
            self.assertEqual(asyncio.run(tv26.remote('toggle')), 'play')
            tv26.ACTIVE['state'] = 'playing'
            self.assertEqual(asyncio.run(tv26.remote('toggle')), 'pause')
        finally:
            tv26.reset()
        self.assertEqual(sent, [1.0, 0.0])

    def test_now_page_hides_the_bar_when_the_position_is_unknown(self):
        unknown = pt.now_props(None, None, 'loading', 'Facts')
        self.assertEqual((unknown['pt.bar'], unknown['pt.at'], unknown['pt.left'], unknown['pt.facts']), ('0', '', '', pt.PREPARING))
        known = pt.now_props(65, 3600, 'playing', 'Facts')
        self.assertEqual((known['pt.bar'], known['pt.at'], known['pt.left'], known['pt.facts']), ('1', '1:05', '-58:55', 'Facts'))
        self.assertEqual(pt.now_props(None, None, 'playing', 'Facts')['pt.facts'], 'Facts')

    def test_board_f_shows_the_time_played_before_the_length_is_known(self):
        self.assertEqual(tv26.progress({'position': 4.0, 'duration': None, 'at': 1.0, 'state': 'playing'}, 3.0), (4.0, None))
        early = pt.now_props(4, None, 'playing', 'Facts')
        self.assertEqual((early['pt.bar'], early['pt.at'], early['pt.left'], early['pt.facts']), ('0', '0:04', '', 'Facts'))
        self.assertEqual(pt.LENGTH_UNKNOWN, 'Getting the length\u2026')

    def test_drag_step_and_bubble(self):
        self.assertEqual(pt.drag_props(3980, 6420), {'pt.drag': '1', 'pt.target': '1:06:20', 'pt.at': '1:06:20', 'pt.left': '-40:40'})
        self.assertEqual(pt.step(2292, 6420, 10), 2302.0)
        self.assertEqual(pt.step(5, 6420, -10), 0.0)
        self.assertEqual(pt.step(6415, 6420, 10), 6420.0)
        self.assertEqual(pt.bubble_x(820, 940, 170, 0, 100), 735)
        self.assertEqual(pt.bubble_x(820, 940, 170, 50, 100), 1205)
        self.assertEqual(pt.bubble_x(820, 940, 170, 500, 100), 1675)

    def run_seek(self, code, jumps_at=None, position=600.0, queue_code=404, quick=False):
        """Run tvos26.seek against a fake TV connection: `code` answers the /scrub request; `jumps_at` is (seconds after the request, where the TV says it landed) or None."""
        import asyncio
        import types
        posts, said, now = [], [], [100.0]
        tv26.reset()
        del tv26.JUMPS[:]

        class Connection(object):
            async def post(self, path, headers=None, body=b'', allow_error=False):
                posts.append(path)
                return types.SimpleNamespace(code=code)

        async def send_command(command):
            posts.append(command['type'])
            return types.SimpleNamespace(code=queue_code)
        tv26.ACTIVE['protocol'] = types.SimpleNamespace(rtsp=types.SimpleNamespace(connection=Connection()), send_command=send_command)
        tv26.ACTIVE.update(position=50.0, at=1.0)
        tv26.SAY[0] = said.append

        async def sleep(seconds):
            now[0] += seconds
            if jumps_at is not None and now[0] - 100.0 >= jumps_at[0] and not tv26.JUMPS:
                tv26.JUMPS.append((now[0], jumps_at[1]))
        result = asyncio.run(tv26.seek(position, sleep=sleep, clock=lambda: now[0], wait=2.0, quick=quick))
        tv26.SAY[0] = lambda text: None
        return result, posts, said

    def test_a_quick_seek_asks_only_the_way_every_receiver_should_know(self):
        """Roku TV, 2026-12-31: 13 s of eight ways and none moved it, while a stream that begins at the place takes 4 s."""
        result, posts, said = self.run_seek(404, queue_code=200, quick=True)
        self.assertEqual((result, posts), (None, ['/scrub?position=600.000']))
        self.assertGreater(len(self.run_seek(404, queue_code=200)[1]), 7)

    def test_seek_is_confirmed_by_the_tvs_own_time_jumped(self):
        result, posts, said = self.run_seek(200, jumps_at=(0.5, 601.0))
        self.assertEqual((result, posts), (601.0, ['/scrub?position=600.000']))
        self.assertEqual(tv26.ACTIVE['position'], 601.0)
        self.assertTrue(any('seek confirmed by scrub' in line for line in said))

    def test_a_seek_the_tv_ignores_does_not_move_the_counted_position(self):
        result, posts, said = self.run_seek(200, jumps_at=None)
        self.assertIsNone(result)
        self.assertEqual(tv26.ACTIVE['position'], 50.0)      # it used to jump to the target on a guess
        self.assertTrue(any('not confirmed' in line for line in said))

    def test_a_jump_far_from_the_target_is_not_a_confirmation(self):
        self.assertIsNone(self.run_seek(200, jumps_at=(0.3, 20.0))[0])

    def test_a_refused_seek_is_none_at_once(self):
        result, posts, said = self.run_seek(404, jumps_at=(0.1, 600.0))
        self.assertIsNone(result)
        self.assertTrue(any('/scrub answered 404' in line for line in said))
        self.assertFalse(any('confirmed' in line for line in said))

    def test_a_tv_that_404s_scrub_is_tried_on_the_queue_routes_and_the_winner_is_remembered(self):
        import asyncio
        import types
        said, posts, now = [], [], [100.0]
        tv26.reset()
        del tv26.JUMPS[:]
        winner = 'setPlaybackPosition'

        class Connection(object):
            async def post(self, path, headers=None, body=b'', allow_error=False):
                posts.append(path)
                return types.SimpleNamespace(code=404)

        async def send_command(command):
            posts.append(command['type'])
            if command['type'] == winner:
                tv26.JUMPS.append((now[0] + 0.2, 301.0))
            return types.SimpleNamespace(code=200)
        tv26.ACTIVE['protocol'] = types.SimpleNamespace(rtsp=types.SimpleNamespace(connection=Connection()), send_command=send_command)
        tv26.ACTIVE.update(position=10.0, at=1.0, item='ITEM')
        tv26.SAY[0] = said.append

        async def sleep(seconds):
            now[0] += seconds
        result = asyncio.run(tv26.seek(300.0, sleep=sleep, clock=lambda: now[0], wait=1.0))
        self.assertEqual(result, 301.0)
        self.assertEqual(tv26.ACTIVE['seek_route'], 'setPlaybackPosition')
        self.assertIn('seek confirmed by setPlaybackPosition', ' '.join(said))
        posts.clear()
        asyncio.run(tv26.seek(400.0, sleep=sleep, clock=lambda: now[0], wait=1.0))
        self.assertEqual(posts[0], 'setPlaybackPosition')      # the route that worked goes first the next time
        tv26.SAY[0] = lambda text: None

    def test_seek_routes_carry_the_position_in_the_tvs_own_time_shape(self):
        routes = dict(tv26.seek_routes(12.5, 'ITEM'))
        self.assertEqual(routes['seekToTime']['time'], {'flags': 1, 'value': 7500, 'timescale': 600, 'epoch': 0})
        self.assertEqual(routes['seek']['position'], 12.5)
        self.assertEqual(routes['setCurrentTime']['item'], {'uuid': 'ITEM'})
        self.assertEqual(tv26.cmtime_seconds(tv26.cmtime(90.25)), 90.25)

    def test_nothing_playing_is_none(self):
        import asyncio
        tv26.reset()
        self.assertIsNone(asyncio.run(tv26.seek(10.0)))

    def test_confirmed_jump_only_counts_jumps_after_the_request(self):
        self.assertIsNone(tv26.confirmed_jump([(90.0, 600.0)], 100.0, 600.0))
        self.assertEqual(tv26.confirmed_jump([(90.0, 600.0), (101.0, 603.0)], 100.0, 600.0), 603.0)

    def test_seek_is_the_scrub_request(self):
        self.assertEqual(tv26.scrub_path(2302), '/scrub?position=2302.000')
        self.assertEqual(tv26.scrub_path(-3), '/scrub?position=0.000')


class NowPage(unittest.TestCase):
    """The Playing on TV page's script with a fake Kodi: Stop and Watch on this PC show their busy face before the TV is called, Stop closes within 3 s even when the TV
    does not answer, Watch on this PC resumes the PC player at the TV's position, the bar's drag is sent once when the handle stops."""
    def run_page(self, press, end_seconds=0.0, playing=True, hold=0.0):
        import threading
        import time
        import types
        events = []
        closed = threading.Event()

        class Control(object):
            def __init__(self, ident):
                self.ident = ident

            def getFloat(self):
                return 3980.0

            def setFloat(self, *args):
                events.append(('setFloat', args))

            def setPercent(self, value):
                pass

            def setWidth(self, value):
                events.append(('fill', value))

            def setPosition(self, x, y):
                events.append(('bubble', x, y))

        class Dialog(object):
            def __init__(self, *args):
                self.props = {}

            def setProperty(self, key, value):
                events.append(('prop', key, value))
                self.props[key] = value

            def getControl(self, ident):
                return Control(ident)

            def getFocusId(self):
                return pt.PAUSE

            def doModal(self):
                time.sleep(1.3)   # the poll has said where the TV is
                press(self)
                closed.wait(8)

            def close(self):
                events.append(('close', time.monotonic()))
                closed.set()

        class Player(object):
            def isPlayingVideo(self):
                return playing

            def pause(self):
                events.append(('pc', 'pause'))

            def seekTime(self, seconds):
                events.append(('pc', 'seek', seconds))

            def play(self, item, listitem=None):
                events.append(('pc', 'play', item))

        paused = {'on': False}

        def cond(text):
            return paused['on']

        def pc_pause():
            paused['on'] = not paused['on']
            events.append(('pc', 'pause'))
        player = Player()
        player.pause = pc_pause
        xbmc = types.SimpleNamespace(Player=lambda: player, getCondVisibility=cond, getInfoLabel=lambda text: '', log=lambda *a: None, LOGINFO=1)
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Dialog, ListItem=lambda name: types.SimpleNamespace(setProperty=lambda k, v: events.append(('item', k, v))))

        class FakeHelper(object):
            def call(self, request, wait=60):
                events.append(('tv', request.get('cmd'), request.get('position'), time.monotonic()))
                if request.get('cmd') == 'end':
                    time.sleep(end_seconds)
                if request.get('cmd') == 'state':
                    return {'ok': True, 'position': 2292.0, 'total': 6420.0, 'device_state': 'playing'}
                return {'ok': True}
        old = {name: sys.modules.get(name) for name in ('xbmc', 'xbmcgui')}
        sys.modules['xbmc'], sys.modules['xbmcgui'] = xbmc, xbmcgui
        try:
            began = time.monotonic()
            pt.now_page(FakeHelper(), {'name': 'Bedroom'}, 'Fall', '', '2022', '', '', lambda text: events.append(('log', text)), '/films/fall.mp4')
            took = time.monotonic() - began
        finally:
            for name, module in old.items():
                if module is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = module
        return events, took

    def test_stop_shows_stopping_before_the_tv_is_called_and_closes_within_3_s(self):
        events, took = self.run_page(lambda page: page.onClick(pt.END), end_seconds=10)
        busy = next(i for i, e in enumerate(events) if e[:3] == ('prop', 'pt.busy', 'stop'))
        end = next(i for i, e in enumerate(events) if e[:2] == ('tv', 'end'))
        self.assertLess(busy, end)
        self.assertIn(('prop', 'pt.status', 'Stopping on Bedroom'), events)
        last = [e[1] for e in events if e[0] == 'log' and e[1].startswith('timeline')][-1]
        self.assertTrue(last.endswith('reason: Stop pressed'), last)   # the last line of every send says why it ended
        closed = next(e[1] for e in events if e[0] == 'close')
        sent = events[end][3]
        self.assertLess(closed - sent, pt.STOP_LIMIT + 0.5)
        self.assertLess(took, 1.3 + pt.STOP_LIMIT + 2.5)

    def test_watch_on_this_pc_resumes_the_pc_player_at_the_tv_position(self):
        events, took = self.run_page(lambda page: page.onClick(pt.WATCH))
        self.assertEqual(events.count(('pc', 'pause')), 2)   # paused when the page opened, resumed by Watch on this PC
        self.assertIn(('pc', 'seek', 2292.0), events)
        busy = next(i for i, e in enumerate(events) if e[:3] == ('prop', 'pt.busy', 'watch'))
        self.assertLess(busy, next(i for i, e in enumerate(events) if e[:2] == ('tv', 'end')))
        self.assertIn(('prop', 'pt.status', 'Opening at 38:12 on this PC'), events)

    def test_watch_on_this_pc_without_a_pc_video_opens_the_file_at_the_position(self):
        events, took = self.run_page(lambda page: page.onClick(pt.WATCH), playing=False)
        self.assertIn(('pc', 'play', '/films/fall.mp4'), events)
        self.assertIn(('item', 'StartOffset', '2292'), events)

    def test_the_page_has_no_bar_or_skip_control_and_space_still_pauses(self):
        import time

        def press(page):
            for control in (9801, 9811, 9813):         # the old bar and skip buttons are gone: a click on them does nothing
                page.onClick(control)
            page.onAction(type('A', (), {'getId': lambda self: pt.MOVE_RIGHT})())      # the arrows no longer skip
            time.sleep(0.5)
            page.onAction(type('A', (), {'getId': lambda self: 12})())
            time.sleep(0.5)
            page.onClick(pt.END)
        events, took = self.run_page(press)
        self.assertEqual([e for e in events if e[:2] == ('tv', 'seek')], [])
        self.assertIn(('tv', 'remote', None), [e[:3] for e in events])


class SportsNowCard(unittest.TestCase):
    """The game on the Playing on TV page: teams from the remembered game, score and clock from the live feed."""
    GAME = {'id': 'espn:NFL:1', 'league': 'NFL', 'away': {'name': 'Pittsburgh Steelers', 'short': 'Steelers', 'code': 'PIT'}, 'home': {'name': 'Jacksonville Jaguars', 'short': 'Jaguars', 'code': 'JAX'}}

    def setUp(self):
        import sports_now
        self.sn = sports_now

    def test_a_remembered_game_is_used_only_while_it_is_recent(self):
        import json
        raw = json.dumps({'at': 1000, 'game': self.GAME})
        self.assertEqual(self.sn.recent(raw, now=1000 + 60)['id'], 'espn:NFL:1')
        self.assertIsNone(self.sn.recent(raw, now=1000 + self.sn.FRESH + 1))
        self.assertIsNone(self.sn.recent(''))
        self.assertIsNone(self.sn.recent('not json'))

    def test_static_props_name_the_teams_and_start_without_scores(self):
        props = self.sn.static_props(self.GAME)
        self.assertEqual((props['pt.sport'], props['pt.s.away'], props['pt.s.home'], props['pt.s.acode'], props['pt.s.ascore'], props['pt.s.clock']), ('1', 'Steelers', 'Jaguars', 'PIT', '', ''))

    def test_score_and_clock_come_from_the_feed_and_vanish_without_it(self):
        feed = [{'id': 'espn:NFL:1', 'league': 'NFL', 'away': {'name': 'Pittsburgh Steelers', 'score': 21}, 'home': {'name': 'Jacksonville Jaguars', 'score': 17}, 'clock': 'Q3 \u00b7 4:12'}]
        props = self.sn.live_props(self.GAME, feed)
        self.assertEqual((props['pt.s.ascore'], props['pt.s.hscore'], props['pt.s.clock']), ('21', '17', 'Q3 4:12'))
        self.assertEqual(self.sn.live_props(self.GAME, [])['pt.s.clock'], '')            # not in the feed: just LIVE
        by_names = [dict(feed[0], id='other')]
        self.assertEqual(self.sn.live_props(self.GAME, by_names)['pt.s.ascore'], '21')   # matched by the two team names when the id differs
        self.assertEqual(self.sn.live_props(self.GAME, [dict(feed[0], away={'name': 'Pittsburgh Steelers', 'score': 0})])['pt.s.ascore'], '0')   # a 0 score is a score

    FEED = {'id': 'espn:NFL:1', 'state': 'live', 'away': {'name': 'Pittsburgh Steelers', 'score': 7}, 'home': {'name': 'Jacksonville Jaguars', 'score': 3},
            'clock': 'Q1 \u00b7 9:00', 'clock_secs': 540.0, 'clock_at': 1000.0, 'clock_mark': 'Q1', 'clock_running': True}

    def test_the_clock_counts_down_while_espns_clock_runs_and_stops_when_it_stops(self):
        self.assertEqual(self.sn.live_props(self.GAME, [self.FEED], now=1008)['pt.s.clock'], 'Q1 8:52')
        self.assertEqual(self.sn.live_props(self.GAME, [dict(self.FEED, clock_running=False)], now=1008)['pt.s.clock'], 'Q1 9:00')      # a timeout: it holds
        self.assertEqual(self.sn.live_props(self.GAME, [dict(self.FEED, clock='Half')], now=1008)['pt.s.clock'], 'Q1 8:52')

    def test_the_loop_moves_the_clock_every_second_and_follows_a_new_read(self):
        shown, reads = [], [[self.FEED], [dict(self.FEED, clock_secs=520.0, clock_at=1004.0, clock='Q1 \u00b7 8:40')]]
        steps = {'n': 0, 'time': 1000.0}

        def running():
            return steps['n'] < 24            # six passes of four quarter seconds

        def wait(seconds):
            steps['n'] += 1
            steps['time'] += seconds
        mono = {'v': 0.0}

        def now():
            mono['v'] += 1.0
            return mono['v'] * 2.5            # a read about every other pass
        self.sn.EVERY = 4
        self.sn.loop(self.GAME, shown.append, running, lambda text: None, get_games=lambda: reads.pop(0) if len(reads) > 1 else reads[0], wait=wait, now=now, clock=lambda: steps['time'])
        clocks = [p['pt.s.clock'] for p in shown]
        self.assertEqual(clocks[0], 'Q1 9:00')
        self.assertTrue(len(set(clocks)) >= 3)                                       # it moved on its own

    def test_the_providers_clock_stamps_follow_the_clock_and_a_timeout(self):
        import sports_espn
        first = sports_espn.annotate([{'id': 'a', 'clock_secs': 540.0, 'clock_state': 'STATUS_IN_PROGRESS'}], [], 1000.0)
        self.assertTrue(first[0]['clock_running'])
        moved = sports_espn.annotate([{'id': 'a', 'clock_secs': 530.0}], first, 1010.0)
        self.assertTrue(moved[0]['clock_running'])
        held = sports_espn.annotate([{'id': 'a', 'clock_secs': 530.0}], moved, 1020.0)
        self.assertFalse(held[0]['clock_running'])                                   # did not move for 10 s: a timeout

    def test_the_quick_refresh_reads_only_the_leagues_with_a_game_on(self):
        import sports_espn
        asked = []
        body = {'events': [{'id': '1', 'date': '2026-12-15T01:00Z', 'status': {'type': {'state': 'in', 'name': 'STATUS_IN_PROGRESS'}, 'period': 2, 'clock': 400.0, 'displayClock': '6:40'},
                            'competitions': [{'status': {'type': {'state': 'in', 'name': 'STATUS_IN_PROGRESS'}, 'period': 2, 'clock': 400.0, 'displayClock': '6:40'},
                                              'competitors': [{'homeAway': 'home', 'score': '40', 'team': {'id': '2', 'displayName': 'Los Angeles Lakers', 'abbreviation': 'LAL'}},
                                                              {'homeAway': 'away', 'score': '35', 'team': {'id': '1', 'displayName': 'New Orleans Pelicans', 'abbreviation': 'NO'}}]}]}]}
        provider = sports_espn.EspnProvider(fetch=lambda url: asked.append(url) or body)
        provider.snapshot = {'at': 1, 'live': [{'id': 'espn:NBA:1', 'league': 'NBA', 'state': 'live', 'away': {}, 'home': {}}], 'upcoming': [], 'leagues': [], 'finished': 0}
        self.assertTrue(provider.refresh_live())
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0].endswith('basketball/nba/scoreboard'))
        live = provider.snapshot['live'][0]
        self.assertEqual((live['away']['score'], live['home']['score'], live['clock_secs']), (35, 40, 400.0))
        self.assertIn('clock_at', live)
        self.assertFalse(provider.refresh_live())                                   # not again within LIVE_EVERY seconds


class GuardedLiveCast(unittest.TestCase):
    """A live game's link with web headers reaches the TV through a bridge on this PC that adds them."""
    ROOT = Path(__file__).resolve().parents[1]

    def setUp(self):
        sys.path[:0] = [str(shared_files.LIB)]
        import airplay_hls
        self.hls = airplay_hls

    def test_split_reads_kodi_headers_and_guarded_tells_files_from_streams(self):
        address, headers = self.hls.split('https://h.example/live/x|User-Agent=Mozilla%2F5.0&Referer=https%3A%2F%2Fr.example%2F&Origin=https%3A%2F%2Fr.example')
        self.assertEqual(address, 'https://h.example/live/x')
        self.assertEqual(headers, {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://r.example/', 'Origin': 'https://r.example'})
        self.assertTrue(self.hls.guarded('https://h.example/live/x|Referer=a'))
        self.assertFalse(self.hls.guarded('https://h.example/live/x'))
        self.assertFalse(self.hls.guarded('https://h.example/film.mp4|Referer=a'))

    def test_the_tv_can_read_what_only_the_headers_unlock(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Up(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.headers.get('Referer') != 'https://r.example/':
                    self.send_error(403)
                    return
                body = b'#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:4,\nseg1.ts\n' if not self.path.endswith('.ts') else b'SEGMENT'
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        up = ThreadingHTTPServer(('127.0.0.1', 0), Up)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        port = up.server_port
        self.addCleanup(up.shutdown)
        self.assertRaises(Exception, urllib.request.urlopen, 'http://127.0.0.1:%d/live/x' % port)      # without the headers the source refuses
        bridge = self.hls.Bridge('http://127.0.0.1:%d/live/x|Referer=https%%3A%%2F%%2Fr.example%%2F' % port, address='127.0.0.1')
        link = bridge.start()
        self.addCleanup(bridge.stop)
        playlist = urllib.request.urlopen(link).read().decode()
        self.assertIn('#EXTM3U', playlist)
        segment = [l for l in playlist.splitlines() if l and not l.startswith('#')][0]
        self.assertTrue(segment.startswith('http://127.0.0.1:'))
        self.assertEqual(urllib.request.urlopen(segment).read(), b'SEGMENT')

    def test_a_stream_token_is_not_shown_as_the_title(self):
        self.assertEqual(pt.readable_title('kvPzjvkXTrT9Hy0OLEgYkOaF9NJkvYoiCIeLLXK6FhTE_-af1nk', True), 'Live game')
        self.assertEqual(pt.readable_title('kvPzjvkXTrT9Hy0OLEgYkOaF9NJkvYoiCIeLLXK6FhTE_-af1nk'), '')
        self.assertEqual(pt.readable_title('Steelers v Jaguars', True), 'Steelers v Jaguars')
        self.assertEqual(pt.readable_title('Black Clover'), 'Black Clover')

    def test_a_file_name_is_shown_as_the_films_title(self):
        for name, title in (('Interstellar.mkv', 'Interstellar'), ('Some.Long.Film.Name.2014.1080p.BluRay.mkv', 'Some Long Film Name'), ('THE FURTHER ADVENTURES.mkv', 'THE FURTHER ADVENTURES'),
                            ('NightOfTheLivingDead.mkv', 'NightOfTheLivingDead'),
                            ('kvPzjvkXTrT9Hy0OLEgYkOaF9NJkvYoiCIeLLXK6FhTE.mp4', '')):
            self.assertEqual(pt.readable_title(name), title)

    def test_a_long_title_stays_in_its_two_lines(self):
        self.assertEqual(pt.two_lines('THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH'), 'THE FURTHER MIS-ADVENTURES OF…')
        # Kodi breaks after "The Further": "Mis-Adventures" does not fit beside it once the letters are thickened (seen on the page, three lines, 2026-12-31)
        self.assertEqual(pt.two_lines('The Further Mis-Adventures of Cliff Booth and the Night of the Living Dead'), 'The Further Mis-Adventures of Cliff…')
        for name in ('Interstellar', 'The Lord of the Rings: The Return of the King', ''):
            self.assertEqual(pt.two_lines(name), name)

    def test_the_apps_own_loopback_playlist_with_no_headers_is_bridged_too(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Up(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                body = b'SEG' if self.path.endswith('.ts') else b'#EXTM3U\n#EXTINF:4,\nhttp://127.0.0.1:%d/seg1.ts\n' % self.server.server_port
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        up = ThreadingHTTPServer(('127.0.0.1', 0), Up)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        self.addCleanup(up.shutdown)
        bridge = self.hls.Bridge('http://127.0.0.1:%d/live/abc.m3u8' % up.server_port, address='127.0.0.1')
        link = bridge.start()
        self.addCleanup(bridge.stop)
        playlist = urllib.request.urlopen(link).read().decode()
        segment = [l for l in playlist.splitlines() if l and not l.startswith('#')][0]
        self.assertNotIn(str(up.server_port), segment)                              # the TV is pointed at the bridge, not at the loopback address
        self.assertEqual(urllib.request.urlopen(segment).read(), b'SEG')

    def test_the_bridge_says_which_side_stopped_without_an_address(self):
        now, lines = [0.0], []
        watch = self.hls.Watch(lines.append, clock=lambda: now[0])
        live = lambda first: '#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:%d\n#EXTINF:6,\nhttps://secret.example/a.ts\n#EXTINF:6,\nb.ts\n' % first
        watch('playlist', 200, '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv.m3u8\n', '/t/0.m3u8')
        for step in range(5):      # the picture's playlist grows; the sound's has numbers of its own
            now[0] = step * 6.0
            watch('playlist', 200, live(10 + step), '/t/1.m3u8')
            watch('playlist', 200, live(900), '/t/2.m3u8')
            watch('piece', 206)
        self.assertEqual(lines, ["live bridge: the source's playlist: master, 1 variants", "live bridge: the source's playlist: media, live, 2 pieces of about 6 s (12 s in all)"])
        now[0] = 40.0
        watch('piece', 403), watch('piece', 200), watch('piece', 403), watch('piece', 0)
        watch.end()
        self.assertEqual(lines[2:4], ['live bridge: the source answered 403 for a piece',
                                      'live bridge: asked for 11 playlists (last 16 s ago) and 6 pieces (last 0 s ago), 1 not answered well by the source, newest piece in the playlist came 16 s ago'])
        self.assertEqual(lines[4], 'live bridge: the source did not answer for a piece')      # the second 403 is only counted
        self.assertIn('9 pieces (last 0 s ago), 3 not answered', lines[5])
        self.assertNotIn('secret', ' '.join(lines))
        self.assertIsNone(self.hls.newest('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv.m3u8\n'))

    def test_a_game_through_the_bridge_leaves_its_counts_in_the_log(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Up(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path.endswith('.ts'):
                    self.send_error(410)
                    return
                body = b'#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:7\n#EXTINF:4,\nseg1.ts\n'
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        up = ThreadingHTTPServer(('127.0.0.1', 0), Up)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        self.addCleanup(up.shutdown)
        lines = []
        bridge = self.hls.Bridge('http://127.0.0.1:%d/live/abc.m3u8' % up.server_port, address='127.0.0.1', log=lines.append)
        playlist = urllib.request.urlopen(bridge.start()).read().decode()
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen([l for l in playlist.splitlines() if l and not l.startswith('#')][0])
        bridge.stop()
        self.assertIn('live bridge: the source answered 410 for a piece', lines)
        self.assertIn('asked for 1 playlists', lines[-1])
        self.assertIn('1 pieces', lines[-1])
        self.assertNotIn('127.0.0.1', ' '.join(lines))

    def test_no_function_of_the_tv_pages_uses_a_name_that_does_not_exist(self):
        # start() needs a running Kodi and is run by no test: a name missing in it was seen by nothing (2026-12-31; the pyflakes test is skipped where pyflakes is not installed)
        import builtins
        import symtable

        def missing(table, known):
            found = [(table.get_name(), s.get_name()) for s in table.get_symbols() if s.is_global() and s.is_referenced() and s.get_name() not in known and not hasattr(builtins, s.get_name())]
            for child in table.get_children():
                found += missing(child, known)
            return found
        for file in ('playontv_ui.py', 'airplay_hls.py', 'airplay_stream.py', 'airplay_relay.py', 'airplay_helper.py', 'airplay_tvos26.py'):
            top = symtable.symtable((Path(pt.__file__).parent / file).read_text(encoding='utf-8'), file, 'exec')
            self.assertEqual(missing(top, {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | {'__file__'}), [], file)

    def test_a_stream_that_is_not_hls_gives_no_link(self):
        bridge = self.hls.Bridge('http://127.0.0.1:1/x|Referer=a', address='127.0.0.1')
        self.assertIsNone(bridge.start())


class LiveOnTheTv(unittest.TestCase):
    """A Roku TV plays only what the first playlist of a live game names, about 21 s (three sends, 2026-12-31): this PC gives it one list of four hours and holds each piece until it is there."""
    def setUp(self):
        import airplay_stream
        self.st, self.lines, self.runs = airplay_stream, [], []
        self.folder = tempfile.mkdtemp()

    def feed(self, code=None, has_end=False, source='http://127.0.0.1:1/x.m3u8'):
        import types

        def popen(command, **more):
            process = types.SimpleNamespace(returncode=code, command=command)
            process.poll = lambda: process.returncode
            process.kill = lambda: setattr(process, 'returncode', 1)
            process.wait = lambda seconds: None
            self.runs.append(process)
            return process
        feed = self.st.LiveFeed(source, 'ffmpeg', lambda: 'as before', log=self.lines.append, folder=self.folder, popen=popen, has_end=lambda address: has_end)
        self.addCleanup(feed.stop)
        return feed

    def pieces(self, first, last, end=''):
        for n in range(first, last):
            Path(self.folder, 'seg%05d.ts' % n).write_bytes(b'%d' % n)
        Path(self.folder, 'index.m3u8').write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\nseg%05d.ts\n' % n for n in range(first, last)) + end)

    def test_the_tv_gets_four_hours_at_once_and_each_piece_when_it_is_there(self):
        import threading
        self.pieces(0, 3)
        feed = self.feed()
        with mock.patch('airplay_spike.local_address', return_value='127.0.0.1'):
            base = feed.start().rsplit('/', 1)[0] + '/'
        text = urllib.request.urlopen(base + 'index.m3u8').read().decode()
        self.assertEqual((len(self.st.listed(text)), round(self.st.made_seconds(text))), (3600, 14400))
        self.assertIn('#EXT-X-ENDLIST', text)
        self.assertEqual(urllib.request.urlopen(base + 'seg00002.ts').read(), b'2')
        maker = threading.Timer(0.6, lambda: self.pieces(0, 4))
        maker.start()
        self.assertEqual(urllib.request.urlopen(base + 'seg00003.ts').read(), b'3')      # held until it was made
        maker.join()                                   # it may still be writing the list: never over the one with the end mark
        self.pieces(0, 4, '#EXT-X-ENDLIST\n')          # as ffmpeg does: the end mark first, then it ends. The feed looks twice a second and takes the other order for a break
        self.runs[0].returncode = 0
        with self.assertRaises(urllib.error.HTTPError):                                    # the game is over: the TV is told so
            urllib.request.urlopen(base + 'seg00004.ts')
        self.assertIn('live feed: the game ended after 16 s', self.lines)
        feed.stop()
        self.assertFalse(os.path.exists(self.folder))
        self.assertNotIn('127.0.0.1', ' '.join(self.lines))

    MENU = ('#EXTM3U\n#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="s",LANGUAGE="en",NAME="English",URI="s.m3u8"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",LANGUAGE="es",NAME="Spanish, home",DEFAULT=NO,URI="a1.m3u8"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",LANGUAGE="en-US",NAME="English",DEFAULT=YES,URI="a2.m3u8"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",LANGUAGE="en",NAME="Stadium",URI="a3.m3u8"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="b",LANGUAGE="en",NAME="English",URI="b2.m3u8"\n'
            '#EXT-X-STREAM-INF:BANDWIDTH=1,AUDIO="a"\nv1.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=2,AUDIO="b"\nv2.m3u8\n')

    def test_a_game_goes_out_with_the_sound_this_pc_plays(self):
        pick = self.st.live_sound
        english, spanish, stadium = {'language': 'eng', 'name': 'English'}, {'language': 'spa', 'name': ''}, {'language': 'eng', 'name': 'Stadium'}
        self.assertEqual(pick(self.MENU, [english, spanish], 0), 1)                # Kodi's first is the menu's second: found by its language
        self.assertEqual(pick(self.MENU, [english, spanish], 1), 0)
        self.assertEqual(pick(self.MENU, [english, stadium, spanish], 1), 2)       # two of one language: by the name
        nameless = {'language': 'eng', 'name': ''}
        self.assertEqual([pick(self.MENU, [nameless, nameless, spanish], n) for n in range(3)], [1, 2, 0])      # or by their order
        self.assertEqual(pick(self.MENU, [{}, {}, {}], 2), 2)                      # no language said: the same place in the line
        self.assertEqual(pick('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv1.m3u8\n', [english, spanish], 1), 1)      # the sounds lie in the picture's pieces
        self.assertEqual((pick('', [], 0), pick(self.MENU, [english], 7)), (0, 1))

    def test_the_feed_asks_for_the_menu_only_when_there_is_a_choice(self):
        import types
        for tracks, read, number in (([{'language': 'eng'}, {'language': 'spa'}], 1, '0:a:1'), ([{'language': 'eng'}], 0, '0:a:0?')):
            self.pieces(0, 3)
            del self.runs[:]
            asked = []
            feed = self.feed()
            feed.sound, feed.read = types.SimpleNamespace(tracks=tracks, want=0), lambda address: asked.append(address) or self.MENU
            with mock.patch('airplay_spike.local_address', return_value='127.0.0.1'):
                feed.start()
            self.assertEqual((len(asked), [x for x in self.runs[0].command if x.startswith('0:a')]), (read, [number]))

    def test_a_sound_the_game_does_not_have_gives_the_first_one_and_never_silence(self):
        import types
        feed = self.feed(code=1)                                                            # ffmpeg ends at once: "matches no streams"
        feed.sound, feed.read = types.SimpleNamespace(tracks=[{}, {}, {}], want=2), mock.Mock(side_effect=OSError)
        play = feed.popen

        def popen(command, **more):
            process = play(command, **more)
            if '0:a:0?' in command:
                process.returncode = None
                self.pieces(0, 3)
            return process
        feed.popen = popen
        with mock.patch('airplay_spike.local_address', return_value='127.0.0.1'):
            self.assertTrue(feed.start().endswith('/index.m3u8'))
        self.assertEqual([[x for x in run.command if x.startswith('0:a')] for run in self.runs], [['0:a:2'], ['0:a:0?']])
        self.assertIn('live feed: sound 3 gives nothing (code 1), the TV gets the first one', self.lines)

    def test_a_short_break_keeps_the_sound(self):
        import types
        self.pieces(0, 3)
        feed = self.feed()
        feed.sound, feed.read = types.SimpleNamespace(tracks=[{}, {}], want=1), lambda address: ''
        with mock.patch('airplay_spike.local_address', return_value='127.0.0.1'):
            feed.start()
        self.runs[0].returncode = 1
        end = time.monotonic() + 30
        while len(self.runs) < 2 and time.monotonic() < end:
            time.sleep(0.05)
        self.assertIn('0:a:1', self.runs[1].command)

    def test_a_source_that_breaks_off_goes_on_with_the_next_piece(self):
        self.pieces(0, 3)
        feed = self.feed()
        with mock.patch('airplay_spike.local_address', return_value='127.0.0.1'):
            feed.start()
        self.runs[0].returncode = 1
        end = time.monotonic() + 30
        while len(self.runs) < 2 and time.monotonic() < end:
            time.sleep(0.05)
        command = self.runs[1].command
        self.assertEqual((command[command.index('-start_number') + 1], command[command.index('-output_ts_offset') + 1]), ('3', '12.000'))
        self.pieces(3, 5)
        self.assertTrue(feed.piece_ready('seg00004.ts', timeout=30))
        self.assertEqual(feed.names, ['seg%05d.ts' % n for n in range(5)])                  # the pieces before the break stay in the list

    def test_nothing_is_made_anew_and_old_pieces_go(self):
        command = self.st.live_command('ffmpeg', 'x')
        self.assertEqual(command[command.index('-c') + 1], 'copy')
        self.pieces(0, 200)
        feed = self.feed()
        feed.collect()
        feed.activity.asked('seg00150.ts')
        feed.clear(self.st.LIVE_KEEP)
        left = sorted(name for name in os.listdir(self.folder) if name.startswith('seg'))
        self.assertEqual((left[0], len(left)), ('seg00030.ts', 170))
        feed.clear(3)                                                                       # under 5 GB free: a few pieces only, the game goes on
        self.assertEqual(sorted(name for name in os.listdir(self.folder) if name.startswith('seg'))[0], 'seg00147.ts')

    def test_without_pieces_or_with_a_recording_it_is_sent_as_before(self):
        self.assertEqual(self.feed(code=1).start(), 'as before')
        self.assertEqual(self.feed(has_end=True).start(), 'as before')
        self.assertEqual(self.feed(source=lambda: None).start(), 'as before')
        self.assertEqual(len(self.runs), 1)
        ends = {'http://h/m.m3u8': '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv/a.m3u8\n', 'http://h/v/a.m3u8': '#EXTM3U\n#EXTINF:4,\na.ts\n#EXT-X-ENDLIST\n'}
        self.assertTrue(self.st.has_end('http://h/m.m3u8', read=ends.get))
        self.assertFalse(self.st.has_end('http://h/x.m3u8', read=lambda url: '#EXTM3U\n#EXTINF:4,\na.ts\n'))


class StreamedCast(unittest.TestCase):
    """A streamed show or movie is a Matroska file the TV cannot read (build 148: loaded 240 s, never played); the same picture remuxed into an MP4 played in 2 s."""
    def setUp(self):
        import airplay_convert
        self.c = airplay_convert

    def test_matroska_avi_and_ts_are_converted_and_mp4_and_mov_are_not(self):
        mkv = bytes.fromhex('1a45dfa3') + b'\x9f' * 12
        mp4 = b'\x00\x00\x00\x20ftypisom' + b'\x00' * 4
        self.assertTrue(self.c.needs_convert('x', read=lambda s: mkv))
        self.assertFalse(self.c.needs_convert('x', read=lambda s: mp4))
        self.assertFalse(self.c.needs_convert('x', read=lambda s: b'\x00\x00\x00\x08wide' + b'\x00' * 4))
        self.assertTrue(self.c.needs_convert('x', read=lambda s: b'RIFF\x00\x00\x00\x00AVI LIST'))
        self.assertFalse(self.c.needs_convert('x', read=lambda s: b''))      # unreadable: sent as it was before
        self.assertFalse(self.c.needs_convert('x', read=lambda s: b'#EXTM3U\n#EXT-X-VERSION:3'))   # an HLS playlist is a live stream: never remuxed

    def test_picture_is_copied_when_the_tv_reads_it_and_hevc_gets_the_hvc1_tag(self):
        streams = lambda v, a: {'streams': [{'kind': 'video', 'codec': v}, {'kind': 'audio', 'codec': a}, {'kind': 'subtitle', 'codec': 'ass'}]}
        args, says, ok = self.c.plan(streams('hevc', 'aac'))
        self.assertTrue(ok)
        self.assertEqual(args[:10], ['-map', '0:v:0', '-c:v', 'copy', '-tag:v', 'hvc1', '-map', '0:a:0', '-c:a', 'copy'])
        args, _, _ = self.c.plan(streams('h264', 'dts'))
        self.assertIn('copy', args[args.index('-c:v') + 1])
        self.assertNotIn('-tag:v', args)
        self.assertEqual(args[args.index('-c:a') + 1], 'aac')             # DTS, AC3, TrueHD: made into stereo AAC
        args, _, _ = self.c.plan(streams('av1', 'aac'))
        self.assertEqual(args[args.index('-c:v') + 1], 'libx264')        # a picture the TV cannot decode is encoded
        self.assertFalse(self.c.plan({'streams': [{'kind': 'audio', 'codec': 'aac'}]})[2])

    def test_every_text_subtitle_track_is_kept_and_english_is_the_only_default(self):
        info = {'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'aac'}]}
        args, _, _ = self.c.plan(info)
        self.assertIn('0:s?', args)
        self.assertEqual(args[args.index('-c:s') + 1], 'mov_text')
        self.assertEqual(args[-4:], ['-disposition:s', '0', '-disposition:s:m:language:eng', 'default'])
        args, _, _ = self.c.plan(dict(info, streams=info['streams'] + [{'kind': 'subtitle', 'codec': 'hdmv_pgs_subtitle', 'index': 3}, {'kind': 'subtitle', 'codec': 'ass', 'index': 4}]), subs='text')
        self.assertIn('0:4', args)
        self.assertNotIn('0:3', args)      # a picture-based track cannot become text

    def test_a_file_without_english_gets_one_from_the_subtitle_source_or_says_why_not(self):
        import os
        c = self.c.Converter('x', 'ffmpeg-not-used', english=lambda: 'no key')
        try:
            c._add_english(os.path.join(c.folder, 'video.mp4'))
            self.assertEqual(c.english_state, 'no key')
            c.english = lambda: None
            c._add_english('x')
            self.assertEqual(c.english_state, 'none found')
            c.english = None
            c._add_english('x')
            self.assertEqual(c.english_state, 'none found')
        finally:
            c.stop()

    def test_the_play_on_tv_start_routes_relay_and_file_through_the_converter(self):
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/playontv_ui.py').read_text(encoding='utf8')
        self.assertIn("if kind in ('relay', 'file'):", text)
        self.assertIn("kind='convert'", text)
        self.assertIn('Preparing for your TV', text)


    def test_the_real_ffmpeg_refusal_of_a_picture_subtitle_is_recognised(self):
        said = 'y only possible from text to text or bitmap to bitmap'      # the cut tail of ffmpeg's message in the PC log (Ted, 2026-12-14)
        self.assertTrue(self.c.refused_subtitles(said))
        self.assertTrue(self.c.refused_subtitles('Subtitle codec 94213 is not supported'))
        self.assertFalse(self.c.refused_subtitles('Connection reset by peer'))

    def test_a_refused_subtitle_track_retries_with_text_then_with_none_and_still_sends(self):
        import os
        c = self.c.Converter('x', 'ffmpeg-not-used', info={'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'aac'}]}, english=lambda: None)
        runs = []
        try:
            def fake_run(args, out):
                runs.append(args)
                if len(runs) < 3:
                    c.refused = True
                    return False
                open(out, 'wb').write(b'x' * 2000)
                return True
            c._run = fake_run
            c.facts = lambda: {'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'aac'}, {'kind': 'subtitle', 'codec': 'subrip', 'index': 2}]}
            c._report = lambda out: ['eng']
            self.assertTrue(c.prepare().endswith('video.mp4'))
            self.assertEqual(len(runs), 3)
            self.assertIn('0:s?', runs[0])
            self.assertIn('0:2', runs[1])
            self.assertNotIn('-c:s', runs[2])      # the last try carries the picture and sound only
        finally:
            c.stop()

    def test_a_jump_far_ahead_starts_a_run_there_and_made_pieces_stay(self):
        """Owner 2026-12-18: 'if I seek it it needs to just load to that point' (the iPhone makes the piece asked for; the PC made them in order from the start)."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import threading
        from unittest import mock
        import airplay_stream as st
        text = st.exact_playlist(3001.5, 4, '.ts')
        self.assertIn('#EXT-X-PLAYLIST-TYPE:VOD', text)
        self.assertIn('seg00750.ts', text)
        self.assertNotIn('seg00751.ts', text)
        self.assertIn('#EXTINF:1.500,\nseg00750.ts', text)
        line = st.command('ffmpeg', 'src', ['-c:v', 'h264_qsv'], 'out', 'ts', 4, 50)
        self.assertEqual(line[line.index('-ss') + 1], '200')
        self.assertLess(line.index('-ss'), line.index('-i'))
        self.assertEqual(line[line.index('-output_ts_offset') + 1], '200')
        self.assertEqual(line[line.index('-start_number') + 1], '50')
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'index.m3u8').write_text('#EXTM3U\n#EXTINF:4.0,\nseg00000.ts\n#EXTINF:4.0,\nseg00001.ts\n', encoding='utf-8')

            class Running:
                returncode = None

                def poll(self):
                    return None

                def kill(self):
                    self.returncode = -9

                def wait(self, seconds):
                    return -9
            started = []
            c = st.StreamConverter.__new__(st.StreamConverter)
            c.folder, c.ffmpeg, c.source, c.args, c.kind, c.segment = folder, 'ffmpeg', 'src', ['-c:v', 'h264_qsv'], 'ts', 4
            c.run_from, c.done, c.lock, c.cancelled, c.seekable, c.process = 0, set(), threading.Lock(), threading.Event(), True, Running()
            c.waits, c.waiting, c.tickets, c.last_asked = threading.Lock(), {}, 0, 0.0
            c.log = lambda text: None
            with mock.patch.object(st.subprocess, 'Popen', lambda line, **kw: started.append(line) or Running()):
                self.assertTrue(c.piece_ready('seg00001.ts', timeout=0.3))          # made: no new run
                self.assertTrue(c.piece_ready('seg00004.ts', timeout=0.3) is False)  # near the run: waited for, no new run
                self.assertEqual(started, [])
                self.assertFalse(c.piece_ready('seg00050.ts', timeout=1.0))         # far ahead: a run from piece 50
                self.assertEqual(len(started), 1)
                self.assertEqual(started[0][started[0].index('-start_number') + 1], '50')
                self.assertEqual(c.run_from, 50)
                Path(folder, 'index.m3u8').write_text('#EXTM3U\n#EXTINF:4.0,\nseg00050.ts\n', encoding='utf-8')
                self.assertTrue(c.piece_ready('seg00001.ts', timeout=0.3))          # made in the first run: still served, no new run
                self.assertEqual(len(started), 1)
                self.assertFalse(c.piece_ready('seg00020.ts', timeout=1.0))         # behind this run and never made: a run from 20
                self.assertEqual(started[-1][started[-1].index('-start_number') + 1], '20')

    def broken(self, folder, code, words, made=3, total=60, start=0):
        """A converter whose run ended after `made` pieces with these words of ffmpeg. Returns (it, the runs started since, its log)."""
        import io
        import threading
        import airplay_stream as st
        started, said = [], []

        class Ended:
            returncode = code

            def __init__(self):
                self.stderr = io.BytesIO(words.encode())

            def poll(self):
                return code
        c = st.StreamConverter.__new__(st.StreamConverter)
        c.folder, c.ffmpeg, c.source, c.args, c.kind, c.segment = folder, 'ffmpeg', 'https://h/f.mkv', ['-c:v', 'h264_qsv'], 'ts', 4
        c.run_from, c.done, c.lock, c.cancelled, c.seekable, c.process, c.total = start, set(), threading.Lock(), threading.Event(), True, Ended(), total
        c.waits, c.waiting, c.tickets, c.last_asked = threading.Lock(), {}, 0, 0.0
        c.log = said.append
        Path(folder, 'index.m3u8').write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\nseg%05d.ts\n' % n for n in range(start, start + made)), encoding='utf-8')
        self.addCleanup(c.cancelled.set)
        patch = mock.patch.object(st.subprocess, 'Popen', lambda line, **kw: started.append(line) or Ended())
        patch.start()
        self.addCleanup(patch.stop)
        return c, started, said

    def test_a_film_whose_source_breaks_off_goes_on_with_the_piece_the_tv_waits_for(self):
        """ffmpeg ends with code 0 when its connection breaks: the TV waited 180 s for a piece that nobody made and stopped."""
        import airplay_stream as st
        for code in (0, 1):
            with tempfile.TemporaryDirectory() as folder:
                c, started, said = self.broken(folder, code, 'Stream ends prematurely at 6029312, should be 47345426 https://h/secret')
                began = time.monotonic()
                with mock.patch.object(st, 'PAUSE', 1.5):
                    self.assertFalse(c.piece_ready('seg00003.ts', timeout=20))      # none of these runs brings anything: given up after two, not after the whole wait
                self.assertTrue(1.5 < time.monotonic() - began < 8)
                self.assertEqual([line[line.index('-start_number') + 1] for line in started], ['3'] * st.TRIES)
                self.assertTrue(c.broke_off)      # the page says so, and not that the TV could not play it
                c._spawn(3)
                self.assertFalse(c.broke_off)
                self.assertNotIn('secret', ' '.join(said))
                self.assertFalse(c.piece_ready('seg00060.ts', timeout=2))       # past the end of the film: nothing is started

    def test_a_server_that_refuses_is_left_alone(self):
        for words in ('[https @ 0] HTTP error 429 Too Many Requests', 'Server returned 403 Forbidden (access denied)'):
            with tempfile.TemporaryDirectory() as folder:
                c, started, said = self.broken(folder, 1, words)
                self.assertFalse(c.piece_ready('seg00003.ts', timeout=5))
                self.assertEqual(started, [])

    def test_a_run_that_brought_a_minute_counts_anew(self):
        import airplay_stream as st
        with tempfile.TemporaryDirectory() as folder:
            c, started, said = self.broken(folder, 0, '', made=20)
            c.tries = st.TRIES
            self.assertTrue(c.go_on(20))
            self.assertEqual((len(started), c.tries), (1, 1))

    def test_only_a_film_from_the_web_is_opened_again(self):
        import airplay_stream as st
        line = st.command('ffmpeg', 'https://h/f.mkv', ['-c:v', 'copy'], 'out', 'ts')
        self.assertLess(line.index('-reconnect'), line.index('-i'))
        self.assertNotIn('-reconnect_on_http_error', line)      # a refusal is not asked again
        self.assertNotIn('-reconnect', st.command('ffmpeg', 'C:/films/f.mkv', ['-c:v', 'copy'], 'out', 'ts'))
        self.assertNotIn('-rw_timeout', st.command('ffmpeg', 'C:/films/f.mkv', ['-c:v', 'copy'], 'out', 'ts'))

    def test_quick_skips_make_one_run_at_the_last_place(self):
        """PC 2026-12-23, 18:34:57: six places waited for at once, each started the run again five times a second; the picture hung until Stop."""
        import threading
        from unittest import mock
        import airplay_stream as st
        with tempfile.TemporaryDirectory() as folder:
            started = []

            class Clock(object):
                """Made-up seconds: they pass only when every thread sleeps, and one thread runs at a time, so a busy PC changes nothing."""
                def __init__(self, threads):
                    self.now, self.running, self.turn, self.waits, self.count = 0.0, threads, threading.Condition(), {}, 0

                def monotonic(self):
                    return self.now

                def later(self, seconds, act):
                    self.count += 1
                    self.waits[(self.now + seconds, self.count)] = act

                def sleep(self, seconds):
                    with self.turn:
                        up = []
                        self.later(seconds, lambda: up.append(1))
                        self.rest()
                        self.turn.wait_for(lambda: up, 30)

                def rest(self):
                    self.running -= 1
                    while self.running == 0 and self.waits:
                        first = min(self.waits)
                        self.now, act = first[0], self.waits.pop(first)
                        self.running += act() is None      # a sleeper goes on; a run that made its pieces is no thread
                    self.turn.notify_all()

            wanted = (11, 14, 16, 19, 24, 29)
            clock = Clock(len(wanted))

            class Run(object):
                returncode = None

                def __init__(self, line=()):
                    self.first = int(line[line.index('-start_number') + 1]) if '-start_number' in line else 0
                    if line:
                        started.append(self.first)
                        clock.later(0.5, self.make)

                def make(self):
                    if self.returncode is None:
                        Path(folder, 'index.m3u8').write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\nseg%05d.ts\n' % n for n in range(self.first, self.first + 3)), encoding='utf-8')
                    return True

                def poll(self):
                    return self.returncode

                def kill(self):
                    self.returncode = 1

                def wait(self, seconds):
                    return 1
            c = st.StreamConverter('src', 'ffmpeg', folder=folder)
            c.args, c.kind, c.segment, c.run_from, c.done, c.lock, c.seekable, c.process = ['-c:v', 'h264_qsv'], 'ts', 4, 0, set(), threading.Lock(), True, Run()
            answers = {}
            left = {11, 14}                      # the TV closed these two requests again

            def ask(order, n):
                clock.sleep(0.1 * order + 0.01)
                answers[n] = c.piece_ready('seg%05d.ts' % n, timeout=8, gone=lambda: n in left), clock.now
                with clock.turn:
                    clock.rest()
            with mock.patch.object(st.subprocess, 'Popen', lambda line, **kw: Run(line)), mock.patch.object(st, 'TURN', 1.0), mock.patch.object(st, 'time', clock):
                threads = [threading.Thread(target=ask, args=(order, n), daemon=True) for order, n in enumerate(wanted)]
                [thread.start() for thread in threads]
                [thread.join(30) for thread in threads]
            self.assertEqual(sorted(answers), sorted(wanted))
            self.assertTrue(answers[29][0] and all(answers[29][1] < answers[n][1] for n in (16, 19, 24)))      # the newest place comes first
            answers = {n: made for n, (made, _) in answers.items()}
            self.assertEqual((answers[11], answers[14]), (False, False))
            self.assertTrue(answers[24] and answers[19] and answers[16])          # still open: each has its turn, once
            self.assertEqual(started, [29, 24, 19, 16])

    def test_an_encoded_stream_has_4_s_pieces_and_the_tv_gets_the_whole_length(self):
        """PC 2026-12-18: 10.7 s pieces (32 s made before the TV was told), and the TV said LIVE with 20 min of a 50 min episode (no duration given)."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_stream as st
        line = st.command('ffmpeg', 'src', ['-c:v', 'h264_qsv'], 'out', 'ts', st.ENCODED_SEGMENT)
        self.assertEqual(line[line.index('-hls_time') + 1], '4')
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/airplay_stream.py').read_text(encoding='utf-8')
        self.assertIn("args += ['-force_key_frames', 'expr:gte(t,n_forced*%d)' % ENCODED_SEGMENT]", text)
        self.assertIn("args += [FORCED_IDR[want], '1']", text)
        import airplay_stream      # each encoder has its own name for it, and ffmpeg takes a wrong one without a word (an NVIDIA card made 10.4 s pieces in a list that says 4 s)
        self.assertEqual(airplay_stream.FORCED_IDR, {'h264_qsv': '-forced_idr', 'h264_nvenc': '-forced-idr', 'h264_amf': '-forced_idr'})
        ui = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/playontv_ui.py').read_text(encoding='utf-8')
        self.assertIn("facts['duration'] = float(xbmc.Player().getTotalTime() or 0)", ui)
        listed = st.full_length('#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-PLAYLIST-TYPE:EVENT\n#EXTINF:4.0,\nseg00000.ts\n', 3000)
        self.assertIn('#EXT-X-PLAYLIST-TYPE:VOD', listed)
        self.assertTrue(listed.rstrip().endswith('#EXT-X-ENDLIST'))

    def test_an_hdr_picture_made_into_h264_gets_normal_colours(self):
        """PC 2026-12-18: an HDR10 episode encoded to H.264 kept its bt2020/PQ tags; the Apple TV read four pieces and showed no picture."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_convert as c
        import airplay_stream as st
        hdr = {'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'eac3'}], 'hdr': True}
        args, says, ok = c.plan(hdr, subs='none', h264='h264_qsv')
        self.assertTrue(ok)
        self.assertIn(c.QSV_TONEMAP, args)
        self.assertEqual(c.input_args(args), ['-hwaccel', 'qsv', '-hwaccel_output_format', 'qsv'])
        line = st.command('ffmpeg', 'src', args, 'out', 'ts')
        self.assertLess(line.index('-hwaccel'), line.index('-i'))
        self.assertEqual(says, 'encoded picture hevc to H.264 (h264_qsv), HDR colours mapped, sound eac3')
        self.assertEqual([x[x.index('-global_quality') + 1] for x in (args, c.video_args('h264_qsv'))], ['18', '18'])      # 23 took the fine detail (Sir, 2027-01-01: "this gotta be 720")
        args, _, _ = c.plan(hdr, subs='none', h264='libx264')
        self.assertIn(c.CPU_TONEMAP, args[args.index('-vf') + 1])
        self.assertEqual(c.input_args(args), [])
        light = st.lighter(args)
        self.assertEqual(light.count('-vf'), 1)
        self.assertTrue(light[light.index('-vf') + 1].endswith("scale=-2:'min(1080,ih)'"))
        sdr = dict(hdr, hdr=False)
        args, says, _ = c.plan(sdr, subs='none', h264='h264_qsv')
        self.assertNotIn(c.QSV_TONEMAP, args)
        self.assertEqual(says, 'encoded picture hevc to H.264 (h264_qsv), sound eac3')
        args, says, _ = c.plan(sdr, subs='none')
        self.assertEqual(says, 'copied picture hevc, sound eac3')

    def test_an_hdr_film_in_av1_or_vp9_gets_normal_colours_too(self):
        """Seen with made-up clips, 2026-12-31: only HEVC was mapped; an AV1 or VP9 film became an H.264 picture that still said bt2020/PQ, which an Apple TV did not show (2026-12-18)."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_convert as c
        import airplay_stream as st
        import airplay_subs as subs
        small = "scale=-2:'min(1080,ih)',"
        for codec in ('av1', 'vp9'):
            film = {'streams': [{'kind': 'video', 'codec': codec}, {'kind': 'audio', 'codec': 'opus'}], 'hdr': True}
            for h264 in (None, 'h264_nvenc', 'h264_qsv', 'libx264'):
                args, says, ok = c.plan(film, subs='none', h264=h264)
                self.assertTrue(ok)
                chain = args[args.index('-vf') + 1]
                self.assertTrue(chain.startswith(small + 'zscale=t=linear'), chain)      # 1080 lines first: 4K is twice as fast so
                self.assertIn('zscale=t=bt709:m=bt709:r=tv,format=yuv420p', chain)
                self.assertEqual((args[args.index('-c:v') + 1], says, c.input_args(args)), ('libx264', 'encoded picture %s, HDR colours mapped, sound opus' % codec, []))
                light = st.lighter(args)
                self.assertEqual((light.count('-vf'), light[light.index('-vf') + 1], light[light.index('-preset') + 1]), (1, chain, 'ultrafast'))      # made small once
                self.assertEqual(subs.drawn(light, 'a.srt')[light.index('-vf') + 1], chain + ',subtitles=a.srt')
            plain = ['-map', '0:v:0', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-map', '0:a:0', '-c:a', 'aac', '-b:a', '192k', '-ac', '2']
            self.assertEqual(c.plan(dict(film, hdr=False), subs='none')[:2], (plain, 'encoded picture %s, sound opus' % codec))      # no HDR: as it always was
            self.assertEqual(c.plan(film, subs='none', colours=False)[:2], (plain, 'encoded picture %s, sound opus' % codec))      # this PC is too slow for it

    def test_colours_that_are_too_slow_are_left_as_they_were(self):
        """4K AV1 in HDR on a Ryzen 7: 1.45x without the mapping, 1.08x with it (2026-12-31). Under 1.15x the whole film would be made before the TV starts."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_convert as c
        import airplay_prewarm
        import airplay_stream as st
        import cast_space

        def made(codec, speeds, lines=None, card=False):
            """The pictures' options of each run. speeds: how fast each run is; a run makes 8 pieces of 4 s."""
            clock, runs, whole = [0.0], [], []
            del asked[:]
            with tempfile.TemporaryDirectory() as folder:
                maker = st.StreamConverter('film', 'ffmpeg', info={'streams': [{'kind': 'video', 'codec': codec}, {'kind': 'audio', 'codec': 'aac'}], 'hdr': True, 'duration': 4000.0}, folder=folder)
                maker.kind, maker.lines = 'ts', lines

                def spawn(start, skip=0.0):
                    runs.append(list(maker.args))
                    Path(folder, 'seg00000.ts').write_bytes(b'x')
                    maker.began, maker.process = clock[0], types.SimpleNamespace(poll=lambda: None, kill=lambda: None, returncode=None)

                def playlist(_folder):
                    clock[0] += 1.0
                    pieces = min(8, int((clock[0] - maker.began) * speeds[len(runs) - 1] // 4))
                    return '#EXTM3U\n' + '#EXTINF:4.0,\nseg.ts\n' * pieces
                with mock.patch.object(maker, '_spawn', spawn), mock.patch.object(st, 'read_playlist', playlist), mock.patch.object(st.time, 'monotonic', lambda: clock[0]), \
                        mock.patch.object(st.time, 'sleep', lambda seconds: None), mock.patch.object(cast_space, 'full', return_value=False), \
                        mock.patch.object(airplay_prewarm, 'tap_mark', return_value=lambda: None), mock.patch.object(c, 'encoder', return_value='libx264'), \
                        mock.patch.object(c, 'card_reads', side_effect=lambda *a: asked.append(codec) or card), \
                        mock.patch.object(c.Converter, 'start', lambda self: whole.append(1)), mock.patch.object(maker, '_serve', lambda *a, **k: 'address', create=True):
                    try:
                        maker.start()
                    except (AttributeError, OSError):      # the server behind it is not part of this
                        pass
            reads.append([c.input_args(args) == c.CARD_READS for args in runs])
            return ['zscale' in ' '.join(args) for args in runs], bool(whole)
        asked, reads = [], []
        self.assertEqual(made('av1', (1.0, 1.6)), ([True, False], False))      # too slow with the colours: once more without them, as before this
        self.assertEqual(made('av1', (1.0, 1.0)), ([True, False], True))       # too slow without them too: the whole film first, as before
        self.assertEqual(made('vp9', (1.6,)), ([True], False))
        self.assertEqual(made('hevc', (1.0,)), ([True], True))                 # HEVC as it was
        self.assertEqual((asked, reads[-1]), ([], [False]))                    # and no card is asked for it
        self.assertEqual(made('av1', (1.6,), card=True), ([True], False))
        self.assertEqual((asked, reads[-1]), (['av1'], [True]))                # the card reads an AV1 film
        self.assertEqual(made('av1', (1.0, 1.6), card=True), ([True, False], False))
        self.assertEqual((asked, reads[-1]), (['av1'], [True, False]))         # too slow all the same: without the card and the colours

    def test_a_card_is_only_used_when_it_read_one_picture(self):
        import subprocess as sp
        import airplay_convert as c
        import airplay_stream as st
        for code, want in ((0, True), (127, False)):
            with mock.patch.object(c.subprocess, 'run', return_value=types.SimpleNamespace(returncode=code)) as run:
                self.assertIs(c.card_reads('ffmpeg', 'film', ['-x', '1']), want)
            line = run.call_args[0][0]
            self.assertIn('-xerror', line)      # else a card that cannot goes through the whole film
            self.assertLess(line.index('-hwaccel'), line.index('-i'))
            self.assertEqual(line[line.index('-i') - 2:line.index('-i')], ['-x', '1'])
        for broke in (OSError(), sp.TimeoutExpired('ffmpeg', 15)):
            with mock.patch.object(c.subprocess, 'run', side_effect=broke):
                self.assertIs(c.card_reads('ffmpeg', 'film'), False)
        import airplay_subs
        args = ['-map', '0:v:0', '-vf', c.CARD_TONEMAP, '-c:v', 'libx264']
        for made in (args, airplay_subs.drawn(args, 'a.srt')):
            line = st.command('ffmpeg', 'film', made, 'out', 'ts')
            self.assertLess(line.index('-hwaccel'), line.index('-i'))

    def test_an_intel_chip_reads_the_hdr_picture_with_drawn_subtitles_too(self):
        """Iris Xe, 2026-12-31: with the lines drawn in, "-hwaccel qsv" was gone from the command line; ffmpeg ended with nothing written, so the TV got no picture."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_convert as c
        import airplay_stream as st
        import airplay_subs
        hdr = {'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'eac3'}], 'hdr': True}
        args = st.lighter(c.plan(hdr, subs='none', h264='h264_qsv')[0])
        for made in (args, airplay_subs.drawn(args, 'a.srt')):
            line = st.command('ffmpeg', 'film', made, 'out', 'ts')
            self.assertIn('-hwaccel', line)
            self.assertEqual(line[line.index('-hwaccel'):line.index('-i')], ['-hwaccel', 'qsv', '-hwaccel_output_format', 'qsv'])
        for card in ('h264_nvenc', 'h264_amf', 'libx264'):      # their colours are mapped on the processor
            args = st.lighter(c.plan(hdr, subs='none', h264=card)[0])
            self.assertEqual((c.input_args(args), c.input_args(airplay_subs.drawn(args, 'a.srt'))), ([], []))

    def test_an_encoder_that_is_listed_but_does_not_run_is_not_used(self):
        """PC 2026-12-18 (Intel graphics): h264_nvenc is listed by ffmpeg everywhere, was picked, and failed at once."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_convert as c
        from unittest import mock

        class Done:
            def __init__(self, code, out=''):
                self.returncode, self.stdout = code, out

        def fake(args, **kw):
            if '-encoders' in args:
                return Done(0, ' V....D h264_nvenc\n V....D h264_qsv\n V....D h264_amf\n')
            return Done(0 if 'h264_qsv' in args else 1)
        c._ENCODERS.clear()
        with mock.patch.object(c.subprocess, 'run', fake):
            self.assertEqual(c.encoder('ffmpeg-x'), 'h264_qsv')
        c._ENCODERS.clear()
        with mock.patch.object(c.subprocess, 'run', lambda args, **kw: Done(0, ' V....D h264_nvenc\n') if '-encoders' in args else Done(1)):
            self.assertEqual(c.encoder('ffmpeg-y'), 'libx264')
        c._ENCODERS.clear()

    def test_no_background_whole_file_run_while_the_live_remux_is_on(self):
        """PC 2026-12-18: the whole-file run began 12 s into the video, before the tap, and the tap adopted it (4+ min for 1.5 GB)."""
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_prewarm as pw

        class Player:
            def isPlayingVideo(self):
                return True

            def getPlayingFile(self):
                return 'https://example.invalid/video.mkv'

        class Xbmc:
            def Player(self):
                return Player()

            def getInfoLabel(self, name):
                return ''

        class Monitor:
            n = 0

            def waitForAbort(self, seconds):
                self.n += 1
                return self.n > 30

        made, said, ticks = [], [], iter(range(1000))
        pw.run(Xbmc(), None, Monitor(), said.append, lambda source: made.append(source), clock=lambda: next(ticks), skip=lambda: True)
        self.assertEqual(made, [])
        self.assertEqual(said, ['prewarm: not started, the live remux is on (the TV starts from the first segments)'])
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn("kwargs={'skip': live_remux_on}", text)

    def test_the_tvs_buffer_state_is_logged_with_numbers_and_yes_no_only(self):
        """PC 2026-12-18: 'playing' with no picture, and the log had the field names only."""
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/airplay_tvos26.py').read_text(encoding='utf-8')
        scope = {}
        exec(text[text.index('TV_STATE = '):text.index("    return ', '.join(out)") + len("    return ', '.join(out)")], scope)
        said = scope['tv_state']({'readyToPlay': True, 'playbackLikelyToKeepUp': False, 'playbackBufferEmpty': True, 'rate': 1.0, 'position': 12.25,
                                  'loadedTimeRanges': [{'start': 0.0, 'duration': 8.5}], 'item': {'url': 'http://secret/x'}, 'uuid': 'ABC'})
        self.assertEqual(said, 'readyToPlay=yes, playbackLikelyToKeepUp=no, playbackBufferEmpty=yes, rate=1.0, position=12.2, loadedTimeRanges=[8.5+0.0]')
        self.assertNotIn('secret', said)
        self.assertEqual(scope['tv_state']({'item': 'x'}), '')
        self.assertIn("say('tv state: ' + seen)", text)

    def test_the_file_server_logs_how_much_each_request_got(self):
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/airplay_spike.py').read_text(encoding='utf-8')
        self.assertIn("self.note('done %d MB of %d MB in %.1f s, %s'", text)
        self.assertIn("why = 'TV closed it (%s)' % type(error).__name__", text)

    def test_an_apple_tv_is_asked_for_its_pin_before_the_video_is_prepared(self):
        """PC 2026-12-18: the scan's model is pyatv's name ('DeviceModel.AppleTV4KGen3'); the old check wanted 'AppleTV...' and the PIN came after 4.4 min of preparing."""
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/playontv_ui.py').read_text(encoding='utf-8')
        self.assertIn("asks_pin(device.get('model')):", text)
        scope = {}
        exec(text[text.index('PIN_MODELS = '):text.index('return low.startswith(PIN_MODELS)') + len('return low.startswith(PIN_MODELS)')], scope)
        for model in ('DeviceModel.AppleTV4KGen3', 'DeviceModel.AppleTV4KGen2', 'DeviceModel.Gen4K', 'DeviceModel.Gen4', 'DeviceModel.HomePod', 'AppleTV14,1', 'AudioAccessory5,1'):
            self.assertTrue(scope['asks_pin'](model), model)
        for model in ('', None, 'Unknown', 'DeviceModel.Unknown', 'Hisense TV', 'Roku Ultra', 'LG webOS TV'):
            self.assertFalse(scope['asks_pin'](model), model)

    def test_a_third_party_receiver_gets_h264_and_an_apple_tv_keeps_the_copied_picture(self):
        for model, third in (('AppleTV11,1', False), ('DeviceModel.AppleTV4KGen3', False), ('Unknown', False), ('', False), ('HomePod', False), ('Hisense TV', True), ('MFi_AirPlay_Device', True)):
            self.assertEqual(self.c.third_party(model), third, model)
        info = {'streams': [{'kind': 'video', 'codec': 'hevc'}, {'kind': 'audio', 'codec': 'aac'}]}
        args, says, _ = self.c.plan(info, h264='h264_nvenc')
        self.assertEqual(args[args.index('-c:v') + 1], 'h264_nvenc')
        self.assertNotIn('hvc1', args)
        args, _, _ = self.c.plan(info, h264='libx264')
        self.assertIn('libx264', args)
        args, _, _ = self.c.plan(info)
        self.assertEqual(args[args.index('-tag:v') + 1], 'hvc1')
        args, _, _ = self.c.plan({'streams': [{'kind': 'video', 'codec': 'h264'}, {'kind': 'audio', 'codec': 'aac'}]}, h264='libx264')
        self.assertEqual(args[args.index('-c:v') + 1], 'copy')       # H.264 is already what every receiver plays

    def test_a_receiver_that_did_not_play_the_copied_picture_is_remembered_and_gets_h264_next(self):
        import importlib, tempfile
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        ui = importlib.import_module('playontv_ui')
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(ui.wants_h264(tmp, {'id': 'a', 'model': 'Unknown'}))
            ui.remember_h264(tmp, 'a')
            ui.remember_h264(tmp, 'a')
            self.assertTrue(ui.wants_h264(tmp, {'id': 'a', 'model': 'Unknown'}))
            self.assertFalse(ui.wants_h264(tmp, {'id': 'b', 'model': 'AppleTV11,1'}))
            self.assertTrue(ui.wants_h264(tmp, {'id': 'c', 'model': 'Hisense TV'}))
            self.assertEqual(ui._h264_ids(tmp), ['a'])


class BackgroundRemux(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_prewarm as pw
        import airplay_convert as conv
        self.pw, self.conv = pw, conv

    def test_only_a_plain_web_video_is_started_ahead(self):
        e = self.pw.eligible
        self.assertTrue(e('https://cdn.example.com/a/b.mkv?token=1'))
        self.assertFalse(e('http://127.0.0.1:5000/video'))          # the app's own proxies
        self.assertFalse(e('https://x.example/live/ch.m3u8'))
        self.assertFalse(e('https://x.example/v.mkv|User-Agent=a'))
        self.assertFalse(e('https://drive.google.com/x'))
        self.assertFalse(e('smb://nas/film.mkv'))
        self.assertFalse(e(None))

    def test_the_disk_must_have_room(self):
        g = 1024 ** 3
        self.assertTrue(self.pw.room(2 * g, 50 * g))
        self.assertFalse(self.pw.room(40 * g, 45 * g))
        self.assertFalse(self.pw.room(70 * g, 500 * g))
        self.assertTrue(self.pw.room(None, 30 * g))
        self.assertFalse(self.pw.room(None, 5 * g))

    def test_a_run_writes_its_state_and_a_tap_adopts_it_when_done_or_alive(self):
        import tempfile, time as t, os
        with tempfile.TemporaryDirectory() as root:
            folder = self.pw.folder_for('https://x.example/a.mkv', root)
            self.assertIsNone(self.pw.existing('https://x.example/a.mkv', root))
            self.pw.write_state(folder, status='running')
            self.assertEqual(self.pw.existing('https://x.example/a.mkv', root), folder)
            state = self.pw.read_state(folder)
            state['beat'] = t.time() - 60
            open(os.path.join(folder, 'state.json'), 'w').write(__import__('json').dumps(state))
            self.assertIsNone(self.pw.existing('https://x.example/a.mkv', root))      # a run that went quiet is not waited for
            open(os.path.join(folder, 'video.mp4'), 'wb').write(b'x')
            self.pw.write_state(folder, status='done')
            self.assertEqual(self.pw.existing('https://x.example/a.mkv', root), folder)

    def test_the_tap_waits_for_the_background_file_and_cancel_ends_the_wait(self):
        import tempfile, threading, time as t, os
        with tempfile.TemporaryDirectory() as folder:
            self.pw.write_state(folder, status='running')
            c = self.conv.Converter('x', 'ffmpeg-not-used', adopt=folder)

            def finish():
                t.sleep(0.6)
                open(os.path.join(folder, 'video.mp4'), 'wb').write(b'x' * 2000)
                self.pw.write_state(folder, status='done', says='copied picture hevc', subtitles=2, english='in the file')
            threading.Thread(target=finish).start()
            began = t.monotonic()
            self.assertEqual(c._wait_prepared(), os.path.join(folder, 'video.mp4'))
            self.assertLess(t.monotonic() - began, 5)
            self.assertTrue(self.pw.claimed(folder))
            self.assertEqual((c.subtitle_count, c.english_state), (2, 'in the file'))
        with tempfile.TemporaryDirectory() as folder:
            self.pw.write_state(folder, status='running')
            c = self.conv.Converter('x', 'ffmpeg-not-used', adopt=folder)
            threading.Timer(0.5, c.cancelled.set).start()
            self.assertIsNone(c._wait_prepared())       # Cancel works while the file is still being made
            c.stop()
            self.assertTrue(os.path.isdir(folder))      # and the run's folder stays for the next tap
            self.assertFalse(self.pw.claimed(folder))

    def test_a_failed_background_run_falls_back_to_making_the_file_now(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            self.pw.write_state(folder, status='failed')
            c = self.conv.Converter('x', 'ffmpeg-not-used', adopt=folder, info={'streams': []})
            self.assertIsNone(c._wait_prepared())      # no picture to make: the normal path says so
            self.assertIsNone(c.adopt)
            c.stop()

    def test_the_service_run_starts_once_per_steady_video_and_drops_an_unclaimed_run(self):
        import tempfile, time as t, os
        pw = self.pw
        with tempfile.TemporaryDirectory() as root:
            pw.ROOT = root
            pw.STEADY, pw.GRACE = 0.0, 0.0
            made = []

            class Conv(object):
                says, subtitle_count, english_state, process = 'x', 0, 'in the file', None
                cancelled = type('E', (), {'set': lambda s: None})()

                def prepare(self_):
                    out = os.path.join(self_.folder, 'video.mp4')
                    open(out, 'wb').write(b'x' * 10)
                    return out

            def make(source):
                def build(folder):
                    c = Conv()
                    c.folder = folder
                    made.append(source)
                    return c
                return build
            state = {'file': 'https://cdn.example.com/a.mkv'}
            player = type('P', (), {'isPlayingVideo': lambda s: bool(state['file']), 'getPlayingFile': lambda s: state['file']})()
            xbmc = type('X', (), {'Player': lambda s: player})()
            ticks = [0]

            class Mon(object):
                def waitForAbort(self_, t_):
                    ticks[0] += 1
                    if ticks[0] == 4:
                        state['file'] = None
                    return ticks[0] > 7
            import airplay_relay
            old = airplay_relay.upstream_head
            airplay_relay.upstream_head = lambda *a, **k: (10 * 1024 ** 2, None)
            logs = []
            try:
                pw.run(xbmc, None, Mon(), logs.append, make, clock=lambda: float(ticks[0]))
            finally:
                airplay_relay.upstream_head = old
            self.assertEqual(made, ['https://cdn.example.com/a.mkv'])
            self.assertTrue(any('started' in x for x in logs))
            self.assertTrue(any('dropped' in x for x in logs))
            self.assertFalse(os.path.isdir(pw.folder_for('https://cdn.example.com/a.mkv', root)))


class SportsPrefetchGate(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_a_search_runs_only_when_sports_is_open_and_nothing_else_is_busy(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('sports_prefetch_t', self.ROOT / 'migration/windows/service.kodi.windows.bootstrap/sports_prefetch.py')
        sp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sp)
        self.assertFalse(sp.blocked(False, '', True, False, True))        # Sports open, idle mouse, no video: go
        self.assertTrue(sp.blocked(True, '', True, False, True))          # a video plays
        self.assertTrue(sp.blocked(False, '', False, False, True))        # no Sports page is open
        self.assertTrue(sp.blocked(False, '1', True, False, True))        # a one-league search owns the engine
        self.assertTrue(sp.blocked(False, '', True, True, True))          # a dialog is up
        self.assertTrue(sp.blocked(False, '', True, False, False))        # the mouse moved in the last 5 s

    def test_the_search_also_runs_while_home_is_shown(self):
        """Owner 2026-12-18 ('everything fixed including the finding sources'): with the search only while Sports was open, the opened game was rarely done."""
        text = (self.ROOT / 'migration/windows/service.kodi.windows.bootstrap/sports_prefetch.py').read_text(encoding='utf8')
        self.assertIn("return bool(sports_presence.is_open(home) or xbmc.getCondVisibility('Window.IsActive(home) + !Skin.HasSetting(Portrait.TabOff.sports)'))", text)
        self.assertIn("blocked(xbmc.Player().isPlayingVideo(), home.getProperty(CREW_ONLY), where(),", text)
        self.assertNotIn('not sports_presence.is_open(home)', text)          # neither loop pauses just because Sports is closed
        self.assertEqual(text.count('not where()'), 3)

    def test_the_windows_service_starts_the_prefetch_and_does_not_use_the_phones_fps_check(self):
        text = (self.ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf8')
        self.assertIn('sports_prefetch.run', text)
        self.assertNotIn('System.FPS', (self.ROOT / 'migration/windows/service.kodi.windows.bootstrap/sports_prefetch.py').read_text(encoding='utf8').split('"""')[2])


class RelayRoom(unittest.TestCase):
    def reads(self, loose):
        """A TV reads forward and fetches small pieces 24 MB behind all the time and 64 MB behind now and then, as in Sir's two-hour film (here 1 KB stands for 1 MB).
        Returns how often each block was read from the source."""
        import threading
        size, count = 800 * 1024, {}

        def fetch(start, end):
            count[start // 8192] = count.get(start // 8192, 0) + 1
            return b'x' * (end - start + 1)
        cache = relay.BlockCache(fetch, size, block=8192, pin=32 * 1024, loose=loose)

        def quiet():      # the threads that read ahead are done, so the order is the same in every run
            for thread in [x for x in threading.enumerate() if x not in before]:
                thread.join(10)
        before = threading.enumerate()
        for at in range(0, size - 40 * 1024, 8192):
            self.assertEqual(sum(len(x) for x in cache.read(at, at + 8191)), 8192)
            quiet()
            for behind, every in ((24 * 1024, 1), (64 * 1024, 10)):
                if at >= behind and at // 8192 % every == 0:
                    self.assertEqual(sum(len(x) for x in cache.read(at - behind, at - behind + 99)), 100)
                    quiet()
        return count

    def test_small_reads_far_behind_the_picture_find_their_block_still_there(self):
        count = self.reads(relay.LOOSE_BLOCKS)
        self.assertEqual({n: c for n, c in count.items() if c > 1}, {})      # every block is read from the source once
        self.assertGreater(sum(c - 1 for c in self.reads(8).values()), 50)   # with the old room the same reads fetched most blocks again


class PlayOver(unittest.TestCase):
    def test_a_short_playing_between_two_looks_is_enough(self):
        """2026-12-31: "playing" at +28.1 s, "loading" at +28.5 s; the film was ended after 240 s although the TV had taken 146 MB."""
        active = {}
        for state, now in (('loading', 0.0), ('playing', 11.6), ('loading', 12.0)):
            tv26.track(active, state, now)
            active['state'] = state
        self.assertIsNone(tv26.play_over(active, 241))
        self.assertIsNone(tv26.play_over(active, 7200))
        active['state'] = 'stopped'
        self.assertEqual(tv26.play_over(active, 7201), 'the TV reports stopped')

    def test_a_tv_that_never_plays_is_given_up(self):
        self.assertIsNone(tv26.play_over({'state': 'loading'}, 239))
        self.assertIn('never reported playing', tv26.play_over({'state': 'loading'}, 241))
        self.assertIsNone(tv26.play_over({'state': 'stopped'}, 2))      # the end of the film before
        self.assertIsNotNone(tv26.play_over({'state': 'stopped'}, 4))

    def test_a_new_send_starts_without_it(self):
        tv26.ACTIVE['played'] = True
        tv26.reset()
        self.assertFalse(tv26.ACTIVE['played'])


class TvWords(unittest.TestCase):
    def test_the_log_keeps_what_the_tv_says_but_no_links_ids_or_titles(self):
        say = tv26.event_words
        self.assertEqual(say({'type': 'playbackState', 'name': 'playing', 'item': {'uuid': '35CD0FA2'}, 'params': {'rate': 1, 'readyToPlay': True, 'playbackLikelyToKeepUp': False, 'url': 'http://10.0.0.1/secret/video.mp4'}}),
                         'playbackState playing rate=1 readyToPlay=True playbackLikelyToKeepUp=False')
        self.assertEqual(say({'type': 'notification', 'name': 'playbackLikelyToKeepUp', 'value': True, 'itemCurrent': {'uuid': 'x'}}), 'notification playbackLikelyToKeepUp value=True')
        self.assertEqual(say({'type': 'playbackState', 'params': {'playbackState': 'loading'}}), 'playbackState playbackState=loading')
        self.assertEqual(say({'type': 'notification', 'name': 'http://10.0.0.1/secret', 'value': 'Some Film', 'reason': 'Some Film 1963'}), 'notification')
        self.assertIsNone(say({'request': {'url': 'http://x'}}))
        self.assertEqual(say({'type': 'sendMediaRemoteCommand', 'params': {'mediaRemoteCommand': 'pause', 'code': 1, 'link': 'http://10.0.0.1/x', 'options': {}}}),
                         'sendMediaRemoteCommand type=sendMediaRemoteCommand code=1 link: str mediaRemoteCommand=pause options: dict')
        self.assertIsNone(say(None))


class TakenClock(unittest.TestCase):
    """2026-12-31: the TV said "playing", 0.8 s later "loading", and took the film for 31 minutes; the page stood at 0:00 and the PC kept 0:04."""

    def run_clock(self, steps, need=100, clock=None):
        """steps: (seconds, state, bytes taken in them, the TV's own position). Returns the last second shown."""
        clock, now, taken, shown = clock or relay.TakenClock(), 0.0, 0, None
        for seconds, state, got, position in steps:
            now, taken = now + seconds, taken + got
            shown = clock.second(position, state, now, {'bytes': taken, 'need': need, 'length': 6800})
        return shown, clock

    def test_the_film_runs_while_the_tv_takes_it_although_it_says_loading(self):
        shown, clock = self.run_clock([(50, 'loading', 1500, None), (1, 'playing', 0, 0.0)] + [(1, 'loading', 110, 0.8)] * 1800)
        self.assertTrue(clock.runs)
        self.assertAlmostEqual(shown, 1800, delta=5)

    def test_a_tv_that_waits_for_the_source_stands_still(self):
        start = [(50, 'loading', 1000, None), (1, 'playing', 0, 0.0)]
        shown, clock = self.run_clock(start + [(1, 'loading', 0, 0.8)] * 600)
        self.assertLess(shown, 12)      # the ten seconds it had taken, no more
        shown, clock = self.run_clock(start + [(1, 'loading', 50, 0.8)] * 600)
        self.assertAlmostEqual(shown, 310, delta=8)      # half of what the film needs came

    def test_a_short_loading_changes_nothing(self):
        shown, clock = self.run_clock([(3, 'loading', 9000, None), (1, 'playing', 0, 0.0), (1, 'loading', 100, 1.0), (1, 'loading', 100, 1.0), (1, 'playing', 100, 1.5), (1, 'playing', 100, 2.5)])
        self.assertEqual((shown, clock.runs), (2.5, False))

    def test_it_goes_on_from_there_when_the_tv_says_playing_again(self):
        steps = [(3, 'loading', 9000, None), (1, 'playing', 0, 0.0)] + [(1, 'loading', 100, 0.8)] * 60
        before, clock = self.run_clock(steps)
        after, clock = self.run_clock(steps + [(1, 'playing', 100, 1.8), (1, 'playing', 100, 2.8)])
        self.assertAlmostEqual(after, before + 2, delta=0.1)
        self.assertFalse(clock.runs)

    def test_a_place_the_tv_names_counts_and_a_new_start_begins_anew(self):
        steps = [(3, 'loading', 9000, None), (1, 'playing', 0, 0.0)] + [(1, 'loading', 100, 0.8)] * 60
        self.assertEqual(self.run_clock(steps + [(1, 'playing', 100, 900.0)])[0], 900.0)
        self.assertEqual(self.run_clock(steps + [(1, 'loading', 100, None), (1, 'playing', 0, 30.0)])[0], 30.0)

    def test_without_the_films_length_nothing_is_guessed(self):
        self.assertEqual(self.run_clock([(1, 'playing', 0, 0.0)] + [(1, 'loading', 100, 0.8)] * 60, need=0)[0], 0.8)


class RelayFlow(unittest.TestCase):
    """2026-12-31, web film of 3.5 GB: the server gave 0.33 MB per second and connection. The TV waited 24 s for the first block of 8 MB and 26 s for the one with the film's index."""
    SIZE, BLOCK = 200 * 1024, 8192

    def setUp(self):
        import threading
        self.data = bytes(i * 7 % 251 for i in range(self.SIZE))
        self.asked, self.gates, self.lock = [], {}, threading.Lock()
        self.after = 0      # so many bytes of each fetch come before its gate

    def gate(self, start):
        import threading
        with self.lock:
            return self.gates.setdefault(start, threading.Event())

    def stream(self, start, end):
        """A fetch that gives its first bytes and then waits until the test lets the rest through."""
        self.asked.append((start, end))
        yield self.data[start:min(start + self.after, end + 1)]
        if start + self.after <= end:
            self.assertTrue(self.gate(start).wait(10))
            yield self.data[start + self.after:end + 1]

    def cache(self, **more):
        return relay.BlockCache(None, self.SIZE, block=self.BLOCK, pin=self.BLOCK, stream=more.pop('stream', self.stream), **more)

    def free(self):
        import collections
        import threading
        opened = threading.Event()
        opened.set()
        with self.lock:
            for gate in self.gates.values():
                gate.set()
            self.gates = collections.defaultdict(lambda: opened, self.gates)
        self.gate = lambda start: opened

    def test_the_first_bytes_go_out_while_the_block_still_arrives(self):
        self.after = 100
        read = self.cache().read(0, self.SIZE - 1)
        self.assertEqual(next(read), self.data[:100])
        self.assertEqual(self.asked, [(0, 8191)])      # and nothing else takes the line away yet
        self.free()
        self.assertEqual(b''.join(read), self.data[100:])

    def test_a_block_the_tv_waits_for_comes_over_several_connections(self):
        """The index of a long film: 4.5 MB over one slow connection took 12 s."""
        import time
        self.after = 100
        cache = self.cache()
        cache.step = 1024
        at = 24 * self.BLOCK
        read = cache.read(at, self.SIZE - 1)
        self.assertEqual(next(read), self.data[at:at + 100])
        until = time.monotonic() + 5
        while len(self.asked) < relay.HANDS and time.monotonic() < until:
            time.sleep(0.01)
        time.sleep(0.1)
        self.assertEqual(sorted(self.asked), [(at + n * 1024, at + n * 1024 + 1023) for n in range(relay.HANDS)])
        self.free()
        self.assertEqual(b''.join(read), self.data[at + 100:])
        self.assertEqual(len(self.asked), 8)      # each segment once
        self.assertEqual(cache.block_bytes(24), self.data[at:])

    def test_never_more_than_four_connections_and_the_tv_goes_first(self):
        import threading
        import time
        busy, most, lock, slow = [0], [0], threading.Lock(), [0.002]

        def stream(start, end):
            with lock:
                busy[0] += 1
                most[0] = max(most[0], busy[0])
                self.asked.append((start, end))
            try:
                for at in range(start, end + 1, 256):
                    time.sleep(slow[0])
                    yield self.data[at:min(at + 256, end + 1)]
            finally:
                with lock:
                    busy[0] -= 1
        cache = self.cache(stream=stream)
        cache.step = 1024
        warm = threading.Thread(target=cache.warm)
        warm.start()
        self.assertEqual(b''.join(cache.read(0, self.SIZE - 1)), self.data)
        warm.join(10)
        self.assertEqual((most[0], busy[0], cache.lines.free, cache.lines.leaving), (relay.LINES, 0, relay.LINES, 0))
        cache, slow[0] = self.cache(stream=stream), 0.05      # a whole block takes 1.6 s now
        for number in (3, 4, 5, 6):
            threading.Thread(target=cache._quiet, args=(number,), daemon=True).start()
        time.sleep(0.2)
        began = time.monotonic()
        at = 12 * self.BLOCK
        self.assertEqual(next(cache.read(at, self.SIZE - 1, ahead=False)), self.data[at:at + 256])      # the TV asks for another place while all four are taken
        self.assertLess(time.monotonic() - began, 0.8)
        slow[0] = 0
        for number in (3, 4, 5, 6):
            self.assertEqual(cache.block_bytes(number), self.data[number * self.BLOCK:(number + 1) * self.BLOCK])      # and the interrupted one is right and whole
        self.assertEqual(most[0], relay.LINES)

    def paced(self, seconds):
        """A cache whose every connection gives 256 bytes per `seconds`."""
        import time

        def stream(start, end):
            self.asked.append((start, end))
            for at in range(start, end + 1, 256):
                time.sleep(seconds)
                yield self.data[at:min(at + 256, end + 1)]
        return self.cache(stream=stream)

    def test_the_front_of_a_block_goes_first_too_when_the_tv_stands_there(self):
        """The TV asked for the end of a block first, then for its front, while four others were read ahead: it queued behind them."""
        import threading
        import time
        cache = self.paced(0.03)      # a whole block takes a second
        threading.Thread(target=lambda: list(cache.read(9 * self.BLOCK - 256, 9 * self.BLOCK - 1, ahead=False)), daemon=True).start()
        for number in (3, 4, 5, 6, 7):
            threading.Thread(target=cache._quiet, args=(number,), daemon=True).start()
        time.sleep(0.15)
        began, at = time.monotonic(), 8 * self.BLOCK
        self.assertEqual(next(cache.read(at, at + 999, ahead=False)), self.data[at:at + 256])
        self.assertLess(time.monotonic() - began, 0.5)

    def test_what_a_gone_request_wanted_matters_no_more(self):
        cache = self.paced(0.01)
        gone = cache.read(5 * self.BLOCK, self.SIZE - 1, ahead=False)
        next(gone)
        part = cache.parts[5]
        self.assertEqual(part.rank(part.segments[0]), 0)
        gone.close()
        self.assertEqual((part.takers, part.rank(part.segments[0])), ({}, 1))
        moved = cache.read(6 * self.BLOCK - 10, self.SIZE - 1, ahead=False)
        next(moved), next(moved)
        self.assertEqual((len(cache.parts[6].takers), part.takers), (1, {}))

    def test_a_failed_fetch_gives_its_line_back(self):
        def bad(start, end):
            raise OSError('refused')
            yield b''
        cache = self.cache(stream=bad)
        for number in range(6):
            cache._quiet(number)
        self.assertEqual(cache.lines.free, relay.LINES)

    def test_the_films_first_segment_comes_alone(self):
        import time
        self.after = 100
        cache = self.cache()
        cache.step = 1024
        read = cache.read(0, self.SIZE - 1)
        next(read)
        time.sleep(0.2)
        self.assertEqual(self.asked, [(0, 1023)])
        self.free()
        self.assertEqual(b''.join(read), self.data[100:])
        self.assertEqual(len(self.asked), len(set(self.asked)))

    def test_the_end_of_the_file_is_fetched_from_the_byte_the_tv_asks_for(self):
        self.after = 100
        at = 24 * self.BLOCK - 500      # near the end of a block, as the film's index was
        read = self.cache().read(at, self.SIZE - 1)
        self.assertEqual(next(read), self.data[at:at + 100])
        self.assertEqual(self.asked[0], (at, 24 * self.BLOCK - 1))
        self.free()
        self.assertEqual(b''.join(read), self.data[at + 100:])

    def test_a_block_begun_in_its_middle_is_whole_afterwards(self):
        self.after = self.BLOCK
        cache = self.cache()
        self.assertEqual(b''.join(cache.read(20000, 20009, ahead=False)), self.data[20000:20010])
        self.assertEqual(cache.block_bytes(2), self.data[2 * self.BLOCK:3 * self.BLOCK])
        asked = list(self.asked)
        self.assertEqual(asked, [(20000, 24575), (16384, 19999)])
        self.assertEqual(b''.join(cache.read(16384, 24575, ahead=False)), self.data[16384:24576])
        self.assertEqual(self.asked, asked)      # nothing is fetched twice

    def test_two_requests_follow_one_fetch(self):
        import threading
        self.after = 100
        cache, got = self.cache(), []
        both = [threading.Thread(target=lambda: got.append(b''.join(cache.read(0, 8191, ahead=False)))) for _ in range(2)]
        for thread in both:
            thread.start()
        self.free()
        for thread in both:
            thread.join(10)
        self.assertEqual(got, [self.data[:8192]] * 2)
        self.assertEqual(self.asked, [(0, 8191)])

    def test_a_broken_fetch_goes_on_from_the_same_byte(self):
        def breaks(start, end):
            self.asked.append((start, end))
            yield self.data[start:min(start + 3000, end + 1)]
            if end - start >= 3000:
                raise OSError('reset')
        self.assertEqual(b''.join(self.cache(stream=breaks).read(0, 8191, ahead=False)), self.data[:8192])
        self.assertEqual([a for a, b in self.asked[:3]], [0, 3000, 6000])

    def test_a_source_that_ends_early_or_gives_nothing_is_not_taken_for_the_film(self):
        def short(start, end):
            self.asked.append((start, end))
            yield self.data[start:start + 10] if len(self.asked) == 1 else b''
        read = self.cache(stream=short).read(0, 8191, ahead=False)
        self.assertEqual(next(read), self.data[:10])
        with self.assertRaises(OSError):
            list(read)
        self.assertEqual(len(self.asked), 4)      # tried again from there, then given up

    def test_the_log_says_each_minute_what_the_film_needs_and_what_the_source_gives(self):
        now = [0.0]
        meter = relay.Meter(clock=lambda: now[0])

        def stream(start, end):
            now[0] += 2
            yield b'x' * 1048576
            now[0] += 2
            yield b'x' * 1048576
        self.assertEqual(len(b''.join(meter.watch(stream)(0, 1))), 2 * 1048576)
        now[0] = 60.0      # asked for 4 of the 60 seconds
        got, busy = meter.take()
        self.assertEqual((got, busy), (2 * 1048576, 4.0))
        self.assertEqual(relay.minute_line(got, busy, 1048576, 60, 0.52 * 1048576), 'relay: 60 s: the TV took 1.0 MB; the source gave 2.0 MB, 0.50 MB per second while asked; the film needs 0.52')
        self.assertEqual(meter.take(), (0, 0.0))
        self.assertEqual(relay.minute_line(0, 0.0, 0, 60, 0), 'relay: 60 s: the TV took 0.0 MB; the source gave 0.0 MB')

    def test_with_a_stream_only_the_first_and_the_last_block_are_fetched_ahead(self):
        self.after = self.BLOCK
        self.cache().warm()
        self.assertEqual(sorted(a // self.BLOCK for a, b in self.asked), [0, 24])


class RelayTests(unittest.TestCase):
    DATA = bytes(range(256)) * 40000   # 10.24 MB, so the 4 MB blocks are 3

    def setUp(self):
        import http.server
        import threading
        data = self.DATA
        seen = self.seen = []

        class Upstream(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *a):
                pass

            def do_GET(self):
                span = relay.parse_range(self.headers.get('Range'), len(data))
                seen.append(self.headers.get('Range'))
                start, end = span if isinstance(span, tuple) else (0, len(data) - 1)
                body = data[start:end + 1]
                self.send_response(206)
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Content-Type', 'video/mp4')
                self.end_headers()
                self.wfile.write(body)
        self.upstream = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=self.upstream.serve_forever, daemon=True).start()
        logged = self.logged = []
        self.relay = relay.Relay('http://127.0.0.1:%d/drive/abc123secret' % self.upstream.server_address[1], log=logged.append, address='127.0.0.1')
        self.url = self.relay.start()

    def tearDown(self):
        self.relay.stop()
        self.upstream.shutdown()
        self.upstream.server_close()

    def get(self, url, headers=None, method='GET'):
        request = urllib.request.Request(url, headers=headers or {}, method=method)
        return urllib.request.urlopen(request, timeout=10)

    def test_range_returns_206_and_the_right_bytes(self):
        reply = self.get(self.url, {'Range': 'bytes=5000000-5000099'})
        self.assertEqual(reply.status, 206)
        self.assertEqual(reply.read(), self.DATA[5000000:5000100])
        self.assertEqual(reply.headers['Content-Range'], 'bytes 5000000-5000099/%d' % len(self.DATA))

    def test_full_get_and_head(self):
        self.assertEqual(self.get(self.url).read(), self.DATA)
        head = self.get(self.url, method='HEAD')
        self.assertEqual((head.status, head.headers['Content-Length'], head.headers['Accept-Ranges']), (200, str(len(self.DATA)), 'bytes'))
        self.assertEqual(head.read(), b'')

    def test_each_request_is_logged_with_timings_and_nothing_private(self):
        import time
        self.get(self.url, {'Range': 'bytes=100-199'}).read()
        until = time.monotonic() + 10
        while not any('finished' in line for line in self.logged) and time.monotonic() < until:      # the relay writes this line after the last byte: on a busy PC the reader was sooner
            time.sleep(0.01)
        text = '\n'.join(self.logged)
        self.assertRegex(text, r'timeline \+[0-9.]+ s: relay up')
        self.assertRegex(text, r'timeline \+[0-9.]+ s: relay: first request')
        self.assertRegex(text, r'timeline \+[0-9.]+ s: relay: first bytes')
        self.assertEqual(self.relay.stats(), {'bytes': 100, 'requests': 1, 'last': 100, 'errors': 0, 'need': 0, 'length': 0})
        self.assertRegex(text, r'relay: request 1 start: bytes 100-199')
        self.assertRegex(text, r'relay: request 1 finished: 0\.0 MB, first byte [0-9.]+ s, total [0-9.]+ s')
        self.assertNotIn(self.relay.token, text)
        self.assertNotIn('abc123secret', text)

    def test_the_next_four_blocks_are_read_ahead_and_the_head_is_warmed_in_parallel(self):
        import time
        size = 10 * relay.BLOCK
        asked = []
        cache = relay.BlockCache(lambda a, b: asked.append(a // relay.BLOCK) or b'z' * (b - a + 1), size)
        list(cache.read(3 * relay.BLOCK, 3 * relay.BLOCK + 9))
        time.sleep(0.5)
        self.assertEqual(sorted(set(asked)), [3, 4, 5, 6, 7])             # the block asked for and the four after it, each once
        asked.clear()
        relay.BlockCache(lambda a, b: asked.append(a // relay.BLOCK) or b'z' * (b - a + 1), size).warm()
        self.assertEqual(sorted(asked), sorted(set(range(4)) | set(range(6, 10))))   # head and tail pinned (32 MB each)

    def early(self, slow=0.0):
        """A film as a web server has it, the index behind the picture: (relay not started yet, the data, where the index is, the ranges asked, most connections at once)."""
        import http.server
        import threading
        import time
        block = relay.BLOCK
        index = 2 * block + 3000000
        data = (24).to_bytes(4, 'big') + b'ftypisom' + bytes(12) + (1).to_bytes(4, 'big') + b'mdat' + (index - 24).to_bytes(8, 'big')
        data += bytes(range(256)) * ((index - len(data)) // 256 + 1)
        data = data[:index] + (1500000).to_bytes(4, 'big') + b'moov' + b'i' * 1499992
        asked, busy, lock = [], [0, 0], threading.Lock()

        class Upstream(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                start, end = relay.parse_range(self.headers.get('Range'), len(data))
                with lock:
                    asked.append((start, end))
                    busy[0] += 1
                    busy[1] = max(busy)
                self.send_response(206)
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, len(data)))
                self.send_header('Content-Length', str(end - start + 1))
                self.end_headers()
                try:
                    for at in range(start, end + 1, 65536):
                        time.sleep(slow)
                        self.wfile.write(data[at:min(at + 65536, end + 1)])
                except OSError:
                    pass
                finally:
                    with lock:
                        busy[0] -= 1
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        one = relay.Relay('http://127.0.0.1:%d/film.mp4' % server.server_address[1], log=self.logged.append, address='127.0.0.1')
        self.addCleanup(one.stop)
        one.free = lambda: True
        return one, data, index, asked, busy

    def test_the_index_is_here_before_a_tv_is_picked(self):
        import time
        one, data, index, asked, busy = self.early()
        one.prepare()
        until = time.monotonic() + 10
        while (0 not in one.cache.fixed or 2 in one.cache.parts and not one.cache.parts[2].begun) and time.monotonic() < until:
            time.sleep(0.02)
        time.sleep(0.5)
        self.assertLessEqual(sum(b - a + 1 for a, b in asked), relay.BLOCK + len(data) - index + 8192)      # the beginning and the index, nothing else
        self.assertLessEqual(busy[1], relay.LINES)
        self.assertEqual(asked.count((0, 0)), 1)
        self.assertFalse([a for a in asked if relay.BLOCK <= a[0] < 2 * relay.BLOCK])      # nothing between
        before = len(asked)
        url = one.start()
        self.assertEqual(self.get(url, {'Range': 'bytes=%d-' % index}).read(), data[index:])
        self.assertEqual(self.get(url, {'Range': 'bytes=0-999999'}).read(), data[:1000000])
        self.assertEqual([a for a in asked[before:] if a[0] < relay.BLOCK or a[0] >= index], [])      # asked from the server once
        until = time.monotonic() + 10
        while one.cache.parts and time.monotonic() < until:
            time.sleep(0.02)
        self.assertEqual(one.cache.lines.free, relay.LINES)      # the line kept for this PC's own player is back

    def crossing(self, picked_first):
        """The film's server holds its answer about the size back, a TV is picked meanwhile, and both starts get the answer at the same moment. Returns (relay, the data, its address, asked)."""
        import threading
        import time
        from unittest import mock
        import airplay_spike
        one, data, index, asked, busy = self.early()
        answer, at_server, real, url = threading.Event(), threading.Event(), one.open, []
        one.address, one.head = None, lambda target: answer.wait(5) and (len(data), 'video/mp4')

        def opened():
            cache = real()
            if threading.current_thread() is early:
                if picked_first:
                    at_server.wait(5)      # the serving start has looked whether the early one is on its way, and has no server yet
            elif not picked_first:
                until = time.monotonic() + 5
                while not one.early and time.monotonic() < until:
                    time.sleep(0.005)
            return cache

        def address():
            at_server.set()
            early.join(2)
            return '127.0.0.1'
        one.open = opened
        early, serving = threading.Thread(target=one.prepare, daemon=True), threading.Thread(target=lambda: url.append(one.start()), daemon=True)
        with mock.patch.object(airplay_spike, 'local_address', address):
            early.start()
            time.sleep(0.1)
            serving.start()
            time.sleep(0.1)
            answer.set()
            serving.join(10)
            early.join(10)
        self.assertEqual((early.is_alive(), serving.is_alive()), (False, False))
        self.assertEqual(self.get(url[0], {'Range': 'bytes=0-999999'}).read(), data[:1000000])
        until = time.monotonic() + 10
        while (one.cache.parts or one.cache.lines.free != relay.LINES) and time.monotonic() < until:
            time.sleep(0.02)
        self.assertEqual((one.early, one.cache.early, one.cache.lines.free, one.cache.parts), (False, False, relay.LINES, {}))

    def test_a_tv_picked_while_the_size_is_asked_for_ends_the_early_start(self):
        """Advisor, 2026-12-31: the two starts could cross, and the film kept a line less and its read-ahead waited for ever."""
        for _ in range(3):
            self.crossing(picked_first=True)

    def test_an_early_start_that_was_just_first_gives_its_line_back(self):
        for _ in range(3):
            self.crossing(picked_first=False)

    def test_nothing_is_fetched_before_the_pick_on_a_metered_line(self):
        one, data, index, asked, busy = self.early()
        one.free = lambda: False
        one.prepare()
        self.assertEqual(asked, [])
        url = one.start()      # a TV was picked: the film goes as ever
        self.assertEqual(self.get(url, {'Range': 'bytes=0-999'}).read(), data[:1000])

    def test_only_a_line_windows_calls_free_is_free(self):
        for cost, free in ((1, True), (None, False), (0, False), (2, False), (4, False), (1 | 0x10000, False), (1 | 0x40000, False), (1 | 0x20000, True)):
            self.assertEqual(relay.line_free(lambda: cost), free, cost)

    def test_no_tv_picked_ends_the_fetching(self):
        import threading
        import time
        one, data, index, asked, busy = self.early(slow=0.05)
        worker = threading.Thread(target=one.prepare, daemon=True)
        worker.start()
        time.sleep(0.6)
        one.stop()
        worker.join(5)
        self.assertFalse(worker.is_alive())
        time.sleep(0.5)
        asks = len(asked)
        time.sleep(0.7)
        self.assertEqual((len(asked), busy[0]), (asks, 0))

    def test_where_the_index_is(self):
        head = (24).to_bytes(4, 'big') + b'ftypisom' + bytes(12)
        self.assertEqual(relay.index_at(head + (1).to_bytes(4, 'big') + b'mdat' + (5000).to_bytes(8, 'big') + bytes(64), 9000), 5024)
        self.assertEqual(relay.index_at(head + (4000).to_bytes(4, 'big') + b'mdat' + bytes(64), 9000), 4024)
        self.assertIsNone(relay.index_at(head + (4000).to_bytes(4, 'big') + b'mdat' + bytes(64), 4024))      # nothing behind the picture
        self.assertIsNone(relay.index_at(head + (900).to_bytes(4, 'big') + b'moov' + bytes(64), 9000))      # it is at the beginning
        self.assertIsNone(relay.index_at(b'\x1aE\xdf\xa3' + bytes(60), 9000))      # a Matroska file
        self.assertIsNone(relay.index_at(b'', 9000))

    def test_a_source_that_ignores_ranges_still_gives_the_right_bytes(self):
        import http.server
        import threading
        data = self.DATA

        class Whole(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except OSError:
                    pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Whole)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        stream = relay.upstream_streamer('http://127.0.0.1:%d/film.mp4' % server.server_address[1])
        self.assertEqual(b''.join(stream(5000000, 5700000)), data[5000000:5700001])

    def test_open_ended_and_suffix_ranges(self):
        self.assertEqual(self.get(self.url, {'Range': 'bytes=-100'}).read(), self.DATA[-100:])
        self.assertEqual(self.get(self.url, {'Range': 'bytes=10239000-'}).read(), self.DATA[10239000:])

    def test_bad_token_is_refused_and_unsatisfiable_range(self):
        import urllib.error
        base = self.url.rsplit('/', 2)[0]
        for path in ('/video.mp4', '/wrong/video.mp4', '/'):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.get(base + path)
            self.assertEqual(caught.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get(self.url, {'Range': 'bytes=99999999-'})
        self.assertEqual(caught.exception.code, 416)

    def test_small_ranges_are_answered_from_the_cache(self):
        import time
        time.sleep(0.5)   # the head and the tail are filled when the relay starts
        before = len(self.seen)
        for start in (0, 1000, 10239000, 5):
            self.get(self.url, {'Range': 'bytes=%d-%d' % (start, start + 50)}).read()
        self.assertEqual(len(self.seen), before)

    def test_reset_by_the_tv_does_not_break_the_relay(self):
        import socket
        host, port = self.url.split('/')[2].split(':')
        path = '/' + self.url.split('/', 3)[3]
        sock = socket.create_connection((host, int(port)))
        sock.sendall(('GET %s HTTP/1.1\r\nHost: x\r\n\r\n' % path).encode())
        sock.recv(10)
        sock.close()   # abandoned in the middle of the body
        self.assertEqual(self.get(self.url, {'Range': 'bytes=0-9'}).read(), self.DATA[:10])

    def test_nothing_private_is_logged_and_one_token_per_play(self):
        text = ' '.join(self.logged)
        self.assertNotIn(self.relay.token, text)
        self.assertNotIn('abc123secret', text)
        self.assertNotIn('127.0.0.1', text)
        other = relay.Relay('http://127.0.0.1:1/drive/x', address='127.0.0.1')
        self.assertNotEqual(other.token, self.relay.token)
        self.assertGreaterEqual(len(self.relay.token), 20)

    def test_stop_closes_the_port(self):
        host, port = self.url.split('/')[2].split(':')
        self.relay.stop()
        import socket
        with self.assertRaises(OSError):
            socket.create_connection((host, int(port)), timeout=2)

    def test_a_block_is_read_from_the_source_once_when_two_requests_ask(self):
        import threading
        import time
        calls = []

        def slow(a, b):
            calls.append(a)
            time.sleep(0.3)
            return b'y' * (b - a + 1)
        cache = relay.BlockCache(slow, 100 * 1024 * 1024)
        threads = [threading.Thread(target=cache.block_bytes, args=(40,)) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(calls), 1)

    def test_after_a_failed_read_one_waiter_retries_and_the_rest_share_it(self):
        import threading
        import time
        calls = []

        def flaky(a, b):
            calls.append(a)
            time.sleep(0.3)
            if len(calls) == 1:
                raise OSError('drive hiccup')
            return b'z' * (b - a + 1)
        cache = relay.BlockCache(flaky, 100 * 1024 * 1024)
        results = []

        def ask():
            try:
                results.append(len(cache.block_bytes(40)))
            except OSError:
                results.append('error')
        threads = [threading.Thread(target=ask) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(calls), 2)
        self.assertEqual(results.count('error'), 1)
        self.assertEqual(cache.flying, {})

    def test_read_ahead_skips_a_block_already_in_flight(self):
        import threading
        cache = relay.BlockCache(lambda a, b: b'x' * (b - a + 1), 100 * 1024 * 1024)
        cache.flying[41] = threading.Event()
        started = []
        cache._quiet = lambda n: started.append(n)
        list(cache.read(40 * cache.block, 40 * cache.block + 10))
        self.assertEqual(started, [])
        self.assertFalse(cache._idle(40))
        self.assertFalse(cache._idle(41))
        self.assertTrue(cache._idle(42))

    def test_block_cache_is_bounded(self):
        cache = relay.BlockCache(lambda a, b: b'x' * (b - a + 1), 100 * 1024 * 1024)
        for number in range(30, 60):
            cache.block_bytes(number)
        self.assertLessEqual(len(cache.recent), relay.LOOSE_BLOCKS)

    def test_the_event_channel_records_a_tv_error_before_playing(self):
        tv26.reset()
        # the event handler is installed by apply(); here the rule it uses is checked through the state helpers
        self.assertIsNone(tv26.ACTIVE.get('tv_error'))
        self.assertEqual(tv26.event_state({'type': 'error', 'error': {'code': -12927}}), None)

    def test_a_live_link_shows_live_with_no_bar_or_times_whatever_length_the_tv_names(self):
        props = pt.now_props(5.0, 10.0, 'playing', 'Channel', live=True)
        self.assertEqual((props['pt.bar'], props['pt.live'], props['pt.at'], props['pt.left']), ('0', '1', '', ''))       # was '-0:05' under the TV's 10 s window
        files = pt.now_props(5.0, 100.0, 'playing', 'Film')
        self.assertEqual((files['pt.bar'], files['pt.left']), ('1', '-1:35'))
        self.assertNotIn('pt.live', files)

    def test_a_playlist_is_a_live_link_and_a_file_is_not(self):
        self.assertTrue(pt.live_link('https://x.example/live/playlist.m3u8?a=1'))
        self.assertTrue(pt.live_link('https://x.example/hls?file=a.m3u8&t=2'))
        self.assertTrue(pt.live_link('https://x.example/manifest.mpd'))
        self.assertFalse(pt.live_link('https://x.example/dl?file=abc'))
        self.assertFalse(pt.live_link('https://x.example/movie.mkv'))

    def test_the_relay_reads_a_web_host_over_its_own_scheme(self):
        import types
        conn = relay._connection(types.SimpleNamespace(scheme='https', hostname='h.example', port=None), 5)
        self.assertEqual((type(conn).__name__, conn.host, conn.port), ('HTTPSConnection', 'h.example', 443))
        conn = relay._connection(types.SimpleNamespace(scheme='http', hostname='127.0.0.1', port=8123), 5)
        self.assertEqual((type(conn).__name__, conn.host, conn.port), ('HTTPConnection', '127.0.0.1', 8123))

    def test_classify(self):
        self.assertEqual(pt.classify('http://127.0.0.1:51500/drive/abc')[0], 'relay')
        self.assertEqual(pt.classify('http://localhost:51500/other')[0], 'relay')
        self.assertEqual(pt.classify('https://example.com/a.mp4'), ('url', 'https://example.com/a.mp4'))
        self.assertEqual(pt.classify('plugin://x')[0], 'none')
        self.assertTrue(relay.is_drive_url('http://[::1]:51500/drive/x'))
        self.assertFalse(relay.is_drive_url('http://192.168.1.5:51500/drive/x'))

    def test_one_close_control_on_the_cards(self):
        for kind in ('unsupported', 'weblink', 'nohelper'):
            self.assertEqual(pt.ERRORS[kind][3], '')
        self.assertIn('web link cannot be sent', pt.ERRORS['weblink'][0])

    def test_unhandled_url_is_remembered_and_reset(self):
        tv26.ACTIVE['unhandled_url'] = True
        tv26.reset()
        self.assertFalse(tv26.ACTIVE['unhandled_url'])


class ParallelFetch(unittest.TestCase):
    """airplay_fetch: a streamed link read over several connections into one whole local file."""

    def serve(self, data, ranged=True, break_at=None):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                span = self.headers.get('Range')
                if not span or not ranged:
                    self.send_response(200)
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                a, b = span.split('=')[1].split('-')
                a, b = int(a), min(int(b), len(data) - 1)
                if break_at is not None and a >= break_at:
                    self.send_response(500)
                    self.end_headers()
                    return
                self.send_response(206)
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, len(data)))
                self.send_header('Content-Length', str(b - a + 1))
                self.end_headers()
                self.wfile.write(data[a:b + 1])

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return 'http://127.0.0.1:%d/v.mkv' % server.server_port

    def setUp(self):
        import airplay_fetch
        self.f = airplay_fetch
        self.dir = tempfile.mkdtemp()
        self.dest = os.path.join(self.dir, 'source.dat')
        self.said = []

    def test_a_ranged_link_comes_down_whole_and_identical(self):
        data = os.urandom(5 * 1024 * 1024 + 123)
        url = self.serve(data)
        self.assertTrue(self.f.fetch(url, self.dest, self.said.append, workers=4, piece=1024 * 1024, minimum=1024, local_ok=True))
        self.assertEqual(open(self.dest, 'rb').read(), data)
        self.assertTrue(any('fetch: whole' in x for x in self.said))

    def test_a_link_without_ranges_or_a_small_one_is_left_to_ffmpeg(self):
        data = os.urandom(300000)
        self.assertFalse(self.f.fetch(self.serve(data, ranged=False), self.dest, minimum=1024, local_ok=True))
        self.assertFalse(self.f.fetch(self.serve(data), self.dest, minimum=10 * 1024 * 1024, local_ok=True))
        self.assertFalse(os.path.exists(self.dest))

    def test_a_full_disk_is_said_and_nothing_is_started(self):
        data = os.urandom(3 * 1024 * 1024)
        url = self.serve(data)
        real = self.f.shutil.disk_usage
        self.f.shutil.disk_usage = lambda path: type('U', (), {'free': 100 * 1024 * 1024})()
        try:
            self.assertFalse(self.f.fetch(url, self.dest, self.said.append, workers=2, piece=512 * 1024, minimum=1024, local_ok=True))
        finally:
            self.f.shutil.disk_usage = real
        self.assertTrue(any('not enough room' in x for x in self.said))
        self.assertFalse(os.path.exists(self.dest))

    def test_a_failing_piece_removes_the_partial_file(self):
        data = os.urandom(3 * 1024 * 1024)
        self.assertFalse(self.f.fetch(self.serve(data, break_at=1024 * 1024), self.dest, self.said.append, workers=2, piece=512 * 1024, minimum=1024, local_ok=True))
        self.assertFalse(os.path.exists(self.dest))

    def test_a_refusing_link_halves_the_connections_and_still_finishes(self):
        import http.server
        import threading
        data = os.urandom(4 * 1024 * 1024)
        busy = {'now': 0, 'peak': 0}
        lock = threading.Lock()

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                a, b = self.headers['Range'].split('=')[1].split('-')
                a, b = int(a), min(int(b), len(data) - 1)
                with lock:
                    busy['now'] += 1
                    busy['peak'] = max(busy['peak'], busy['now'])
                    refuse = busy['now'] > 2 and a > 0      # more than 2 at once: refused (like AllDebrid)
                try:
                    if refuse:
                        self.send_response(429)
                        self.end_headers()
                        return
                    self.send_response(206)
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, len(data)))
                    self.send_header('Content-Length', str(b - a + 1))
                    self.end_headers()
                    import time as _t
                    _t.sleep(0.05)
                    self.wfile.write(data[a:b + 1])
                finally:
                    with lock:
                        busy['now'] -= 1

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = 'http://127.0.0.1:%d/v.mkv' % server.server_port
        self.assertTrue(self.f.fetch(url, self.dest, self.said.append, workers=8, piece=256 * 1024, minimum=1024, local_ok=True))
        self.assertEqual(open(self.dest, 'rb').read(), data)
        self.assertTrue(any('refused' in x for x in self.said))

    def test_only_plain_web_links_qualify(self):
        self.assertTrue(self.f.eligible('https://cdn.example.com/a.mkv'))
        self.assertFalse(self.f.eligible('http://127.0.0.1:9999/a.mkv'))
        self.assertFalse(self.f.eligible('https://cdn.example.com/a.mkv|Referer=x'))
        self.assertFalse(self.f.eligible('C:/video/a.mkv'))
        self.assertFalse(self.f.eligible(''))

    def test_a_cancelled_fetch_stops(self):
        import threading
        stop = threading.Event()
        stop.set()
        data = os.urandom(3 * 1024 * 1024)
        self.assertFalse(self.f.fetch(self.serve(data), self.dest, cancelled=stop, workers=2, piece=512 * 1024, minimum=1024, local_ok=True))
        self.assertFalse(os.path.exists(self.dest))


class LaterFixes(unittest.TestCase):
    def test_the_duration_error_is_recognised(self):
        import airplay_convert as ac
        self.assertTrue(ac.bad_duration('[mp4 @ 0000] Application provided duration: 18200436000 in stream 8 is invalid'))
        self.assertFalse(ac.bad_duration('Subtitle encoding currently only possible from text to text'))

    def test_prewarm_takes_an_own_stream_loopback_link_but_never_without_the_flag(self):
        import airplay_prewarm as pw
        self.assertFalse(pw.eligible('http://127.0.0.1:5000/abc'))
        self.assertTrue(pw.eligible('http://127.0.0.1:5000/abc', own=True))
        self.assertFalse(pw.eligible('http://127.0.0.1:5000/abc|Referer=x', own=True))
        self.assertTrue(pw.eligible('https://cdn.example.com/a.mkv'))

    def test_warm_starts_and_stops_the_helper(self):
        import airplay_client as ac

        class Fake(object):
            def __init__(self, folder, log=None):
                self.ready = {'ok': True}
                self.stopped = False

            def start(self, wait=30):
                return True

            def stop(self):
                Fake.stopped = True
        original = ac.Helper
        ac.Helper = Fake
        try:
            said = []
            self.assertTrue(ac.warm('x', said.append))
            self.assertTrue(Fake.stopped)
            self.assertTrue(any('ready' in x for x in said))
        finally:
            ac.Helper = original


class LiveRemux(unittest.TestCase):
    """airplay_stream: the HLS route that starts the TV after a few segments (off unless the profile has cast_live_remux.on)."""
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        sys.path.insert(0, str(shared_files.LIB))
        import airplay_stream as st
        self.st = st

    def test_ts_pieces_start_at_the_press_while_tvs_are_searched(self):
        """Owner 2026-12-18 ('could be quicker'): the 6-9 s TV search ran before the video was started. TS pieces do not depend on the TV, so they start at the press."""
        c = self.st.StreamConverter.__new__(self.st.StreamConverter)
        c.kind, c.adopt = 'ts', None
        c.source = 'f.mkv'
        self.assertTrue(c.early())
        c.kind = 'fmp4'
        self.assertFalse(c.early())          # fMP4: the picture may depend on the TV (H.264 only for a remembered one)
        c.kind, c.adopt = 'ts', '/made/in/the/background'
        self.assertFalse(c.early())          # an adopted background file: nothing to start
        ui = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/playontv_ui.py').read_text(encoding='utf-8')
        flow = ui[ui.index('    def flow():'):]
        self.assertLess(flow.index('begin_early()'), flow.index("helper.call({'cmd': 'scan'"))
        self.assertIn("box, worker = early.pop('box'), early.pop('worker')", ui)      # the pick waits for the run started at the press, never a second one
        self.assertIn('with making:', ui)

    def test_a_stop_during_the_early_start_ends_it_quietly(self):
        import threading
        with tempfile.TemporaryDirectory() as folder:
            c = self.st.StreamConverter.__new__(self.st.StreamConverter)
            c.folder, c.process, c.server, c.adopt = folder, None, None, None
            c.cancelled = threading.Event()
            c.stop()
            self.assertTrue(c.cancelled.is_set())
            text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/airplay_stream.py').read_text(encoding='utf-8')
            self.assertIn('if self.cancelled.is_set() or process is None:', text)
            self.assertIn('stopped while the server was being opened', text)

    def test_it_is_on_with_ts_pieces_unless_switched_off(self):
        """Owner 2026-12-18: the live route played in 22 s with the whole length and seeks; the build has it on."""
        with tempfile.TemporaryDirectory() as profile:
            self.assertTrue(self.st.enabled(profile))
            self.assertEqual(self.st.mode(profile), 'ts')
            Path(profile, self.st.FLAG).write_text('fmp4', encoding='utf-8')
            self.assertEqual(self.st.mode(profile), 'fmp4')
            Path(profile, self.st.FLAG).write_text('ts', encoding='utf-8')
            self.assertEqual(self.st.mode(profile), 'ts')
            open(os.path.join(profile, self.st.OFF), 'w').close()
            self.assertFalse(self.st.enabled(profile))
        self.assertTrue(self.st.enabled(None))
        text = (Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/airplay_stream.py').read_text(encoding='utf-8')
        self.assertIn("want = airplay_convert.encoder(self.ffmpeg) if (self.h264 or (self.kind == 'ts' and hevc)) else None", text)
        self.assertIn('return airplay_convert.Converter.start(self)', text)      # a picture made slower than it plays: the whole-file route, not a failed send

    def test_the_playlist_is_counted_and_the_end_seen(self):
        text = '#EXTM3U\n#EXT-X-MAP:URI="init.mp4"\n#EXTINF:6,\nseg00000.m4s\n#EXTINF:6,\nseg00001.m4s\n'
        self.assertEqual(self.st.segments_in(text), (2, False))
        self.assertEqual(self.st.segments_in(text + '#EXT-X-ENDLIST\n'), (2, True))
        self.assertEqual(self.st.segments_in(''), (0, False))

    def test_the_activity_counts_what_the_tv_asks_without_names(self):
        now = [100.0]
        activity = self.st.Activity(clock=lambda: now[0])
        self.assertIn('0 times (last never)', activity.say())
        activity.asked('index.m3u8')
        now[0] = 112.0
        activity.asked('seg00007.m4s')
        activity.asked('seg00003.m4s')
        now[0] = 130.0
        said = activity.say()
        self.assertIn('1 times (last 30 s ago)', said)
        self.assertIn('2 segments (last 18 s ago, highest number 7)', said)
        self.assertNotIn('seg0', said)

    def test_the_playlist_tells_the_whole_length_of_a_film(self):
        made = '#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n#EXT-X-PLAYLIST-TYPE:EVENT\n' + ''.join('#EXTINF:6.000000,\nseg%05d.ts\n' % n for n in range(5))
        full = self.st.full_length(made, 100.0)
        self.assertIn('#EXT-X-PLAYLIST-TYPE:VOD', full)
        self.assertNotIn('EVENT', full)
        self.assertTrue(full.rstrip().endswith('#EXT-X-ENDLIST'))
        names = [line for line in full.splitlines() if line.startswith('seg')]
        self.assertEqual(names[:5], ['seg%05d.ts' % n for n in range(5)])      # what ffmpeg made is untouched
        self.assertEqual(names[-1], 'seg00016.ts')                              # 70 s left at 6 s a piece: 12 more pieces (5 to 16)
        self.assertAlmostEqual(self.st.made_seconds(full), 100.0, places=1)
        self.assertEqual(self.st.segments_in(full), (17, True))

    def test_a_finished_playlist_or_an_unknown_length_is_left_alone(self):
        done = '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:6.0,\nseg00000.ts\n#EXT-X-ENDLIST\n'
        self.assertEqual(self.st.full_length(done, 100.0), self.st.steady(done))
        growing = '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:6.0,\nseg00000.ts\n'
        self.assertEqual(self.st.full_length(growing, 0), self.st.steady(growing))
        self.assertEqual(self.st.full_length(growing, 6.2), self.st.steady(growing))      # under a second to go: nothing to list ahead

    def test_a_playlist_is_described_without_its_address(self):
        import airplay_hls
        live = '#EXTM3U\n#EXT-X-TARGETDURATION:6\n' + ''.join('#EXTINF:6.0,\nhttps://secret.example/a%d.ts\n' % n for n in range(6))
        said = airplay_hls.describe(live)
        self.assertEqual(said, 'media, live, 6 pieces of about 6 s (36 s in all)')
        self.assertNotIn('secret', said)
        vod = '#EXTM3U\n#EXT-X-PLAYLIST-TYPE:VOD\n#EXTINF:10.0,\na.ts\n#EXT-X-ENDLIST\n'
        self.assertEqual(airplay_hls.describe(vod), 'media, ENDS (not live), type VOD, 1 pieces of about 10 s (10 s in all)')
        self.assertEqual(airplay_hls.describe('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nlow.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=2\nhigh.m3u8\n'), 'master, 2 variants')
        self.assertEqual(airplay_hls.describe('<html>'), 'not a playlist')

    def test_the_server_holds_a_piece_that_is_not_made_yet(self):
        import threading
        import urllib.request
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'index.m3u8').write_text('#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:6.0,\nseg00000.ts\n')
            Path(folder, 'seg00000.ts').write_bytes(b'a' * 10)
            made = threading.Event()
            asked = []

            def ready(name, gone=None):
                asked.append(name)
                return made.wait(3) and os.path.isfile(os.path.join(folder, name))
            server, port = self.st.serve_folder(folder, duration=30.0, ready=ready)
            try:
                base = 'http://127.0.0.1:%d/' % port
                body = urllib.request.urlopen(base + 'index.m3u8').read().decode()
                self.assertIn('seg00004.ts', body)                       # 30 s long: four more pieces listed ahead
                timer = threading.Timer(0.5, lambda: (Path(folder, 'seg00001.ts').write_bytes(b'b' * 20), made.set()))
                timer.start()
                self.assertEqual(urllib.request.urlopen(base + 'seg00001.ts').read(), b'b' * 20)      # waited for it
                timer.join()
            finally:
                server.shutdown()
            self.assertEqual(asked, ['seg00001.ts'])

    def test_the_command_copies_into_fmp4_segments_in_its_own_folder(self):
        cmd = self.st.command('ffmpeg', 'https://x/y.mkv', ['-map', '0:v:0', '-c:v', 'copy'], 'C:/f')
        self.assertIn('-hls_segment_type', cmd)
        self.assertEqual(cmd[cmd.index('-hls_segment_type') + 1], 'fmp4')
        self.assertEqual(cmd[cmd.index('-hls_playlist_type') + 1], 'event')
        self.assertEqual(cmd[-1], 'index.m3u8')       # relative: it runs in the folder
        self.assertIn('-sn', cmd)

    def test_an_encoded_picture_is_made_lighter_and_a_copied_one_is_left_alone(self):
        enc = self.st.lighter(['-map', '0:v:0', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20'])
        self.assertIn('ultrafast', enc)
        self.assertNotIn('veryfast', enc)
        self.assertIn("scale=-2:'min(1080,ih)'", enc)
        copied = ['-map', '0:v:0', '-c:v', 'copy', '-tag:v', 'hvc1']
        self.assertEqual(self.st.lighter(copied), copied)

    def test_the_seconds_made_are_summed_from_the_playlist(self):
        self.assertAlmostEqual(self.st.made_seconds('#EXTINF:6.0,\na\n#EXTINF:3.5,\nb\n'), 9.5)
        self.assertEqual(self.st.made_seconds(''), 0.0)

    def test_the_playlist_keeps_one_steady_target_duration(self):
        text = '#EXTM3U\n#EXT-X-TARGETDURATION:8\n#EXTINF:6,\na\n#EXTINF:11.5,\nb\n'
        out = self.st.steady(text)
        self.assertIn('#EXT-X-TARGETDURATION:20', out)
        self.assertNotIn('TARGETDURATION:8', out)
        self.assertIn('#EXTINF:11.5,', out)
        longer = self.st.steady('#EXT-X-TARGETDURATION:8\n#EXTINF:30.2,\nz\n')
        self.assertIn('#EXT-X-TARGETDURATION:31', longer)

    def test_the_folder_server_gives_files_ranges_and_404(self):
        import urllib.error
        import urllib.request
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, 'index.m3u8'), 'w') as handle:
                handle.write('#EXTM3U\n')
            with open(os.path.join(folder, 'seg00000.m4s'), 'wb') as handle:
                handle.write(bytes(range(200)))
            server, port = self.st.serve_folder(folder)
            try:
                base = 'http://127.0.0.1:%d/' % port
                got = urllib.request.urlopen(base + 'index.m3u8')
                self.assertEqual(got.headers.get('Content-Type'), 'application/vnd.apple.mpegurl')
                part = urllib.request.urlopen(urllib.request.Request(base + 'seg00000.m4s', headers={'Range': 'bytes=10-19'}))
                self.assertEqual((part.status, part.read()), (206, bytes(range(10, 20))))
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(base + 'nope.m4s')
            finally:
                server.shutdown()
                server.server_close()


class TapAndBackgroundShareOneRun(unittest.TestCase):
    """Build 153: the tap and the service's background run both fetched the same 5 GB episode (16 connections, each copy 1.3 MB/s, never reached the TV)."""
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import airplay_prewarm as pw
        self.pw = pw

    def test_the_background_run_keeps_off_a_source_the_tap_is_making(self):
        with tempfile.TemporaryDirectory() as root:
            src = 'https://cdn.example.com/ep.mkv?t=1'
            self.assertFalse(self.pw.tap_busy(src, root))
            done = self.pw.tap_mark(src, root)
            try:
                self.assertTrue(self.pw.tap_busy(src, root))
                self.assertFalse(self.pw.existing(src, root))      # not a run a tap could adopt
            finally:
                done()
            self.assertFalse(self.pw.tap_busy(src, root))
            self.assertFalse(os.path.isdir(self.pw.folder_for(src, root)))

    def test_a_dead_tap_mark_goes_stale(self):
        with tempfile.TemporaryDirectory() as root:
            src = 'https://cdn.example.com/ep2.mkv'
            self.pw.write_state(self.pw.folder_for(src, root), status='tap')
            self.assertTrue(self.pw.tap_busy(src, root))
            state = self.pw.read_state(self.pw.folder_for(src, root))
            self.assertTrue(self.pw.quiet(state, now=float(state['beat']) + self.pw.QUIET + 1))

    def test_a_running_background_run_is_never_overwritten_by_the_mark(self):
        with tempfile.TemporaryDirectory() as root:
            src = 'https://cdn.example.com/ep3.mkv'
            self.pw.write_state(self.pw.folder_for(src, root), status='running')
            done = self.pw.tap_mark(src, root)
            done()
            self.assertEqual(self.pw.read_state(self.pw.folder_for(src, root)).get('status'), 'running')


class PreparingBolt(unittest.TestCase):
    """Approved board v4 (owner 2026-12-19): green bolt for the fast method, outline bolt with the real reason for the slow one, only on the Preparing card."""

    def maker(self, **kw):
        import threading
        import airplay_stream
        m = airplay_stream.StreamConverter.__new__(airplay_stream.StreamConverter)
        m.cancelled, m.adopt = threading.Event(), None
        for k, v in kw.items():
            setattr(m, k, v)
        return m

    def test_pieces_as_they_are_made_are_the_fast_bolt(self):
        props = pt.method_props(self.maker())
        self.assertEqual(props['pt_bolt'], 'fast')
        self.assertIn('Green bolt', props['pt_why'])

    def test_each_slow_reason_has_its_own_line(self):
        too_slow = pt.method_props(self.maker(too_slow=True))
        self.assertEqual(too_slow['pt_bolt'], 'slow')
        self.assertIn('converts slower than the video plays', too_slow['pt_why'])
        prepared = pt.method_props(self.maker(adopt='a background run'))
        self.assertIn('already being prepared in the background', prepared['pt_why'])
        import airplay_convert
        import threading
        whole = airplay_convert.Converter.__new__(airplay_convert.Converter)
        whole.cancelled, whole.adopt = threading.Event(), None      # the fast method switched off: the plain whole-file converter
        self.assertIn('switched off', pt.method_props(whole)['pt_why'])

    def test_a_video_sent_as_it_is_has_no_bolt(self):
        self.assertEqual(pt.method_props(None), {'pt_bolt': '', 'pt_why': ''})


class EarlyOnlyOnAFreeLine(unittest.TestCase):
    def early(self, source, free):
        import airplay_relay
        import airplay_stream as st
        maker = st.StreamConverter(source, 'ffmpeg', folder=tempfile.mkdtemp())
        self.addCleanup(maker.stop)
        maker.kind = 'ts'
        with mock.patch.object(airplay_relay, 'line_free', lambda: free):
            return maker.early()

    def test_a_hosted_film_is_made_before_the_pick_on_a_free_line(self):
        self.assertTrue(self.early('https://h/f.mkv', True))

    def test_a_hosted_film_waits_for_the_pick_on_a_metered_or_unknown_line(self):
        for source in ('https://h/f.mkv', 'http://127.0.0.1:9000/f.mkv'):      # the app's own link reads the web too
            self.assertFalse(self.early(source, False))

    def test_a_film_on_this_pc_starts_early_on_every_line(self):
        for source in ('C:\\films\\f.mkv', '/films/f.mkv'):
            self.assertTrue(self.early(source, False))


class ListWhileARunStarts(unittest.TestCase):
    def test_the_tv_gets_the_list_also_while_ffmpegs_own_file_is_away(self):
        """A Roku TV refused a film with -12927 when it asked for the list in the moment between two stretches with subtitles (2026-12-31, twice)."""
        import urllib.error
        import urllib.request
        import airplay_stream as st
        with tempfile.TemporaryDirectory() as folder:
            server, port = st.serve_folder(folder, playlist=lambda: '#EXTM3U\n#EXT-X-ENDLIST\n')
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            address = 'http://127.0.0.1:%d/' % port
            with urllib.request.urlopen(address + 'index.m3u8', timeout=5) as answer:
                self.assertEqual(answer.read(), b'#EXTM3U\n#EXT-X-ENDLIST\n')
            with urllib.request.urlopen(urllib.request.Request(address + 'index.m3u8', method='HEAD'), timeout=5) as answer:
                self.assertEqual(answer.headers['Content-Length'], '23')
            for name in ('other.m3u8', 'seg00001.ts'):
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(address + name, timeout=5)


class FfmpegWords(unittest.TestCase):
    """A film's server that always breaks off at the same place was asked 99 times in four minutes by one send (made-up server, 2026-12-31)."""

    def heard(self, *places, before=None, more=()):
        import io
        import airplay_stream as st
        said = ['[http] Will reconnect at %d in 1 second(s), error=I/O error.' % place for place in places] + list(more)
        killed = []
        process = types.SimpleNamespace(stderr=io.BytesIO('\n'.join(said).encode()), kill=lambda: killed.append(1))
        words = st.Words(process, before)
        words.reader.join(5)
        return words, killed

    def test_the_same_place_again_and_again_ends_the_run(self):
        words, killed = self.heard(5000000, 5000100, 5000200, 5000300)
        self.assertEqual((killed, words.stuck), ([], None))
        words, killed = self.heard(5000000, 5000100, 5000200, 5000300, 5000400, 5000500)
        self.assertEqual((killed, words.stuck), ([1], 5000400))

    def test_a_film_that_gets_on_between_the_breaks_goes_on(self):
        self.assertEqual(self.heard(*range(5000000, 90000000, 3000000))[1], [])

    def test_a_place_that_stopped_the_run_before_gets_one_more_try(self):
        self.assertEqual(self.heard(5000000, before=5000400)[1], [])
        self.assertEqual(self.heard(5000000, 5000000, before=5000400)[1], [1])
        self.assertEqual(self.heard(90000000, 90000000, before=5000400)[1], [])

    def test_the_words_hold_a_refusal_and_never_an_address(self):
        import airplay_stream as st
        words = self.heard(5000000, more=['Error opening https://host.example/secret/film.mkv', 'HTTP error 429 Too Many Requests'])[0]
        self.assertTrue(st.refused(words.text()))
        self.assertNotIn('host.example', words.text())

    def test_a_break_is_remembered_when_later_lines_push_it_out(self):
        self.assertTrue(self.heard(5000000, more=['Non-monotonic DTS'] * 30)[0].cut)
        self.assertFalse(self.heard(more=['Non-monotonic DTS'] * 30)[0].cut)


class WholeFileFromTheWeb(unittest.TestCase):
    """The slow route reads the link itself when it cannot be fetched in parts. ffmpeg ended with code 0 when the server broke off, and a third of the film went to the TV as the whole one
    (made-up server and the real ffmpeg, 2026-12-31)."""

    def made(self, source, said, got, want=240.0, code=0):
        import io
        import airplay_convert as conv
        with tempfile.TemporaryDirectory() as folder:
            out, ran = os.path.join(folder, 'video.mp4'), []

            def popen(command, **more):
                ran.append(command)
                with open(out, 'wb') as handle:
                    handle.write(b'x' * 5000)
                return types.SimpleNamespace(stderr=io.BytesIO(said.encode()), poll=lambda: code, returncode=code, kill=lambda: None)
            maker = self.maker = conv.Converter(source, 'ffmpeg-not-used', info={'duration': want, 'streams': []}, folder=folder)
            with mock.patch.object(conv.subprocess, 'Popen', popen), mock.patch.object(conv.Converter, 'facts', lambda self, source=None: {'duration': got}), \
                    mock.patch.object(conv.cast_space, 'full', lambda folder: False):
                return maker._run(['-c:v', 'copy'], out), ran[0]

    BREAK = '[http] Stream ends prematurely at 40760824, should be 122282474\n'

    def test_a_film_cut_off_by_its_server_is_not_taken_for_the_whole_one(self):
        whole, command = self.made('https://h.example/f.mkv', self.BREAK, 80.0)
        self.assertFalse(whole)
        self.assertLess(command.index('-reconnect'), command.index('-i'))

    def test_a_break_that_was_mended_and_a_wrong_length_in_the_header_are_sent(self):
        self.assertTrue(self.made('https://h.example/f.mkv', self.BREAK, 239.9)[0])
        self.assertTrue(self.made('https://h.example/f.mkv', '', 80.0)[0])
        self.assertTrue(self.made('https://h.example/f.mkv', self.BREAK, 80.0, want=0)[0])

    def test_the_page_blames_the_source_only_when_it_broke_off(self):
        """Test Kodi, 2026-12-31: "The TV did not start the video", and the TV was never asked."""
        import playontv_ui as pt
        web, here = 'https://h.example/f.mkv', 'C:\\films\\f.mkv'
        for source, said, got, code, want in ((web, self.BREAK, 80.0, 0, 'source'), (web, self.BREAK, 80.0, 1, 'source'), (web, 'Conversion failed!\n', 80.0, 1, 'failed'),
                                              (here, self.BREAK, 80.0, 1, 'failed'), (web, self.BREAK, 239.9, 0, 'failed')):
            with self.subTest(source=source, said=said, got=got, code=code):
                self.made(source, said, got, code=code)
                self.assertEqual(pt.blamed(self.maker.start), want)
        self.assertEqual(pt.blamed('http://h.example/f.mp4'), 'failed')
        self.assertIn('source', pt.ERRORS['source'][1])

    def test_a_file_on_this_pc_is_read_as_before(self):
        whole, command = self.made('C:\\films\\f.mkv', self.BREAK, 80.0)
        self.assertTrue(whole)
        self.assertNotIn('-reconnect', command)
        self.assertEqual(command[command.index('-loglevel') + 1], 'error')


if __name__ == '__main__':
    unittest.main()
