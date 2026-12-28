import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import windows_convert as wc  # noqa: E402

FFMPEG = shutil.which('ffmpeg')


def boxes(data):
    at, out = 0, []
    while at + 8 <= len(data):
        size, kind = struct.unpack('>I4s', data[at:at + 8])
        out.append(kind.decode('latin1'))
        at += size if size > 1 else len(data)
    return out


class Sink:
    def __init__(self):
        self.data = b''
        self.tracks = set()

    def write(self, track, suffix, data):
        self.tracks.add(track)
        self.data += data


class Parse(unittest.TestCase):
    TEXT = """Input #0, matroska,webm, from 'x.mkv':
  Duration: 00:01:30.50, start: 0.000000, bitrate: 2000 kb/s
  Stream #0:0: Video: hevc (Main 10), yuv420p10le(tv, bt2020nc/bt2020/smpte2084), 3840x2160, 24 fps
  Stream #0:1(eng): Audio: dts (DTS-HD MA), 48000 Hz, 5.1(side)
  Stream #0:2(eng): Audio: aac (LC), 48000 Hz, stereo
  Stream #0:3(eng): Subtitle: subrip
  Stream #0:4(eng): Subtitle: hdmv_pgs_subtitle
"""

    def test_probe_facts(self):
        probe = wc.probe_dict(wc.parse_info(self.TEXT))
        self.assertEqual((probe['codec'], probe['width'], probe['height'], probe['bit_depth'], probe['hdr']), ('hevc', 3840, 2160, 10, True))
        self.assertEqual(probe['duration'], 90.5)
        self.assertTrue(probe['copy_video'])
        self.assertEqual(probe['pgs_subtitles'], 1)
        self.assertTrue(probe['audio_work_bytes'])

    def test_command_copies_the_picture_changes_dts_and_drops_picture_subtitles(self):
        info = wc.parse_info(self.TEXT)
        command = wc.build_command('ffmpeg', 'in.mkv', 'out.mp4', info)
        text = ' '.join(command)
        self.assertIn('-c:v copy', text)
        self.assertIn('-tag:v hvc1', text)
        self.assertIn('-c:a:0 aac', text)           # DTS cannot go in an MP4
        self.assertIn('-c:a:1 copy', text)          # AAC can
        self.assertIn('-c:s:0 mov_text', text)
        self.assertNotIn('0:4', text)               # the picture subtitles
        self.assertIn('+faststart', text)


@unittest.skipUnless(FFMPEG, 'ffmpeg not installed')
class Real(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def make(self, name, *extra):
        path = str(Path(self.dir) / name)
        subprocess.check_call([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=320x180:rate=24:duration=8', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=8',
                               '-c:v', 'libx264', '-c:a', 'aac', *extra, path])
        return path

    def native(self):
        return wc.FfmpegNative(FFMPEG, temp=str(Path(self.dir) / 'tmp'))

    def test_an_mkv_becomes_a_front_index_mp4_through_the_sink(self):
        source = self.make('a.mkv')
        native, sink, seen = self.native(), Sink(), []
        before = native.probe(source)
        self.assertEqual((before['codec'], before['width'], before['height']), ('h264', 320, 180))
        native.convert_to(source, sink, lambda: True, lambda stage, n, t: seen.append(stage))
        names = boxes(sink.data)
        self.assertEqual(sink.tracks, {0})
        self.assertLess(names.index('moov'), names.index('mdat'))     # index first: opens with one read
        self.assertNotIn('moof', names)                                 # not fragmented
        self.assertIn(3, seen)
        out = Path(self.dir) / 'b.mp4'
        out.write_bytes(sink.data)
        after = native.probe(str(out))
        self.assertEqual((after['width'], after['height'], after['hdr']), (before['width'], before['height'], before['hdr']))
        native.verify(source, str(out))

    def test_a_fragmented_mp4_is_rewritten_without_fragments(self):
        source = self.make('f.mp4', '-movflags', 'frag_keyframe+empty_moov')
        self.assertIn('moof', boxes(Path(source).read_bytes()))
        sink = Sink()
        self.native().convert_to(source, sink, lambda: True, lambda *a: None)
        names = boxes(sink.data)
        self.assertNotIn('moof', names)
        self.assertLess(names.index('moov'), names.index('mdat'))

    def test_stopping_raises_and_leaves_no_temp_file(self):
        source = self.make('s.mkv')
        native = self.native()
        with self.assertRaises(Exception) as caught:
            native.convert_to(source, Sink(), lambda: False, lambda *a: None)
        self.assertIn('paused', str(caught.exception).lower())
        self.assertEqual(list((Path(self.dir) / 'tmp').glob('*')), [])

    def test_verify_rejects_a_cut_file(self):
        source = self.make('v.mkv')
        sink = Sink()
        self.native().convert_to(source, sink, lambda: True, lambda *a: None)
        short = self.make('short.mkv')
        subprocess.check_call([FFMPEG, '-v', 'error', '-y', '-i', short, '-t', '3', '-c', 'copy', str(Path(self.dir) / 'cut.mp4')])
        with self.assertRaises(RuntimeError):
            self.native().verify(source, str(Path(self.dir) / 'cut.mp4'))


class Find(unittest.TestCase):
    def test_missing_ffmpeg_is_a_clear_error(self):
        with self.assertRaises(RuntimeError):
            wc.FfmpegNative('')


class WithoutConverter(unittest.TestCase):
    """A build without ffmpeg.exe (or antivirus took it): Drive is still listed, nothing is converted."""
    def test_listing_gets_a_stand_in_and_converting_still_refuses(self):
        was = wc.find
        wc.find = lambda translate=None: ''
        try:
            self.assertTrue(wc.load(listing=True).missing)
            self.assertRaises(RuntimeError, wc.load)
        finally:
            wc.find = was

    def test_the_queue_takes_the_stand_in_and_knows_when_work_waits(self):
        import prepare_downloads as pd
        with tempfile.TemporaryDirectory() as folder:
            queue = pd.Queue(folder, object(), wc.Absent())
            self.assertIsNone(queue.stream)
            self.assertFalse(pd.waiting_work(folder))       # right after a sign-in: nothing to tell
            queue.state['jobs']['a'] = {'status': 'waiting', 'source': {'id': '1', 'name': 'a'}}
            queue.commit()
            self.assertTrue(pd.waiting_work(folder))

    def test_the_service_lists_and_never_converts_without_it(self):
        text = (Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('listing=True)', text)
        self.assertIn("if converter and xbmcaddon.Addon().getSettingBool('prepare_downloads'):", text)
        self.assertIn("(not converter or not xbmcaddon.Addon().getSettingBool('prepare_downloads'))", text)


if __name__ == '__main__':
    unittest.main()
