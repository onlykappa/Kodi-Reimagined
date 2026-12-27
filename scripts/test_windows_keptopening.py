import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import remote_media as rm  # noqa: E402

LINK = 'https://abc123.alldebrid.com/dl/token/Show.S01E01.mkv'


class Home:
    def getProperty(self, name):
        return ''

    def setProperty(self, name, value):
        pass


class KeptOpeningOnWindows(unittest.TestCase):
    """Item H: Windows plays a link itself at once (DIRECT_ONLY), except a link whose opening was kept on disk when it stopped: the cache then answers Kodi's open from disk."""

    def run_for_kodi(self, kept):
        asked = []
        with mock.patch.object(rm, 'KODI_PLAYBACK', True), mock.patch.object(rm, 'DIRECT_ONLY', True), mock.patch.object(rm, '_kept', lambda s: kept), \
                mock.patch.object(rm, '_endpoint', lambda h: asked.append('endpoint') or ''):
            self.assertEqual(rm.for_kodi(LINK, Home(), bare=True), LINK)
        return asked

    def test_without_a_kept_opening_the_cache_is_not_even_asked(self):
        self.assertEqual(self.run_for_kodi(False), [])

    def test_with_a_kept_opening_the_cache_is_looked_up(self):
        self.assertEqual(self.run_for_kodi(True), ['endpoint'])


if __name__ == '__main__':
    unittest.main()
