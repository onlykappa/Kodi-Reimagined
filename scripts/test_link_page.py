"""A web page of the debrid service instead of the film (PC 2026-12-23: AllDebrid refuses a VPN with "200 OK" and a page; it was kept as the film's opening)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import link_page
import resume_cache as rc

PAGE = b'\n<!DOCTYPE html><html><body>An error happened! Server not allowed. If you use a vpn, please allow it here</body></html>'
FILM = b'\x1aE\xdf\xa3' + b'\x00' * 5000


class LinkPage(unittest.TestCase):
    def test_a_page_is_told_from_a_film(self):
        self.assertTrue(link_page.is_page(PAGE))
        self.assertFalse(link_page.is_page(FILM))
        self.assertFalse(link_page.is_film(1985, PAGE, windows=True))
        self.assertFalse(link_page.is_film(9 << 20, PAGE, windows=True))
        self.assertTrue(link_page.is_film(9 << 20, FILM, windows=True))
        self.assertTrue(link_page.is_film(1985, PAGE, windows=False))          # the phone stays as it is

    def test_the_reason(self):
        ask = lambda body: link_page.blocked('https://x.invalid/a|User-Agent=k', open_url=lambda request, timeout: io.BytesIO(body))
        self.assertEqual((ask(PAGE), ask(b'<html>gone</html>'), ask(FILM)), ('vpn', 'page', ''))
        self.assertEqual(link_page.blocked('plugin://x'), '')

        def fails(request, timeout):
            raise OSError()
        self.assertEqual(link_page.blocked('https://x.invalid/a', open_url=fails), '')

    def test_a_page_is_never_kept_and_one_kept_before_is_not_used(self):
        with tempfile.TemporaryDirectory() as root:
            link = 'https://x.invalid/film'
            self.assertEqual(rc.store(link, len(PAGE), {0: PAGE}, 0.1, root), 0 if link_page.os.name == 'nt' else 1)
            with mock.patch.object(link_page, 'is_film', lambda size, data=None: True):
                self.assertEqual(rc.store(link, len(PAGE), {0: PAGE}, 0.1, root), 1)       # as beta 3 did
            self.assertEqual(rc.ready(link, root), link_page.os.name != 'nt')


if __name__ == '__main__':
    unittest.main()
