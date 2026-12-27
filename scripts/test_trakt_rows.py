"""The Trakt "Recommended ... For You" rows stay hidden until Trakt is signed in, and only this module undoes its own hiding (owner, 2026-12-03)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import rows_editor  # noqa: E402
import trakt_rows  # noqa: E402

TRAKT = 'plugin://plugin.video.themoviedb.helper/?info=trakt_becauseyouwatched&tmdb_type=movie'
OTHER = 'plugin://plugin.video.themoviedb.helper/?info=trending_week&tmdb_type=movie'


class Rows(unittest.TestCase):
    def test_signed_out_hides_only_the_trakt_row(self):
        rows, changed = trakt_rows.apply([{'label': 'A', 'path': OTHER}, {'label': 'B', 'path': TRAKT}], False)
        self.assertTrue(changed)
        self.assertTrue(rows_editor.is_on(rows[0]))
        self.assertFalse(rows_editor.is_on(rows[1]))

    def test_the_recommendations_row_is_hidden_too(self):
        path = 'plugin://plugin.video.themoviedb.helper?info=trakt_recommendations&type=tv'
        rows, changed = trakt_rows.apply([{'label': 'R', 'path': path}], False)
        self.assertTrue(changed)
        self.assertFalse(rows_editor.is_on(rows[0]))

    def test_signing_in_brings_back_a_row_this_module_hid(self):
        hidden, _ = trakt_rows.apply([{'label': 'B', 'path': TRAKT}], False)
        shown, changed = trakt_rows.apply(hidden, True)
        self.assertTrue(changed)
        self.assertTrue(rows_editor.is_on(shown[0]))
        self.assertNotIn('auto_hidden', shown[0])

    def test_a_row_the_person_turned_off_stays_off_after_sign_in(self):
        mine = [{'label': 'B', 'path': TRAKT, 'disabled': 'true'}]
        self.assertEqual(trakt_rows.apply(mine, False), (mine, False))
        self.assertEqual(trakt_rows.apply(mine, True), (mine, False))

    def test_a_row_the_person_turned_on_while_signed_out_stays_on(self):
        hidden, _ = trakt_rows.apply([{'label': 'B', 'path': TRAKT}], False)
        turned_on = [rows_editor.set_on(hidden[0], True)]
        kept, _ = trakt_rows.apply(turned_on, False)
        self.assertTrue(rows_editor.is_on(kept[0]))
        again, changed = trakt_rows.apply(kept, False)
        self.assertFalse(changed)
        self.assertTrue(rows_editor.is_on(again[0]))

    def test_no_change_reports_no_change(self):
        rows = [{'label': 'A', 'path': OTHER}]
        self.assertEqual(trakt_rows.apply(rows, False), (rows, False))
        self.assertEqual(trakt_rows.apply(rows, True), (rows, False))

    def test_sync_writes_every_tab_that_has_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            for lst in ('homewidgets', '1102widgets'):
                rows_editor._write(rows_editor.path_of(tmp, lst), [{'label': 'B', 'path': TRAKT}])
            self.assertEqual(sorted(trakt_rows.sync(tmp, False)), ['1102widgets', 'homewidgets'])
            self.assertEqual(trakt_rows.sync(tmp, False), [])
            self.assertEqual(sorted(trakt_rows.sync(tmp, True)), ['1102widgets', 'homewidgets'])
            data = json.loads(rows_editor.path_of(tmp, 'homewidgets').read_text())
            self.assertTrue(rows_editor.is_on(data[0]))

    def test_service_starts_the_loop_after_set_up(self):
        text = (ROOT / 'migration/bundled-bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('trakt_rows.sync(profile,signed)', text)
        self.assertIn('setup_done.is_set()', text[text.index('def trakt_rows_loop'):])


if __name__ == '__main__':
    unittest.main()
