"""Every Python file shipped in the app must parse (ISSUE-351: PR #32 put a statement between an `if` and its `elif` in service.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import pathlib
import unittest
import shared_files

ROOT = pathlib.Path(__file__).resolve().parents[1]
FOLDERS = ('migration/bundled-bootstrap', 'migration/deck-picker', 'scripts')


class Syntax(unittest.TestCase):
    def test_every_shipped_python_file_parses(self):
        bad = []
        count = 0
        for folder in FOLDERS:
            for path in sorted(shared_files.path(folder).rglob('*.py')):
                count += 1
                try:
                    ast.parse(path.read_text(encoding='utf-8'), str(path))
                except SyntaxError as error:
                    bad.append('%s:%s %s' % (path.relative_to(ROOT), error.lineno, error.msg))
        self.assertGreater(count, 100)
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
