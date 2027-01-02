"""The app's Python runs inside Kodi: Python 3.8 on Windows (the phone's is newer). Code the Windows build ships must not use 3.9+ features.

Owner's log, 2026-12-10: every RunScript page (Sports, sign-in, ...) died with "'str' object has no attribute 'removesuffix'" on Windows.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
from pathlib import Path
import unittest
import shared_files

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ('migration/bundled-bootstrap', 'migration/windows/service.kodi.windows.bootstrap', 'migration/windows/ui', 'migration/own-extractors', 'migration/provider-fallback/own')
NEWER_ATTRIBUTES = {'removesuffix', 'removeprefix', 'is_relative_to', 'with_stem', 'readlink', 'lcm', 'cache', 'zoneinfo', 'graphlib', 'removeprefix'}
GENERIC = {'list', 'dict', 'tuple', 'set', 'frozenset', 'type'}


def sources():
    for folder in FOLDERS:
        for path in sorted(shared_files.path(folder).rglob('*.py')):
            if '__pycache__' not in path.parts:
                yield path, path.read_text(encoding='utf-8', errors='replace')


def annotations(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for arg in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
                if arg.annotation is not None:
                    yield arg.annotation
            if node.returns is not None:
                yield node.returns


class Python38(unittest.TestCase):
    def test_everything_parses_as_python_3_8(self):
        for path, text in sources():
            with self.subTest(path=str(path.relative_to(ROOT))):
                ast.parse(text, feature_version=(3, 8))

    def test_no_python_3_9_methods(self):
        found = []
        for path, text in sources():
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Attribute) and node.attr in NEWER_ATTRIBUTES - {'cache'}:
                    found.append('%s:%d .%s' % (path.relative_to(ROOT), node.lineno, node.attr))
                if isinstance(node, ast.Attribute) and node.attr == 'cache' and getattr(node.value, 'id', '') == 'functools':
                    found.append('%s:%d functools.cache' % (path.relative_to(ROOT), node.lineno))
        self.assertEqual(found, [])

    def test_no_runtime_evaluated_generic_or_union_annotations(self):
        found = []
        for path, text in sources():
            if 'from __future__ import annotations' in text:
                continue
            for annotation in annotations(ast.parse(text)):
                for node in ast.walk(annotation):
                    if (isinstance(node, ast.Subscript) and getattr(node.value, 'id', '') in GENERIC) or (isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr)):
                        found.append('%s:%d' % (path.relative_to(ROOT), node.lineno))
        self.assertEqual(found, [])


    def test_python_3_9_keywords_are_guarded(self):
        """ThreadPoolExecutor.shutdown(cancel_futures=) is 3.9+: it made every Sports source search fail on Windows (TypeError)."""
        found = []
        for folder in FOLDERS:
            for path in sorted(shared_files.path(folder).rglob('*.py')):
                text = path.read_text(encoding='utf-8')
                if 'cancel_futures' in text and 'except TypeError' not in text:
                    found.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
