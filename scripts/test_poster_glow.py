"""poster_glow: the colour behind the get-it and quality pages is read from the poster's own JPEG (owner, build 1098). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import poster_glow as g  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402


def jpeg(img, **kw):
    out = io.BytesIO()
    img.save(out, 'JPEG', **kw)
    return out.getvalue()


def poster(color):
    img = Image.new('RGB', (185, 278), (12, 12, 12))
    ImageDraw.Draw(img).rectangle((20, 20, 165, 200), fill=color)
    return img


def hue(hexcolor):
    r, gr, b = (int(hexcolor[i:i + 2], 16) for i in (0, 2, 4))
    return r, gr, b


class Colour(unittest.TestCase):
    def test_a_red_poster_glows_red(self):
        r, gr, b = hue(g.color_of(jpeg(poster((200, 20, 40)))))
        self.assertTrue(r > 180 and gr < 60 and b < 90)

    def test_a_blue_poster_glows_blue(self):
        r, gr, b = hue(g.color_of(jpeg(poster((30, 60, 200)), quality=60)))
        self.assertTrue(b > 180 and r < 80)

    def test_other_jpeg_layouts_read_the_same(self):
        for kw in ({'subsampling': 0}, {'subsampling': 2}, {'restart_marker_blocks': 3}):
            r, gr, b = hue(g.color_of(jpeg(poster((200, 20, 40)), **kw)))
            self.assertTrue(r > 180 and gr < 70, kw)

    def test_a_grey_poster_gives_a_soft_grey(self):
        r, gr, b = hue(g.color_of(jpeg(Image.new('L', (185, 278), 120))))
        self.assertTrue(abs(r - gr) < 8 and abs(gr - b) < 8)

    def test_not_a_baseline_jpeg_gives_nothing(self):
        self.assertEqual((g.color_of(jpeg(poster((200, 20, 40)), progressive=True)), g.color_of(b'junk'), g.color_of(b'')), ('', '', ''))


class Files(unittest.TestCase):
    def test_warm_makes_the_glow_file_once_and_tells_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            data = jpeg(poster((200, 20, 40)))
            asked, ready = [], []
            g._memory.clear()
            g.warm('https://image.tmdb.org/t/p/w500/a.jpg', ready.append, folder, lambda url: asked.append(url) or data, wait=True)
            self.assertEqual(asked, ['https://image.tmdb.org/t/p/w185/a.jpg'])      # the small size
            self.assertEqual(len(ready), 1)
            self.assertTrue(Path(ready[0]).stat().st_size > 100)
            g.warm('https://image.tmdb.org/t/p/w500/a.jpg', ready.append, folder, lambda url: asked.append(url) or data, wait=True)
            self.assertEqual((len(asked), len(ready)), (1, 2))      # known now: no second download
            self.assertEqual(g.cached_path('https://image.tmdb.org/t/p/w500/a.jpg', folder), ready[0])

    def test_an_unreadable_poster_gets_the_neutral_glow_not_black(self):
        with tempfile.TemporaryDirectory() as folder:
            data = jpeg(poster((200, 20, 40)), progressive=True)
            ready = []
            g._memory.clear()
            g.warm('https://x/prog.jpg', ready.append, folder, lambda url: data, wait=True)
            self.assertEqual(len(ready), 1)
            self.assertEqual(g._memory['https://x/prog.jpg'], g.NEUTRAL)

    def test_a_failed_download_leaves_no_glow(self):
        def broken(url):
            raise OSError('offline')
        g._memory.clear()
        with tempfile.TemporaryDirectory() as folder:
            ready = []
            g.warm('https://x/y.jpg', ready.append, folder, broken, wait=True)
            self.assertEqual((ready, g.cached_path('https://x/y.jpg', folder)), ([], ''))


class Pages(unittest.TestCase):
    def test_the_backdrops_draw_the_glow_not_the_enlarged_poster(self):
        src = (ROOT / 'migration/bundled-bootstrap/resources/lib/pages.py').read_text()
        self.assertNotIn("<left>-540</left><top>-250</top>", src)
        self.assertIn('KodiIOS.WatchHold.Glow', src)
        self.assertIn("P('glow')", src)


if __name__ == '__main__':
    unittest.main()
