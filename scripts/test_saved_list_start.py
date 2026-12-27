"""A saved search is used for 48 h, its rows expire after 30 min: a torrent named by its verified hash still starts (the swarm is looked at just before), other rows do not. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_direct_stream import REQ  # noqa: E402
import debrid_pick  # noqa: E402
import direct_stream as ds  # noqa: E402
import source_contract as c  # noqa: E402

HASH = 'a' * 40


def row(age):
    """A peer row as it was saved `age` seconds ago."""
    saved = c.stamp({'provider': 'local', 'name': 'Example.Film.2024.1080p.WEB', 'torrent_hash': HASH, 'magnet': 'magnet:?xt=urn:btih:' + HASH, 'seeders': 10, 'quality': '1080p'},
                    now=time.time() - age)
    return saved


class SavedList(unittest.TestCase):
    def plan(self, candidate):
        with patch.object(debrid_pick, 'usable', lambda **k: False):
            return ds.plan(candidate, REQ)

    def test_31_minutes_a_day_and_nearly_two_days_all_start(self):
        for age in (31 * 60, 24 * 3600, 48 * 3600 - 60):
            with self.subTest(age=age):
                self.assertEqual(self.plan(row(age)), HASH)

    def test_a_hash_that_does_not_match_its_magnet_is_still_refused(self):
        with self.assertRaises(c.Outcome) as caught:
            self.plan(dict(row(60), torrent_hash='b' * 40))
        self.assertEqual(caught.exception.kind, c.UNSUPPORTED)

    def test_an_expired_direct_link_is_still_refused(self):
        link = c.stamp({'provider': 'local', 'name': 'Example.Film.2024.1080p.WEB', 'url': 'https://example.invalid/a.mkv'}, now=time.time() - 31 * 60)
        with self.assertRaises(c.Outcome) as caught:
            c.check_usable(link, REQ)
        self.assertEqual(caught.exception.kind, c.EXPIRED)


if __name__ == '__main__':
    unittest.main()
