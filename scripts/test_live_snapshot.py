"""ISSUE-757: the first Live opening after a launch took 12-13 s; the page now draws the saved answer first."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, unittest
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import live_snapshot as sn  # noqa: E402

OK = {'state': 'ok', 'count': 2, 'cards': [{'label': 'CNN'}]}
SET = {'playlists': [{'url': 'https://a'}], 'area': 'Seattle', 'fails': {'x': 1}}


class Snapshot(unittest.TestCase):
    def test_a_saved_answer_comes_back_while_the_settings_are_unchanged(self):
        d = tempfile.mkdtemp()
        self.assertTrue(sn.save(d, SET, OK, now=1000.0))
        self.assertEqual(sn.load(d, SET, now=1500.0), OK)
        self.assertEqual(sn.load(d, dict(SET, fails={'y': 9}, health={'z': 1}), now=1500.0), OK)      # a channel failing or a picture fetched changes nothing listed

    def test_changed_settings_or_age_or_a_broken_file_give_nothing(self):
        d = tempfile.mkdtemp()
        sn.save(d, SET, OK, now=1000.0)
        self.assertIsNone(sn.load(d, dict(SET, area='Denver'), now=1500.0))                        # area changed
        self.assertIsNone(sn.load(d, dict(SET, hidden=['k']), now=1500.0))                         # a channel hidden
        self.assertIsNone(sn.load(d, SET, now=1000.0 + sn.LIFE + 1))                                # too old
        open(os.path.join(d, sn.NAME), 'w').write('{broken')
        self.assertIsNone(sn.load(d, SET, now=1500.0))
        self.assertIsNone(sn.load(tempfile.mkdtemp(), SET))

    def test_only_a_finished_answer_is_kept(self):
        d = tempfile.mkdtemp()
        self.assertFalse(sn.save(d, SET, {'state': 'error'}))
        self.assertFalse(sn.save(d, SET, None))
        self.assertIsNone(sn.load(d, SET))


if __name__ == '__main__':
    unittest.main()
