"""The card reads the engine's line on every tick: on the PC the buffering box is hidden, so reading only while the card showed 0 % froze it at the first 1 % and a
swarm at 27 % and 1 MB/s was dropped as stalled (seen 2026-12-25). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import p2p_rules  # noqa: E402
import peer_card as pc  # noqa: E402


class Home:
    def __init__(self):
        self.p = {}

    def getProperty(self, k):
        return self.p.get(k, '')


class Engine:
    pct = 0

    def mark(self):
        pass

    def read(self):
        return {'pct': self.pct, 'peers': (20, 180), 'seeds': (10, 100), 'speed': 900.0, 'connected': 20}


def run(steps, box=None):
    """steps: (second, percent in the engine's log). -> the seconds at which the try was called stalled, or None."""
    home, engine, clock = Home(), Engine(), [0.0]
    card = pc.Card(home.p.__setitem__, lambda k: home.p.pop(k, None), read_box=lambda: box, engine_read=engine)
    card.open(5, 5)
    card.start_try(1, {'quality': '1080p', 'seeders': 100})
    wait = p2p_rules.Patience(home, 90, clock=lambda: clock[0], files_open=lambda: False)
    todo = dict(steps)
    for second in range(0, steps[-1][0] + 1):
        clock[0] = float(second)
        engine.pct = todo.get(second, engine.pct)
        card.tick(second, 150)
        if wait() <= 0.001:
            return second
    return None


class KeepsReading(unittest.TestCase):
    def test_a_growing_buffer_keeps_its_turn(self):
        self.assertIsNone(run([(0, 0), (8, 1), (18, 6), (28, 10), (40, 27), (55, 60), (60, 100)]))

    def test_one_that_really_stays_at_one_percent_is_still_dropped(self):
        stalled = run([(0, 0), (8, 1), (60, 1)])
        self.assertIsNotNone(stalled)
        self.assertLessEqual(stalled, 8 + p2p_rules.STALL_WAIT + 1)


if __name__ == '__main__':
    unittest.main()
