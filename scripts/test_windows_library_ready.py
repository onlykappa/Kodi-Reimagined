import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'migration/bundled-bootstrap'))
sys.path.insert(0, str(root / 'migration/bundled-bootstrap/resources/lib'))
import prepare_downloads  # noqa: E402

ITEMS = [{'id': 'a', 'name': 'Night.of.the.Living.Dead.1990.1080p.mkv', 'folder': 'Movies', 'size': 3 * 1024 ** 3, 'state': 'waiting'},
         {'id': 'b', 'name': 'Other.Movie.2020.1080p.mkv', 'folder': 'Movies', 'size': 2 * 1024 ** 3, 'state': 'ready'},
         {'id': 'c', 'name': 'Broken.2019.mkv', 'folder': 'Movies', 'size': 1, 'state': 'unreadable'}]


class PcLibraryStatus(unittest.TestCase):
    """Owner 2026-12-19: videos sat on "Prepare" in Library status although converting is off on the PC, so they would never be prepared. On the PC a waiting video plays as it is: Ready."""

    def view(self, **kw):
        return prepare_downloads.library_view({'library': {'items': ITEMS}}, **kw)

    def test_the_phone_view_still_lists_a_waiting_video_to_prepare(self):
        view = self.view()
        self.assertEqual([r['id'] for r in view['rows']['waiting'] if r['state'] == 'waiting'], ['a'])
        self.assertEqual(view['todo'], 2)

    def test_the_pc_view_shows_it_as_ready(self):
        view = self.view(pc_ready=True)
        self.assertEqual(sorted(r['id'] for r in view['rows']['ready']), ['a', 'b'])
        self.assertEqual([r for r in view['rows']['waiting'] if r['state'] == 'waiting'], [])
        self.assertEqual(view['ready'], 2)

    def test_a_video_drive_could_not_read_still_says_so_on_the_pc(self):
        view = self.view(pc_ready=True)
        self.assertEqual([r['id'] for r in view['rows']['waiting']], ['c'])
        self.assertEqual(view['rows']['waiting'][0]['state'], 'problem')

    def test_only_the_pcs_library_page_asks_for_it(self):
        text = (root / 'migration/bundled-bootstrap/library_status.py').read_text(encoding='utf-8')
        self.assertIn("pc_ready=os.name=='nt'", text)
        text = (root / 'migration/bundled-bootstrap/resources/lib/tool_windows.py').read_text(encoding='utf-8')
        self.assertIn("pc_ready=os.name == 'nt'", text)   # owner 2026-12-20: the Queue page too, nothing waits on a prepare that never runs
        for other in ('cast.py', 'resources/lib/library_tools.py'):
            self.assertNotIn('pc_ready', (root / 'migration/bundled-bootstrap' / other).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
