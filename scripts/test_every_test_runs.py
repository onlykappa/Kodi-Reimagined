"""A test class below `if __name__ == '__main__': unittest.main()` never runs when its file is started. On 2026-12-31 thirteen files had some; two of those tests were broken and nobody knew."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import unittest
from pathlib import Path


class EveryTestRuns(unittest.TestCase):
    def test_nothing_stands_below_the_start_line(self):
        found = []
        for path in sorted(Path(__file__).resolve().parent.glob('test_*.py')):
            parts = re.split(r'(?m)^if __name__\s*==[^\n]*', path.read_text(encoding='utf-8', errors='replace'), maxsplit=1)
            if len(parts) > 1 and re.search(r'(?m)^(?:class|def|@)', parts[1]):
                found.append(path.name)
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
