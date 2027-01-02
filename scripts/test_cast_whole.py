"""Sir's iPhone log of build 1410 (2027-01-01): "the loader just sits on 0". The phone's own reader (native_http over kodi_http_send) hands an answer over only when it is whole and refuses
one above 8 MB. The head start asked it for all the rest of the film and was refused each time; and a send from the first seconds of a film asked for nothing at all. Here the real native_http
reads through a pretend framework with the same limit. Ten of its seconds are one here."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ctypes, threading, time, types, unittest
import test_cast_lead as base
from test_cast_lead import MB, SIZE, LINK, cast_lead, remote
import native_http, cast_cache  # noqa: E402

LIMIT = 8 * MB      # build-airplay.sh, kodi_http_send: response.expectedContentLength > out_body_len


class Phone:
    """kodi_http_send as the framework has it: refused above the limit before a byte comes, whole or not at all, and no word until then."""
    def __init__(self, delay=.07, rate=40 * MB, most=None, dead=False, places=9, shared=False):
        self.places, self.shared, self.free = places, shared, 0.0      # shared: `rate` is the line's, for all asks together
        self.delay, self.rate, self.most, self.dead = delay, rate, most or 1 << 60, dead
        self.lock = threading.Lock(); self.asks = []; self.refused = self.late = self.open = self.peak = 0
    def send(self, method, url, lines, data, length, timeout, out_h, hl, out_b, limit, used):
        start, end = [int(x) for x in dict(l.split(': ', 1) for l in lines.decode().split('\n') if l)['Range'][6:].split('-')]; count = end - start + 1
        with self.lock: self.asks.append((start, count)); self.open += 1; self.peak = max(self.peak, self.open)
        try:
            if self.open > self.places: self.refused += 1; ctypes.memmove(out_b, b'request failed (-1005)\0', 23); return -1
            if self.dead or count > min(limit, self.most):
                time.sleep(self.delay); self.refused += 1; ctypes.memmove(out_b, b'request failed (2)\0', 19); return -1
            took = self.delay + count / self.rate
            if self.shared:
                with self.lock: began = time.monotonic(); self.free = max(self.free, began + self.delay) + count / self.rate; took = self.free - began
            if took > timeout / 10:
                time.sleep(timeout / 10); self.late += 1; ctypes.memmove(out_b, b'request deadline reached\0', 25); return -1
            time.sleep(took); head = b'Content-Range: bytes %d-%d/%d\n' % (start, end, SIZE); ctypes.memmove(out_h, head, len(head))
            body = base.body(start, count); ctypes.memmove(out_b, body, count); used._obj.value = count; return 206
        finally:
            with self.lock: self.open -= 1
    def opener(self):
        def send(*asked): return self.send(*asked)      # a plain function: native_http names its argument types on it
        return native_http.opener(types.SimpleNamespace(kodi_http_send=send, kodi_http_reads=lambda: 1))


class Whole(base.Case):
    film = base.HeadStart.film; CUES = base.HeadStart.CUES
    def setUp(self):
        span = cast_lead.Lead.SPAN; cast_lead.Lead.SPAN = span / 10; self.addCleanup(setattr, cast_lead.Lead, 'SPAN', span)
    def begun(self, phone, position, duration=1600.0, seconds=2.0):
        """(source, last answer, seconds until the first byte beyond the front, seconds until all of it)"""
        source = remote.Foreground(LINK, open_url=phone.opener()); self.addCleanup(self.shut, source); source.for_tv(remote.CAST_AHEAD)
        began = time.monotonic(); first = [None]; ask = lambda: source.head_start(position, duration)
        def there():
            answer = ask()
            if first[0] is None and answer.get('ahead', 0) > cast_lead.SLICE: first[0] = time.monotonic() - began
            return answer.get('ahead', 0) >= answer.get('need', 1 << 60)
        self.settle(there, seconds); return source, ask(), first[0], time.monotonic() - began
    def test_a_send_from_second_two_reads_ahead_at_once(self):
        self.film(); phone = Phone(); source, answer, first, took = self.begun(phone, 1.8)
        self.assertEqual(answer.get('at'), 0, answer); self.assertGreaterEqual(answer['ahead'], answer['need'], phone.asks); self.assertLess(first, .6)      # six seconds of Sir's time
        self.assertEqual(phone.refused, 0, phone.asks)
    def test_a_send_from_the_middle_reads_ahead_at_once(self):
        self.film(); phone = Phone(); source, answer, first, took = self.begun(phone, 257.0)
        self.assertEqual(answer.get('at'), 70 * MB, answer); self.assertGreaterEqual(answer['ahead'], answer['need'], phone.asks); self.assertLess(first, 1.0)
        self.assertEqual(phone.refused, 0, phone.asks); self.assertLessEqual(phone.peak, 2)
        got, gave_up = self.read(source, 75 * MB, 12 * MB, patience=2); self.assertEqual((got == base.body(75 * MB, 12 * MB), gave_up), (True, 0)); self.assertEqual(phone.refused, 0)
    def test_the_third_send_a_small_film_with_its_index_at_the_end(self):
        # 942 MB for about two hours, from second 4: the converter reads the front, the index at the end, then the film
        self.film(); phone = Phone(); source, answer, first, took = self.begun(phone, 4.2, duration=800.0)
        self.assertGreaterEqual(answer['ahead'], answer['need'], phone.asks); self.assertLess(took, 2.0)
        for at, count in ((0, 256 * 1024), (SIZE - 10927, 10927), (64 * 1024, 20 * MB)):
            got, gave_up = self.read(source, at, count, patience=2); self.assertEqual((at, got == base.body(at, count), gave_up), (at, True, 0))
        self.assertEqual(phone.refused, 0, phone.asks)
    def test_the_number_rises_in_small_steps_and_the_asks_grow_with_the_speed(self):
        self.film(); phone = Phone(); source, answer, first, took = self.begun(phone, 257.0, duration=300.0, seconds=4)
        sizes = [n for at, n in phone.asks if 70 * MB <= at < 110 * MB]
        self.assertGreaterEqual(answer['ahead'], answer['need']); self.assertLessEqual(sizes[0], 512 * 1024); self.assertEqual(max(sizes), 4 * MB); self.assertLess(len(sizes), 16)
    def test_a_slow_link_gets_asks_it_can_answer_in_time(self):
        # 0.3 MB/s in Sir's time: 4 MB would need 13 s and the phone waits 8
        self.film(); phone = Phone(rate=3 * MB); source, answer, first, took = self.begun(phone, 1.8, seconds=3)
        self.assertEqual((phone.late, phone.refused), (0, 0), phone.asks); self.assertGreater(answer['ahead'], 4 * MB); self.assertLess(first, 1.0)
    def test_a_link_that_slows_down_is_asked_for_less(self):
        self.film(); phone = Phone(); source, answer, first, took = self.begun(phone, 257.0, duration=300.0, seconds=.9)
        phone.rate = 3 * MB; before = source.lead.ahead(answer['at']); self.assertTrue(self.settle(lambda: source.head_start(257.0, 300.0)['ahead'] > before + 5 * MB, 6), phone.asks); self.assertLessEqual(phone.late, 2)
    def test_a_reader_that_gets_nothing_ends_the_wait_and_the_block_way_takes_over(self):
        # the server gives small pieces only (a smaller limit than anybody knew)
        self.film(); phone = Phone(); phone.most = 0; source = remote.Foreground(LINK, open_url=phone.opener()); self.addCleanup(self.shut, source); source.for_tv(remote.CAST_AHEAD)
        source.blocks.sizes['media'] = source.answered_size = SIZE; lead = source._lead(SIZE); lead.PAUSE = .03
        source.start = {'at': 0, 'need': 38 * MB, 'rate': .2 * MB}; lead.fill(0, 38 * MB)
        self.assertTrue(self.settle(lambda: source.head_start(2.0, 800.0).get('state') == 'not used', 3)); asked = len(phone.asks); phone.most = LIMIT
        began = time.monotonic(); got, gave_up = self.read(source, 0, 6 * MB, patience=2); self.assertEqual((got == base.body(0, 6 * MB), gave_up), (True, 0))
        self.assertLess(time.monotonic() - began, 1.5); self.assertEqual({n for at, n in phone.asks[asked:]}, {4 * MB})      # by blocks, and the dead reader is not asked five times again
    def overlapped(self, delay, rate, places=2):
        """A film that needs more than one ask at a time brings; the line is shared by the asks."""
        self.film(); phone = Phone(delay=delay / 10, rate=rate * 10 * MB, places=places, shared=True); source, answer, first, took = self.begun(phone, 1.8, duration=SIZE / (9 * MB), seconds=8)
        self.assertGreaterEqual(answer['ahead'], answer['need'], phone.asks); return phone
    def test_two_asks_overlap_where_the_server_gives_two_places(self):
        phone = self.overlapped(1, 6); self.assertEqual((phone.peak, phone.refused, phone.late), (2, 0, 0), phone.asks)
        phone = self.overlapped(1, 6, places=1); self.assertEqual(phone.peak, 2); self.assertEqual(phone.refused, 1, phone.asks)      # tried once, then one at a time
        # Measured once in real time: 4.3 MB/s with two asks, 2.5 with one. Not compared here: ten times too fast, the PC's own copying is what counts.
    def test_a_fast_enough_link_is_never_asked_twice_at_once(self):
        self.film(); phone = Phone(places=1); source, answer, first, took = self.begun(phone, 1.8, duration=800.0); self.assertGreaterEqual(answer['ahead'], answer['need']); self.assertEqual((phone.peak, phone.refused), (1, 0))
    def test_the_framework_s_own_end_of_waiting_is_known_as_silence(self):
        phone = Phone(rate=1 * MB); open_url = phone.opener()
        import urllib.request
        with self.assertRaises(TimeoutError): open_url(urllib.request.Request('https://node/x', headers={'Range': 'bytes=0-%d' % (4 * MB - 1)}), 8)
        self.assertEqual(open_url.whole, LIMIT)


class Streaming(base.Case):
    film = base.HeadStart.film; CUES = base.HeadStart.CUES
    def test_a_send_from_second_two_on_android_too(self):
        self.film(); server = base.Server(delay=.05, rate=200 * MB); source = self.source(server); source.blocks.sizes.clear(); source.answered_size = 0
        self.assertTrue(self.settle(lambda: source.head_start(1.8, 800.0).get('ahead', 0) >= (source.start or {}).get('need', 1 << 60), 3), (source.start, server.starts))
        self.assertEqual(server.asked, 2)      # the front, then everything after it over one connection


class Again(unittest.TestCase):
    def test_a_converter_without_its_list_of_pieces_is_started_once_more(self):
        import importlib.util; path = base.shared_files.LIB / 'cast.py'; spec = importlib.util.spec_from_file_location('cast_lib', path); cast = importlib.util.module_from_spec(spec); spec.loader.exec_module(cast)
        line = 'startup: buffering failed after 0 ms: bad segment index'
        self.assertTrue(cast.lost_list('failed', ['x', line], 1.0))
        for args in (('failed', ['x'], 1.0), ('failed', [line], 40.0), ('aborted', [line], 1.0), ('playing', [line], 1.0)): self.assertFalse(cast.lost_list(*args))
        src = (base.shared_files.BOOT / 'cast.py').read_text(encoding='utf-8'); self.assertEqual(src.count('cast.lost_list('), 1); self.assertEqual(src.count('lib.kodi_airplay_play(source'), 2)


class Wait(unittest.TestCase):
    def wait(self, rows, **more):
        last = rows[-1]; rows = iter(rows); measured = {}; told = []
        out = cast_cache.wait_for_lead(lambda: next(rows, last), lambda s: False, lambda t: None, measured=measured, show=lambda answer: told.append(answer.get('ahead')), **more); return out, measured, told
    def test_no_card_about_a_slow_link_when_nothing_was_read(self):
        row = {'at': 0, 'need': 38 * MB, 'rate': .2 * MB, 'ahead': 128 * 1024}
        out, measured, told = self.wait([row]); self.assertEqual((out, measured.get('slow')), ('timeout', None))
        out, measured, told = self.wait([dict(row, ahead=int(.1 * MB * i)) for i in range(40)]); self.assertEqual((out, measured['slow']), ('timeout', True))      # a real measurement still asks
    def test_the_card_hears_of_every_look(self):
        out, measured, told = self.wait([{'state': 'looking'}] + [{'need': 10 * MB, 'rate': 1 * MB, 'ahead': i * MB} for i in range(1, 12)]); self.assertEqual(out, 'ready'); self.assertEqual(told, [None] + [i * MB for i in range(1, 11)])


if __name__ == '__main__': unittest.main()
