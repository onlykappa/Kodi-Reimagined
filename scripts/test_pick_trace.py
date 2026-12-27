"""Backup rows read their size in GB, and a pick leaves one log line that names the cause but no link, hash, token or id (ISSUE-623, owner's Black Clover S02E09 log)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import pick_trace  # noqa: E402
import provider_fallback as pf  # noqa: E402

spec = importlib.util.spec_from_file_location('deck_picker', ROOT / 'migration/deck-picker/deck_picker.py')
dp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dp)

HASH = 'a' * 40
URL = 'https://cdn.example.invalid/secret/path.mkv?token=SECRET123'
GIB = 1 << 30


def local(size, quality='1080p'):
    return {'name': 'Black.Clover.S02E09.1080p.WEB-DL.x264', 'quality': quality, 'size': size, 'seeders': 12, 'provider': 'local', 'torrent_hash': HASH, 'info': ''}


class Size(unittest.TestCase):
    def test_a_local_candidate_in_bytes_reads_in_gb_and_is_not_heavy(self):
        labels = pf.picker_items([local(int(1.72 * GIB))])
        self.assertIn('[1.72 GB]', labels[0])
        parsed = dp.parse_all(labels)
        self.assertAlmostEqual(parsed[0]['size'], 1.72, places=2)
        self.assertFalse(dp.too_heavy(parsed[0]), 'a 1.72 GB episode must not be marked MAY STUTTER')

    def test_the_old_bug_values_are_gone(self):
        for size in (704328499.2, 12884901888.0, 425260482.56):
            label = pf.picker_items([local(size)])[0]
            self.assertNotRegex(label, r'\[\d{3,}\.\d\d GB\]')

    def test_stored_size_stays_in_bytes_and_other_providers_are_left_alone(self):
        candidate = local(int(1.72 * GIB))
        pf.picker_items([candidate])
        self.assertEqual(candidate['size'], int(1.72 * GIB))             # the search's own value is not changed
        self.assertEqual(pf.size_gb({'provider': 'pov', 'size': 1.5}), 1.5)   # an add-on's unit is not known here
        self.assertEqual(pf.size_gb({'provider': 'local', 'size': 'x'}), 0.0)
        self.assertEqual(pf.size_gb({'provider': 'local'}), 0.0)

    def test_a_huge_local_file_still_counts_as_heavy(self):
        parsed = dp.parse_all(pf.picker_items([local(60 * GIB)]))
        self.assertTrue(dp.too_heavy(parsed[0]))


class Window:
    def __init__(self):
        self.props = {}

    def setProperty(self, key, value):
        self.props[key] = value

    def getProperty(self, key):
        return self.props.get(key, '')


class Trace(unittest.TestCase):
    ITEM = {'provider': 'torrentio', 'quality': '1080p', 'size': 1.72, 'debrid': 'AllDebrid', 'source': 'UNCHECKED', 'name': 'Secret.Release.Name', 'url': URL, 'hash': HASH}

    def test_the_pick_line_names_what_was_picked_and_nothing_private(self):
        lines, home = [], Window()
        pick_trace.picked(self.ITEM, 'umbrella', home, log=lines.append, now=lambda: 100.0)
        self.assertEqual(lines, ['Kodi iOS pick: route=umbrella provider=torrentio quality=1080p size=1.72GB debrid=AllDebrid state=unchecked'])
        for private in (URL, HASH, 'SECRET', 'Secret.Release', 'https'):
            self.assertNotIn(private, lines[0])

    def test_a_fallback_says_how_long_the_pick_had_and_why(self):
        lines, home = [], Window()
        pick_trace.picked(self.ITEM, 'umbrella', home, log=lambda t: None, now=lambda: 100.0)
        pick_trace.fallback_started(home, 'umbrella gave no playable stream', log=lines.append, now=lambda: 120.6)
        self.assertEqual(lines, ['Kodi iOS pick: outcome=fallback_started after=20.6s why=umbrella gave no playable stream'])

    def test_without_a_pick_time_the_seconds_are_unknown_not_invented(self):
        lines = []
        pick_trace.fallback_started(Window(), 'x', log=lines.append)
        self.assertIn('after=?', lines[0])

    def test_outcome_names(self):
        self.assertEqual(pick_trace.outcome_name(None), 'resolved')
        self.assertEqual(pick_trace.outcome_name(TimeoutError('slow')), 'timeout')
        self.assertEqual(pick_trace.outcome_name(ValueError('x ' + URL)), 'error:ValueError')   # the type only, never the message

    def test_a_backup_attempt_line(self):
        lines = []
        pick_trace.attempt(dict(self.ITEM, cached=True, source=''), 'timeout', 15.04, log=lines.append)
        self.assertEqual(lines, ['Kodi iOS pick: route=backup provider=torrentio quality=1080p size=1.72GB debrid=AllDebrid state=cached outcome=timeout took=15.0s'])
        self.assertNotIn('http', lines[0])

    def test_a_failing_logger_never_breaks_a_pick(self):
        def boom(text):
            raise RuntimeError('log failed')
        pick_trace.picked(self.ITEM, 'umbrella', Window(), log=boom)
        pick_trace.attempt(self.ITEM, 'resolved', 1.0, log=boom)

    def test_the_hooks_call_it(self):
        lib = ROOT / 'migration/bundled-bootstrap/resources/lib'
        self.assertIn('pick_trace.picked(', (lib / 'umbrella_picker.py').read_text())
        hooks = (lib / 'provider_fallback_hooks.py').read_text()
        for call in ('pick_trace.fallback_started(', 'trace.attempt(chosen,'):
            self.assertIn(call, hooks)


if __name__ == '__main__':
    unittest.main()
