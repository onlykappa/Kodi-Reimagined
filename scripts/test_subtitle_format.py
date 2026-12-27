"""Download and apply keeps only SubRip and WebVTT (owner, 2026-12-05): ASS/SSA is converted, anything else is skipped."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap' / 'resources' / 'lib'))
import subtitle_format as f  # noqa: E402
import subtitle_sources as ss  # noqa: E402
import track_menu as tm  # noqa: E402

ASS = (b"[Script Info]\nTitle: x\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
       b"Dialogue: 0,0:00:01.00,0:00:03.50,Default,,0,0,0,,{\\an8}Hello\\Nthere, friend\n"
       b"Dialogue: 1,0:00:01.00,0:00:03.50,Default,,0,0,0,,{\\an8}Hello\\Nthere, friend\n"
       b"Dialogue: 0,0:00:05.00,0:00:06.00,Sign,,0,0,0,,{\\p1}m 0 0 l 5 5{\\p0}\n"
       b"Dialogue: 0,0:00:07.00,0:00:08.25,Default,,0,0,0,,Second\n")


class Formats(unittest.TestCase):
    def test_srt_and_vtt_pass_through_untouched(self):
        self.assertEqual(f.usable('a.srt', b'x'), ('a.srt', b'x'))
        self.assertEqual(f.usable('B.VTT', b'y'), ('B.VTT', b'y'))

    def test_ass_becomes_subrip_without_tags_drawings_or_stacked_copies(self):
        name, data = f.usable('Show.S01E01.ASS', ASS)
        self.assertEqual(name, 'Show.S01E01.srt')
        self.assertEqual(data.decode(), '1\n00:00:01,000 --> 00:00:03,500\nHello\nthere, friend\n\n2\n00:00:07,000 --> 00:00:08,250\nSecond\n\n')

    def test_picture_and_frame_numbered_files_are_skipped(self):
        for name in ('a.sub', 'a.idx', 'a.sup', 'a.txt', ''):
            self.assertIsNone(f.usable(name, b'x'), name)
        self.assertIsNone(f.usable('a.ass', b'[Events]\nFormat: Start, End, Text\n'))

    def test_fetch_returns_only_those_formats(self):
        keys = {}
        for source, got, expect in (('opensubtitles', ('movie.sub', b'x'), None), ('opensubtitles', ('movie.srt', b'x'), ('movie.srt', b'x'))):
            orig = ss.os_fetch
            ss.os_fetch = lambda *a, got=got: got
            try:
                self.assertEqual(ss.fetch(lambda *a: b'', lambda *a: b'', keys, {'source': source, 'id': '1'}), expect)
            finally:
                ss.os_fetch = orig

    def test_a_zip_prefers_srt_then_vtt_then_ass(self):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for n in ('b.ass', 'b.sub', 'b.vtt', 'b.srt'):
                z.writestr(n, n)
        self.assertEqual(tm.subtitle_from_zip(buf.getvalue())[0], 'b.srt')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for n in ('b.sub', 'b.ass'):
                z.writestr(n, n)
        self.assertEqual(tm.subtitle_from_zip(buf.getvalue())[0], 'b.ass')


if __name__ == '__main__':
    unittest.main()
