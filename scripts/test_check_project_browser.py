"""Approved Chrome script types must still receive the full secret checks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import unittest
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_project as scanner


class BrowserPolicy(unittest.TestCase):
    def scan(self, source):
        path = scanner.ROOT / 'migration/browser-chrome-reader/native-worker.js'
        read = Path.read_text

        def text(value, *args, **kwargs):
            return source if value == path else read(value, *args, **kwargs)
        with mock.patch.object(scanner, 'files', return_value=[path]), mock.patch.object(Path, 'read_text', text):
            return scanner.check()

    def test_exact_reviewed_script_type_is_allowed(self):
        self.assertTrue(self.scan('"use strict";')['passed'])

    def test_script_type_does_not_suppress_secret_detection(self):
        # Assemble a fake pattern so the fixture itself isn't a scanned secret.
        value = 'gh' + 'p_' + 'A' * 36
        issues = self.scan('const value = "' + value + '";')['issues']
        self.assertIn({'path': 'migration/browser-chrome-reader/native-worker.js', 'rule': 'github-token'}, issues)
        self.assertNotIn('unexpected-file-type', [issue['rule'] for issue in issues])


if __name__ == '__main__':
    unittest.main()
