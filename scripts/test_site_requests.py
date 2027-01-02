"""scripts/site_requests.py: a log's requests per source and hour."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
import unittest

import site_requests

SAID = '%s.123 T:9360     info <general>: Kodi iOS own: hosted: asked in all: %s'


class Counted(unittest.TestCase):
    def test_the_busiest_hour_is_found_per_source(self):
        lines = ['\ufeff' + SAID % ('2026-12-31 13:00:00', '4khdhub 8, addon 1, addon files 20'), 'another line',
                 SAID % ('2026-12-31 13:50:00', '4khdhub 2, archive 4'), SAID % ('2026-12-31 14:30:00', '4khdhub 9'), SAID % ('2026-12-31 14:40:00', 'nothing')]
        found = site_requests.searches(lines)
        self.assertEqual(found[0][1], {'4khdhub': 8, 'addon': 1, 'addon files': 20})
        at = lambda hour, minute: datetime.datetime(2026, 12, 31, hour, minute)
        self.assertEqual(site_requests.busiest(found), {'searches': (3, at(13, 50)), '4khdhub': (11, at(13, 50)), 'archive': (4, at(13, 0)), 'addon': (1, at(13, 0)),
                                                        'addon files': (20, at(13, 0))})


if __name__ == '__main__':
    unittest.main()
