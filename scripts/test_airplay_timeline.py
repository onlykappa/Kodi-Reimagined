"""Owner 2026-12-13: one section of the log, a line a second from pressing TV until the AirPlay ends."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
import shared_files

ROOT = str(shared_files.BOOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'resources', 'lib')]
import airplay_timeline as t  # noqa: E402


class Clock:
    now = 100.0
    def __call__(self):
        return self.now


class Timeline(unittest.TestCase):
    def make(self, state):
        lines, clock, ended = [], Clock(), []
        tl = t.Timeline(lambda: dict(state), lines.append, clock, ended=lambda: ended.append(1))
        return tl, lines, clock, ended

    def test_a_line_a_second_from_the_press_with_events_in_the_second_they_happened(self):
        t._events.clear()
        state = {'active': True, 'pressed': 4.0, 'stage': 'opening', 'card': 'Getting the movie ready · Step 1 of 3 · 1 s',
                 'network': {'phase': 'opening'}, 'player': {}, 'source': {'read_bytes': 0, 'http_errors': 0}, 'paused': {'up': True, 'conv': True}}
        tl, lines, clock, ended = self.make(state)
        t.event('connecting card shown (a TV was chosen)')
        t.native(['startup: source opened after 8 ms (attempt 1)', 'request: trace id=3 generation=1 rendition=0 segment=0 phase=begin'])
        tl.step()
        self.assertIn('begins', lines[0])
        self.assertIn('second 4:', lines[1])   # counted from the press, 4 s before the first look
        self.assertIn('stage opening', lines[1])
        self.assertIn('card "Getting the movie ready', lines[1])
        self.assertIn('uploads paused, conversion paused', lines[1])
        self.assertIn('connecting card shown', lines[1])
        self.assertIn('startup: source opened', lines[1])
        self.assertNotIn('trace', lines[1])   # the framework's per-request trace is noise
        clock.now += 1
        state['source'] = {'read_bytes': 3 * 1048576, 'http_errors': 1}
        state['player'] = {'generation': 1, 'position': 1646.5, 'rate': 1.0, 'time_control': 2}
        tl.step()
        self.assertIn('second 5:', lines[2])
        self.assertIn('source 3.0 MB/s, 1 errors', lines[2])
        self.assertIn('TV at 1646.5 s, rate 1.0, waiting', lines[2])

    def test_it_ends_after_a_quiet_spell_with_a_summary(self):
        t._events.clear()
        state = {'active': True, 'pressed': 0, 'network': {'tv_requests': 1}, 'player': {}, 'source': {}, 'paused': {}}
        tl, lines, clock, ended = self.make(state)
        tl.step()
        state['active'] = False
        for _ in range(int(t.IDLE_END) + 1):
            clock.now += 1
            tl.step()
        self.assertIn('ended after', lines[-1])
        self.assertIn('first TV request at 0 s', lines[-1])
        self.assertEqual(ended, [1])
        count = len(lines)
        tl.step()
        self.assertEqual(len(lines), count)   # nothing more once it is over and nothing is going on

    def test_wired_into_the_service_and_the_add_on(self):
        service = open(os.path.join(ROOT, 'service.py')).read()
        cast = open(os.path.join(ROOT, 'cast.py')).read()
        self.assertIn("name='airplay timeline'", service)
        self.assertIn('airplay_timeline.native(lines)', service)
        self.assertIn("'KodiIOS.AirPlay.Pressed'", cast)
        self.assertIn("airplay_timeline.event('Play on TV pressed", cast)



class Label(unittest.TestCase):
    def test_a_stream_is_not_called_drive(self):
        """Owner log a048629b: an AllDebrid stream's refused ranges were logged as "Drive answered without the asked byte range"."""
        import remote_media, drive_stream
        self.assertEqual(remote_media.Foreground.label, 'The stream server')
        self.assertEqual(drive_stream.DriveStream.label, 'Drive')


if __name__ == '__main__':
    unittest.main()
