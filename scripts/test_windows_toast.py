import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import windows_toast as wt  # noqa: E402
import native_notify as nn  # noqa: E402


class Toast(unittest.TestCase):
    def test_title_and_text_travel_in_the_environment_not_the_command(self):
        seen = {}

        def fake(cmd, env=None):
            seen['cmd'], seen['env'] = cmd, env
        self.assertTrue(wt.post('Show "name"; rm -rf', "it's <b>live</b>", popen=fake, environ={}))
        self.assertEqual(seen['env']['KODI_TOAST_TITLE'], 'Show "name"; rm -rf')
        self.assertNotIn('rm -rf', ' '.join(seen['cmd']))
        self.assertIn('CreateTextNode($env:KODI_TOAST_TITLE)', seen['cmd'][-1])
        self.assertEqual(seen['cmd'][0], 'powershell')

    def test_nothing_runs_off_windows_without_a_stand_in(self):
        with patch('os.name', 'posix'):       # on a Windows host it does run, so the test says what it means
            self.assertFalse(wt.post('a', 'b'))

    def test_kept_notices_are_due_once_and_late_ones_dropped(self):
        folder = tempfile.mkdtemp()
        wt.add(folder, 'a', 1000, 'A', 'first')
        wt.add(folder, 'b', 5000, 'B', 'later')
        self.assertEqual(wt.due(folder, now=1100), [('A', 'first')])
        self.assertEqual(wt.due(folder, now=1100), [])          # shown once
        self.assertEqual(wt.due(folder, now=5100), [('B', 'later')])
        self.assertEqual(wt.load(folder), {})

    def test_a_notice_more_than_six_hours_late_is_dropped_not_shown(self):
        folder = tempfile.mkdtemp()
        wt.add(folder, 'old', 1000, 'Old', 'forgotten')
        self.assertEqual(wt.due(folder, now=1000 + 7 * 3600), [])
        self.assertEqual(wt.load(folder), {})

    def test_same_ident_replaces_and_cancel_removes(self):
        folder = tempfile.mkdtemp()
        wt.add(folder, 'g', 9000, 'Game', 'x')
        wt.add(folder, 'g', 9500, 'Game', 'y')
        self.assertEqual(len(wt.load(folder)), 1)
        self.assertTrue(wt.remove(folder, 'g'))
        self.assertFalse(wt.remove(folder, 'g'))

    def test_tried_flag(self):
        folder = tempfile.mkdtemp()
        self.assertFalse(wt.tried(folder))
        wt.mark_tried(folder)
        self.assertTrue(wt.tried(folder))


class Shim(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.saved = (nn._windows, nn._folder, wt.post)
        nn._windows, nn._folder = (lambda: True), (lambda: self.folder)
        self.posted = []
        wt.post = lambda title, text, **kw: self.posted.append((title, text)) or True

    def tearDown(self):
        nn._windows, nn._folder, wt.post = self.saved

    def test_send_now_posts_and_send_later_is_kept(self):
        self.assertTrue(nn.send('Now', 'x'))
        self.assertEqual(self.posted, [('Now', 'x')])
        self.assertTrue(nn.send('Later', 'y', when=4102444800, ident='g1'))      # year 2100
        self.assertEqual(len(wt.load(self.folder)), 1)
        self.assertTrue(nn.cancel('g1'))
        self.assertEqual(wt.load(self.folder), {})

    def test_status_is_not_asked_until_the_test_notice_was_sent(self):
        self.assertEqual(nn.status(), nn.NOT_ASKED)
        self.assertTrue(nn.ask())
        self.assertEqual(nn.status(), nn.ALLOWED)
        self.assertTrue(nn.available())


if __name__ == '__main__':
    unittest.main()
