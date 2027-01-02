"""The Live page itself (live.py, load) with one list that hangs: the channels of the others are drawn at once, the late ones join, no list is asked twice, and a page that
already shows a complete saved answer is never drawn smaller. Fake Kodi, made-up lists, no internet. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
ROOT = str(shared_files.BOOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
sys.path.insert(0, ROOT)
import live_providers  # noqa: E402
import live_tv  # noqa: E402


class Page(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name
        self.over = threading.Event()
        self.addCleanup(self.ended)
        self.addCleanup(self.over.set)
        self.asked, self.sizes, self.log = [], [], []

    def ended(self):
        end = time.monotonic() + 8      # a late list still writes its copy, and a thread that ends may have started another
        while time.monotonic() < end:
            left = [thread for thread in threading.enumerate() if thread is not threading.current_thread()]
            if not left:
                return
            left[0].join(.2)
        self.fail('still running: %s' % [thread.name for thread in left])

    def request(self, url, timeout=25):
        self.asked.append(url)
        if 'pluto' in url:
            self.over.wait(8)
        name = url.split('/')[-1]
        return ('#EXTM3U\n#EXTINF:-1 group-title="News",News %s\nhttps://tv.example/%s.m3u8\n#EXTINF:-1 group-title="Sports",Sports %s\nhttps://tv.example/s-%s.m3u8\n'
                % ((name, abs(hash(url))) * 2)).encode()

    def open(self, args, script):
        """Runs the page; `script(page)` is what happens while it is open."""
        case = self

        class Dialog(object):
            def __init__(self, *a, **k):
                self.props = {}

            def setProperty(self, key, value):
                self.props[key] = value

            def getProperty(self, key):
                return self.props.get(key, '')

            def clearProperty(self, key):
                self.props.pop(key, None)

            def getControl(self, ident):
                return mock.MagicMock()

            def close(self):
                pass

            def doModal(self):
                drawn = self.draw

                def draw(data):
                    case.sizes.append((data['state'], data.get('count', 0)))
                    drawn(data)
                self.draw = draw
                self.watch_stills = self.ask_tmdb = lambda *a: None
                self.onInit()
                script(self)
                self.stop.set()
        xbmc, xbmcgui, xbmcvfs = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        xbmcgui.WindowXMLDialog = Dialog
        xbmcvfs.translatePath = lambda path: self.profile
        xbmc.log = lambda text, *a: self.log.append(text)
        xbmc.getInfoLabel = lambda *a: ''
        xbmc.getCondVisibility = lambda *a: False
        lists = [p for p in live_providers.PROVIDERS if p.get('kind') != 'stations'][:4]
        self.assertTrue(any('pluto' in p['url'] for p in lists))
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': xbmcgui, 'xbmcvfs': xbmcvfs, 'xbmcaddon': mock.MagicMock()}), \
                mock.patch.object(live_providers, 'PROVIDERS', lists):
            sys.modules.pop('live', None)
            import live
            readers = mock.patch.object(live_tv.Reader.__init__, '__defaults__', (self.request,) + live_tv.Reader.__init__.__defaults__[1:])
            with readers, mock.patch.object(live.live_logos, 'warm', lambda *a, **k: None), mock.patch.object(live, 'read_ahead', lambda *a, **k: None):
                live.run(args)
        return lists

    def until(self, test, seconds=6):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not test():
            time.sleep(.02)
        return test()

    def both(self, args):
        def script(page):
            self.assertTrue(self.until(lambda: self.sizes, 3), self.log[-5:])
            self.assertEqual(self.sizes[0], ('ok', 3))
            self.over.set()
            self.assertTrue(self.until(lambda: self.sizes[-1] == ('ok', 4)), (self.sizes, self.log[-5:]))
        lists = self.open(args, script)
        self.assertEqual(sorted(self.asked), sorted(p['url'] for p in lists))

    def test_the_live_page_draws_what_has_come(self):
        self.both([])

    def test_the_sports_channels_draw_what_has_come(self):
        self.both(['sports'])

    def test_a_complete_saved_answer_is_not_drawn_smaller(self):
        def first(page):
            self.over.set()
            self.assertTrue(self.until(lambda: self.sizes and self.sizes[-1] == ('ok', 4)))
            self.assertTrue(self.until(lambda: os.path.isfile(os.path.join(self.profile, 'live_snapshot.json'))))
        self.open([], first)
        self.ended()      # its second look may still be writing lists
        for base, _, names in os.walk(self.profile):      # every saved list is gone, the saved answer is not
            for name in names:
                if name.endswith('.m3u'):
                    os.remove(os.path.join(base, name))
        self.over.clear()
        self.sizes, self.asked = [], []

        def second(page):
            self.assertTrue(self.until(lambda: len(self.asked) == 4))
            time.sleep(1.5)
            self.over.set()
            self.until(lambda: any('lists:' in line for line in self.log[-3:]))
        self.open([], second)
        self.assertEqual({size for _, size in self.sizes}, {4})


if __name__ == '__main__':
    unittest.main()
